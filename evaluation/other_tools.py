"""MethodTrace and other PDF readers against the XML of the same papers.

    python evaluation/other_tools.py convert grobid|docling|pymupdf4llm|text FOLDER OUT
    python evaluation/other_tools.py compare SAMPLE.csv XML_RUN NAME=RUN [NAME=RUN ...] --out FOLDER [--jobs 4]

convert writes the output of another tool in the form of a batch run, so
that all are measured by the same code: OUT/sentences/PAPER.csv (part,
is_heading, sentence: one row per paragraph) and OUT/tables.csv. FOLDER has
- grobid: PAPER.xml, the TEI of processFulltextDocument;
- docling: PAPER.json, DoclingDocument.export_to_dict();
- pymupdf4llm: PAPER.json, pymupdf4llm.to_json();
- text: PAPER.pdf, read here with pypdfium2 page by page: every character
  in the order of the file, no headings and no tables.
The tool's own headings, paragraphs and cells are taken as they are. part is
"other" for running text, "references" and "tables_figures" (also page
headers and footnotes) for what the tool sets apart. Two things are put right
for Docling: it sometimes makes the caption the first row of the table
("Table 1. Patients" over all columns), which is a caption here; and it does
not mark the first cell of a heading row ("Variables") as a heading: a row
with a marked cell is a heading row, as a row of <thead> is in the XML.

compare measures each run against XML_RUN (batch with --sentences --tables).
SAMPLE.csv is that of corpus/draw_years.py (paper_id, journal, weight). A
paper that a run does not have counts as one of which nothing was found.

Texts are compared by their letters alone (NFKC, small): tools differ in
where they set a space ("SpO 2", "treatment- related") and a citation
number, and neither should count. Running text is every part but
references and tables_figures.
- text_found: share of the letters of the XML's running text inside a run of
  RUN letters that the tool's text has anywhere;
- text_in_xml: share of the letters of the tool's running text inside a run
  that the XML has anywhere (page headers, licence lines and the like are
  what it lacks);
- in_order: of the runs that stand once in both texts (one is taken every
  RUN letters of the XML's running text), the share in the longest series
  that has the order of the XML;
- headings_found: the XML's headings that are headings of the tool, as in
  structure_vs_xml.py; headings_right: of the tool's headings from the first
  to the last that the XML has too, the share that the XML has. (The XML
  lacks those of a title page: "Abstract", "Received 3 May".) A number before
  a heading is left out; headings_right_all: the same for all headings of
  the tool. The ends that headings_right leaves out also hold real errors,
  such as an author's name read as a heading;
- tables_found, cells_found, cells_placed, grid_right: as in
  tables_vs_xml.py, with two differences. Tables are matched by their words,
  not by their number, for a tool can read a table well and miss its caption:
  each table of the tool goes to the XML table that has most of its words,
  if that has half of them (so the parts of a table on several pages come
  together). And the shares are over the cells and tables of ALL numbered
  tables of the XML: a tool must not gain by missing a difficult table.
  cells_placed needs to know which cells are headings of a column; GROBID
  and PyMuPDF4LLM do not say. Texts of cells are compared with their digits, but without
  spaces and signs ("1.23" is "123");
- cells_found_signs: cells_found with the decimal point, minus, plus-minus and
  the signs for less and more kept;
- cells_right: of the tool's body cells, the share that the XML table has
  too (as a body or a heading cell, each cell counted once). The cells of a
  table that is not in the XML count as wrong; a table that the XML has without a
  number is left out;
- tables_right: of the tool's tables, the share that belongs to a numbered
  table of the XML, again without those that the XML has without a number.
The text and heading measures are means over papers, the others pooled;
weights and intervals are those of pdf_xml_report.py. differences.csv has the
difference of each run from the first one: for the means on the papers that
both have, for the others between the two shares.

These measures and the XML reader are MethodTrace's own, and its rules were
written with such comparisons on other papers.
"""
import argparse
import bisect
import contextlib
import csv
import json
import math
import re
import statistics
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "evaluation"), str(ROOT / "src")]
import tables_vs_xml  # noqa: E402
from pdf_xml_report import MIN_UNITS, _t_quantile, by_paper, estimate, read_csv, table  # noqa: E402
from structure_vs_xml import NOT_HEADINGS  # noqa: E402
from table_grid import label_cells  # noqa: E402

RUN = 25                # letters: about five words
NOT_RUNNING = {"references", "tables_figures"}
MEANS = ["text_found", "text_in_xml", "in_order", "headings_found", "headings_right", "headings_right_all"]
TABLES = ["tables_found", "tables_right", "cells_found", "cells_found_signs", "cells_right", "cells_placed",
          "grid_right"]
CELL_COLUMNS = ["paper_id", "table", "page", "row", "col", "row_span", "col_span", "role",
                "header", "row_group", "row_label", "text", "caption", "table_check"]
WORD = re.compile(r"[^\W_]+")
CAPTION = re.compile(r"\s*T\s?A\s?B\s?L\s?E\s*[A-Z]?\d", re.I)     # also "TA B L E 1"
SAME = str.maketrans({"\u2206": "\u0394"})       # the increment sign and Delta look the same


# --- the output of another tool ----------------------------------------------------

def cell(row, col, text, header=False, row_span=1, col_span=1, page=""):
    return dict(page=page, row=row, col=col, row_span=row_span, col_span=col_span,
                role="header" if header else "body", text=" ".join((text or "").split()))


TEI = "{http://www.tei-c.org/ns/1.0}"


def grobid(path):
    """([(part, is heading, text)], [(caption, cells)]) of a TEI file."""
    root = ET.parse(path).getroot()
    rows, tables = [], []

    def text(el):
        return " ".join("".join(el.itertext()).split()) if el is not None else ""

    def figure(fig):
        caption = " ".join([text(fig.find(TEI + "head")), text(fig.find(TEI + "figDesc"))])
        rows.append(("tables_figures", False, caption))
        rows.extend(("tables_figures", False, text(note)) for note in fig.iter(TEI + "note"))
        if fig.get("type") != "table":
            return
        cells = []
        for r, row in enumerate(fig.iter(TEI + "row"), 1):
            col = 1
            for c in row.iter(TEI + "cell"):
                span = int(c.get("cols") or 1)
                cells.append(cell(r, col, text(c), col_span=span))
                col += span
            rows.append(("tables_figures", False, text(row)))
        tables.append((caption, cells))

    def walk(el, part):
        for child in el:
            tag = child.tag.replace(TEI, "")
            if tag == "figure":
                figure(child)
            elif tag == "head":
                rows.append((part, True, text(child)))
            elif tag == "note":
                rows.append(("tables_figures", False, text(child)))
            elif tag == "listBibl":
                rows.extend(("references", False, text(ref)) for ref in child)
            elif tag in ("div", "body", "back"):
                walk(child, part)
            elif tag != "listOrg":      # the funders again, as data
                rows.append((part, False, text(child)))

    rows.append(("title", False, text(root.find(f".//{TEI}titleStmt/{TEI}title"))))
    abstract = root.find(f".//{TEI}profileDesc/{TEI}abstract")
    if abstract is not None:
        walk(abstract, "abstract")
    keywords = root.find(f".//{TEI}profileDesc/{TEI}textClass/{TEI}keywords")
    rows.append(("abstract", False, text(keywords)))
    for part in ("body", "back"):
        el = root.find(f"{TEI}text/{TEI}{part}")
        if el is not None:
            walk(el, "other")
    return [r for r in rows if r[2]], tables


def docling(path):
    """The same of a DoclingDocument as JSON, in its reading order."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    rows, tables, seen = [], [], set()
    apart = {"caption", "footnote", "page_header", "page_footer"}

    def item(ref):
        _, kind, n = ref["$ref"].split("/")
        return kind, doc[kind][int(n)]

    def walk(refs):
        for ref in refs:
            if ref["$ref"] in seen:
                continue
            seen.add(ref["$ref"])
            kind, it = item(ref)
            if kind == "texts":
                part = "tables_figures" if it["label"] in apart else "other"
                rows.append((part, it["label"] in ("title", "section_header"), it["text"]))
            elif kind == "tables":
                caption = " ".join(item(c)[1]["text"] for c in it["captions"])
                page = it["prov"][0]["page_no"] if it["prov"] else ""
                cells = [cell(c["start_row_offset_idx"] + 1, c["start_col_offset_idx"] + 1, c["text"],
                              c["column_header"], c["row_span"], c["col_span"], page)
                         for c in it["data"]["table_cells"]]
                heading_rows = {c["row"] for c in cells if c["role"] == "header"}
                cells = [dict(c, role="header" if c["row"] in heading_rows else "body") for c in cells]
                rows.extend(("tables_figures", False, c["text"]) for c in cells)
                top = [c for c in cells if c["row"] == 1]
                if len(top) == 1 and top[0]["col_span"] > 1 and CAPTION.match(top[0]["text"]):
                    caption = caption or top[0]["text"]
                    cells = [dict(c, row=c["row"] - 1) for c in cells if c["row"] > 1]
                # the grid is read row by row; Docling does not always give the cells so
                tables.append((caption, sorted(cells, key=lambda c: (c["row"], c["col"]))))
                seen.update(c["$ref"] for c in it["captions"])
                rows.extend(("tables_figures", False, item(c)[1]["text"]) for c in it["captions"])
            walk(it.get("children") or [])

    walk(doc["body"]["children"])
    return rows, tables


def pymupdf4llm(path):
    """The same of PyMuPDF4LLM's JSON, box after box in its order."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    rows, tables = [], []
    apart = {"caption", "footnote", "page-header", "page-footer", "picture"}
    for page in doc["pages"]:
        for box in page["boxes"]:
            kind = box["boxclass"]
            if box["table"]:
                cells = [cell(r, c, text, page=page["page_number"])
                         for r, row in enumerate(box["table"]["extract"], 1)
                         for c, text in enumerate(row, 1) if (text or "").strip()]
                rows.extend(("tables_figures", False, c["text"]) for c in cells)
                tables.append(("", cells))
                continue
            text = " ".join("".join(span["text"] for span in line["spans"]) for line in box["textlines"] or [])
            rows.append(("tables_figures" if kind in apart else "other", kind in ("title", "section-header"), text))
    return rows, tables


def plain(path):
    """The text of a PDF as pypdfium2 gives it, a row for each page."""
    import pypdfium2 as pdfium
    rows = []
    with contextlib.closing(pdfium.PdfDocument(str(path))) as pdf:
        for page in pdf:
            with contextlib.closing(page), contextlib.closing(page.get_textpage()) as text:
                rows.append(("other", False, text.get_text_range()))
    return rows, []


READERS = {"grobid": (grobid, "*.xml"), "docling": (docling, "*.json"),
           "pymupdf4llm": (pymupdf4llm, "*.json"), "text": (plain, "*.pdf")}


def convert(kind, folder, out):
    """Write the runs' files; -> how many papers."""
    read, pattern = READERS[kind]
    (out / "sentences").mkdir(parents=True, exist_ok=True)
    paths = sorted(Path(folder).glob(pattern))
    with open(out / "tables.csv", "w", encoding="utf-8-sig", newline="") as f:
        cells_out = csv.DictWriter(f, CELL_COLUMNS, restval="")
        cells_out.writeheader()
        for path in paths:
            rows, tables = read(path)
            with open(out / "sentences" / f"{path.stem}.csv", "w", encoding="utf-8-sig", newline="") as g:
                w = csv.writer(g)
                w.writerow(["part", "is_heading", "sentence"])
                w.writerows(r for r in rows if r[2].strip())
            for n, (caption, cells) in enumerate(tables, 1):
                for c in label_cells(cells):
                    cells_out.writerow(dict(c, paper_id=path.stem, table=f"no. {n}", caption=caption))
    return len(paths)


# --- one paper -----------------------------------------------------------------------

def letters(text):
    return "".join(ch for ch in unicodedata.normalize("NFKC", text).lower() if ch.isalpha())


def heading(text):
    words = WORD.findall(unicodedata.normalize("NFKC", text).lower())
    while words and words[0].isdigit():
        words = words[1:]
    return "".join(words)


def read_text(path):
    """(letters, is running text for each letter, {heading: part}, titles)."""
    text, running, headings, titles = [], [], {}, set()
    if path.exists():
        for row in read_csv(path):
            found = letters(row["sentence"])
            text.append(found)
            is_heading = row["is_heading"] == "True"
            running.extend([row["part"] not in NOT_RUNNING and not is_heading] * len(found))
            name = heading(row["sentence"])
            if name and is_heading:
                headings.setdefault(name, row["part"])
            elif name and row["part"] == "title":
                titles.add(name)
    return "".join(text), running, headings, titles


def runs_of(text):
    return {text[i:i + RUN] for i in range(len(text) - RUN + 1)}


def covered(text, running, other):
    """(letters of running text inside a run that other has, letters of running text)"""
    have, end, inside = runs_of(other), 0, 0
    for i in range(len(text) - RUN + 1):
        if text[i:i + RUN] in have:
            start = max(i, end)
            end = i + RUN
            inside += sum(running[start:end])
    return inside, sum(running)


def in_order(text, running, other):
    """(runs in the longest series with the same order, runs that stand once in both), or None"""
    once, twice = {}, set()
    for i in range(len(other) - RUN + 1):
        run = other[i:i + RUN]
        if run in once:
            twice.add(run)
        once[run] = i
    count = Counter(text[i:i + RUN] for i in range(len(text) - RUN + 1))
    places = [once[text[i:i + RUN]] for i in range(0, len(text) - RUN + 1, RUN)
              if running[i] and count[text[i:i + RUN]] == 1
              and text[i:i + RUN] in once and text[i:i + RUN] not in twice]
    ends = []       # of the series of each length
    for p in places:
        k = bisect.bisect_left(ends, p)
        ends[k:k + 1] = [p]
    return (len(ends), len(places)) if places else None


def text_measures(xml_file, tool_file):
    """{measure: (y, x)}, means as (share, 1)"""
    xt, xr, xh, titles = read_text(xml_file)
    tt, tr, th, _ = read_text(tool_file)
    out = {}
    for name, (y, x) in (("text_found", covered(xt, xr, tt)), ("text_in_xml", covered(tt, tr, xt)),
                         ("in_order", in_order(xt, xr, tt) or (0, 0))):
        if x:
            out[name] = (y / x, 1)
    want = {h for h, part in xh.items() if part not in NOT_HEADINGS}
    if want:
        out["headings_found"] = (len(want & th.keys()) / len(want), 1)
    right = [h in xh or h in titles for h in th]
    if right:
        out["headings_right_all"] = (sum(right) / len(right), 1)
    if any(right):
        between = right[right.index(True):len(right) - right[::-1].index(True)]
        out["headings_right"] = (sum(between) / len(between), 1)
    return out


def words_of(cells):
    return Counter(w for c in cells for w in WORD.findall(unicodedata.normalize("NFKC", c["text"]).lower()))


def matched(xml_tables, tool_tables):
    """{key of an XML table: the cells of the tool's tables that belong to it}"""
    want, out = {key: words_of(cells) for key, cells in xml_tables.items()}, defaultdict(list)
    for cells in tool_tables:
        words = words_of(cells)
        shared = {key: sum((words & w).values()) for key, w in want.items()}
        best = max(shared, key=shared.get, default=None)
        if best and shared[best] and 2 * shared[best] >= sum(words.values()):
            part = len(out[best])       # parts keep their places apart, as the pages of a table do
            out[best] += [dict(c, page=part) for c in cells]
    return out


def same_signs(c):
    return dict(c, **{k: c[k].translate(SAME) for k in ("text", "header", "row_label")})


def tables_of(path):
    """{paper: [the cells of each table (on each page)]}"""
    out = defaultdict(lambda: defaultdict(list))
    for c in read_csv(path):
        out[c["paper_id"]][c["table"], c["page"]].append(same_signs(c))
    return {pid: list(tables.values()) for pid, tables in out.items()}


def table_measures(xml_tables, tool_tables, headers=True):
    """{measure: (y, x)}; headers: the tool says which cells are column headings"""
    got, _ = tables_vs_xml.compare(xml_tables, matched(xml_tables, tool_tables))
    out = {}
    if got["xml_tables"]:
        out["tables_found"] = (got["pdf_tables"], got["xml_tables"])
    if got["xml_cells"]:
        out["cells_found"] = (got["found"], got["xml_cells"])
        if headers:
            out["cells_placed"] = (got["placed"], got["xml_cells"])
    large = sum(sum(c["role"] == "body" for c in cells) >= tables_vs_xml.MIN_CELLS for cells in xml_tables.values())
    if large:
        out["grid_right"] = (got["right tables"], large)
    return out


def with_signs(text):
    """Like tables_vs_xml.norm, but with the signs that change a number."""
    text = tables_vs_xml.DASHES.sub("-", unicodedata.normalize("NFKC", text).lower())
    return re.sub(r"[^\w.<>\u2264\u2265\u00b1-]+", "", re.sub("[\u00b7\u22c5]", ".", text))


def precision_measures(xml_tables, unnumbered, tool_tables):
    """{measure: (y, x)}: cells_found_signs, and what the tool has that the
    XML has not. unnumbered: {name: cells} of the XML's other tables."""
    norm = tables_vs_xml.norm

    def texts(cells, roles=("body",)):
        return Counter(norm(c["text"]) for c in cells if c["role"] in roles and len(norm(c["text"])) >= 2)

    belong = matched(xml_tables, tool_tables)
    cells = found = right = 0
    for key, xml_cells in xml_tables.items():
        have = {with_signs(c["text"]) for c in belong.get(key, []) if c["role"] == "body"}
        want = [with_signs(c["text"]) for c in xml_cells if c["role"] == "body" and len(norm(c["text"])) >= 2]
        cells += len(want)
        found += sum(text in have for text in want)
        right += sum((texts(belong.get(key, [])) & texts(xml_cells, ("body", "header"))).values())
    known = [bool(matched(xml_tables, [table])) for table in tool_tables]
    counted = [(table, ok) for table, ok in zip(tool_tables, known) if ok or not matched(unnumbered, [table])]
    shown_cells = sum(sum(texts(table).values()) for table, _ in counted)
    out = {}
    if cells:
        out["cells_found_signs"] = (found, cells)
    if shown_cells:
        out["cells_right"] = (right, shown_cells)
    if counted:
        out["tables_right"] = (sum(ok for _, ok in counted), len(counted))
    return out


def _text(args):
    return text_measures(*args)


# --- the comparison ---------------------------------------------------------------------

def compare(sample, xml_run, runs, jobs=1):
    """{name: {paper: {measure: (y, x)}}}"""
    ids = [r["paper_id"] for r in sample]
    xml_run = Path(xml_run)
    missing = [i for i in ids if not (xml_run / "sentences" / f"{i}.csv").exists()]
    if missing:
        sys.exit(f"{len(missing)} papers of the sample are not in {xml_run}: {', '.join(missing[:5])}")
    xml_tables = {i: {key: [same_signs(c) for c in cells] for key, cells in tables.items()}
                  for i, tables in by_paper(xml_run / "tables.csv").items()}
    unnumbered = defaultdict(lambda: defaultdict(list))
    for c in read_csv(xml_run / "tables.csv"):
        if not tables_vs_xml.table_key(c["table"]):
            unnumbered[c["paper_id"]][c["table"]].append(same_signs(c))
    out = {}
    for name, run in runs.items():
        todo = [(xml_run / "sentences" / f"{i}.csv", Path(run) / "sentences" / f"{i}.csv") for i in ids]
        if jobs > 1:
            with Pool(jobs) as pool:
                found = pool.map(_text, todo, chunksize=2)
        else:
            found = [_text(t) for t in todo]
        tool_tables = tables_of(Path(run) / "tables.csv")
        headers = any(c["role"] == "header" for tables in tool_tables.values() for cells in tables for c in cells)
        for i, measures in zip(ids, found):
            measures.update(table_measures(xml_tables.get(i, {}), tool_tables.get(i, []), headers))
            measures.update(precision_measures(xml_tables.get(i, {}), unnumbered.get(i, {}), tool_tables.get(i, [])))
        out[name] = dict(zip(ids, found))
    return out


def share_difference(rows):
    """The weighted share y / x minus the share of the first run, with its 95%
    interval; rows: (y, x, y of the first run, its x, weight, unit). The
    variance is linearised as in pdf_xml_report.estimate, but each share
    has its own denominator: tools show different numbers of cells."""
    a, b = (sum(r[4] * r[k] for r in rows) for k in (1, 3))
    first, second = sum(r[4] * r[0] for r in rows) / a, sum(r[4] * r[2] for r in rows) / b
    parts, of_a, of_b = defaultdict(float), defaultdict(float), defaultdict(float)
    for ya, xa, yb, xb, w, unit in rows:
        parts[unit] += w * (ya - first * xa) / a - w * (yb - second * xb) / b
        of_a[unit] += w * xa / a
        of_b[unit] += w * xb / b
    value, g = first - second, len(parts)
    if min(1 / sum(s * s for s in of.values()) for of in (of_a, of_b)) < MIN_UNITS - 1e-9:
        return dict(value=value, low=None, high=None, units=g)
    half = _t_quantile(g - 1) * math.sqrt(g / (g - 1) * sum(u * u for u in parts.values()))
    return dict(value=value, low=max(-1.0, value - half), high=min(1.0, value + half), units=g)


def summarise(sample, measures, measure, first=None):
    """The estimate over the papers with the measure, or None. first: the
    measures of another run; the estimate is then of the difference: for a mean
    on the papers that both have (all but a few: a run without a heading has
    no headings_right), for the others between the two shares."""
    rows = []
    for r in sample:
        a = measures[r["paper_id"]].get(measure)
        b = first[r["paper_id"]].get(measure) if first else (0, 0)
        if measure in TABLES and first:
            a, b = (a or (0, 0), b or (0, 0)) if a or b else (None, None)
        if a and b:
            rows.append((*a, *b, float(r.get("weight") or 1), r.get("journal") or r["paper_id"], r["paper_id"]))
    if not any(r[1] for r in rows) or first and not any(r[3] for r in rows):
        return None
    got = [share_difference([(*r[:5], r[k]) for r in rows]) if first else
           estimate([(r[0], r[1], r[4], r[k]) for r in rows]) for k in (5, 6)]
    e = got[0] if got[0]["low"] is not None else dict(got[1], star="*")
    each = [y / x - (yb / xb if first else 0) for y, x, yb, xb, *_ in rows if x and (xb or not first)]
    return dict(e, papers=len(rows), median=statistics.median(each) if each else None)


def shown(e, difference=False):
    if e is None:
        return "-"
    sign = "+" if difference else ""
    interval = "" if e["low"] is None else f" ({100 * e['low']:{sign}.1f} to {100 * e['high']:{sign}.1f}){e.get('star', '')}"
    return f"{100 * e['value']:{sign}.1f}{interval}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("convert")
    c.add_argument("tool", choices=READERS)
    c.add_argument("folder", type=Path)
    c.add_argument("out", type=Path)
    c = sub.add_parser("compare")
    c.add_argument("sample")
    c.add_argument("xml_run")
    c.add_argument("runs", nargs="+", metavar="NAME=RUN")
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    if a.command == "convert":
        print(f"{convert(a.tool, a.folder, a.out)} papers: {a.out}")
        return
    wrong = [r for r in a.runs if not all(r.partition("="))]
    if wrong:
        ap.error(f"a run is NAME=RUN, not {wrong[0]!r}")
    sample = read_csv(a.sample)
    runs = dict(r.partition("=")[::2] for r in a.runs)
    found = compare(sample, a.xml_run, runs, a.jobs)
    names, first = list(runs), next(iter(runs))
    a.out.mkdir(parents=True, exist_ok=True)
    with open(a.out / "papers.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["paper_id", "tool", *(f"{m} {k}" for m in MEANS + TABLES for k in ("y", "x"))])
        for name in names:
            w.writerows([i, name, *(v for m in MEANS + TABLES for v in ms.get(m, ("", "")))]
                        for i, ms in found[name].items())
    text = []
    for title, file, base in (("Each tool", "summary.csv", None),
                              (f"Difference from {first}", "differences.csv", found[first])):
        shows = [n for n in names if base is None or n != first]
        with open(a.out / file, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["measure", "tool", "papers", "value", "low", "high", "units", "median"])
            rows = []
            for m in MEANS + TABLES:
                got = {n: summarise(sample, found[n], m, base) for n in shows}
                rows.append([m, *(shown(got[n], base is not None) for n in shows)])
                for n, e in got.items():
                    if e:
                        w.writerow([m, n, e["papers"], f"{e['value']:.4f}",
                                    *("" if e[k] is None else f"{e[k]:.4f}" for k in ("low", "high")),
                                    "papers" if e.get("star") else "journals",
                                    "" if e["median"] is None else f"{e['median']:.4f}"])
        if shows:
            text += [f"## {title}\n", table(["measure", *shows], rows)]
    (a.out / "report.md").write_text(f"# PDF readers against the XML of {len(sample)} papers\n\n" + "\n".join(text),
                                     encoding="utf-8")
    print(f"{len(sample)} papers, {len(names)} tools: {a.out / 'report.md'}")


if __name__ == "__main__":
    main()
