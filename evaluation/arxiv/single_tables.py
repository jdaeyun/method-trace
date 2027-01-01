"""Single tables of pdf-parse-bench: MethodTrace, GROBID, Docling and PyMuPDF4LLM.

    python evaluation/arxiv/single_tables.py fetch FOLDER
    python evaluation/arxiv/single_tables.py pages FOLDER
    python evaluation/arxiv/single_tables.py compare FOLDER

Made for docs/pdf_tools_arxiv.md; evaluation/arxiv/README.md has all steps.

fetch gets the PDFs and the LaTeX of their tables (FOLDER/as_is) at a fixed
revision of the dataset.

pages makes two more forms, since the PDFs have a single page and no captions:
FOLDER/caption and FOLDER/no_caption have a page of made-up text, then a page for
each table. Such a page is the page of the PDF with the drawing commands
of this table alone, a made-up caption above it (or none), and three made-up
lines of text below. Which commands belong to which table is found by comparing
the characters in the file with the LaTeX. pages.csv says on which page
each table is.

compare measures the outputs in FOLDER/out/FORM/TOOL (see README.md).
- as_is: a tool's table belongs to the true table that has most of its
  words, if that has half of them (matched() of other_tools.py). caption, no_caption: all that
  a tool has as tables on the page of a table belongs to it. So no tool
  needs to read a caption right.
- tables_found, cells_found, cells_found_signs, cells_right and grid_right are
  those of other_tools.py, but over all cells, since the LaTeX does not say which are
  headings. Of a tool's text, <sup>, <b> and the like are taken out.
- A heading over several columns that is alone in its row ("Panel A")
  counts as standing in column 1 for the truth and all tools: some put it where it is
  printed, in the middle.
- A table is left out for all tools if no page could be made of it, or if more than
  LOST of its characters are not in the text of its page: then the truth or
  the page is wrong, not a tool.
The 95% intervals come from drawing the PDFs again, the same ones for all tools.
"""
import argparse
import bisect
import csv
import ctypes
import difflib
import io
import json
import random
import re
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "evaluation" / "arxiv"), str(ROOT / "evaluation"), str(ROOT / "src")]
import latex_cells  # noqa: E402
import other_tools  # noqa: E402
import tables_vs_xml  # noqa: E402
from groundtex import shown  # noqa: E402
from pdf_xml_report import read_csv  # noqa: E402

PAPERS = ROOT / "docs" / "pdf_tools_arxiv" / "papers.csv"
URL = ("https://huggingface.co/datasets/piushorn/pdf-parse-bench/resolve/"
       "d63f48a6d17ec709f8fd43971a084b6b7e6a9aee/2026-q1-tables-only/")
FORMS = {"as_is": "as they are", "caption": "a page each, with a caption",
         "no_caption": "a page each, without a caption"}
TOOLS = {"methodtrace": "MethodTrace", "grobid": "GROBID", "docling": "Docling", "pymupdf4llm": "PyMuPDF4LLM"}
MEASURES = ["tables_found", "cells_found", "cells_found_signs", "cells_right", "grid_right"]
LOST = .2
DRAWS = 1000
TAG = re.compile(r"</?(?:sup|sub|b|i|strong|em|br)\s*/?>", re.I)


def fetch(folder):
    """The PDFs of the sample and their truth."""
    to = folder / "as_is"
    to.mkdir(parents=True, exist_ok=True)
    names = [r["id"] for r in read_csv(PAPERS) if (r["dataset"], r["set"]) == ("pdf-parse-bench", "final")]
    for name in names:
        for kind, file in (("pdfs", f"{name}.pdf"), ("ground_truth", f"{name}.json")):
            if not (to / file).exists():
                with urllib.request.urlopen(URL + f"{kind}/{file}", timeout=60) as r:
                    (to / file).write_bytes(r.read())
    return len(names)


# --- a page for each table ------------------------------------------------------------

WHICH = "Older Younger New Local Early Late Small Large Quiet Busy Distant Nearby".split()
THINGS = "gardens rivers bakers trains schools farms bridges markets teachers islands forests kitchens".split()
DID = "visited counted compared repaired painted measured followed described crossed supported".split()
WHEN = ["in the first week", "after a long winter", "during the second visit", "with the help of friends",
        "before the summer break", "near the old harbour", "on most working days", "at the end of the year"]
TEXT, PATH = 1, 2                                           # kinds of drawn objects
SHOW = {b"Tj", b"TJ", b"'", b'"'}                           # operators that draw text
PAINT = {b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"}      # and lines or areas


def made_up_sentence(rnd):
    return (f"{rnd.choice(WHICH)} {rnd.choice(THINGS)} {rnd.choice(DID)} the {rnd.choice(WHICH).lower()} "
            f"{rnd.choice(THINGS)} {rnd.choice(WHEN)}, and the {rnd.choice(THINGS)} {rnd.choice(DID)} them.")


def made_up_caption(rnd):
    return f"{rnd.choice(WHICH)} {rnd.choice(THINGS)} and {rnd.choice(WHICH).lower()} {rnd.choice(THINGS)}"


def plain(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text or "").lower())


def drawn_objects(page):
    """[(is text, text, (left, bottom, right, top))] in the order of the file"""
    import pypdfium2.raw as pdfium
    text_page, out = page.get_textpage(), []
    for i in range(pdfium.FPDFPage_CountObjects(page)):
        obj = pdfium.FPDFPage_GetObject(page, i)
        is_text = pdfium.FPDFPageObj_GetType(obj) == TEXT
        left, bottom, right, top = (ctypes.c_float() for _ in range(4))
        pdfium.FPDFPageObj_GetBounds(obj, left, bottom, right, top)
        text = ""
        if is_text:
            size = pdfium.FPDFTextObj_GetText(obj, text_page, None, 0)
            buffer = (ctypes.c_ushort * (size // 2 + 1))()
            pdfium.FPDFTextObj_GetText(obj, text_page, buffer, size)
            text = bytes(buffer)[:max(0, size - 2)].decode("utf-16-le", "replace")
        out.append((is_text, text, (left.value, bottom.value, right.value, top.value)))
    return out


def owners(items, objects):
    """{number of a text object: number of the item of the truth it belongs to}"""
    want, item_of = "", []
    for i, item in enumerate(items):
        text = (plain(item["data"]) if item["type"] == "text" else
                "".join(plain(c["text"]) for c in latex_cells.cells(item["data"])))
        want += text
        item_of += [i] * len(text)
    have, object_of = "", []
    for k, (_, text, _) in enumerate(objects):
        have += plain(text)
        object_of += [k] * len(plain(text))
    votes = defaultdict(Counter)
    for a, b, size in difflib.SequenceMatcher(None, want, have, autojunk=False).get_matching_blocks():
        for j in range(size):
            votes[object_of[b + j]][item_of[a + j]] += min(size, 9)
    first = {k: v.most_common(1)[0][0] for k, v in votes.items()}
    # the file draws the items in their order: the longest series that never goes back is sure
    texts = [k for k, (is_text, text, _) in enumerate(objects) if is_text and text.strip()]
    tails, at, before = [], [], {}
    for n, k in enumerate(texts):
        if k not in first:
            continue
        p = bisect.bisect_right(tails, first[k])
        tails[p:p + 1], at[p:p + 1] = [first[k]], [n]
        before[n] = at[p - 1] if p else None
    sure, n = {}, at[-1] if at else None
    while n is not None:
        sure[n] = first[texts[n]]
        n = before[n]
    # the others belong to the item before or after them: if these differ, to the nearer one
    known, out, last = sorted(sure), {}, None
    for n, k in enumerate(texts):
        if n in sure:
            out[k] = last = sure[n]
            continue
        following = next((m for m in known if m > n), None)
        after = sure.get(following)
        if last is None or after is None or last == after:
            out[k] = after if last is None else last
            continue
        left, bottom, right, top = objects[k][2]

        def far(other):
            x0, y0, x1, y1 = objects[other][2]
            return abs((y0 + y1) / 2 - (bottom + top) / 2) + (0 if x0 < right + 200 and x1 > left - 200 else 500)
        previous = next(texts[m] for m in reversed(known) if m < n)
        out[k] = last if far(previous) <= far(texts[following]) else after
    return out


def around(boxes):
    left, bottom, right, top = zip(*boxes)
    return min(left), min(bottom), max(right), max(top)


def make_pages(pdf, captions):
    """(the new PDF, [(number of the table, its page or "", why it has none, its text in the PDF, text added)])"""
    import pypdfium2
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import (ArrayObject, ContentStream, DecodedStreamObject, DictionaryObject, NameObject,
                               RectangleObject)
    items = json.loads(pdf.with_suffix(".json").read_text(encoding="utf-8"))
    page = pypdfium2.PdfDocument(pdf)[0]
    width, height = page.get_size()
    objects = drawn_objects(page)
    owner = owners(items, objects)
    boxes = defaultdict(list)
    for k, i in owner.items():
        boxes[i].append(objects[k][2])
    boxes = {i: around(b) for i, b in boxes.items()}
    rnd, writer, out = random.Random(pdf.stem), PdfWriter(), []

    def stream(data):
        s = DecodedStreamObject()
        s.set_data(data)
        return writer._add_object(s)

    def line(text, x, y, size):
        text = text.replace("(", "\\(").replace(")", "\\)")
        return f"BT /MTfill {size} Tf 1 0 0 1 {x:.2f} {y:.2f} Tm ({text}) Tj ET\n"

    def belongs(i, box):
        """a line or area belongs to the table it is nearest to"""
        x0, y0, x1, y1 = boxes[i]
        left, bottom, right, top = box
        middle = (bottom + top) / 2
        if not (left < x1 + 15 and right > x0 - 15 and y0 - 16 < middle < y1 + 16):
            return False

        def far(b):
            return max(b[1] - middle, middle - b[3], 0) if left < b[2] + 15 and right > b[0] - 15 else 1e9
        return far(boxes[i]) <= min([far(b) for j, b in boxes.items() if j != i], default=1e9)

    font = writer._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                                NameObject("/Subtype"): NameObject("/Type1"),
                                                NameObject("/BaseFont"): NameObject("/Times-Roman")}))
    first = writer.add_blank_page(width, height)
    first[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/MTfill"): font})})
    first[NameObject("/Contents")] = stream(
        "".join(line(made_up_sentence(rnd), 72, height - 90 - 14 * n, 11) for n in range(36)).encode())
    for t, i in enumerate((i for i, item in enumerate(items) if item["type"] == "table"), 1):
        if i not in boxes:
            out.append((t, "", "no text in the PDF", "", ""))
            continue
        x0, bottom, _, top = boxes[i]
        new = writer.add_page(PdfReader(pdf).pages[0])
        content = ContentStream(new.get_contents(), writer)
        kept, at, why = [], 0, ""
        for operands, operator in content.operations:
            if operator in SHOW or operator in PAINT:
                strings = operands[0] if operator == b"TJ" else operands
                if operator in SHOW and not any(isinstance(s, (str, bytes)) and len(s) for s in strings):
                    continue
                if at >= len(objects) or objects[at][0] != (operator in SHOW):
                    why = "objects do not match"
                    break
                k, at = at, at + 1
                if not (owner.get(k) == i if objects[k][0] else belongs(i, objects[k][2])):
                    if operator in PAINT:
                        kept.append(([], b"n"))
                    continue
                if operator in PAINT:
                    bottom, top = min(bottom, objects[k][2][1]), max(top, objects[k][2][3])
            kept.append((operands, operator))
        if not why and at != len(objects):
            why = "objects left"
        if why:
            writer.remove_page(len(writer.pages) - 1)
            out.append((t, "", why, "", ""))
            continue
        content.operations = kept
        caption = f"Table {t}. {made_up_caption(rnd)}"
        lines = [made_up_sentence(rnd) for _ in range(3)]
        above = line(caption, x0, top + 9, 10) if captions else ""
        below = "".join(line(s, x0, bottom - 30 - 14 * n, 11) for n, s in enumerate(lines))
        new[NameObject("/Contents")] = stream(b"q " + above.encode() + b" Q q\n" + content.get_data() + b"\nQ q "
                                              + below.encode() + b" Q")
        resources = DictionaryObject(new["/Resources"].get_object())
        fonts = DictionaryObject(resources.get("/Font", DictionaryObject()).get_object())
        fonts[NameObject("/MTfill")] = font
        resources[NameObject("/Font")] = fonts
        new[NameObject("/Resources")] = resources
        size = RectangleObject((0, min(0, bottom - 90), max(width, x0 + 360), max(height, top + 50)))
        new.mediabox = size
        new.cropbox = size
        text = "".join(text for k, (_, text, _) in enumerate(objects) if owner.get(k) == i)
        out.append((t, len(writer.pages), "", text, (caption if captions else "") + "".join(lines)))
    data = io.BytesIO()
    writer.write(data)
    return data.getvalue(), out


def pages(folder):
    """FOLDER/caption and FOLDER/no_caption; -> {form: tables with a page}"""
    import pypdfium2

    def characters(text):
        return Counter(re.sub(r"[\s\ufffe\u00ad]", "", unicodedata.normalize("NFKC", text or "")))

    made = Counter()
    for form in ("caption", "no_caption"):
        (folder / form).mkdir(exist_ok=True)
        with open(folder / form / "pages.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["pdf", "table", "page", "note", "lost", "added"])       # characters lost or added on the way
            for pdf in sorted((folder / "as_is").glob("*.pdf")):
                data, tables = make_pages(pdf, form == "caption")
                (folder / form / pdf.name).write_bytes(data)
                doc = pypdfium2.PdfDocument(data)
                for t, page, why, text, added in tables:
                    if why:
                        w.writerow([pdf.stem, t, "", why, "", ""])
                        continue
                    made[form] += 1
                    now = characters(doc[page - 1].get_textpage().get_text_range()) - characters(added)
                    was = characters(text)
                    w.writerow([pdf.stem, t, page, "", sum((was - now).values()), sum((now - was).values())])
    return made


# --- the comparison ---------------------------------------------------------------------

def truth(folder):
    """{(pdf, number of the table): cells}"""
    out = {}
    for path in sorted((folder / "as_is").glob("*.json")):
        tables = [x["data"] for x in json.loads(path.read_text(encoding="utf-8")) if x["type"] == "table"]
        for t, source in enumerate(tables, 1):
            out[path.stem, str(t)] = [dict(c, role="body", page="") for c in latex_cells.cells(source)]
    return out


def page_of(folder, form):
    return {(r["pdf"], r["table"]): int(r["page"]) for r in read_csv(folder / form / "pages.csv") if r["page"]}


def left_out(folder, tables):
    """{table: why it counts for no tool}"""
    import pypdfium2
    where, out, norm = page_of(folder, "caption"), {}, tables_vs_xml.norm
    for key, cells in tables.items():
        if key not in where:
            out[key] = "no page"
            continue
        doc = pypdfium2.PdfDocument(folder / "caption" / f"{key[0]}.pdf")
        have = Counter(norm(doc[where[key] - 1].get_textpage().get_text_range()))
        doc.close()
        want = Counter("".join(norm(c["text"]) for c in cells))
        share = sum((want - have).values()) / max(1, sum(want.values()))
        if share > LOST:
            out[key] = f"{share:.0%} of its characters are not on the page"
    return out


def tables_of(folder, form, tool, name):
    """[(page, cells)] of one PDF"""
    path = folder / "out" / form / tool / name
    if tool == "grobid":
        path = Path(f"{path}.xml")
        if not path.exists():
            return []
        _, tables = other_tools.grobid(path)
        figures = [f for f in ET.parse(path).getroot().iter(other_tools.TEI + "figure") if f.get("type") == "table"]
        assert len(figures) == len(tables), path
        return [(int((f.get("coords") or "0").split(",")[0]), cells) for f, (_, cells) in zip(figures, tables) if cells]
    path = Path(f"{path}.json")
    if not path.exists():
        return []
    _, tables = getattr(other_tools, tool)(path)
    return [(int(cells[0]["page"] or 0), cells) for _, cells in tables if cells]


def tables_of_methodtrace(folder, form):
    """{pdf: [(page, cells)]}"""
    tables = defaultdict(lambda: defaultdict(list))
    for r in read_csv(folder / "out" / form / "methodtrace" / "tables.csv"):
        if r["role"] != "note":
            tables[r["paper_id"]][r["table"], r["page"]].append(r)
    return {name: [(int(page or 0), cells) for (_, page), cells in t.items()] for name, t in tables.items()}


def first_column(cells, texts=None):
    """(the cells with each heading that is alone in its row in column 1, the
    texts of these headings); texts: those of the truth, for the cells of a tool"""
    norm, rows = tables_vs_xml.norm, defaultdict(list)
    for c in cells:
        if norm(c["text"]):
            rows[c["page"], int(c["row"])].append(c)
    alone = {id(row[0]) for row in rows.values() if len(row) == 1 and
             (row[0]["col_span"] > 1 if texts is None else norm(row[0]["text"]) in texts)}
    return ([dict(c, col=1) if id(c) in alone else c for c in cells],
            {norm(c["text"]) for c in cells if id(c) in alone})


def measure(cells, found):
    """What a tool has of one table: counts, and how much of the grid is right."""
    norm = tables_vs_xml.norm

    def texts(some, form):
        return Counter(form(c["text"]) for c in some if len(norm(c["text"])) >= 2)
    want, have = texts(cells, norm), texts(found, norm)
    signs = texts(cells, other_tools.with_signs) & texts(found, other_tools.with_signs)
    placed, headings = first_column(cells)
    grid = tables_vs_xml.same_grid(placed, first_column(found, headings)[0]) if found else 0
    return dict(found=bool(found), cells=sum(want.values()), shown=sum(have.values()),
                both=sum((want & have).values()), signs=sum(signs.values()),
                large=len(cells) >= tables_vs_xml.MIN_CELLS, right=grid >= tables_vs_xml.RIGHT)


def score(folder, form, tool, tables, out):
    """{table: measure()}; out: the tables that are left out"""
    where = {} if form == "as_is" else page_of(folder, form)
    mine = tables_of_methodtrace(folder, form) if tool == "methodtrace" else None
    result = {}
    for name in sorted({name for name, _ in tables}):
        got = mine.get(name, []) if mine is not None else tables_of(folder, form, tool, name)
        got = [(page, [dict(c, text=TAG.sub("", c["text"])) for c in cells]) for page, cells in got]
        here = {key: cells for key, cells in tables.items() if key[0] == name}
        if form == "as_is":
            # the tables left out come last: of two equal ones a counted one is taken
            keys = sorted(here, key=lambda key: key in out)
            belongs = other_tools.matched({key: here[key] for key in keys}, [cells for _, cells in got])
        else:
            belongs = {key: [dict(c, page=n) for n, (page, cells) in enumerate(got) if page == where.get(key)
                             for c in cells] for key in here}
        for key, cells in here.items():
            if key not in out:
                result[key] = measure(cells, belongs.get(key, []))
    return result


def values(rows):
    def share(a, b):
        return 100 * a / b if b else None
    total = {k: sum(r[k] for r in rows) for k in ("found", "cells", "shown", "both", "signs")}
    large = [r for r in rows if r["large"]]
    return dict(tables_found=share(total["found"], len(rows)), cells_found=share(total["both"], total["cells"]),
                cells_found_signs=share(total["signs"], total["cells"]),
                cells_right=share(total["both"], total["shown"]),
                grid_right=share(sum(r["right"] for r in large), len(large)))


def interval(rows, first=None):
    """{measure: (low, high)} of the values, or of their differences from first"""
    def by_pdf(results):
        out = defaultdict(list)
        for (name, _), r in results.items():
            out[name].append(r)
        return out
    here, other = by_pdf(rows), by_pdf(first or {})
    rnd, names, drawn = random.Random(1), sorted(here), defaultdict(list)
    for _ in range(DRAWS):
        draw = rnd.choices(names, k=len(names))
        now = values([r for name in draw for r in here[name]])
        base = values([r for name in draw for r in other[name]]) if first else {}
        for m, v in now.items():
            if v is not None and (not first or base[m] is not None):
                drawn[m].append(v - base[m] if first else v)
    return {m: (sorted(v)[DRAWS // 40], sorted(v)[-DRAWS // 40]) for m, v in drawn.items() if len(v) == DRAWS}


def compare(folder):
    """Writes FOLDER/summary.csv; -> (its rows, the tables left out)"""
    tables = truth(folder)
    out = left_out(folder, tables)
    rows = []
    for form, title in FORMS.items():
        results = {tool: score(folder, form, tool, tables, out) for tool in TOOLS}
        by_three = {key for key in results["methodtrace"]
                    if all(results[tool][key]["found"] for tool in TOOLS if tool != "grobid")}
        for over, keep in (("all tables", None), ("tables found by MethodTrace, Docling and PyMuPDF4LLM", by_three)):
            kept = {tool: {k: r for k, r in results[tool].items() if keep is None or k in keep} for tool in TOOLS}
            if not kept["methodtrace"]:
                continue
            base = values(list(kept["methodtrace"].values()))
            for tool, name in TOOLS.items():
                now, ends = values(list(kept[tool].values())), interval(kept[tool])
                rows += [["pdf-parse-bench", "all", f"{over}; {title}", m, name, "value",
                          *(shown(v) for v in (now[m], *ends[m]))] for m in MEASURES if m in ends]
                if tool != "methodtrace":
                    ends = interval(kept[tool], kept["methodtrace"])
                    rows += [["pdf-parse-bench", "all", f"{over}; {title}", m, name, "difference from MethodTrace",
                              *(shown(v, "+") for v in (now[m] - base[m], *ends[m]))] for m in MEASURES if m in ends]
    with open(folder / "summary.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dataset", "field", "over", "measure", "tool", "kind", "value", "low", "high"])
        w.writerows(rows)
    return rows, out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["fetch", "pages", "compare"])
    ap.add_argument("folder", type=Path)
    a = ap.parse_args(argv)
    if a.command == "fetch":
        print(f"{fetch(a.folder)} PDFs: {a.folder / 'as_is'}")
    elif a.command == "pages":
        print(", ".join(f"{form}: {n} tables" for form, n in pages(a.folder).items()))
    else:
        rows, out = compare(a.folder)
        for (name, t), why in out.items():
            print(f"left out: {name} table {t}: {why}")
        print(f"{len(rows)} values: {a.folder / 'summary.csv'}")


if __name__ == "__main__":
    main()
