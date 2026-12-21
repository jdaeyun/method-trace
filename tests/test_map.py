"""Test the map script (src/make_map.py) with a made-up paper x item table."""
import csv
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from errors import MethodTraceError  # noqa: E402
from accuracy import accuracy_of, corrected, combined_interval, tier, wilson  # noqa: E402
from make_map import cooccurrence, item_columns, make_map  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(ok)
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def close(a, b, tol=1e-3):
    return a is not None and abs(a - b) < tol


# Wilson interval: 10 of 50 -> 0.112 to 0.330 (standard value)
low, high = wilson(10, 50)
check("Wilson interval", close(low, 0.1124) and close(high, 0.3304), (low, high))
check("Wilson with 0 papers", wilson(0, 0) == (None, None))

# Rogan-Gladen
check("correction: raw 0.30, Se 0.80, Sp 0.95 -> 0.3333", close(corrected(0.30, 0.80, 0.95), 0.3333))
check("correction is kept at 0 (raw below 1 - Sp)", corrected(0.02, 0.80, 0.95) == 0.0)
check("correction is kept at 1", corrected(0.99, 0.80, 0.95) == 1.0)
check("no correction when Se + Sp <= 1", corrected(0.3, 0.5, 0.5) is None)

# tiers (decisions in the evaluation notes)
acc = lambda tp, fn, tn, fp: dict(TP=tp, FN=fn, TN=tn, FP=fp)  # noqa: E731
check("auto: Se 0.94, Sp 0.98, 32 positives", tier(acc(30, 2, 49, 1))[0] == "auto")
check("map: Se 0.94 with 25 positives (< 30)", tier(acc(24, 1, 49, 1))[0] == "map")
check("map: Se 0.70", tier(acc(28, 12, 49, 1))[0] == "map")
check("person: Sp 0.90", tier(acc(30, 0, 45, 5))[0] == "person")
check("not_estimable: 19 positives", tier(acc(19, 0, 50, 0))[0] == "not_estimable")
check("not_estimable: 19 negatives", tier(acc(50, 0, 19, 0))[0] == "not_estimable")
check("not_measured without accuracy", tier(None)[0] == "not_measured")
check("person_decides: person even at the auto cut-offs",
      tier(acc(30, 2, 49, 1), person_decides=True)[0] == "person")

# accuracy file from compare.py: strict rows go to ITEM_strict, summary lines skipped
rows = [dict(item_id="tool_x", mode="lenient", TP="1", FP="0", FN="0", TN="5"),
        dict(item_id="tool_x", mode="strict", TP="1", FP="0", FN="1", TN="5"),
        dict(item_id="100 papers compared.", mode="", TP="", FP="", FN="", TN="")]
check("accuracy columns", sorted(accuracy_of(rows)) == ["tool_x", "tool_x_strict"])
# a summary line whose missing-paper ids fall in the count columns
rows.append(dict(item_id="5 papers compared. Papers without a hits file (left out): 1",
                 mode=" 2", TP=" 3", FP=" 4", FN=" 5", TN=" 6"))
check("summary line with numbers is not a result row",
      sorted(accuracy_of(rows)) == ["tool_x", "tool_x_strict"], accuracy_of(rows))
from accuracy import load_accuracy  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    wrong = Path(tmp) / "disagreements.csv"
    wrong.write_text("paper_id,item_id,mode,kind,workbook_note,tool_rows\np1,stage_3,all,FP,,x\n",
                     encoding="utf-8")
    try:
        load_accuracy(wrong)
        check("a file without accuracy rows is refused", False)
    except MethodTraceError as e:
        check("a file without accuracy rows is refused", "no accuracy rows" in str(e), e)

# Monte Carlo interval: repeats with the same seed, contains the estimate
a = acc(45, 5, 90, 2)
i1 = combined_interval((0, 0, 30, 100), a, random.Random("s"), 2000)
i2 = combined_interval((0, 0, 30, 100), a, random.Random("s"), 2000)
point = corrected(0.30, 0.9, 90 / 92)
check("interval repeats with the same seed", i1 == i2)
check("interval contains the estimate", i1[0] < point < i1[1], (i1, point))
check("interval wider than the raw Wilson interval",
      i1[1] - i1[0] > wilson(30, 100)[1] - wilson(30, 100)[0], i1)

# columns: lenient by default, strict replaces the tool column with --strict
table = [dict(paper_id="p", tool_x="1", tool_x_strict="0", stage_1="1")]
check("lenient columns", item_columns(table) == ["tool_x", "stage_1"])
check("strict columns", item_columns(table, strict=True) == ["tool_x_strict", "stage_1"])

# co-occurrence counts; papers with an empty cell left out of that pair
table = [dict(paper_id=f"p{i}", a=a_, b=b_) for i, (a_, b_) in
         enumerate([("1", "1"), ("1", "1"), ("1", "0"), ("0", "1"), ("0", "0"), ("", "1")])]
pair = cooccurrence(table, ["a", "b"])[0]
check("co-occurrence counts",
      (pair["papers"], pair["both"], pair["a_only"], pair["b_only"], pair["neither"])
      == (5, 2, 1, 1, 1), pair)
check("conditional shares", pair["b_given_a"] == "0.6667" and pair["jaccard"] == "0.5000", pair)
check("phi", pair["phi"] == "0.1667", pair)

# pair correction: a true table seen through known errors is recovered
from accuracy import corrected_pair  # noqa: E402
from make_map import cooccurrence as cooc  # noqa: E402
true = [0.30, 0.10, 0.20, 0.40]          # both, A only, B only, neither
se_a, sp_a, se_b, sp_b = 0.9, 0.95, 0.8, 0.97
pa = {(1, 1): se_a, (0, 1): 1 - se_a, (1, 0): 1 - sp_a, (0, 0): sp_a}   # (obs, true)
pb = {(1, 1): se_b, (0, 1): 1 - se_b, (1, 0): 1 - sp_b, (0, 0): sp_b}
cells = [(1, 1), (1, 0), (0, 1), (0, 0)]
observed = [sum(pa[(oa, ta)] * pb[(ob, tb)] * true[cells.index((ta, tb))]
                for ta, tb in cells) for oa, ob in cells]
back = corrected_pair(observed, se_a, sp_a, se_b, sp_b)
check("pair correction recovers the true table",
      all(abs(x - y) < 1e-9 for x, y in zip(back, true)), back)
check("pair correction: perfect accuracy changes nothing",
      all(abs(x - y) < 1e-12 for x, y in
          zip(corrected_pair([0.1, 0.2, 0.3, 0.4], 1, 1, 1, 1), [0.1, 0.2, 0.3, 0.4])))
# a table whose plain inversion has a negative cell: the margins stay the
# single corrected rates (as in rates.csv), no cell is negative
low = [0.01, 0.01, 0.30, 0.68]          # A seen in 2% of papers, below 1 - Sp
fixed = corrected_pair(low, 0.9, 0.97, 0.9, 0.97)
check("pair correction: no negative cell, margins = single corrected rates",
      min(fixed) >= 0 and abs(fixed[0] + fixed[1] - corrected(0.02, 0.9, 0.97)) < 1e-12
      and abs(fixed[0] + fixed[2] - corrected(0.31, 0.9, 0.97)) < 1e-12
      and abs(sum(fixed) - 1) < 1e-12, fixed)
check("pair correction: no answer when Se + Sp <= 1", corrected_pair(observed, 0.5, 0.5, 1, 1) is None)
tab = [dict(paper_id=f"p{i}", a=str(int(i % 2 == 0)), b=str(int(i % 3 == 0)), c=str(int(i < 5)))
       for i in range(60)]
good, weak = dict(TP=40, FN=1, TN=58, FP=1), dict(TP=10, FN=1, TN=80, FP=1)
rows = {(r["item_a"], r["item_b"]): r for r in cooc(tab, ["a", "b", "c"],
                                                    dict(a=good, b=good, c=weak), draws=300)}
check("pair of auto items corrected, with an interval",
      rows[("a", "b")]["corrected_share_both"] and rows[("a", "b")]["corrected_phi_ci_low"],
      rows[("a", "b")])
check("pair with a not-estimable item not corrected",
      not rows[("a", "c")]["corrected_share_both"] and "not in tier" in rows[("a", "c")]["note"],
      rows[("a", "c")])

# an item never found: corrected phi not defined, so no interval either
zero = [dict(paper_id=f"p{i}", a=str(int(i % 2 == 0)), b="0") for i in range(60)]
z = cooc(zero, ["a", "b"], dict(a=good, b=good), draws=300)[0]
check("undefined corrected phi has no interval",
      z["corrected_phi"] == "" and z["corrected_phi_ci_low"] == "" and "not defined" in z["note"], z)
from map_svg import heatmap_svg  # noqa: E402
long_names = ["check_selection_agreement_statistic_strict", "b", "c"]
svg = heatmap_svg(long_names, [], "t")
h = int(svg.split("height='")[1].split("'")[0])
check("heat map tall enough for long turned labels", h >= 60 + 3 * 18 + 42 * 6.2 * 0.87 + 40, h)
import re as _re  # noqa: E402
for corr in (False, True):
    for measure in ("share", "phi"):
        svg = heatmap_svg(["a", "b"], [], "t", corrected=corr, measure=measure)
        w = int(svg.split("width='")[1].split("'")[0])
        xs = [float(x) for x in _re.findall(r"<text x='([\d.]+)'", svg)]
        check(f"small heat map wide enough for its legend (corrected={corr}, {measure})",
              max(xs) + 100 < w, (w, max(xs)))
pair = dict(item_a="a", item_b="b", papers=10, both=3, a_only=1, b_only=2, share_both="0.3000",
            phi="0.1000", corrected_share_both="0.2500", corrected_share_both_ci_low="0.1000",
            corrected_share_both_ci_high="0.4000", corrected_phi="-0.2150",
            corrected_phi_ci_low="-0.5000", corrected_phi_ci_high="0.1000")
tip = heatmap_svg(["a", "b"], [pair], "t", corrected=True, measure="phi").split("<title>")[1]
check("corrected phi map: tooltip gives the share as a percentage and phi as a number",
      "both in 25%" in tip and "phi -0.2150 (95% interval -0.5000 to 0.1000)" in tip
      and "-22%" not in tip, tip)
empty = [dict(paper_id="p1", a="", b="1")]
e = cooc(empty, ["a", "b"], dict(a=good, b=good), draws=10)[0]
# a rare item: phi not defined in some draws, and the note says so
import io as _io, contextlib as _cl  # noqa: E401,E402
rare = ([dict(paper_id=f"p{i}", a=str(int(i % 2 == 0)), b=str(int(i < 10))) for i in range(500)])
pr = cooc(rare, ["a", "b"], dict(a=good, b=dict(TP=40, FN=2, TN=69, FP=1)), draws=1000)[0]
check("draws with phi not defined are counted in the note",
      "phi not defined in" in pr["note"], pr["note"])
with tempfile.TemporaryDirectory() as tmp:
    small = Path(tmp) / "small.csv"
    small.write_text("item_id,mode,n,TP,FP,FN,TN\nstage_3,all,40,20,1,0,19\n", encoding="utf-8")
    err = _io.StringIO()
    with _cl.redirect_stderr(err):
        load_accuracy(small)
    check("a small evaluation sample gives a warning", "assume" in err.getvalue(), err.getvalue())
check("pair with no paper: note says so", e["papers"] == 0 and "no paper" in e["note"], e)

# whole run, grouped by a papers file column and by an item column
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    rng = random.Random(1)
    with open(tmp / "table.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["paper_id", "stage_3", "other_braun_clarke"])
        for i in range(60):
            w.writerow([f"p{i}", int(rng.random() < 0.6), int(i % 3 == 0)])
        w.writerow(["broken", "", ""])
    with open(tmp / "papers.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pmcid", "year"])
        for i in range(60):
            w.writerow([f"p{i}", 2016 + i % 2])
    with open(tmp / "acc.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "mode", "TP", "FP", "FN", "TN"])
        w.writerow(["stage_3", "all", 40, 1, 2, 57])
        w.writerow(["other_braun_clarke", "all", 9, 0, 0, 91])
    rates, pairs = make_map(tmp / "table.csv", tmp / "out", tmp / "acc.csv", tmp / "papers.csv",
                            ["year", "other_braun_clarke"], id_column="pmcid", draws=500)
    by = {(r["column"], r["group_by"], r["group"]): r for r in rates}
    s3 = by[("stage_3", "all", "all")]
    check("unread paper left out", s3["papers"] == 60, s3)
    check("auto item gets a corrected rate and interval",
          s3["tier"] == "auto" and s3["corrected_rate"] and s3["corrected_ci_low"], s3)
    bc = by[("other_braun_clarke", "all", "all")]
    check("not_estimable item: raw rate only, note says why",
          bc["tier"] == "not_estimable" and not bc["corrected_rate"]
          and "too few" in bc["note"], bc)
    from make_map import rates as rates_of  # noqa: E402
    empty = rates_of([{"paper_id": "p1", "stage_3": ""}], ["stage_3"],
                     {("all", "all"): ["p1"]}, {"stage_3": {"TP": 40, "FP": 1, "FN": 2, "TN": 57}},
                     draws=10)[0]
    check("no paper with a value: note says so", empty["papers"] == 0
          and "no paper" in empty["note"], empty)
    check("groups from the papers file", ("stage_3", "year", "2016") in by
          and by[("stage_3", "year", "2016")]["papers"] == 30)
    check("groups from an item column", ("stage_3", "other_braun_clarke", "1") in by
          and by[("stage_3", "other_braun_clarke", "1")]["papers"] == 20)
    svg = (tmp / "out" / "cooccurrence.svg").read_text(encoding="utf-8")
    check("heat map with tooltips", svg.startswith("<svg") and "<title>" in svg)
    check("corrected heat map written with accuracy",
          (tmp / "out" / "cooccurrence_corrected.svg").exists())
    again, _ = make_map(tmp / "table.csv", tmp / "out2", tmp / "acc.csv", tmp / "papers.csv",
                        ["year", "other_braun_clarke"], id_column="pmcid", draws=500)
    check("same numbers on a second run", again == rates)
    (tmp / "items.yaml").write_text("items:\n  - id: stage_3\n    person_decides: true\n",
                                    encoding="utf-8")
    pd, pp = make_map(tmp / "table.csv", tmp / "out3", tmp / "acc.csv", tmp / "papers.csv",
                      [], id_column="pmcid", draws=200, items_path=tmp / "items.yaml")
    s3 = pd[0]
    check("person_decides item: tier person, raw rate only, note says why",
          s3["tier"] == "person" and not s3["corrected_rate"] and "person_decides" in s3["note"], s3)
    check("person_decides item: co-occurrence not corrected",
          not pp[0]["corrected_share_both"] and pp[0]["tier_a"] == "person", pp[0])
    import make_map as mm
    ids = mm.person_items(ROOT / "annotation" / "items_ts.yaml")
    check("items file: check_analysis_checked and q_reflexivity are person_decides",
          {"check_analysis_checked", "q_reflexivity"} <= ids, ids)

# Papers with a reference value are counted by it, the others corrected
# (review, December 2026: tuning papers must not be corrected with an Se
# they do not have)
from accuracy import combined, fmt  # noqa: E402
from make_map import differences, groups_of as _groups, rates as _rates  # noqa: E402
check("combined: no reference papers = Rogan-Gladen",
      abs(combined(0, 0, 0.5, 100, 0.9, 0.95) - corrected(0.5, 0.9, 0.95)) < 1e-12)
check("combined: all papers known = their reference rate", combined(7, 10, 0.0, 0, 0.9, 0.95) == 0.7)
check("combined: weighted by numbers",
      abs(combined(5, 10, 0.5, 30, 0.9, 0.95) - (5 + 30 * corrected(0.5, 0.9, 0.95)) / 40) < 1e-12)
tab2 = [dict(paper_id=f"p{i}", stage_3=str(int(i % 5 < 3))) for i in range(200)]
ref2 = {f"p{i}": dict(paper_id=f"p{i}", stage_3="1") for i in range(20)}
acc2 = dict(stage_3=dict(TP=40, FN=2, TN=57, FP=1))
meta2 = {f"p{i}": dict(paper_id=f"p{i}", period="early" if i < 100 else "late")
         for i in range(200)}
g2 = _groups(tab2, meta2, ["period"])
r_ref = {(r["group"]): r for r in _rates(tab2, ["stage_3"], g2, acc2, draws=300, reference=ref2)}
check("rates: reference papers counted and noted",
      r_ref["all"]["reference_papers"] == 20 and "20 papers counted" in r_ref["all"]["note"],
      r_ref["all"])
# a judged paper the batch could not read is left out of the reference
# count too, so reference_papers never exceeds papers (review 15)
tab2u = [dict(r, stage_3="") if r["paper_id"] in ("p0", "p1") else r for r in tab2]
r_unread = {(r["group"]): r for r in _rates(tab2u, ["stage_3"], g2, acc2, draws=300,
                                             reference=ref2)}
check("rates: unread judged papers not counted by their reference value",
      r_unread["all"]["papers"] == 198 and r_unread["all"]["reference_papers"] == 18,
      r_unread["all"])
r_plain = {(r["group"]): r for r in _rates(tab2, ["stage_3"], g2, acc2, draws=300)}
check("rates: without reference the old numbers",
      r_plain["all"]["corrected_rate"] == fmt(corrected(0.6, 40 / 42, 57 / 58))
      and r_plain["all"]["reference_papers"] == "", r_plain["all"])
# group differences with shared Se / Sp draws
tab3 = [dict(paper_id=f"p{i}", stage_3=str(int((i % 10) < (4 if i < 300 else 6))))
        for i in range(600)]
meta3 = {f"p{i}": dict(paper_id=f"p{i}", period="1" if i < 300 else "2") for i in range(600)}
acc3 = dict(stage_3=dict(TP=36, FN=4, TN=57, FP=3))
g3 = _groups(tab3, meta3, ["period"])
d = differences(tab3, ["stage_3"], g3, acc3, draws=2000)[0]
r3 = {r["group"]: r for r in _rates(tab3, ["stage_3"], g3, acc3, draws=2000)}
naive = (float(r3["2"]["corrected_ci_high"]) - float(r3["1"]["corrected_ci_low"])) - \
        (float(r3["2"]["corrected_ci_low"]) - float(r3["1"]["corrected_ci_high"]))
check("difference: point = rate 2 - rate 1",
      abs(float(d["difference"]) - (float(r3["2"]["corrected_rate"])
                                    - float(r3["1"]["corrected_rate"]))) < 2e-4, d)
# naive / sqrt(2): the width if the two rates' errors were independent
check("difference: shared draws give a narrower interval than independent rates would",
      float(d["ci_high"]) - float(d["ci_low"]) < 0.85 * naive / 2 ** 0.5
      and float(d["ci_low"]) < float(d["difference"]) < float(d["ci_high"]), (d, naive))

# phi heat map: diverging scale; length groups; co-occurrence by group
from make_map import add_length_groups  # noqa: E402
from map_svg import BLUE_ARM, MIDPOINT, RED_ARM, phi_color  # noqa: E402
check("phi colors: blue for positive, red for negative, grey near 0",
      phi_color(0.5, 0.5) == BLUE_ARM[-1] and phi_color(-0.1, 0.5) in RED_ARM
      and phi_color(0.001, 0.5) == MIDPOINT)
ph_pairs = cooc(tab, ["a", "b", "c"])
svg_phi = heatmap_svg(["a", "b", "c"], ph_pairs, "t", measure="phi")
check("phi heat map uses the diverging scale",
      any(c in svg_phi for c in BLUE_ARM + RED_ARM) and "independent" in svg_phi)
meta_len = {f"p{i}": dict(paper_id=f"p{i}", methods_words=str(100 * i)) for i in range(1, 10)}
meta_len["z"] = dict(paper_id="z", methods_words="0", error="")
meta_len["e"] = dict(paper_id="e", methods_words="0", error="no text found")
add_length_groups(meta_len)
check("methods_length in thirds; no Methods and unread papers apart",
      [meta_len[f"p{i}"]["methods_length"] for i in range(1, 10)]
      == ["1 short"] * 3 + ["2 medium"] * 3 + ["3 long"] * 3
      and meta_len["z"]["methods_length"] == "0 no methods"
      and meta_len["e"]["methods_length"] == "", meta_len)
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    with open(tmp / "t.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["paper_id", "stage_3", "stage_1"])
        for i in range(30):
            w.writerow([f"p{i}", int(i % 2 == 0), int(i % 3 == 0)])
    with open(tmp / "p.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["paper_id", "methods_words"])
        for i in range(30):
            w.writerow([f"p{i}", 50 * i + 50])
    make_map(tmp / "t.csv", tmp / "o", papers_path=tmp / "p.csv",
             cooccurrence_by=["methods_length"], draws=50)
    rows = list(csv.DictReader(open(tmp / "o" / "cooccurrence_by.csv", encoding="utf-8-sig")))
    check("co-occurrence within length groups",
          sorted({r["group"] for r in rows}) == ["1 short", "2 medium", "3 long"]
          and sum(int(r["papers"]) for r in rows) == 30, rows)
    check("phi heat map written", (tmp / "o" / "cooccurrence_phi.svg").exists())

# reference values are a sample too (superpopulation, sixth review): all
# papers known still gives an interval around their rate
_ki = combined_interval((7, 10, 0, 0), acc(45, 5, 90, 2), random.Random("k"), 2000)
check("combined interval: known papers drawn too",
      _ki[0] < 0.7 < _ki[1] and _ki[1] - _ki[0] > 0.3, _ki)

# --reference ids are linked like compare.read_hits; none in common stops
from make_map import link_reference  # noqa: E402
import contextlib  # noqa: E402
import io  # noqa: E402
_err = io.StringIO()
with contextlib.redirect_stderr(_err):
    _ln = link_reference([{"paper_id": "PMC1"}, {"paper_id": "PMC2"}, {"paper_id": "PMC9"}],
                         ["PMC1", "run-PMC2", "PMC3"], "ref.csv")
check("reference ids: exact and suffix linked, others warned",
      set(_ln) == {"PMC1", "run-PMC2"} and "1 of 3 papers" in _err.getvalue(), (_ln, _err.getvalue()))
try:
    link_reference([{"paper_id": "X1"}], ["PMC1"], "ref.csv")
    check("reference ids: none in common stops", False)
except MethodTraceError as e:
    check("reference ids: none in common stops", "no paper id" in str(e), str(e))

# rounding left a cell a hair below 0, and pair_measures failed on its
# square root (review 8)
from accuracy import pair_measures  # noqa: E402
cells = corrected_pair([0.10862143939679048, 0.4488357518144726, 0.42801799796212886,
                        0.014524810826608081],
                       0.5127229304967305, 0.7707062363967483, 0.9695745813892553,
                       0.6906021188441063)
check("corrected pair: no cell below 0, phi computable",
      min(cells) >= 0 and "phi" in pair_measures(*cells), cells)

# review 8: map details
import csv as _csv  # noqa: E402
from make_map import PAIR_COLUMNS, write as _write  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp) / "empty.csv"
    _write(out, [], PAIR_COLUMNS)
    check("an empty CSV keeps its header",
          next(_csv.reader(out.open(encoding="utf-8-sig"))) == PAIR_COLUMNS)
one = cooc(tab, ["a", "b"], dict(a=good, b=good), draws=300)[0]
other = cooc(tab, ["a", "b"], dict(a=good, b=good), draws=300, group="period=late")[0]
check("co-occurrence by group: each group has its own draws",
      one["corrected_share_both"] == other["corrected_share_both"]
      and one["corrected_share_both_ci_low"] != other["corrected_share_both_ci_low"],
      (one["corrected_share_both_ci_low"], other["corrected_share_both_ci_low"]))
noted = cooc(tab, ["a", "b"], dict(a=good, b=good), draws=50, reference={"p1": {}})[0]
check("co-occurrence notes that reference values are not used",
      "papers in --reference are corrected like the others" in noted["note"], noted["note"])
import make_map as _mm  # noqa: E402
_orig, _calls = _mm.combined, [0]


def _sometimes_none(*a):
    _calls[0] += 1
    return None if _calls[0] > 2 and _calls[0] % 10 == 0 else _orig(*a)


_mm.combined = _sometimes_none
try:
    dw = differences(tab3, ["stage_3"], g3, acc3, draws=500)[0]
finally:
    _mm.combined = _orig
dn = differences(tab3, ["stage_3"], g3, acc3, draws=500)[0]
check("difference: draws left out are counted in the note",
      _re.search(r"\b\d+ of 500 draws had Se \+ Sp <= 1", dw["note"])
      and "draws had" not in dn["note"], (dw["note"], dn["note"]))
undefined = dict(pair, corrected_phi="", corrected_phi_ci_low="", corrected_phi_ci_high="",
                 tier_a="auto", tier_b="map")
tip = heatmap_svg(["a", "b"], [undefined], "t", corrected=True, measure="phi").split("<title>")[1]
check("corrected phi map: an undefined corrected phi says why",
      "Corrected phi not defined" in tip and "all or no papers" not in tip, tip[:300])
svg = heatmap_svg(["a", "b"], [undefined], "t", corrected=True, measure="phi")
check("corrected phi map: the hatched legend covers both reasons",
      "not corrected (an item not in tier auto or map) or not defined" in svg)

# a paper listed twice and draws below 1 are refused; "nan" sorts as text
from make_map import _sort_key  # noqa: E402
check("nan sorts as text", sorted(["2", "nan", "1", "b"], key=_sort_key) == ["1", "2", "b", "nan"],
      sorted(["2", "nan", "1", "b"], key=_sort_key))
with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    (tmp / "t.csv").write_text("paper_id,a\nP1,1\nP1,0\n", encoding="utf-8")
    try:
        make_map(tmp / "t.csv", tmp / "o")
        refused = False
    except MethodTraceError as e:
        refused = "more than once" in str(e)
    check("a paper_id listed twice is refused", refused)
    (tmp / "t.csv").write_text("paper_id,a\nP1,1\nP2,0\n", encoding="utf-8")
    try:
        make_map(tmp / "t.csv", tmp / "o", draws=0)
        refused = False
    except MethodTraceError as e:
        refused = "draws" in str(e)
    check("draws below 1 refused", refused)

# a group with no paper read: the difference note says so
tab4 = [dict(paper_id="p1", stage_3="1"), dict(paper_id="p2", stage_3="0"),
        dict(paper_id="p3", stage_3="")]
meta4 = {"p1": dict(paper_id="p1", period="1"), "p2": dict(paper_id="p2", period="1"),
         "p3": dict(paper_id="p3", period="2")}
d4 = differences(tab4, ["stage_3"], _groups(tab4, meta4, ["period"]), acc3, draws=50)
d4 = [r for r in d4 if r["group"] == "2"][0]
check("difference: a group with no paper read is named in the note",
      "no papers read in group 2" in d4["note"] and "Se + Sp" not in d4["note"], d4["note"])

# papers read from a CSV as text: "0" is no papers; the phi legend has no
# wide gap before the hatched box
zero = dict(pair, papers="0")
check("a pair with papers '0' (text) is an empty cell",
      "no papers" in heatmap_svg(["a", "b"], [zero], "t"))
svg = heatmap_svg(["a", "b"], [], "t", measure="phi")
xs = sorted(float(x) for x in _re.findall(r"<rect x='([\d.]+)' y='[\d.]+' width='14'", svg))
check("phi legend: the hatched box follows the scale", xs[-1] - xs[-2] < 100, xs[-3:])

# a table without paper_id (not a paper x item table) is refused with a message
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "t.csv").write_text("id,stage_1\na,1\nb,0\n", encoding="utf-8")
    try:
        make_map(tmp / "t.csv", tmp / "out")
        said = ""
    except MethodTraceError as e:
        said = str(e)
    check("table without paper_id: a clear error", "no column 'paper_id'" in said, said)

# Prediction-powered rates (src/ppi.py) and the DSL input
from ppi import ppi_mean  # noqa: E402
_lab = [(1, 1)] * 6 + [(0, 0)] * 12 + [(1, 0), (0, 1)]
_est = ppi_mean(_lab, [1] * 30 + [0] * 70)
check("ppi: a tool that agrees with the sample moves the rate towards the tool's",
      _est["lam"] > 0.5 and 0.30 < _est["rate"] < 0.35 and _est["gain"] > 1
      and _est["ci_low"] < _est["rate"] < _est["ci_high"], _est)
_noise = ppi_mean([(1, 0), (0, 0)] * 6, [1] * 50)
check("ppi: a tool unrelated to the reference gives the sample's own rate",
      _noise["lam"] == 0.0 and abs(_noise["rate"] - 0.5) < 1e-9, _noise)
check("ppi: too few judged papers give no rate", ppi_mean(_lab[:9], [1, 0]) is None)
# review 10: a correction that pushes the estimate below 0 is clamped,
# with the interval kept in order; one unjudged paper still adds variance
_neg = ppi_mean([(1, 1)] * 2 + [(0, 1)] * 6 + [(0, 0)] * 2, [0] * 100)
check("ppi: an estimate below 0 is set to 0 and the interval stays in order",
      _neg["clamped"] and _neg["rate"] == 0.0 and 0.0 <= _neg["ci_low"] <= _neg["ci_high"] <= 1.0,
      _neg)
_one = ppi_mean(_lab, [1])
check("ppi: one unjudged paper still adds the tool's variance",
      _one["lam"] == 0.0 or _one["ci_high"] - _one["ci_low"] > 0, _one)
# coverage simulation, December 2026: no judged paper reports the item
# (a rare item, few judged papers): the sample's Wilson interval, not a
# normal interval of no width
_none = ppi_mean([(0, 0)] * 23 + [(0, 1)] * 2, [0] * 900 + [1] * 30)
check("ppi: no judged paper with the item gives the sample's Wilson interval",
      _none["wilson"] and _none["rate"] == 0.0 and _none["ci_low"] == 0.0
      and 0.10 < _none["ci_high"] < 0.16 and _none["sample_ci_high"] == _none["ci_high"], _none)
check("ppi: judged papers with both values keep the normal interval",
      not _est["wilson"], _est)
# no disagreement in the judged sample: the correction term's variance is
# at least 1/n^2 (that of one disagreement with lam = 1), so 0 and 1
# disagreements give about the same width
import math as _m  # noqa: E402
_agree = ppi_mean([(1, 1)] * 5 + [(0, 0)] * 45, [1] * 50 + [0] * 900)
_one_dis = ppi_mean([(1, 1)] * 5 + [(0, 1)] + [(0, 0)] * 44, [1] * 50 + [0] * 900)
check("ppi: no disagreement gives the 1/n^2 floor and a width near that of one disagreement",
      _agree["floor"] and not _agree["wilson"] and not _one_dis["floor"]
      and _agree["ci_high"] - _agree["ci_low"] >= 2 * 1.959 / 50
      and 0.7 < (_agree["ci_high"] - _agree["ci_low"]) / (_one_dis["ci_high"] - _one_dis["ci_low"]) < 1.3,
      (_agree, _one_dis))
check("ppi: the floor does not apply to a one-valued sample (Wilson interval)",
      not _none["floor"], _none)
# every judged paper the same and the tool agreeing on all of them, with
# unjudged papers: the floor raises the variance, but both intervals are
# the Wilson interval, so there is no gain to give (None, not 0)
_same_agree = ppi_mean([(0, 0)] * 25, [0] * 900 + [1] * 30)
check("ppi: one-valued sample with the tool agreeing gives no gain",
      _same_agree["wilson"] and _same_agree["gain"] is None and not _same_agree["floor"],
      _same_agree)
from ppi import dsl_rows  # noqa: E402
_rows_d, _head_d, _ = dsl_rows([dict(paper_id="P1", a="1")], ["a"], {"P1": {"a": "1"}},
                               {"P1": dict(paper_id="P1", sample_prob="0.5", a="x", year="2020")},
                               prob_column="sample_prob")
check("dsl: --papers columns named like ours are not repeated or written over",
      _head_d == ["paper_id", "labelled", "sample_prob", "a", "a_labelled", "a_sample_prob",
                  "a_pred", "year"]
      and _rows_d[0]["a"] == "1" and _rows_d[0]["sample_prob"] == "0.5", (_head_d, _rows_d))
# DSL: papers the tool could not read are left out (as in PPI and the
# rates), sample_prob counts the papers read, and a judged paper without
# a yes / no for a column has COL_labelled 0 (review 14)
_tab = [dict(paper_id="P1", a="1"), dict(paper_id="P2", a="0"), dict(paper_id="P3", a=""),
        dict(paper_id="P4", a="1")]
_rows_u, _, _note_u = dsl_rows(_tab, ["a"], {"P1": {"a": "1"}, "P2": {"a": ""}})
check("dsl: unread papers left out, sample_prob over the papers read",
      [r["paper_id"] for r in _rows_u] == ["P1", "P2", "P4"]
      and abs(_rows_u[0]["sample_prob"] - 2 / 3) < 1e-9 and "1 papers the tool could not read"
      in _note_u, (_rows_u, _note_u))
check("dsl: a judged paper without a yes / no has COL_labelled 0",
      [(r["labelled"], r["a_labelled"]) for r in _rows_u] == [(1, 1), (1, 0), (0, 0)], _rows_u)
_rows_s, _, _note_s = dsl_rows(_tab, ["a"], {"P1": {"a": "1"}, "P4": {"a": "1"}},
                               strata={"P1": "2020", "P2": "2020", "P3": "2021", "P4": "2021"})
check("dsl: sample_prob per stratum (judged / read papers of the stratum)",
      [r["sample_prob"] for r in _rows_s] == [0.5, 0.5, 1.0] and "per stratum" in _note_s,
      (_rows_s, _note_s))
# a stratum (or the whole table) with no judged paper would get
# sample_prob 0, which a design-based estimator divides by: refused
# (review 15)
for _kw in (dict(strata={"P1": "2020", "P2": "2020", "P3": "2021", "P4": "2021"}), {}):
    try:
        dsl_rows(_tab, ["a"], {"P1": {"a": "1"}} if _kw else {"P3": {"a": "1"}}, **_kw)
        _refused = False
    except ValueError:
        _refused = True
    check(f"dsl: no judged paper {'in a stratum' if _kw else 'among the papers read'} refused",
          _refused)
# COL_sample_prob: a judged paper with unclear / n/a for a column lowers
# that column's chance of a value (review 15): 4 of 8 papers judged, one
# of them unclear for a -> a_sample_prob 0.5 x 3/4; b judged on all 4
_tab8 = [dict(paper_id=f"Q{k}", a="1", b="0") for k in range(8)]
_ref8 = {f"Q{k}": {"a": "1" if k else "", "b": "1"} for k in range(4)}
_rows8, _, _note8 = dsl_rows(_tab8, ["a", "b"], _ref8)
check("dsl: COL_sample_prob = sample_prob x share of judged papers with a yes / no",
      {r["a_sample_prob"] for r in _rows8} == {0.375} and {r["b_sample_prob"] for r in _rows8}
      == {0.5} and "COL_sample_prob" in _note8, (_rows8[0], _note8))
_rows9, _, _note9 = dsl_rows(_tab8, ["a", "b"], {k: {"a": "", "b": "1"} for k in _ref8})
check("dsl: a column with no yes / no gets an empty COL_sample_prob and a note",
      {r["a_sample_prob"] for r in _rows9} == {""} and "for a" in _note9, _note9)
# stratified PPI (review 15): the strata's estimates are weighted before
# they are kept within 0 and 1. Stratum A's estimate is -0.2 (the tool
# finds the item in 3 judged papers, 1 right, and in no other paper);
# stratum B's is 0.3; equal weights give 0.05, not (0 + 0.3) / 2
from ppi import ppi_mean as _pm, ppi_stratified as _ps  # noqa: E402
_a = ([(1, 1)] + [(0, 1)] * 2 + [(0, 0)] * 7, [0] * 40)
_b = ([(1, 1)] * 3 + [(0, 0)] * 7, [1] * 12 + [0] * 28)
_ea, _eb, _es = _pm(*_a), _pm(*_b), _ps([_a, _b])
check("ppi strata: weighted before clipping",
      abs(_ea["raw_rate"] + 0.2) < 1e-9 and _ea["rate"] == 0.0
      and abs(_es["rate"] - (_ea["raw_rate"] + _eb["raw_rate"]) / 2) < 1e-9
      and not _es["clamped"], (_ea["raw_rate"], _eb["raw_rate"], _es["rate"]))
# a stratum with no paper read has weight 0: left out, not "too few judged"
_one = _ps([_b, ([], [])])
check("ppi strata: an empty stratum is left out (one left: the plain estimate)",
      _one is not None and _one["rate"] == _eb["rate"] and "strata" not in _one, _one)
# the few-minority warning looks at each stratum: 2 positives in each of
# two strata (4 pooled, 2 per stratum) and 3 in each (6 pooled, but 3 per
# stratum: still too few)
_c = ([(1, 1)] * 3 + [(0, 0)] * 9, [1] * 10 + [0] * 30)
check("ppi strata: minority is the smallest stratum's",
      _ps([_c, _c])["minority"] == 3 and _pm(_c[0] * 2, _c[1] * 2)["minority"] == 6)
# stratified PPI: equal numbers judged in a small and a large stratum
# with different rates; the pooled estimate leans to the small stratum,
# the stratified one does not (review 14)
from ppi import ppi_stratified  # noqa: E402
import random as _random  # noqa: E402
_rng = _random.Random(14)


def _stratum(p, n, big_n, error):
    lab = []
    for _ in range(n):
        y = int(_rng.random() < p)
        lab.append((y, y if _rng.random() >= error else 1 - y))
    unl = []
    for _ in range(big_n):
        y = int(_rng.random() < p)
        unl.append(y if _rng.random() >= error else 1 - y)
    return lab, unl


_bias_pooled, _bias_strat, _reps = 0.0, 0.0, 200
for _ in range(_reps):
    _small, _large = _stratum(0.1, 20, 80, 0.3), _stratum(0.6, 20, 1980, 0.3)
    _true = (100 * 0.1 + 2000 * 0.6) / 2100
    from ppi import ppi_mean as _pm  # noqa: E402
    _bias_pooled += _pm(_small[0] + _large[0], _small[1] + _large[1])["rate"] - _true
    _bias_strat += ppi_stratified([_small, _large])["rate"] - _true
check("ppi_stratified: no bias from equal allocation; the pooled estimate has some",
      abs(_bias_strat / _reps) < 0.02 and abs(_bias_pooled / _reps) > 0.04,
      (_bias_strat / _reps, _bias_pooled / _reps))
check("ppi_stratified: a stratum with too few judged papers gives no rate",
      ppi_stratified([_stratum(0.5, 5, 100, 0.1), _stratum(0.5, 20, 100, 0.1)]) is None)
with tempfile.TemporaryDirectory() as _d:
    _d = Path(_d)
    _rows = [dict(paper_id=f"P{i}", a="1" if i % 3 == 0 else "0") for i in range(60)]
    _write(_d / "t.csv", _rows, ["paper_id", "a"])
    _write(_d / "r.csv", [dict(paper_id=f"P{i}", a="1" if i % 3 == 0 else "0")
                          for i in range(0, 60, 4)], ["paper_id", "a"])
    _write(_d / "p.csv", [dict(paper_id=f"P{i}", year=str(2020 + i % 2)) for i in range(60)],
           ["paper_id", "year"])
    make_map(_d / "t.csv", _d / "o", papers_path=_d / "p.csv", by=["year"],
             reference_path=_d / "r.csv", ppi=True, dsl=True, items_path=None)
    _ppi = {r["group"]: r for r in csv.DictReader(open(_d / "o" / "rates_ppi.csv",
                                                       encoding="utf-8-sig"))}
    _dsl = list(csv.DictReader(open(_d / "o" / "dsl_input.csv", encoding="utf-8-sig")))
    check("ppi: rates_ppi.csv for all papers; a group with few judged papers has none",
          _ppi["all"]["judged"] == "15" and _ppi["all"]["tool_only"] == "45"
          and _ppi["all"]["ppi_rate"] != "" and _ppi["2021"]["ppi_rate"] == ""
          and "fewer than" in _ppi["2021"]["note"], _ppi)
    check("ppi: five judged papers with the item give no narrow-interval note",
          "too narrow" not in _ppi["all"]["note"], _ppi["all"])
    _write(_d / "r2.csv", [dict(paper_id=f"P{i}", a="1" if i in (0, 12) else "0")
                           for i in range(0, 60, 4)], ["paper_id", "a"])
    make_map(_d / "t.csv", _d / "o3", reference_path=_d / "r2.csv", ppi=True, items_path=None)
    _ppi3 = {r["group"]: r for r in csv.DictReader(open(_d / "o3" / "rates_ppi.csv",
                                                        encoding="utf-8-sig"))}
    check("ppi: fewer than five judged papers with the item are noted",
          "too narrow" in _ppi3["all"]["note"], _ppi3["all"])
    check("ppi: a judged sample with no disagreement is noted (variance floor); with some, not",
          "variance floor 1/n^2" in _ppi["all"]["note"]
          and "variance floor" not in _ppi3["all"]["note"], (_ppi["all"], _ppi3["all"]))
    check("dsl: one row per paper with reference, prediction and sample_prob",
          len(_dsl) == 60 and _dsl[0]["labelled"] == "1" and _dsl[0]["a"] == "1"
          and _dsl[1]["labelled"] == "0" and _dsl[1]["a"] == "" and _dsl[1]["a_pred"] == "0"
          and float(_dsl[0]["sample_prob"]) == 0.25 and _dsl[0]["year"] == "2020", _dsl[:2])
    # --strata year: PPI per year, weighted by each year's share
    _write(_d / "r3.csv", [dict(paper_id=f"P{i}", a="1" if i % 3 == 0 else "0")
                           for i in range(0, 60, 3)], ["paper_id", "a"])
    make_map(_d / "t.csv", _d / "o4", papers_path=_d / "p.csv", reference_path=_d / "r3.csv",
             ppi=True, dsl=True, items_path=None, strata_column="year")
    _ppi4 = {r["group"]: r for r in csv.DictReader(open(_d / "o4" / "rates_ppi.csv",
                                                        encoding="utf-8-sig"))}
    _dsl4 = list(csv.DictReader(open(_d / "o4" / "dsl_input.csv", encoding="utf-8-sig")))
    check("ppi --strata: two strata, rate given, note says so",
          _ppi4["all"]["strata"] == "2" and _ppi4["all"]["ppi_rate"] != ""
          and "2 strata" in _ppi4["all"]["note"] and _ppi4["all"]["lambda"] == "", _ppi4["all"])
    check("dsl --strata: sample_prob of each year",
          {d["year"]: d["sample_prob"] for d in _dsl4} == {"2020": "0.333333", "2021": "0.333333"}
          or {d["year"]: round(float(d["sample_prob"]), 6) for d in _dsl4}
          == {"2020": 0.333333, "2021": 0.333333}, _dsl4[:2])
    try:
        make_map(_d / "t.csv", _d / "o5", papers_path=_d / "p.csv", items_path=None,
                 strata_column="year")
        check("--strata without --ppi or --dsl refused", False)
    except MethodTraceError as _e:
        check("--strata without --ppi or --dsl refused", "--strata" in str(_e), str(_e))
    for _kw, _want in ((dict(sample_prob=0.5, sample_prob_column="year"), "not both"),
                       (dict(sample_prob_column="year"), "no number above 0")):
        try:
            make_map(_d / "t.csv", _d / "o3", papers_path=_d / "p.csv", reference_path=_d / "r.csv",
                     dsl=True, items_path=None, **_kw)
            check(f"dsl: refused ({_want})", False)
        except MethodTraceError as _e:
            check(f"dsl: refused ({_want})", _want in str(_e), str(_e))
    # --dsl with --strata and --sample-prob: both set sample_prob, refused;
    # --sample-prob-column is checked on the papers read only (review 15)
    try:
        make_map(_d / "t.csv", _d / "o6", papers_path=_d / "p.csv", reference_path=_d / "r.csv",
                 dsl=True, items_path=None, strata_column="year", sample_prob=0.5)
        check("dsl: --strata with --sample-prob refused", False)
    except MethodTraceError as _e:
        check("dsl: --strata with --sample-prob refused", "not both" in str(_e), str(_e))
    _write(_d / "t7.csv", [dict(paper_id=f"P{i}", a="" if i == 1 else str(i % 2))
                           for i in range(60)], ["paper_id", "a"])
    _write(_d / "p7.csv", [dict(paper_id=f"P{i}", prob="" if i == 1 else "0.25")
                           for i in range(60)], ["paper_id", "prob"])
    make_map(_d / "t7.csv", _d / "o7", papers_path=_d / "p7.csv", reference_path=_d / "r.csv",
             dsl=True, items_path=None, sample_prob_column="prob")
    _dsl7 = list(csv.DictReader(open(_d / "o7" / "dsl_input.csv", encoding="utf-8-sig")))
    check("dsl: an unread paper needs no sample probability (it is left out)",
          len(_dsl7) == 59 and "P1" not in {r["paper_id"] for r in _dsl7}, len(_dsl7))
    from paths import items_file  # noqa: E402
    try:
        items_file("items_nonexistent")
        check("a wrong --items name: a clear error", False)
    except MethodTraceError as _e:
        check("a wrong --items name: a clear error", "items_tte" in str(_e), str(_e))
    try:
        make_map(_d / "t.csv", _d / "o2", ppi=True, items_path=None)
        check("ppi: refused without --reference", False)
    except MethodTraceError as _e:
        check("ppi: refused without --reference", "--reference" in str(_e), str(_e))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
