"""Whole arXiv papers of GroundTeX: MethodTrace, GROBID, Docling and PyMuPDF4LLM.

    python evaluation/arxiv/groundtex.py sample METADATA.jsonl SAMPLE.csv
    python evaluation/arxiv/groundtex.py fetch FOLDER [--set final|development]
    python evaluation/arxiv/groundtex.py compare FOLDER [--jobs 4]

Made for docs/pdf_tools_arxiv.md; evaluation/arxiv/README.md has all steps.

sample draws the papers from the metadata of the dataset: papers under CC BY submitted since
2021, the same number from each of five fields. This is how docs/pdf_tools_arxiv/papers.csv was drawn.

fetch gets the papers of papers.csv at a fixed revision, each out of its
archive: FOLDER/pdf and FOLDER/truth. The PDFs of GroundTeX are tagged, which those of arXiv are
not. A new catalog without the link to the tags is added at the end of each
file; the pages stay as they are.

compare measures the outputs in FOLDER/out/TOOL (see README.md) with other_tools.py. The
truth is written in the form of a batch run first: running text, headings,
references, captions and tables.
- Tabulars with the same table caption (the nearest one on the page) are
  parts of one table. A tabular without a caption "Table N" is not
  asked for and does not count against a tool, as in other_tools.py. The measures
  with_uncaptioned ask for these too, each as a table of its own.
- Display formulas have no printed text in the truth and are left out. So text_in_xml means
  nothing here, nor does cells_placed: the truth has the first row alone as headings.
Different from other_tools.py, the same for the truth and every tool:
1. A section number is also left out if it has letters ("II-A", "Appendix
   B"), since GROBID gives it apart.
2. A run-in head is neither right nor wrong: a heading of a tool of up
   to RUN_IN letters that starts a paragraph which the truth begins in bold or
   italics or with a \\paragraph ("Theorem 1.", "Proof."). Nor is
   "Abstract", which the truth often lacks. The measures
   with_run_in count run-in heads as wrong.
3. A heading that differs only in the spaces or signs of its number
   ("1Introduction") is the same heading.
4. "References" is not asked for and not wrong: GROBID gives the list as a part of its own.
5. A table of a tool can only belong to a table of the truth on the same page (on
   any page if the tool gives none).
The text and heading measures are means over papers; the table measures are over all
cells or tables, and also given as means over papers. The 95%
intervals come from drawing the papers again, the same ones for all tools.
"""
import argparse
import contextlib
import csv
import gzip
import io
import json
import random
import re
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "evaluation" / "arxiv"), str(ROOT / "evaluation"), str(ROOT / "src")]
import latex_cells  # noqa: E402
import other_tools  # noqa: E402
from pdf_xml_report import read_csv  # noqa: E402
from table_grid import label_cells  # noqa: E402

PAPERS = ROOT / "docs" / "pdf_tools_arxiv" / "papers.csv"
URL = "https://huggingface.co/datasets/piushorn/groundtex/resolve/307bd26029582f02f41bff2dfacec6cb16e457e1/"
SEED, DEVELOPMENT, FINAL = 20270102, 6, 20                  # papers from each field
LOOKED_AT = {"2506.08313", "2506.08351"}                    # before the sample was drawn
FIELDS = {"cs": "cs", "math": "math", "stat": "stat-eess", "eess": "stat-eess", "econ": "econ-bio-fin",
          "q-bio": "econ-bio-fin", "q-fin": "econ-bio-fin",
          **dict.fromkeys(("physics", "cond-mat", "quant-ph", "astro-ph", "hep-ph", "hep-th", "hep-ex", "hep-lat",
                           "gr-qc", "nucl-ex", "nucl-th", "nlin", "math-ph"), "physics")}
TOOLS = {"methodtrace": "MethodTrace", "grobid": "GROBID", "docling": "Docling", "pymupdf4llm": "PyMuPDF4LLM",
         "text": "Plain text"}
TEXT = ["text_found", "in_order", "headings_found", "headings_right", "headings_right_all"]
TABLES = ["tables_found", "tables_right", "cells_found", "cells_found_signs", "cells_right", "grid_right"]
DRAWS = 2000


# --- the papers ------------------------------------------------------------------------

def sample(metadata, out):
    """-> {field: papers that could be drawn}"""
    groups = defaultdict(list)
    with (gzip.open if metadata.suffix == ".gz" else open)(metadata, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if ("creativecommons.org/licenses/by/" in r["license"] and r["submitted"] >= "2021"
                    and r["arxiv_id"] not in LOOKED_AT):
                groups[FIELDS[r["categories"].split()[0].split(".")[0]]].append(r)
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["set", "id", "field", "archive"])
        for field in sorted(groups):
            papers = sorted(groups[field], key=lambda r: r["arxiv_id"])
            random.Random(f"{SEED} {field}").shuffle(papers)
            for n, r in enumerate(papers[:DEVELOPMENT + FINAL]):
                w.writerow(["development" if n < DEVELOPMENT else "final", r["arxiv_id"], field, r["archive"]])
    return {field: len(papers) for field, papers in groups.items()}


def part_of(archive, start, size):
    asked = urllib.request.Request(URL + archive, headers={"Range": f"bytes={start}-{start + size - 1}"})
    with urllib.request.urlopen(asked, timeout=120) as r:
        data = r.read(size + 1)
        if r.status != 206 or len(data) != size:
            raise OSError(f"{archive}: not the part that was asked for")
    return data


def without_tags(data):
    """The PDF with a new catalog at its end that has no link to the tags."""
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    ref, catalog, size = reader.trailer.raw_get("/Root"), reader.trailer["/Root"], reader.trailer["/Size"]
    last = int(data[data.rindex(b"startxref") + 9:].split()[0])
    for key in ("/StructTreeRoot", "/MarkInfo"):
        catalog.pop(key, None)
    written = io.BytesIO()
    catalog.write_to_stream(written)
    number, generation = ref.idnum, ref.generation
    body = b"\n%d %d obj\n" % (number, generation) + written.getvalue() + b"\nendobj\n"
    at, table = len(data) + 1, len(data) + len(body)
    if data[last:last + 4] == b"xref":
        end = (b"xref\n%d 1\n%010d %05d n \ntrailer\n<< /Size %d /Root %d %d R /Prev %d >>\n"
               % (number, at, generation, size, number, generation, last))
    else:
        rows = b"".join(b"\x01" + place.to_bytes(6, "big") + b"\0\0" for place in (at, table))
        end = (b"%d 0 obj\n<< /Type /XRef /Size %d /W [1 6 2] /Index [%d 1 %d 1] /Root %d %d R /Prev %d /Length %d >>\n"
               b"stream\n" % (size, size + 1, number, size, number, generation, last, len(rows))
               + rows + b"\nendstream\nendobj\n")
    return data + body + end + b"startxref\n%d\n%%%%EOF\n" % table


def fetch(folder, which="final"):
    """-> how many papers"""
    papers = [r for r in read_csv(PAPERS) if (r["dataset"], r["set"]) == ("GroundTeX", which)]
    for name in ("pdf", "truth"):
        (folder / name).mkdir(parents=True, exist_ok=True)

    def get(r):
        pdf, truth = folder / "pdf" / f"{r['id']}.pdf", folder / "truth" / f"{r['id']}.json"
        if not truth.exists():
            truth.write_bytes(part_of(r["archive"], int(r["truth_start"]), int(r["truth_bytes"])))
        if not pdf.exists():
            pdf.write_bytes(without_tags(part_of(r["archive"], int(r["pdf_start"]), int(r["pdf_bytes"]))))
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(get, papers))
    return len(papers)


# --- headings ----------------------------------------------------------------------------

NUMBER = re.compile(r"\s*(?:(?:appendix|section)\s+)?(?:\d+|[IVXLivxl]+|[A-Za-z])"
                    r"(?:\s?[.\-–]\s?[A-Za-z]?\d{0,2}(?![A-Za-z]))*[.):]*\s+(?=\S)", re.I)
REFERENCES = {"references", "bibliography", "literaturecited", "workscited", "reference"}
RUN_IN = 100


def heading(text):
    """A heading without its number, as its letters and digits."""
    while (m := NUMBER.match(text)) and plain_heading(text[m.end():]):
        text = text[m.end():]
    return plain_heading(text)


def with_number(path):
    """{letters and digits of a heading with its number: as heading() gives it}"""
    return {"".join(c for c in unicodedata.normalize("NFKC", r["sentence"]).lower() if c.isalnum()):
            heading(r["sentence"]) for r in read_csv(path) if r["is_heading"] == "True"} if path.exists() else {}


def headings_to_count(path, truth, run_in):
    """{heading: part} of one paper of a run, by rules 2 to 4. truth: the run
    of the truth; run_in: run-in heads are left out"""
    found, real = plain_read_text(path)[2], plain_read_text(truth / "sentences" / path.name)[2]
    if path.parent.parent != truth:
        whole = with_number(truth / "sentences" / path.name)
        same = {h: whole[x] for x, h in with_number(path).items() if h not in real and x in whole}
        renamed = {}
        for h, part in found.items():
            renamed.setdefault(same.get(h, h), part)
        found = renamed
    starts = (truth / "run_in" / f"{path.stem}.txt").read_text(encoding="utf-8").split("\n") if run_in else []

    def counts(h):
        return h not in REFERENCES and h != "abstract" and (
            h in real or len(h) > RUN_IN or not any(s.startswith(h) for s in starts))
    return {h: part for h, part in found.items() if counts(h)}


# --- the truth in the form of a batch run ---------------------------------------------------

CAPTION = re.compile(r"\s*(?:supplementary\s+|extended\s+data\s+)?(table|tab\.)\s*"
                     r"([A-Z]{0,2}\.?\s?\d+(?:\.\d+)*|[IVXL]+\b)", re.I)
REFERENCES_HEADING = re.compile(r"[\W\dIVX]*(references|bibliography|literature cited|works cited)\W*$", re.I)
FORMULA = re.compile(r"(?<!\\)\$(.+?)(?<!\\)\$", re.S)


def printed(content):
    """The text of a list of contents."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(map(printed, content))
    return content.get("text") or printed(content.get("content", []))


def start_of(content):
    """The start of a paragraph that begins in bold or italics or with a run-in head, or None."""
    first = next((x for x in content or [] if not isinstance(x, str) or x.strip()), None)
    if isinstance(first, dict) and first["label"] in ("bold", "italic", "bold_italic", "section_header"):
        return heading(printed(content)[:300])
    return None


def pieces(content):
    """[(is a run-in head, text)] of a paragraph"""
    out = [[False, ""]]
    for x in content or []:
        if isinstance(x, dict) and x["label"] == "section_header":
            out += [[True, printed(x)], [False, ""]]
        else:
            out[-1][1] += printed(x)
    return [(head, " ".join(text.split())) for head, text in out if text.strip()]


class Table(HTMLParser):
    """The cells of the outer table of some HTML; a table in a cell is its text."""

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.cells, self.depth, self.row, self.col, self.taken, self.now = [], 0, 0, 1, set(), None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table":
            self.depth += 1
        elif self.depth == 1 and tag == "tr":
            self.row += 1
            self.col = 1
        elif self.depth == 1 and tag in ("td", "th"):
            while (self.row, self.col) in self.taken:
                self.col += 1
            rows, cols = int(attrs.get("rowspan") or 1), int(attrs.get("colspan") or 1)
            self.now = dict(row=self.row, col=self.col, row_span=rows, col_span=cols, header=tag == "th", text="")
            self.taken |= {(self.row + i, self.col + j) for i in range(rows) for j in range(cols)}
            self.col += cols
        elif self.now is not None and tag in ("br", "td", "th", "tr"):
            self.now["text"] += " "

    def handle_endtag(self, tag):
        if tag == "table":
            self.depth -= 1
        elif self.depth == 1 and tag in ("td", "th") and self.now is not None:
            self.cells.append(self.now)
            self.now = None

    def handle_data(self, data):
        if self.now is not None:
            self.now["text"] += data


def cells_of(html):
    """The cells with text, with what is printed for the LaTeX between $ and $."""
    out = []
    for c in Table(html).cells:
        text = FORMULA.sub(lambda m: latex_cells.text(m.group(1)), c["text"]).replace("\\$", "$")
        if text.strip():
            out.append(other_tools.cell(c["row"], c["col"], text, c["header"], c["row_span"], c["col_span"]))
    return out


def caption_of(box, captions):
    """The text of the nearest caption: first one above or below, then one beside."""
    def apart(other):
        beside = max(other[0] - box[2], box[0] - other[2], 0)
        return beside > 0, beside + max(other[1] - box[3], box[1] - other[3], 0)
    return min(captions, key=lambda c: apart(c[0]))[1]


def read_truth(path):
    """([(part, is a heading, text)], {(page, caption) or ("", name): cells}, [starts of paragraphs])"""
    rows, tables, starts, in_references, loose = [], defaultdict(list), [], False, 0
    for page in json.loads(path.read_text(encoding="utf-8"))["pages"]:
        captions = [(b["bbox"], printed(b["content"])) for b in page["blocks"]
                    if b["label"] == "caption" and b.get("bbox") and CAPTION.match(printed(b["content"]))]
        for b in page["blocks"]:
            label = b["label"]
            if label == "title":
                rows.append(("title", False, printed(b["content"])))
            elif label == "section_header":
                text = " ".join(printed(b["content"]).split())
                in_references = bool(REFERENCES_HEADING.match(text))
                rows.append(("abstract" if heading(text) == "abstract" else "other", True, text))
            elif label == "text":
                starts.append(start_of(b["content"]))
                part = "references" if in_references else "other"
                # a run-in head gets the part "abstract": right as a heading of a tool, but not asked for
                rows += [("abstract" if head else part, head, text) for head, text in pieces(b["content"])]
            elif label in ("caption", "footnote"):
                rows.append(("tables_figures", False, printed(b["content"])))
            elif label == "code":
                rows.append(("tables_figures", False, b.get("text", "")))
            elif label == "table":
                cells = cells_of(b["html"])
                rows += [("tables_figures", False, c["text"]) for c in cells]
                if b.get("bbox") and captions:
                    key = page["page_no"], caption_of(b["bbox"], captions)
                else:
                    loose += 1
                    key = "", f"Tabular {loose}"
                part = len({c["page"] for c in tables[key]}) + 1
                tables[key] += [dict(c, page=f"{page['page_no']}.{part}") for c in label_cells(cells)]
    return rows, tables, [s for s in starts if s]


def write_truth(folder, out):
    """-> (tables with a caption, tabulars without)"""
    for name in ("sentences", "run_in"):
        (out / name).mkdir(parents=True, exist_ok=True)
    numbered = loose = 0
    with open(out / "tables.csv", "w", encoding="utf-8-sig", newline="") as f:
        cells_out = csv.DictWriter(f, other_tools.CELL_COLUMNS, restval="")
        cells_out.writeheader()
        for path in sorted(folder.glob("*.json")):
            rows, tables, starts = read_truth(path)
            (out / "run_in" / f"{path.stem}.txt").write_text("\n".join(starts), encoding="utf-8")
            with open(out / "sentences" / f"{path.stem}.csv", "w", encoding="utf-8-sig", newline="") as g:
                w = csv.writer(g)
                w.writerow(["part", "is_heading", "sentence"])
                w.writerows(r for r in rows if r[2].strip())
            for n, ((page, caption), cells) in enumerate(tables.items(), 1):
                # numbered here in order, so that "Table A.1" and "Table 1" stay two tables
                name = f"Table {n}" if page != "" else caption
                numbered += page != ""
                loose += page == ""
                cells_out.writerows(dict(c, paper_id=path.stem, table=name, caption=caption) for c in cells)
    return numbered, loose


def pages_of_grobid(tei_folder, run):
    """Write the page of each table into RUN/tables.csv, which convert leaves empty."""
    pages = {}
    for path in tei_folder.glob("*.xml"):
        root, tei = ET.parse(path).getroot(), other_tools.TEI
        figures = [f for part in ("body", "back") for el in root.iterfind(f"{tei}text/{tei}{part}")
                   for f in el.iter(tei + "figure") if f.get("type") == "table"]
        for n, f in enumerate(figures, 1):
            caption = " ".join(" ".join("".join(el.itertext()).split()) if (el := f.find(tei + name)) is not None
                               else "" for name in ("head", "figDesc"))
            pages[path.stem, f"no. {n}"] = (f.get("coords") or "").split(",")[0], caption
    rows = read_csv(run / "tables.csv")
    for r in rows:
        r["page"], caption = pages[r["paper_id"], r["table"]]
        assert caption == r["caption"], (r["paper_id"], r["table"])
    with open(run / "tables.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, other_tools.CELL_COLUMNS)
        w.writeheader()
        w.writerows(rows)


# --- the comparison ---------------------------------------------------------------------

plain_heading, plain_read_text, by_words = other_tools.heading, other_tools.read_text, other_tools.matched


def matched(true_tables, tool_tables):
    """other_tools.matched(), among the tables on the same page"""
    def pages(cells):
        return {str(c["page"]).split(".")[0] for c in cells} - {""}
    groups, out = defaultdict(list), {}
    for cells in tool_tables:
        here = pages(cells)
        groups[tuple(k for k, want in true_tables.items() if not here or here & pages(want))].append(cells)
    for keys, tables in groups.items():
        for key, cells in by_words({k: true_tables[k] for k in keys}, tables).items():
            n = 1 + max((c["page"] for c in out.get(key, [])), default=-1)
            out.setdefault(key, []).extend(dict(c, page=c["page"] + n) for c in cells)
    return out


@contextlib.contextmanager
def rules(truth, headings_alone=False):
    """other_tools.py with the rules above, in this process alone. headings_alone:
    without the text, and with run-in heads counted"""
    def read_text(path):
        text, running, _, titles = plain_read_text(path)
        if headings_alone:
            text, running = "", []
        return text, running, headings_to_count(path, truth, not headings_alone), titles
    other_tools.heading, other_tools.read_text, other_tools.matched = heading, read_text, matched
    try:
        yield
    finally:
        other_tools.heading, other_tools.read_text, other_tools.matched = plain_heading, plain_read_text, by_words


def measured(args):
    """{paper: {measure: (y, x)}} of one run; args: (run of the truth, run, papers)"""
    truth, run, ids = args
    with rules(truth):
        out = other_tools.compare([{"paper_id": i} for i in ids], truth, {"run": run})["run"]
    with rules(truth, headings_alone=True):
        for i in ids:
            found = other_tools.text_measures(truth / "sentences" / f"{i}.csv", run / "sentences" / f"{i}.csv")
            out[i].update({f"{m}_with_run_in": found[m] for m in ("headings_right", "headings_right_all")
                           if m in found})
    every = defaultdict(lambda: defaultdict(list))
    for c in read_csv(truth / "tables.csv"):
        every[c["paper_id"]][c["paper_id"], c["table"]].append(other_tools.same_signs(c))
    tool_tables = other_tools.tables_of(run / "tables.csv")
    with rules(truth):
        for i in ids:
            found = other_tools.table_measures(every.get(i, {}), tool_tables.get(i, []), headers=False)
            out[i].update({f"{m}_with_uncaptioned": pair for m, pair in found.items()})
    return out


def shown(number, sign=""):
    """With one decimal; zero has no sign."""
    text = f"{number:{sign}.1f}"
    return text if float(text) else "0.0"


def value(results, measure, pooled, ids):
    pairs = [results[i][measure] for i in ids if results[i].get(measure, (0, 0))[1]]
    if not pairs:
        return None
    if pooled:
        return 100 * sum(y for y, _ in pairs) / sum(x for _, x in pairs)
    return 100 * sum(y / x for y, x in pairs) / len(pairs)


def estimates(args):
    """Rows of summary.csv. args: ({tool: {paper: {measure: (y, x)}}} with MethodTrace first, papers, field)"""
    results, ids, field = args
    rnd, out, first = random.Random(1), [], next(iter(results.values()))
    draws = [rnd.choices(ids, k=len(ids)) for _ in range(DRAWS)]
    for over, measures, pooled in (
            ("mean over papers", TEXT + ["headings_right_with_run_in", "headings_right_all_with_run_in"], False),
            ("all tables", TABLES + [f"{m}_with_uncaptioned" for m in ("tables_found", "cells_found", "grid_right")],
             True), ("mean over papers", TABLES, False)):
        for name, found in results.items():
            for kind in ("value", "difference from MethodTrace"):
                if kind != "value" and found is first:
                    continue
                for m in measures:
                    def estimate(which):
                        v = value(found, m, pooled, which)
                        base = value(first, m, pooled, which) if kind != "value" else 0
                        return None if v is None or base is None else v - base
                    now = estimate(ids)
                    if now is None:
                        continue
                    drawn = sorted(v for which in draws if (v := estimate(which)) is not None)
                    ends = drawn[int(.025 * len(drawn))], drawn[int(.975 * len(drawn))]
                    out.append(["GroundTeX", field, over, m, name, kind,
                                *(shown(v, "+" if kind != "value" else "") for v in (now, *ends))])
    return out


def compare(folder, jobs=1):
    """Writes FOLDER/runs and FOLDER/summary.csv; -> (its rows, tables with a caption, tabulars without)"""
    runs, truth = folder / "runs", folder / "runs" / "truth"
    counts = write_truth(folder / "truth", truth)
    for tool in TOOLS:
        if tool != "methodtrace":
            other_tools.convert(tool, folder / ("pdf" if tool == "text" else f"out/{tool}"), runs / tool)
    pages_of_grobid(folder / "out" / "grobid", runs / "grobid")
    papers = [r for r in read_csv(PAPERS) if r["dataset"] == "GroundTeX" and (folder / "truth" / f"{r['id']}.json").exists()]
    ids, where = [r["id"] for r in papers], {t: runs / t for t in TOOLS}
    where["methodtrace"] = folder / "out" / "methodtrace"
    fields = {"all": ids}
    for r in papers:
        fields.setdefault(r["field"], []).append(r["id"])
    with ProcessPoolExecutor(jobs) if jobs > 1 else contextlib.nullcontext() as pool:
        each = pool.map if pool else map
        found = dict(zip(TOOLS.values(), each(measured, [(truth, run, ids) for run in where.values()])))
        rows = [row for some in each(estimates, [(found, some, f) for f, some in fields.items()]) for row in some]
    with open(folder / "summary.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dataset", "field", "over", "measure", "tool", "kind", "value", "low", "high"])
        w.writerows(rows)
    return rows, *counts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("sample")
    c.add_argument("metadata", type=Path)
    c.add_argument("out", type=Path)
    c = sub.add_parser("fetch")
    c.add_argument("folder", type=Path)
    c.add_argument("--set", default="final", choices=["final", "development"])
    c = sub.add_parser("compare")
    c.add_argument("folder", type=Path)
    c.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    if a.command == "sample":
        print(", ".join(f"{field}: {n} papers" for field, n in sorted(sample(a.metadata, a.out).items())))
    elif a.command == "fetch":
        print(f"{fetch(a.folder, a.set)} papers: {a.folder}")
    else:
        rows, numbered, loose = compare(a.folder, a.jobs)
        print(f"{numbered} tables, {loose} tabulars without a caption\n{len(rows)} values: {a.folder / 'summary.csv'}")


if __name__ == "__main__":
    main()
