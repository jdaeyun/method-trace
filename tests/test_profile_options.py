"""Test src/profile_options.py: option names, defaults and checks."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from errors import MethodTraceError  # noqa: E402
from matcher import load_profile  # noqa: E402
from profile_options import SCOPE_RULES, check_options, scope_rule  # noqa: E402
from run import resolve_profile  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(ok)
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
bundled = load_profile(resolve_profile("thematic_synthesis"))
check("the bundled profile passes", not refused(bundled))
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
    bad.write_text(Path(resolve_profile("thematic_synthesis")).read_text(encoding="utf-8")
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

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
