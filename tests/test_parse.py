"""Test the text of papers for other programs (src/parse.py) with made-up
papers."""
import contextlib
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import parse  # noqa: E402
from pdf_text import float_rows, table_rows  # noqa: E402
from make_pdf import make_layout_pdf, make_pdf  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


PAPER = """<?xml version="1.0" encoding="UTF-8"?>
<article><front><article-meta>
<title-group><article-title>A made-up study of halls</article-title></title-group>
<abstract><p>Halls were studied.</p></abstract></article-meta></front>
<body>
<sec><title>Introduction</title><p>Halls are old.</p></sec>
<sec><title>Methods</title>
 <sec><title>Interviews</title><p>We spoke to 12 keepers. Two authors coded the interviews.</p>
  <table-wrap id="a"><label>Table 1</label><caption><p>Keepers by hall.</p></caption>
   <table><thead><tr><th rowspan="2">Hall</th><th colspan="2">Keepers</th></tr>
   <tr><th>Day</th><th>Night</th></tr></thead>
   <tbody><tr><td rowspan="2">North | old</td><td>3</td><td>1</td></tr>
   <tr><td>4</td><td>2</td></tr></tbody></table>
   <table-wrap-foot><p>Counted in May.</p></table-wrap-foot></table-wrap>
  <table-wrap id="b"><label>Table 2</label><caption><p>Doors of each hall.</p></caption>
   <graphic/></table-wrap>
  <fig id="c"><label>Figure 1</label><caption><p>Plan of the halls.</p></caption></fig></sec>
 <sec><title>Analysis</title><p>Codes were grouped into themes.</p></sec></sec>
<sec><title>Results</title><p>Keepers liked the halls.</p></sec>
</body>
<back><ref-list><title>References</title>
<ref id="r1"><mixed-citation>Doe J. Halls of the north. 2019.</mixed-citation></ref></ref-list></back>
</article>
"""
NO_METHODS = """<article><front><article-meta><title-group><article-title>A letter</article-title>
</title-group></article-meta></front><body><sec><title>Opening</title><p>Halls matter.</p></sec>
</body></article>"""


def marks(y, *parts):
    """A line of text from (text, how): "^" raised, "_" lowered, "" neither."""
    out = [f"BT 72 {y} Td"]
    for text, how in parts:
        size, rise = {"": (10, 0), "^": (6.5, 3.5), "_": (6.5, -1.5)}[how]
        text = text.replace("(", "\\(").replace(")", "\\)")
        out.append(f"/F1 {size} Tf {rise} Ts ({text}) Tj")
    return ("raw", " ".join(out) + " ET")


# the page of the example in docs/parsed_papers.md
LAMPS = [("text", 72, 780, 16, "Lamps in the halls of the north", "bold"), ("text", 72, 750, 12, "2 Methods", "bold"),
         ("text", 72, 732, 10, "We counted the lamps in every hall of the north and wrote the number down."),
         marks(720, ("The weight w", ""), ("ij", "_"), (" of each lamp was found with this formula for the share of light:", "")),
         ("text", 200, 692, 10, "S = a + b"), ("text", 385, 692, 10, "(1)"),
         ("text", 72, 664, 10, "Equation (1) was used for all of the halls, and nobody helped us with the sums."),
         marks(652, ("The fit was good (R", ""), ("2", "^"), (" = 0.82), and the air held little CO", ""), ("2", "_"), (".", "")),
         ("text", 72, 620, 12, "3 Results", "bold"),
         ("text", 72, 602, 10, "Table 1 gives the lamps by hall. There were more lamps by night than by day."),
         ("text", 72, 570, 9, "Table 1. Lamps by hall"), ("rect", 72, 564, 300, 0), ("rect", 72, 548, 300, 0), ("rect", 72, 504, 300, 0)] + [
    ("text", x, 552 - 14 * k, 9, text) for k, row in enumerate(
        [("Hall", "Day", "Night"), ("North", "31 (12%)", "42 (16%)"), ("South", "44 (17%)", "58 (22%)"), ("West", "25 (10%)", "37 (14%)")])
    for x, text in zip((72, 200, 300), row)]


FLOATS = """<article><front><article-meta><title-group><article-title>Lamps</article-title>
</title-group></article-meta></front><body><sec><title>Methods</title><p>We counted.</p>
<table-wrap><caption><p>Lamps by hall.</p></caption><table><tr><td>North</td><td>3</td></tr></table>
 <table-wrap-foot><p>Lit ones only.</p></table-wrap-foot></table-wrap>
<table-wrap><label>Table 1</label><caption><p>Doors, first part.</p></caption>
 <table><tr><td>East</td><td>4</td></tr></table>
 <table-wrap-foot><p>Open doors.</p></table-wrap-foot></table-wrap>
<table-wrap><label>Table 1</label><caption><p>Doors, second part.</p></caption>
 <table><tr><td>West</td><td>5</td></tr></table>
 <table-wrap-foot><p>Shut doors.</p></table-wrap-foot></table-wrap>
<fig><label>Extended Data Table 1</label><caption><p>Windows.</p></caption></fig>
<fig><label>Figure 1</label><caption><p>Table of the keeper.</p></caption></fig>
</sec></body></article>"""


def run_main(*args):
    """(exit status, stdout, stderr) of parse.main."""
    out, err, code = io.StringIO(), io.StringIO(), 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            parse.main([str(a) for a in args])
        except SystemExit as e:
            code = e.code
            if isinstance(code, str):
                err.write(code)
                code = 1
    return code or 0, out.getvalue(), err.getvalue()


def main_returns(*args):
    """Whether parse.main comes back without SystemExit."""
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            parse.main([str(a) for a in args])
        except SystemExit:
            return False
    return True


def texts(paper):
    return [x["text"] for s in paper["sections"] for x in s["sentences"]]


with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / "in").mkdir()
    (d / "in" / "halls.xml").write_text(PAPER, encoding="utf-8")
    (d / "in" / "letter.xml").write_text(NO_METHODS, encoding="utf-8")
    (d / "in" / "broken.xml").write_text("<article><body>", encoding="utf-8")
    make_pdf(d / "in" / "keepers.pdf",
             [["A made-up study", "Introduction", "Halls are old.", "Methods",
               "Two authors coded the interviews."],
              ["Results", "Keepers liked the halls."]])
    make_pdf(d / "in" / "scan.pdf", [[]])

    # --- JSON of an XML paper ---
    code, said, told = run_main(d / "in" / "halls.xml", "--out", d / "new" / "halls.json")
    p = json.loads((d / "new" / "halls.json").read_text(encoding="utf-8"))
    check("one paper to a .json file (its folder is made)",
          code == 0 and p["format"] == "methodtrace-paper" and p["schema_version"] == 1
          and p["paper_id"] == "halls" and len(p["file_sha256"]) == 64
          and p["input_type"] == "xml" and p["parts"] == "all", (code, told))
    check("sections in order, each with its part and heading",
          [(s["part"], s["heading"]) for s in p["sections"]
           if s["part"] in ("introduction", "methods", "results")]
          == [("introduction", "Introduction"), ("methods", "Methods"),
              ("methods", "Interviews"), ("methods", "Analysis"), ("results", "Results")],
          p["sections"])
    check("the title and an abstract without a heading are sections of their own",
          [(s["part"], [x["text"] for x in s["sentences"]]) for s in p["sections"][:2]]
          == [("title", ["A made-up study of halls"]), ("abstract", ["Halls were studied."])],
          p["sections"][:3])
    interviews = next(s for s in p["sections"] if s["heading"] == "Interviews")
    check("the sentences of a section, without its heading and without its table",
          [x["text"] for x in interviews["sentences"]]
          == ["We spoke to 12 keepers.", "Two authors coded the interviews."], interviews)
    ids = [x["id"] for s in p["sections"] for x in s["sentences"]]
    check("sentence ids s1, s2 ... in the order of the text",
          ids == [f"s{k}" for k in range(1, len(ids) + 1)] and len(ids) >= 7, ids)
    check("XML: no page numbers, reading not checked, a Methods part",
          all(x["page"] is None for x in interviews["sentences"])
          and p["reading"] == {"status": "not checked", "notes": []}
          and p["methods_found"] is True, p["reading"])
    table = p["tables"][0]
    check("a table: label, caption, notes apart from the caption, cells",
          table["id"] == "t1" and table["label"] == "Table 1"
          and table["caption"] == "Keepers by hall." and table["notes"] == "Counted in May."
          and {"row": 3, "col": 2, "text": "3", "header": "Keepers / Day"}.items()
          <= next(c for c in table["cells"] if c["text"] == "3").items(), table)
    check("a table without cells is among the tables and says so",
          p["tables"][1]["label"] == "Table 2" and p["tables"][1]["cells"] == []
          and p["tables"][1]["check"] == "no cells"
          and p["tables"][1]["caption"] == "Doors of each hall." and len(p["tables"]) == 2,
          p["tables"][1:])
    check("figures and references",
          p["figures"] == [{"id": "f1", "label": "Figure 1", "page": None,
                            "bbox": None, "caption_bbox": None, "caption": "Plan of the halls."}]
          and p["references"] == ["Doe J. Halls of the north. 2019."],
          (p["figures"], p["references"]))

    got = parse._sections([dict(part=part, section=section, page=1, is_heading=False, sentence=x)
                           for part, section, x in (("abstract", "Abstract", "Halls are old."),
                                                    ("introduction", "", "We went north."),
                                                    ("introduction", "", "It was cold."))])
    check("a new part without a heading is a section of its own",
          [(x["part"], x["heading"], len(x["sentences"])) for x in got]
          == [("abstract", "Abstract", 1), ("introduction", "", 2)], got)
    got = parse._sections([dict(part="methods", section="Site", page=1, is_heading=h, sentence=x)
                           for h, x in ((True, "Site"), (False, "It was cold."),
                                        (True, "Site:"), (False, "It was dark."))])
    check("a heading of the same name starts a section too, and is kept as written",
          [(x["heading"], [y["text"] for y in x["sentences"]]) for x in got]
          == [("Site", ["It was cold."]), ("Site:", ["It was dark."])], got)
    # a table the PDF reader found only by its caption (a picture)
    got = parse._floats([dict(part="tables_figures", section=label, page=3, is_heading=False,
                              sentence=text) for label, text in
                         (("Table 3", "Table 3"), ("Table 3", "Lamps of each hall."),
                          ("Fig. 2", "Tabs on the doors."))], [])
    check("a caption without a table: among the tables by its label, others are figures",
          [(t["label"], t["page"], t["caption"], t["check"]) for t in got[0]]
          == [("Table 3", 3, "Lamps of each hall.", "no cells")]
          and [(f["label"], f["caption"]) for f in got[1]] == [("Fig. 2", "Tabs on the doors.")], got)

    (d / "floats.xml").write_text(FLOATS, encoding="utf-8")
    got = parse.parse_paper(d / "floats.xml")
    check("notes go with their own table: one without a label, two parts with the same label",
          [(t["label"], t["caption"], t["notes"]) for t in got["tables"][:3]]
          == [("Table (no label: Methods)", "Lamps by hall.", "Lit ones only."),
              ("Table 1", "Doors, first part.", "Open doors."),
              ("Table 1", "Doors, second part.", "Shut doors.")], got["tables"])
    check("... a table given as a picture is a table, and nothing else is a figure",
          [(t["label"], t["caption"], t["check"]) for t in got["tables"][3:]]
          == [("Extended Data Table 1", "Windows.", "no cells")]
          and [f["label"] for f in got["figures"]] == ["Figure 1"], (got["tables"], got["figures"]))
    got = [bool(parse.TABLE_LABEL.match(x)) for x in
           ("eTable 1", "e-Table 2", "S1 Table", "Supplementary Table 3", "Appendix Table 1",
            "Figure 1", "S1 Fig", "Extended Data Fig. 1", "Methods")]
    check("labels of tables", got == [True] * 5 + [False] * 4, got)
    # two tables of one label found on two pages of a PDF
    found = [dict(kind="table", label="Table 1", caption="Table 1 Halls.", page=p, cells=[], lines=[x])
             for p, x in ((1, "Note one."), (2, "Note two."))]
    got = parse._floats(float_rows(found, set()), table_rows(found, set()))[0]
    check("the parts of a continued table keep their own notes",
          [(t["page"], t["notes"]) for t in got] == [(1, "Note one."), (2, "Note two.")], got)

    # --- Markdown ---
    code, _, _ = run_main(d / "in" / "halls.xml", "--out", d / "halls.md")
    md = (d / "halls.md").read_text(encoding="utf-8")
    check("Markdown has the same sentences under the same ids",
          dict(re.findall(r"^\[(s\d+)\] (.*)$", md, re.M))
          == {x["id"]: x["text"] for s in p["sections"] for x in s["sentences"]}, md)
    check("Markdown: headings with their part", "\n## Interviews (methods)\n" in md, md)
    lines = md.splitlines()
    first = next(k for k, x in enumerate(lines) if x.startswith("|"))
    check("Markdown table: one header line, merged cells, | in a cell escaped",
          lines[first:first + 4] == ["| Hall | Keepers / Day | Keepers / Night |",
                                     "| --- | --- | --- |",
                                     "| North \\| old | 3 | 1 |",
                                     "| North \\| old | 4 | 2 |"], lines[first:first + 5])
    check("Markdown: caption, notes, a table without cells, figure, references",
          "## [t1] Table 1 Keepers by hall." in md and "\nCounted in May.\n" in md
          and "## [t2] Table 2 Doors of each hall.\n\n(The cells of this table could not be "
          "read.)" in md and "## [f1] Figure 1\n\nPlan of the halls." in md
          and "\n- Doe J. Halls of the north. 2019.\n" in md, md)

    # --- --parts ---
    code, _, _ = run_main(d / "in" / "halls.xml", "--out", d / "part.json",
                          "--parts", "methods, tables")
    q = json.loads((d / "part.json").read_text(encoding="utf-8"))
    check("--parts keeps only those parts, with the ids of the whole paper",
          q["parts"] == ["methods", "tables"] and {s["part"] for s in q["sections"]} == {"methods"}
          and q["sections"] == [s for s in p["sections"] if s["part"] == "methods"]
          and q["tables"] == p["tables"] and q["figures"] == [] == q["references"], q)
    run_main(d / "in" / "halls.xml", "--out", d / "part.json", "--parts", "references")
    q = json.loads((d / "part.json").read_text(encoding="utf-8"))
    check("--parts without tables leaves them out",
          q["sections"] == q["tables"] == q["figures"] == []
          and q["references"] == p["references"] and q["methods_found"] is True, q)
    code, _, told = run_main(d / "in" / "halls.xml", "--out", d / "x.json", "--parts", "method")
    check("an unknown part is refused, with the names there are",
          code == 1 and "method" in told and "back_matter" in told
          and not (d / "x.json").exists(), told)

    # --- a paper without a Methods part ---
    code, _, told = run_main(d / "in" / "letter.xml", "--out", d / "letter.md",
                             "--parts", "methods")
    md = (d / "letter.md").read_text(encoding="utf-8")
    check("no Methods part: said on the screen and in the Markdown file",
          code == 0 and "no Methods part found, so its file has no Methods text" in told
          and "No Methods part was found in this paper" in md, (told, md))
    run_main(d / "in" / "letter.xml", "--out", d / "letter.json")
    letter = json.loads((d / "letter.json").read_text(encoding="utf-8"))
    check("no Methods part: methods_found false, the other text is there",
          letter["methods_found"] is False and "Halls matter." in texts(letter), letter)

    # --- PDF ---
    code, _, _ = run_main(d / "in" / "keepers.pdf", "--out", d / "keepers.json")
    pdf = json.loads((d / "keepers.json").read_text(encoding="utf-8"))
    check("PDF: page numbers, and the notes on the reading",
          pdf["input_type"] == "pdf"
          and [(x["page"], x["text"]) for s in pdf["sections"] if s["part"] in ("methods", "results")
               for x in s["sentences"]] == [(1, "Two authors coded the interviews."),
                                            (2, "Keepers liked the halls.")]
          and pdf["reading"]["status"] == "note"
          and pdf["reading"]["notes"][0].startswith("little text"), pdf)
    make_layout_pdf(d / "grid.pdf", [
        [("text", 72, 780, 14, "A study of halls", "bold"),
         ("text", 72, 750, 11, "Methods", "bold"),
         ("text", 72, 734, 10, "We counted the keepers of each hall for one year in the north."),
         ("text", 72, 720, 10, "The counts were made by two people who did not know each other."),
         ("text", 72, 690, 9, "Table 1. Keepers by hall"), ("rect", 72, 684, 300, 0)]
        + [("text", x, 672 - 14 * k, 9, t) for k, row in enumerate(
            [("Hall", "Day", "Night"), ("North", "31", "12"), ("South", "44", "25"),
             ("West", "58", "37")]) for x, t in zip((72, 200, 300), row)]
        + [("rect", 72, 668, 300, 0), ("rect", 72, 624, 300, 0),
           ("text", 72, 612, 7, "Note. Counted in May by two people.")]])
    grid = parse.parse_paper(d / "grid.pdf")
    check("PDF table: its level; none for a table from XML, also one without cells",
          [x["level"] for x in grid["tables"]] == ["clear"] and [x["level"] for x in p["tables"]] == ["", ""], grid["tables"])
    run_main(d / "grid.pdf", "--out", d / "grid.md", "--parts", "tables")
    md = (d / "grid.md").read_text(encoding="utf-8")
    check("PDF table in Markdown: the label is not written twice",
          "## [t1] Table 1. Keepers by hall\n\n| Hall | Day | Night |\n| --- | --- | --- |\n"
          "| North | 31 | 12 |" in md, md)
    check("PDF table: the note under it is a note and no row",
          md.endswith("| West | 58 | 37 |\n\nNote. Counted in May by two people.\n"), md)

    def lead(y, head, text):
        return ("raw", f"BT 1 0 0 1 72 {y} Tm /F2 10 Tf ({head}) Tj /F1 10 Tf ( {text}) Tj ET")
    make_layout_pdf(d / "lead.pdf", [
        [("text", 72, 780, 12, "Methods", "bold"),
         ("text", 72, 760, 10, "The keepers were asked about the halls in which they work all year."),
         lead(738, "Lamps.", "We counted the lamps of each hall in the north and the south."),
         ("text", 72, 724, 10, "The lamps were counted again after a year by the same two people."),
         ("text", 72, 700, 12, "Results", "bold"),
         ("text", 72, 680, 10, "Most of the halls had more lamps after the year than they had before.")]])
    run_main(d / "lead.pdf", "--out", d / "lead.json")
    run_main(d / "lead.pdf", "--out", d / "lead.md")
    got = [(s["heading"], s["run_in"]) for s in json.loads((d / "lead.json").read_text(encoding="utf-8"))["sections"]]
    check("run_in: the heading at the start of a line of text, not one on a line of its own",
          got == [("Methods", False), ("Lamps.", True), ("Results", False)], got)
    got = re.findall(r"^#+ .*", (d / "lead.md").read_text(encoding="utf-8"), re.M)
    check("... a heading of a lower level in Markdown",
          got == ["# lead", "## Methods (methods)", "### Lamps. (methods)", "## Results (results)"], got)
    check("... false for XML", {s["run_in"] for s in p["sections"]} == {False}, p["sections"])

    # --- the example in docs/parsed_papers.md, a made-up page ---
    make_layout_pdf(d / "lamps.pdf", [LAMPS])
    lamps = parse.parse_paper(d / "lamps.pdf")
    shown = re.search(r"```text\n(.*?)```", (ROOT / "docs" / "parsed_papers.md").read_text(encoding="utf-8"), re.S)[1]
    shown = [json.loads(x) for x in re.findall(r'\{"(?:id": "s|row)[^{}]*\}', shown)]
    check("the example in the docs: its sentence and its cell are what the tool gives",
          shown == [x for s in lamps["sections"] for x in s["sentences"] if x["id"] == "s4"]
          + [c for c in lamps["tables"][0]["cells"] if (c["row"], c["col"]) == (2, 3)], (shown, lamps))
    check("... its table and its formula",
          [(x["id"], x["label"], x["page"], x["check"], x["level"]) for x in lamps["tables"]] == [("t1", "Table 1. Lamps by hall", 1, "", "clear")]
          and [dict(x, bbox=0) for x in lamps["equations"]]
          == [dict(id="e1", number="1", page=1, bbox=0, after="s3", cited_by=["s3"])], lamps)

    # --- --marked ---
    run_main(d / "lamps.pdf", "--out", d / "plain.md")
    run_main(d / "lamps.pdf", "--out", d / "marked.md", "--marked")
    plain, marked = ((d / name).read_text(encoding="utf-8") for name in ("plain.md", "marked.md"))
    check("Markdown has plain letters, with --marked the marks and a line that says so",
          "(R2 = 0.82), and the air held little CO2." in plain and "^" not in plain
          and "[s4] The fit was good (R^2 = 0.82), and the air held little CO_2." in marked
          and "Raised and lowered letters are marked" in marked and "Raised and lowered" not in plain
          and "[s2] We counted the lamps in every hall" in marked, marked)
    check("... in a folder too", run_main(d / "lamps.pdf", d / "grid.pdf", "--out", d / "both", "--format", "md", "--marked")[0] == 0
          and "little CO_2." in (d / "both" / "lamps.md").read_text(encoding="utf-8"), "")
    code, _, told = run_main(d / "lamps.pdf", "--out", d / "no.json", "--marked")
    check("--marked with JSON is refused", code == 1 and "Markdown" in told and not (d / "no.json").exists(), told)

    # --- --out - ---
    code, said, told = run_main(d / "lamps.pdf", "--out", "-")
    check("--out -: the JSON and nothing else on standard output", code == 0 and json.loads(said) == lamps and not told, (said[:80], told))
    check("... and main returns, as for a file", main_returns(d / "lamps.pdf", "--out", "-"))
    code, said, told = run_main(d / "in" / "letter.xml", "--out", "-", "--format", "md", "--parts", "methods")
    check("... Markdown, and what the person has to know on the error output",
          code == 0 and said.startswith("# letter\n") and "no Methods part" in told, (said, told))
    code, said, told = run_main(d / "in" / "scan.pdf", "--out", "-")
    check("... a paper that cannot be read gives an error and no output", code == 1 and said == "" and "no text found" in told, (said, told))
    code, said, told = run_main(d / "in", "--out", "-")
    check("... one paper only", code == 1 and said == "" and "one paper" in told, (said, told))
    (d / "old.xml").write_text(PAPER.replace("Halls are old.", "Halls are \u2265 9 years old."), encoding="utf-8")
    done = subprocess.run([sys.executable, ROOT / "src" / "cli.py", "parse", d / "old.xml", "--out", "-"], capture_output=True,
                          env=dict(os.environ, PYTHONIOENCODING="ascii"))
    check("... in UTF-8 whatever the computer uses", "\u2265 9 years" in done.stdout.decode("utf-8") and b"\r" not in done.stdout, done)

    # --- a folder ---
    code, said, told = run_main(d / "in", "--out", d / "out")
    rows = {r["paper_id"]: r for r in
            csv.DictReader(open(d / "out" / "papers.csv", encoding="utf-8-sig"))}
    check("a folder: a file per paper that was read, and papers.csv",
          code == 0 and sorted(x.name for x in (d / "out").iterdir())
          == ["halls.json", "keepers.json", "letter.json", "papers.csv"]
          and sorted(rows) == ["broken", "halls", "keepers", "letter", "scan"], told)
    check("papers.csv: errors, Methods part, output file",
          rows["broken"]["error"].startswith("not readable as XML") and not rows["broken"]["output"]
          and rows["scan"]["error"].startswith("no text found")
          and rows["halls"]["methods_found"] == "yes" and rows["letter"]["methods_found"] == "no"
          and rows["halls"]["output"] == "halls.json" and rows["halls"]["tables"] == "2"
          and rows["keepers"]["reading"] == "note", rows)
    check("the papers that need a look are named on the screen",
          "broken.xml: not readable as XML" in told and "scan.pdf: no text found" in told
          and "letter.xml: no Methods part found" in told and "halls" not in told
          and "5 papers, 2 not read, 1 without a Methods part" in said, (said, told))
    # as a command: the processes import the script that starts them
    subprocess.run([sys.executable, str(ROOT / "src" / "parse.py"), str(d / "in"), "--out",
                    str(d / "out2"), "--jobs", "2"], capture_output=True, check=True)
    check("--jobs gives the same files",
          {x.name: x.read_bytes() for x in (d / "out").iterdir()}
          == {x.name: x.read_bytes() for x in (d / "out2").iterdir()})
    run_main(d / "in" / "halls.xml", d / "in" / "letter.xml", "--out", d / "mds", "--format", "md")
    check("--format md for several papers",
          sorted(x.name for x in (d / "mds").iterdir()) == ["halls.md", "letter.md", "papers.csv"])

    # --- JSON Lines ---
    code, said, told = run_main(d / "in", "--out", d / "lines" / "all.jsonl")
    lines = (d / "lines" / "all.jsonl").read_text(encoding="utf-8").split("\n")
    check("--out .jsonl: one paper on each line, the same as in its own file",
          code == 0 and lines[-1] == "" and [json.loads(x) for x in lines[:-1]]
          == [json.loads((d / "out" / f"{n}.json").read_text(encoding="utf-8")) for n in ("halls", "keepers", "letter")], (code, told, len(lines)))
    rows = list(csv.DictReader(open(d / "lines" / "all_papers.csv", encoding="utf-8-sig")))
    check("... and the table of the papers next to it, nothing else", sorted(x.name for x in (d / "lines").iterdir()) == ["all.jsonl", "all_papers.csv"]
          and [(r["paper_id"], r["output"], bool(r["error"])) for r in rows]
          == [("broken", "", True), ("halls", "all.jsonl", False), ("keepers", "all.jsonl", False), ("letter", "all.jsonl", False), ("scan", "", True)], rows)
    check("... what the person has to know is said", "scan.pdf: no text found" in told and "5 papers, 2 not read, 1 without a Methods part" in said, (said, told))
    run_main(d / "in" / "halls.xml", "--out", d / "one.jsonl", "--parts", "methods")
    check("... also for one paper, and with --parts", json.loads((d / "one.jsonl").read_text(encoding="utf-8"))["parts"] == ["methods"])

    # --- one paper that cannot be read, and wrong options ---
    code, _, told = run_main(d / "in" / "scan.pdf", "--out", d / "scan.json")
    check("one paper without text: exit status 1, no empty file",
          code == 1 and "no text found" in told and not (d / "scan.json").exists(), told)
    (d / "plain").write_text("", encoding="utf-8")
    for args, words in (
            ((d / "in", "--out", d / "all.json"), "one file is for one paper"),
            ((d / "in" / "halls.xml", "--out", d / "a.md", "--format", "json"), "do not agree"),
            ((d / "in" / "halls.xml", "--out", d / "a.txt"), "in .json or .md"),
            ((d / "in", "--format", "md", "--out", d / "a.jsonl"), "do not agree"),
            ((d / "in", "--out", d / "z", "--jobs", "0"), "give 1 or more"),
            ((d / "in", "--out", d / "plain"), "is a file")):
        code, _, told = run_main(*args)
        check(f"refused: {words} ({Path(args[-1]).name})", code == 1 and words in told, told)

# a run that is stopped ends the processes at once
closed = []


def one_by_one(jobs, work, papers, ids):
    try:
        for p in papers:
            yield dict({c: "" for c in parse.PAPER_COLUMNS}, paper_id=ids[p])
    finally:
        closed.append(True)


def stop(text):
    raise KeyboardInterrupt


with tempfile.TemporaryDirectory() as d:
    whole, parse.in_parallel = parse.in_parallel, one_by_one
    try:
        parse.parse_papers([Path("a.xml"), Path("b.xml")], d, jobs=2, log=stop)
        got = "not stopped"
    except KeyboardInterrupt as e:
        got = (list(closed), e.__traceback__ is not None)      # the traceback still holds the results
    parse.in_parallel = whole
check("a run that is stopped closes the processes of --jobs at once", got == ([True], True), got)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
