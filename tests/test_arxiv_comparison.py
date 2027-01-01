"""Tests for evaluation/arxiv/ (latex_cells.py, groundtex.py,
run_tool.py, single_tables.py) with made-up tables, papers and PDFs."""
import contextlib
import csv
import email.policy
import http.server
import io
import json
import sys
import tempfile
import threading
import types
from email.parser import BytesParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / d) for d in ("evaluation/arxiv", "evaluation", "tests", "src")]
import groundtex  # noqa: E402
import latex_cells  # noqa: E402
import other_tools  # noqa: E402
import run_tool  # noqa: E402
import single_tables  # noqa: E402
import pypdfium2  # noqa: E402
from make_pdf import make_layout_pdf, make_pdf  # noqa: E402
from pypdf import PdfReader  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def places(cells):
    return [(c["row"], c["col"], c["row_span"], c["col_span"], c["text"]) for c in cells]


# --- the cells of LaTeX --------------------------------------------------------------------
BOOKS = r"""\begin{tabular}{l|cc}
\toprule
\multirow{2}{*}{\textbf{Town}} & \multicolumn{2}{c}{Books} \\ \cmidrule(lr){2-3}
 & Old & New \\ \midrule   % what they have
North & 1.5 $\pm$ 0.2 & 10--12 \\[2pt]
\rowcolor[gray]{0.9} M\"uhle \& Co & \makecell{7\\8} & \textcolor{red}{5\%} \\
\bottomrule
\end{tabular}"""
found = places(latex_cells.cells(BOOKS))
check("latex: spans, heading rows and rules",
      found[:4] == [(1, 1, 2, 1, "Town"), (1, 2, 1, 2, "Books"), (2, 2, 1, 1, "Old"), (2, 3, 1, 1, "New")], found)
check("latex: signs, accents and commands in cells",
      found[4:] == [(3, 1, 1, 1, "North"), (3, 2, 1, 1, "1.5 ± 0.2"), (3, 3, 1, 1, "10\u201312"),
                    (4, 1, 1, 1, "Mühle & Co"), (4, 2, 1, 1, "7 8"), (4, 3, 1, 1, "5%")], found)
check("latex: a tabular with a width, and one in a cell",
      places(latex_cells.cells(r"\begin{tabular*}{5cm}{ll} a & \begin{tabular}{c} b \\ c \end{tabular} \\ d & e \end{tabular*}"))
      == [(1, 1, 1, 1, "a"), (1, 2, 1, 1, "b c"), (2, 1, 1, 1, "d"), (2, 2, 1, 1, "e")])
check("latex: a multirow in a multicolumn",
      places(latex_cells.cells(r"\begin{tabular}{ll}\multicolumn{2}{c}{\multirow{3}{*}{x}} \\ \end{tabular}"))
      == [(1, 1, 3, 2, "x")])
check("latex: a row that holds only a rule is none",
      places(latex_cells.cells(r"\begin{tabular}{l} a \\ \hline \\ b \\ \end{tabular}")) == [(1, 1, 1, 1, "a"), (2, 1, 1, 1, "b")])
check("latex: raised and lowered characters stay in the line", latex_cells.text(r"$x_{1}^{2} \leq \alpha$") == "x12 ≤α")

# --- headings of GroundTeX -----------------------------------------------------------------
check("heading: numbers with letters are left out",
      [groundtex.heading(t) for t in ("II-A Old Books", "Appendix B. Old Books", "3.1 Old Books", "Old Books")]
      == ["oldbooks"] * 4)
check("heading: a word that could be a number alone stays", groundtex.heading("Vivid") == "vivid")


def text(s):
    return dict(label="text", content=[s])


def table(html, box):
    return dict(label="table", html=html, bbox=box)


STORY = "Little is known about how the people of a small town use their library in the winter of the year."
RULE = "Every reader has one card and no reader has two cards in the same town at the same time."
CARDS = "The cards were counted by hand in the reading rooms of the north and then in those of the south."
ROWS = "<tr><th>Town</th><th>Books</th></tr><tr><td>North</td><td>12</td></tr><tr><td>South</td><td>$\\alpha$ 34</td></tr>"
PAPER = {"pages": [
    {"page_no": 1, "blocks": [
        dict(label="title", content=["Reading in winter"]),
        dict(label="section_header", content=["1 Introduction"]), text(STORY),
        dict(label="text", content=[dict(label="bold", content=["Theorem 1."]), " " + RULE]),
        dict(label="section_header", content=["II-A Counting"]),
        dict(label="text", content=[dict(label="section_header", content=["Cards."]), " " + CARDS])]},
    {"page_no": 2, "blocks": [
        dict(label="caption", content=["Table 1: Books"], bbox=[50, 90, 300, 100]),
        table(f"<table>{ROWS}</table>", [50, 110, 300, 200]),
        table("<table><tr><td rowspan=2>East</td><td>56</td></tr><tr><td>78</td></tr></table>", [50, 210, 300, 260]),
        dict(label="section_header", content=["References"]), text("A. Writer. An old book about cards and towns.")]},
    {"page_no": 3, "blocks": [table("<table><tr><td>loose</td><td>99</td></tr></table>", [50, 110, 300, 200])]}]}

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "p.json").write_text(json.dumps(PAPER), encoding="utf-8")
    rows, tables, starts = groundtex.read_truth(tmp / "p.json")
    check("truth: running text, headings, references; a run-in head has the part that is not asked for",
          [r for r in rows if r[0] != "tables_figures"]
          == [("title", False, "Reading in winter"), ("other", True, "1 Introduction"), ("other", False, STORY),
              ("other", False, "Theorem 1. " + RULE), ("other", True, "II-A Counting"), ("abstract", True, "Cards."),
              ("other", False, CARDS), ("other", True, "References"),
              ("references", False, "A. Writer. An old book about cards and towns.")], rows)
    check("truth: starts of paragraphs in bold or with a run-in head",
          [s[:10] for s in starts] == ["theorem1ev", "cardstheca"], starts)
    check("truth: tabulars under one caption are parts of one table, one without is apart",
          [(k, [(c["page"], *places([c])[0]) for c in cells if c["text"] in ("12", "α 34", "East", "78", "99")])
           for k, cells in tables.items()]
          == [((2, "Table 1: Books"), [("2.1", 2, 2, 1, 1, "12"), ("2.1", 3, 2, 1, 1, "α 34"),
                                       ("2.2", 1, 1, 2, 1, "East"), ("2.2", 2, 2, 1, 1, "78")]),
              (("", "Tabular 1"), [("3.1", 1, 2, 1, 1, "99")])], dict(tables))

check("caption: above or below comes before beside, then the nearest",
      groundtex.caption_of([100, 100, 200, 200], [([210, 100, 300, 110], "beside"), ([100, 300, 200, 310], "below"),
                                                  ([100, 20, 200, 30], "above")]) == "above")


# --- the rules of the comparison -------------------------------------------------------------
def cell(text, page, row=1, col=1):
    return dict(other_tools.cell(row, col, text, page=page), header="", row_label="")


truth_tables = {1: [cell("old books", "4.1")], 2: [cell("old books", "5.1")]}
belongs = groundtex.matched(truth_tables, [[cell("old books", "5")], [cell("old books", "4")], [cell("old books", "9")]])
check("tables: with the same words, each goes to the one on its page",
      {k: len(v) for k, v in belongs.items()} == {1: 1, 2: 1}, belongs)
check("tables: without a page, by the words alone",
      list(groundtex.matched(truth_tables, [[cell("old books", "")]])) == [1])

TEI = f"""<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc><titleStmt><title level="a">Reading in winter</title>
</titleStmt></fileDesc></teiHeader><text><body><div><head n="1">Introduction</head><p>{STORY}</p></div>
<div><head>Theorem 1.</head><p>{RULE}</p></div><div><head n="II-A">Counting</head><p>{CARDS}</p></div>
<div><head>Page of the town</head></div><div><head>References</head></div><div><head n="1">1Introduction</head></div>
<figure type="table" coords="2,50,110,250,90"><head>Table 1</head><figDesc>Books</figDesc><table>
<row><cell>Town</cell><cell>Books</cell></row><row><cell>North</cell><cell>12</cell></row>
<row><cell>South</cell><cell>35</cell></row></table></figure></body></text></TEI>"""


def write_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)


def values_of(path, kind="value"):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {(r["field"], r["over"], r["tool"], r["measure"]): r["value"] for r in csv.DictReader(f) if r["kind"] == kind}


real_papers = groundtex.PAPERS
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    groundtex.PAPERS = tmp / "papers.csv"
    write_rows(groundtex.PAPERS, [["dataset", "set", "id", "field"], ["GroundTeX", "final", "p1", "cs"],
                                  ["GroundTeX", "final", "p2", "math"], ["GroundTeX", "final", "not here", "math"]])
    for folder in ("truth", "pdf", "out/grobid", "out/docling", "out/pymupdf4llm"):
        (tmp / folder).mkdir(parents=True)
    for name in ("p1", "p2"):
        (tmp / "truth" / f"{name}.json").write_text(json.dumps(PAPER), encoding="utf-8")
        make_pdf(tmp / "pdf" / f"{name}.pdf", [[STORY], [CARDS]])
    (tmp / "out" / "grobid" / "p1.xml").write_text(TEI, encoding="utf-8")
    for name in ("p1", "p2"):                                       # a run that has everything
        write_rows(tmp / "out/methodtrace/sentences" / f"{name}.csv",
                   [["part", "is_heading", "sentence"], ["title", "False", "Reading in winter"],
                    ["other", "True", "Introduction"], ["other", "False", STORY], ["other", "False", "Theorem 1. " + RULE], ["other", "True", "Counting"], ["other", "True", "Cards."],
                    ["other", "False", CARDS]])
    write_rows(tmp / "out/methodtrace/tables.csv", [other_tools.CELL_COLUMNS])
    rows, numbered, loose = groundtex.compare(tmp)
    got = values_of(tmp / "summary.csv")
    check("groundtex: counts of tables", (numbered, loose) == (2, 2), (numbered, loose))
    mean, every = "mean over papers", "all tables"
    check("groundtex: a paper that a tool has not read counts as nothing found",
          (got["all", mean, "GROBID", "text_found"], got["cs", mean, "GROBID", "text_found"],
           got["math", mean, "GROBID", "text_found"]) == ("50.0", "100.0", "0.0"), got)
    check("groundtex: asked for are Introduction and Counting, not References or the run-in head Cards",
          [got["cs", mean, tool, "headings_found"] for tool in ("MethodTrace", "GROBID", "Docling")]
          == ["100.0", "100.0", "0.0"], got)
    # of Introduction, Theorem 1., Counting, Page of the town: the run-in head is not counted
    check("groundtex: a run-in head is neither right nor wrong",
          got["cs", mean, "GROBID", "headings_right_all"] == "66.7", got)
    check("groundtex: a run-in head as wrong",
          got["cs", mean, "GROBID", "headings_right_all_with_run_in"] == "50.0", got)
    # the six cells of its one table, of which 35 is wrong; a mean is over the papers with the measure
    check("groundtex: tables and cells, all and by paper",
          [got["all", over, "GROBID", m] for over in (every, mean) for m in ("tables_found", "cells_right")]
          == ["50.0", "83.3", "50.0", "83.3"], got)
    check("groundtex: no tabular without a caption is asked for",
          got["cs", every, "GROBID", "cells_found"] == "42.9", got)     # North, 12, South of 7 body cells
    check("groundtex: with the tabulars without a caption, each is a table that is asked for",
          [got["cs", every, "GROBID", f"{m}_with_uncaptioned"] for m in ("tables_found", "cells_found")]
          == ["50.0", "33.3"], got)
    check("groundtex: the difference from MethodTrace has a sign",
          values_of(tmp / "summary.csv", "difference from MethodTrace")["all", mean, "GROBID", "text_found"] == "-50.0")
    check("groundtex: other_tools.py is as before afterwards",
          other_tools.heading("II-A Old") == "iiaold" and other_tools.matched is groundtex.by_words)
groundtex.PAPERS = real_papers


check("numbers: a sign for a difference, none for zero",
      [groundtex.shown(v, "+") for v in (4.04, -0.3, -0.04, 0.0)] + [groundtex.shown(4.04)]
      == ["+4.0", "-0.3", "0.0", "0.0", "4.0"])


# --- tags ------------------------------------------------------------------------------------
def tagged_pdf(stream):
    """A made-up PDF with tags; stream: its table of objects is a stream"""
    objects = [b"<< /Type /Catalog /Pages 2 0 R /MarkInfo << /Marked true >> /StructTreeRoot 4 0 R /Lang (en) >>",
               b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>", b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 300] >>",
               b"<< /Type /StructTreeRoot >>"]
    data, starts = b"%PDF-1.7\n", []
    for n, body in enumerate(objects, 1):
        starts.append(len(data))
        data += b"%d 0 obj\n" % n + body + b"\nendobj\n"
    last = len(data)
    if stream:
        rows = b"".join(b"\x01" + at.to_bytes(4, "big") + b"\0" for at in [*starts, last])
        data += (b"5 0 obj\n<< /Type /XRef /Size 6 /W [1 4 1] /Index [1 5] /Root 1 0 R /Length %d >>\nstream\n" % len(rows)
                 + rows + b"\nendstream\nendobj\n")
    else:
        data += (b"xref\n0 5\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % at for at in starts)
                 + b"trailer\n<< /Size 5 /Root 1 0 R >>\n")
    return data + b"startxref\n%d\n%%%%EOF\n" % last


for stream in (False, True):
    before = tagged_pdf(stream)
    after = groundtex.without_tags(before)
    root = PdfReader(io.BytesIO(after)).trailer["/Root"]
    check(f"tags: no link to them, all else kept (stream: {stream})",
          "/StructTreeRoot" in PdfReader(io.BytesIO(before)).trailer["/Root"] and after.startswith(before)
          and sorted(root) == ["/Lang", "/Pages", "/Type"] and len(PdfReader(io.BytesIO(after)).pages) == 1, list(root))

# --- the sample --------------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    lines = [dict(arxiv_id=f"2101.{n:05}", categories="math.CO cs.DM", submitted="2021-01-05", archive="a.tar",
                  license="http://creativecommons.org/licenses/by/4.0/") for n in range(40)]
    lines += [dict(lines[0], arxiv_id="old", submitted="2020-12-31"),
              dict(lines[0], arxiv_id="other", license="http://creativecommons.org/licenses/by-sa/4.0/"),
              dict(lines[0], arxiv_id="2506.08313")]
    (tmp / "m.jsonl").write_text("\n".join(map(json.dumps, lines)), encoding="utf-8")
    check("sample: only CC BY since 2021, and none looked at before",
          groundtex.sample(tmp / "m.jsonl", tmp / "s.csv") == {"math": 40})
    drawn = other_tools.read_csv(tmp / "s.csv")
    check("sample: 6 and 20 different papers",
          [r["set"] for r in drawn] == ["development"] * 6 + ["final"] * 20 and len({r["id"] for r in drawn}) == 26)

# --- the run of another tool ---------------------------------------------------------------------
class Grobid(http.server.BaseHTTPRequestHandler):
    """Answers as GROBID does; the second paper is one that it cannot read."""
    asked = []

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        fields = BytesParser(policy=email.policy.HTTP).parsebytes(
            b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + body).iter_parts()
        fields = {p.get_param("name", header="content-disposition"): p.get_payload(decode=True) for p in fields}
        self.asked.append((self.path, fields))
        bad = fields["input"] == b"%PDF two"
        self.send_response(500 if bad else 200)
        self.end_headers()
        self.wfile.write(b"" if bad else "<TEI>T\u00fcr</TEI>".encode())

    def log_message(self, *args):
        pass


def run_of(*args):
    with contextlib.redirect_stdout(io.StringIO()) as said:
        run_tool.main([str(a) for a in args])
    return [line.rsplit(",", 1) for line in said.getvalue().splitlines()]


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "pdf").mkdir()
    for name in ("one", "two", "three"):
        (tmp / "pdf" / f"{name}.pdf").write_bytes(b"%PDF " + name.encode())
    (tmp / "pdf" / "notes.txt").write_text("no paper", encoding="utf-8")
    (tmp / "out").mkdir()
    (tmp / "out" / "three.xml").write_text("read before", encoding="utf-8")
    server = http.server.HTTPServer(("127.0.0.1", 0), Grobid)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    said = run_of("grobid", tmp / "pdf", tmp / "out", "--url", f"http://127.0.0.1:{server.server_port}/")
    server.shutdown()
    server.server_close()
    check("run_tool: GROBID gets each PDF that has no answer yet, with the options of the comparison",
          Grobid.asked == [("/api/processFulltextDocument", {"consolidateHeader": b"0", "consolidateCitations": b"0", "teiCoordinates": b"figure",
                                                             "input": b"%PDF " + name}) for name in (b"one", b"two")], Grobid.asked)
    check("run_tool: what it says is kept as it is; a PDF that fails does not end the run and has no file",
          {p.name: p.read_text(encoding="utf-8") for p in (tmp / "out").iterdir()} == {"one.xml": "<TEI>T\u00fcr</TEI>", "three.xml": "read before"})
    check("run_tool: a line for each PDF with its state and the seconds", [line for line, _ in said]
          == ["one,200", "two,HTTPError: HTTP Error 500: Internal Server Error"] and all(0 <= float(s) < 60 for _, s in said), said)
    made_up = types.ModuleType("pymupdf4llm")
    made_up.to_json = lambda path, use_ocr: json.dumps([Path(path).stem, use_ocr])
    sys.modules["pymupdf4llm"] = made_up
    said = run_of("pymupdf4llm", tmp / "pdf", tmp / "new", "--threads", "1")
    del sys.modules["pymupdf4llm"]
    check("run_tool: a tool of Python, without OCR, to .json", [line for line, _ in said] == ["one,ok", "three,ok", "two,ok"]
          and {p.name: json.loads(p.read_text(encoding="utf-8")) for p in (tmp / "new").iterdir()}
          == {f"{name}.json": [name, False] for name in ("one", "two", "three")}, said)

# --- single tables -------------------------------------------------------------------------------
SINGLE = [dict(type="text", data="The readers of the north came early in the morning."),
          dict(type="table", data=r"\begin{tabular}{ll} Town & Books \\ North & 12 \\ South & 34 \end{tabular}"),
          dict(type="text", data="The readers of the west came late in the evening."),
          dict(type="table", data=r"\begin{tabular}{ll} River & Boats \\ Long & 56 \\ Short & 78 \end{tabular}"),
          dict(type="table", data=r"\begin{tabular}{l} nowhere \\ printed \end{tabular}")]
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "as_is").mkdir()
    page = []                               # each table with two lines over it and one below
    for y, sentence, words in ((700, SINGLE[0]["data"], "Town Books North 12 South 34"),
                               (500, SINGLE[2]["data"], "River Boats Long 56 Short 78")):
        page += [("text", 72, y, 10, sentence), ("rect", 72, y - 28, 120, 0.5), ("rect", 72, y - 30, 120, 0.5)]
        page += [("text", 72 + 60 * (n % 2), y - 40 - 14 * (n // 2), 10, w) for n, w in enumerate(words.split())]
        page += [("rect", 72, y - 74, 120, 0.5)]
    make_layout_pdf(tmp / "as_is" / "one.pdf", [page])
    (tmp / "as_is" / "one.json").write_text(json.dumps(SINGLE), encoding="utf-8")
    made = single_tables.pages(tmp)
    check("pages: one for each table that is printed", dict(made) == {"caption": 2, "no_caption": 2}, made)
    info = {form: other_tools.read_csv(tmp / form / "pages.csv") for form in made}
    check("pages: where each table is, and no character lost or added",
          [(r["table"], r["page"], r["note"], r["lost"], r["added"]) for r in info["caption"]]
          == [("1", "2", "", "0", "0"), ("2", "3", "", "0", "0"), ("3", "", "no text in the PDF", "", "")], info)
    texts, lines = {}, {}
    for form in made:
        doc = pypdfium2.PdfDocument(tmp / form / "one.pdf")
        texts[form] = [p.get_textpage().get_text_range() for p in doc]
        boxes = [[o.get_bounds() for o in p.get_objects() if o.type == 2] for p in doc]
        lines[form] = [[(round(bottom), top - bottom < 3) for _, bottom, _, top in some] for some in boxes]
        doc.close()
    own = [[], [(672, True), (670, True), (626, True)], [(472, True), (470, True), (426, True)]]    # bottom, is thin
    check("pages: a table has its own lines", lines == dict.fromkeys(made, own), lines)
    check("pages: a table alone, with its caption",
          all(w in texts["caption"][1] for w in ("Table 1.", "North", "34")) and "River" not in texts["caption"][1]
          and "came" not in texts["caption"][1] and "Table 2." in texts["caption"][2], texts["caption"])
    check("pages: the same without a caption",
          "Table" not in texts["no_caption"][1] and "North" in texts["no_caption"][1]
          and "North" not in texts["no_caption"][2], texts["no_caption"])

    # MethodTrace has the first table on its page in "caption", and the second one on the wrong page
    for form in single_tables.FORMS:
        columns = ["paper_id", "table", "page", "row", "col", "row_span", "col_span", "role", "text"]
        first = [["one", "Table 1", "2", r, c, 1, 1, "body", t] for r, c, t in
                 ((1, 1, "Town"), (1, 2, "Books"), (2, 1, "North"), (2, 2, "<b>12</b>"), (3, 1, "South"), (3, 2, "35"))]
        other = [["one", "Table 2", "4", 1, 1, 1, 1, "body", "River"]]
        write_rows(tmp / "out" / form / "methodtrace" / "tables.csv", [columns, *first, *other])
    rows, out = single_tables.compare(tmp)
    got = values_of(tmp / "summary.csv")
    check("single tables: one that no page could be made of is left out", out == {("one", "3"): "no page"}, out)
    check("single tables: by the page of the table",
          [got["all", "all tables; a page each, with a caption", "MethodTrace", m] for m in single_tables.MEASURES]
          == ["50.0", "41.7", "41.7", "83.3", "0.0"], got)
    check("single tables: as they are, by the words",
          [got["all", "all tables; as they are", "MethodTrace", m] for m in ("tables_found", "cells_found")]
          == ["100.0", "50.0"], got)
    check("single tables: a tool without an output has found nothing",
          got["all", "all tables; as they are", "Docling", "tables_found"] == "0.0")

panel = [dict(other_tools.cell(1, 2, "Panel A", col_span=2), page=""), dict(other_tools.cell(2, 1, "North"), page=""),
         dict(other_tools.cell(2, 2, "12"), page="")]
placed, names = single_tables.first_column(panel)
check("single tables: a wide heading alone in its row stands in column 1",
      [c["col"] for c in placed] == [1, 1, 2] and names == {"panela"}, (placed, names))
mine = [dict(c, col=c["col"] + 1, col_span=1) for c in panel]
check("single tables: and so for a tool, if the truth has it",
      [[c["col"] for c in single_tables.first_column(mine, some)[0]] for some in ({"panela"}, set())]
      == [[1, 2, 3], [3, 2, 3]])

# --- the list of papers ------------------------------------------------------------------------
listed = other_tools.read_csv(real_papers)
counts = {}
for r in listed:
    counts[r["dataset"], r["set"]] = counts.get((r["dataset"], r["set"]), 0) + 1
check("papers.csv: as many as the page says",
      counts == {("GroundTeX", "development"): 30, ("GroundTeX", "final"): 100,
                 ("pdf-parse-bench", "development"): 50, ("pdf-parse-bench", "final"): 50}, counts)
check("papers.csv: no paper is in both sets", len({(r["dataset"], r["id"]) for r in listed}) == len(listed))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
