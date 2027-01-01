"""Test what a map run gives for writing a study: the figures of rates and
means (src/rates_svg.py), the numbers of papers at each step and the
record of the run (src/run_record.py), and the list of papers in which the
tool and the person give another number (src/map_numbers.py). All papers
and numbers are made up."""
import contextlib
import csv
import hashlib
import io
import json
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import cli  # noqa: E402
import rates_svg as figures  # noqa: E402
from map_numbers import map_numbers  # noqa: E402
from run_record import paper_flow, tee_errors, write_record  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def equal(name, got, want):
    check(name, got == want, f"{got!r}, not {want!r}")


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([header] + rows)
    return path


SVG = "{http://www.w3.org/2000/svg}"


def parts(svg):
    """(texts, groups with a tooltip as (tooltip, dots, lines), root) of a figure."""
    root = ET.fromstring(svg)
    groups = [(g.find(SVG + "title").text, [c.attrib for c in g.iter(SVG + "circle")],
               [x.attrib for x in g.iter(SVG + "line")]) for g in root.iter(SVG + "g")]
    return [t.text for t in root.iter(SVG + "text")], groups, root


# --- the axis and the numbers ---
equal("ticks: round steps that hold both ends", figures.ticks(0.03, 0.97), [0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
equal("ticks: below 0", figures.ticks(-0.13, 0.04), [-0.15, -0.1, -0.05, 0.0, 0.05])
equal("ticks: an end that is a tick is the last one", figures.ticks(20, 80, 4), [20, 40, 60, 80])
equal("ticks: one value only", figures.ticks(5, 5), [4, 4.5, 5, 5.5, 6])
equal("ticks: of any size", [figures.ticks(1e-14, 2e-14), figures.ticks(-1e-15, 1e-15), figures.ticks(1e12, 3e12)],
      [[1e-14, 1.2e-14, 1.4e-14, 1.6e-14, 1.8e-14, 2e-14], [-1e-15, -5e-16, 0.0, 5e-16, 1e-15], [1e12, 1.5e12, 2e12, 2.5e12, 3e12]])
got = figures.ticks(1e20, 1e20)
check("... also around one very large number", got[0] < 1e20 < got[-1] and len(set(got)) == len(got), got)
small = [dict(label="n", est=(1.5e-14, 1e-14, 2e-14), note="")]
check("figures of very small numbers can be drawn", "NaN" not in figures.forest_svg(small, "t", "s", "PPI++", figures.number)
      + figures.panels_svg([("n", {"a": small[0]})], ["a"], "t", "s", "PPI++", figures.number))
equal("ticks that are close have words that differ", [figures.tick_labels(figures.ticks(*ends), show) for ends, show in (
    ((2010.2, 2011.8), figures.number), ((-0.004, 0.003), figures.points), ((0.991, 0.999), figures.percent), ((12340, 12380), figures.number))],
    [["2010", "2010.5", "2011", "2011.5", "2012"], ["\u22120.4", "\u22120.2", "0", "+0.2", "+0.4"],
     ["99.0%", "99.2%", "99.4%", "99.6%", "99.8%", "100.0%"], ["12340", "12350", "12360", "12370", "12380"]])
long = parts(figures.panels_svg([("n", {"a": dict(label="n", est=(1234567890123.0, 1234567890120.0, 1234567890130.0), alone=None, note="")})], ["a"], "t", "s",
                                "PPI++", figures.number))[2]
word = next(t for t in long.iter(SVG + "text") if t.text == "1234567890120")
check("a long number at the axis has room", float(word.get("x")) > 13 * 6, word.attrib)
equal("percentage points have a sign, but not 0", [figures.points(x) for x in (0.083, -0.137, 0.001, -0.001)],
      ["+8", "\u221214", "0", "0"])
equal("file names of columns", [figures.file_part(x) for x in ("year", "Field of study", "a/b\\c", "??")],
      ["year", "Field_of_study", "a_b_c", "group"])

# --- a forest ---
rows = [dict(label="funding <all>", est=(0.5, 0.25, 0.75), alone=(0.6, 0.2, 1.0), note="a note"),
        dict(label="registration", est=None, alone=None, note="fewer than 10 judged papers")]
texts, groups, root = parts(figures.forest_svg(rows, "Rates & more", "sub", "PPI++", limits=(0.0, 1.0)))
check("forest: title, labels, axis and values", {"Rates & more", "funding <all>", "0%", "100%", "50% (25% to 75%)", "no estimate",
                                                 "PPI++", "judged papers alone"} <= set(texts), texts)
equal("forest: the tooltip has both estimates and the note", groups[0][0],
      "funding <all>: PPI++ 50% (25% to 75%); judged papers alone 60% (20% to 100%). a note")
equal("... and says why there is none", groups[1], ("registration. fewer than 10 judged papers", [], []))
dots, lines = groups[0][1], groups[0][2]
axis = {t.text: float(t.get("x")) for t in root.iter(SVG + "text") if t.text in ("0%", "100%")}


def place(share):
    return axis["0%"] + share * (axis["100%"] - axis["0%"])


equal("forest: the dots stand at their values", [round(float(d["cx"]) - place(x), 1) for d, x in zip(dots, (0.5, 0.6))], [0.0, 0.0])
equal("... the intervals from end to end", [[round(float(x[k]) - place(e), 1) for k, e in zip(("x1", "x2"), ends)]
                                            for x, ends in zip(lines, ((0.25, 0.75), (0.2, 1.0)))], [[0.0, 0.0]] * 2)
check("... the estimate filled, the judged papers alone hollow", dots[0]["fill"] != "#ffffff" and dots[1]["fill"] == "#ffffff", dots)
texts, groups, _ = parts(figures.forest_svg([dict(label="year"), dict(label="2021", est=(-0.1, None, None), note="")], "t", "s",
                                            "PPI++", figures.points, zero=True))
equal("forest: a heading, an estimate without an interval, no legend for one kind",
      ("year" in texts, groups[0][0], len(groups[0][2]), "judged papers alone" in texts), (True, "2021: PPI++ \u221210", 0, False))
wide = parts(figures.forest_svg([dict(label="x" * 80, est=(0.5, 0.4, 0.6), note="")], "t", "s", "PPI++"))[2]
label = next(t for t in wide.iter(SVG + "text") if t.text == "x" * 80)
check("forest: a long label has room", float(label.get("x")) > 80 * 5.5, label.attrib)

# --- small charts by group ---
panel = {"2020": rows[0], "2021": rows[1]}
texts, groups, root = parts(figures.panels_svg([("funding", panel)], ["2020", "2021", "2022"], "t", "s", "PPI++", limits=(0.0, 1.0)))
equal("panels: one group per value, in order", [g[0].split(":")[0].split(".")[0] for g in groups],
      ["funding", "funding, 2020", "funding, 2021", "2022"])
equal("... a dash where there is no estimate", texts.count("\u2013"), 2)
axis = {t.text: float(t.get("y")) - 4 for t in root.iter(SVG + "text") if t.text in ("0%", "100%")}
check("... dots at their height", abs(float(groups[1][1][0]["cy"]) - (axis["0%"] + axis["100%"]) / 2) < 0.2, (groups[1], axis))
turned = figures.panels_svg([("funding", panel)], ["2020", "2021", "a long name of a group"], "t", "s", "PPI++")
check("panels: long names of groups are turned", "rotate(-45" in turned)
many = [(f"item {k}", panel) for k in range(9)]
places = [(float(t.get("x")), float(t.get("y"))) for t in parts(figures.panels_svg(many, ["2020", "2021"], "t", "s", "PPI++"))[2]
          .iter(SVG + "text") if (t.text or "").startswith("item")]
equal("panels: at most 4 side by side", [len([p for p in places if p[1] == y]) for y in sorted({y for _, y in places})], [4, 4, 1])
own = parts(figures.panels_svg([("I2", {"a": dict(label="I2", est=(50.0, 41.0, 62.0), alone=None, note="")}),
                                ("n", {"a": dict(label="n", est=(900.0, 700.0, 1100.0), alone=None, note="")})],
                               ["a"], "t", "s", "PPI++", figures.number))[0]
heights = [float(c.get("cy")) for c in ET.fromstring(figures.panels_svg([("n", {
    g: dict(label="n", est=(x, x - 100, x + 100), alone=None, note="") for g, x in (("a", 800.0), ("b", 1000.0))})],
    ["a", "b"], "t", "s", "PPI++", figures.number)).iter(SVG + "circle")]
equal("... and stands on it: 800 and 1000 between 700 and 1100 are a half of its height apart", round(heights[0] - heights[1], 1), 60.0)
pair = parts(figures.panels_svg([("n", dict.fromkeys("abcd", rows[0]))], list("abcd"), "t", "s", "PPI++"))[1]
check("panels: short names do not push the groups together", float(pair[2][1][0]["cx"]) - float(pair[1][1][0]["cx"]) >= 29.9, pair)
check("panels without limits: each has its own axis", {"40", "70", "700", "1100"} <= set(own), own)


def rate(column, by, group, x):
    return dict(column=column, group_by=by, group=group, ppi_rate=x, ppi_ci_low=x and "0.1", ppi_ci_high=x and "0.9",
                sample_rate=x, sample_ci_low=x and "0.1", sample_ci_high=x and "0.9", note="")


def difference(column, by, group):
    return dict(column=column, group_by=by, group=group, compared_with="g0", difference="0.1", ci_low="-0.1", ci_high="0.3", note="")


def some(by, n):
    return [rate("a", by, f"g{k}", "0.5") for k in range(n)], [difference("a", by, f"g{k}") for k in range(1, n)]


r1, d1 = some("a b", 40)
r2, d2 = some("a/b", 2)
r3, d3 = some("journal", 41)
got, told = figures.rate_figures([rate("a", "all", "all", "0.5")] + r1 + r2 + r3, d1 + d2 + d3)
equal("one figure per --by column, each with its own name; none for more than 40 groups", sorted(got),
      ["differences_ppi_by_a_b.svg", "differences_ppi_by_a_b_2.svg", "rates_ppi.svg", "rates_ppi_by_a_b.svg", "rates_ppi_by_a_b_2.svg"])
check("... which is told", len(told) == 1 and "journal has 41 values" in told[0], told)
check("two groups: the title says which is subtracted", "papers: g1 minus g0<" in got["differences_ppi_by_a_b_2.svg"],
      got["differences_ppi_by_a_b_2.svg"][:900])
equal("... and has a row per item, without headings",
      parts(got["differences_ppi_by_a_b_2.svg"])[0].count("a"), 1)
three = figures.rate_figures([rate("a", "all", "all", "0.5"), *some("year", 3)[0]], some("year", 3)[1] + [
    difference("b", "year", "g1"), difference("b", "year", "g2")])[0]
equal("rates_ppi.svg has the rates over all papers only", len(parts(three["rates_ppi.svg"])[1]), 1)
equal("three groups: a heading per item, then its groups", [t for t in parts(three["differences_ppi_by_year.svg"])[0]
                                                            if t in ("a", "b", "g1", "g2")], ["a", "g1", "g2", "b", "g1", "g2"])
check("--eligible is in the titles", "Share of the eligible papers (is_trial) that" in
      figures.rate_figures([rate("a", "all", "all", "0.5")], [], "is_trial")[0]["rates_ppi.svg"])

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # --- paper_flow.csv ---
    save(tmp / "papers.csv", ["paper_id", "same_as"], [["p1", ""], ["p2", "p1"], ["p3", "p9"], ["p4", ""], ["p5", ""], ["p6", ""]])
    save(tmp / "ref.csv", ["paper_id", "a"], [["p1", "1"], ["p2", "unclear"], ["p3", "0"], ["gone", "1"], ["p4", "1"]])
    ids, reference = ["p1", "p2", "p3", "p4", "p5", "p6"], {p: {"ok": k} for p, k in (("p1", "1"), ("p2", "1"), ("p3", "0"), ("p4", "unclear"))}
    answered = {"a": {"p1", "p2", "p4", "p5"}, "b": {"p1", "p2", "p5", "p6"}}

    def flow(**more):
        return {(r["stratum"], r["step"]): r["papers"] for r in paper_flow(
            ids, answered, {"a": {"p1", "p4"}, "b": {"p1", "p2", "p4"}}, reference, tmp / "ref.csv", tmp / "papers.csv", **more)}
    one = flow()
    equal("paper_flow: from the table to the judged papers", [one["all", k] for k in (
        "papers", "not_read", "read", "there_twice", "judged", "not_judged", "judged_every_item", "judged_not_every_item",
        "reference_not_in_table", "reference_not_read")], [6, 1, 5, 1, 3, 2, 2, 1, 1, 1])
    two = flow(strata=dict(p1="x", p2="x", p3="x", p4="y", p5="y", p6="y"))
    equal("... in each stratum too", [(two["x", k], two["y", k]) for k in ("papers", "read", "judged")], [(3, 3), (2, 3), (2, 1)])
    three = flow(among=dict(column="ok", screened=True, tool=dict.fromkeys(ids, 1) | {"p2": 0, "p5": 0}))
    equal("... with --eligible: what the screening did and what the person said", [three["all", k] for k in (
        "kept", "left_out", "judged_eligible", "judged_not_eligible", "judged_eligibility_unclear", "judged_every_item",
        "judged_not_every_item")], [3, 2, 2, 0, 1, 1, 1])
    equal("... without --reference or a batch run", [r["step"] for r in paper_flow(ids, answered, {}, {}, None, tmp / "no.csv")],
          ["papers", "not_read", "read"])

    # --- the record ---
    folder = tmp / "a private folder"
    folder.mkdir()
    save(folder / "t.csv", ["paper_id", "a"], [["p1", "1"]])
    with contextlib.redirect_stderr(io.StringIO()) as shown, tee_errors() as messages:
        print(f"{folder / 't.csv'}: a note", file=sys.stderr)
        print("two\nlines", file=sys.stderr)
    equal("tee_errors: shown and kept", (shown.getvalue().count("\n"), messages[1:]), (3, ["two", "lines"]))
    options = dict(table=str(folder / "t.csv"), out=str(tmp), jobs=4, seed=0, by=["year"], strata=None, dsl=False, known=[],
                   reference=str(folder / "none.csv"))
    write_record(tmp, "map", options, files=("table", "reference"), messages=messages, more=dict(papers=1))
    text = (tmp / "map_run.json").read_text(encoding="utf-8")
    record = json.loads(text)
    equal("record: the options given, the 0 too, without where the output goes", record["options"],
          dict(table="t.csv", seed=0, by=["year"], reference="none.csv"))
    equal("... the file and its SHA-256", record["files"], {"table": {
        "name": "t.csv", "sha256": hashlib.sha256((folder / "t.csv").read_bytes()).hexdigest()}})
    check("... no folder of the person's computer", "private" not in text and str(tmp) not in text, text)
    equal("... what was told", (record["messages"], record["papers"]), (["t.csv: a note", "two", "lines"], 1))
    write_record(tmp, "map", options, files=("table",), messages=messages, more=dict(papers=1))
    check("... no date: the same run, the same record", not re.search(r"20\d\d-\d\d-\d\d", text))

    # --- number_errors.csv ---
    tool = dict(p1="50", p2="none", p3="12", p4="33.3", p5="7", p6="80", p7="", p8="none")
    person = dict(p1="48", p2="60", p3="none", p4="33.3", p6="20", p7="5", p8="none")
    save(tmp / "v.csv", ["paper_id", "I2"], list(tool.items()))
    save(tmp / "v_ref.csv", ["paper_id", "I2"], list(person.items()))
    save(tmp / "values.csv", ["paper_id", "item", "value", "used", "page", "part", "sentence"], [
        ["p1", "I2", "99", "", "1", "abstract", "Not this one."], ["p1", "I2", "50", "1", "3", "results", "It was 50."],
        ["p2", "I2", "60", "1", "3", "results", "Never shown: the tool gives none."], ["p3", "Q", "12", "1", "2", "methods", "Of another name."]])
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        map_numbers(tmp / "v.csv", tmp / "n", tmp / "v_ref.csv")
    equal("number_errors.csv: another number (the largest difference first), missed, not in the paper",
          [(r["paper_id"], r["kind"], r["reference"], r["tool"], r["difference"], r["page"], r["sentence"])
           for r in read(tmp / "n" / "number_errors.csv")],
          [("p6", "another number", "20", "80", "60", "", ""), ("p1", "another number", "48", "50", "2", "3", "It was 50."),
           ("p2", "missed", "60", "none", "", "", ""), ("p3", "not in the paper", "none", "12", "", "", "")])
    check("... and in short", "same for 2 of 6 judged papers (33%, 95% interval 4% to 78%); 2 another number, 1 missed, 1 not in the paper" in err.getvalue(), err.getvalue())

    # --- the whole command ---
    n = 80
    save(tmp / "t.csv", ["paper_id", "a", "b"], [[f"q{k}", k % 2, int(k % 3 == 0)] for k in range(n)] + [["bad", "", ""]])
    save(tmp / "r.csv", ["paper_id", "a", "b"], [[f"q{k}", k % 2, int(k % 3 == 0)] for k in range(0, n, 2)] + [["q1", "1", "unclear"]])
    save(tmp / "p.csv", ["paper_id", "period"], [[f"q{k}", "early" if k < 40 else "late"] for k in range(n)] + [["bad", "late"]])
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        cli.main(["map", str(tmp / "t.csv"), "--out", str(tmp / "m"), "--reference", str(tmp / "r.csv"),
                  "--papers", str(tmp / "p.csv"), "--by", "period"])
    equal("map: the figures", sorted(p.name for p in (tmp / "m").glob("*_ppi*.svg") if "cooc" not in p.name),
          ["differences_ppi_by_period.svg", "rates_ppi.svg", "rates_ppi_by_period.svg"])
    tips = [g[0] for g in parts((tmp / "m" / "rates_ppi.svg").read_text(encoding="utf-8"))[1]]
    mine = next(r for r in read(tmp / "m" / "rates_ppi.csv") if r["column"] == "b" and r["group"] == "all")
    check("... with the rates of rates_ppi.csv", tips[1].startswith(
        f"b: PPI++ {100 * float(mine['ppi_rate']):.0f}% ({100 * float(mine['ppi_ci_low']):.0f}% to "), (tips, mine))
    steps = {r["step"]: r["papers"] for r in read(tmp / "m" / "paper_flow.csv")}
    equal("... paper_flow.csv", [steps[k] for k in ("papers", "not_read", "judged", "judged_every_item")], ["81", "1", "41", "40"])
    record = json.loads((tmp / "m" / "map_run.json").read_text(encoding="utf-8"))
    equal("... map_run.json: input files and options", (sorted(record["files"]), record["options"]["by"], record["options"]["seed"]),
          (["items", "papers", "reference", "table"], ["period"], 2010))
    check("... and the messages", any("simple random sample" in m for m in record["messages"]), record["messages"])
    (tmp / "in").mkdir()
    (tmp / "in" / "a.xml").write_text("<article><front/><body><sec><title>Methods</title><p>We sang.</p></sec></body></article>",
                                      encoding="utf-8")
    (tmp / "in" / "b.xml").write_text("no XML", encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        cli.main(["batch", "transparency", str(tmp / "in"), "--out", str(tmp / "b")])
    record = json.loads((tmp / "b" / "batch_run.json").read_text(encoding="utf-8"))
    equal("batch: batch_run.json", (record["command"], record["options"], sorted(record["files"]), record["papers"],
                                    record["papers_not_read"]),
          ("methodtrace batch", dict(profile="transparency.yaml", items="items_transparency.yaml"), ["items", "profile"], 2, 1))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
