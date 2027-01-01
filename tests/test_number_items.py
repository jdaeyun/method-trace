"""Items that ask for a number (kind: number in the items file), from the
page or the workbook to `methodtrace map --numbers`: records.py,
annotate.py, make_workbook.py, agree.py, compare.py. The page itself:
tests/annotate_browser.js. All papers and numbers are made up."""
import contextlib
import csv
import hashlib
import io
import shutil
import sys
import tempfile
from pathlib import Path

import yaml
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "annotation")]
import agree  # noqa: E402
import annotate  # noqa: E402
import cli  # noqa: E402
import compare  # noqa: E402
import judge  # noqa: E402
import make_workbook  # noqa: E402
import upgrade_workbook  # noqa: E402
from records import NotSaved, RecordsFile, definition, tidy_number, tidy_numbers, tidy_value  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def equal(name, got, want):
    check(name, got == want, f"{got!r}, not {want!r}")


def refused(name, words, what, *args):
    try:
        got = what(*args)
    except (Exception, SystemExit) as e:        # noqa: BLE001  (which one: seen by its words)
        check(name, words in str(e), e)
    else:
        check(name, False, f"not refused: {got!r}")


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


def run(*args):
    """(what it printed, what it told, its exit code or None)"""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            cli.main([str(a) for a in args])
        except SystemExit as e:
            return out.getvalue(), err.getvalue() + str(e.code), e.code
    return out.getvalue(), err.getvalue(), None


ITEMS = [dict(id="trial", label="A trial", reported_if="It is one.", not_if="", status="active", eligibility=True),
         dict(id="tea", label="Tea", reported_if="It names tea.", not_if="", status="active", match=dict(dimension="d", item="tea")),
         dict(id="I2", kind="number", label="I2", reported_if="The main one, in percent.", not_if="", status="active")]

# --- the number as it is saved ---
equal("numbers in one form", [tidy_number(x) for x in ("48.50", " 48 ", "\u22120.20", "+3", ".5", "1e3", "-0", 48.0, "1234567")],
      ["48.5", "48", "-0.2", "3", "0.5", "1000", "0", "48", "1234567"])
equal("what is not only a number", [tidy_number(x) for x in ("48%", "48,5", "1,234", "about 48", "nan", "inf", "", "1 2", "\u0664\u0668")], [None] * 9)
equal("a value of a record", (tidy_value("value", "48.50"), tidy_value("value", "")), ("48.5", ""))
refused("... that is not a number is not saved", "without a unit or % sign", tidy_value, "value", "48%")
said = {("p1", "I2"): dict(reported="yes", value=48.5), ("p2", "I2"): dict(reported="yes", value=None), ("p3", "I2"): dict(reported="no", value="7"),
        ("p4", "I2"): dict(reported=None, value="12.0"), ("p5", "I2"): dict(reported="yes", value="5%"), ("p6", "I2"): dict(reported="unclear", value=""),
        ("p1", "tea"): dict(reported="yes", value="3")}
told = tidy_numbers(said, ITEMS)
equal("records: yes with a number, or none of the two", [(said[f"p{k}", "I2"]["reported"], said[f"p{k}", "I2"]["value"]) for k in range(1, 7)],
      [("yes", "48.5"), ("", ""), ("no", ""), ("yes", "12"), ("", ""), ("unclear", "")])
equal("... an item that asks for yes or no keeps its answer without the number", (said["p1", "tea"]["reported"], said["p1", "tea"]["value"]), ("yes", ""))
equal("... each told once", [t.split(":")[0] for t in told], ["p2 I2", "p3 I2", "p5 I2", "p5 I2", "p1 tea"])

# --- the items file ---
refused("another kind", "kind must be number", judge.judged_items, [dict(id="x", kind="Number")])
refused("a number item with a match", "no match", judge.judged_items, [dict(id="x", kind="number", match=dict(dimension="d"))])
equal("the tool judges no number item as yes or no", [i["id"] for i in judge.judged_items(ITEMS)], ["tea"])
check("another kind is another definition", definition(ITEMS[2]) != definition(dict(ITEMS[2], kind=None)))
equal("... that of a yes / no item is the one it was", definition(dict(label="Tea", reported_if="It names tea.", not_if="")), hashlib.sha256(b"Tea\0It names tea.\0").hexdigest()[:12])

# --- how far people agree ---
# Krippendorff (2011), "Computing Krippendorff's alpha-reliability", section D: 4 people, 12 units; interval data: 0.849
FOUR = [[1, 1, 1], [2, 2, 3, 2], [3, 3, 3, 3], [3, 3, 3, 3], [2, 2, 2, 2], [1, 2, 3, 4], [4, 4, 4, 4], [1, 1, 2, 1], [2, 2, 2, 2], [5, 5, 5], [1, 1], [3]]
equal("alpha for numbers: the published example", round(agree.number_alpha(FOUR), 3), 0.849)
# 10, 20 and 20, 20: within 2 x 50 + 0 = 100, over all 75: 1 - 3/4 x 100/75 = 0
check("... by hand", abs(agree.number_alpha([[10, 20], [20, 20]])) < 1e-12, agree.number_alpha([[10, 20], [20, 20]]))
equal("... none when all numbers are the same, or nobody shares a paper", (agree.number_alpha([[3, 3], [3, 3]]), agree.number_alpha([[1], [2]])), (None, None))

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    items = tmp / "items.yaml"
    items.write_text(yaml.safe_dump(dict(version="1.0", items=ITEMS)), encoding="utf-8")
    (tmp / "papers").mkdir()
    for k in range(1, 9):
        (tmp / "papers" / f"p{k}.xml").write_text(f"<article><body><p>Paper {k}.</p></body></article>", encoding="utf-8")

    def judged(name, answers):
        """A file of one person: {paper: (trial, tea, I2)}, an I2 that is a number is a yes."""
        made, spec = annotate.load_items(items)
        papers = [(p, tmp / "papers" / f"{p}.xml") for p in answers]
        file = RecordsFile(tmp / f"{name}.csv", annotate.new_rows(papers, made, tmp / "x.csv", str(items), "1.0"))
        for p, three in answers.items():
            for item, x in zip(ITEMS, three):
                if x is not None:
                    number = item["id"] == "I2" and x not in ("no", "unclear")
                    file.save(p, item["id"], dict(reported="yes", value=x) if number else dict(reported=x), name, "2026-12-01T00:00:00Z")
        return tmp / f"{name}.csv"

    y = "yes"
    ab = judged("AB", dict(p1=(y, y, "48"), p2=(y, "no", "60.0"), p3=(y, "no", "no"), p4=(y, "no", "12"), p5=("no", None, None), p6=(y, y, "7"), p7=(y, "no", "unclear")))
    cd = judged("CD", dict(p1=(y, y, "48.0"), p2=(y, "no", "60.5"), p3=(y, "no", "no"), p4=(y, "no", "no"), p5=("no", None, None), p6=(y, y, "7")))
    ef = judged("EF", dict(p1=(y, y, "47"), p2=(y, "no", "60")))
    equal("saved in one form, beside a yes", [(r["reported"], r["value"]) for r in read(ab) if r["item_id"] == "I2"][:3], [("yes", "48"), ("yes", "60"), ("no", "")])

    out, err, code = run("agree", ab, cd, "--items", items, "--out", tmp / "two.csv", "--final", tmp / "final.csv")
    rows = {(r["item_id"], r["mode"]): r for r in read(tmp / "two.csv")}
    equal("agree: whether there is a number, as for any item", [rows["I2", "all"][c] for c in ("papers", "both_yes", "first_only", "both_no")], ["5", "3", "1", "1"])
    # both gave one in p1, p2 and p6: 48 = 48, 60 and 60.5, 7 = 7
    equal("... and which number, in the papers where both gave one", [rows["I2", "number"][c] for c in ("people", "papers", "both_yes", "kappa", "alpha_ci_low")], ["AB, CD", "3", "", "", ""])
    check("... the same in 2 of 3, with an interval", rows["I2", "number"]["agreement"] == "0.6667" and 0 < float(rows["I2", "number"]["agreement_ci_low"]) < 0.2, rows["I2", "number"])
    check("... alpha: near 1, since 60 and 60.5 are close", float(rows["I2", "number"]["alpha"]) > 0.999, rows["I2", "number"])
    check("... no such row for a yes / no item", ("tea", "number") not in rows, rows.keys())
    line = next((x for x in out.splitlines() if x.startswith("I2 (number)")), "")
    check("... in the table printed: alpha, in the column of kappa, which says so", "kappa (number: alpha)" in out and "0.67 (0.09 to 0.99)  1.00" in line, out)
    final = {(r["paper_id"], r["item_id"]): r for r in read(tmp / "final.csv")}
    equal("final: the same number is final, another one or a number against none is to settle",
          [(final[f"p{k}", "I2"]["settled_by"], final[f"p{k}", "I2"]["value"]) for k in (1, 2, 3, 4, 6)],
          [("agreement", "48"), ("discussion", ""), ("agreement", ""), ("discussion", ""), ("agreement", "7")])
    equal("... with what each had said", [final["p2", "I2"][f"person{n}_value"] for n in (1, 2)], ["60", "60.5"])
    plain_table = agree.table([dict(item_id="tea", mode="all", people="AB, CD", papers=3, agreement="0.6667", kappa="0.4")], False)
    equal("... and kappa alone without such an item", [x.split() for x in plain_table.splitlines()],
          [["item", "papers", "agreement", "kappa", "on", "yes", "on", "no"], ["tea", "3", "0.67", "0.40", "-", "-"]])
    three = tmp / "three.csv"
    run("agree", ab, cd, ef, "--items", items, "--out", three)
    first = next(r for r in read(three) if r["mode"] == "number")
    # pairs: p1 48 48 47 (1 of 3), p2 60 60.5 60 (1 of 3), p6 7 7 (1 of 1)
    equal("three people: a row for all, by pairs of numbers of the same paper, without an interval",
          [first[c] for c in ("people", "papers", "agreement", "agreement_ci_low")], ["all", "3", "0.4286", ""])

    gap = read(cd)
    next(r for r in gap if (r["paper_id"], r["item_id"]) == ("p1", "I2"))["value"] = ""
    out, err, code = run("agree", ab, save(tmp / "gap.csv", gap), "--items", items, "--final", tmp / "gap_final.csv")
    mine = next(r for r in read(tmp / "gap_final.csv") if (r["paper_id"], r["item_id"]) == ("p1", "I2"))
    check("a yes without its number is told, and has to be settled", "gap.csv: p1 I2: reported yes but no number" in err
          and mine["settled_by"] == "discussion", (err, mine))

    # --- compare, and what map --numbers gets ---
    tool = [dict(paper_id=f"p{k}", I2=x) for k, x in enumerate(("48", "61", "33", "none", "80", "7", "5", "90"), 1)]
    save(tmp / "paper_values.csv", tool)
    save(tmp / "values.csv", [dict(paper_id="p2", item="I2", value="61", used="1", page="2", part="results", sentence="It was 61.")])
    out, err, code = run("compare", ab, "--items", items, "--values", tmp / "paper_values.csv", "--reference-numbers", tmp / "mine.csv", "--out", tmp / "wrong.csv")
    # judged and eligible with an answer: p1 p2 p3 p4 p6
    check("compare: only numbers, without hits files", code is None and "I2: the tool and the person give the same for 2 of 5 judged papers (40%" in out, (out, err))
    equal("... each paper in which they differ, not the one that is not eligible",
          [(r["paper_id"], r["mode"], r["kind"], r["reference"], r["tool"], r["tool_rows"]) for r in read(tmp / "wrong.csv")],
          [("p2", "number", "another number", "60", "61", "[results] It was 61."), ("p4", "number", "missed", "12", "none", ""),
           ("p3", "number", "not in the paper", "none", "33", "")])
    mine = {r["paper_id"]: r["I2"] for r in read(tmp / "mine.csv")}
    equal("the numbers of the person: none for no and for a paper that is not eligible, empty for unclear", mine,
          dict(p1="48", p2="60", p3="none", p4="12", p5="none", p6="7", p7=""))
    out, err, code = run("map", tmp / "paper_values.csv", "--numbers", "--out", tmp / "map", "--reference", tmp / "mine.csv")
    row = read(tmp / "map" / "means_ppi.csv")[0]
    equal("map --numbers takes them", [row[c] for c in ("judged", "judged_with_number", "tool_only", "judged_no_value")], ["6", "4", "2", "1"])
    (tmp / "hits").mkdir()
    for k in range(1, 9):
        with open(tmp / "hits" / f"p{k}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["paper_id", "dimension", "item", "use", "sentence", "part", "negation_suspected"])
            if k == 1:
                w.writerow(["p1", "d", "tea", "", "We had tea.", "methods", ""])
    out, err, code = run("compare", ab, *sorted((tmp / "hits").glob("*.csv")), "--items", items, "--values", tmp / "paper_values.csv",
                         "--reference-table", tmp / "yes_no.csv", "--out", tmp / "both.csv", "--papers",
                         save(tmp / "papers.csv", [dict(paper_id=f"p{k}", error="") for k in range(1, 9)]))
    check("compare: yes / no items and numbers in one run", code is None and "tea,all,6,1,0,1,4" in out and "for 2 of 5 judged papers" in out, (out, err))
    equal("... in one list", [(r["item_id"], r["paper_id"], r["kind"]) for r in read(tmp / "both.csv")],
          [("tea", "p6", "FN"), ("I2", "p2", "another number"), ("I2", "p4", "missed"), ("I2", "p3", "not in the paper")])
    equal("... the yes / no table without the number", list(read(tmp / "yes_no.csv")[0]), ["paper_id", "trial", "tea"])
    save(tmp / "other.csv", [dict(paper_id="p1", tau="3")])
    check("a number the tool does not have is named", "has no column I2" in run("compare", ab, "--items", items, "--values", tmp / "other.csv")[1])
    check("refused: nothing to compare with", run("compare", ab, "--items", items)[2] == 2)
    check("refused: a table of yes and no without hits", "--reference-table needs the hits" in run(
        "compare", ab, "--items", items, "--values", tmp / "paper_values.csv", "--reference-table", tmp / "z.csv")[1])
    check("refused: --values with items that ask for no number", "no item that asks for a number" in run(
        "compare", ab, "--items", "items_transparency", "--values", tmp / "paper_values.csv")[1])

    # --- the page ---
    made, spec = annotate.load_items(items)
    page = annotate.Annotation(RecordsFile(ab), made, spec)
    data = page.data()
    equal("the page: the field for the number, for this item only", [i["fields"] for i in data["items"]], [[], [], ["value"]])
    check("... with how to fill it in", "point for the decimals" in data["help"].get("value", ""), data["help"])
    equal("a task with a number item is one that the page of an older release refuses", annotate.task(page, "x")["schema_version"], 2)
    plain = tmp / "plain.yaml"
    plain.write_text(yaml.safe_dump(dict(version="1.0", items=ITEMS[:2])), encoding="utf-8")
    made2, spec2 = annotate.load_items(plain)
    old = [dict(r) for r in annotate.new_rows([("p1", tmp / "papers" / "p1.xml")], made2, tmp / "x.csv", str(plain), "1.0")]
    task = annotate.task(annotate.Annotation(RecordsFile(tmp / "plain.csv", old), made2, spec2), "x")
    check("... without one it is as before", task["schema_version"] == 1 and "value" not in task["help"], task["schema_version"])
    before = [{c: v for c, v in r.items() if c != "value"} for r in read(ab)]
    file = RecordsFile(save(tmp / "older.csv", before))
    file.save("p1", "I2", dict(value="5"), "", "")
    equal("a file from before there were numbers can be gone on with", RecordsFile(tmp / "older.csv").at["p1", "I2"]["value"], "5")
    bad = tmp / "bad.yaml"
    bad.write_text("version: '1'\nitems:\n- {id: a, kind: text, label: a}\n", encoding="utf-8")
    refused("a wrong items file is named", "kind must be number", annotate.load_items, bad)

    # --- the workbook ---
    book = tmp / "book.xlsx"
    make_workbook.make_workbook(book, ["p1", "p2", "p3"], items)
    wb = load_workbook(book)
    ws = wb["Records"]
    head = [c.value for c in ws[1]]
    col = head.index("value") + 1
    equal("workbook: a column for the number, beside the answer", head[4:6], ["reported", "value"])
    equal("... whose cells are text, so that Excel does not keep 48% as 0.48", {ws.cell(row=r, column=col).number_format for r in range(2, 11)}, {"@"})
    check("... explained on the first sheet", any(r[0].value == "value" and "without a unit" in r[1].value for r in wb["How to use"].iter_rows()))
    make_workbook.make_workbook(tmp / "plain.xlsx", ["p1"], plain)
    check("... and not there without such an item", "value" not in [c.value for c in load_workbook(tmp / "plain.xlsx")["Records"][1]])
    for r, x in ((4, "48"), (7, 60.5), (10, "12%")):
        ws.cell(row=r, column=col, value=x)
        ws.cell(row=r, column=5, value="yes")
    wb.save(book)
    out, err, code = run("compare", book, "--items", items, "--values", tmp / "paper_values.csv", "--reference-numbers", tmp / "w.csv")
    equal("... and read, text or number", [r["I2"] for r in read(tmp / "w.csv")], ["48", "60.5", ""])
    check("... with a warning for what is not a number", "p3 I2: value = '12%' is not a number" in err, err)
    again = tmp / "again.xlsx"
    copied, changed, added, dropped = upgrade_workbook.upgrade(book, again, items)
    equal("upgrade-workbook takes the numbers along", (copied, changed, [load_workbook(again)["Records"].cell(row=r, column=col).value for r in (4, 7)]),
          (3, [], ["48", 60.5]))

    yes_no = tmp / "yes_no.yaml"
    yes_no.write_text(yaml.safe_dump(dict(version="1.0", items=[*ITEMS[:2], {k: v for k, v in ITEMS[2].items() if k != "kind"}])), encoding="utf-8")
    make_workbook.make_workbook(tmp / "yes_no.xlsx", ["p1"], yes_no)
    equal("... and marks an item that did not ask for a number before",
          upgrade_workbook.upgrade(tmp / "yes_no.xlsx", tmp / "now.xlsx", items)[1], ["I2"])

    # --- the commands to go on with ---
    batch = tmp / "run"
    (batch / "hits").mkdir(parents=True)
    save(batch / "papers.csv", [dict(paper_id=f"p{k}", file=str(tmp / "papers" / f"p{k}.xml"), error="") for k in range(1, 9)])
    save(batch / "paper_item_table.csv", [dict(paper_id=f"p{k}", tea="1") for k in range(1, 9)])
    shutil.copy(tmp / "paper_values.csv", batch / "paper_values.csv")
    for made_by in (["workbook", tmp / "drawn.xlsx"], ["annotate", tmp / "page.csv", "--html", tmp / "page.html"]):
        mine = made_by[1].with_name(made_by[1].stem + "_numbers.csv")
        out, err, code = run(*made_by, "--from-batch", batch, "--sample", "3", "--items", items)
        check(f"{made_by[0]} --from-batch: the commands for the numbers too", code is None
              and f"--values {batch / 'paper_values.csv'} --reference-numbers {mine}" in out
              and f"map {batch / 'paper_values.csv'} --numbers --out map_numbers/ --reference {mine}" in out
              and "--eligible trial" in out, (out, err))
    only = tmp / "only.yaml"
    only.write_text(yaml.safe_dump(dict(version="1.0", items=ITEMS[2:])), encoding="utf-8")
    out, err, code = run("workbook", tmp / "drawn2.xlsx", "--from-batch", batch, "--sample", "3", "--items", only)
    old = tmp / "old.yaml"
    old.write_text(yaml.safe_dump(dict(version="1.0", items=[ITEMS[1], dict(ITEMS[2], status="retired")])), encoding="utf-8")
    said, err, code = run("workbook", tmp / "drawn3.xlsx", "--from-batch", batch, "--sample", "3", "--items", old)
    check("... and none for a number that is no longer asked", code is None and "drawn3.xlsx" in said and "--numbers" not in said, (said, err, code))
    check("... and only these when there is nothing else to judge", "hits" not in out and "paper_item_table" not in out and "--numbers" in out, out)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
