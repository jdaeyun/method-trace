"""Try the examples written in a profile and its items file on the rules.

    methodtrace check my_profile.yaml

For people who write the definitions and do not read regular expressions
(docs/rules_with_ai.md). Two kinds of examples are tried:

1. Examples of an item, in the items file: sentences that must count for it,
   and sentences that must not. They go through the whole profile, as the
   sentences of a paper do (conditions, parts, sections, negation).

       - id: registered
         label: Trial registered
         examples:
           counted:
             - The trial was registered (NCT01234567).
             - {text: "None.", section: Conflicts of interest}
           not_counted:
             - {text: We cite a registered trial., part: introduction}

   part is the part of the paper (methods, results ...) and section the title
   the sentence stands under, which gives the part when it is a common one.
   A sentence without either is tried in every part that the profile reads:
   it counts if it counts in one of them. For a number, counted has a value:
   {text: "I2 was 62%.", value: 62}.

2. Examples in the comments of the profile, above a pattern or a phrase: the
   quoted texts of a comment that begins with a quote, or has one after a
   colon. That one pattern must find them, and must not find those in a
   bracket that begins with "not":

       # "supported by a grant" (not "supported by our colleagues")

What this does not see: citations found through the reference list, tables,
and whether the rules are right on papers (docs/rates.md).
"""
import argparse
import re
import sys
from functools import reduce
from pathlib import Path

import yaml

if __package__:
    from .errors import MethodTraceError, reported
    from .explain import as_text
    from .judge import NUMBER, examples_of, found_rows, judged_items, modes, number_items
    from .matcher import keep_parts, load_profile, part_kept, rx, search
    from .paper import Paper
    from .paper_values import DEFAULT_ORDER, NONE, numbers_too, paper_line
    from .phrases import to_regex
    from .profile_options import ENTRY_PATTERNS, PART_NAMES, PROFILE_PATTERNS, SCOPE_PATTERNS
    from .rulebook import profile_notes
    from .run import choose_items, read_items, resolve_profile
    from .section_names import common_part
    from .sentences import split_sentences
    from .shared_patterns import SHARED, one_pattern
    from .values import extract_values
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from errors import MethodTraceError, reported  # noqa: E402
    from explain import as_text  # noqa: E402
    from judge import NUMBER, examples_of, found_rows, judged_items, modes, number_items  # noqa: E402
    from matcher import keep_parts, load_profile, part_kept, rx, search  # noqa: E402
    from paper import Paper  # noqa: E402
    from paper_values import DEFAULT_ORDER, NONE, numbers_too, paper_line  # noqa: E402
    from phrases import to_regex  # noqa: E402
    from profile_options import ENTRY_PATTERNS, PART_NAMES, PROFILE_PATTERNS, SCOPE_PATTERNS  # noqa: E402
    from rulebook import profile_notes  # noqa: E402
    from run import choose_items, read_items, resolve_profile  # noqa: E402
    from section_names import common_part  # noqa: E402
    from sentences import split_sentences  # noqa: E402
    from shared_patterns import SHARED, one_pattern  # noqa: E402
    from values import extract_values  # noqa: E402

# keys of a profile whose value is a pattern, or a list of them
PATTERN_KEYS = {*ENTRY_PATTERNS, *PROFILE_PATTERNS, *SCOPE_PATTERNS, "exact_patterns", "ordinal_patterns",
                "patterns", "object_lead", "object_stop"}
PHRASE_KEYS = {"phrases", "unless_phrases", "near_phrases"}
# patterns that mind the case of letters when the entry is case_sensitive
CASE_KEYS = {"pattern", "phrases", "pattern_if_listed", "reference_pattern"}
QUOTED = re.compile(r'"([^"]+)"|\u201c([^\u201c\u201d]+)\u201d')

# "(not "x", "y")": to the bracket that closes it, which is not one in quotes
NOT_THESE = re.compile(r'\(not (?:"[^"]*"|\u201c[^\u201d]*\u201d|[^")\u201c])*\)?')


# --- 1. the examples of the items ---

def places(example, item, profile):
    """The (part, section) in which an example is tried."""
    section = example.get("section", "")
    part = example.get("part") or (section and common_part(section))
    if part:
        return [(part, section)]
    if item.get("kind") == NUMBER:
        rule = next(e["per_paper"] for e in profile["values"] if e["name"] == item["id"])
        parts = [p for g in rule.get("order", DEFAULT_ORDER) for p in (g if isinstance(g, list) else [g])]
    else:
        include = profile.get("include_parts")
        parts = [p for p in PART_NAMES if not include or part_kept(p, section, include, set())]
    return [(p, section) for p in parts or [""]]


def answer(text, item, profile, part, section):
    """What the tool says of a paper with only this text in it: True or False,
    or for a number item the number (None without one)."""
    records = [dict(sentence=s, page="", part=part, section=section) for _, s in split_sentences(text)]
    if item.get("kind") == NUMBER:
        number = paper_line(extract_values(records, [], profile), profile)[item["id"]]
        return None if number == NONE else float(number)
    rows = keep_parts(search(Paper.from_records(records), profile), profile)
    return bool(found_rows(rows, item, modes(item)[0]))   # (the first mode finds the most)


def try_example(wanted, example, item, profile):
    """None if the example comes out as wanted, else what went wrong, as text."""
    answers = {place: answer(example["text"], item, profile, *place) for place in places(example, item, profile)}
    if item.get("kind") == NUMBER:
        got = next((a for a in answers.values() if a is not None), None)
        want = float(example["value"]) if wanted else None
        if got == want:
            return None
        said = f"gives {got:g}" if got is not None else "gives no number"
        return f"{said}, and should give {f'{want:g}' if wanted else 'none'}: {example['text']}"
    if any(answers.values()) == wanted:
        return None
    # the place that shows why: one where it counts, else the first
    part, section = next((place for place, a in answers.items() if a), next(iter(answers)))
    why = "\n".join(as_text(profile, s, part, section) for _, s in split_sentences(example["text"]))
    why = why.replace("give --section", "give the example a section")
    return ("does not count, and should:" if wanted else "counts, and should not:") + "\n" + why


# --- 2. the examples in the comments ---

def in_comment(note):
    """(texts the pattern must find, texts it must not) of a comment."""
    start = re.match(r'["\u201c]', note) or re.search(r':\s+(?=["\u201c])', note)
    if not start:
        return [], []
    note = note[start.start():]
    leaves = "".join(m.group() for m in NOT_THESE.finditer(note))
    return tuple(["".join(m) for m in QUOTED.findall(part)] for part in (NOT_THESE.sub(" ", note), leaves))


def pattern_at(path, written):
    """The regular expression at a path of the profile as written, compiled;
    None where no pattern or phrase stands."""
    at = max(n for n, p in enumerate(path) if isinstance(p, str))       # where the key stands
    key = path[at]
    value = reduce(lambda v, k: v[k], path, written)
    pieces = written.get(SHARED) or {}
    # names that the writer of the profile chose, and not keys: they may be
    # "pattern" or "phrases" too
    if path[0] in (SHARED, "dimension_sections") and at == 1:
        return rx(one_pattern(value, pieces), False)
    if not value or path[0] == "dimensions" and at < 2:
        return None
    if key in PHRASE_KEYS:
        phrases = [value] if isinstance(value, str) else value
        source = "|".join(to_regex(p) for p in phrases)
    elif key in PATTERN_KEYS:
        source = one_pattern(value, pieces)
    else:
        return None
    entry = reduce(lambda v, k: v[k], path[:at], written) if key in CASE_KEYS else {}
    return rx(source, bool(isinstance(entry, dict) and entry.get("case_sensitive")))


def comment_examples(text):
    """[(the line of the profile, example, whether the pattern must find it,
    whether it does)] of the comments of a profile."""
    written, out = yaml.safe_load(text), []
    for path, lines in profile_notes(text).items():
        finds, leaves = in_comment(" ".join(lines))
        if not finds and not leaves:
            continue
        pattern = pattern_at(path, written)
        if pattern:
            place = " > ".join(str(p + 1) if isinstance(p, int) else p for p in path)
            out += [(place, example, wanted, bool(pattern.search(example)))
                    for wanted, examples in ((True, finds), (False, leaves)) for example in examples]
    return out


# --- both ---

def check_rules(profile_path, items_path=None):
    """(lines of the report, number of examples that do not come out as
    wanted). MethodTraceError for a profile or items file that cannot be used."""
    profile_path = Path(profile_path)
    profile = load_profile(profile_path)
    items_path = choose_items(items_path, profile, f"the profile {profile_path.stem}", profile_path.parent)
    items = [i for i in read_items(items_path) if i.get("status") != "retired"]
    lines, wrong, without = [f"{profile_path.name} with {items_path.name}", ""], 0, []
    try:
        looked_for = {i["id"] for i in judged_items(items)} | {
            i["id"] for i in number_items(items) if i["id"] in numbers_too(profile) and i.get("status") == "active"}
        for item in items:
            examples = examples_of(item)
            if item["id"] not in looked_for:
                if examples and item.get("status") == "active":
                    # (a slip: without this line, examples that nobody tried would look right)
                    lines.append(f"{item['id']}: 0 of {len(examples)} examples as wanted\n  NG  not tried: "
                                 + ("the profile needs an entry of `values` with this name and `per_paper`"
                                    if item.get("kind") == NUMBER else "the item has no `match`"))
                    wrong += len(examples)
                elif examples:
                    lines.append(f"{item['id']}: examples not tried, as the tool does not look for this item yet")
                continue
            if not examples:
                without.append(item["id"])
                continue
            said = [s for s in (try_example(wanted, example, item, profile) for wanted, example in examples) if s]
            lines.append(f"{item['id']}: {len(examples) - len(said)} of {len(examples)} examples as wanted")
            lines += ["  NG  " + s.replace("\n", "\n      ") for s in said]
            wrong += len(said)
    except ValueError as e:
        raise MethodTraceError(f"{items_path}: {e}") from None
    if without:
        lines.append(f"without examples: {', '.join(without)}")
    tried = comment_examples(profile_path.read_text(encoding="utf-8"))
    bad = [t for t in tried if t[2] != t[3]]
    lines += ["", f"comments of the profile: {len(tried) - len(bad)} of {len(tried)} examples as wanted" if tried
              else "comments of the profile: no examples"]
    lines += [f'  NG  {place}: {"does not find" if wanted else "finds"} "{example}"' for place, example, wanted, _ in bad]
    return lines, wrong + len(bad)


@reported
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Try the examples in an items file and in the comments of a profile on the rules. "
                    "How to write them: docs/rules_with_ai.md.")
    ap.add_argument("profile", help="profile YAML or bundled profile name")
    ap.add_argument("--items", help="items file: a YAML file or a bundled name; default: the one the profile names")
    args = ap.parse_args(argv)
    lines, wrong = check_rules(resolve_profile(args.profile), args.items)
    if hasattr(sys.stdout, "reconfigure"):   # a console that cannot show a character
        sys.stdout.reconfigure(errors="backslashreplace")
    print("\n".join(lines))
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
