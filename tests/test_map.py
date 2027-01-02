"""Test the map script (src/make_map.py) with a made-up paper x item table."""
import csv
import random
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from errors import MethodTraceError  # noqa: E402
from accuracy import (ACCURACY_COLUMNS, accuracy_of, corrected,  # noqa: E402
                      combined_interval, item_accuracy, not_corrected, wilson)
from make_map import cluster_note, cooccurrence, item_columns, make_map  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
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

# which items can be corrected: Se and Sp measured, and Se + Sp above 1
acc = lambda tp, fn, tn, fp: dict(TP=tp, FN=fn, TN=tn, FP=fp)  # noqa: E731
check("corrected: a middling item, few positives", not_corrected(acc(8, 4, 45, 5)) == "")
check("not corrected: no accuracy", "not in the accuracy file" in not_corrected(None))
check("not corrected: no positives", "not measured" in not_corrected(acc(0, 0, 50, 0)))
check("not corrected: Se + Sp = 1", "not above 1" in not_corrected(acc(5, 5, 20, 20)))
_ia = item_accuracy(["x", "y_strict"], {"x": acc(40, 1, 57, 2)}, {"y"})
check("item_accuracy: Se, Sp and PPV with Wilson intervals; empty without accuracy",
      _ia[0]["ppv"] == "0.9524" and _ia[0]["ref_negatives"] == 59
      and float(_ia[0]["se_ci_low"]) < float(_ia[0]["se"]) < float(_ia[0]["se_ci_high"])
      and close(float(_ia[0]["ppv_ci_low"]), wilson(40, 42)[0])
      and _ia[1]["se"] == _ia[1]["sp_ci_low"] == "" and _ia[1]["person_decides"] == "yes"
      and list(_ia[0]) == ACCURACY_COLUMNS, _ia)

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
good, weak = dict(TP=40, FN=1, TN=58, FP=1), dict(TP=0, FN=0, TN=80, FP=1)
rows = {(r["item_a"], r["item_b"]): r for r in cooc(tab, ["a", "b", "c"],
                                                    dict(a=good, b=good, c=weak), draws=300)}
check("pair of measured items corrected, with an interval",
      rows[("a", "b")]["corrected_share_both"] and rows[("a", "b")]["corrected_phi_ci_low"],
      rows[("a", "b")])
check("pair with an item whose Se was not measured: not corrected, the note says why",
      not rows[("a", "c")]["corrected_share_both"] and "c: Se or Sp not measured" in rows[("a", "c")]["note"],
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
        w.writerow(["other_braun_clarke", "all", 0, 3, 0, 97])
    rates, pairs = make_map(tmp / "table.csv", tmp / "out", tmp / "acc.csv", tmp / "papers.csv",
                            ["year", "other_braun_clarke"], id_column="pmcid", draws=500)
    by = {(r["column"], r["group_by"], r["group"]): r for r in rates}
    s3 = by[("stage_3", "all", "all")]
    check("unread paper left out", s3["papers"] == 60, s3)
    check("measured item gets a corrected rate and interval",
          s3["corrected_rate"] and s3["corrected_ci_low"], s3)
    bc = by[("other_braun_clarke", "all", "all")]
    check("item without positives in the evaluation: raw rate only, note says why",
          bc["raw_rate"] and not bc["corrected_rate"] and "not measured" in bc["note"], bc)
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
    check("person_decides item: corrected like the others, the note names it",
          s3["corrected_rate"] == by[("stage_3", "all", "all")]["corrected_rate"]
          and "person_decides" in s3["note"], s3)
    import make_map as mm
    ids = mm.person_items(ROOT / "tests" / "profiles" / "items_ts.yaml")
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
r_ref = {(r["group"]): r for r in _rates(tab2, ["stage_3"], g2, acc2, draws=300, known=ref2)}
check("rates: known papers counted and noted",
      r_ref["all"]["known_papers"] == 20 and "20 papers counted" in r_ref["all"]["note"],
      r_ref["all"])
# a judged paper the batch could not read is left out of the reference
# count too, so reference_papers never exceeds papers (review 15)
tab2u = [dict(r, stage_3="") if r["paper_id"] in ("p0", "p1") else r for r in tab2]
r_unread = {(r["group"]): r for r in _rates(tab2u, ["stage_3"], g2, acc2, draws=300,
                                             known=ref2)}
check("rates: unread papers not counted by their known value",
      r_unread["all"]["papers"] == 198 and r_unread["all"]["known_papers"] == 18,
      r_unread["all"])
r_plain = {(r["group"]): r for r in _rates(tab2, ["stage_3"], g2, acc2, draws=300)}
check("rates: without known papers the plain corrected rate",
      r_plain["all"]["corrected_rate"] == fmt(corrected(0.6, 40 / 42, 57 / 58))
      and r_plain["all"]["known_papers"] == "", r_plain["all"])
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
noted = cooc(tab, ["a", "b"], dict(a=good, b=good), draws=50, known={"p1": {}})[0]
check("co-occurrence notes that known values are not used",
      "papers in --known are corrected like the others" in noted["note"], noted["note"])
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
undefined = dict(pair, corrected_phi="", corrected_phi_ci_low="", corrected_phi_ci_high="")
tip = heatmap_svg(["a", "b"], [undefined], "t", corrected=True, measure="phi").split("<title>")[1]
check("corrected phi map: an undefined corrected phi says why",
      "Corrected phi not defined" in tip and "all or no papers" not in tip, tip[:300])
svg = heatmap_svg(["a", "b"], [undefined], "t", corrected=True, measure="phi")
check("corrected phi map: the hatched legend covers both reasons",
      "not corrected or not defined" in svg)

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
check("phi legend: the hatched box follows the scale", xs[-1] - xs[-2] == 80, xs[-3:])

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
      _est["lam"] > 0.5 and 0.30 < _est["rate"] < 0.35
      and _est["var"] < _est["sample_var"]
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
# by hand: lam^2 x the variance of the tool's 21 values / 1, the variance
# of y - lam f in the judged papers / 20, and 2 / 20^2
_f1, _r1 = [f for _, f in _lab] + [1], [y - _one["lam"] * f for y, f in _lab]
check("ppi: one unjudged paper still adds the tool's variance",
      _one["lam"] > 0 and abs(_one["var"] - (_one["lam"] ** 2 * statistics.variance(_f1)
                                             + statistics.variance(_r1) / 20 + 2 / 20 ** 2)) < 1e-12, _one)
# 2 / n^2 is always added to the variance, so nothing seen in the judged
# sample is not taken as nothing there: no judged paper with the item,
# or no disagreement, still gives an interval with a width
import math as _m  # noqa: E402
from ppi import Z as _Z, ppi_counts  # noqa: E402
_none = ppi_mean([(0, 0)] * 23 + [(0, 1)] * 2, [0] * 900 + [1] * 30)
check("ppi: no judged paper with the item: rate 0, upper end z sqrt(2) / n",
      _none["rate"] == 0.0 and _none["ci_low"] == 0.0
      and abs(_none["ci_high"] - _Z * _m.sqrt(2) / 25) < 1e-9, _none)
# the judged papers alone: Wilson's interval, for 0 of 25 up to z^2 / (n +
# z^2) = 0.1332; gain = (0.1332 / 0.1109)^2
check("ppi: the sample alone has Wilson's interval, gain is the ratio of the widths squared",
      _none["sample_ci_low"] == 0.0
      and abs(_none["sample_ci_high"] - _Z ** 2 / (25 + _Z ** 2)) < 1e-9
      and abs(_none["gain"] - (_Z ** 2 / (25 + _Z ** 2) / (_Z * _m.sqrt(2) / 25)) ** 2) < 1e-9, _none)
_past = ppi_mean([(0, 1)] * 200 + [(1, 1)] * 10 + [(0, 0)] * 200, [0] * 100000)
# 12 judged papers, tool and person unrelated: nothing gained, and the
# small-sample term makes the PPI++ interval the wider one
with tempfile.TemporaryDirectory() as _d:
    _d = Path(_d)
    (_d / "t.csv").write_text("paper_id,a,b\n" + "".join(
        f"P{k},{k % 2},{int(k < 20)}\n" for k in range(200)))
    (_d / "ref.csv").write_text("paper_id,a,b\n" + "".join(
        f"P{k},{int(k % 4 < 2)},{int(k < 20)}\n" for k in range(40) if k < 12 or k >= 28))
    with contextlib.redirect_stderr(io.StringIO()):
        make_map(_d / "t.csv", _d / "out", items_path=None, reference_path=_d / "ref.csv")
    with open(_d / "out" / "rates_ppi.csv", encoding="utf-8-sig") as _f:
        _ra, _rb = csv.DictReader(_f)
    check("rates_ppi.csv: the note says when the judged papers alone do better",
          float(_ra["gain"]) < 1 and "gain below 1" in _ra["note"]
          and float(_rb["gain"]) > 1 and "gain below 1" not in _rb["note"], (_ra, _rb))
check("ppi: an interval without a width has no gain",
      _past["ci_low"] == _past["ci_high"] == 0.0 and _past["gain"] is None, _past)
_dis = [ppi_mean([(1, 1)] * 20 + [(1, 0)] * k + [(0, 0)] * (80 - k), [1] * 20000 + [0] * 80000)
        for k in range(4)]
_wide = [e["ci_high"] - e["ci_low"] for e in _dis]
check("ppi: the width grows with the disagreements, without a jump from 0 to 1",
      _wide[0] >= 2 * _Z * _m.sqrt(2) / 100 and _wide == sorted(_wide)
      and _wide[1] / _wide[0] < 1.3, _wide)
# the variance by hand: lam^2 var_U / N + var_L(y - lam f) / n + 2 / n^2
_u = [1] * 30 + [0] * 70
_r = [a - _est["lam"] * b for a, b in _lab]
_v = lambda xs: sum((x - sum(xs) / len(xs)) ** 2 for x in xs) / (len(xs) - 1)  # noqa: E731
check("ppi: the variance is the PPI++ variance plus 2 / n^2",
      abs(_est["var"] - (_est["lam"] ** 2 * _v(_u) / 100 + _v(_r) / 20 + 2 / 400)) < 1e-12, _est)
check("ppi: counts of the unjudged papers give the same result",
      ppi_counts(_lab, 30, 100) == _est)
_all = ppi_mean(_lab, [])
check("ppi: every paper judged gives the sample's own rate and interval",
      _all["rate"] == _all["sample_rate"] == 0.35
      and abs(_all["var"] - (0.35 * 0.65 / 19 + 2 / 400)) < 1e-12
      and abs(_all["ci_low"] - (0.35 - _Z * _m.sqrt(0.35 * 0.65 / 19 + 2 / 400))) < 1e-9, _all)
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
# stratum B's is 0.3. With one lam for both, A's is 0.1 - 0.3 lam, below
# 0, and B's stays 0.3: the mean of the two, not (0 + 0.3) / 2
from ppi import ppi_mean as _pm, ppi_stratified as _ps  # noqa: E402
_a = ([(1, 1)] + [(0, 1)] * 2 + [(0, 0)] * 7, [0] * 40)
_b = ([(1, 1)] * 3 + [(0, 0)] * 7, [1] * 12 + [0] * 28)
_ea, _eb, _es = _pm(*_a), _pm(*_b), _ps([_a, _b])
check("ppi strata: weighted before clipping",
      abs(_ea["raw_rate"] + 0.2) < 1e-9 and _ea["rate"] == 0.0
      and _es["lam"] > 1 / 3
      and abs(_es["rate"] - ((0.1 - 0.3 * _es["lam"]) + 0.3) / 2) < 1e-9
      and not _es["clamped"], (_ea["raw_rate"], _eb["raw_rate"], _es))
# a stratum with no paper read has weight 0: left out, not "too few judged"
_one = _ps([_b, ([], [])])
check("ppi strata: an empty stratum is left out (one left: the plain estimate)",
      _one is not None and _one["rate"] == _eb["rate"] and "strata" not in _one, _one)
# chi-square of 100 + 100 papers with 30 + d and 30 - d judged: 2 d^2 / 21, 9.5 for 10 and 13.7 for 12; p = 0.001 at 10.8
from ppi import uneven  # noqa: E402
check("judged papers spread as chance may give, or not", [uneven([(30 + d, 100), (30 - d, 100)]) for d in (0, 10, 12)] == [False, False, True])
# ... and of five groups of 100 with 20 judged, one with 20 + 4 d and the others 20 - d: 1.25 d^2, 11.25 for 3 and 20 for 4; at 18.5
check("... of five groups", [uneven([(20 + 4 * d, 100)] + [(20 - d, 100)] * 4) for d in (3, 4)] == [False, True])
# 50 judged of 1000: in a group of one paper 0.05 are expected, which is no base for a chi-square
check("... a judged paper in a group of one paper is no sign", [uneven(x) for x in ([(1, 1), (49, 999)], [(1, 1), (1, 1), (1, 1), (47, 997)])] == [False, False])
# 100 judged of 1000, and all 60 papers that are a group of their own among them, where 6 are expected
check("... groups too small alone are put together", uneven([(1, 1)] * 60 + [(40, 940)]))
# 20 judged of 200, so 50 papers make a group: 100; 45 and 45 and the 10 left. 9^2 / (100 x 0.1 x 0.9) is 9 for both
check("... from the largest on", uneven([(1, 10), (0, 45), (0, 45), (19, 100)]))
# 22 judged of 200: 80, 80 and 40, for which 4.4 are expected, go to 80 and 120: 6.8^2 / 7.832 + 6.8^2 / 11.748 = 9.8, where 80 and 80 alone give 11.8
check("... what is left goes to the last ones", not uneven([(1, 40)] * 4 + [(18, 40)]))
check("... one group, no judged paper, or all", [uneven(x) for x in ([(5, 10)], [(0, 10), (0, 20)], [(10, 10), (20, 20)], [], [(5, 10), (0, 0)])] == [False] * 5)
# the small-sample term does not grow with the number of strata: two
# equal strata of 50 judged papers get that of one sample of 100
_z = ([(0, 0)] * 50, [0] * 900)
check("ppi strata: small-sample term 2 / n^2 for n judged papers in all",
      abs(_ps([_z, _z])["ci_high"] - _Z * _m.sqrt(2) / 100) < 1e-9
      and abs(_ps([_z] * 10)["ci_high"] - _Z * _m.sqrt(2) / 500) < 1e-9, _ps([_z, _z]))
# one lam for all strata; a stratum with every paper judged has no say in
# it and keeps its own rate
_all = ([(1, 0)] * 6 + [(0, 0)] * 6, [])
_e3 = _ps([_b, _all])
check("ppi strata: a stratum judged in full does not change lam",
      abs(_e3["lam"] - _eb["lam"]) < 1e-12
      and abs(_e3["raw_rate"] - (50 * _eb["raw_rate"] + 12 * 0.5) / 62) < 1e-9, _e3)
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

# group differences with PPI++: the groups' variances add; the 95%
# interval holds the true difference also when the tool is worse in one
# group (which Rogan-Gladen with a shared Se / Sp would take for a change)
from ppi import Z as _Zd, ppi_difference  # noqa: E402
_d1, _d2 = ppi_mean(*_stratum(0.3, 40, 400, 0.05)), ppi_mean(*_stratum(0.5, 40, 400, 0.3))
_dd = ppi_difference(_d2, _d1)
check("ppi_difference: rate minus rate, variances added",
      abs(_dd[0] - (_d2["raw_rate"] - _d1["raw_rate"])) < 1e-12
      and abs((_dd[2] - _dd[1]) / 2 - _Zd * (_d1["var"] + _d2["var"]) ** 0.5) < 1e-12, _dd)
_held, _wide = 0, 0.0
for _ in range(400):
    _lo, _hi = ppi_difference(ppi_mean(*_stratum(0.4, 40, 300, 0.3)),
                              ppi_mean(*_stratum(0.4, 40, 300, 0.02)))[1:]
    _held += _lo <= 0 <= _hi
    _wide += (_hi - _lo) / 400
check("ppi_difference: no false change when the tool is worse in one group",
      _held / 400 > 0.93, _held / 400)
# one group: var(y) = 0.24, less cov(y, f) ** 2 / var(f) x 300 / 340 that the tool explains, over 40 judged papers:
# 0.00518 with errors in 30%, 0.00114 with 2%; and 2 / 40 ** 2 in each group (docs/statistics.md, the small-sample term).
# The interval is 2 x 1.96 x the root of their sum wide: 0.368
check("... and the interval is as wide as that takes, no wider", 0.95 * 0.368 < _wide < 1.05 * 0.368, _wide)

# PPI++ co-occurrence: the share of both is ppi_mean of the product; the
# intervals hold the true values although the tool's errors on the two
# items come together (the pair correction with Se / Sp assumes they do
# not); the measures of a condition or item with rate 0 are not defined
from ppi import _pair_means, ppi_pair  # noqa: E402


def _pairs(n, big_n, both, a_only, b_only):
    lab, unl = [], []
    for k in range(n + big_n):
        u = _rng.random()
        y = ((1, 1) if u < both else (1, 0) if u < both + a_only
             else (0, 1) if u < both + a_only + b_only else (0, 0))
        shared = _rng.random() < 0.08
        f = tuple(v ^ int(shared or _rng.random() < 0.04) for v in y)
        if k < n:
            lab.append(y + f)
        else:
            unl.append(f)
    return lab, unl


_l, _u = _pairs(60, 400, 0.2, 0.2, 0.2)
_pp = ppi_pair([(_l, _u)])
_pm1 = ppi_mean([(a * b, c * d) for a, b, c, d in _l], [c * d for c, d in _u])
check("ppi_pair: share of both = ppi_mean of the product",
      all(abs(_pp["share_both" + e] - _pm1[k]) < 1e-9
          for e, k in (("", "rate"), ("_ci_low", "ci_low"), ("_ci_high", "ci_high"))),
      (_pp, _pm1))
_true = dict(share_both=0.2, b_given_a=0.5, a_given_b=0.5, phi=(0.2 - 0.16) / 0.24)
_in, _width = dict.fromkeys(_true, 0), dict.fromkeys(_true, 0.0)
for _ in range(300):
    _e = ppi_pair([_pairs(60, 300, 0.2, 0.2, 0.2)])
    for _k, _v in _true.items():
        _in[_k] += _e[_k + "_ci_low"] <= _v <= _e[_k + "_ci_high"]
        _width[_k] += (_e[_k + "_ci_high"] - _e[_k + "_ci_low"]) / 300
check("ppi_pair: intervals hold the true values with errors shared by the items",
      min(_in.values()) / 300 > 0.92, _in)
# without the tool: 2 x 1.96 x the root of 0.16 / 60 + 2 / 60 ** 2, of that over the 0.4 with the condition, and about 2 x 1.96 / 60 ** 0.5 for phi
_alone = dict(share_both=0.223, b_given_a=0.463, a_given_b=0.463, phi=0.506)
check("... and narrower than those of the judged papers alone", all(0 < _width[k] < _alone[k] for k in _true), _width)
_no_a = ppi_pair([([(0, 1, 0, 1), (0, 0, 0, 0)] * 10, [(0, 1)] * 30)])
check("ppi_pair: an item nobody reports: no share given it, no phi",
      _no_a["b_given_a"] is None and _no_a["phi"] is None and _no_a["phi_ci_low"] is None
      and _no_a["a_given_b"] == 0 and _no_a["share_both_ci_high"] > 0, _no_a)
# phi near 1: two items always reported together, or in all but one paper,
# must not get the interval -1 to 1. Fieller's ends r solve h^2 = z^2 var(h)
# for h = both - a b - r sqrt(a (1 - a) b (1 - b)); here with h's slopes
# taken numerically
_same_item = ppi_pair([([(1, 1, 1, 1)] * 30 + [(0, 0, 0, 0)] * 70, [(1, 1)] * 600 + [(0, 0)] * 1400)])
_but_one = [([(1, 1, 1, 1)] * 29 + [(1, 0, 1, 0)] + [(0, 0, 0, 0)] * 70,
             [(1, 1)] * 580 + [(1, 0)] * 20 + [(0, 0)] * 1400)]
_near = ppi_pair(_but_one)
check("ppi_pair: phi of 1 and just below: a narrow interval that holds 1",
      abs(_same_item["phi"] - 1) < 1e-12 and 0.85 < _same_item["phi_ci_low"] < 1
      and _same_item["phi_ci_high"] == 1
      and 0.85 < _near["phi_ci_low"] < _near["phi"] < 0.98 and _near["phi_ci_high"] == 1,
      (_same_item, _near))
_opposite = ppi_pair([([(1, 0, 1, 0)] * 50 + [(0, 1, 0, 1)] * 50, [(1, 0), (0, 1)] * 1000)])
check("ppi_pair: phi of -1", abs(_opposite["phi"] + 1) < 1e-12 and _opposite["phi_ci_low"] == -1
      and -1 < _opposite["phi_ci_high"] < -0.85, _opposite)
_est3, _cov3 = _pair_means([(_l, _u)])


def _h(x, r):
    return x[2] - x[0] * x[1] - r * (x[0] * (1 - x[0]) * x[1] * (1 - x[1])) ** 0.5


_off = []
for _end in (_pp["phi_ci_low"], _pp["phi_ci_high"]):
    _g = [(_h([v + 1e-6 * (i == j) for i, v in enumerate(_est3)], _end)
           - _h([v - 1e-6 * (i == j) for i, v in enumerate(_est3)], _end)) / 2e-6 for j in range(3)]
    _vh = sum(_g[j] * _g[k] * _cov3[j][k] for j in range(3) for k in range(3))
    _off.append(abs(_h(_est3, _end) ** 2 / (_Zd ** 2 * _vh) - 1))
check("ppi_pair: the ends of phi are Fieller's", -1 < _pp["phi_ci_low"] < _pp["phi_ci_high"] < 1
      and max(_off) < 1e-6, (_off, _pp))
_in, _wide = 0, 0.0
for _ in range(300):
    _e = ppi_pair([_pairs(60, 300, 0.4, 0.01, 0.0)])
    if _e["phi"] is not None:
        _in += (_e["phi_ci_low"] <= (0.4 - 0.41 * 0.4) / (0.41 * 0.59 * 0.4 * 0.6) ** 0.5
                <= _e["phi_ci_high"])
        _wide += (_e["phi_ci_high"] - _e["phi_ci_low"]) / 300
check("ppi_pair: phi of 0.98: held by intervals that say something",
      _in / 300 > 0.93 and _wide < 0.8, (_in, _wide))
check("ppi_pair: every paper judged gives the sample's own share",
      abs(ppi_pair([(_l, [])])["share_both"] - sum(x[0] * x[1] for x in _l) / 60) < 1e-9)
_two = [(_l, _u), (_l[:20], _u[:50])]
check("ppi_pair: with strata, share of both = ppi_stratified of the product",
      abs(ppi_pair(_two)["share_both"]
          - ppi_stratified([([(x[0] * x[1], x[2] * x[3]) for x in lab],
                             [x[0] * x[1] for x in unl]) for lab, unl in _two])["rate"]) < 1e-9)
# the shares of the strata are estimates too: another sample of 1900 papers would not have half of
# them in each. Nobody has the item in one stratum and all have it in the other, 50 judged in each,
# so nothing else varies: 2 / 100^2 and 0.5 x 0.5^2 + 0.5 x 0.5^2 over 1900
from ppi import ppi_cluster  # noqa: E402
_none, _every = ([(0, 0)] * 50, [0] * 900), ([(1, 1)] * 50, [1] * 900)
_far = ppi_stratified([_none, _every])
check("ppi strata: the variance has a part for the strata's shares of the papers",
      close(_far["rate"], 0.5, 1e-12) and close(_far["var"], 2 / 100 ** 2 + 0.25 / 1900, 1e-12), _far)
check("... as ppi_cluster has it, with a cluster for each paper", close(
    _far["var"] - 2 / 100 ** 2, (lambda e: (e["var"] - e["small"]) * 1899 / 1900)(ppi_cluster(
        [([(y, f, (s, "judged", k)) for k, (y, f) in enumerate(lab)], [(f, (s, k)) for k, f in enumerate(unl)])
         for s, (lab, unl) in enumerate([_none, _every])])), 1e-12))
# 10 judged of 30 papers, 6 with the item, and 10 of 80, 3 with it
_mix = ppi_stratified([([(1, 1)] * 6 + [(0, 0)] * 4, [1] * 5 + [0] * 15), ([(1, 1)] * 3 + [(0, 0)] * 7, [1] * 30 + [0] * 40)])
_w1, _w2, _own = 30 / 110, 80 / 110, (30 * 0.6 + 80 * 0.3) / 110
_own_var = (_w1 ** 2 * (0.24 / 9) + _w2 ** 2 * (0.21 / 9) + 2 * (_w1 ** 3 + _w2 ** 3) / 100
            + (_w1 * (0.6 - _own) ** 2 + _w2 * (0.3 - _own) ** 2) / 110)
check("... also in the interval of the judged papers alone, from their own rates",
      close(_mix["sample_rate"], _own, 1e-9) and close(_mix["sample_ci_high"], _own + _Z * _own_var ** 0.5, 1e-9),
      (_mix, _own, _own_var))
# three strata: both items, only a, neither. An end R of the interval of "b given a" solves (both -
# R a)^2 = z^2 var, where both - R a is 1 - R, -R and 0 in the strata, (1 - 2 R) / 3 in all
_three = ppi_pair([([(a, b, 0, 0)] * 50, [(0, 0)] * 450) for a, b in ((1, 1), (1, 0), (0, 0))])


def _on_end(end):
    """0 for an end of that interval: 3 x 500 papers, 150 judged."""
    middle = (1 - 2 * end) / 3
    shares = ((1 - end - middle) ** 2 + (-end - middle) ** 2 + middle ** 2) / 3 / 1500
    return middle ** 2 - _Z ** 2 * (shares + 2 * (1 - end + end ** 2) / 150 ** 2)


check("ppi_pair: the part for the strata's shares, also between two rates",
      close(_three["b_given_a"], 0.5, 1e-9) and _three["b_given_a_ci_low"] < 0.49 and _three["b_given_a_ci_high"] > 0.51
      and close(_on_end(_three["b_given_a_ci_low"]), 0, 1e-9) and close(_on_end(_three["b_given_a_ci_high"]), 0, 1e-9),
      _three)
check("ppi_pair: one unjudged paper, and strata with few judged papers",
      ppi_pair([(_l, _u[:1])])["phi"] is not None
      and ppi_pair([(_l, _u), (_l[:5], _u)]) is None)


def _two_groups(folder):
    """differences_ppi.csv of a table with 20 judged papers per year."""
    _write(folder / "r2.csv", [dict(paper_id=f"P{i}", a="1" if i % 3 == 0 or i == 1 else "0")
                               for i in range(40)], ["paper_id", "a"])
    make_map(folder / "t.csv", folder / "od", papers_path=folder / "p.csv", by=["year"],
             reference_path=folder / "r2.csv", items_path=None)
    with open(folder / "od" / "differences_ppi.csv", encoding="utf-8-sig") as f:
        (row,) = csv.DictReader(f)
    return (row["group"] == "2021" and row["compared_with"] == "2020"
            and abs(float(row["difference"]) - float(row["rate"])
                    + float(row["rate_compared_with"])) < 2e-4
            and float(row["ci_low"]) < float(row["difference"]) < float(row["ci_high"]))


with tempfile.TemporaryDirectory() as _d:
    _d = Path(_d)
    _rows = [dict(paper_id=f"P{i}", a="1" if i % 3 == 0 else "0") for i in range(60)]
    _write(_d / "t.csv", _rows, ["paper_id", "a"])
    _write(_d / "r.csv", [dict(paper_id=f"P{i}", a="1" if i % 3 == 0 else "0")
                          for i in range(0, 60, 4)], ["paper_id", "a"])
    _write(_d / "p.csv", [dict(paper_id=f"P{i}", year=str(2020 + i % 2)) for i in range(60)],
           ["paper_id", "year"])
    make_map(_d / "t.csv", _d / "o", papers_path=_d / "p.csv", by=["year"],
             reference_path=_d / "r.csv", dsl=True, items_path=None)
    _ppi = {r["group"]: r for r in csv.DictReader(open(_d / "o" / "rates_ppi.csv",
                                                       encoding="utf-8-sig"))}
    _dsl = list(csv.DictReader(open(_d / "o" / "dsl_input.csv", encoding="utf-8-sig")))
    check("ppi: rates_ppi.csv for all papers; a group with few judged papers has none",
          _ppi["all"]["judged"] == "15" and _ppi["all"]["tool_only"] == "45"
          and _ppi["all"]["ppi_rate"] != "" and _ppi["2021"]["ppi_rate"] == ""
          and "fewer than" in _ppi["2021"]["note"], _ppi)
    _dif = list(csv.DictReader(open(_d / "o" / "differences_ppi.csv", encoding="utf-8-sig")))
    check("ppi differences: a group with few judged papers has none, the note names it",
          len(_dif) == 1 and _dif[0]["difference"] == "" and "group 2021: fewer than"
          in _dif[0]["note"] and not (_d / "o" / "differences.csv").exists(), _dif)
    check("ppi differences: written with two judged groups, rate minus the first group's",
          _two_groups(_d), "")
    try:
        make_map(_d / "t.csv", _d / "ok", known_path=_d / "r.csv", items_path=None)
        check("--known without --accuracy refused", False)
    except MethodTraceError as _e:
        check("--known without --accuracy refused", "--accuracy" in str(_e), str(_e))
    (_d / "none.csv").write_text("paper_id,a\n", encoding="utf-8")
    try:
        make_map(_d / "t.csv", _d / "ok", reference_path=_d / "none.csv", items_path=None)
        check("--reference without papers refused", False)
    except MethodTraceError as _e:
        check("--reference without papers refused", "no papers" in str(_e), str(_e))
    _write(_d / "t2.csv", [dict(paper_id=f"P{i}", a=str(int(i % 3 == 0)), b=str(int(i % 2 == 0)))
                           for i in range(60)], ["paper_id", "a", "b"])
    _write(_d / "rb.csv", [dict(paper_id=f"P{i}", a=str(int(i % 3 == 0)),
                                b="" if i == 0 else str(int(i % 2 == 0)))
                           for i in range(30)], ["paper_id", "a", "b"])
    make_map(_d / "t2.csv", _d / "oc", papers_path=_d / "p.csv", cooccurrence_by=["year"],
             reference_path=_d / "rb.csv", items_path=None)
    with open(_d / "oc" / "cooccurrence_ppi.csv", encoding="utf-8-sig") as _f:
        (_c,) = csv.DictReader(_f)
    with open(_d / "oc" / "cooccurrence_by_ppi.csv", encoding="utf-8-sig") as _f:
        _cb = list(csv.DictReader(_f))
    check("cooccurrence_ppi.csv: a paper needs both reference values to be judged",
          _c["judged"] == "29" and _c["tool_only"] == "31" and _c["phi_ci_low"] != "", _c)
    check("cooccurrence_by_ppi.csv: one row per group; heat maps written",
          [r["group"] for r in _cb] == ["2020", "2021"]
          and "Corrected: both in" in (_d / "oc" / "cooccurrence_ppi.svg").read_text("utf-8")
          and (_d / "oc" / "cooccurrence_phi_ppi.svg").exists(), _cb)
    check("ppi: no disagreement in the judged sample still gives a width",
          float(_ppi["all"]["ppi_ci_high"]) - float(_ppi["all"]["ppi_ci_low"])
          > 2 * _Z * _m.sqrt(2) / 15, _ppi["all"])
    check("dsl: one row per paper with reference, prediction and sample_prob",
          len(_dsl) == 60 and _dsl[0]["labelled"] == "1" and _dsl[0]["a"] == "1"
          and _dsl[1]["labelled"] == "0" and _dsl[1]["a"] == "" and _dsl[1]["a_pred"] == "0"
          and float(_dsl[0]["sample_prob"]) == 0.25 and _dsl[0]["year"] == "2020", _dsl[:2])
    # --strata year: PPI per year, weighted by each year's share
    _write(_d / "r3.csv", [dict(paper_id=f"P{i}", a="1" if i % 3 == 0 else "0")
                           for i in range(0, 60, 3)], ["paper_id", "a"])
    make_map(_d / "t.csv", _d / "o4", papers_path=_d / "p.csv", reference_path=_d / "r3.csv",
             dsl=True, items_path=None, strata_column="year")
    _ppi4 = {r["group"]: r for r in csv.DictReader(open(_d / "o4" / "rates_ppi.csv",
                                                        encoding="utf-8-sig"))}
    _dsl4 = list(csv.DictReader(open(_d / "o4" / "dsl_input.csv", encoding="utf-8-sig")))
    _write(_d / "r4.csv", [dict(paper_id=f"P{i}", a="0") for i in range(0, 60, 2)], ["paper_id", "a"])   # one of the two years in full
    _said = []
    for _more in (dict(by=["year"]), dict(by=["year"], strata_column="year"), {}):
        _err = io.StringIO()
        with contextlib.redirect_stderr(_err):
            try:
                make_map(_d / "t.csv", _d / "o5", papers_path=_d / "p.csv", reference_path=_d / "r4.csv", items_path=None, **_more)
            except MethodTraceError as _e:
                _err.write(str(_e))
        _said.append("give --strata year" in _err.getvalue())
    check("ppi: judged papers drawn by year without --strata year are said to be", _said == [True, False, False], _said)
    # 27 of the 30 papers of 2020 could not be read: 1 of the 3 others and 14 of 30 are judged as chance may give; 1 of 30 and 14 of 30 are not
    _said = []
    for _read in (3, 30):
        _write(_d / "t6.csv", [dict(paper_id=f"R{i}", a="" if _read <= i < 30 else i % 2) for i in range(60)], ["paper_id", "a"])
        _write(_d / "p6.csv", [dict(paper_id=f"R{i}", year=2020 + i // 30) for i in range(60)], ["paper_id", "year"])
        _write(_d / "r6.csv", [dict(paper_id=f"R{i}", a=i % 2) for i in [0, *range(30, 44)]], ["paper_id", "a"])
        _err = io.StringIO()
        with contextlib.redirect_stderr(_err):
            make_map(_d / "t6.csv", _d / "o6", papers_path=_d / "p6.csv", reference_path=_d / "r6.csv", items_path=None, by=["year"])
        _said.append("the judged papers are not spread" in _err.getvalue())
    check("... papers that the tool could not read are not counted for it", _said == [False, True], _said)
    check("ppi --strata: two strata, rate given, note says so",
          _ppi4["all"]["strata"] == "2" and _ppi4["all"]["ppi_rate"] != ""
          and "2 strata" in _ppi4["all"]["note"] and _ppi4["all"]["lambda"] != "", _ppi4["all"])
    check("dsl --strata: sample_prob of each year",
          {(d["year"], round(float(d["sample_prob"]), 6)) for d in _dsl4}
          == {("2020", 0.333333), ("2021", 0.333333)}, _dsl4[:2])
    try:
        make_map(_d / "t.csv", _d / "o5", papers_path=_d / "p.csv", items_path=None,
                 strata_column="year")
        check("--strata without --reference refused", False)
    except MethodTraceError as _e:
        check("--strata without --reference refused", "--strata" in str(_e), str(_e))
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
        check("a wrong --items name: a clear error", "items_transparency" in str(_e), str(_e))
    try:
        make_map(_d / "t.csv", _d / "o2", dsl=True, items_path=None)
        check("dsl: refused without --reference", False)
    except MethodTraceError as _e:
        check("dsl: refused without --reference", "--reference" in str(_e), str(_e))

# a row of --papers with fewer cells than the header (it raised TypeError)
with tempfile.TemporaryDirectory() as _d:
    _d = Path(_d)
    (_d / "t.csv").write_text("paper_id,x\n" + "".join(f"p{k},{k % 2}\n" for k in range(6)))
    (_d / "p.csv").write_text("paper_id,journal,year\n"
                              + "".join(f"p{k},J,2020\n" for k in range(5)) + "p5,J\n")
    make_map(_d / "t.csv", _d / "out", papers_path=_d / "p.csv", by=["year"], items_path=None)
    _text = "".join(f.read_text(encoding="utf-8-sig") for f in (_d / "out").glob("*.csv"))
    check("--by with a short row in the papers file: (empty)", "(empty)" in _text, _text[:300])

# why a PPI rate is missing: the strata with a paper read are counted
_one10, _one3 = [(1, 1)] * 10, [(1, 1)] * 3
check("too_few: strata without a paper read are not counted",
      [_mm.too_few(x, "judged papers") for x in (
          [(_one3, [1]), ([], [])], [(_one3, [1]), (_one10, [1]), ([], [0]), ([], [])])]
      == ["fewer than 10 judged papers", "2 of 3 strata with fewer than 10 judged papers"])
with tempfile.TemporaryDirectory() as _d:
    _d = Path(_d)
    _ids = [f"p{k}" for k in range(60)]
    (_d / "t.csv").write_text("paper_id,x\n" + "".join(
        f"{p},{k % 3 % 2}\n" for k, p in enumerate(_ids)))
    (_d / "y.csv").write_text("paper_id,year\n" + "".join(
        f"{p},{2020 + k % 2}\n" for k, p in enumerate(_ids)))
    (_d / "ref.csv").write_text("paper_id,x\n" + "".join(f"p{k},{k % 3 % 2}\n"
                                                         for k in range(24) if k % 2 == 0 or k < 9))
    _err = io.StringIO()
    with contextlib.redirect_stderr(_err):
        make_map(_d / "t.csv", _d / "out", reference_path=_d / "ref.csv", items_path=None,
                 papers_path=_d / "y.csv", strata_column="year")
    _row = next(csv.DictReader(open(_d / "out" / "rates_ppi.csv", encoding="utf-8-sig")))
    check("map --reference --strata: empty rates are counted and the note says why",
          "1 of 1 rates left empty" in _err.getvalue()
          and "1 of 2 strata with fewer than 10 judged papers" in _row["note"],
          (_err.getvalue(), _row["note"]))
    check("map without --accuracy writes no item_accuracy.csv",
          not (_d / "out" / "item_accuracy.csv").exists())

# Cluster-Robust PPI++ (ppi_cluster); expected values worked out by hand
# from equations 6, 7, 9 and 12 of Broska and Howes (2026), with our G /
# (G - 1), t quantile and small-sample term, 2 / (n x effective number of
# judged journals)
import ppi  # noqa: E402

check("t quantile: the table's values for 9, 20 and 49 degrees of freedom",
      close(ppi._t_quantile(9), 2.2622) and close(ppi._t_quantile(20), 2.0860)
      and close(ppi._t_quantile(49), 2.0096))
# 20 judged papers in 10 journals of 2, the two alike: each journal's sum is
# 2 x 0.5 / 20 = 0.05, the variance 10 / 9 x 10 x 0.0025 + 2 / (20 x 10) =
# 0.037778, the half-width 2.2622 x 0.194365 = 0.4397
_alike = [(k % 2, k % 2, k) for k in range(10) for _ in (0, 1)]
_est = ppi.ppi_cluster([(_alike, [])])
check("ppi_cluster: papers of a journal alike: the journals count",
      _est["rate"] == 0.5 and close(_est["var"], 0.037778, 1e-6)
      and close(_est["ci_low"], 0.0603) and close(_est["ci_high"], 0.9397)
      and _est["clusters"] == 10 and close(_est["effective"], 10), _est)
# the two papers of each journal opposite: the sums are 0, only 2 / (20 x
# 10) left
_est = ppi.ppi_cluster([([(k, k, c) for c in range(10) for k in (0, 1)], [])])
check("ppi_cluster: papers of a journal opposite: they cancel",
      close(_est["var"], 0.01, 1e-9), _est["var"])
# 70 judged papers, 21 of them from one journal and 49 from 49 others: 4900 /
# (441 + 49) = 10 effective journals
_uneven = [(0, 0, max(0, k - 20)) for k in range(70)]
_est = ppi.ppi_cluster([(_uneven, [(0, 100 + k) for k in range(500)])])
check("ppi_cluster: nobody has the item: the width is that of the judged journals",
      close(_est["effective"], 10) and close(_est["var"], 2 / (70 * 10), 1e-9)
      and close(_est["ci_high"], 2.2622 * (2 / 700) ** 0.5), _est)
# in each stratum the tool gives the same score to all papers: nothing to
# correct with (the sum of 23 times 0.3, divided by 23, is not 0.3 in
# floating point)
_est = ppi.ppi_cluster([([(k % 2, s, (s, k)) for k in range(23)], [(s, (s, 100 + k)) for k in range(71)])
                        for s in (0.3, 0.9)])
check("ppi_cluster: scores that do not differ within the strata: lambda 0", _est["lam"] == 0.0, _est["lam"])
# two strata of half the papers each, 10 and 30 judged, all in journals of
# 2: the papers' weights 0.05 and 1 / 60 make 1 / (0.25 / 10 + 0.25 / 30) =
# 30 effective papers, the journals' 0.1 and 1 / 30 make 15: twice the term
# of ppi_stratified, 2 x (0.125 / 100 + 0.125 / 900)
_est = ppi.ppi_cluster([([(0, 0, k // 2) for k in range(10)], [(0, 100 + k) for k in range(90)]),
                        ([(0, 0, 50 + k // 2) for k in range(30)], [(0, 300 + k) for k in range(70)])])
check("ppi_cluster: strata: the term of ppi_stratified x papers per judged journal",
      close(_est["effective"], 15) and close(_est["var"], 2 * 2 * (0.125 / 100 + 0.125 / 900), 1e-9),
      _est)
# one judged and one other paper per journal, alike, the tool always right:
# the other paper says nothing new, so lam is 0 (PPI++ takes 0.5), and
# the variance is 20 / 19 x (5 x 0.75^2 + 15 x 0.25^2) / 400 + 2 / 400
_lab, _unl = [(int(c < 5), int(c < 5), c) for c in range(20)], [(int(c < 5), c) for c in range(20)]
_est = ppi.ppi_cluster([(_lab, _unl)])
check("ppi_cluster: lam is that of the journals, not of the papers",
      _est["lam"] == 0 and _est["rate"] == 0.25 and close(_est["var"], 0.0148684, 1e-6)
      and close(ppi_mean([x[:2] for x in _lab], [f for f, _ in _unl])["lam"], 0.5, 0.03),
      (_est["lam"], _est["var"]))
# the same papers, each a journal of its own: lam 0.5; the sums are 0.375 /
# 20 or 0.125 / 20 in both halves
_est = ppi.ppi_cluster([([(y, f, c) for y, f, c in _lab], [(f, c + 20) for f, c in _unl])])
check("ppi_cluster: every paper its own journal: the PPI++ estimate",
      close(_est["lam"], 0.5, 1e-9) and close(_est["rate"], 0.25, 1e-9)
      and close(_est["var"], 40 / 39 * 2 * (5 * 0.375 ** 2 + 15 * 0.125 ** 2) / 400 + 0.005, 1e-9),
      (_est["lam"], _est["var"]))
# the correction: the tool misses half; 40 other papers with a rate of 0.3
# by the tool, 0.25 in the judged ones where 0.5 is true
_est = ppi.ppi_cluster([([(int(c < 10), int(c < 5), c) for c in range(20)],
                         [(int(c < 12), 100 + c) for c in range(40)])])
check("ppi_cluster: the rate is the PPI++ estimate for its lam",
      0 < _est["lam"] < 1 and close(_est["rate"], 0.5 + _est["lam"] * 0.05, 1e-9)
      and (_est["n"], _est["N"], _est["clusters"]) == (20, 40, 60), _est)
# equations 6, 7, 9 and 12 for it: the mean of the tool is 17 / 60; the 20
# judged papers are 5 (1, 1), 5 (1, 0) and 10 (0, 0), the others 12 and 28.
# For lam, the rate is that of the judged papers alone, 0.5
_m = 17 / 60
_ez = (5 * 0.5 * (1 - _m) - 5 * 0.5 * _m + 10 * 0.5 * _m) / 400
_zz = (5 * (1 - _m) ** 2 + 15 * _m ** 2) / 400 + (12 * (1 - _m) ** 2 + 28 * _m ** 2) / 1600
_lam = _ez / _zz
_r = 0.5 + _lam * 0.05
_ss = ((5 * (1 - _r - _lam * (1 - _m)) ** 2 + 5 * (1 - _r + _lam * _m) ** 2
        + 10 * (-_r + _lam * _m) ** 2) / 400
       + _lam ** 2 * (12 * (1 - _m) ** 2 + 28 * _m ** 2) / 1600)
check("ppi_cluster: lam and variance by the paper's equations",
      close(_est["lam"], _lam, 1e-9) and close(_est["var"], 60 / 59 * _ss + 0.005, 1e-9),
      (_est["lam"], _lam, _est["var"]))
# a tool that is not related to the item, and finds 0.1 in the judged and 0.9 in the other papers, each of its own journal: lam is near 0, as for
# ppi_mean. (With the rate at lam = 1, each judged paper's e has -0.8 in it, and its z -0.7, so lam would be high.)
_lab = [(int(c % 20 in (0, 1, 2, 3, 4, 5, 6, 7)), int(c % 20 in (0, 19)), c) for c in range(40)]
_unl = [(int(c % 10 > 0), 100 + c) for c in range(400)]
_est, _plain = ppi.ppi_cluster([(_lab, _unl)]), ppi_mean([x[:2] for x in _lab], [f for f, _ in _unl])
check("ppi_cluster: a tool that finds more in the papers not judged does not raise lam by itself",
      close(_est["lam"], _plain["lam"], 0.05) and close(_est["raw_rate"], _plain["raw_rate"], 0.04), (_est["lam"], _plain["lam"], _est["raw_rate"], _plain["raw_rate"]))
_est = ppi.ppi_cluster([([(k % 2, 1 - k % 2, k) for k in range(20)],
                         [(k % 2, 50 + k) for k in range(20)])])
check("ppi_cluster: a tool that is wrong more often than right gets no weight", _est["lam"] == 0)
# a rate past 1 is kept at 1: judged 18 of 20 (the tool 17), all others found.
# The two papers without the item are of one journal: its sums are -1.8 and
# -1.986, those of the paper that the tool missed 0.1 and -0.993, of the other
# 17 0.1 and 0.007; lam is 3.487 / 4.930 = 0.707, the rate 0.9 + 0.15 lam = 1.006
_est = ppi.ppi_cluster([([(int(c > 1), int(c > 2), max(c, 1)) for c in range(20)],
                         [(1, 100 + c) for c in range(400)])])
check("ppi_cluster: a rate above 1 is set to 1, raw_rate keeps it",
      _est["rate"] == 1 and _est["raw_rate"] > 1 and _est["clamped"] and _est["ci_high"] == 1, _est)
# effective number: 10 journals with 1 judged paper, one of them with 30
# more papers: (31 + 9)^2 / (31^2 + 9) = 1.65 of all; and one journal with
# 11 of 20 judged papers and 200 journals not judged: 400 / (121 + 9) = 3.1
_one_big = [(k % 2, k % 2, k) for k in range(10)]
_est = ppi.ppi_cluster([(_one_big, [(0, 0)] * 30)])
_est2 = ppi.ppi_cluster([([(k % 2, k % 2, max(0, k - 10)) for k in range(20)],
                          [(k % 2, 100 + k) for k in range(200)])])
check("ppi_cluster: one large journal, or judged papers from few: few effective clusters",
      close(_est["effective"], 1600 / 970) and close(_est2["effective"], 400 / 130)
      and _est2["clusters"] == 210, (_est["effective"], _est2["effective"]))
check("ppi_cluster: fewer than 10 effective clusters: no interval",
      _est["ci_low"] is None and _est["ci_high"] is None and _est["var"] is None)
check("ppi_cluster: fewer than 10 judged papers: nothing",
      ppi.ppi_cluster([(_one_big[:9], [(0, k) for k in range(50)])]) is None
      and ppi.ppi_cluster([(_one_big, []), (_one_big[:9], [(0, 1)])]) is None
      and ppi.ppi_cluster([]) is None)
# strata: every paper judged, so the strata change nothing: the years' own
# rates (0.9 and 0.2) must come back into the journals' sums
_y1 = [(int(k > 1), 1, k) for k in range(20)]
_y2 = [(int(k < 8), 0, k) for k in range(40)]
_a, _b = ppi.ppi_cluster([(_y1, []), (_y2, [])]), ppi.ppi_cluster([(_y1 + _y2, [])])
check("ppi_cluster: strata judged in full = no strata",
      all(close(_a[k], _b[k], 1e-9) for k in ("rate", "ci_low", "ci_high", "var"))
      and close(_a["effective"], _b["effective"], 1e-9), (_a, _b))
# a stratum judged in full (10 papers, all with the item) and one of 40
# papers with 10 judged, none with it: 10 / 50
_est = ppi.ppi_cluster([([(1, 1, k) for k in range(10)], []),
                        ([(0, 0, k) for k in range(10)], [(0, k) for k in range(30)])])
check("ppi_cluster: strata weighted by their papers", close(_est["rate"], 0.2, 1e-9), _est["rate"])
# 10 judged of 10 papers and 10 of 90, each its own journal: the judged
# papers stand for 1 and 9 papers: 100^2 / (10 x 1 + 10 x 81) = 12.2
_est = ppi.ppi_cluster([([(k % 2, k % 2, k) for k in range(10)], []),
                        ([(k % 2, k % 2, 10 + k) for k in range(10)],
                         [(k % 2, 20 + k) for k in range(80)])])
check("ppi_cluster: strata: judged papers count by the papers they stand for",
      close(_est["effective"], 10000 / 820), _est["effective"])
# with strata too, the rate is that of ppi_stratified for the same lam
_s = [([(int(c < 6), int(c < 4), c) for c in range(10)], [(int(c % 2), c) for c in range(20)]),
      ([(int(c < 3), int(c < 3), c) for c in range(10)], [(int(c % 5 == 0), 40 + c) for c in range(70)])]
_est = ppi.ppi_cluster(_s)
_parts = [ppi.ppi_counts([x[:2] for x in lab], sum(f for f, _ in unl), len(unl), _est["lam"])["raw_rate"]
          for lab, unl in _s]
check("ppi_cluster: strata: each corrected by its own judged papers",
      0 < _est["lam"] < 1 and close(_est["rate"], (30 * _parts[0] + 80 * _parts[1]) / 110, 1e-9),
      (_est["rate"], _parts))
# differences: the same journals in both groups, doing the same in both:
# nothing is left but the two small-sample terms (2 x 2 / 200); other
# journals: the variances add
_g = ppi.ppi_cluster([(_alike, [])])
_other = ppi.ppi_cluster([([(y, f, c + 50) for y, f, c in _alike], [])])
_same, _apart = ppi.ppi_cluster_difference(_g, _g), ppi.ppi_cluster_difference(_g, _other)
check("ppi_cluster_difference: what a journal does in both groups cancels",
      _same[0] == 0 and close(_same[2], 2.2622 * 0.02 ** 0.5)
      and close(_same[1], -_same[2], 1e-9), _same)
check("ppi_cluster_difference: other journals: the variances add",
      close(_apart[2], 2.2622 * (10 / 9 * 20 * 0.0025 + 0.02) ** 0.5), _apart)
# 10 journals against 20 others of 2 papers, half of them with the item: errors of 1 / 20 and 1 / 40 a journal
_twenty = ppi.ppi_cluster([([(k % 2, k % 2, 50 + k) for k in range(20) for _ in (0, 1)], [])])
_uneven = ppi.ppi_cluster_difference(_g, _twenty)
check("ppi_cluster_difference: each group has its own G / (G - 1)",
      close(_uneven[2], 2.2622 * (10 / 9 * 10 * 0.0025 + 2 / 200 + 20 / 19 * 20 * 0.025 ** 2 + 2 / 800) ** 0.5), _uneven)
check("ppi_cluster_difference: no interval when one group has few clusters",
      ppi.ppi_cluster_difference(_g, ppi.ppi_cluster([(_one_big, [(0, 0)] * 30)]))[1:]
      == (None, None))
# 100 journals of 8 papers with rates of their own (ICC 0.5): the share of
# intervals that hold the rate of all journals (0.5). The variance between
# journals, 0.25 x 0.5 / 100, is more than that PPI++ counts (about 0.0008),
# so PPI++ should hold it in about 78%
_rng, _hit, _hit_plain, _wide = random.Random(11), 0, 0, 0.0
for _ in range(300):
    _papers = []
    for _c in range(100):
        _p = _rng.betavariate(0.5, 0.5)
        for _k in range(8):
            _y = int(_rng.random() < _p)
            _papers.append((_y, _y if _rng.random() < 0.95 else 1 - _y, _c))
    _rng.shuffle(_papers)
    _lab, _unl = _papers[:200], [x[1:] for x in _papers[200:]]
    _est = ppi.ppi_cluster([(_lab, _unl)])
    _plain = ppi_mean([x[:2] for x in _lab], [f for f, _ in _unl])
    _hit += _est["ci_low"] <= 0.5 <= _est["ci_high"]
    _wide += (_est["ci_high"] - _est["ci_low"]) / 300
    _hit_plain += _plain["ci_low"] <= 0.5 <= _plain["ci_high"]
check("ppi_cluster: covers the rate of all journals where PPI++ does not",
      _hit / 300 > 0.91 and _hit_plain / 300 < 0.85, (_hit / 300, _hit_plain / 300))
# the judged papers alone: 0.25 x 0.5 / 100 between journals, 0.125 / 800 within them and about 0.25 x (1 / 200 - 1 / 800)
# for the papers not judged, with t of 99 degrees of freedom: 2 x 1.984 x 0.00234 ** 0.5
check("... with intervals narrower than those of the judged papers alone", 0 < _wide < 0.192, _wide)

# ppi_cluster_among: 20 journals, each with an eligible paper (half of them with the item) and one that is not.
# The share 0.5 is the ratio 0.25 / 0.5; item - 0.5 x eligible is 0.5 or -0.5 for the eligible papers and 0 for the
# others, so each journal's part of the error is 0.5 / 40 / 0.5 = 0.025
_pairs = [x for c in range(20) for x in ((1, int(c < 10), 1, int(c < 10), c), (0, None, 0, 0, c))]
_est = ppi.ppi_cluster_among([(_pairs, [])])
check("ppi_cluster_among: the rate, the journals and the variance, by hand",
      close(_est["rate"], 0.5, 1e-12) and close(_est["eligible"], 0.5, 1e-12) and (_est["clusters"], _est["effective"]) == (20, 20)
      and all(close(abs(s), 0.025, 1e-12) for s in _est["sums"].values())
      and close(_est["var"] - _est["small"], 20 / 19 * 20 * 0.025 ** 2, 1e-9), _est)
_four = ppi.ppi_cluster_among([(_pairs * 4, [])])
_plain = [ppi.ppi_among([([x[:4] for x in _pairs * n], [])]) for n in (1, 4)]
check("... four papers alike say as much as one, where ppi_among takes them for four",
      all(close(_four["sums"][c], s, 1e-12) for c, s in _est["sums"].items()) and _four["effective"] == 20
      and close((_four["var"] - _four["small"]) / (_est["var"] - _est["small"]), 1, 1e-9)
      and _plain[1]["ci_high"] - _plain[1]["ci_low"] < 0.6 * (_plain[0]["ci_high"] - _plain[0]["ci_low"]), (_four, _plain))
# the small-sample term of one stratum: (2 - 2 r + 2 r^2) / (share eligible)^2 / (judged papers x judged journals), r = 0.5
check("... the small-sample term, by hand", close(_est["small"], 1.5 / 0.25 / (40 * 20), 1e-12) and close(_four["small"], 1.5 / 0.25 / (160 * 20), 1e-12), (_est, _four))
_unclear = ppi.ppi_cluster_among([(_pairs + [(1, None, 1, 1, 20 + k) for k in range(3)], [])])
check("... an eligible paper with an unclear item: the others stand for it",
      close(_unclear["rate"], 0.5, 1e-12) and _unclear["clusters"] == 23 and close(_unclear["eligible"], 23 / 43, 1e-12), _unclear)
_rng = random.Random(5)
_lab2 = [[(int(_rng.random() < 0.4), _rng.random(), _rng.randrange(30)) for _ in range(60)] for _ in (0, 1)]
_unl2 = [[(_rng.random(), _rng.randrange(40)) for _ in range(150 * n)] for n in (1, 3)]
_all_in = ppi.ppi_cluster_among([([(1, y, 1, f, c) for y, f, c in a], [(1, f, c) for f, c in b]) for a, b in zip(_lab2, _unl2)])
_of_all = ppi.ppi_cluster(list(zip(_lab2, _unl2)))
check("... every paper eligible: ppi_cluster, with strata too",
      all(close(_all_in[k], _of_all[k], 1e-9) for k in ("raw_rate", "lam", "effective"))
      and all(close(_all_in["sums"][c], s, 1e-9) for c, s in _of_all["sums"].items()), (_all_in, _of_all))
check("... nothing where ppi_among gives nothing, no interval with few journals",
      ppi.ppi_cluster_among([(_pairs[:9], [])]) is None
      and ppi.ppi_cluster_among([([(*x[:4], x[4] % 5) for x in _pairs], [])])["ci_low"] is None)
# A journal's part of the error is the change of the rate when its papers count a little more: here from the definition, as a
# weighted rate. In each stratum the tool has the same means in the judged papers as in the others.
def _weighted(strata, lam, more, journal):
    def weight(c):
        return 1 + more * (c == journal)

    def mean(pairs):
        return sum(w * v for w, v in pairs) / sum(w for w, _ in pairs)
    size = [sum(weight(x[-1]) for x in (*a, *b)) for a, b in strata]
    top = bottom = 0
    for (a, b), s in zip(strata, size):
        known = [x for x in a if x[0] and x[1] is not None]
        for which in (0, 1):
            def judged(reference):      # an unclear paper has the mean of the known ones
                def of(x):
                    return (x[0] and (1, x[1])[which]) if reference else (x[2], x[2] * x[3])[which]
                stand_in = mean([(weight(x[4]), of(x)) for x in known])
                return mean([(weight(x[4]), stand_in if x[0] and x[1] is None else of(x)) for x in a])
            share = judged(True) + lam * (mean([(weight(x[2]), (x[0], x[0] * x[1])[which]) for x in b]) - judged(False))
            bottom, top = bottom + (s / sum(size) * share if not which else 0), top + (s / sum(size) * share if which else 0)
    return top / bottom


# 12 judged: 8 eligible, 2 of them unclear; the tool has the item in 3 of the 6 known: 8 x 1/2 / 12 = 1/3. Others: 24 with 16 and 8.
# 10 judged: 5 eligible, the tool has the item in 2 and misses one paper: 4/10 and 2/10. Others: 20 with 8 and 4.
_two = [([(1, y, 1, f, c) for y, f, c in ((1, 1, 0), (1, 1, 0), (0, 1, 1), (0, 0, 2), (1, 0, 3), (0, 0, 4))]
         + [(1, None, 1, 0, 1), (1, None, 1, 1, 5)] + [(0, None, 0, 0, c) for c in (0, 6, 7, 7)],
         [(1, 1, c % 9) for c in range(8)] + [(1, 0, c % 5) for c in range(8)] + [(0, 0, c + 3) for c in range(8)]),
        ([(1, y, e, f, c) for y, e, f, c in ((1, 1, 1, 8), (1, 1, 1, 9), (0, 1, 0, 10), (1, 0, 0, 11), (0, 1, 0, 2))]
         + [(0, None, 0, 0, c) for c in (12, 13, 14, 14, 3)],
         [(1, 1, c) for c in range(4)] + [(1, 0, c + 10) for c in range(4)] + [(0, 0, c + 4) for c in range(12)])]
_est = ppi.ppi_cluster_among(_two)
_journals = sorted(_est["sums"])
_change = {c: (_weighted(_two, _est["lam"], 1e-5, c) - _weighted(_two, _est["lam"], -1e-5, c)) / 2e-5 for c in _journals}
check("... the parts of the error are how the weight of each journal moves the rate (strata, unclear items)",
      close(_est["raw_rate"], _weighted(_two, _est["lam"], 0, 0), 1e-12) and all(close(_est["sums"][c], _change[c], 1e-7) for c in _journals),
      [(c, _est["sums"][c], _change[c]) for c in _journals])
# the weight of the tool makes the sum of the squared parts smallest (nearly: it is set before the rate is known)
_squares = [sum(((_weighted(_two, lam, 1e-5, c) - _weighted(_two, lam, -1e-5, c)) / 2e-5) ** 2 for c in _journals)
            for lam in [k / 50 for k in range(51)]]
check("... and lambda is the best one for the ratio", 0.1 < _est["lam"] < 0.9
      and sum(s * s for s in _est["sums"].values()) < 1.01 * min(_squares), (_est["lam"], _squares.index(min(_squares)) / 50))
# 19 of 20 eligible papers have the item, the tool finds it in all it takes for eligible, and misses the paper without it:
# the best weight for the ratio would be near 2
_narrow = ppi.ppi_cluster_among([([(1, 1, 1, 1, c) for c in range(19)] + [(1, 0, 0, 0, 19)] + [(0, None, 0, 0, c) for c in range(20, 40)],
                                  [(c % 2, c % 2, c) for c in range(40, 440)])])
check("... which is at most 1 when the tool leaves papers out", _narrow["lam"] == 1, _narrow["lam"])
# effective journals: 12 eligible papers in 12 journals, 28 others in 28 more; and 200 others in one journal, 400 unjudged ones apart
_few = [(1, c % 2, 1, c % 2, c) for c in range(12)]
check("... the effective journals are the fewest of all papers, the judged and the eligible ones",
      [ppi.ppi_cluster_among([(_few + [(0, None, 0, 0, 20 + k * apart) for k in range(n)], [(0, 0, 500 + k) for k in range(400)])])["effective"]
       for n, apart in ((28, 1), (200, 0))] == [12, round(212 ** 2 / (200 ** 2 + 12), 6)])
# 90 journals of 6 papers, with their own share of eligible papers and of the item among these (0.5 over all journals)
_rng, _hit, _hit_plain = random.Random(12), 0, 0
for _ in range(200):
    _papers = []
    for _c in range(90):
        _e, _p = _rng.betavariate(3, 3), _rng.betavariate(0.7, 0.7)
        for _k in range(6):
            _ok = int(_rng.random() < _e)
            _y = int(_rng.random() < _p) if _ok else None
            _fe = _ok if _rng.random() < 0.95 else 1 - _ok
            _papers.append((_ok, _y, _fe, (_y or 0) if _rng.random() < 0.95 else 1 - (_y or 0), _c))
    _rng.shuffle(_papers)
    _lab, _unl = _papers[:200], [x[2:] for x in _papers[200:]]
    _est = ppi.ppi_cluster_among([(_lab, _unl)])
    _plain = ppi.ppi_among([([x[:4] for x in _lab], [x[:2] for x in _unl])])
    _hit += _est["ci_low"] <= 0.5 <= _est["ci_high"]
    _hit_plain += _plain["ci_low"] <= 0.5 <= _plain["ci_high"]
check("ppi_cluster_among: covers the rate of all journals where ppi_among does not",
      _hit / 200 > 0.91 and _hit_plain / 200 < 0.88, (_hit / 200, _hit_plain / 200))

# --cluster: 60 papers of 2 years in 30 journals of 2 (one paper of each
# year), one paper without a journal; 40 judged
with tempfile.TemporaryDirectory() as _d:
    _d = Path(_d)
    _ids = [f"P{k:02d}" for k in range(60)]
    (_d / "t.csv").write_text("paper_id,item\n" + "".join(
        f"{p},{int(k // 2 % 3 == 0)}\n" for k, p in enumerate(_ids)))
    (_d / "ref.csv").write_text("paper_id,item\n" + "".join(
        f"{p},{int(k // 2 % 3 == 0)}\n" for k, p in enumerate(_ids[:40])))
    (_d / "p.csv").write_text("paper_id,year,journal,big,part\n" + "".join(
        f"{p},{2020 + k % 2},{'' if k == 59 else f'J{k // 2}'},{'A' if k < 50 else 'B'},{k < 10}\n"
        for k, p in enumerate(_ids)))

    def _cluster_map(**kw):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            make_map(_d / "t.csv", _d / "out", papers_path=_d / "p.csv", items_path=None, **kw)
        return err.getvalue()

    def _read(name):
        with open(_d / "out" / name, encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    _err = _cluster_map(reference_path=_d / "ref.csv", by=["year"], cluster_column="journal")
    _all, _2020, _2021 = _read("rates_ppi.csv")
    # 29 journals of 2 and two papers alone: 31 clusters; judged: 20 of 2
    check("--cluster: rates_ppi.csv: clusters, and a paper without a journal alone",
          _all["clusters"] == "31" and _all["clusters_effective"] == "20.0"
          and _2021["clusters"] == "30" and "31 clusters, 1 of them papers without a value" in _err,
          (_all, _err))
    check("--cluster: the cluster-robust rate and its wider interval beside the others",
          _all["cluster_rate"] != "" and _all["cluster_lambda"] != ""
          and float(_all["cluster_ci_high"]) - float(_all["cluster_ci_low"])
          > float(_all["ppi_ci_high"]) - float(_all["ppi_ci_low"]), _all)
    # a third of 20 effective clusters has the item: 6.7
    check("--cluster: enough clusters for the rarer value: no warning",
          "effective clusters" not in _all["note"] and _all["cluster_ci_low"] != "", _all["note"])
    _diff = _read("differences_ppi.csv")[0]
    # the journals' two papers are alike, so the years do not differ
    check("--cluster: differences_ppi.csv has the cluster-robust difference",
          close(float(_diff["cluster_difference"]), 0, 0.03)
          and float(_diff["cluster_ci_high"]) - float(_diff["cluster_ci_low"])
          < float(_diff["ci_high"]) - float(_diff["ci_low"]), _diff)
    _cluster_map(reference_path=_d / "ref.csv", by=["year"], cluster_column="big")
    _all, _diff = _read("rates_ppi.csv")[0], _read("differences_ppi.csv")[0]
    check("--cluster: too few clusters: no interval, and the note says so",
          _all["cluster_rate"] != "" and _all["cluster_ci_low"] == _all["cluster_ci_high"] == ""
          and "no cluster_ interval: 1 effective clusters, fewer than 10" in _all["note"]
          and _diff["cluster_ci_low"] == "" and _diff["cluster_difference"] != ""
          and "no cluster_ interval" in _diff["note"] and _all["ppi_ci_low"] != "", (_all, _diff))
    _cluster_map(reference_path=_d / "ref.csv", cluster_column="journal", strata_column="part")
    _all = _read("rates_ppi.csv")[0]
    # the first 10 papers all judged (4 with the item), of the other 50
    # judged 30 (10 with it), 20 not (6)
    check("--cluster with --strata: both used",
          _all["strata"] == "2" and _all["clusters"] == "31" and _all["cluster_ci_low"] != ""
          and close(float(_all["cluster_rate"]),
                    (4 + 50 * (1 / 3 - float(_all["cluster_lambda"]) / 30)) / 60, 2e-4), _all)
    # among the eligible papers: those of the first 24 journals
    (_d / "ok.csv").write_text("paper_id,item,ok\n" + "".join(
        f"{p},{int(k // 2 % 3 == 0)},{int(k < 36)}\n" for k, p in enumerate(_ids[:40])))
    _cluster_map(reference_path=_d / "ok.csv", by=["year"], cluster_column="journal", eligible="ok")
    _all, _diff = _read("rates_ppi.csv")[0], _read("differences_ppi.csv")[0]
    _pc_among = ppi.ppi_cluster_among([([(int(k < 36), int(k // 2 % 3 == 0), 1, int(k // 2 % 3 == 0), k // 2) for k in range(40)],
                                        [(1, int(k // 2 % 3 == 0), k // 2 if k < 59 else "alone") for k in range(40, 60)])])
    check("--cluster with --eligible: the rate among the eligible papers, by journal",
          [_all[c] for c in ("cluster_rate", "cluster_ci_low", "cluster_ci_high", "cluster_lambda", "clusters")]
          == [fmt(_pc_among[c]) for c in ("rate", "ci_low", "ci_high", "lam")] + ["31"] and _all["judged_eligible"] == "36", (_all, _pc_among))
    check("... and the difference, where the journals cancel", close(float(_diff["cluster_difference"]), 0, 0.03)
          and float(_diff["cluster_ci_high"]) - float(_diff["cluster_ci_low"])
          < float(_diff["ci_high"]) - float(_diff["ci_low"]), _diff)
    # an item of every sixth journal: 0.2 of the 20 judged ones, 0.1 of the others
    for _name, _n in (("t.csv", 60), ("ref.csv", 40)):
        (_d / _name).write_text("paper_id,item\n" + "".join(
            f"{p},{int(k // 2 % 6 == 0)}\n" for k, p in enumerate(_ids[:_n])))
    _cluster_map(reference_path=_d / "ref.csv", by=["year"], cluster_column="journal")
    _all, _diff = _read("rates_ppi.csv")[0], _read("differences_ppi.csv")[0]
    check("--cluster: few clusters with the rarer value are named in the note",
          f"makes up {20 * float(_all['cluster_rate']):.1f} of 20 effective clusters, fewer than 5: "
          "the cluster_ interval may be too narrow" in _all["note"]
          and "effective clusters, fewer than 5" in _diff["note"], (_all, _diff))
    _cluster_map(reference_path=_d / "ref.csv", by=["year"])
    check("without --cluster the cluster_ columns are empty",
          all(v == "" for r in _read("rates_ppi.csv") + _read("differences_ppi.csv")
              for k, v in r.items() if k.startswith("cluster")))
    for _kw, _text in ((dict(cluster_column="journal"), "--cluster is used with --reference"),
                       (dict(cluster_column="none", reference_path=_d / "ref.csv"),
                        "--cluster none: not a column")):
        try:
            _cluster_map(**_kw)
            check(f"refused: {_text}", False)
        except MethodTraceError as _e:
            check(f"refused: {_text}", _text in str(_e), str(_e))

# the warning: effective clusters x the rarer of yes and no, under 5
def _few(*pairs):
    return cluster_note(*(dict(effective=g, rate=p) for g, p in pairs))


check("cluster_note: many clusters, but a rare item",
      "makes up 3.0 of 100 effective clusters" in _few((100, 0.03)), _few((100, 0.03)))
check("cluster_note: an item in nearly all papers is the same",
      _few((100, 0.97)) == _few((100, 0.03)), _few((100, 0.97)))
check("cluster_note: 12 clusters and a rate of one half: no warning", _few((12, 0.5)) == "")
check("cluster_note: exactly 5 are enough", [_few((50, 0.1)), _few((50, 0.9))] == ["", ""])
check("cluster_note: a difference: the group with fewer counts",
      "makes up 2.0 of 40 effective" in _few((60, 0.5), (40, 0.05))
      and _few((60, 0.5), (40, 0.05)) == _few((40, 0.05), (60, 0.5)))
check("cluster_note: fewer than 10 clusters in one group: no interval",
      _few((60, 0.5), (9, 0.5)) == "no cluster_ interval: 9 effective clusters, fewer than 10")

# --- scores from 0 to 1 as the tool's values (an LLM's probability of "yes",
# the share of "yes" in several runs); the reference stays 0 / 1
from ppi import (ppi_cluster as _pc, ppi_pair as _pp, ppi_stratified as _ps,  # noqa: E402
                 split_values as _split, tool_value as _tv)
check("tool_value: 0, 1 and scores between them; nothing else",
      [_tv(x) for x in ("0", "1", "0.25", "", None, "yes", "2", "-0.1", "nan")]
      == [0, 1, 0.25, None, None, None, None, None, None])
_rng = random.Random(5)
_sc = []
for _k in range(400):
    _y = int(_rng.random() < 0.4)
    _sc.append((_y, sum(_rng.random() < (0.75 if _y else 0.2) for _ in range(4)) / 4))
_lab, _unl = _sc[:80], [f for _, f in _sc[80:]]
_e = ppi_mean(_lab, _unl)
_all = [f for _, f in _lab] + _unl
_cov = sum((y - sum(y for y, _ in _lab) / 80) * (f - sum(f for _, f in _lab) / 80) for y, f in _lab) / 79
_lam = _cov / ((1 + 80 / 320) * statistics.variance(_all))
_r = [y - _lam * f for y, f in _lab]
check("ppi: scores: rate, lambda and variance by hand",
      0 < _lam < 1 and abs(_e["lam"] - _lam) < 1e-12
      and abs(_e["rate"] - (_lam * statistics.mean(_unl) + statistics.mean(_r))) < 1e-12
      and abs(_e["var"] - (_lam ** 2 * statistics.variance(_unl) / 320
                           + statistics.variance(_r) / 80 + 2 / 80 ** 2)) < 1e-12, (_e, _lam))
check("ppi: scores tell more than the same scores cut at 0.5",
      _e["gain"] > ppi_mean([(y, int(f > 0.5)) for y, f in _lab],
                            [int(f > 0.5) for f in _unl])["gain"] > 1)
# scores squeezed into a narrow band say the same as the scores themselves
_sq = lambda f: 0.45 + 0.1 * f  # noqa: E731
_same = lambda a, b: all(abs(a[k] - b[k]) < 1e-9 for k in ("rate", "ci_low", "ci_high"))  # noqa: E731
_strata = [(_lab[:40], _unl[:100]), (_lab[40:], _unl[100:])]
_clus = lambda f: [([(y, f(x), k % 40) for k, (y, x) in enumerate(_lab)],  # noqa: E731
                    [(f(x), k % 40) for k, x in enumerate(_unl)])]
_a, _b = ppi_mean(_lab, _unl), ppi_mean([(y, _sq(f)) for y, f in _lab], [_sq(f) for f in _unl])
check("ppi: scores in a narrow band give the same rate, with a larger lambda",
      _same(_a, _b) and abs(_b["lam"] - 10 * _a["lam"]) < 1e-9, (_a, _b))
check("ppi: the same with strata",
      _same(_ps(_strata), _ps([([(y, _sq(f)) for y, f in lab], [_sq(f) for f in unl])
                               for lab, unl in _strata])) and _ps(_strata)["lam"] > 0.1)
check("ppi: the same with clusters",
      _same(_pc(_clus(lambda f: f)), _pc(_clus(_sq))) and _pc(_clus(_sq))["lam"] > 1,
      (_pc(_clus(lambda f: f)), _pc(_clus(_sq))))
# a perfect score in a band: lambda stops at 1 / its width, not beyond
_perfect = ppi_mean([(1, 0.6), (0, 0.4)] * 20, [0.6] * 100000 + [0.4] * 100000)
check("ppi: the limit of lambda is 1 / (largest - smallest score)",
      abs(_perfect["lam"] - 1 / (0.6 - 0.4)) < 0.2 and _perfect["lam"] <= 1 / (0.6 - 0.4) + 1e-9,
      _perfect)
_beyond = ppi_mean([(1, 0.6)] * 11 + [(0, 0.4)] * 11, [0.4] * 9000 + [0.6] * 10)
check("ppi: lambda is kept at the limit when the sample asks for more",
      abs(_beyond["lam"] - 1 / (0.6 - 0.4)) < 1e-9, _beyond)
_flat = [ppi_mean([(1, 0.3)] * 12 + [(0, 0.3)] * 18, [0.3] * 500),
         _ps([([(1, 0.3)] * 6 + [(0, 0.3)] * 9, [0.3] * 250)] * 2),
         _pc([([(int(k < 12), 0.3, k) for k in range(30)], [(0.3, k % 30) for k in range(500)])])]
check("ppi: the same score for every paper: the sample's own rate",
      all(x["lam"] == 0.0 and abs(x["rate"] - 0.4) < 1e-12 for x in _flat), _flat)
# two items: "both" of the tool is the product of its scores
_two = [(y, int(_rng.random() < 0.3 + 0.4 * y), f, _rng.choice([0, 0.25, 0.5, 1])) for y, f in _sc]
_pair = _pp([(_two[:80], [(a, b) for _, _, a, b in _two[80:]])])
_both = ppi_mean([(a * b, f * g) for a, b, f, g in _two[:80]], [f * g for _, _, f, g in _two[80:]])
check("ppi_pair: scores: the share of both is ppi_mean of the products",
      abs(_pair["share_both"] - _both["rate"]) < 1e-9
      and abs(_pair["share_both_ci_low"] - _both["ci_low"]) < 1e-9
      and abs(_pair["share_both_ci_high"] - _both["ci_high"]) < 1e-9, (_pair, _both))

with tempfile.TemporaryDirectory() as _d:
    _d = Path(_d)

    def _table(name, rows):
        with open(_d / name, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        return _d / name

    def _make(rows, out="map", **kw):
        """(files read back, what was said on stderr) of make_map."""
        err = _io.StringIO()
        with _cl.redirect_stderr(err):
            make_map(_table("t.csv", rows), _d / out, items_path=None, **kw)
        return ({p.name: list(csv.DictReader(open(p, encoding="utf-8-sig")))
                 for p in (_d / out).glob("*.csv")}, err.getvalue())

    def _refused(name, words, rows, **kw):
        try:
            _make(rows, "bad", **kw)
            check(name, False, "not refused")
        except MethodTraceError as e:
            check(name, all(w in str(e) for w in words), str(e))
    # as another tool or pandas may write it: a title, 1.0 and 0.0, empty and NA cells
    _rows = [dict(paper_id=f"p{k}", title=f"Halls {k}", year=2020 + k % 2, score=f, plain=float(k % 3 == 0))
             for k, (_, f) in enumerate(_sc)]
    _rows[5]["plain"], _rows[6]["plain"], _rows[7]["score"] = "", "NA", "nan"
    _ref = [dict(paper_id=f"p{k}", score=float(y), plain=1 if k % 3 == 0 else 0)
            for k, (y, _) in enumerate(_sc[:80])]
    _ref[8]["score"], _ref[9]["score"] = "unclear", "n/a"
    _refs = _table("ref.csv", _ref)
    _got, _said = _make(_rows, reference_path=_refs, by=["year"], dsl=True)
    _raw = {r["column"]: r for r in _got["rates.csv"] if r["group"] == "all"}
    check("a table of another tool: 1.0 / 0.0 counted, empty and NA left out",
          _raw["plain"]["papers"] == "398"
          and _raw["plain"]["found"] == str(sum(k % 3 == 0 and k != 6 for k in range(400))), _raw)
    check("a column without a number from 0 to 1 is no item, and named; a group column is not named",
          set(_raw) == {"score", "plain"}
          and "not used as items, no number from 0 to 1 in them: title\n" in _said, _said)
    check("scores: no raw rate and no counts, with the reason",
          _raw["score"]["papers"] == "399" and _raw["score"]["found"] == _raw["score"]["raw_rate"] == ""
          and "scores, not 1 / 0" in _raw["score"]["note"]
          and _got["cooccurrence.csv"][0]["both"] == "" == _got["cooccurrence.csv"][0]["phi"]
          and _got["cooccurrence.csv"][0]["papers"] == "397", (_raw, _got["cooccurrence.csv"]))
    _ppi = next(r for r in _got["rates_ppi.csv"] if r["column"] == "score" and r["group"] == "all")
    _want = ppi_mean([v for k, v in enumerate(_lab) if k not in (7, 8, 9)],
                     _unl + [_lab[8][1], _lab[9][1]])
    check("scores: PPI++ rate, with unclear and n/a judgements among the unjudged",
          _ppi["judged"] == "77" and _ppi["judged_no_value"] == "2"
          and close(float(_ppi["ppi_rate"]), _want["rate"], 1e-4)
          and close(float(_ppi["ppi_ci_low"]), _want["ci_low"], 1e-4)
          and "the tool's values are scores" in _ppi["note"], (_ppi, _want))
    check("scores: the other PPI++ files and the DSL input have them",
          _got["differences_ppi.csv"][0]["difference"] != ""
          and _got["cooccurrence_ppi.csv"][0]["phi"] != ""
          and [float(r["score_pred"] or 9) for r in _got["dsl_input.csv"]]
          == [9 if k == 7 else f for k, (_, f) in enumerate(_sc)]
          and len(_got["dsl_input.csv"]) == 400, _got["dsl_input.csv"][0])
    check("scores: the observed heat map has the counted items only, the PPI++ one all",
          ">score</text>" not in (_d / "map" / "cooccurrence.svg").read_text(encoding="utf-8")
          and "scores: no counts" in (_d / "map" / "cooccurrence_ppi.svg").read_text(encoding="utf-8"))
    _got, _said = _make(_rows, "raw")
    check("scores without --reference: a message says what to give",
          "Give --reference" in _said and _got["rates.csv"][0]["raw_rate"] == "", _said)
    _acc = _table("acc.csv", [dict(item_id=i, mode="all", TP=40, FP=5, FN=5, TN=50) for i in ("score", "plain")])
    _got, _ = _make(_rows, "rg", accuracy_path=_acc, by=["year"])
    check("--accuracy corrects the 1 / 0 columns only",
          {r["column"] for r in _got["differences.csv"]} == {"plain"}
          and [bool(r["corrected_rate"]) for r in _got["rates.csv"]] == [False, True] * 3, _got["rates.csv"])
    # a group column of the table with 1, 2, 3 is no item when it is named as a group
    _wave = [dict(r, wave=1 + k % 3) for k, r in enumerate(_rows)]
    _got, _said = _make(_wave, "wave", reference_path=_refs, by=["wave"])
    check("a group column 1, 2, 3 of the table is a group, not an item",
          {r["column"] for r in _got["rates.csv"]} == {"score", "plain"}
          and [r["group"] for r in _got["rates.csv"]][2::2] == ["1", "2", "3"], _got["rates.csv"])
    _refused("a cell that is not from 0 to 1 is refused, with column, paper and value",
             ["column wave", "paper p1", "'2'"], _wave)
    _refused("an answer in words among 1 and 0 is refused", ["column plain", "paper p5", "'maybe'"],
             [dict(r, plain="maybe") if k == 5 else r for k, r in enumerate(_rows)])
    _refused("a table without any item is refused", ["has no item"],
             [dict(paper_id=r["paper_id"], title=r["title"]) for r in _rows])
    _refused("scores as a group are refused", ["score holds scores"], _rows, by=["score"])
    _refused("... also with --strict, when the item of --strict is another column", ["score holds scores"],
             [dict(r, score_strict=k % 2) for k, r in enumerate(_rows)], by=["score"], strict=True)
    _refused("a score as reference value is refused", ["ref2.csv", "column score", "'0.5'"], _rows,
             reference_path=_table("ref2.csv", [dict(r, score=0.5) for r in _ref]))
    _refused("a reference without an item of the table is refused", ["none of its columns", "plain"],
             _rows, reference_path=_table("ref3.csv", [dict(paper_id="p1", other=1)]))
    (_d / "comma.csv").write_text("paper_id,a\np1,1\np2,1, because\n", encoding="utf-8")
    try:
        make_map(_d / "comma.csv", _d / "bad", items_path=None)
        check("a row with more cells than the header is refused", False)
    except MethodTraceError as _err:
        check("a row with more cells than the header is refused", "paper p2" in str(_err), str(_err))

# the bottom exactly at the edge of its interval: the ends come from a line,
# top - r bottom with no variance in the top, so r >= 1 / (2 Z)
_low, _high = ppi._ratio_interval(1.0, _Z, 0.0, 1.0, 0.0)
check("a ratio whose bottom is just at the edge has the end of the line",
      abs(_low - 1 / (2 * _Z)) < 1e-12 and _high == 1.0, (_low, _high))

# --eligible: the rate among the eligible papers. Judged papers: (eligible,
# item, tool eligible, tool item)
from ppi import exact, ppi_among, ppi_difference, screening  # noqa: E402
_all = ppi_among([([(1, 1, 1, 1)] * 9 + [(1, 0, 1, 0)] * 6 + [(0, None, 1, 1)] * 5, [])])
check("among: every paper judged: 9 of 15 eligible papers, 15 of 20 eligible",
      close(_all["rate"], 0.6, 1e-9) and close(_all["eligible"], 0.75, 1e-9) and _all["n_eligible"] == 15
      and (_all["sample_ci_low"], _all["sample_ci_high"]) == wilson(9, 15), _all)
check("among: what a person says of the item in a paper that is not eligible does not count",
      ppi_among([([(1, 1, 1, 1)] * 9 + [(1, 0, 1, 0)] * 6 + [(0, 1, 1, 1)] * 5, [])]) == _all)
_some = ppi_among([([(1, 1, 1, 0)] * 9 + [(1, 0, 1, 0)] * 3 + [(1, None, 1, 0)] * 3 + [(0, None, 1, 0)] * 5, [(1, 0)] * 50)])
check("among: eligible papers without a yes / no do not lower the share of eligible papers",
      close(_some["rate"], 0.75, 1e-9) and close(_some["eligible"], 0.75, 1e-9) and _some["n"] == 17, _some)
_lab = [(1, 1)] * 30 + [(1, 0)] * 6 + [(0, 1)] * 4 + [(0, 0)] * 40
_unl = [1] * 200 + [0] * 300
_plainly, _among = ppi_mean(_lab, _unl), ppi_among([([(1, y, 1, f) for y, f in _lab], [(1, f) for f in _unl])])
check("among: with only eligible papers it is the PPI++ rate, with the same lambda",
      close(_among["rate"], _plainly["rate"], 1e-9) and close(_among["lam"], _plainly["lam"], 1e-9)
      and close(_among["ci_low"], _plainly["ci_low"], 0.005) and close(_among["ci_high"], _plainly["ci_high"], 0.005)
      and _among["eligible"] == 1.0, (_plainly, _among))
# 100 papers kept: of 20 judged 16 eligible, 8 with the item; 300 left out: of 30 judged 3 eligible, none with it.
# (1/4 x 8/20) / (1/4 x 16/20 + 3/4 x 3/30) = 0.1 / 0.275
_kept = [(1, 1, 1, 0)] * 8 + [(1, 0, 1, 0)] * 8 + [(0, None, 1, 0)] * 4
_left = [(1, 0, 0, 0)] * 3 + [(0, None, 0, 0)] * 27
_two = ppi_among([(_kept, [(1, 0)] * 80), (_left, [(0, 0)] * 270)])
check("among: strata count by their size, also in the share of eligible papers",
      close(_two["rate"], 0.1 / 0.275, 1e-9) and close(_two["eligible"], 0.275, 1e-9) and _two["strata"] == 2, _two)
# all eligible, nobody with the item in one stratum, all in the other. The small-sample term of
# "both - R eligible" is (2 - 2 R + 2 R^2) / n^2 with R = 0.5
_far = ppi_among([([(1, y, 1, y)] * 50, [(1, y)] * 900) for y in (0, 1)])
check("among: the part for the strata's shares of the papers",
      close(_far["rate"], 0.5, 1e-12) and close(_far["var"], 1.5 / 100 ** 2 + 0.25 / 1900, 1e-12), _far)
# the screening keeps 12 papers, all eligible and with the item, and leaves out 2 eligible ones without it: "both - R
# eligible" is best predicted with lambda = 2.5, but the same lambda weights the share of eligible papers (0.6 kept)
_narrow = ppi_among([([(1, 1, 1, 1)] * 12 + [(1, 0, 0, 0)] * 2 + [(0, None, 0, 0)] * 6, [(1, 1)] * 600 + [(0, 0)] * 400)])
check("among: lambda is not above 1 when the screening left papers out",
      _narrow["lam"] == 1 and close(_narrow["eligible"], 0.6 + 2 / 20, 1e-9) and close(_narrow["rate"], 0.6 / 0.7, 1e-9), _narrow)
check("among: too few judged papers, too few eligible ones, or none with a yes / no: no rate",
      ppi_among([(_kept[:9], [])]) is None and ppi_among([(_left, [(0, 0)] * 270)]) is None
      and ppi_among([(_kept, []), ([(1, None, 0, 0)] * 2 + [(0, None, 0, 0)] * 20, [])]) is None)
# an eligible share of 0.6 and a tool that is often wrong and does not know which papers are eligible
random.seed(11)
def _paper():
    e = random.random() < 0.6
    y = e and random.random() < 0.8
    return (int(e), int(y), 1, int(random.random() < (0.85 if y else 0.3)))
_hits = 0
for _ in range(300):
    _e = ppi_among([([_paper() for _ in range(100)], [_paper()[2:] for _ in range(500)])])
    _hits += _e["ci_low"] <= 0.8 <= _e["ci_high"]
check("among: the interval holds the true rate in about 95% of the samples", _hits >= 279, _hits)
# "unclear" for the item in many eligible papers: the item is known for few, and the papers that are not
# eligible do not make up for it. 40 not eligible; of 60 eligible 30 unclear, 18 with the item, 12 without
_lab = [(0, None, 1, 0)] * 40 + [(1, None, 1, 0)] * 30 + [(1, 1, 1, 0)] * 18 + [(1, 0, 1, 0)] * 12
_few = ppi_among([(_lab, [(1, 0)] * 500)])
# "both - R eligible" with R = 0.6 over all 100 papers (an unclear one counted as the known ones are, n - 1 of
# the 70 used), what 30 of 60 lacks, and the small-sample term, a known eligible paper counted twice
_z = 42 * 0.6 * 0.4 / 69 / 100 + 0.6 ** 2 * (30 * 0.6 * 0.4 / 29) * (1 / 30 - 1 / 60)
check("among: the variance with unclear eligible papers, next to papers that are not eligible",
      _few["lam"] == 0 and close(_few["rate"], 0.6, 1e-9) and close(_few["eligible"], 0.6, 1e-9)
      and close(_few["var"], (_z + (2 - 2 * 0.6 + 2 * 0.36) * 2 ** 2 / 100 ** 2) / 0.6 ** 2, 1e-9), _few)
# a tool that finds 16 of the 18 and 2 of the 12, and the item in none of the others: lambda = the covariance with
# the tool's value over the tool's variance, both with what 30 of 60 lacks. A = sum c a b - sum c a sum c b / N
_lab = ([(0, None, 1, 0)] * 40 + [(1, None, 1, 0)] * 30 + [(1, 1, 1, 1)] * 16 + [(1, 1, 1, 0)] * 2
        + [(1, 0, 1, 1)] * 2 + [(1, 0, 1, 0)] * 10)
_few2 = ppi_among([(_lab, [(1, 0)] * 350 + [(1, 1)] * 150)])
_lack, _c = 0.6 ** 2 * (1 / 30 - 1 / 60), 1.4        # 30 known eligible papers stand for 42 of the 70 used
_top = _c * (16 * 0.4 - 2 * 0.6) / 69 / 100 + _lack * (16 * 0.4 - 2 * 0.6) / 29
_ones = 150 + _c * 18
_every = (_ones - _ones ** 2 / 570) / 569
_bottom = _every / 100 + _lack * (18 - 18 ** 2 / 30) / 29 + _every / 500
check("among: ... and lambda with them", close(_few2["lam"], _top / _bottom, 1e-9), (_few2["lam"], _top / _bottom))
check("among: ... it is not smaller than that of the known eligible papers alone", _few["var"] > 0.6 * 0.4 / 30, _few)
_lab, _unl = [(1, 1)] * 30 + [(1, 0)] * 6 + [(0, 1)] * 4 + [(0, 0)] * 40, [1] * 200 + [0] * 300
_with = ppi_among([([(1, y, 1, f) for y, f in _lab] + [(1, None, 1, 1)] * 25, [(1, f) for f in _unl])])
# (lambda can differ a little: the tool's variance is taken from the judged papers for the unclear part)
check("among: with only eligible papers the unclear ones hardly change anything, and the judged papers' own rate not at all",
      all(close(_with[k], _among[k], 1e-3) for k in ("rate", "ci_low", "ci_high"))
      and all(close(_with[k], _among[k], 1e-12) for k in ("sample_rate", "sample_var", "sample_ci_low", "eligible")),
      (_with, _among))
random.seed(12)
_hits = 0
for _ in range(300):
    _judged = [_paper() for _ in range(150)]
    _judged = [(e, None if e and random.random() < 0.6 else y, a, f) for e, y, a, f in _judged]
    _e = ppi_among([(_judged, [_paper()[2:] for _ in range(500)])])
    _hits += _e["ci_low"] <= 0.8 <= _e["ci_high"]
check("among: ... and the interval holds the true rate in about 95% of the samples with them too", _hits >= 279, _hits)

check("exact interval: 5 of 50, 0 of 300 and 50 of 50 (Clopper and Pearson)",
      close(exact(5, 50)[0], 0.03328, 1e-5) and close(exact(5, 50)[1], 0.21814, 1e-5)
      and exact(0, 300)[0] == 0 and close(exact(0, 300)[1], 0.01222, 1e-5)
      and close(exact(50, 50)[0], 0.92888, 1e-5) and exact(50, 50)[1] == 1, (exact(5, 50), exact(0, 300)))
# 80 eligible papers among the 100 kept, 30 among the 300 left out
_s = screening((16, 20, 100), (3, 30, 300))
check("screening: the papers missed and the share found",
      close(_s["missed"][0], 30, 1e-9) and close(_s["found"][0], 80 / 110, 1e-9)
      and close(_s["missed"][1], 3 + 270 * exact(3, 30)[0], 1e-6)
      and _s["found"][1] < 80 / 110 < _s["found"][2] < 1, _s)
# at each end x of the share found, 0 is just the end of the interval of (1 - x) K - x M
(_l1, _u1), (_l0, _u0) = exact(16, 20), exact(3, 30)
_gaps = [(1 - x) * 100 * 0.8 - x * 300 * 0.1 + sign * (((1 - x) * 100 * d1) ** 2 + (x * 300 * d0) ** 2) ** 0.5
         for x, sign, d1, d0 in ((_s["found"][1], -1, 0.8 - _l1, _u0 - 0.1), (_s["found"][2], 1, _u1 - 0.8, 0.1 - _l0))]
check("screening: both ends of the share found solve their equation", all(abs(g) < 1e-4 for g in _gaps), _gaps)
_s = screening((150, 160, 2000), (0, 300, 8000))
check("screening: none missed among those judged is not none missed",
      _s["missed"][0] == 0 and 90 < _s["missed"][2] < 100 and _s["found"][0] == _s["found"][2] == 1
      and 0.94 < _s["found"][1] < 0.96, _s)
_s = screening((0, 20, 100), (5, 20, 100))["found"]
check("screening: no eligible paper among those kept: the share found is 0, and so is the lower end",
      _s[:2] == (0, 0) and 0.3 < _s[2] < 0.6, _s)
check("screening: no eligible paper at all, and too few judged ones",
      screening((0, 20, 100), (0, 20, 100))["found"] is None and screening((9, 9, 100), (0, 20, 100)) is None)

with tempfile.TemporaryDirectory() as _t:
    _d = Path(_t)

    def _csv(name, rows):
        with open(_d / name, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        return _d / name

    def _read(name):
        with open(_d / "map" / name, encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    # the two strata above as files: p0-p99 kept, p100-p399 left out; the first of each judged
    _table = _csv("table.csv", [dict(paper_id=f"p{k}", x=int(k % 3 == 0), z=1) for k in range(400)])
    _info = _csv("info.csv", [dict(paper_id=f"p{k}", ok=int(k < 100), year=2020 + k % 2) for k in range(400)])
    _judged = [dict(paper_id=f"p{k}", ok=int(k < 16), x=int(k < 8) if k < 16 else "n/a", z=1 if k < 16 else "") for k in range(20)] + [
        dict(paper_id=f"p{k}", ok=int(k < 103), x=0 if k < 103 else "", z=0 if k < 103 else "") for k in range(100, 130)]
    _refs = _csv("ref.csv", _judged)
    _options = dict(reference_path=_refs, papers_path=_info, items_path=None, eligible="ok")
    make_map(_table, _d / "map", strata_column="ok", **_options)
    _ppi = {r["column"]: r for r in _read("rates_ppi.csv")}
    check("--eligible: rates among the eligible papers, with the numbers of papers",
          set(_ppi) == {"x", "z"} and (_ppi["x"]["judged"], _ppi["x"]["judged_eligible"], _ppi["x"]["judged_no_value"]) == ("50", "19", "0")
          and close(float(_ppi["z"]["ppi_rate"]), 0.2 / 0.275, 1e-3) and _ppi["z"]["eligible_share"] == "0.2750"
          and "among the eligible papers (ok)" in _ppi["x"]["note"], _ppi)
    check("--eligible: the raw counts are those of the papers the screening kept",
          {r["papers"] for r in _read("rates.csv")} == {"100"} and _read("cooccurrence.csv")[0]["papers"] == "100"
          and not (_d / "map" / "cooccurrence_ppi.csv").exists(), _read("rates.csv"))
    _screen = {r["measure"]: r for r in _read("screening.csv")}
    check("screening.csv: papers missed and share found",
          _screen["missed"]["value"] == "30" and close(float(_screen["found"]["value"]), 80 / 110)
          and (_screen["left_out_eligible"]["judged"], _screen["left_out_eligible"]["papers"]) == ("30", "300"), _screen)
    make_map(_table, _d / "map", strata_column="year", by=["year"], **_options)
    check("screening.csv: empty with strata that are not the screening, with the reason",
          {r["value"] for r in _read("screening.csv")} == {""} and "--strata by another column" in _read("screening.csv")[0]["note"],
          _read("screening.csv"))
    _more = _csv("more.csv", [dict(paper_id=f"p{k}", ok=int(k < 40), x=int(k % 3 == 0 or k % 8 == 1), z=1) for k in range(50)])
    make_map(_table, _d / "map", by=["year"], **{**_options, "reference_path": _more})
    _groups = {r["group"]: r for r in _read("rates_ppi.csv") if r["column"] == "x"}
    _diff = next(r for r in _read("differences_ppi.csv") if r["column"] == "x")
    check("--eligible with --by: the difference is that of the two rates among the eligible papers",
          close(float(_diff["difference"]), float(_groups["2021"]["ppi_rate"]) - float(_groups["2020"]["ppi_rate"]), 2e-4)
          and float(_diff["ci_low"]) < float(_diff["difference"]) < float(_diff["ci_high"])
          and (_groups["2020"]["judged_eligible"], _groups["2021"]["judged_eligible"]) == ("20", "20"), (_groups, _diff))
    _own = _csv("own.csv", [dict(paper_id=f"p{k}", ok=int(k < 100), x=int(k % 3 == 0), z=1) for k in range(400)])
    _before = _read("rates_ppi.csv")
    make_map(_own, _d / "map", by=["year"], **{**_options, "reference_path": _more})
    check("--eligible with its column in the table itself: the same rates, and it is not an item",
          _read("rates_ppi.csv") == _before and {r["column"] for r in _read("rates.csv")} == {"x", "z"}, _read("rates_ppi.csv")[:2])
    make_map(_table, _d / "map2", reference_path=_refs, items_path=None, eligible="ok")
    with open(_d / "map2" / "rates_ppi.csv", encoding="utf-8-sig", newline="") as _f:
        _rates = list(csv.DictReader(_f))
    check("--eligible without a screening column: all papers count for the tool, and there is no screening.csv",
          not (_d / "map2" / "screening.csv").exists() and {r["column"]: r["ppi_rate"] != "" for r in _rates} == {"x": True, "z": True}, _rates)

    def _refuse(name, words, **options):
        try:
            make_map(_table, _d / "no", **{**_options, **options})
            check(name, False, "not refused")
        except MethodTraceError as err:
            check(name, all(w in str(err) for w in words), str(err))
    _refuse("--eligible needs --reference", ["--reference"], reference_path=None)
    _refuse("--eligible needs the person's word on eligibility", ["not a column of --reference"], eligible="year")
    for _option in (dict(dsl=True), dict(accuracy_path=_refs)):
        _refuse(f"--eligible is refused with {next(iter(_option)).split('_')[0]}", ["cannot be used with --" + next(iter(_option)).split("_")[0]], **_option)
    _alone = _csv("alone.csv", [{k: r[k] for k in ("paper_id", "ok")} for r in _judged])
    _refuse("--eligible is refused when --reference has no item of the table beside it", ["alone.csv", "none of its columns is an item", "x, z"],
            reference_path=_alone, papers_path=None)
    make_map(_table, _d / "map", strata_column="ok", **{**_options, "reference_path": _alone})
    _now = {r["measure"]: r["value"] for r in _read("screening.csv")}
    check("... with a screening it is enough for screening.csv", _now == {m: r["value"] for m, r in _screen.items()}, _now)
    _refuse("a paper without a word of the screening is refused", ["1 papers", "p399"], papers_path=_csv("info2.csv", [
        dict(paper_id=f"p{k}", ok=int(k < 100)) for k in range(399)]))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
