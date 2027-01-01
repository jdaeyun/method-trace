"""Test src/rulebook.py (the rule book made from the profile and the
items) and that docs/rulebook_ts.md is up to date."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "thematic_synthesis.yaml"
ITEMS = ROOT / "annotation" / "items_ts.yaml"
checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


sys.path.insert(0, str(ROOT / "src"))
from rulebook import alternatives, item_lines, other_dimensions, profile_notes, rulebook  # noqa: E402

check("alternatives at the top level",
      alternatives(r"\bfoo\b|\bbar(s|z)\b") == [r"\bfoo\b", r"\bbar(s|z)\b"])
check("one group is split inside, keeping the word edges",
      alternatives(r"\b(foo|ba[|]r)\b") == [r"\bfoo\b", r"\bba[|]r\b"])
check("one non-capturing group is split inside too",
      alternatives(r"\b(?:foo|bar)\b") == [r"\bfoo\b", r"\bbar\b"]
      and alternatives(r"(?i:foo|bar)") == [r"(?i:foo|bar)"])
check("not split inside brackets, escapes or two groups",
      alternatives(r"[a|b]\|c") == [r"[a|b]\|c"]
      and alternatives(r"(a|b)(c|d)") == [r"(a|b)(c|d)"])

# every pattern of the profile: each alternative is a valid pattern, and
# together they match what the whole pattern matches (on made-up text)
profile = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
patterns = []


def collect(value):
    if isinstance(value, dict):
        for k, v in value.items():
            if k in ("pattern", "unless", "near", "reference_pattern", "pattern_if_listed") \
                    and isinstance(v, str):
                patterns.append(v)
            else:
                collect(v)
    elif isinstance(value, list):
        for v in value:
            collect(v)


collect(profile)
for vocab in ("tool_uses", "checking_stages"):
    for use in profile[vocab]:
        patterns += use.get("patterns") or []
for stage in profile["stages"]:
    patterns += stage["exact_patterns"] + stage.get("ordinal_patterns", [])
broken = []
for p in patterns:
    try:
        for a in alternatives(p):
            re.compile(a)
    except re.error as e:
        broken.append((p[:60], str(e)))
check(f"all {len(patterns)} profile patterns split into valid alternatives", not broken, broken[:3])
TEXTS = ["Two reviewers independently screened titles and abstracts in Covidence.",
         "Line-by-line coding was done in NVivo 12; free codes were grouped into "
         "descriptive themes.", "Studies were excluded on the basis of quality.",
         "We followed ENTREQ and PRISMA; the review was registered with PROSPERO."]
differ = [p[:60] for p in patterns for t in TEXTS
          if bool(re.search(p, t, re.I)) != any(re.search(a, t, re.I) for a in alternatives(p))]
check("alternatives match where the whole pattern matches", not differ, differ[:3])

notes = profile_notes(PROFILE.read_text(encoding="utf-8"))
check("a note above a dimension entry is found",
      any("independently screened" in n for n in notes.get(("dimensions", "checking", 0), [])),
      notes.get(("dimensions", "checking", 0)))
check("a note above a key inside an entry is found",
      any("not background" in n for n in notes.get(("dimensions", "appraisal_use", 0, "unless"), [])))
check("a note above a pattern of a word list is found",
      any("PDF text may lose" in n for n in notes.get(("stages", 0, "exact_patterns", 0), [])))
check("a note above a phrase is found",
      any("open codes" in n for n in notes.get(("stages", 0, "phrases", 3), [])))

whole = other_dimensions(
    {"dimensions": {"d": [{"name": "A"}], "old": [{"name": "B"}]}}, {},
    [{"label": "x", "match": {"dimension": "d"}}, {"label": "y", "match": {"dimension": "d"}},
     {"label": "z", "status": "retired", "match": {"dimension": "old"}}])
check("other dimensions: each once, retired items left out",
      whole.count("### `d`") == 1 and "### `old`" not in whole, whole)

_values = {"values": [dict(name="I2", pattern="I2", per_paper={"take": "first"}), dict(name="tau2", pattern="tau2")]}


def told(id="I2", **item):
    return "\n".join(item_lines(dict(id=id, label="x", status="active", **item), _values, {}))


NOT_YET = "The tool does not look for this item yet."
check("a number the profile takes out: the item says so",
      "the number `I2` of each paper (see Values taken out)" in told(kind="number") and NOT_YET not in told(kind="number"),
      told(kind="number"))
check("a number without one value per paper, or not in the profile: not looked for yet",
      NOT_YET in told(id="tau2", kind="number") and NOT_YET in told(id="k", kind="number"), told(id="tau2", kind="number"))
check("the item on eligibility: a person decides, and not \"yet\"",
      "a person decides which papers are eligible" in told(eligibility=True) and NOT_YET not in told(eligibility=True),
      told(eligibility=True))
check("a yes / no item without a match: not looked for yet", NOT_YET in told(), told())

book = rulebook(PROFILE, ITEMS)
items = yaml.safe_load(ITEMS.read_text(encoding="utf-8"))["items"]
missing = [i["label"] for i in items if i.get("status") != "retired" and f"### {i['label']}" not in book]
check("every item that is not retired has a section", not missing, missing)
check("every active item finds its rules", "Nothing in the profile matches" not in book
      and "No word list" not in book and "No stage named" not in book)
check("retired items are left out", "cites_thomas_harden" not in book)

saved = (ROOT / "docs" / "rulebook_ts.md").read_text(encoding="utf-8")
check("docs/rulebook_ts.md is up to date (python src/rulebook.py thematic_synthesis --out docs/rulebook_ts.md)",
      saved == book)

# the target trial emulation profile (draft): every item finds its rules,
# the rule book says tables are read, and docs/rulebook_tte.md is up to date
TTE_ITEMS = ROOT / "annotation" / "items_tte.yaml"
tte = rulebook(ROOT / "config" / "profiles" / "target_trial_emulation.yaml", TTE_ITEMS)
check("TTE: every active item finds its rules", "Nothing in the profile matches" not in tte
      and "No word list" not in tte and "No stage named" not in tte)
check("TTE: the rule book says cited tables are read",
      "figures and tables those parts cite" in tte and "tables are left out" not in tte)
check("docs/rulebook_tte.md is up to date",
      (ROOT / "docs" / "rulebook_tte.md").read_text(encoding="utf-8") == tte)

# the transparency profile (draft): every item finds its rules, the
# section conditions are shown, and docs/rulebook_transparency.md is up to date
TR_ITEMS = ROOT / "annotation" / "items_transparency.yaml"
tr = rulebook(ROOT / "config" / "profiles" / "transparency.yaml", TR_ITEMS)
check("transparency: every active item finds its rules", "Nothing in the profile matches" not in tr
      and "No word list" not in tr)
check("transparency: section conditions shown",
      "Only in a section whose title has" in tr and "Never in a section whose title has" in tr)
check("docs/rulebook_transparency.md is up to date",
      (ROOT / "docs" / "rulebook_transparency.md").read_text(encoding="utf-8") == tr)

# the GRADE-CERQual profile (draft): every item finds its rules, and
# docs/rulebook_cerqual.md is up to date
CQ_ITEMS = ROOT / "annotation" / "items_cerqual.yaml"
cq = rulebook(ROOT / "config" / "profiles" / "cerqual.yaml", CQ_ITEMS)
check("cerqual: every active item finds its rules", "Nothing in the profile matches" not in cq
      and "No word list" not in cq)
check("cerqual: no negation shown as none",
      "none in this profile" in cq and "leaves the row out" not in cq)
check("docs/rulebook_cerqual.md is up to date",
      (ROOT / "docs" / "rulebook_cerqual.md").read_text(encoding="utf-8") == cq)

with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp) / "new" / "book.md"     # a folder that is not there yet
    r = subprocess.run([sys.executable, str(ROOT / "src" / "cli.py"), "rulebook",
                        "thematic_synthesis", "--out", str(out)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    check("methodtrace rulebook writes the same rule book",
          r.returncode == 0 and out.read_text(encoding="utf-8") == book, r.stderr[-500:])

# phrases are shown as written, with their pattern
with tempfile.TemporaryDirectory() as tmp:
    data = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
    entreq = next(e for e in data["dimensions"]["guidelines"] if e["name"] == "ENTREQ")
    entreq["phrases"] = ["transparency in reporting"]
    entreq["unless_phrases"] = ["not ... ENTREQ"]
    path = Path(tmp) / "p.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    phrased = rulebook(path, ITEMS)
check("phrases are shown with their pattern",
      "phrase `transparency in reporting` = `\\btransparency[" in phrased
      and "phrase `not ... ENTREQ`" in phrased, phrased[phrased.find("### ENTREQ"):][:1500])

from rulebook import code  # noqa: E402
for text, want in (("a", "`a`"), ("a`b", "`` a`b ``"), ("a``b", "``` a``b ```")):
    check(f"code() fence longer than any backtick run in {text!r}", code(text) == want, code(text))

# a single phrase written as a string (phrases.py allows it) is one phrase
with tempfile.TemporaryDirectory() as tmp:
    data = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
    entreq = next(e for e in data["dimensions"]["guidelines"] if e["name"] == "ENTREQ")
    entreq["phrases"] = "transparency in reporting"
    path = Path(tmp) / "p.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    one = rulebook(path, ITEMS)
check("a phrase given as a string is shown whole",
      "phrase `transparency in reporting`" in one)

# without --items the profile's own items file is used; another method's
# items file is refused
from errors import MethodTraceError  # noqa: E402
tte_default = rulebook(ROOT / "config" / "profiles" / "target_trial_emulation.yaml")
check("TTE rule book without --items uses items_tte.yaml", tte_default == tte)
check("TTE rule book has no empty Tools or Other use words sections",
      "## Tools" not in tte and "## Other use words" not in tte)
check("TTE rule book: group titles from the items file", "## Target trial protocol" in tte)
try:
    rulebook(ROOT / "config" / "profiles" / "target_trial_emulation.yaml", ITEMS)
    refused = False
except MethodTraceError as e:
    refused = "does not fit" in str(e)
check("TTE profile with the thematic synthesis items is refused", refused)

# items may name a tool, or all tools, without a use; a stage may have no name
from rulebook import stage_lines  # noqa: E402
_item = {"id": "x", "label": "X", "status": "active"}
for match, want in (({}, "Any tool (see Tools)."), ({"item": "NVivo"}, "`NVivo` (see Tools)."),
                    ({"use": "analysis"}, "Any tool (see Tools) whose use is `analysis`."),
                    ({"item": "NVivo", "use": "analysis"}, "`NVivo` (see Tools) whose use is `analysis`.")):
    lines = item_lines(dict(_item, match=dict(match, dimension="tools")), {"dimensions": {"tools": []}}, {})
    check(f"rule book of a tool item with {sorted(match) or 'the dimension only'}", want in lines, lines)
_lines = stage_lines({"stages": [{"id": "first"}, {"id": "s2", "name": "second"}]}, {}, "first")
check("rule book of a stage without a name: found by its id", "- Matches (case ignored), any of:" in _lines, _lines)

# the last chapters
_items = [{"id": "t", "match": {"dimension": "tools"}}, {"id": "h", "match": {"dimension": "halls"}}]
_profile = {"dimensions": {"tools": [{"name": "Lamp", "pattern": "lamp"}], "halls": [{"name": "Oak", "pattern": "oak"}]}}
_lines = other_dimensions(_profile, {}, _items)
check("an item for all tools does not list the tools a second time",
      "### `halls`" in _lines and "### `tools`" not in _lines and "**Lamp**" not in _lines, _lines)
check("no chapter Other dimensions without a dimension in it", other_dimensions(_profile, {}, _items[:1]) == [])
with tempfile.TemporaryDirectory() as _d:
    _bad = Path(_d) / "bad.yaml"
    _bad.write_text("dimensions: [a", encoding="utf-8")
    try:
        _said = rulebook(_bad)
    except MethodTraceError as error:
        _said = str(error)
check("a profile that is no YAML is refused with its file name", "bad.yaml" in _said, _said)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
