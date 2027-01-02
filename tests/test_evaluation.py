"""Tests for evaluation/ (run_sets.py, diff_runs.py, pdf_vs_xml.py,
structure_vs_xml.py, ppi_coverage.py), with
made-up papers and a made-up workbook."""
import contextlib
import csv
import io
import sys
import tempfile
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluation"))
sys.path.insert(0, str(ROOT / "annotation"))
from diff_runs import cell_changes, row_changes  # noqa: E402
from make_workbook import make_workbook  # noqa: E402
from pdf_vs_xml import compare_pair, main as pair_main  # noqa: E402
from run_sets import load_sets, main as run_main  # noqa: E402
from structure_vs_xml import compare as structure_compare  # noqa: E402

TS = (ROOT / "tests" / "profiles" / "thematic_synthesis.yaml").as_posix()
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def paper(methods):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<article><body>
  <sec sec-type="methods"><title>Methods</title><p>{methods}</p></sec>
  <sec sec-type="results"><title>Results</title><p>We found three themes.</p></sec>
</body></article>
"""


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # two versions of the "same" set, as if a rule had changed
    for version, text in [("v1", "The review was registered with PROSPERO. Findings were "
                                 "coded line by line in NVivo 12."),
                          ("v2", "The review was registered with PROSPERO. NVivo was not "
                                 "used.")]:
        (tmp / version).mkdir()
        (tmp / version / "paper_a.xml").write_text(paper(text), encoding="utf-8")
        (tmp / version / "paper_b.xml").write_text(paper("Coding was done by hand."),
                                                   encoding="utf-8")
    book = tmp / "book.xlsx"
    make_workbook(book, ["paper_a", "paper_b"],
                  items_path=ROOT / "tests" / "profiles" / "items_ts.yaml")
    wb = load_workbook(book)
    ws = wb["Records"]
    filled = {("paper_a", "registration"): ("yes", None),
              ("paper_a", "tool_analysis"): ("yes", "stated"),
              ("paper_b", "registration"): ("no", None),
              ("paper_b", "tool_analysis"): ("no", None)}
    for r in range(2, ws.max_row + 1):
        key = (ws.cell(row=r, column=1).value, ws.cell(row=r, column=2).value)
        if key in filled:
            ws.cell(row=r, column=5, value=filled[key][0])
            ws.cell(row=r, column=7, value=filled[key][1])
    wb.save(book)
    for version in ("v1", "v2"):
        (tmp / f"sets_{version}.yaml").write_text(
            f"profile: {TS}\n"
            f"sets:\n  annotated: {{input: {version}, workbook: book.xlsx}}\n"
            f"  plain: {{input: {version}}}\n"
            f"pdf_xml_pairs:\n  - [plain, annotated]\n", encoding="utf-8")

    sets, pairs, profile = load_sets(tmp / "sets_v1.yaml")
    check("sets file read relative to its folder",
          # resolved: temporary folders are links on macOS (/var ->
          # /private/var) and short names on Windows
          sets["annotated"]["input"].resolve() == (tmp / "v1").resolve()
          and sets["plain"]["workbook"] is None
          and pairs == [("plain", "annotated")] and profile.name == "thematic_synthesis.yaml",
          (sets, pairs, profile))
    (tmp / "named.yaml").write_text("profile: transparency\nsets:\n  x: {input: v1}\n",
                                    encoding="utf-8")
    (tmp / "plain.yaml").write_text("sets:\n  x: {input: v1}\n", encoding="utf-8")
    check("profile: transparency when the sets file names none",
          load_sets(tmp / "plain.yaml")[2].name == "transparency.yaml")
    (tmp / "mine.yaml").write_text("x: 1\n", encoding="utf-8")
    (tmp / "file.yaml").write_text("profile: mine.yaml\nsets:\n  x: {input: v1}\n", encoding="utf-8")
    check("profile: a bundled name or a file next to the sets file",
          load_sets(tmp / "named.yaml")[2].name == "transparency.yaml"
          and load_sets(tmp / "named.yaml")[2].is_file()
          and load_sets(tmp / "file.yaml")[2].resolve() == (tmp / "mine.yaml").resolve())
    (tmp / "bad.yaml").write_text("sets:\n  x: {workbook: a.xlsx}\n", encoding="utf-8")
    try:
        load_sets(tmp / "bad.yaml")
        check("a set without input refused", False)
    except SystemExit as e:
        check("a set without input refused", "needs an 'input'" in str(e), e)

    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        run_main([str(tmp / "sets_v1.yaml"), "--out", str(tmp / "run1")])
        run_main([str(tmp / "sets_v2.yaml"), "--out", str(tmp / "run2")])
    summary = (tmp / "run1" / "summary.csv").read_text(encoding="utf-8-sig")
    check("run: batch and compare for the annotated set, batch only for the other",
          (tmp / "run1" / "annotated.results.csv").is_file()
          and not (tmp / "run1" / "plain.results.csv").exists()
          and "annotated,2,0,yes" in summary and "plain,2,0,no" in summary, summary)
    check("run_info written", '"tool_version"' in
          (tmp / "run1" / "run_info.json").read_text(encoding="utf-8"))
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            run_main([str(tmp / "sets_v1.yaml"), "--out", str(tmp / "run1")])
        check("a used run folder refused without --overwrite", False)
    except SystemExit as e:
        check("a used run folder refused without --overwrite", "not empty" in str(e), e)
    (tmp / "other").mkdir()
    (tmp / "other" / "keep.txt").write_text("x", encoding="utf-8")
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            run_main([str(tmp / "sets_v1.yaml"), "--out", str(tmp / "other"), "--overwrite"])
        check("--overwrite only replaces a run folder", False)
    except SystemExit:
        check("--overwrite only replaces a run folder",
              (tmp / "other" / "keep.txt").exists())

    # a set with supplements (one folder per paper id): a PRISMA checklist
    # given as a file counts for PRISMA, in the batch and in compare
    wb = load_workbook(book)
    ws = wb["Records"]
    for r in range(2, ws.max_row + 1):
        if (ws.cell(row=r, column=1).value, ws.cell(row=r, column=2).value) in (
                ("paper_a", "guideline_prisma"), ("paper_b", "guideline_prisma")):
            ws.cell(row=r, column=5,
                    value="yes" if ws.cell(row=r, column=1).value == "paper_a" else "no")
    wb.save(tmp / "book_supp.xlsx")
    (tmp / "supp" / "paper_a").mkdir(parents=True)
    (tmp / "supp" / "paper_a" / "S1_Checklist.txt").write_text(
        "S1 Table. PRISMA 2009 Checklist.\n", encoding="utf-8")
    (tmp / "supp" / "paper_b").mkdir()
    (tmp / "supp" / "paper_b" / "S1_Text.txt").write_text(
        "The flow of studies is shown in the PRISMA flow diagram in the main text.\n",
        encoding="utf-8")
    (tmp / "sets_supp.yaml").write_text(
        f"profile: {TS}\n"
        "sets:\n  annotated: {input: v1, workbook: book_supp.xlsx, supplements: supp}\n"
        "  text_alone: {input: v1, workbook: book_supp.xlsx}\n",
        encoding="utf-8")
    check("sets file: supplements folder read relative to its folder",
          load_sets(tmp / "sets_supp.yaml")[0]["annotated"]["supplements"].resolve()
          == (tmp / "supp").resolve())
    with contextlib.redirect_stdout(io.StringIO()):
        run_main([str(tmp / "sets_supp.yaml"), "--out", str(tmp / "run_supp")])
    with open(tmp / "run_supp" / "annotated.results.csv", encoding="utf-8-sig") as f:
        prisma = next(r for r in csv.DictReader(f) if r["item_id"] == "guideline_prisma")
    with open(tmp / "run_supp" / "text_alone.results.csv", encoding="utf-8-sig") as f:
        prisma_text = next(r for r in csv.DictReader(f) if r["item_id"] == "guideline_prisma")
    summary_supp = (tmp / "run_supp" / "summary.csv").read_text(encoding="utf-8-sig")
    check("run with supplements: the checklist file counts, a mention does not",
          (tmp / "run_supp" / "annotated" / "supplement_hits" / "paper_a.csv").is_file()
          and (prisma["TP"], prisma["FP"], prisma["TN"]) == ("1", "0", "1")
          and (prisma_text["TP"], prisma_text["FN"], prisma_text["TN"]) == ("0", "1", "1") and summary_supp.splitlines()[0].endswith(",supplements")
          and summary_supp.splitlines()[1].endswith(",yes"), (prisma, prisma_text, summary_supp))
    (tmp / "sets_nosupp.yaml").write_text(
        "sets:\n  annotated: {input: v1, supplements: missing}\n", encoding="utf-8")
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            run_main([str(tmp / "sets_nosupp.yaml"), "--out", str(tmp / "run_nosupp")])
        check("a missing supplements folder refused", False)
    except SystemExit as e:
        check("a missing supplements folder refused", "supplements folder" in str(e), e)

    cells = cell_changes(tmp / "run1", tmp / "run2", "annotated")
    check("cell change with the disagreement before and after",
          ("annotated", "paper_a", "tool_analysis", "1", "0", "-", "FN") in cells, cells)
    check("no change on the other paper", all(c[1] == "paper_a" for c in cells), cells)
    plain = cell_changes(tmp / "run1", tmp / "run2", "plain")
    check("sets without a workbook: no disagreement column",
          plain and all(c[5] == "" and c[6] == "" for c in plain), plain)
    rows = row_changes(tmp / "run1", tmp / "run2", "annotated", "tools")
    check("row changes: a gone row and a new negated row",
          any(r[2] == "NVivo" and r[4] is None for r in rows)
          and any(r[2] == "NVivo" and r[3] is None and r[4][2] == "True" for r in rows), rows)
    start = "Codes were made in NVivo by the first author, who read each of the included study reports "
    for run, negated in (("ra", "False"), ("rb", "True")):
        folder = tmp / run / "s" / "hits"
        folder.mkdir(parents=True)
        with open(folder / "p.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, ["dimension", "item", "sentence", "use", "use_basis",
                                   "negation_suspected"])
            w.writeheader()
            w.writerow(dict(dimension="tools", item="NVivo", sentence=start + "again.",
                            use="analysis", use_basis="stated", negation_suspected=negated))
            w.writerow(dict(dimension="tools", item="NVivo", sentence=start + "twice.",
                            use="analysis", use_basis="stated", negation_suspected="False"))
    rows = row_changes(tmp / "ra", tmp / "rb", "s")
    check("row changes: sentences with the same start are kept apart",
          len(rows) == 1 and rows[0][5].endswith("again."), rows)
    counts, one_input = compare_pair(tmp / "run1", "plain", "annotated")
    check("pdf_vs_xml counts (same input: all cells in both)",
          counts["papers"] == 2 and counts["pdf_only"] == counts["xml_only"] == 0
          and counts["both"] > 0 and not one_input, counts)
    for name, rows in (("pdf", ["a,1,1,0,1,,1", "b,0,1,1,0,,0", "c,1,1,1,1,,1"]), ("xml", ["a,1,0,0,0,1,1", "b,1,1,1,0,1,0", "d,1,1,1,1,1,1"])):
        (tmp / "pair" / name).mkdir(parents=True)
        (tmp / "pair" / name / "paper_item_table.csv").write_text("\n".join(["paper_id,tea,milk,cup,cup_strict,pot,jar", *rows]) + "\n", encoding="utf-8")
    counts, one_input = compare_pair(tmp / "pair", "pdf", "xml")
    # a: tea and jar in both, milk from the PDF only; b: milk and cup in both, tea from the XML only
    check("... counted by hand; not a strict column, an empty cell, or a paper of one input",
          counts == dict(papers=2, both=4, pdf_only=1, xml_only=1)
          and one_input == [("pdf", "a", "milk", "pdf_only"), ("pdf", "b", "tea", "xml_only")], (counts, one_input))
    (tmp / "pair.yaml").write_text("sets:\n  pdf: {input: v1}\n  xml: {input: v2}\npdf_xml_pairs:\n  - [pdf, xml]\n  - [pdf, xml]\n", encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()) as said:
        pair_main([str(tmp / "pair"), str(tmp / "pair.yaml"), "-v"])
    check("pdf_vs_xml.py: the cells of each pair, and the sum of all pairs",
          said.getvalue().count("    pdf a milk pdf_only\n") == 2
          and said.getvalue().endswith(f"All pairs: {dict(papers=4, both=8, pdf_only=2, xml_only=2)}\n"), said.getvalue())

    # structure_vs_xml: made-up sentence files. The PDF text has the
    # Methods heading with a section number, a running header, the table
    # before the Methods instead of after it, and the Results sentence
    # read as Methods.
    def sentences(path, rows):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["page", "part", "section", "is_heading", "sentence"])
            w.writerows(rows)
    intro = "Little is known about how reviews report the steps of their analysis in health research."
    meth = ["Two reviewers screened all titles and abstracts against the inclusion criteria.",
            "Data were coded line by line and grouped into descriptive themes by the team."]
    res = "Three analytical themes were developed from the descriptive themes across all studies."
    table = "Table 1 Characteristics of the included studies by country and year of publication"
    sentences(tmp / "x.csv", [["", "introduction", "Introduction", "True", "Introduction"],
                              ["", "introduction", "Introduction", "False", intro],
                              ["", "methods", "Methods", "True", "Methods"],
                              ["", "methods", "Methods", "False", meth[0]],
                              ["", "methods", "Methods", "False", meth[1]],
                              ["", "results", "Results", "True", "Results"],
                              ["", "results", "Results", "False", res],
                              ["", "tables_figures", "Table 1", "True", "Table 1"],
                              ["", "tables_figures", "Table 1", "False", table]])
    sentences(tmp / "p.csv", [["1", "introduction", "Introduction", "True", "1 Introduction"],
                              ["1", "introduction", "Introduction", "False", intro],
                              ["1", "tables_figures", "Table 1", "False", table],
                              ["2", "methods", "Methods", "True", "2 Methods"],
                              ["2", "methods", "Methods", "False", "Journal of Made-up Reviews 2026"],
                              ["2", "methods", "Methods", "False", meth[0] + " " + meth[1]],
                              ["2", "methods", "Methods", "False", res]])
    st = structure_compare(tmp / "x.csv", tmp / "p.csv")
    check("structure: all running text found, the header is extra",
          st["body_recall"] == 1.0 and st["body_precision"] < 1.0, st)
    check("structure: Methods found, Results lost to Methods (parts without order)",
          st["part_recall_methods"] == 1.0 and st["part_recall_results"] == 0.0
          and st["part_precision_methods"] < 1.0 and st["methods_pdf"] == "yes", st)
    check("structure: a numbered PDF heading counts as found, the lost Results heading not, "
          "a caption label is left out; a joined sentence lowers sentence_f1",
          abs(st["headings_found"] - 2 / 3) < 1e-9 and st["xml_headings"] == 4
          and st["sentence_f1"] < 1.0, st)

    # a sentence the XML has twice and the PDF once: two XML words map to
    # one PDF word, and the part precision stays at most 1
    twice = "Data were extracted by two reviewers working independently of each other."
    sentences(tmp / "x2.csv", [["", "methods", "Methods", "False", twice],
                               ["", "methods", "Methods", "False", twice]])
    sentences(tmp / "p2.csv", [["1", "methods", "Methods", "False", twice]])
    st2 = structure_compare(tmp / "x2.csv", tmp / "p2.csv")
    check("structure: part precision counts each PDF word once",
          st2["part_precision_methods"] == 1.0 and st2["part_recall_methods"] == 1.0, st2)
    # a phrase of the statements that also stands in another part, and
    # twice among the statements: no place of it is an error
    phrase = "read and approved the final version of the made-up report"
    rows = [["1", "methods", "Methods", "False", phrase],
            ["2", "back_matter", "Authors", "False", "Ann " + phrase + " Bob " + phrase]]
    sentences(tmp / "x4.csv", rows)
    sentences(tmp / "p4.csv", rows[::-1])
    st4 = structure_compare(tmp / "x4.csv", tmp / "p4.csv")
    check("structure: a repeated phrase is compared with all its places",
          st4["part_agreement"] == 1.0 and st4["part_recall_back_matter"] == 1.0
          and st4["part_precision_back_matter"] == 1.0, st4)
    # no text in common (e.g. a scanned PDF): sentence_f1 not measured
    sentences(tmp / "p3.csv", [["1", "unknown", "", "False", "zzz yyy xxx www vvv uuu"]])
    st3 = structure_compare(tmp / "x2.csv", tmp / "p3.csv")
    check("structure: no matched text gives an empty sentence_f1, not 1.0",
          st3["sentence_f1"] == "", st3)

from structure_vs_xml import short_maker  # noqa: E402
check("structure: PDF maker names without versions",
      [short_maker(v) for v in ("Adobe InDesign 15.1 (Windows)", "Adobe InDesign CS5.5",
                                "pdfTeX-1.40.21", "Adobe PDF Library 15.0; modified", "")]
      == ["Adobe InDesign", "Adobe InDesign", "pdfTeX", "Adobe PDF Library", ""])

# ppi_coverage: a tool that agrees with the reference on made-up papers;
# the PPI interval mostly holds the true rate and is narrower than the
# sample's own
import random  # noqa: E402
from ppi_coverage import simulate  # noqa: E402
_y = {f"P{i}": int(i % 5 == 0) for i in range(300)}
_f = dict(_y)
_res, _runs = simulate(_y, _f, 50, 50, random.Random(1))
check("ppi_coverage: an agreeing tool covers the rate with a narrower interval",
      _runs == 50 and _res["cov_ppi"] >= 0.9 and _res["width_ppi"] < _res["width_sample"]
      and abs(_res["bias"]) < 0.02, _res)
# a large corpus: 1 paper in 20 has the item and the tool misses it (not
# so in a small corpus only): the interval must hold the rate there too
_f2 = {p: int(v and int(p[1:]) % 20 != 0) for p, v in _y.items()}
_res2, _runs2 = simulate(_y, _f2, 100, 1000, random.Random(2), corpus=100000)
check("ppi_coverage --corpus: few one-sided errors in a large corpus are covered",
      _runs2 == 1000 and _res2["cov_ppi"] >= 0.93 and _res2["width_ppi"] < _res2["width_sample"],
      _res2)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
