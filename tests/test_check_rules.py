"""`methodtrace check` (src/check_rules.py): the examples of an items file and
of a profile's comments, tried on the rules; and the two files printed in
docs/rules_with_ai.md.

    python tests/test_check_rules.py
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "src" / "cli.py"
sys.path.insert(0, str(ROOT / "src"))
from check_rules import check_rules, comment_examples, in_comment  # noqa: E402
from errors import MethodTraceError  # noqa: E402
from rulebook import rulebook  # noqa: E402

checks = []


def check(name, ok, got=""):
    checks.append(ok)
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {got}"))


def run(*args):
    done = subprocess.run([sys.executable, str(CLI), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return done.returncode, done.stdout + done.stderr


PROFILE = r"""
profile_name: Halls
version: "1"
items: items.yaml
include_parts: [methods, results, back_matter]
scope_rules: {lookback_sentences: 1, lookahead_sentences: 0, negation_window: 5}
negation_pattern: '\b(no|not)\b'
shared_patterns:
  # "hall", "theatres" (not "shallow")
  place: ['\bhalls?\b', '\btheatres?\b']
dimensions:
  size:
    # a hall with "seats" in the text
    - name: Seats
      pattern:
        # "the hall has 90 seats" (not "the hall has a roof")
        - '({{place}})\s+has\s+\d+\s+seats'
        # a word for it: "capacity"
        - '\bcapacity\b'
      unless: '\bformer\b'
    - name: Size section
      sections: '^Size$'
      pattern: '\w'
    - name: Named
      near: '\bbuilt\b'
      phrases:
        # "music rooms"
        - music room*
      not_parts: [results]
  owner:
    - name: Owner
      pattern: '\bowned\b'
values:
  - name: rows
    phrases: [rows]
    window: 3
    per_paper: {take: first, order: [results, methods], within: [1, 100]}
"""
ITEMS = """
version: "1"
items:
- id: size
  label: Size
  status: active
  match: {dimension: size}
  examples:
    counted:
    - The hall has 90 seats.
    - It was built in 1900. The music room is small.
    - It is no barn. The hall has 90 seats.
    - {text: Large., section: Size}
    - {text: The capacity is 90., section: Results}
    not_counted:
    - The former hall has 90 seats.
    - The hall has 90 seats, not 80.
    - {text: The hall has 90 seats., part: introduction}
    - {text: The hall has 90 seats., section: Introduction}
    - {text: It was built in 1900. The music room is small., part: results}
- id: rows
  label: Rows
  kind: number
  status: active
  examples:
    counted:
    - {text: "There are rows: 12.", value: 12}
    - {text: "Rows = 7.5", value: 7.5, part: methods}
    not_counted:
    - "There are rows: 500."
    - {text: "There are rows: 12.", part: introduction}
- id: owner
  label: Owner
  status: active
  match: {dimension: owner}
- id: roof
  label: Roof
  status: draft
  examples: {counted: [The roof is flat.]}
- id: old
  label: Old
  status: retired
  examples: {counted: [x]}
"""

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)

    def tried(profile=PROFILE, items=ITEMS):
        (folder / "halls.yaml").write_text(profile, encoding="utf-8")
        (folder / "items.yaml").write_text(items, encoding="utf-8")
        return check_rules(folder / "halls.yaml")

    def changed(old, new, text):
        """The text with one thing changed, which must be there once."""
        check(f"(there once: {old[:50]!r})", text.count(old) == 1, text.count(old))
        return text.replace(old, new)

    lines, wrong = tried()
    check("examples that come out as wanted: none is wrong", wrong == 0, lines)
    check("... and the report counts them", lines == [
        "halls.yaml with items.yaml", "", "size: 10 of 10 examples as wanted", "rows: 4 of 4 examples as wanted",
        "roof: examples not tried, as the tool does not look for this item yet", "without examples: owner", "",
        "comments of the profile: 7 of 7 examples as wanted"], lines)
    check("the command says the same, with exit status 0", run("check", folder / "halls.yaml") == (0, "\n".join(lines) + "\n"),
          run("check", folder / "halls.yaml"))

    # examples that do not come out as wanted: each says what is wrong, and why
    for name, old, new, wanted in (
            ("a sentence that does not count", "    - The hall has 90 seats.\n", "    - The former hall has 90 seats.\n",
             ["size: 9 of 10 examples", "NG  does not count, and should:", 'left out by "former" (unless)']),
            ("a sentence that counts", "    - The former hall has 90 seats.", "    - The large hall has 90 seats.",
             ["size: 9 of 10 examples", "NG  counts, and should not:", 'size > Seats: "hall has 90 seats" - hit']),
            ("a negated sentence", "    - {text: Large., section: Size}", "    - The capacity is not known.",
             ["NG  does not count, and should:", 'hit, negated by "not"']),
            ("a part the profile does not read", "section: Results}", "section: Discussion}",
             ["NG  does not count, and should:", "(part discussion, section \"Discussion\")", "include_parts"]),
            ("a section that is missing", "{text: Large., section: Size}", "Large.", ["give the example a section"]),
            ("another number", "value: 12}", "value: 13}", ["rows: 3 of 4 examples", "NG  gives 12, and should give 13:"]),
            ("no number", "{text: \"There are rows: 12.\", value: 12}", "{text: \"There are rows: 500.\", value: 500}",
             ["NG  gives no number, and should give 500:"]),
            ("a number where none is wanted", "    - \"There are rows: 500.\"", "    - \"There are rows: 50.\"",
             ["NG  gives 50, and should give none:"])):
        lines, wrong = tried(items=changed(old, new, ITEMS))
        report = "\n".join(lines)
        check(f"{name}: one is wrong, and the report says why", wrong == 1 and all(w in report for w in wanted), report)
    lines, wrong = tried(profile=changed('# "the hall has 90 seats" (not "the hall has a roof")', '# "the hall is large" (not "a hall has 5 seats")',
                                         PROFILE))
    check("wrong examples in a comment: both are named, with their place", wrong == 2 and lines[-2:] == [
        '  NG  dimensions > size > 1 > pattern > 1: does not find "the hall is large"',
        '  NG  dimensions > size > 1 > pattern > 1: finds "a hall has 5 seats"'], lines)
    code, said = run("check", folder / "halls.yaml")
    check("the command then ends with exit status 1", code == 1 and 'finds "a hall has 5 seats"' in said, (code, said))

    # a sentence without a place counts if it counts in one part, and the reason is given for that part
    only_results = changed("pattern: '\\bowned\\b'", "pattern: '\\bowned\\b'\n      parts: [results]", PROFILE)
    owner = "  match: {dimension: owner}\n"
    lines, wrong = tried(only_results, changed(owner, owner + "  examples: {counted: [The city owned it.]}\n", ITEMS))
    check("a sentence that counts in the second part only: counts", wrong == 0 and "owner: 1 of 1 examples as wanted" in lines, lines)
    lines, wrong = tried(only_results, changed(owner, owner + "  examples: {not_counted: [The city owned it.]}\n", ITEMS))
    report = "\n".join(lines)
    check("... and the reason is given for that part", wrong == 1 and "(part results)" in report and "(part methods)" not in report, report)
    lines, wrong = tried(profile=changed("    window: 3\n", "    window: 3\n    not_parts: [results]\n", PROFILE))
    check("a number that is read in the second part only: found", wrong == 0 and "rows: 4 of 4 examples as wanted" in lines, lines)
    lines, wrong = tried(items=changed("  kind: number\n  status: active", "  kind: number\n  status: draft", ITEMS))
    check("a number item that is not active: not tried", wrong == 0 and
          "rows: examples not tried, as the tool does not look for this item yet" in lines, lines)
    tried()
    (folder / "other.yaml").write_text(changed("    - The hall has 90 seats.\n", "    - The hall is large.\n", ITEMS), encoding="utf-8")
    code, said = run("check", folder / "halls.yaml", "--items", folder / "other.yaml")
    check("--items: another items file", code == 1 and "halls.yaml with other.yaml" in said and "The hall is large." in said, (code, said))

    # examples that are written in another way
    for name, old, new, wanted in (
            ("another key", "    not_counted:\n    - The former", "    wrong:\n    - The former", ["item size: examples takes counted and not_counted"]),
            ("text in place of a list", "examples: {counted: [The roof is flat.]}", "examples: {counted: The roof is flat.}",
             ["item roof: examples, counted: must be a list"]),
            ("a sentence with a colon and no quotes", "    - The hall has 90 seats.\n", "    - The hall: it has 90 seats.\n",
             ["item size: examples, counted 1", "needs quotes"]),
            ("an empty sentence", "    - The hall has 90 seats.\n", "    - ''\n", ["item size: examples, counted 1: must be a sentence"]),
            ("a part with another name", "part: introduction}\n    - {text: The hall", "part: intro}\n    - {text: The hall",
             ["not_counted 3: part must be one of title, abstract"]),
            ("a number item without the number", ", value: 12}", "}", ["item rows: examples, counted 1: needs value"]),
            ("a number for a yes / no item", "section: Size}", "section: Size, value: 3}", ["item size: examples, counted 4: value is only for"]),
            ("a key that is not known", "section: Size}", "section: Size, page: 3}", ["item size: examples, counted 4: must be a sentence"]),
            ("a section that is a number", "section: Size}", "section: 3}", ["item size: examples, counted 4: must be a sentence"]),
            ("a number written as text", "value: 12}", "value: '12'}", ["item rows: examples, counted 1: needs value"]),
            ("yes in place of a number", "value: 12}", "value: true}", ["item rows: examples, counted 1: needs value"])):
        text = changed(old, new, ITEMS)
        try:
            tried(items=text)
            said = "not refused"
        except MethodTraceError as e:
            said = str(e)
        check(f"refused: {name}", all(w in said for w in [*wanted, "items.yaml"]), said)

    # an active item with examples that nobody looks for is a slip, and not "nothing to report"
    for name, profile, items, wanted in (
            ("a number without per_paper", changed("    per_paper: {take: first, order: [results, methods], within: [1, 100]}\n", "", PROFILE), ITEMS,
             ["rows: 0 of 4 examples as wanted", "  NG  not tried: the profile needs an entry of `values` with this name and `per_paper`"]),
            ("an item without match", PROFILE, changed("  match: {dimension: size}\n", "", ITEMS),
             ["size: 0 of 10 examples as wanted", "  NG  not tried: the item has no `match`"])):
        lines, wrong = tried(profile, items)
        check(f"{name}: each example is wrong", wrong == (4 if "rows" in wanted[0] else 10)
              and "\n".join(wanted) in "\n".join(lines), lines)

    # an items file that cannot be read: a message, no traceback
    for name, text, word in (("no items", "version: '1'\n", "needs `items`"), ("a list", "- a\n", "not a readable items file"),
                             ("no YAML", "items: [a: b: c\n", "not a readable items file"), ("an item without an id", "items: [{label: A}]\n", "needs `items`")):
        try:
            tried(items=text)
            said = "not refused"
        except MethodTraceError as e:
            said = str(e)
        check(f"refused: an items file with {name}", "items.yaml" in said and word in said, said)

    # the items file beside the profile, named without its ending
    (folder / "halls.yaml").write_text(changed("items: items.yaml", "items: items", PROFILE), encoding="utf-8")
    (folder / "items.yaml").write_text(ITEMS, encoding="utf-8")
    check("`items: items` is items.yaml beside the profile", check_rules(folder / "halls.yaml")[0][0] == "halls.yaml with items.yaml")

    # the rule book shows the examples of the items
    tried()
    book = rulebook(folder / "halls.yaml").splitlines()
    for line in ("**Counts, for example:**", "- `The hall has 90 seats.`", "- `Large.` (section \"Size\")", "**Does not count, for example:**",
                 "- `The hall has 90 seats.` (part introduction)", "- `There are rows: 12.` (the number is 12)",
                 "- `Rows = 7.5` (part methods, the number is 7.5)"):
        check(f"rule book: {line}", line in book, book[:60])
    shown = [x for x in book if x.startswith("- `") and any(w in x for w in ("seats", "ows", "It was", "Large", "capacity is", "roof is"))]
    check("rule book: each example once (5 and 5, 2 and 2, 1)", len(shown) == 5 + 5 + 2 + 2 + 1, shown)

# the examples of a comment
for comment, finds, leaves in (
        ('"a b", "c" and more', ["a b", "c"], []), ('"a" (not "b", "c")', ["a"], ["b", "c"]),
        ('only this: "a"', ["a"], []), ('a word such as "a"', [], []), ("no quotes: at all", [], []),
        ("\u201ca b\u201d (not \u201cc\u201d)", ["a b"], ["c"]),
        ('"a" (not "b"); like "c"', ["a", "c"], ["b"]), ('"a" (not "b (c)", "d"), "e" (not "f")', ["a", "e"], ["b (c)", "d", "f"]),
        ('"a" (not "b"', ["a"], ["b"])):
    check(f"comment {comment!r}", tuple(map(list, in_comment(comment))) == (finds, leaves), in_comment(comment))
CASE = r"""
dimensions:
  d:
    - name: Care
      case_sensitive: true
      pattern:
        # "CARE" (not "care")
        - '\bCARE\b'
      # "Process" in any letters
      unless: '\bPROCESS\b'
"""
check("the case of letters counts as in the matcher", [x[1:] for x in comment_examples(CASE)] == [
    ("CARE", True, True), ("care", False, False), ("Process", True, True)], comment_examples(CASE))

# lists that stand as far left as their key, as PyYAML writes them
LEFT = r"""
dimensions:
  d:
  - name: Hall
    pattern:
    # "hall"
    - hall
    # "room" (not "broom")
    - \broom
    unless:
    # "shallow"
    - shallow
  -   name: Door
      # "door"
      pattern: door
"""
check("lists that are not set in: the same places", [x[0] for x in comment_examples(LEFT)] == [
    "dimensions > d > 1 > pattern > 1", "dimensions > d > 1 > pattern > 2", "dimensions > d > 1 > pattern > 2", "dimensions > d > 1 > unless > 1",
    "dimensions > d > 2 > pattern"] and all(want == found for _, _, want, found in comment_examples(LEFT)), comment_examples(LEFT))
# names that are also names of keys
NAMES = r"""
shared_patterns:
  # "a1"
  phrases: 'a\d'
dimensions:
  # "no pattern stands here"
  pattern:
    - name: Care
      case_sensitive: true
      # "CARE" (not "care")
      pattern: CARE
"""
check("a piece or a dimension with the name of a key", [x[1:] for x in comment_examples(NAMES)] == [
    ("a1", True, True), ("CARE", True, True), ("care", False, False)], comment_examples(NAMES))

# the two files printed in docs/rules_with_ai.md, and the example of a profile of one's own
page = (ROOT / "docs" / "rules_with_ai.md").read_text(encoding="utf-8")
files = dict(re.findall(r"`(\w+\.yaml)`, which[^\n]*\n\n```yaml\n(.*?)```", page, re.S))
check("docs/rules_with_ai.md prints an items file and a profile", sorted(files) == ["items_sample_size.yaml", "sample_size.yaml"], sorted(files))
with tempfile.TemporaryDirectory() as tmp:
    for name, text in files.items():
        (Path(tmp) / name).write_text(text, encoding="utf-8")
    lines, wrong = check_rules(Path(tmp) / "sample_size.yaml")
    wanted = []
    for item in yaml.safe_load(files["items_sample_size.yaml"])["items"]:
        number = len(item["examples"]["counted"]) + len(item["examples"]["not_counted"])
        wanted.append(f"{item['id']}: {number} of {number} examples as wanted")
    check("... whose examples come out as wanted, a yes / no item and a number",
          wrong == 0 and len(wanted) == 2 and all(w in lines for w in wanted), (wanted, lines))
    check("... those in the comments too", len(comment_examples(files["sample_size.yaml"])) == 7, comment_examples(files["sample_size.yaml"]))
lines, wrong = check_rules(ROOT / "examples" / "i2" / "i2.yaml")
check("the examples of examples/i2 come out as wanted", wrong == 0 and "I2: 4 of 4 examples as wanted" in lines, lines)
code, said = run("check", "transparency")
check("a bundled profile by its name", code == 0 and said.startswith("transparency.yaml with items_transparency.yaml"), (code, said))

# the bundled profile: every item has examples of both kinds, and all come out as wanted
import yaml as _yaml  # noqa: E402
bundled = _yaml.safe_load((ROOT / "annotation" / "items_transparency.yaml").read_text(encoding="utf-8"))["items"]
few = [i["id"] for i in bundled if min(len(i.get("examples", {}).get(k, [])) for k in ("counted", "not_counted")) < 3]
check("each item of the transparency profile has three examples or more of each kind", len(bundled) == 6 and not few, few)
lines, wrong = check_rules(ROOT / "config" / "profiles" / "transparency.yaml")
check("the examples of the transparency profile come out as wanted", wrong == 0 and "without examples" not in "\n".join(lines), lines)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
