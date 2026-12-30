"""Checks for the random sample of papers to judge (src/sampling.py,
`methodtrace workbook --from-batch`), with a made-up batch run."""
import contextlib
import csv
import io
import sys
import tempfile
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "annotation"))
from errors import MethodTraceError  # noqa: E402
from sampling import draw, draw_sample  # noqa: E402
import compare  # noqa: E402
import make_map  # noqa: E402
import make_workbook  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    if not ok:
        print(f"NG {name} {detail}")


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def run(main, *args):
    """(what it printed, its exit message or None)"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            main([str(a) for a in args])
        except SystemExit as e:
            return out.getvalue(), str(e.code)
    return out.getvalue(), None


# --- the draw ---
one = {f"p{k}": "all" for k in range(10)}
times = dict.fromkeys(one, 0)
first = dict.fromkeys(one, 0)
for seed in range(3000):
    got = [p for p, _ in draw(one, 3, seed)]
    first[got[0]] += 1
    for p in got:
        times[p] += 1
check("each paper is drawn about 3 times in 10", all(800 < t < 1000 for t in times.values()), times)
check("... and is the first to judge about once in 10",
      all(230 < t < 370 for t in first.values()), first)
check("the same seed gives the same papers, whatever their order in the table",
      draw(one, 4, 7) == draw(dict(reversed(one.items())), 4, 7))
check("a larger sample starts with the smaller one", draw(one, 8, 7)[:4] == draw(one, 4, 7))
two = {**{f"a{k}": "2020" for k in range(30)}, **{f"b{k}": "2021" for k in range(4)}}
got = draw(two, 5, 1)
check("strata: N from each, all of a smaller one",
      [s for _, s in got].count("2020") == 5 and [s for _, s in got].count("2021") == 4, got)
check("strata: one paper of each in turn", [s for _, s in got[:4]] == ["2020", "2021"] * 2, got)
check("strata: a larger sample starts with the smaller one",
      draw(two, 4, 1) == draw(two, 6, 1)[:8])

# --- a batch run: 60 papers of 2020, 30 of 2021, 5 not read ---
ITEMS = ("coi", "fund", "reg", "data", "code", "reporting")
ids = [f"m{k:03}" for k in range(95)]
unread = set(ids[90:])
year = {p: "2020" if k < 60 else "2021" for k, p in enumerate(ids)}
truth = {p: k % 3 == 0 for k, p in enumerate(ids)}
tool = {p: t if k % 10 else not t for k, (p, t) in enumerate(truth.items())}  # one in ten wrong

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    res = tmp / "results"
    (res / "hits").mkdir(parents=True)
    write(res / "paper_item_table.csv",
          [{"paper_id": p, **{i: "" if p in unread else int(tool[p]) for i in ITEMS}} for p in ids])
    write(res / "papers.csv",
          [{"paper_id": p, "file": f"papers/{p}.pdf", "methods_words": 100, "input_type": "pdf",
            "error": "not read" if p in unread else "", "items_file": "items_transparency"}
           for p in ids])
    write(tmp / "years.csv", [{"id": p, "year": year[p]} for p in ids])
    for p in ids:
        (res / "hits" / f"{p}.csv").write_text("paper_id\n", encoding="utf-8")

    rows, design, warnings = draw_sample(res, 90, 1)
    check("papers the batch could not read are never drawn",
          {r["paper_id"] for r in rows} == set(ids) - unread and "5 papers" in design, design)
    rows, design, warnings = draw_sample(res, 20, 1)
    check("sample_prob, file and design of a simple sample",
          {r["sample_prob"] for r in rows} == {"0.222222"} and "Seed 1" in design
          and all(r["file"] == f"papers/{r['paper_id']}.pdf" for r in rows) and not warnings,
          (rows[0], design, warnings))
    rows, design, warnings = draw_sample(res, 20, 1, "year", tmp / "years.csv", "id")
    check("strata: each stratum's own sample_prob",
          {(r["stratum"], r["sample_prob"]) for r in rows}
          == {("2020", "0.333333"), ("2021", "0.666667")} and len(rows) == 40, rows[:2])
    check("few papers in a stratum: a warning",
          "2 of 2 strata" in draw_sample(res, 5, 1, "year", tmp / "years.csv", "id")[2][0]
          and "fewer than 10" in draw_sample(res, 5, 1)[2][0])
    for name, args in (("more papers than were read", (91, 1)), ("no paper", (0, 1)),
                       ("an item of the tool as strata", (20, 1, "coi")),
                       ("a column that is not there", (20, 1, "year"))):
        try:
            draw_sample(res, *args)
            check(f"{name}: refused", False)
        except MethodTraceError as e:
            check(f"{name}: refused", True)
            if name.startswith("an item"):
                check("... and says why", "what the tool found" in str(e), e)

    # --- from the draw to the rates ---
    book = tmp / "book.xlsx"
    draw_args = (book, "--from-batch", res, "--sample", 20, "--strata", "year", "--papers",
                 tmp / "years.csv", "--id-column", "id", "--seed", 3)
    said, stop = run(make_workbook.main, *draw_args)
    listing = read(tmp / "book_sample.csv")
    wb = load_workbook(book)
    papers = [r[0] for r in wb["Papers"].iter_rows(min_row=2, values_only=True)]
    guide = {r[0]: r[1] for r in wb["How to use"].iter_rows(values_only=True)}
    check("the workbook has the papers of the list, in its order",
          stop is None and papers == [r["paper_id"] for r in listing] and len(papers) == 40, said)
    check("the workbook says how the papers were drawn",
          "20 from each value of the column year" in guide.get("Sample", "")
          and "Seed 3" in guide["Sample"], guide.get("Sample"))
    check("the next commands are printed", "--strata year --id-column id" in said, said)
    head = [c.value for c in wb["Records"][1]]
    for row in wb["Records"].iter_rows(min_row=2):
        row[head.index("reported")].value = "yes" if truth[row[0].value] else "no"
    wb.save(book)
    before = book.read_bytes()
    said, stop = run(make_workbook.main, *draw_args)
    check("a workbook that is there is not overwritten",
          "exists already" in (stop or "") and book.read_bytes() == before, stop)

    said, stop = run(compare.main, book, *sorted((res / "hits").glob("*.csv")), "--papers",
                     res / "papers.csv", "--reference-table", tmp / "ref.csv")
    check("compare writes the reference table", (tmp / "ref.csv").exists(), (said[-300:], stop))
    check("... from the judged papers only", len(read(tmp / "ref.csv")) == 40)
    said, stop = run(compare.main, book, *sorted((res / "hits").glob("*.csv")))
    check("without --papers a hits file of a paper not in the workbook still stops, and says why",
          "--papers" in (stop or ""), stop)
    said, stop = run(make_map.main, res / "paper_item_table.csv", "--out", tmp / "map",
                     "--reference", tmp / "ref.csv", "--papers", tmp / "years.csv",
                     "--id-column", "id", "--strata", "year", "--dsl")
    got = next(r for r in read(tmp / "map" / "rates_ppi.csv")
               if r.get("item_id", r.get("item")) == "coi")
    want = sum(truth[p] for p in ids if p not in unread) / 90
    check("the PPI rate comes out of the drawn sample, near the true one",
          stop is None and got["strata"] == "2" and got["ppi_rate"] != ""
          and float(got["ppi_ci_low"]) <= want <= float(got["ppi_ci_high"]), (stop, got, want))
    probs = {r["paper_id"]: float(r["sample_prob"]) for r in read(tmp / "map" / "dsl_input.csv")}
    check("map --dsl --strata gives the sample_prob of the list",
          all(abs(probs[r["paper_id"]] - float(r["sample_prob"])) < 1e-5 for r in listing))

    for name, args in (("papers and --from-batch", ("p1", "--from-batch", res, "--sample", 20)),
                       ("--from-batch without --sample", ("--from-batch", res)),
                       ("--sample without --from-batch", ("p1", "--sample", 20)),
                       ("--papers without --strata", ("--from-batch", res, "--sample", 20,
                                                      "--papers", tmp / "years.csv")),
                       ("neither papers nor --from-batch", ())):
        said, stop = run(make_workbook.main, tmp / "no.xlsx", *args)
        check(f"refused: {name}", stop == "2" and not (tmp / "no.xlsx").exists(), (said, stop))
    said, stop = run(make_workbook.main, tmp / "plain.xlsx", "p1", "p2")
    check("papers given by name: as before, no list and no Sample line",
          stop is None and not (tmp / "plain_sample.csv").exists()
          and "Sample" not in [c.value for c in load_workbook(tmp / "plain.xlsx")["How to use"]["A"]],
          stop)

# --- an item on eligibility, from the draw to the rates among the eligible papers ---
import yaml  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    res = tmp / "results"
    (res / "hits").mkdir(parents=True)
    # 120 papers: the screening kept those below 60; eligible are those below 60 but for every 6th, and the multiples of 10 above
    ids = [f"q{k:03d}" for k in range(120)]
    kept = {p: k < 60 for k, p in enumerate(ids)}
    right = {p: k % 6 != 0 if k < 60 else k % 10 == 0 for k, p in enumerate(ids)}
    has = {p: k % 3 != 0 for k, p in enumerate(ids)}
    spec = {"version": "1.0", "items": [
        dict(id="target", group="who", label="The paper is a trial", reported_if="It is one.", not_if="", status="active", eligibility=True),
        dict(id="coi", group="what", label="Interests", reported_if="They are named.", not_if="", status="active", match={"dimension": "coi"})]}
    (tmp / "own.yaml").write_text(yaml.safe_dump(spec), encoding="utf-8")
    write(res / "paper_item_table.csv", [{"paper_id": p, "coi": int(has[p])} for p in ids])
    write(res / "papers.csv", [{"paper_id": p, "file": f"papers/{p}.pdf", "error": "", "items_file": "items_transparency"} for p in ids])
    write(tmp / "info.csv", [{"paper_id": p, "target": int(kept[p])} for p in ids])
    for p in ids:
        (res / "hits" / f"{p}.csv").write_text("paper_id\n", encoding="utf-8")
    book = tmp / "own.xlsx"
    said, stop = run(make_workbook.main, book, "--from-batch", res, "--sample", 30, "--strata", "target", "--papers", tmp / "info.csv",
                     "--items", tmp / "own.yaml")
    check("an item on eligibility: the map command printed has --eligible", stop is None and " --eligible target" in said, (said, stop))
    wb = load_workbook(book)
    guide = {r[0]: r[1] for r in wb["How to use"].iter_rows(values_only=True)}
    check("... and the workbook says to judge it first",
          guide.get("Eligible papers", "").startswith("Judge the item target (The paper is a trial) first."), guide)
    head = [c.value for c in wb["Records"][1]]
    for row in wb["Records"].iter_rows(min_row=2):
        p, item = row[0].value, row[1].value
        if item == "target" or right[p]:
            row[head.index("reported")].value = "yes" if (right if item == "target" else has)[p] else "no"
    wb.save(book)
    said, stop = run(compare.main, book, *sorted((res / "hits").glob("*.csv")), "--papers", res / "papers.csv", "--items", tmp / "own.yaml",
                     "--reference-table", tmp / "ref.csv")
    given = (res / "paper_item_table.csv", "--out", tmp / "map", "--reference", tmp / "ref.csv", "--papers", tmp / "info.csv", "--strata", "target",
             "--items", tmp / "own.yaml")
    said, stop = run(make_map.main, *given, "--eligible", "target")
    got = read(tmp / "map" / "rates_ppi.csv")
    want = sum(has[p] for p in ids if right[p]) / sum(right.values())
    check("the rate among the eligible papers comes out near the true one",
          stop is None and [r["column"] for r in got] == ["coi"] and got[0]["judged"] == "60"
          and float(got[0]["ppi_ci_low"]) <= want <= float(got[0]["ppi_ci_high"]), (stop, got, want))
    missed = next(r for r in read(tmp / "map" / "screening.csv") if r["measure"] == "missed")
    check("... and the papers the screening missed", float(missed["ci_low"]) <= 6 <= float(missed["ci_high"]), missed)
    said, stop = run(make_map.main, *given)
    check("without --eligible the map says that the items file has such an item",
          stop is None and "give --eligible target" in said, (said, stop))
    spec["items"][1]["eligibility"] = True
    (tmp / "own.yaml").write_text(yaml.safe_dump(spec), encoding="utf-8")
    said, stop = run(make_workbook.main, tmp / "two.xlsx", "p1", "--items", tmp / "own.yaml")
    check("two items on eligibility are refused", "more than one item with eligibility: true (target, coi)" in said and stop == "2", (said, stop))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
