"""Test the judgement rule (src/judge.py) and the batch run (src/batch.py)
with made-up papers (no real paper is stored)."""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from errors import MethodTraceError  # noqa: E402
from batch import batch, find_papers, methods_words, paper_ids  # noqa: E402
from judge import column_name, found_rows, judge, judged_items  # noqa: E402

PROFILE = ROOT / "tests/profiles/thematic_synthesis.yaml"
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


# --- the rule ------------------------------------------------------------
ITEMS = [
    dict(id="tool_analysis", status="active", match=dict(dimension="tools", use="analysis")),
    dict(id="tool_use_unspecified", status="active",
         match=dict(dimension="tools", use="unspecified")),
    dict(id="cerqual", status="active",
         match=dict(dimension="assessments", item="GRADE-CERQual")),
    dict(id="registration", status="active", match=dict(dimension="registration")),
    dict(id="old", status="retired", match=dict(dimension="tools", use="analysis")),
    dict(id="person", status="active"),
]


def row(dimension, item, use="", basis="", negated=False):
    return dict(dimension=dimension, item=item, use=use, use_basis=basis,
                negation_suspected=negated, sentence="s", part="methods", section="")


rows = [row("tools", "NVivo", "analysis", "context"),
        row("tools", "Covidence", "reference_management|screening", "stated"),
        row("assessments", "GRADE-CERQual", negated=True),
        row("registration", "PROSPERO")]
judged = {column_name(i, m): bool(f) for i, m, f in judge(rows, ITEMS)}
check("judged items: active with a match only",
      [i["id"] for i in judged_items(ITEMS)]
      == ["tool_analysis", "tool_use_unspecified", "cerqual", "registration"])
check("tool item: lenient found, strict not (use from context)",
      judged["tool_analysis"] and not judged["tool_analysis_strict"], judged)
check("tool_use_unspecified has one judgement (not a tool use)",
      "tool_use_unspecified_strict" not in judged, judged)
check("negated row does not count", judged["cerqual"] is False, judged)
check("negated row counts with keep_negated",
      bool(found_rows(rows, ITEMS[2], "all", keep_negated=True)))
check("dimension alone matches any item", judged["registration"], judged)
check("several uses: each counts",
      bool(found_rows(rows, dict(id="x", match=dict(dimension="tools", use="screening")),
                      "strict")))
check("CSV value 'True' is a negation",
      not found_rows([dict(row("registration", "PROSPERO"), negation_suspected="True")],
                     ITEMS[3], "all"))

# --- the batch -----------------------------------------------------------
PAPER = """<?xml version="1.0" encoding="UTF-8"?>
<article><front><article-meta>
  <title-group><article-title>A made-up review</article-title></title-group>
</article-meta></front>
<body>
  <sec sec-type="intro"><title>Background</title>
    <p>Many reviews use NVivo for coding.</p></sec>
  <sec sec-type="methods"><title>Methods</title>
    <p>The review was registered with PROSPERO. We did not use GRADE-CERQual.</p>
    <p>Findings were coded line by line in NVivo 12.</p></sec>
  <sec sec-type="results"><title>Results</title><p>We found three themes.</p></sec>
</body></article>
"""
NO_METHODS = """<?xml version="1.0"?>
<article><body><sec><title>Introduction</title><p>Many reviews use NVivo for coding.</p></sec></body></article>
"""

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "in" / "sub").mkdir(parents=True)
    (tmp / "in" / "paper_a.xml").write_text(PAPER, encoding="utf-8")
    (tmp / "in" / "paper_b.nxml").write_text(NO_METHODS, encoding="utf-8")
    (tmp / "in" / "broken.xml").write_text("<article><body>", encoding="utf-8")
    (tmp / "in" / "notes.txt").write_text("not a paper", encoding="utf-8")
    (tmp / "in" / "sub" / "paper_c.xml").write_text(PAPER, encoding="utf-8")

    papers = find_papers([tmp / "in"])
    check("folder: papers only, sorted, no subfolders",
          [p.name for p in papers] == ["broken.xml", "paper_a.xml", "paper_b.nxml"],
          [p.name for p in papers])
    check("--recursive reads subfolders",
          "paper_c.xml" in [p.name for p in find_papers([tmp / "in"], recursive=True)])
    (tmp / "dup").mkdir()
    (tmp / "dup" / "paper_a.pdf").write_bytes(b"%PDF")
    try:
        paper_ids(papers + [tmp / "dup" / "paper_a.pdf"])
        check("two files with one id are refused", False)
    except MethodTraceError:
        check("two files with one id are refused", True)
    try:
        paper_ids([tmp / "in" / "paper_a.xml", tmp / "dup" / "PAPER_A.pdf"])
        check("ids that differ only in case are refused", False)
    except MethodTraceError:
        check("ids that differ only in case are refused", True)
    check("a file named twice is read once",
          [p.name for p in find_papers([tmp / "in" / "paper_a.xml", tmp / "in"])]
          == ["paper_a.xml", "broken.xml", "paper_b.nxml"])

    out = tmp / "out"
    batch(PROFILE, papers, out, log=None)

    # --jobs: papers read in several processes, the same files, in the same
    # order. By the command: a new process starts the main script again
    def files(folder):
        return {str(p.relative_to(folder)): p.read_bytes()
                for p in sorted(folder.rglob("*")) if p.is_file()}
    runs = [subprocess.run([sys.executable, str(ROOT / "src" / "batch.py"), str(PROFILE),
                            *map(str, papers), "--out", str(tmp / f"jobs{n}"), "--sentences",
                            "--tables", "--jobs", str(n)], capture_output=True, text=True)
            for n in (1, 3)]
    one, three = files(tmp / "jobs1"), files(tmp / "jobs3")
    check("--jobs 3 writes the same files as --jobs 1",
          [r.returncode for r in runs] == [0, 0] and one == three
          and "paper_items.csv" in one and "tables.csv" in one,
          (runs[1].stderr[-500:], [k for k in one if one[k] != three.get(k)]))
    check("--jobs: the hits are those of a run without it",
          files(out / "hits") == files(tmp / "jobs3" / "hits"))
    try:
        batch(PROFILE, papers, tmp / "jobs0", log=None, jobs=0)
        check("--jobs 0 is refused", False)
    except MethodTraceError:
        check("--jobs 0 is refused", True)
    read = lambda name: list(csv.DictReader(open(out / name, encoding="utf-8-sig")))  # noqa: E731
    papers_csv = {r["paper_id"]: r for r in read("papers.csv")}
    table = {r["paper_id"]: r for r in read("paper_item_table.csv")}
    long = {(r["paper_id"], r["item_id"], r["mode"]): r for r in read("paper_items.csv")}

    check("one hits file per paper",
          sorted(p.name for p in (out / "hits").iterdir())
          == ["broken.csv", "paper_a.csv", "paper_b.csv"])
    check("broken file: error, empty table row, batch goes on",
          papers_csv["broken"]["error"].startswith("not readable as XML")
          and set(v for k, v in table["broken"].items() if k != "paper_id") == {""},
          papers_csv["broken"])
    check("paper without Methods is flagged", papers_csv["paper_b"]["methods_found"] == "no")

    a = table["paper_a"]
    check("tool analysis found (lenient and strict)",
          a["tool_analysis"] == "1" and a["tool_analysis_strict"] == "1", a)
    check("registration found", a["registration"] == "1", a)
    check("negated CERQual not found", a["confidence_cerqual"] == "0", a)
    check("NVivo in the introduction is not counted for paper_b",
          table["paper_b"]["tool_analysis"] == "0", table["paper_b"])
    ev = long[("paper_a", "tool_analysis", "lenient")]["evidence"]
    check("evidence names part, section and sentence",
          ev.startswith("[methods | Methods] NVivo (analysis): Findings were coded"), ev)
    check("draft items are not in the table; active checking items are, once (no strict)",
          "check_analysis_third_person" not in a and "q_position" not in a
          and "check_selection_independent" in a
          and "check_selection_independent_strict" not in a, list(a))
    check("Methods words: Methods part only, headings left out",
          papers_csv["paper_a"]["methods_words"] == "20", papers_csv["paper_a"])
    check("versions on every row",
          all(r["tool_version"] and r["items_version"] for r in read("paper_items.csv")))

    listed = {r["column"]: r for r in read("item_accuracy.csv")}
    check("item_accuracy.csv without accuracy: empty Se, person_decides marked",
          listed["tool_analysis"]["se"] == ""
          and listed["tool_analysis"]["person_decides"] == "no"
          and listed["check_analysis_checked"]["person_decides"] == "yes", listed)
    with open(tmp / "acc.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "mode", "TP", "FP", "FN", "TN"])
        w.writerow(["tool_analysis", "lenient", 40, 2, 1, 57])
    batch(PROFILE, papers, tmp / "out2", log=None, accuracy_path=tmp / "acc.csv")
    t2 = {r["column"]: r for r in csv.DictReader(open(tmp / "out2" / "item_accuracy.csv",
                                                       encoding="utf-8-sig"))}
    check("item_accuracy.csv with accuracy: Se, Sp and PPV",
          t2["tool_analysis"]["se"] == "0.9756" and t2["tool_analysis"]["ppv"] == "0.9524"
          and t2["tool_analysis_strict"]["se"] == "", t2["tool_analysis"])
    # review 6: no accuracy for --all-parts hits; old hits files of other
    # papers in the output folder stop the run; all_parts in papers.csv
    try:
        batch(PROFILE, papers, tmp / "out3", log=None, all_parts=True,
              accuracy_path=tmp / "acc.csv")
        check("--accuracy with --all-parts refused", False)
    except MethodTraceError as e:
        check("--accuracy with --all-parts refused", "--all-parts" in str(e), e)
    (tmp / "out2" / "hits" / "old_paper.csv").write_text("x\n", encoding="utf-8")
    try:
        batch(PROFILE, papers, tmp / "out2", log=None)
        check("old hits files of other papers refused", False)
    except MethodTraceError as e:
        check("old hits files of other papers refused", "old_paper" in str(e), e)
    batch(PROFILE, papers, tmp / "out4", log=None, all_parts=True)
    ap_rows = list(csv.DictReader(open(tmp / "out4" / "papers.csv", encoding="utf-8-sig")))
    check("papers.csv says all_parts", all(r["all_parts"] == "yes" for r in ap_rows), ap_rows)

# the summary line: "hits come only from the part before the first
# heading" holds for a profile that reads the Methods alone, not for one
# that reads the whole paper (review 15)
import contextlib as _cl  # noqa: E402
import io as _io  # noqa: E402
from batch import main as batch_main  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    (tmp / "paper_b.nxml").write_text(NO_METHODS, encoding="utf-8")
    said = {}
    for prof, given in (("thematic_synthesis", str(PROFILE)), ("transparency", "transparency")):
        buf = _io.StringIO()
        with _cl.redirect_stdout(buf), _cl.redirect_stderr(_io.StringIO()):
            batch_main([given, str(tmp / "paper_b.nxml"), "--out",
                        str(tmp / ("out_" + prof))])
        said[prof] = buf.getvalue()
check("batch summary: the Methods-only warning only for a Methods-only profile",
      "before the first heading" in said["thematic_synthesis"]
      and "1 without a Methods heading" in said["transparency"]
      and "before the first heading" not in said["transparency"], said)

check("methods_words counts hyphenated words once",
      methods_words([dict(part="methods", sentence="Line-by-line coding was done.")]) == 4)


# Any other error is written in papers.csv and the batch goes on
import batch as batch_module  # noqa: E402
from matcher import load_profile  # noqa: E402
real_run = batch_module.run
batch_module.run = lambda *a, **k: (_ for _ in ()).throw(ValueError("made-up bug"))
try:
    _, _, err = batch_module.read_one(load_profile(PROFILE), "x.pdf", False)
    check("an unexpected error is returned, not raised", err == "error while reading: ValueError: made-up bug", err)
    try:
        batch_module.read_one(load_profile(PROFILE), "x.pdf", False, stop_on_error=True)
        check("stop_on_error raises", False)
    except ValueError:
        check("stop_on_error raises", True)
finally:
    batch_module.run = real_run

from batch import evidence  # noqa: E402
two_tools = [dict(item=name, use="analysis", page="", part="methods", section="Synthesis",
                  sentence="Codes were made in NVivo and Excel.") for name in ("NVivo", "Excel")]
lines = evidence(two_tools).splitlines()
check("evidence: one line per hit row (two tools in one sentence)",
      len(lines) == 2 and "NVivo (analysis)" in lines[0] and "Excel (analysis)" in lines[1], lines)
same = [dict(item="NVivo", use="", page="", part="methods", section=s, sentence="NVivo was used.")
        for s in ("Screening", "Synthesis")]
check("evidence: the same short sentence in two sections is shown twice",
      len(evidence(same).splitlines()) == 2, evidence(same))
check("evidence: a hit row repeated is shown once", len(evidence(same[:1] * 2).splitlines()) == 1)
# match.parts: "planned" in methods and "done" in results as two items
PART_ITEMS = [
    {"id": "planned", "status": "active",
     "match": {"dimension": "stats", "item": "Meta-regression", "parts": ["methods"]}},
    {"id": "done", "status": "active",
     "match": {"dimension": "stats", "item": "Meta-regression", "parts": ["results", "tables_figures"]}},
    {"id": "anywhere", "status": "active", "match": {"dimension": "stats", "item": "Meta-regression"}},
]
part_rows = [{"dimension": "stats", "item": "Meta-regression", "part": "methods",
              "negation_suspected": "False"}]
got = {column_name(i, m): bool(f) for i, m, f in judge(part_rows, PART_ITEMS)}
check("match parts: a methods row counts for the methods item only",
      got == {"planned": True, "done": False, "anywhere": True}, got)
part_rows.append(dict(part_rows[0], part="results"))
got = {column_name(i, m): bool(f) for i, m, f in judge(part_rows, PART_ITEMS)}
check("match parts: a results row makes the results item found",
      got == {"planned": True, "done": True, "anywhere": True}, got)
try:
    judged_items([{"id": "bad", "status": "active",
                   "match": {"dimension": "stats", "parts": ["method"]}}])
    refused = False
except ValueError:
    refused = True
check("match parts: an unknown part name is refused", refused)

try:
    judged_items([{"id": "bad", "status": "active", "match": {"item": "NVivo"}}])
    refused = False
except ValueError as e:
    refused = "dimension" in str(e)
check("a match without a dimension is refused", refused)

# match parts: null is no part condition (it raised TypeError)
from judge import matches  # noqa: E402
check("match parts null: no part condition",
      matches({"dimension": "tools", "item": "NVivo", "part": "methods"},
              {"dimension": "tools", "parts": None}))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
