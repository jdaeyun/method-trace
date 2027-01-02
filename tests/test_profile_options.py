"""Test src/profile_options.py: option names, defaults and checks."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from errors import MethodTraceError  # noqa: E402
from matcher import load_profile, search  # noqa: E402
from paper import Paper  # noqa: E402
from profile_options import SCOPE_RULES, check_options, reads_only_methods, scope_rule  # noqa: E402
from run import resolve_profile  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def refused(profile):
    try:
        check_options(profile)
    except ValueError:
        return True
    return False


# defaults: a profile without the key, or without scope_rules at all
check("defaults when scope_rules is missing",
      scope_rule({}, "clause_delimiters") == [] and scope_rule({}, "generic_window") == 2
      and scope_rule({}, "coordination_window") == 8
      and scope_rule({}, "bracket_isolates_negation") is True
      and scope_rule({}, "bracket_keeps_clause") is False
      and scope_rule({}, "negation_breaks") is None)
check("a value in the profile wins",
      scope_rule({"scope_rules": {"generic_window": 5}}, "generic_window") == 5)
try:
    scope_rule({"scope_rules": {}}, "lookback_sentences")
    required = False
except KeyError:
    required = True
check("lookback_sentences has no default", required)
try:
    scope_rule({}, "no_such_rule")
    unknown_read = False
except KeyError:
    unknown_read = True
check("reading an unknown rule is an error in the code", unknown_read)

# checks
bundled = load_profile(ROOT / "tests/profiles/thematic_synthesis.yaml")
check("the thematic synthesis profile passes", not refused(bundled))
check("its scope_rules are all known", set(bundled["scope_rules"]) <= set(SCOPE_RULES),
      set(bundled["scope_rules"]) - set(SCOPE_RULES))
check("an unknown scope_rules key is refused (a typo would be ignored otherwise)",
      refused({"scope_rules": {"clause_delimiter": [";"]}}))
check("table_text other than rows / cells is refused", refused({"table_text": "words"}))
check("pdf_reading: unknown key refused", refused({"pdf_reading": {"ocr": True}}))
check("pdf_reading: non-boolean refused", refused({"pdf_reading": {"superscripts": "yes"}}))
check("bracket_isolates_negation_dimensions: unknown dimension refused",
      refused({"dimensions": {"tools": []},
               "scope_rules": {"bracket_isolates_negation_dimensions": {"measures": False}}}))
check("bracket_isolates_negation_dimensions: stages and known dimensions pass",
      not refused({"dimensions": {"tools": []},
                   "scope_rules": {"bracket_isolates_negation_dimensions":
                                   {"tools": False, "stages": True}}}))

with tempfile.TemporaryDirectory() as tmp:
    bad = Path(tmp) / "bad.yaml"
    bad.write_text((ROOT / "tests/profiles/thematic_synthesis.yaml").read_text(encoding="utf-8")
                   .replace("scope_rules:\n", "scope_rules:\n  lookback_sentence: 1\n", 1),
                   encoding="utf-8")
    try:
        load_profile(bad)
        message = ""
    except MethodTraceError as e:
        message = str(e)
    check("load_profile refuses it with the file and the key named",
          "bad.yaml" in message and "lookback_sentence" in message, message)

for bad in (-1, "2", True, 1.5):
    check(f"lookback_sentences {bad!r} refused",
          refused({"scope_rules": {"lookback_sentences": bad, "lookahead_sentences": 1}}))
check("lookahead_sentences 0 accepted",
      not refused({"scope_rules": {"lookback_sentences": 0, "lookahead_sentences": 0}}))

# entry parts / not_parts (review 10): part names only, and they work
check("entry parts with a wrong part name are refused",
      refused({"dimensions": {"d": [{"name": "x", "pattern": "a", "parts": ["method"]}]}}))
check("entry not_parts that is not a list is refused",
      refused({"dimensions": {"d": [{"name": "x", "pattern": "a", "not_parts": "results"}]}}))
check("entry parts that is an empty list is refused (it would mean every part)",
      refused({"dimensions": {"d": [{"name": "x", "pattern": "a", "parts": []}]}}))
check("entry not_parts that is an empty list is refused",
      refused({"dimensions": {"d": [{"name": "x", "pattern": "a", "not_parts": []}]}}))
from matcher import search, in_parts  # noqa: E402
from types import SimpleNamespace  # noqa: E402
_paper = SimpleNamespace(parts=["unknown", "methods", ""])
check("in_parts: the part 'unknown' is a part like the others; no part is kept",
      [in_parts({"parts": ["methods"]}, _paper, i) for i in range(3)] == [False, True, True]
      and in_parts({"parts": ["methods"]}, SimpleNamespace(parts=None), 0))
_prof = dict(load_profile(ROOT / "config/profiles/transparency.yaml"), dimensions={"d": [{"name": "only methods", "pattern": "grant", "parts": ["methods"]},
                              {"name": "not intro", "pattern": "grant",
                               "not_parts": ["introduction"]}]})
_rows = search(["A grant paid.", "A grant paid.", "A grant paid."], _prof,
               parts=["methods", "introduction", "back_matter"], sections=["M", "I", "B"])
_got = sorted((r["part"], r["item"]) for r in _rows)
check("entry parts and not_parts keep rows to the right parts",
      _got == [("back_matter", "not intro"), ("methods", "not intro"),
               ("methods", "only methods")], _got)

# PDF reading options: two are on unless the profile turns them off
from profile_options import reading_option  # noqa: E402
check("captionless_tables and heading_numbers are on by default, reading_order is not",
      [reading_option({}, n) for n in ("captionless_tables", "heading_numbers", "reading_order")]
      == [True, True, False])
check("... and can be turned off", not reading_option({"captionless_tables": False}, "captionless_tables"))

# a profile that cannot be used is refused when it is loaded, with the file
# and the place, not while papers are read
import yaml  # noqa: E402
GOOD = {"dimensions": {"halls": [{"name": "Lamp", "pattern": "lamps?"}]}, "negation_pattern": "not",
        "scope_rules": {"lookback_sentences": 1, "lookahead_sentences": 1}}


def message_of(text):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "mine.yaml"
        path.write_text(text if isinstance(text, str) else yaml.safe_dump(text), encoding="utf-8")
        try:
            load_profile(path)
            return ""
        except MethodTraceError as error:
            return str(error) if str(path) in str(error) else f"no file named: {error}"


def entry(**keys):
    return dict(GOOD, dimensions={"halls": [dict({"name": "Lamp", "pattern": "lamps?"}, **keys)]})


check("a small profile is loaded", message_of(GOOD) == "", message_of(GOOD))
for name, text, want in (
        ("an empty file", "", "must be a mapping"),
        ("a list", "- a\n- b\n", "must be a mapping"),
        ("broken YAML", "dimensions: [a\nb: c", "line 2"),
        ("dimensions as a list", dict(GOOD, dimensions=["a"]), "dimensions must be a mapping"),
        ("scope_rules as a list", dict(GOOD, scope_rules=["a"]), "scope_rules must be a mapping"),
        ("a dimension that is no list", dict(GOOD, dimensions={"halls": "lamp"}), "halls must be a list"),
        ("an entry that is no mapping", dict(GOOD, dimensions={"halls": ["lamp"]}), "halls, entry 1"),
        ("an entry without a name", dict(GOOD, dimensions={"halls": [{"pattern": "a"}]}), "mapping with name"),
        ("a stage without an id", dict(GOOD, stages=[{"name": "First"}]), "stages, entry 1: must be a mapping with id"),
        ("no negation_pattern", {k: v for k, v in GOOD.items() if k != "negation_pattern"}, "no negation_pattern"),
        ("no lookback_sentences", dict(GOOD, scope_rules={"lookahead_sentences": 1}), "no scope_rules.lookback_sentences"),
        ("ordinal_patterns without ordinal_context", dict(GOOD, stages=[{"id": "s", "ordinal_patterns": ["step 1"]}]),
         "no ordinal_context"),
        ("a bad pattern", entry(pattern="(lamp"), "dimension halls, Lamp: pattern: not a valid pattern"),
        ("a bad near", entry(near="(lamp"), "dimension halls, Lamp: near: not a valid pattern"),
        ("a bad unless_list", entry(unless_list={"pattern": "[a"}), "Lamp: unless_list: not a valid pattern"),
        ("an unless_list without a pattern", entry(unless_list={"min": 3}), "unless_list must be a mapping with pattern"),
        ("a pattern that is no text", entry(unless=5), "Lamp: unless: not a valid pattern"),
        ("a bad pattern of a stage", dict(GOOD, stages=[{"id": "s", "exact_patterns": ["ok", "a)"]}]),
         "stage s: exact_patterns: not a valid pattern"),
        ("patterns of a stage that are no list", dict(GOOD, stages=[{"id": "s", "exact_patterns": "step"}]),
         "stage s: exact_patterns must be a list"),
        ("a bad use word", dict(GOOD, tool_uses=[{"id": "u", "patterns": ["*a"]}]), "tool_uses, u: patterns: not a valid"),
        ("a use without words", dict(GOOD, tool_uses=[{"id": "u"}]), "tool_uses, u: no patterns"),
        ("a bad negation_pattern", dict(GOOD, negation_pattern="(not"), "negation_pattern: not a valid pattern"),
        ("a bad pattern of a section", dict(GOOD, dimension_sections={"halls": "(a"}), "dimension_sections, halls: not a valid"),
        ("negation_breaks as text", dict(GOOD, scope_rules=dict(GOOD["scope_rules"], negation_breaks=", but ")),
         "scope_rules.negation_breaks must be a list"),
        ("a bad pattern of scope_rules", dict(GOOD, scope_rules=dict(GOOD["scope_rules"], agent_breaks="(by")),
         "scope_rules.agent_breaks: not a valid pattern"),
        ("parts of a value as text", dict(GOOD, values=[{"name": "I2", "pattern": "I2", "parts": "results"}]),
         "values / I2: parts must be a non-empty list"),
        ("a pattern of a value that is no text", dict(GOOD, values=[{"name": "I2", "pattern": 5}]),
         "values I2: pattern must be text (got 5)"),
        ("a pattern that is no text, with phrases", entry(pattern=5, phrases=["lamp"]), "Lamp: a pattern must be text (got 5)"),
        ("a pattern that is false, with phrases", entry(pattern=False, phrases=["lamp"]), "Lamp: a pattern must be text (got False)"),
        ("an empty list as a pattern, with phrases", entry(pattern=[], phrases=["lamp"]), "Lamp: a pattern must be text (got [])"),
        ("patterns of a stage that are no list, with phrases",
         dict(GOOD, stages=[{"id": "s", "exact_patterns": "step", "phrases": ["first step"]}]),
         "stage s: exact_patterns must be a list"),
        ("patterns of a use that are no list, with phrases",
         dict(GOOD, tool_uses=[{"id": "u", "patterns": "step", "phrases": ["first step"]}]), "u: patterns must be a list"),
        ("a value that is no mapping", dict(GOOD, values=["I2"]), "values, entry 1")):
    said = message_of(text)
    check(f"{name} is refused when the profile is loaded", want in said, said)
# words that are plain text, not patterns, may have any sign
check("a clause delimiter and a negation break may be a bracket",
      message_of(dict(GOOD, scope_rules=dict(GOOD["scope_rules"], clause_delimiters=["("], negation_breaks=["("]))) == "")

# a profile without a version
_got = search(Paper(["The Lamp was lit."]), {k: v for k, v in GOOD.items() if k != "version"})
check("a profile without a version gives hits, with an empty profile_version",
      [(r["item"], r["profile_version"]) for r in _got] == [("Lamp", "")], _got)

# which profiles are left with the text before the first heading
for _parts, _want in ((["methods", "unknown"], True), (["methods"], True), (["methods", "results"], False),
                      (["methods", "back_matter"], False), (["results"], False), (None, False)):
    check(f"reads only the Methods: {_parts}", reads_only_methods({"include_parts": _parts}) is _want)

# the items file a profile names: beside the profile first, then a bundled one
from batch import batch as _batch  # noqa: E402
from run import choose_items  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    for folder in ("own", "plain"):
        (tmp / folder).mkdir()
        (tmp / folder / "lamps.yaml").write_text(
            "profile_name: Lamps\nversion: '1'\nitems: items_transparency.yaml\ninclude_parts: [methods]\n"
            "scope_rules: {lookback_sentences: 0, lookahead_sentences: 0}\n"
            "negation_pattern: '\\bno\\b'\ndimensions:\n  lamps:\n    - name: Lantern\n      phrases: [lantern]\n", encoding="utf-8")
    own = tmp / "own" / "items_transparency.yaml"
    own.write_text("version: '1'\nitems:\n- id: lantern\n  label: Lantern\n  match: {dimension: lamps}\n  status: active\n", encoding="utf-8")
    (tmp / "a.xml").write_text("<article><body><sec sec-type='methods'><title>Methods</title><p>A lantern was lit.</p></sec></body></article>",
                               encoding="utf-8")
    _batch(tmp / "own" / "lamps.yaml", [tmp / "a.xml"], tmp / "out", log=None)
    table = (tmp / "out" / "paper_item_table.csv").read_text(encoding="utf-8-sig").split()
    check("items file: the one beside the profile, before a bundled one of the same name", table == ["paper_id,lantern", "a,1"], table)
    lamps = load_profile(tmp / "plain" / "lamps.yaml")
    try:
        choose_items(None, lamps, folder=tmp / "plain")
        said = ""
    except MethodTraceError as e:
        said = str(e)
    check("items file: none beside the profile, the bundled one (which does not fit this profile)", "does not fit" in said, said)
    check("items file: one that is given comes before the one beside the profile",
          choose_items(str(own), lamps, folder=tmp / "plain") == own)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
