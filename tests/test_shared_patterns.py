"""Patterns written as lists, and pieces that patterns share (src/shared_patterns.py)."""
import re
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from errors import MethodTraceError  # noqa: E402
from matcher import load_profile, search  # noqa: E402
from profile_options import patterns  # noqa: E402
from rulebook import rulebook  # noqa: E402
from shared_patterns import join_patterns, one_pattern, top_level  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(ok)
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def refused(call, *words):
    """Whether the call raises an error that has the words."""
    try:
        call()
    except (ValueError, MethodTraceError) as e:
        return all(w in str(e) for w in words) or str(e)
    return "not refused"


# --- one pattern ---

PIECES = {"request": r"\bon\s+request\b", "places": ["Dryad", "Zenodo"],
          "deep": r"in ({{places}})", "loop": "a{{pool}}", "pool": "b{{loop}}"}
for name, value, want in (
        ("text stays as it is", r"\ba|b\b", r"\ba|b\b"),
        ("a list: its members with | between them", [r"\ba\b", "b(c|d)"], r"\ba\b|b(c|d)"),
        ("a list of one", ["a"], "a"),
        ("a piece", "{{request}}.*$", r"\bon\s+request\b.*$"),
        ("a piece in a list", ["x", "{{request}}"], r"x|\bon\s+request\b"),
        ("a piece with alternatives alone", "{{places}}", "Dryad|Zenodo"),
        ("a piece with alternatives in brackets", r"\b({{places}})\b", r"\b(Dryad|Zenodo)\b"),
        ("a piece with alternatives in a look-ahead", "^(?!{{places}})", "^(?!Dryad|Zenodo)"),
        ("a piece with alternatives in a named group", "(?P<p>{{places}})", "(?P<p>Dryad|Zenodo)"),
        ("a piece with alternatives among others", "(a|{{places}}|b)", "(a|Dryad|Zenodo|b)"),
        ("a piece that names a piece", "x {{deep}} y", "x in (Dryad|Zenodo) y"),
        ("two pieces side by side", "{{request}}{{deep}}", r"\bon\s+request\bin (Dryad|Zenodo)"),
        ("counts in braces are no names", r"\d{2}\{{2}", r"\d{2}\{{2}")):
    got = one_pattern(value, PIECES)
    check(name, got == want, got)

for name, value, words in (
        ("an unknown name", "{{nothing}}", ["{{nothing}} is not in shared_patterns", "request"]),
        ("a piece that names itself", "{{loop}}", ["names itself"]),
        ("alternatives with a word before", "in {{places}}", ["({{places}})", "brackets"]),
        ("alternatives with a word after", "{{places}} data", ["({{places}})", "brackets"]),
        ("alternatives after a bracket that is only a sign", r"\({{places}}", ["brackets"]),
        ("alternatives after a | that is only a sign", r"\|{{places}}", ["brackets"]),
        ("an empty text in a list", ["a", ""], ["must hold text"]),
        ("a piece with * after it", "{{request}}*", ["'*'", "brackets"]),
        ("a piece with a count after it", "{{request}}{2}", ["'{'", "brackets"]),
        ("a name with spaces", "{{ request }}", ["no spaces"]),
        ("an empty list", [], ["empty list"]),
        ("a list in a list", ["a", ["b"]], ["must hold text"]),
        ("a word that YAML reads as something else", yaml.safe_load("[AGREE, NO]"), ["must hold text", "False"]),
        ("a number", 5, ["text or a list"])):
    got = refused(lambda: one_pattern(value, PIECES), *words)
    check(f"refused: {name}", got is True, got)

check("\"|\" outside brackets, classes and escapes", top_level(r"a|(b|c)|[|]|\||d") == [1, 7, 11, 14],
      top_level(r"a|(b|c)|[|]|\||d"))

# --- a whole profile ---

HEAD = """
profile_name: Halls
version: "1"
shared_patterns:
  # the sign of a hall
  hall: ['\\bhalls?\\b', '\\btheatres?\\b']
scope_rules: {lookback_sentences: 0, lookahead_sentences: 0, allow_heading_scope: false,
              clause_delimiters: [";"], negation_window: 5, agent_breaks: ['\\bwe\\b', 'the\\s+({{hall}})']}
"""
LISTS = HEAD + """
negation_pattern: ['\\bno\\b', '\\bnot\\b']
dimension_sections:
  size: ['^Results', '^{{hall}}']
dimensions:
  size:
    - name: Hall
      pattern:
        # "a concert hall"
        - '\\bconcert\\s+({{hall}})'
        - '{{hall}}'
      unless: ['\\bold\\b', '\\bruined\\b']
      near: ['\\bseats?\\b']
      unless_list: {min: 3, pattern: ['({{hall}})', 'school']}
tool_uses:
  - id: play
    patterns: ['\\bplay', '{{hall}}']
    object_lead: ['a', 'b']
stages:
  - id: first
    exact_patterns: ['\\bfirst\\s+({{hall}})']
values:
  - name: seats
    pattern: ['\\bseats\\b', '\\bplaces\\b']
"""
LINES = """
profile_name: Halls
version: "1"
scope_rules: {lookback_sentences: 0, lookahead_sentences: 0, allow_heading_scope: false,
              clause_delimiters: [";"], negation_window: 5,
              agent_breaks: '\\bwe\\b|the\\s+(\\bhalls?\\b|\\btheatres?\\b)'}
negation_pattern: '\\bno\\b|\\bnot\\b'
dimension_sections:
  size: '^Results|^\\bhalls?\\b|\\btheatres?\\b'
dimensions:
  size:
    - name: Hall
      pattern: '\\bconcert\\s+(\\bhalls?\\b|\\btheatres?\\b)|\\bhalls?\\b|\\btheatres?\\b'
      unless: '\\bold\\b|\\bruined\\b'
      near: '\\bseats?\\b'
      unless_list: {min: 3, pattern: '(\\bhalls?\\b|\\btheatres?\\b)|school'}
tool_uses:
  - id: play
    patterns: ['\\bplay', '\\bhalls?\\b|\\btheatres?\\b']
    object_lead: 'a|b'
stages:
  - id: first
    exact_patterns: ['\\bfirst\\s+(\\bhalls?\\b|\\btheatres?\\b)']
values:
  - name: seats
    pattern: '\\bseats\\b|\\bplaces\\b'
"""
# ("^{{hall}}" has a sign beside the piece: brackets)
got = refused(lambda: join_patterns(yaml.safe_load(LISTS)), "dimension_sections, size", "({{hall}})")
check("the message names the place", got is True, got)
LISTS = LISTS.replace("'^{{hall}}'", "'^({{hall}})'")
LINES = LINES.replace("|^\\bhalls?\\b|\\btheatres?\\b'", "|^(\\bhalls?\\b|\\btheatres?\\b)'")
source = yaml.safe_load(LISTS)
check("every key: the same profile as with patterns in one line", join_patterns(source) == yaml.safe_load(LINES),
      join_patterns(source))
check("the profile given is not changed", source == yaml.safe_load(LISTS))
check("a profile without lists and pieces is read as it is", join_patterns(yaml.safe_load(LINES)) == yaml.safe_load(LINES))

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "halls.yaml"

    def loaded(text):
        path.write_text(text, encoding="utf-8")
        return load_profile(path)

    lists, lines = loaded(LISTS), loaded(LINES)
    check("load_profile: the same patterns", patterns(lists) == patterns(lines))
    sentences = ["The concert hall has 90 seats.", "The old hall has 90 seats.", "The theatre is red."]
    found = [h["match"] for h in search(sentences, lists) if h["dimension"] == "size"]
    check("the lists work in the matcher", found == ["concert hall"], found)
    phrased = loaded(LISTS.replace("      near:", "      phrases: [music room]\n      near:"))
    pattern = phrased["dimensions"]["size"][0]["pattern"]
    check("phrases beside a list", all(re.search(pattern, t) for t in ("music room", "concert hall")), pattern)

    for name, old, new, words in (
            ("a piece that no pattern names is checked too", "scope_rules:", "  lost: '{{x}}'\nscope_rules:",
             ["shared_patterns, lost", "{{x}}"]),
            ("shared_patterns that is a list", "shared_patterns:\n  # the sign of a hall\n  hall: [", "shared_patterns: [",
             ["shared_patterns must be a mapping"]),
            ("a name with a sign", "  hall: [", "  the-hall: [", ["letters, digits and _"]),
            ("an unknown name in an entry", "'{{hall}}'\n      unless", "'{{room}}'\n      unless",
             ["halls.yaml", "dimension size, Hall: pattern", "{{room}}"]),
            ("a list that is no valid pattern", "'\\bruined\\b'", "'(ruined'", ["dimension size, Hall: unless", "not a valid pattern"])):
        check(f"(the text to replace is there: {name})", LISTS.count(old) == 1, LISTS.count(old))
        got = refused(lambda: loaded(LISTS.replace(old, new)), *words)
        check(f"refused: {name}", got is True, got)

    # the rule book shows the members as written, with their comments, and the pieces
    items = Path(tmp) / "items.yaml"
    items.write_text("version: '1'\nitems:\n  - {id: hall, label: Hall, status: active, "
                     "match: {dimension: size, item: Hall}}\n", encoding="utf-8")
    path.write_text(LISTS, encoding="utf-8")
    book = rulebook(path, items)
    for name, line in (("a member with its comment", "- `\\bconcert\\s+({{hall}})` (\"a concert hall\")"),
                       ("a piece alone has the comment of the piece", "- `{{hall}}` (the sign of a hall)"),
                       ("the pieces have a chapter", "### `{{hall}}`"),
                       ("the alternatives of a piece", "- `\\btheatres?\\b`"),
                       ("a list for the whole profile", "- `\\bnot\\b`"),
                       ("a list for a dimension's sections", "- `^({{hall}})`")):
        check(f"rule book: {name}", line in [x.strip() for x in book.splitlines()], book)

check("a closing bracket that comes first in a class is a member of it",
      [top_level(p) for p in ("[]a|b]", "[^]a|b]", "[]]|a", "[^]]|a", "[a]|b", "(a|[])|])|c")] == [[], [], [3], [4], [3], [9]],
      [top_level(p) for p in ("[]a|b]", "[^]a|b]", "[]]|a", "[^]]|a", "[a]|b", "(a|[])|])|c")])
for where, holder in (("negation_pattern", lambda p: p), ("unless", lambda p: p["dimensions"]["size"][0]),
                      ("pattern", lambda p: p["values"][0]), ("agent_breaks", lambda p: p["scope_rules"]),
                      ("object_lead", lambda p: p["tool_uses"][0])):
    profile = {"dimensions": {"size": [{"name": "Hall", "pattern": "hall"}]}, "scope_rules": {},
               "values": [{"name": "rows", "pattern": "rows"}], "tool_uses": [{"id": "x", "patterns": ["a"]}]}
    holder(profile)[where] = []
    try:
        join_patterns(profile)
        said = "not refused"
    except ValueError as e:
        said = str(e)
    check(f"an empty list is refused, and not left out: {where}", where in said and "an empty list" in said, said)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
