"""Tests for evaluation/pdf_xml_report.py, evaluation/speed.py and
corpus/draw_years.py, with made-up runs, papers and answers (no network)."""
import contextlib
import csv
import io
import json
import math
import shutil
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / d) for d in ("evaluation", "corpus", "tests", "src")]
import draw_years  # noqa: E402
import pdf_xml_report as report  # noqa: E402
import speed  # noqa: E402
from make_pdf import make_pdf  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def near(a, b, by=0.0005):
    return abs(a - b) <= by


# --- the estimate and its interval ---------------------------------------------
# 30 of 100 papers: the variance p (1 - p) / 99 is that of 99 papers, so the
# interval is Wilson's for 99 papers with t(99) = 1.9842
def wilson(p, n, t):
    middle, half = p + t * t / (2 * n), t * math.sqrt(p * (1 - p) / n + t * t / (4 * n * n))
    return [(middle + s * half) / (1 + t * t / n) for s in (-1, 1)]


shares = [(int(k < 30), 1, 1, k) for k in range(100)]
e = report.estimate(shares)
low, high = wilson(0.3, 99, 1.9842)
check("a share of papers has Wilson's interval", e["value"] == 0.3 and e["units"] == 100
      and near(e["low"], low) and near(e["high"], high), (e, low, high))
# 20 journals of 5 papers that are all alike are worth 20 papers: 6 of 20, t(19) = 2.0930
e = report.estimate([(int(k // 5 < 6), 1, 1, k // 5) for k in range(100)])
low, high = wilson(0.3, 19, 2.0930)
check("papers of a journal that are all alike count as one", e["units"] == 20
      and near(e["low"], low) and near(e["high"], high), (e, low, high))
# words of papers of unequal length: 90 of 100 and 10 of 300
e = report.estimate([(90, 100, 1, 0), (10, 300, 1, 1)])
check("a pooled share is over the words, without an interval for two papers",
      e["value"] == 0.25 and e["low"] is None and e["high"] is None, e)
e = report.estimate([(1, 1, 3, 0), (0, 1, 1, 1)])
check("a paper with weight 3 counts three times", e["value"] == 0.75, e)
e = report.estimate([(k % 2 * 2 - 1, 1, 1, k) for k in range(100)], difference=True)
half = 1.9842 * math.sqrt(1 / 99)
check("a difference may be negative and has a symmetric interval",
      e["value"] == 0 and near(e["low"], -half) and near(e["high"], half), e)
e = report.estimate([(1, 1, 1, k) for k in range(100)])
check("all found: the interval still has a lower end under 1",
      e["value"] == 1.0 and e["high"] == 1.0 and near(e["low"], 100 / (100 + 1.9842 ** 2)), e)

# --- a report from two made-up runs ----------------------------------------------
INTRO = "Little is known about how the people of a small town use their library in the winter."
METHODS = "We asked the readers of three reading rooms how often they had come in the week before."
SENTENCES = ["page", "part", "section", "is_heading", "sentence"]
PAPERS = ["paper_id", "error", "qc", "qc_reasons", "qc_lost_signs", "qc_tagged"]
CELLS = ["paper_id", "table", "page", "row", "col", "role", "text", "header", "row_label", "table_check"]


def write(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(columns)
        w.writerows(rows)


def text(heading, methods_part):
    return [["1", "introduction", "Introduction", "True", "Introduction"],
            ["1", "introduction", "Introduction", "False", INTRO],
            *([["1", "methods", "Methods", "True", "Methods"]] if heading else []),
            ["1", methods_part, "", "False", METHODS]]


def cells(pid, value):
    return [[pid, "Table 1", "", 1, 1, "header", "Town", "", "", ""], [pid, "Table 1", "", 1, 2, "header", "Books", "", "", ""],
            [pid, "Table 1", "", 2, 1, "body", "North", "Town", "", ""],
            [pid, "Table 1", "", 2, 2, "body", value, "Books", "North", ""]]


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # P1 is read well, P2 loses its Methods heading and a minus, P3 is a PDF
    # that cannot be read, P4 has an XML that cannot be read, P5 is a review
    for pid in ("P1", "P2", "P3", "P5"):
        write(tmp / "xml/sentences" / f"{pid}.csv", SENTENCES, text(True, "methods"))
    for pid, heading, part in (("P1", True, "methods"), ("P2", False, "introduction"), ("P5", True, "methods")):
        write(tmp / "pdf/sentences" / f"{pid}.csv", SENTENCES, text(heading, part))
    write(tmp / "xml/papers.csv", PAPERS, [[p, "", "", "", "", ""] for p in ("P1", "P2", "P3", "P5")]
          + [["P4", "not readable as XML", "check", "", "", ""]])
    write(tmp / "pdf/papers.csv", PAPERS, [["P1", "", "ok", "", "0", "yes"], ["P2", "", "ok", "", "2", "no"],
                                           ["P3", "not readable as PDF", "check", "not read", "", ""],
                                           ["P4", "", "ok", "", "0", "no"], ["P5", "", "ok", "", "0", "no"]])
    write(tmp / "xml/paper_item_table.csv", ["paper_id", "fund"],
          [["P1", 1], ["P2", 0], ["P3", 1], ["P4", ""], ["P5", 1]])
    write(tmp / "pdf/paper_item_table.csv", ["paper_id", "fund"],
          [["P1", 1], ["P2", 1], ["P3", ""], ["P4", 0], ["P5", 1]])
    write(tmp / "xml/tables.csv", CELLS, cells("P1", "-12") + cells("P2", "-34") + cells("P3", "56"))
    write(tmp / "pdf/tables.csv", CELLS, cells("P1", "-12") + cells("P2", "34"))
    write(tmp / "sample.csv", ["paper_id", "year", "article_type", "publisher", "journal", "seen_journal", "weight"],
          [["P1", 2020, "research-article", "Press A", "J1", "yes", 2], ["P2", 2020, "research-article", "Press A", "J2", "no", 2],
           ["P3", 2021, "research-article", "Press B", "J2", "no", 4], ["P4", 2021, "research-article", "Press B", "J3", "no", 4],
           ["P5", 2021, "review-article", "Press B", "J3", "no", 1]])
    papers, left_out = report.read_papers(report.read_csv(tmp / "sample.csv"), tmp / "xml", tmp / "pdf")
    by_id = {p["paper_id"]: p for p in papers}
    # the columns of papers.csv as they are now, and as they were called up to release 0.4.0 (above)
    shutil.copytree(tmp / "pdf", tmp / "now")
    write(tmp / "now/papers.csv", ["paper_id", "error", "reading", "reading_notes", "reading_lost_signs", "reading_tagged"],
          [["P1", "", "ok", "", "0", "yes"], ["P2", "", "ok", "", "2", "no"], ["P3", "not readable as PDF", "note", "not read", "", ""],
           ["P4", "", "ok", "", "0", "no"], ["P5", "", "ok", "", "0", "no"]])
    now, _ = report.read_papers(report.read_csv(tmp / "sample.csv"), tmp / "xml", tmp / "now")
    got = [[(p["paper_id"], p["noted"], p["reasons"], p["signs_lost"], p["tagged"]) for p in ps] for ps in (papers, now)]
    check("the notes on the reading, by their old and new names", got == 2 * [[
        ("P1", "no", "", "no", "yes"), ("P2", "no", "", "yes", "no"), ("P3", "yes", "not read", "no", ""), ("P5", "no", "", "no", "no")]], got)
    check("a paper whose XML cannot be read is left out and named",
          list(by_id) == ["P1", "P2", "P3", "P5"] and left_out == ["P4"], (list(by_id), left_out))
    m = by_id["P3"]["measures"]
    check("a PDF that cannot be read: nothing of its text, headings, tables and items was found",
          [m[k] for k in ("body_recall", "headings_found", "methods_recall", "tables_found", "fund: rate from PDF")]
          == [(0.0, 1), (0.0, 1), (0.0, 17), (0, 1), (0, 1)] and "body_precision" not in m
          and "cells_found" not in m, m)
    m = by_id["P2"]["measures"]
    check("the words, cells and signs of a paper are counted",
          [m[k] for k in ("headings_found", "methods_recall", "cells_found", "minus_lost", "fund: PDF minus XML")]
          == [(0.5, 1), (0.0, 17), (2, 2), (1, 1), (1, 1)], m)
    main = [p for p in papers if p["article_type"] == report.MAIN]
    s = report.summarise(main, "headings_found")
    check("papers are weighted: (2 x 1 + 2 x 0.5 + 4 x 0) / 8", s["value"] == 0.375 and s["papers"] == 3
          and s["journals"] == 2 and s["median"] == 0.5, s)
    s = report.summarise(main, "minus_lost")
    check("lost signs are a count without an interval", report.cell(s) == "1 of 2" and s["low"] is None, s)
    check("other article types are only in their own group",
          [(c, g) for c, g, ps in report.groups(main + [by_id["P5"]] * 10) if any(p["paper_id"] == "P5" for p in ps)]
          == [("article_type", "review-article")])
    with contextlib.redirect_stdout(io.StringIO()):
        report.main([str(tmp / "sample.csv"), str(tmp / "xml"), str(tmp / "pdf"), "--out", str(tmp / "out")])
    page = (tmp / "out/report.md").read_text(encoding="utf-8")
    check("the report says what the PDFs of each year are like",
          "| 2020 | 2 | 50% | 0 | 50% |" in page and "| 2021 | 1 | 0% | 1 | 0% |" in page
          and "1 left out (XML not read): P4." in page, page)
    rows = {(r["by"], r["group"], r["measure"]): r for r in report.read_csv(tmp / "out/summary.csv")}
    check("summary.csv has the measures of a year", rows["year", "2020", "headings_found"]["value"] == "0.7500"
          and rows["year", "2020", "headings_found"]["papers"] == "2", rows.get(("year", "2020", "headings_found")))

many = [dict(paper_id=f"Q{k}", weight=1.0, journal=f"J{k % 9}", measures={"headings_found": (k % 2, 1)})
        for k in range(40)]
s = report.summarise(many, "headings_found")
check("nine journals are too few: the interval is that of papers, with a star",
      s["journal_low"] is None and report.cell(s).endswith("*"), report.cell(s))

# 12 journals: J0 has 29 of 40 papers and the others one each, 1 / (0.725^2 + 11 x 0.025^2) = 1.9
one_big = [dict(p, journal=f"J{max(0, k - 28)}") for k, p in enumerate(many)]
s = report.summarise(one_big, "headings_found")
check("twelve journals, one with most of the papers: the interval is that of papers",
      s["journals"] == 12 and s["journal_low"] is None and s["low"] is not None
      and report.cell(s).endswith("*"), (s, report.cell(s)))
ten = [dict(p, journal=f"J{k % 10}") for k, p in enumerate(many)]
s = report.summarise(ten, "headings_found")
check("ten journals with four papers each are enough", s["journal_low"] is not None, s)

# --- the draw ----------------------------------------------------------------------
check("years and quotas", draw_years.parse_years("2016-2018,2021") == [2016, 2017, 2018, 2021]
      and draw_years.parse_quotas(["case-report=2", "a=b=3"]) == {"case-report": 2, "a=b": 3})
HEAD = ('<!DOCTYPE article><article xmlns:x="y" article-type="{kind}" xml:lang="{lang}"><front><journal-meta>'
        "<journal-title>Books &amp; Towns</journal-title><publisher-name>Press A</publisher-name></journal-meta></front></article>")


def answer(kind="research-article", lang="en", oa=True, pdf="a.pdf"):
    return draw_years.check(dict(version="PMC1.1", article_type="", reason="", pdf_key=pdf, journal="", publisher="",
                                 xml=HEAD.format(kind=kind, lang=lang).encode()), {"is_pmc_openaccess": oa})


a = answer()
check("an open access paper in English with a PDF can be taken",
      (a["reason"], a["article_type"], a["journal"], a["publisher"])
      == ("", "research-article", "Books & Towns", "Press A"), a)
check("why a paper cannot be taken",
      [answer(oa=False)["reason"], answer(lang="fr")["reason"], answer(pdf="")["reason"]]
      == ["not open access", "not in English", "no PDF"])
kinds = ["research-article", "research-article", "letter", "review-article", "", "research-article", "review-article",
         "research-article"]
looked = {f"PMC{k}": dict(article_type=kind, reason="" if kind else "not in the bucket") for k, kind in enumerate(kinds)}
walked = draw_years.walk([dict(pmcid=p) for p in looked], {"research-article": 1, "review-article": 2}, looked.get, 3)
check("papers are taken in their order until every quota is full",
      [r for _, _, r in walked] == ["taken", "quota full", "other article type", "taken", "not in the bucket",
                                    "quota full", "taken"], [r for _, _, r in walked])
w = draw_years.weights(walked, {"research-article": 1, "review-article": 2}, 7000)
check("a weight is the papers of the frame that a paper stands for",
      w == {"research-article": 3000.0, "review-article": 1000.0}, w)


def work(n):
    return dict(id=f"https://openalex.org/W{n}", ids=dict(pmcid=f"https://www.ncbi.nlm.nih.gov/pmc/articles/{n}"),
                publication_year=2020, primary_location=dict(source=dict(
                    display_name="Books and Towns", host_organization_name="Press B")))


real = draw_years.sample_openalex.count, draw_years.sample_openalex.sample, draw_years.look_up, draw_years.fetch_aws.get
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "old.csv").write_text("id,note\nPMC3,read before\n", encoding="utf-8")
    (tmp / "journals.txt").write_text("BOOKS & TOWNS\n", encoding="utf-8")
    draw_years.sample_openalex.count = lambda query: 100
    draw_years.sample_openalex.sample = lambda query, n, seed, total: ("", [work(k) for k in range(1, 6)])
    draw_years.look_up = lambda p: dict(answer(), version=p + ".1")
    draw_years.fetch_aws.get = lambda url: b"%PDF"
    args = [str(tmp / "out"), "--years", "2020", "--seed", "1", "--quota", "research-article=4",
            "--exclude", str(tmp / "old.csv"), "--seen-journals", str(tmp / "journals.txt")]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            draw_years.main(args)
            try:
                again = draw_years.main(args)
            except SystemExit as error:
                again = str(error)
    finally:
        (draw_years.sample_openalex.count, draw_years.sample_openalex.sample, draw_years.look_up,
         draw_years.fetch_aws.get) = real
    rows = report.read_csv(tmp / "out/sample.csv")
    check("the sample leaves out papers of the lists, and has both files, the publisher and the weight",
          sorted(r["paper_id"] for r in rows) == ["PMC1.1", "PMC2.1", "PMC4.1", "PMC5.1"]
          and {(r["publisher"], r["journal"], r["seen_journal"], r["weight"]) for r in rows}
          == {("Press B", "Books & Towns", "yes", "25.00")}
          and len(list((tmp / "out/pdf").iterdir())) == len(list((tmp / "out/xml").iterdir())) == 4, rows)
    year = json.loads((tmp / "out/draw.json").read_text(encoding="utf-8"))["years"]["2020"]
    check("draw.json says how the sample came about",
          (year["frame"], year["drawn"], year["excluded"], year["looked_up"]) == (100, 5, 1, 4), year)
    check("a sample is drawn once", str(again).endswith("a sample is drawn once."), again)

# --- speed ---------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    make_pdf(tmp / "a.pdf", [[INTRO, METHODS], [INTRO]])
    (tmp / "b.pdf").write_bytes(b"no PDF")
    with contextlib.redirect_stdout(io.StringIO()) as printed:
        speed.main([str(tmp / "a.pdf"), str(tmp / "b.pdf"), "--out", str(tmp / "speed.csv")])
    rows = report.read_csv(tmp / "speed.csv")
    check("speed: time and pages of each paper, and what was not read",
          [(r["paper_id"], r["pages"], bool(r["error"])) for r in rows] == [("a", "2", False), ("b", "", True)]
          and all(float(r["seconds"]) >= 0 for r in rows), rows)
    check("speed: the summary names the computer and the versions",
          all(f"| {k} | " in printed.getvalue() for k in ("processor", "system", "Python", "pypdfium2"))
          and "| not read | 1 |" in printed.getvalue(), printed.getvalue())

    with mock.patch.object(speed, "pages_of", lambda path: time.sleep(0.5) or 2):
        with contextlib.redirect_stdout(io.StringIO()):
            speed.main([str(tmp / "b.pdf"), "--out", str(tmp / "speed.csv")])
    rows = report.read_csv(tmp / "speed.csv")
    check("speed: counting the pages is not in the time", float(rows[0]["seconds"]) < 0.5, rows)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
