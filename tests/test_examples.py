"""Run batch, workbook, compare, map and export one after the other on four
made-up papers for the thematic synthesis profile (tests/ts_example/), and check
the results. The examples for users: test_worked_example.py."""
import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "tests" / "ts_example"
PAPERS = ["example_a", "example_b", "example_c", "example_d"]
checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def run(cwd, *args):
    r = subprocess.run([sys.executable] + [str(a) for a in args], cwd=cwd,
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout + r.stderr


def rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


CLI = ROOT / "src" / "cli.py"
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    code, out = run(tmp, CLI, "batch", ROOT / "tests/profiles/thematic_synthesis.yaml", EX / "papers", "--out", "out")
    check("batch on the examples", code == 0, out)
    papers = {r["paper_id"]: r for r in rows(tmp / "out" / "papers.csv")}
    check("four papers read", sorted(papers) == PAPERS and not any(r["error"] for r in papers.values()),
          papers)
    check("example_d has no Methods part, the others have one",
          [papers[p]["methods_found"] for p in PAPERS] == ["yes", "yes", "yes", "no"], papers)

    table = {r["paper_id"]: r for r in rows(tmp / "out" / "paper_item_table.csv")}
    check("example_a: NVivo used for analysis (stated)",
          table["example_a"]["tool_analysis"] == "1" and table["example_a"]["tool_analysis_strict"] == "1",
          table["example_a"])
    check("example_a: the three stages and CERQual found",
          all(table["example_a"][i] == "1" for i in ("stage_1", "stage_2", "stage_3", "confidence_cerqual")),
          table["example_a"])
    hits_a = rows(tmp / "out" / "hits" / "example_a.csv")
    check("example_a: no hit from the Introduction", {h["part"] for h in hits_a} == {"methods"},
          {h["part"] for h in hits_a})
    hits_b = rows(tmp / "out" / "hits" / "example_b.csv")
    manual = [h for h in hits_b if h["use"] == "analysis"]
    check("example_b: coding by hand is not negated",
          manual and manual[0]["negation_suspected"] == "False", hits_b)
    check("example_b: 'We did not use GRADE-CERQual' negated, CERQual not counted",
          any(h["negation_suspected"] == "True" and "CERQual" in h["sentence"] for h in hits_b)
          and table["example_b"]["confidence_cerqual"] == "0", table["example_b"])
    check("example_d: no hits", table["example_d"]["stage_1"] == "0"
          and papers["example_d"]["hits"] == "0", papers["example_d"])

    code, out = run(tmp, CLI, "workbook", "reference.xlsx", *PAPERS, "--items", ROOT / "tests/profiles/items_ts.yaml")
    check("workbook made", code == 0, out)
    code, out = run(tmp, EX / "fill_workbook.py", "reference.xlsx")
    check("workbook filled", code == 0 and "Filled 4 papers" in out, out)

    hits = [f"out/hits/{p}.csv" for p in PAPERS]
    code, out = run(tmp, CLI, "compare", "reference.xlsx", *hits, "--papers", "out/papers.csv",
                    "--out", "disagreements.csv", "--results", "results.csv")
    check("compare ran", code == 0, out)
    dis = sorted((r["paper_id"], r["item_id"], r["mode"], r["kind"])
                 for r in rows(tmp / "disagreements.csv"))
    expected = [("example_d", "stage_1", "all", "FN"), ("example_d", "stage_1_term", "all", "FN"),
                ("example_d", "stage_2", "all", "FN"), ("example_d", "stage_2_term", "all", "FN"),
                ("example_d", "tool_analysis", "lenient", "FN"),
                ("example_d", "tool_analysis", "strict", "FN")]
    check("only the example_d misses disagree with the reference", dis == expected, dis)

    code, out = run(tmp, CLI, "map", "out/paper_item_table.csv", "--papers", "out/papers.csv",
                    "--out", "map", "--items", ROOT / "tests/profiles/items_ts.yaml")
    check("map ran", code == 0, out)
    rates = {r["item_id"]: r for r in rows(tmp / "map" / "rates.csv")
             if r["group_by"] == "all" and r["column"] == r["item_id"]}
    check("map: raw rate of tool_screening is 2 of 4",
          rates["tool_screening"]["found"] == "2" and rates["tool_screening"]["papers"] == "4",
          rates.get("tool_screening"))

    code, out = run(tmp, CLI, "export", "out", "--html", "review.html", "--items", ROOT / "tests/profiles/items_ts.yaml")
    check("export wrote the viewer page", code == 0 and (tmp / "review.html").is_file(), out)

    # a reference file naming a paper that is not in the workbook is refused
    (tmp / "bad.yaml").write_text("example_x:\n  stage_1: yes\n", encoding="utf-8")
    code, out = run(tmp, EX / "fill_workbook.py", "reference.xlsx", "bad.yaml")
    check("fill_workbook refuses a paper not in the workbook",
          code != 0 and "example_x" in out, out)

print(f"{sum(checks)}/{len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
