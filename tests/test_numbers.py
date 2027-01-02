"""Test one number per paper (src/paper_values.py) and means of numbers
(src/map_numbers.py, ppi.ppi_number). All papers and numbers are made up."""
import contextlib
import csv
import io
import random
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import cli  # noqa: E402
import ppi  # noqa: E402
from batch import batch  # noqa: E402
from errors import MethodTraceError  # noqa: E402
from map_numbers import NO_INTERVAL, map_numbers  # noqa: E402
from matcher import load_profile  # noqa: E402
from paper_values import check_per_paper, paper_line, paper_value  # noqa: E402
from rulebook import value_lines  # noqa: E402
from values import check_values, extract_values  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def equal(name, got, want):
    check(name, got == want, f"{got!r}, not {want!r}")


def near(name, got, want, tolerance=1e-6):
    check(name, got is not None and abs(got - want) <= tolerance, f"{got!r}, not {want!r}")


def refused(name, call, words):
    try:
        call()
    except ValueError as e:         # (MethodTraceError is one)
        check(name, words in str(e), str(e))
    else:
        check(name, False, "not refused")


# --- values.py: P values and "between" ---
I2 = {"name": "I2", "pattern": r"\bI2\b", "window": 6}


def taken(text, entry=I2):
    rows = extract_values([dict(page=1, part="results", section="", sentence=text)], [], {"values": [entry]})
    return [(r["relation"], r["value"], r["lower"], r["upper"]) for r in rows]


equal("the P value after the name is not its value, the number after the next name is",
      taken("The test and I2 (p-value = 0.21 and I2 = 34.5%) agreed."), [("=", "34.5", "", "")])
equal("... with no number of its own: none", taken("This was shown by a 0% I2 value (p=0.81)."), [])
equal("... P in capitals, with a word for the sign", taken("The I2 statistic, P less than 0.05, was high."), [])
equal("... p value of, without a sign", taken("The I2 (P value of 0.04) was high."), [])
equal("a number in percent is no P value", taken("The I2, p = 34%, was low."), [("=", "34", "", "")])
equal("a P value after the number changes nothing", taken("Low (I2 = 34%, p = 0.21)."), [("=", "34", "", "")])
equal("'I2 (P): 34%' is the value", taken("The I2 (P): 34% (0.21)."), [("", "34", "", "")])
equal("a word that ends in p is no P value", taken("I2 of the group = 34."), [("=", "34", "", "")])
SIGNIFICANT = {"name": "p", "pattern": r"\bsignificant\b"}
equal("without p_values: nothing after 'significant'", taken("It was significant (p = 0.03).", SIGNIFICANT), [])
equal("p_values: true takes it", taken("It was significant (p = 0.03).", dict(SIGNIFICANT, p_values=True)),
      [("=", "0.03", "", "")])
refused("p_values must be true or false", lambda: check_values({"values": [dict(I2, p_values="yes")]}),
        "p_values must be true or false")
equal("between A and B is a range", taken("The I2 ranged between 61% and 78% in both."), [("", "", "61", "78")])
equal("... not without the second number", taken("The I2 was between 61% and high."), [("", "61", "", "")])
equal("... 'and' without between is no range", taken("The I2 was 61% and 78%."), [("", "61", "", "")])


def cells(head, text):
    table = dict(table="Table 1", caption="", page=1, cells=[
        dict(role="body", row=2, col=2, header=head, row_label="Pain", text=text)])
    return extract_values([], [table], {"values": [I2]})


equal("a table cell with only a P value under the name: none", cells("I2", "p = 0.21"), [])
equal("... and a number", [r["value"] for r in cells("I2", "34 (p = 0.21)")], ["34"])

# --- paper_values.py: one number per paper ---
RULE = dict(take="first", order=["abstract", ["results", "other"], "tables_figures"])


def row(part, value, relation="", unit="%", source="text", sentence="I2 5", **more):
    return dict(item="I2", part=part, value=value, relation=relation, unit=unit, source=source,
                sentence=sentence, start=3, **more)


paper = [row("methods", "50"), row("other", "11"), row("results", "30", "="), row("results", "90", ">"),
         row("results", ""), row("tables_figures", "70"), row("abstract", "20", "~")]
equal("first: the abstract comes first, wherever it stands", paper_value(paper, RULE), (20.0, [paper[6]]))
equal("... then results and other parts in the order of the paper", paper_value(paper[:6], RULE), (11.0, [paper[1]]))
equal("... then the tables", paper_value([paper[0], paper[3], paper[5]], RULE), (70.0, [paper[5]]))
equal("cut-offs, ranges and parts not named do not count", paper_value([paper[0], paper[3], paper[4]], RULE), (None, []))
equal("largest: over all parts that count", paper_value(paper, dict(RULE, take="largest")), (70.0, [paper[5]]))
equal("smallest", paper_value(paper, dict(RULE, take="smallest")), (11.0, [paper[1]]))
x, used = paper_value(paper, dict(RULE, take="median"))
equal("median: of all that count (11, 20, 30, 70)", (x, len(used)), (25.0, 4))
equal("within: a number outside is left out", paper_value(paper, dict(RULE, within=[25, 100]))[0], 30.0)
equal("... its two ends count", [paper_value([row("results", v)], dict(RULE, within=[0, 100]))[0]
                                 for v in ("0", "100", "101", "-1")], [0.0, 100.0, None, None])
SHARES = dict(RULE, shares_as_percent=True)
equal("shares_as_percent: 0.45 is 45", paper_value([row("results", "0.45", unit="")], SHARES)[0], 45.0)
equal("... exactly (0.07 is 7)", paper_value([row("results", "0.07", unit="")], SHARES)[0], 7.0)
equal("... not without the option", paper_value([row("results", "0.45", unit="")], RULE)[0], 0.45)
equal("... not when the paper has a % sign", paper_value([row("results", "0.45", unit=""), row("results", "0.3")], SHARES)[0], 0.45)
equal("... nor a number above 1", paper_value([row("results", "0.45", unit=""), row("results", "12", unit="")], SHARES)[0], 0.45)
head = row("tables_figures", "0.4", unit="", source="table", sentence="I2 (%): 0.4")
head["start"] = 8
equal("... nor one in the heading of its cell", paper_value([head], SHARES)[0], 0.4)
equal("... nor when one is below 0", paper_value([row("results", "0.5", unit=""), row("results", "-0.5", unit="")], SHARES)[0], 0.5)
equal("... 0 and 1 alone say nothing", paper_value([row("results", "1", unit="")], SHARES)[0], 1.0)

profile = {"values": [dict(I2, per_paper=RULE), dict(name="Q", pattern="Q")]}
mine = [dict(r) for r in paper]
equal("a paper's line: only the entries with per_paper", paper_line(mine, profile), {"I2": "20"})
equal("... and the row it is from is marked", [r.get("used") for r in mine], [None] * 6 + [1])
equal("a paper with no such value: none", paper_line([], profile), {"I2": "none"})
equal("a paper that was not read: empty", paper_line(None, profile, read=False), {"I2": ""})
for name, rule, words in (
        ("an unknown key", dict(RULE, taken=1), "takes take, order"),
        ("an unknown way", dict(RULE, take="mean"), "take must be first, median"),
        ("no take", dict(order=["results"]), "take must be"),
        ("an unknown part", dict(RULE, order=["result"]), "order must be a list"),
        ("a part twice", dict(RULE, order=["results", ["other", "results"]]), "each once"),
        ("an empty order", dict(RULE, order=[]), "order must be a list"),
        ("within the wrong way round", dict(RULE, within=[100, 0]), "the smaller one first"),
        ("within with one number", dict(RULE, within=[100]), "within must be two numbers"),
        ("shares_as_percent as text", dict(RULE, shares_as_percent="yes"), "must be true or false"),
        ("not a mapping", "first", "takes take, order")):
    refused(f"per_paper refused: {name}", lambda r=rule: check_per_paper(dict(I2, per_paper=r)), words)
refused("... also when the profile is loaded", lambda: check_values({"values": [dict(I2, per_paper="first")]}),
        "per_paper takes")
book = "\n".join(value_lines({"values": [dict(I2, per_paper=dict(SHARES, within=[0, 100]), p_values=True)]}, {}))
check("the rule book says how the number is chosen",
      "One number per paper (paper_values.csv): the first of `abstract`, then `results` or `other`, then "
      "`tables_figures`; from 0 to 100; shares as percent" in book and "P values (\"p = 0.02\"): taken" in book, book)

# --- ppi.ppi_number ---
ten = [(float(k), 0.0) for k in range(1, 11)]       # a tool that always says 0
est = ppi.ppi_number([(ten, [0.0] * 30)])
base_of_ten = est
near("a tool that says nothing: the judged papers' own mean", est["mean"], 5.5)
near("... lambda 0", est["lam"], 0.0)
near("... and their t interval (sd 3.02765, t 2.26216, 10 papers)", est["sample_ci_high"], 5.5 + 2.16585, 2e-3)
near("... sd of the judged numbers", est["sd"], 3.0276504)
half = 2.26216 * est["var"] ** 0.5
near("... the PPI++ interval has the t quantile too, not 1.96", (est["ci_high"] - est["ci_low"]) / 2, half, half * 0.06)
right = [(0.0, 0.0), (10.0, 10.0)] * 5
est = ppi.ppi_number([(right, [0.0, 10.0] * 5)])
# 0 and 10, half each: variance 250 / 9 in ten papers, 500 / 19 in all twenty
LAM = 250 / 9 / (2 * 500 / 19)
near("a tool that is always right, as many papers unjudged: lambda", est["lam"], LAM)
near("... variance of the two parts, and the small-sample term 2 x 10^2 / 10^2", est["var"],
     (LAM ** 2 + (1 - LAM) ** 2) * 250 / 9 / 10 + 2)
pairs = [(1, 1), (0, 1), (1, 0), (0, 0), (1, 1), (1, 1), (0, 0), (1, 1), (0, 1), (1, 1), (0, 0), (1, 1)]
rest = [1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 1, 0, 0, 1, 1, 1]
near("0 / 1 values that every paper has: the rate of ppi_mean",
     ppi.ppi_number([(pairs, rest)])["mean"], ppi.ppi_mean(pairs, rest)["rate"])
mixed = [(12.0, 12.0), (40.0, 35.0), (None, 8.0), (75.0, None), (60.0, 60.0), (None, None), (5.0, 5.0),
         (90.0, 90.0), (33.0, 33.0), (71.0, 71.0), (18.0, 18.0), (55.0, 50.0), (62.0, 62.0)]
others = [10.0, None, 44.0, 87.0, None, 63.0, 25.0, 38.0, None, 70.0, 52.0, 49.0]
a = ppi.ppi_number([(mixed, others)])
b = ppi.ppi_number([([(y and 32 + 1.8 * y, f and 32 + 1.8 * f) for y, f in mixed], [f and 32 + 1.8 * f for f in others])])
near("the same numbers on another scale: the mean on that scale", b["mean"], 32 + 1.8 * a["mean"], 1e-9)
near("... and its interval", b["ci_low"], 32 + 1.8 * a["ci_low"], 1e-9)
equal("judged papers, those with a number, unjudged ones", (a["n"], a["n_number"], a["N"]), (13, 11, 12))
near("the judged papers' own mean is that of the numbers given", a["sample_mean"], 521 / 11)
check("the share of papers with a number", 0.7 < a["share"] < 0.9, a["share"])
equal("fewer than 10 judged papers with a number: no estimate", ppi.ppi_number([(mixed[:11], others)]), None)
equal("a stratum with fewer than 10 judged papers: no estimate",
      ppi.ppi_number([(mixed, others), (mixed[:9], others)]), None)
equal("equal numbers: nothing shows how far off a wrong one would be, so no interval, and not one without a width",
      [ppi.ppi_number([([(5.0, 5.0)] * 10, [5.0] * 4)])[k] for k in ("mean", "ci_low", "ci_high", "gain")],
      [5.0, None, None, None])
same = ppi.ppi_number([([(0.0, 0.0)] * 12, [0.0, 40.0, 0.0, 70.0] * 5)])
equal("the judged numbers are all alike: no interval from them alone",
      [same[k] for k in ("sample_mean", "sample_ci_low", "sample_ci_high", "gain")], [0.0, None, None, None])
check("... but one by PPI++, as far below the mean as above it",
      same["mean"] == 0 and 5 < same["ci_high"] < 40 and abs(same["ci_low"] + same["ci_high"]) < 1e-9, same)
high = [(10.0 + k % 3, 18.0 + 2 * (k % 3)) for k in range(20)]      # a tool that is 8 to 10 too high here
beyond = ppi.ppi_number([(high, [10.0 + k % 2 for k in range(200)])])
near("the mean is not moved to the smallest number seen (10)", beyond["mean"],
     10.95 + beyond["lam"] * (10.5 - 19.9))
check("... it is below it, and so can its interval be", 8 < beyond["ci_low"] < beyond["mean"] < 10
      and beyond["mean"] < beyond["ci_high"] < 11, beyond)
# judged 7 x 10, 7 x 11, 6 x 12: 49 pairs differ by 1, 42 by 1, 42 by 2. The tool's numbers (10 to 22) do not count
_l, _rest = beyond["lam"], [y - beyond["lam"] * f for y, f in high]
near("the small-sample term has the size of the differences of the judged numbers", beyond["var"],
     _l ** 2 * 50 / 199 / 200 + statistics.variance(_rest) / 20
     + 2 * ((49 + 42 + 42 * 4) / 133 + (10.95 - beyond["mean"]) ** 2) / 20 ** 2, 1e-9)
# one unjudged paper of 400 whose number the tool misread by far
_r = random.Random(4)
_near = [_r.gauss(60, 10) for _ in range(440)]
_clean = ppi.ppi_number([([(x, x) for x in _near[:40]], _near[40:])])
_spoilt = ppi.ppi_number([([(x, x) for x in _near[:40]], _near[41:] + [1e6])])
check("a number misread by far on an unjudged paper: about the judged papers' own mean and interval",
      abs(_spoilt["mean"] - _spoilt["sample_mean"]) < 0.1 and _spoilt["ci_high"] - _spoilt["ci_low"]
      < 1.15 * (_spoilt["sample_ci_high"] - _spoilt["sample_ci_low"]), (_clean, _spoilt))
# a tool whose numbers all lie near 50: 50 and a tenth of the distance from it
_wide_open = [(float(y), 50 + (y - 50) / 10) for y in range(0, 101, 5)]
_squeezed = ppi.ppi_number([(_wide_open, [f for _, f in _wide_open] * 40)])
check("numbers in a narrow band, one for every paper: lambda makes up for it", 9 < _squeezed["lam"] < 10.1, _squeezed)
_gaps = ppi.ppi_number([(_wide_open + [(None, None)] * 5 + [(50.0, None)] * 2 + [(None, 50.0)] * 2,
                         ([f for _, f in _wide_open] + [None] * 7) * 40)])
check("... but it is not above 1 when the tool finds no number in some papers: it weights their share too",
      _gaps["lam"] == 1 and 30 < _gaps["ci_low"] < 50 < _gaps["ci_high"] < 70, _gaps)
# the tool finds a number in 21 of 28 unjudged papers, and in as many judged ones as have one (23 of 30)
near("... so the share of papers with a number stays right", _gaps["share"], 21 / 28, 1e-9)
near("a difference is that of the two means shown", ppi.ppi_number_difference(beyond, same)[0], beyond["mean"])
few = ppi.ppi_number([([(float(k % 7), 1.0) for k in range(10)] + [(None, 1.0)] * 400, [1.0] * 50)])
check("numbers in 10 of 410 judged papers: an interval", few["ci_low"] < few["mean"] < few["ci_high"], few)
wide = ppi.ppi_number([([(float(k % 7), None) for k in range(10)], []),
                       ([(None, None)] * 10, [None] * 4000)])
equal("too few papers with a number for an interval: none, and no error",
      (wide["ci_low"], wide["ci_high"], wide["gain"], ppi.ppi_number_difference(wide, base_of_ten)[1:]),
      (None, None, None, (None, None)))
two = ppi.ppi_number([(ten, [0.0] * 30), ([(y + 20, 0.0) for y, _ in ten], [0.0] * 110)])
near("strata are weighted by their papers (40 with mean 5.5, 120 with 25.5)", two["mean"], 20.5)
# lambda 0. The variances of the judged numbers, the strata's shares (15 and 5 from 20.5) and the
# small-sample term. It has no part for the distance of 20.5 from 15.5, the mean without the weights
_ys = [y for y, _ in ten]
near("... and their variance", two["var"],
     (0.25 ** 2 + 0.75 ** 2) * statistics.variance(_ys) / 10 + (0.25 * 15 ** 2 + 0.75 * 5 ** 2) / 160
     + (0.25 ** 3 + 0.75 ** 3) * 2 * 2 * statistics.variance(_ys + [y + 20 for y in _ys]) / 10 ** 2, 1e-9)
# all numbers 10 in one stratum and 20 in the other, 10 of 50 papers judged in each: two wrong
# numbers (off by 10) among 20 judged, and what the shares of the strata add for 100 papers
far = ppi.ppi_number([([(x, x)] * 10, [x] * 40) for x in (10.0, 20.0)])
near("... and these shares are estimates too: 2 x 10^2 / 20^2 + 5^2 / 100", far["var"], 0.75)
near("a wrong number counts as the usual difference of two papers", ppi._square_difference([0, 1, 1, 0, 1]), 1.0)
near("... (values 0, 0, 10, 20: 5 pairs that differ, 100, 100, 400, 400, 100)",
     ppi._square_difference([0, 0, 10, 20]), 220.0)
base = ppi.ppi_number([(ten, [0.0] * 30)])
later = ppi.ppi_number([([(y + 3, 0.0) for y, _ in ten], [0.0] * 30)])
d, low, high = ppi.ppi_number_difference(later, base)
near("difference of two groups", d, 3.0)
near("... the variances add", (high - low) / 2, 2.2621572 * (later["var"] + base["var"]) ** 0.5, 2e-2)

# --- batch and map ---
XML = """<?xml version="1.0"?>
<article><front><article-meta><title-group><article-title>A made-up meta-analysis</article-title></title-group>
<abstract><p>Drums helped%s.</p></abstract></article-meta></front>
<body><sec><title>Methods</title><p>An I2 = 50%% was taken as high.</p></sec>
<sec><title>Results</title><p>Heterogeneity was moderate (I2 = 48%%).</p></sec></body></article>
"""
PROFILE = """
values:
  - name: I2
    phrases: [I2]
    per_paper: {take: first, order: [abstract, results]}
"""


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([header] + rows)
    return path


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    text = (ROOT / "tests/profiles/thematic_synthesis.yaml").read_text(encoding="utf-8")
    (tmp / "p.yaml").write_text(text + PROFILE, encoding="utf-8")
    (tmp / "items_ts.yaml").write_text((ROOT / "tests/profiles/items_ts.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp / "a.xml").write_text(XML % " (I2 = 12%)", encoding="utf-8")
    (tmp / "b.xml").write_text(XML % "", encoding="utf-8")
    (tmp / "c.xml").write_text((XML % "").replace("(I2 = 48%)", ""), encoding="utf-8")
    (tmp / "d.xml").write_text("not XML", encoding="utf-8")
    batch(tmp / "p.yaml", [tmp / f"{x}.xml" for x in "abcd"], tmp / "out", log=None)
    equal("batch: paper_values.csv, one line per paper",
          [(r["paper_id"], r["I2"]) for r in read(tmp / "out" / "paper_values.csv")],
          [("a", "12"), ("b", "48"), ("c", "none"), ("d", "")])
    equal("... and in values.csv which value it was",
          [(r["paper_id"], r["value"], r["used"]) for r in read(tmp / "out" / "values.csv")],
          [("a", "12", "1"), ("a", "50", ""), ("a", "48", ""), ("b", "50", ""), ("b", "48", "1"), ("c", "50", "")])
    (tmp / "q.yaml").write_text(text + PROFILE[:PROFILE.index("    per_paper")], encoding="utf-8")
    batch(tmp / "q.yaml", [tmp / "a.xml"], tmp / "out2", log=None)
    # a column where no paper gives the number, one of words with "none" among them, and one that is empty
    save(tmp / "few.csv", ["paper_id", "I2", "Q", "funder", "left"],
         [["a", "12", "none", "none", ""], ["b", "none", "None ", "a town", ""], ["c", "", "unclear", "", ""]])
    map_numbers(tmp / "few.csv", tmp / "few")
    equal("means.csv: a column where every paper read gives none is there, with 0",
          [(r["column"], r["papers"], r["with_number"], r["mean"]) for r in read(tmp / "few" / "means.csv")], [("I2", "2", "1", "12"), ("Q", "2", "0", "")])
    save(tmp / "few_ref.csv", ["paper_id", "I2", "Q"], [["a", "12", "none"], ["b", "none", "4"]])
    map_numbers(tmp / "few.csv", tmp / "few", tmp / "few_ref.csv")
    equal("... a number that a person found there is an error of the tool",
          [(r["column"], r["paper_id"], r["kind"]) for r in read(tmp / "few" / "number_errors.csv")], [("Q", "b", "missed")])
    check("no paper_values.csv without per_paper", not (tmp / "out2" / "paper_values.csv").exists())
    check("load_profile takes per_paper", load_profile(tmp / "p.yaml")["values"][0]["per_paper"]["take"] == "first")

    # 60 papers of two periods; the tool misses a number and has one wrong
    truth = {f"p{k}": 20 + (k * 7) % 41 + (15 if k >= 30 else 0) for k in range(60)}
    tool = dict(truth, p1="none", p31=2, p9="", p5="none")
    truth["p5"] = "none"
    save(tmp / "t.csv", ["paper_id", "I2", "title"], [[p, v, "Drums"] for p, v in tool.items()])
    save(tmp / "papers.csv", ["paper_id", "period", "half"],
         [[p, "early" if int(p[1:]) < 30 else "late", int(p[1:]) % 2] for p in truth])
    judged = [f"p{k}" for k in [*range(14), *range(30, 44)]]
    ref = save(tmp / "ref.csv", ["paper_id", "I2"], [[p, "unclear" if p == "p13" else truth[p]] for p in judged])
    n = map_numbers(tmp / "t.csv", tmp / "map", ref, tmp / "papers.csv", ["period"])
    raw, got = read(tmp / "map" / "means.csv"), read(tmp / "map" / "means_ppi.csv")
    equal("map: one mean for all and one per period, of the number only", (n, [(r["column"], r["group"]) for r in got]),
          (3, [("I2", "all"), ("I2", "early"), ("I2", "late")]))
    equal("means.csv: papers read and those with a number", [(r["papers"], r["with_number"]) for r in raw],
          [("59", "57"), ("29", "27"), ("30", "30")])
    numbers = [v for p, v in tool.items() if v not in ("", "none") and int(p[1:]) < 30]
    equal("... their mean", raw[1]["mean"], f"{sum(numbers) / len(numbers):.6g}")
    m = sum(numbers) / len(numbers)
    equal("... and sd", raw[1]["sd"], f"{(sum((x - m) ** 2 for x in numbers) / (len(numbers) - 1)) ** 0.5:.6g}")
    equal("judged, with a number, unjudged, without an answer",
          [(r["judged"], r["judged_with_number"], r["tool_only"], r["judged_no_value"]) for r in got],
          [("26", "25", "33", "1"), ("12", "11", "17", "1"), ("14", "14", "16", "0")])
    everyone = {g: ppi.ppi_number([(
        [(None if truth[p] == "none" else truth[p], None if tool[p] == "none" else tool[p])
         for p in ps if p in judged and p not in ("p9", "p13")],
        [None if tool[p] == "none" else tool[p] for p in ps if p not in judged or p == "p13"])])
        for g, ps in (("early", [f"p{k}" for k in range(30)]), ("late", [f"p{k}" for k in range(30, 60)]))}
    near("the PPI++ mean is ppi_number's", float(got[1]["ppi_mean"]), everyone["early"]["mean"], 1e-3)
    shares = {g: ppi.ppi_mean([(float(truth[p] != "none"), float(tool[p] != "none")) for p in ps if p in judged and p not in ("p9", "p13")],
                              [float(tool[p] != "none") for p in ps if tool[p] != "" and (p not in judged or p == "p13")])
              for g, ps in (("early", [f"p{k}" for k in range(30)]), ("late", [f"p{k}" for k in range(30, 60)]))}
    for r, g in zip(got[1:], ("early", "late")):
        near(f"the papers that give the number are a PPI++ rate, with its interval ({g})",
             sum(abs(float(r[a]) - shares[g][b]) for a, b in (("share_with_number", "rate"), ("share_ci_low", "ci_low"), ("share_ci_high", "ci_high"))), 0, 1e-5)
    diff = read(tmp / "map" / "mean_differences_ppi.csv")
    equal("one difference, with the first group", [(r["group"], r["compared_with"]) for r in diff], [("late", "early")])
    near("... late minus early", float(diff[0]["difference"]), everyone["late"]["mean"] - everyone["early"]["mean"], 1e-3)
    map_numbers(tmp / "t.csv", tmp / "map2", ref, tmp / "papers.csv", ["half"], "period")
    got = read(tmp / "map2" / "means_ppi.csv")
    half = [p for p in tool if tool[p] != ""]
    by_period = [([(float(truth[p] != "none"), float(tool[p] != "none")) for p in half if (int(p[1:]) < 30) == early and p in judged and p != "p13"],
                  [float(tool[p] != "none") for p in half if (int(p[1:]) < 30) == early and (p not in judged or p == "p13")]) for early in (True, False)]
    near("... and with --strata the one by strata", float(got[0]["share_with_number"]), ppi.ppi_stratified(by_period)["rate"], 1e-5)
    equal("--strata: the number of strata, and why a group has no mean",
          [(r["strata"], bool(r["ppi_mean"]), r["note"][:47]) for r in got],
          [("2", True, "mean of the papers that give a number; assumes "),
           ("", False, "2 of 2 strata with fewer than 10 judged papers:"),
           ("", False, "2 of 2 strata with fewer than 10 judged papers:")])
    map_numbers(tmp / "t.csv", tmp / "map3")
    err = io.StringIO()
    (tmp / "twice").mkdir()
    save(tmp / "twice" / "t.csv", ["paper_id", "I2"], [["a", "12"], ["b", "12"], ["c", "40"]])
    save(tmp / "twice" / "papers.csv", ["paper_id", "same_as"], [["a", ""], ["b", "a"], ["c", ""]])
    with contextlib.redirect_stderr(err):
        map_numbers(tmp / "twice" / "t.csv", tmp / "map5")
    check("a paper that is there twice in the batch run is named", "b" in err.getvalue() and "twice" in err.getvalue(), err.getvalue())
    save(tmp / "wide.csv", ["paper_id", "I2"], [[f"q{k}", 5 if k == 50 else "none"] for k in range(60)])
    save(tmp / "wide_ref.csv", ["paper_id", "I2"], [[f"q{k}", k if k < 10 else "none"] for k in range(20)])
    save(tmp / "wide_papers.csv", ["paper_id", "s"], [[f"q{k}", "x" if k < 10 else "y"] for k in range(60)])
    map_numbers(tmp / "wide.csv", tmp / "map6", tmp / "wide_ref.csv", tmp / "wide_papers.csv", (), "s")
    got = read(tmp / "map6" / "means_ppi.csv")[0]
    save(tmp / "nine_ref.csv", ["paper_id", "I2"], [[f"q{k}", k if k < 9 else "none"] for k in range(20)])
    map_numbers(tmp / "wide.csv", tmp / "map7", tmp / "nine_ref.csv")
    nine = read(tmp / "map7" / "means_ppi.csv")[0]
    equal("nine judged papers with a number: no mean, but the share of the papers that give it",
          (nine["ppi_mean"], nine["share_with_number"] != "", float(nine["share_ci_low"]) < 9 / 20 < float(nine["share_ci_high"])), ("", True, True))
    save(tmp / "odd_papers.csv", ["paper_id", "odd"], [[f"q{k}", k % 2] for k in range(60)])
    map_numbers(tmp / "wide.csv", tmp / "map9", tmp / "nine_ref.csv", tmp / "odd_papers.csv", (), "odd")
    nine = read(tmp / "map9" / "means_ppi.csv")[0]
    equal("... with --strata, the number of strata is that of the share", (nine["ppi_mean"], nine["share_with_number"] != "", nine["strata"]), ("", True, "2"))
    equal("means_ppi.csv: a mean without an interval says why",
          (got["ppi_mean"] != "", got["ppi_ci_low"], got["ppi_ci_high"], NO_INTERVAL in got["note"]), (True, "", "", True))
    # (without p9, which the tool could not read: 23 judged of 29 early papers; 2 of 30 late ones)
    # 20 judged of the 30 early papers and 10 of the 30 late ones: by chance at 1 draw of 100, not of 1000; 24 and 2 are not by chance
    def drawn(early, late, *more):
        kept = [f"p{k}" for k in [*range(early), *range(30, 30 + late)]]
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            map_numbers(tmp / "t.csv", tmp / "map8", save(tmp / "drawn.csv", ["paper_id", "I2"], [[p, truth[p]] for p in kept]), tmp / "papers.csv", *more)
        return [x for x in err.getvalue().splitlines() if x.startswith("Warning: the judged")]
    got = [drawn(24, 2, ["period"]), drawn(20, 10, ["period"]), drawn(24, 2, ["half"]), drawn(24, 2, ["period"], "period"), drawn(24, 2, [])]
    equal("judged papers drawn by a column of --by, without --strata: said", ([len(x) for x in got], "period" in got[0][0], "7% to 79%" in got[0][0]),
          ([1, 0, 0, 0, 0], True, True))
    equal("without --reference: no means_ppi.csv", sorted(p.name for p in (tmp / "map3").iterdir()), ["means.csv", "paper_flow.csv"])

    save(tmp / "bad.csv", ["paper_id", "I2"], [["p1", "12"], ["p2", "about 30"]])
    refused("a cell that is no number", lambda: map_numbers(tmp / "bad.csv", tmp / "m"), "'about 30' is not a number")
    save(tmp / "bad.csv", ["paper_id", "I2"], [["p1", "12"], ["p2", "inf"]])
    refused("... nor an infinite one", lambda: map_numbers(tmp / "bad.csv", tmp / "m"), "'inf' is not a number")
    refused("a table without numbers", lambda: map_numbers(save(tmp / "no.csv", ["paper_id", "title"], [["p1", "x"]]), tmp / "m"),
            "no column with numbers")
    refused("a reference on something else", lambda: map_numbers(
        tmp / "t.csv", tmp / "m", save(tmp / "r.csv", ["paper_id", "Q"], [["p1", "3"]])), "none of its columns")
    refused("--strata without --reference", lambda: map_numbers(tmp / "t.csv", tmp / "m", strata_column="I2"),
            "--strata is used with --reference")

    def command(*args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli.main(["map", str(tmp / "t.csv"), "--out", str(tmp / "m4"), *map(str, args)])
            except SystemExit as e:
                code = e.code
        return code or 0, out.getvalue() + err.getvalue()
    code, text = command("--numbers", "--reference", ref)
    check("methodtrace map --numbers", code == 0 and "1 means" in text and "means_ppi.csv" in text, (code, text))
    code, text = command("--numbers", "--reference", ref, "--cluster", "title", "--dsl")
    equal("... refuses what is for rates only", code, "--numbers cannot be used with --dsl")
    equal("... and --cluster without judged papers", command("--numbers", "--cluster", "title")[0], "--cluster is used with --reference")

# Papers in journals (ppi.ppi_cluster_number, --cluster). 10 journals of two papers that give the same number, 40 or 60:
# a journal's part of the error of the mean is 2 x 10 / 20 = 1
alike = [(40.0 + 20 * (c % 2),) * 2 + (c,) for c in range(10) for _ in (0, 1)]
est = ppi.ppi_cluster_number([(alike, [])])
near("papers of a journal alike: the mean", est["mean"], 50)
equal("... the journals count", (est["clusters"], est["effective"]), (10, 10))
check("... each with its part of the error", all(abs(abs(s) - 1) < 1e-9 for s in est["sums"].values()), est)
# 2 x (20^2, the squared difference of two that differ) / (20 judged papers x 10 judged journals)
near("... the small-sample term", est["small"], 2 * 400 / (20 * 10))
# Fieller's interval has the values x with (mean - x)^2 = t^2 x (variance of the top - 2 x cov + x^2 x that of the bottom), here with
# x = 40 + 20 r, top 0.5 and bottom 1; the top's variance is 10 / 9 x 10 x 0.05^2, and the small-sample terms are 2.5, 1 and 2 over 200
for end in ("ci_low", "ci_high"):
    r = (est[end] - 40) / 20
    near(f"... {end}, with the t quantile for 9 degrees of freedom",
         abs(0.5 - r) / (10 / 9 * 10 * 0.05 ** 2 + (2.5 - 2 * r + 2 * r * r) / 200) ** 0.5, 2.262, 0.001)
equal("... no interval when all numbers are the same", ppi.ppi_cluster_number([([(50.0, 50.0, c) for c in range(12)], [])])["ci_low"], None)
low, high = ppi.ppi_cluster_number_difference(est, est)[1:]
near("the same journals in two groups cancel: only the small-sample terms are left", high, ppi._t_quantile(9) * (2 * est["small"]) ** 0.5)
near("... on both sides", low, -high)
other = ppi.ppi_cluster_number([([(y, f, c + 50) for y, f, c in alike], [])])
near("other journals: the variances add", ppi.ppi_cluster_number_difference(est, other)[2],
     ppi._t_quantile(9) * (10 / 9 * 20 + 2 * est["small"]) ** 0.5)
few = ppi.ppi_cluster_number([([(y, f, c % 4) for y, f, c in alike], [(50.0, 1)] * 9)])
equal("few journals: no interval, nor for a difference", (few["ci_low"], ppi.ppi_cluster_number_difference(few, est)[1:]), (None, (None, None)))
equal("fewer than 10 judged papers: nothing", ppi.ppi_cluster_number([(alike[:9], [])]), None)
rng = random.Random(3)
mixed = [([(None if rng.random() < 0.3 else rng.gauss(50, 9), None if rng.random() < 0.3 else rng.gauss(50, 9), rng.randrange(25)) for _ in range(60)],
          [(None if rng.random() < 0.3 else rng.gauss(50, 9), rng.randrange(40)) for _ in range(200)]) for _ in (0, 1)]
a, b = (ppi.ppi_cluster_number([([(y and m * y + 7, f and m * f + 7, c) for y, f, c in lab], [(f and m * f + 7, c) for f, c in unlab])
                                for lab, unlab in mixed]) for m in (1, 4))
# the tool gives 49 to 51 in the judged papers and 53 to 55 in the others, whatever the right number: lam stays near 0, as in ppi_number. With e at the
# rate for a large lam, all e of the judged papers have the same part in them, and so do all z
far = [(40.0 + 20 * (c % 2), 49.0 + c % 3, c) for c in range(40)], [(53.0 + c % 3, 100 + c) for c in range(200)]
est, plain = ppi.ppi_cluster_number([far]), ppi.ppi_number([([x[:2] for x in far[0]], [f for f, _ in far[1]])])
check("a tool that gives other numbers for the papers not judged does not raise lam by itself",
      abs(est["lam"] - plain["lam"]) < 0.1 and abs(est["mean"] - plain["mean"]) < 1 and 40 < est["mean"] < 60, (est["lam"], plain["lam"], est["mean"], plain["mean"]))
check("another unit gives the same interval in that unit", all(abs(4 * (a[k] - 7) + 7 - b[k]) < 1e-6 for k in ("mean", "ci_low", "ci_high"))
      and abs(a["lam"] - b["lam"]) < 1e-9 and a["ci_low"] < a["mean"] < a["ci_high"], (a, b))
single = [([(y, f, (s, k)) for k, (y, f, _) in enumerate(lab)], [(f, (s, 100 + k)) for k, (f, _) in enumerate(unlab)]) for s, (lab, unlab) in enumerate(mixed)]
a, b = ppi.ppi_cluster_number(single), ppi.ppi_number([([x[:2] for x in lab], [f for f, _ in unlab]) for lab, unlab in mixed])
check("every paper a journal of its own: nearly ppi_number", abs(a["mean"] - b["mean"]) < 0.1
      and abs((a["ci_high"] - a["ci_low"]) / (b["ci_high"] - b["ci_low"]) - 1) < 0.05, (a, b))
# 90 journals of 6 papers, each with its own mean (50 over all journals); some papers give no number
rng, hit, hit_plain = random.Random(8), 0, 0
for _ in range(200):
    papers = []
    for c in range(90):
        centre = rng.gauss(50, 12)
        for _k in range(6):
            y = rng.gauss(centre, 6) if rng.random() < 0.7 else None
            papers.append((y, None if y is None or rng.random() < 0.1 else y + rng.gauss(0, 1), c))
    rng.shuffle(papers)
    lab, unlab = papers[:200], [x[1:] for x in papers[200:]]
    a, b = ppi.ppi_cluster_number([(lab, unlab)]), ppi.ppi_number([([x[:2] for x in lab], [f for f, _ in unlab])])
    hit, hit_plain = hit + (a["ci_low"] <= 50 <= a["ci_high"]), hit_plain + (b["ci_low"] <= 50 <= b["ci_high"])
check("the interval covers the mean of all journals where ppi_number's does not", hit / 200 > 0.91 and hit_plain / 200 < 0.85, (hit / 200, hit_plain / 200))

# --cluster: 60 papers of two years in 30 journals of two, the last paper without a journal; 40 judged
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    ids, number = [f"p{k:02d}" for k in range(60)], [40 + k // 2 for k in range(60)]

    def write(name, header, rows):
        (tmp / name).write_text("\n".join([header] + [",".join(map(str, r)) for r in rows]) + "\n", encoding="utf-8")
        return tmp / name
    table = write("t.csv", "paper_id,Q", zip(ids, number))
    person = write("r.csv", "paper_id,Q", list(zip(ids, number))[:40])
    about = write("p.csv", "paper_id,year,journal,big", [(p, 2020 + k % 2, "" if k == 59 else f"J{k // 2}", "AB"[k > 50]) for k, p in enumerate(ids)])

    def by_cluster(column):
        with contextlib.redirect_stderr(io.StringIO()):
            map_numbers(table, tmp / "m", person, about, ["year"], cluster_column=column)
        found = []
        for name in ("means_ppi.csv", "mean_differences_ppi.csv"):
            with open(tmp / "m" / name, encoding="utf-8-sig", newline="") as f:
                found.append(next(csv.DictReader(f)))
        return found
    got, difference = by_cluster("journal")
    want = ppi.ppi_cluster_number([([(y, y, k // 2) for k, y in enumerate(number[:40])], [(y, k // 2 if k < 59 else "") for k, y in enumerate(number) if k >= 40])])
    equal("--cluster: means_ppi.csv has the mean by journal", [got[c] for c in ("cluster_mean", "cluster_ci_low", "cluster_ci_high", "cluster_lambda", "clusters")],
          [f"{want[c]:.6g}" for c in ("mean", "ci_low", "ci_high", "lam")] + ["31"])
    check("... with a wider interval than that of the papers in the table, and no warning",
          float(got["cluster_ci_high"]) - float(got["cluster_ci_low"]) > float(got["ppi_ci_high"]) - float(got["ppi_ci_low"])
          and "clusters" not in got["note"], got)
    check("... and the difference of the years, in which the journals cancel", abs(float(difference["cluster_difference"])) < 1
          and float(difference["cluster_ci_high"]) - float(difference["cluster_ci_low"])
          < float(difference["ci_high"]) - float(difference["ci_low"]), difference)
    got, difference = by_cluster("big")
    check("... too few clusters: no interval, and the notes say so",
          all(r["cluster_ci_low"] == "" and "no cluster_ interval: 1 effective clusters, fewer than 10" in r["note"] for r in (got, difference))
          and got["cluster_mean"] != "" and got["ppi_ci_low"] != "", (got, difference))
    # the columns are in the table itself; strata by year, and all papers of 2021 in one journal
    table = write("t.csv", "paper_id,Q,hall", [(p, n, 99 if k % 2 else k) for k, (p, n) in enumerate(zip(ids, number))])
    got, difference = by_cluster("hall")
    with open(tmp / "m" / "means.csv", encoding="utf-8-sig", newline="") as f:
        listed = {r["column"] for r in csv.DictReader(f)}
    check("... the column of the journals is no number of its own, and one group with few journals is enough for the note",
          listed == {"Q"} and "no cluster_ interval: 1 effective" in difference["note"], (got, difference))
    table = write("t.csv", "paper_id,Q", zip(ids, number))
    person = write("r.csv", "paper_id,Q", [(p, n + 9 * (k % 2)) for k, (p, n) in enumerate(zip(ids, number)) if k < 20 or k < 50 and k % 2])
    with contextlib.redirect_stderr(io.StringIO()):
        map_numbers(table, tmp / "m", person, about, [], "year", cluster_column="journal")
    with open(tmp / "m" / "means_ppi.csv", encoding="utf-8-sig", newline="") as f:
        got = next(csv.DictReader(f))
    parts = [([(n + 9 * (k % 2), n, k // 2) for k, n in enumerate(number) if k % 2 == year and (k < 20 or k < 50 and k % 2)],
              [(n, k // 2 if k < 59 else "") for k, n in enumerate(number) if k % 2 == year and not (k < 20 or k < 50 and k % 2)]) for year in (0, 1)]
    want = ppi.ppi_cluster_number(parts)
    equal("... with --strata, by stratum", [got[c] for c in ("cluster_mean", "cluster_ci_low", "cluster_ci_high")], [f"{want[c]:.6g}" for c in ("mean", "ci_low", "ci_high")])
    # 12 of 92 judged papers give a number, each of its own journal, and the tool finds none in the 100 others: with the clusters the share
    # of papers with a number is no longer clearly above 0. The papers of 2021 all give one
    ids = [f"p{k:03d}" for k in range(222)]
    held = {p: 40 + 20 * (k % 2) if k < 12 or k >= 192 else "none" for k, p in enumerate(ids)}
    table = write("t.csv", "paper_id,Q", held.items())
    person = write("r.csv", "paper_id,Q", [(p, v) for k, (p, v) in enumerate(held.items()) if k < 92 or k >= 192])
    about = write("p.csv", "paper_id,year,journal", [(p, 2020 + (k >= 192), f"J{k}") for k, p in enumerate(ids)])
    by_cluster("journal")
    with open(tmp / "m" / "means_ppi.csv", encoding="utf-8-sig", newline="") as f:
        _, early, late = csv.DictReader(f)
    with open(tmp / "m" / "mean_differences_ppi.csv", encoding="utf-8-sig", newline="") as f:
        difference = next(csv.DictReader(f))
    said = "no cluster_ interval: with the clusters, the share of papers with a number is not clearly above 0"
    equal("... enough clusters, a plain interval and none by journal: the note says why, also for the difference",
          [(r["clusters_effective"] if r is not difference else "", r["cluster_ci_low"], said in r["note"]) for r in (early, late, difference)],
          [("12.0", "", True), ("30.0", late["cluster_ci_low"], False), ("", "", True)])
    check("... and the other two have what they need", "" not in (early["ppi_ci_low"], late["cluster_ci_low"], difference["ci_low"]), (early, late, difference))
    got, difference = by_cluster(None)
    equal("without --cluster these columns are empty", {r[c] for r in (got, difference) for c in r if c.startswith("cluster")}, {""})

check("MethodTraceError is a ValueError (refused above catches both)", issubclass(MethodTraceError, ValueError))
print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
