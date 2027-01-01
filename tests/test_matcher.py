import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from matcher import load_profile, search  # noqa: E402

profile = load_profile(ROOT / "config/profiles/thematic_synthesis.yaml")
cases = yaml.safe_load((ROOT / "tests/cases.yaml").read_text(encoding="utf-8"))
failed = 0
for n, case in enumerate(cases, 1):
    rows = search(case["s"], profile, sections=case.get("sections"),
                  headings=case.get("headings"))
    # every row of an item must agree (an item may match in two sentences)
    got = {}
    for r in rows:
        got.setdefault(r["item"], []).append(r)
    ok = set(got) == set(case["items"])
    if ok and "stage" in case:
        ok = all(r["stage"] == case["stage"] for r in rows)
    if ok:
        # true or false for every row, or the items that are negated; not given: none is
        want = case.get("negation", False)
        ok = all(r["negation_suspected"] == (r["item"] in want if isinstance(want, list) else want)
                 for r in rows)
    if ok and "rows" in case:
        ok = len(rows) == case["rows"]
    if ok and "uses" in case:
        ok = all(r["use"] == v for k, v in case["uses"].items() for r in got[k])
    if ok and "bases" in case:
        ok = all(r["use_basis"] == v for k, v in case["bases"].items() for r in got[k])
    if ok and "stages" in case:
        ok = all(r["stage"] == v for k, v in case["stages"].items() for r in got[k])
    if not ok:
        failed += 1
        print(f"NG {n}: {case['s']} -> {[(r['item'], r['stage'], r['rule'], r.get('use'), r.get('use_rule'), r.get('use_basis')) for r in rows]}")
# scope_rules.bracket_isolates_negation: true (bundled profile) keeps a
# negation outside the brackets away from a match inside them; false lets
# it reach in, within negation_window
cases_brackets = [
    ("Heterogeneity was not assessed (I2 or Cochran's Q).", True, False, True),
    ("Heterogeneity was assessed (I2 or Cochran's Q).", True, False, False),
    ("Heterogeneity was assessed (I2 was not used).", True, True, True),
    ("Texts were coded until no new codes were derived (Braun & Clarke, 2006).", False, False, True),
]
for flag in (True, False):
    variant = {**profile, "scope_rules": {**profile["scope_rules"], "bracket_isolates_negation": flag},
               "dimensions": {**profile["dimensions"],
                              "test_measures": [{"name": "I2", "pattern": r"\bI2\b"}]}}
    if flag:
        variant["scope_rules"].pop("bracket_isolates_negation")   # true is the default
    for sentence, is_i2, when_true, when_false in cases_brackets:
        item = "I2" if is_i2 else "Braun & Clarke"
        rows = [r for r in search([sentence], variant) if r["item"] == item]
        want = when_true if flag else when_false
        if len(rows) != 1 or rows[0]["negation_suspected"] != want:
            failed += 1
            print(f"NG bracket_isolates_negation {flag}: {sentence} -> "
                  f"{[r['negation_suspected'] for r in rows]}, expected {want}")
    cases.extend(cases_brackets)
# per dimension (bracket_isolates_negation_dimensions): the measures let
# the negation in, citations keep their brackets
variant = {**profile, "scope_rules": {**profile["scope_rules"],
                                      "bracket_isolates_negation_dimensions": {"test_measures": False}},
           "dimensions": {**profile["dimensions"],
                          "test_measures": [{"name": "I2", "pattern": r"\bI2\b"}]}}
for sentence, is_i2, when_true, when_false in cases_brackets:
    item = "I2" if is_i2 else "Braun & Clarke"
    rows = [r for r in search([sentence], variant) if r["item"] == item]
    want = when_false if is_i2 else when_true
    cases.append(sentence)
    if len(rows) != 1 or rows[0]["negation_suspected"] != want:
        failed += 1
        print(f"NG bracket_isolates_negation_dimensions: {sentence} -> "
              f"{[r['negation_suspected'] for r in rows]}, expected {want}")
# a tool whose own unless rules it out is not "another tool in the
# sentence": NVivo keeps both steps of its clause (review 8)
unless_excel = {**profile, "dimensions": {**profile["dimensions"], "tools": [
    dict(it, unless=r"\bExcel\s+at\b") if it["name"] == "Excel / Spreadsheet" else it
    for it in profile["dimensions"]["tools"]]}}
sentence = "Data were extracted and coded in NVivo by staff who Excel at it."
rows = [r for r in search([sentence], unless_excel) if r["dimension"] == "tools"]
cases.append(sentence)
if [(r["item"], r["use"]) for r in rows] != [("NVivo", "analysis|data_extraction")]:
    failed += 1
    print(f"NG other tools ruled out by unless: {[(r['item'], r['use']) for r in rows]}")
# the same for a tool whose own section condition rules it out
# (sections / not_sections are checked for the other tools too, review 13)
for cond in ({"not_sections": r"\bData\s+analysis\b"}, {"sections": r"\bFunding\b"}):
    sectioned_excel = {**profile, "dimensions": {**profile["dimensions"], "tools": [
        dict(it, **cond) if it["name"] == "Excel / Spreadsheet" else it
        for it in profile["dimensions"]["tools"]]}}
    sentence = "Data were extracted and coded in NVivo, with notes kept in Excel."
    rows = [r for r in search([sentence], sectioned_excel, sections=["Data analysis"],
                              parts=["methods"])
            if r["dimension"] == "tools"]
    cases.append(sentence)
    if [(r["item"], r["use"]) for r in rows] != [("NVivo", "analysis|data_extraction")]:
        failed += 1
        print(f"NG other tools ruled out by {list(cond)[0]}: "
              f"{[(r['item'], r['use']) for r in rows]}")
# pattern_if_listed and reference_pattern follow the item's case_sensitive
from matcher import merge_uses  # noqa: E402
th = {"name": "TH", "pattern": r"\bNOTHING\b", "reference_pattern": r"\bTHEMATIC\b",
      "pattern_if_listed": r"\bTH2008\b", "case_sensitive": True}
cased = {**profile, "dimensions": {**profile["dimensions"], "test_cited": [th]}}
for refs, text, want in (("THEMATIC synthesis.", "As in TH2008.", 1),
                         ("thematic synthesis.", "As in TH2008.", 0),
                         ("THEMATIC synthesis.", "As in th2008.", 0)):
    rows = [r for r in search([text, refs], cased, parts=["methods", "references"])
            if r["item"] == "TH"]
    cases.append(text + refs)
    if len(rows) != want:
        failed += 1
        print(f"NG case_sensitive pattern_if_listed: {text} / {refs} -> {len(rows)}")
# a conflict keeps the steps of the other matches as candidates
got = merge_uses([("unassigned", "analysis|screening", "tie", "conflict"),
                  ("data_extraction", "", "same_clause:nearest", "stated")])
cases.append("merge_uses")
if got["use_candidates"] != "analysis|data_extraction|screening":
    failed += 1
    print(f"NG merge_uses conflict candidates: {got}")
# ... also when no match has a use of its own (made-up candidates)
for uses, want in (
        ([("unassigned", "analysis|screening", "a", "conflict"), ("unassigned", "analysis|writing", "b", "conflict")],
         ("analysis|screening|writing", "multiple_matches:conflict", "conflict")),
        ([("unassigned", "", "none", "none"), ("unassigned", "analysis|screening", "a", "conflict")],
         ("analysis|screening", "multiple_matches:conflict", "conflict")),
        ([("unassigned", "analysis|screening", "a", "conflict")] * 2, ("analysis|screening", "a", "conflict")),
        ([("analysis", "", "b", "context"), ("analysis", "", "a", "stated")], ("", "a", "stated"))):
    got = merge_uses(uses)
    cases.append("merge_uses")
    if (got["use_candidates"], got["use_rule"], got["use_basis"]) != want:
        failed += 1
        print(f"NG merge_uses {uses}: {got}")
# a row without a section, and a profile without stages
from matcher import assign_stage, part_kept  # noqa: E402
cases += ["part_kept", "assign_stage"]
if part_kept("tables_figures", None, ["methods"], {"figure 1"}) is not False:
    failed += 1
    print("NG part_kept without a section")
got = assign_stage(["We coded the text."], 0, "We coded the text.", "", {"dimensions": {}})
if got != ("unassigned", "", "none"):
    failed += 1
    print(f"NG assign_stage without stages: {got}")
from matcher import float_labels  # noqa: E402
for text, want in [("See Figures 3 and A1\u20133.", ["3", "A1", "A2", "A3"]), ("See Figures A1\u20133.", ["A1", "A2", "A3"]), ("See Figures 1, 3-5 and S2.", ["1", "3", "4", "5", "S2"]),
                   ("See Figures A2\u2013B1 and 7.", ["7", "A2", "B1"]), ("See Figures a1 to a3 and 2.", ["2", "A1", "A2", "A3"]), ("See Figures 1\u201390.", ["1", "90"])]:
    cases.append(text)
    got = sorted(float_labels(text))
    if got != [("figure", x) for x in want]:
        failed += 1
        print(f"NG float_labels {text}: {got}")
print(f"{len(cases) - failed}/{len(cases)} passed")
sys.exit(1 if failed else 0)
