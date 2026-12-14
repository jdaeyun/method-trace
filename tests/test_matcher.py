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
    if ok and "negation" in case:
        ok = all(r["negation_suspected"] == case["negation"] for r in rows)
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
print(f"{len(cases) - failed}/{len(cases)} passed")
sys.exit(1 if failed else 0)
