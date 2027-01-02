"""Write the rules of a profile as a rule book that people can read.

Usage:
    python src/rulebook.py [PROFILE] [--items ITEMS] [--out RULEBOOK.md]

PROFILE is a YAML file or the name of a bundled profile (default:
transparency). Without --out the rule book is printed.

The rule book is made from the profile and the items file only: it
changes nothing. For each item it gives the definition a person uses
(reported if, not if) and what the tool counts: the patterns, split into
their alternatives, with the conditions around them (not when, only
near, the reference list) and the notes written above them in the
profile. The patterns stay regular expressions; the notes say in words
what they are for.

docs/rulebook_transparency.md is this output for the bundled profile;
tests/test_rulebook.py checks that it is up to date.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
if __package__:                 # installed (pipx / pip): methodtrace.rulebook
    from .errors import reported
    from .phrases import to_regex
    from .profile_options import PROFILE_PATTERNS, SCOPE_PATTERNS, use_vocabularies
    from .shared_patterns import NAME, SHARED, outside_classes, top_level
    from .matcher import load_profile
    from .judge import NUMBER, examples_of
    from .paper_values import DEFAULT_ORDER, numbers_too
    from .paths import DEFAULT_PROFILE
    from .run import choose_items, resolve_profile
else:                           # run as a script: python src/rulebook.py
    sys.path.insert(0, str(HERE))
    from errors import reported  # noqa: E402
    from phrases import to_regex  # noqa: E402
    from profile_options import PROFILE_PATTERNS, SCOPE_PATTERNS, use_vocabularies  # noqa: E402
    from shared_patterns import NAME, SHARED, outside_classes, top_level  # noqa: E402
    from matcher import load_profile  # noqa: E402
    from judge import NUMBER, examples_of  # noqa: E402
    from paper_values import DEFAULT_ORDER, numbers_too  # noqa: E402
    from paths import DEFAULT_PROFILE  # noqa: E402
    from run import choose_items, resolve_profile  # noqa: E402

GROUP_TITLES = {
    "tools": "Tools, by what they were used for",
    "stages": "Stages of the method",
    "stage_terms": "Stages in the original words (strict)",
    "citations": "Citations",
    "guidelines": "Reporting guidelines",
    "registration": "Registration",
    "appraisal": "Quality appraisal",
    "other_methods": "Other methods named or cited",
    "outputs": "Outputs of the analysis",
    "assessments": "Confidence in the findings",
    "flags": "Flags",
    "synthesised_data": "What was synthesised",
    "checking": "Checking by several people",
    "q_markers": "Big Q / small q markers",
}


# --- notes: the comments written in the profile ---

KEY = re.compile(r"([A-Za-z_]\w*)\s*:(\s|$)")


def profile_notes(text):
    """The comments of a profile file, keyed by the path of the line they
    stand above: ("include_parts",), ("dimensions", "tools", 3) for the
    fourth tool, ("dimensions", "checking", 1, "unless") for a key inside
    an entry, ("tool_uses", 0, "patterns", 2) for a pattern. A comment
    inside an entry, above a key or a list item, belongs to that key or
    item. The path comes from the indentation of the lines."""
    notes, pending, stack, counters = {}, [], [], {}
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            pending.append(stripped.lstrip("#").strip())
            continue
        if not stripped:
            continue
        indent = len(line) - len(line.lstrip(" "))
        member = stripped.startswith("- ") or stripped == "-"
        # (a list may stand as far left as its key: "pattern:" and "- x" below it)
        while stack and (stack[-1][0] > indent or stack[-1][0] == indent
                         and not (member and isinstance(stack[-1][1], str))):
            stack.pop()
        parent = tuple(element for _, element in stack)
        if member:
            index = counters.get(parent, -1) + 1
            counters[parent] = index
            stack.append((indent, index))
            path = parent + (index,)
            inner = stripped[1:].lstrip(" ")
            m = KEY.match(inner)
            if m:   # "- name: X": the keys after it stand below "name"
                stack.append((indent + len(stripped) - len(inner), m.group(1)))
        else:
            m = KEY.match(stripped)
            if not m:
                pending.clear()
                continue
            stack.append((indent, m.group(1)))
            path = parent + (m.group(1),)
        if pending:
            notes.setdefault(path, []).extend(pending)
            pending.clear()
    return notes


def joined(lines):
    """Comment lines as one paragraph."""
    return " ".join(lines or []).strip()


# --- patterns ---

def alternatives(pattern):
    """The top-level alternatives of a regular expression (split at "|"
    outside brackets and groups), so a long pattern reads as a list."""
    cuts = top_level(pattern)
    parts = [pattern[a:b] for a, b in zip([0] + [i + 1 for i in cuts], cuts + [len(pattern)])]
    # a pattern that is one group "\b(a|b|c)\b" or "\b(?:a|b|c)\b":
    # split inside it
    if len(parts) == 1:
        m = re.fullmatch(r"(\\b)?\((?:\?:)?(?!\?)(.*)\)(\\b)?", pattern)
        if m and _balanced(m.group(2)):
            inner = alternatives(m.group(2))
            if len(inner) > 1:
                lead, tail = m.group(1) or "", m.group(3) or ""
                return [f"{lead}{p}{tail}" for p in inner]
    return parts


def _balanced(text):
    depth = 0
    for _, ch in outside_classes(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def code(text):
    """Inline code that survives backticks and "|" in the pattern."""
    text = str(text)
    # a fence one backtick longer than the longest run in the text
    longest = max((len(r) for r in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if longest else ""
    return f"{fence}{pad}{text}{pad}{fence}"


def noted(pattern, note, notes):
    """A pattern with its note; for a shared piece alone ("{{name}}") without
    a note of its own, the note of the piece."""
    name = NAME.fullmatch(pattern)
    note = note or (notes.get((SHARED, name.group(1))) if name else None)
    return code(pattern) + (f" ({joined(note)})" if note else "")


def members(pattern, notes, path):
    """The alternatives of a pattern, each with its note: the members of a
    list as written, or the pattern split at "|"."""
    if isinstance(pattern, list):
        return [noted(p, notes.get(path + (k,)), notes) for k, p in enumerate(pattern)]
    return [noted(a, None, notes) for a in alternatives(pattern)]


def pattern_block(pattern, notes, path, indent=""):
    """A pattern as a list: one line, or its alternatives under "Any of",
    with the notes written above it and its alternatives in the profile."""
    found = members(pattern, notes, path)
    tail = f" ({joined(notes[path])})" if notes.get(path) else ""
    if len(found) == 1:
        return [f"{indent}- {found[0]}{tail}"]
    return [f"{indent}- Any of{tail}:"] + [f"{indent}  - {m}" for m in found]


def phrases_block(phrases, notes, path, indent=""):
    """Phrases (src/phrases.py) as written, each with its pattern; a note
    above the phrases key comes first."""
    if isinstance(phrases, str):    # one phrase written as a string, as phrases.py allows
        phrases = [phrases]
    out = [f"{indent}- ({joined(notes[path])})"] if phrases and notes.get(path) else []
    for k, phrase in enumerate(phrases or []):
        note = notes.get(path + (k,))
        out.append(f"{indent}- phrase {code(phrase)} = {code(to_regex(phrase))}"
                   + (f" ({joined(note)})" if note else ""))
    return out


def patterns_block(patterns, notes, path, indent=""):
    out = []
    for k, pattern in enumerate(patterns or []):
        out += pattern_block(pattern, notes, path + (k,), indent)
    return out


# --- the rule book ---

CONDITIONS = (
    ("pattern_if_listed", "Also, only if the reference list has the work"),
    ("reference_pattern", "Also a citation of the reference-list entry that "
                          "matches (numbered references; author-year XML)"),
    ("unless", "Not counted when the sentence has"),
    ("supplement_pattern", "In a supplementary file, counts for the item (items "
                           "with `supplements: true`) only when the sentence has"),
    ("near", "Counted only if the sentence, the sentences around it or the "
             "heading have"),
    ("sections", "Only in a section whose title has (not its heading line)"),
    ("not_sections", "Never in a section whose title has"),
)


def negation_on(profile):
    """False when the profile turns negation off (`negation_pattern: '(?!)'`,
    a pattern that never matches)."""
    return profile.get("negation_pattern") != "(?!)"


def entry_lines(entry, notes, path, indent="  ", negation=True):
    """One dimension entry: what matches, and its conditions."""
    case = "case matters" if entry.get("case_sensitive") else "case ignored"
    out = [f"{indent}- Matches ({case}):"]
    if entry.get("pattern"):
        out += pattern_block(entry["pattern"], notes, path + ("pattern",), indent + "  ")
    out += phrases_block(entry.get("phrases"), notes, path + ("phrases",), indent + "  ")
    for key, text in CONDITIONS:
        phrase_key = {"unless": "unless_phrases", "near": "near_phrases"}.get(key)
        if entry.get(key) or entry.get(phrase_key):
            out.append(f"{indent}- {text}:")
            if entry.get(key):
                out += pattern_block(entry[key], notes, path + (key,), indent + "  ")
            if phrase_key:
                out += phrases_block(entry.get(phrase_key), notes, path + (phrase_key,),
                                     indent + "  ")
    if entry.get("parts"):
        out.append(f"{indent}- Only in the parts: {', '.join(entry['parts'])}.")
    if entry.get("not_parts"):
        out.append(f"{indent}- Never in the parts: {', '.join(entry['not_parts'])}.")
    if entry.get("unless_list"):
        rule = entry["unless_list"]
        out.append(f"{indent}- Not counted in a list that names "
                   f"{rule.get('min', 3)} or more of:")
        out += pattern_block(rule["pattern"], notes, path + ("unless_list", "pattern"), indent + "  ")
    out.append(f"{indent}- Negation: " + (
        "none in this profile (`negation_pattern` never matches)." if not negation else
        "not checked (the negation is part of the item)."
        if entry.get("ignore_negation") else
        "a negation near the match leaves the row out (see `negation_pattern`)."))
    return out


def vocab_lines(profile, notes, vocab, use_id):
    for j, use in enumerate(profile.get(vocab) or []):
        if use["id"] != use_id:
            continue
        out = []
        if notes.get((vocab, j)):
            out += [joined(notes[(vocab, j)]), ""]
        kinds = [k for k in ("generic", "neutral") if use.get(k)]
        if kinds:
            out.append(f"- Kind: {', '.join(kinds)}.")
        for key, text in (("context_prefers", "Preferred step in the sentences around it"),
                          ("default_use", "Otherwise (other steps around it do not count)")):
            if use.get(key):
                out.append(f"- {text}: {code(use[key])}.")
        for key in ("object_window", "object_lead", "object_stop"):
            if key in use:
                note = notes.get((vocab, j, key))
                out.append(f"- {code(key)}: {code(use[key])}"
                           + (f" ({joined(note)})" if note else ""))
        out.append(f"- Use words ({code(vocab)}), any of:")
        out += patterns_block(use.get("patterns"), notes, (vocab, j, "patterns"), "  ")
        out += phrases_block(use.get("phrases"), notes, (vocab, j, "phrases"), "  ")
        return out
    return [f"No word list {code(use_id)} in {code(vocab)}."]


def stage_lines(profile, notes, name):
    for j, stage in enumerate(profile.get("stages") or []):
        if stage.get("name", stage["id"]) != name:
            continue
        out = []
        if notes.get(("stages", j)):
            out += [joined(notes[("stages", j)]), ""]
        out.append("- Matches (case ignored), any of:")
        out += patterns_block(stage.get("exact_patterns"), notes,
                              ("stages", j, "exact_patterns"), "  ")
        out += phrases_block(stage.get("phrases"), notes, ("stages", j, "phrases"), "  ")
        if stage.get("ordinal_patterns"):
            out.append("- Also a numbered stage, if the sentence has a word of "
                       "`ordinal_context` and none of `ordinal_unless` "
                       "(see General rules), any of:")
            out += patterns_block(stage["ordinal_patterns"], notes,
                                  ("stages", j, "ordinal_patterns"), "  ")
        return out
    return [f"No stage named {code(name)} in the profile."]


def example_lines(item):
    """The examples of an item (`examples` in the items file), if it has any."""
    out = []
    for wanted, title in ((True, "Counts, for example"), (False, "Does not count, for example")):
        lines = []
        for counted, example in examples_of(item):
            if counted == wanted:
                about = [f"section \"{example['section']}\""] if example.get("section") else []
                about += [f"part {example['part']}"] if example.get("part") else []
                about += [f"the number is {example['value']:g}"] if "value" in example else []
                lines.append(f"- {code(example['text'])}" + (f" ({', '.join(about)})" if about else ""))
        out += [f"**{title}:**", ""] + lines + [""] if lines else []
    return out


def item_lines(item, profile, notes):
    out = [f"### {item['label']}", "",
           f"Id {code(item['id'])}; status {item.get('status', '')}"
           + ("; a person decides (never counted automatically)"
              if item.get("person_decides") else "") + ".", ""]
    for key, title in (("reported_if", "Reported if"), ("not_if", "Not if")):
        if item.get(key):
            out += [f"**{title}:** {item[key]}", ""]
    out += example_lines(item)
    match = item.get("match")
    if item.get("eligibility") and not match:
        return out + ["The tool does not look for this: a person decides which papers are eligible.", ""]
    if item.get("kind") == NUMBER and item.get("status") == "active" and item["id"] in numbers_too(profile):
        return out + [f"**What the tool takes out:** the number {code(item['id'])} of each paper "
                      "(see Values taken out).", ""]
    if item.get("status") != "active" or not match:
        return out + ["The tool does not look for this item yet.", ""]
    dimension = match["dimension"]
    out += [f"**What the tool counts** (dimension {code(dimension)}"
            + (f", item {code(match['item'])}" if match.get("item") else "")
            + (f", use {code(match['use'])}" if match.get("use") else "")
            + (", only in the parts " + ", ".join(code(p) for p in match["parts"])
               if match.get("parts") else "") + "):", ""]
    if dimension == "stages":
        return out + stage_lines(profile, notes, match["item"]) + [""]
    entries = (profile.get("dimensions") or {}).get(dimension) or []
    if dimension == "tools":
        named = code(match["item"]) if match.get("item") else "Any tool"
        used = f" whose use is {code(match['use'])}" if match.get("use") else ""
        out += [f"{named} (see Tools){used}.", ""]
    elif match.get("item"):
        chosen = [(i, e) for i, e in enumerate(entries) if e.get("name") == match["item"]]
        if not chosen:
            out += ["Nothing in the profile matches this item.", ""]
        for n, (i, entry) in enumerate(chosen, 1):
            path = ("dimensions", dimension, i)
            head = "Entry" if len(chosen) == 1 else f"Entry {n} of {len(chosen)}"
            out.append(f"{head}" + (f": {joined(notes[path])}" if notes.get(path) else ":"))
            out.append("")
            out += entry_lines(entry, notes, path, "", negation_on(profile))
            out.append("")
    else:
        out += [f"Any entry of the dimension (see {code(dimension)} under "
                "Other dimensions): " + ", ".join(e["name"] for e in entries) + ".", ""]
    if match.get("use"):
        vocab = (profile.get("use_vocabularies") or {}).get(dimension, "tool_uses")
        if dimension != "tools":
            out += [f"Counted when the stage of the row is {code(match['use'])}:", ""]
        out += vocab_lines(profile, notes, vocab, match["use"]) + [""]
    return out


def value_lines(profile, notes):
    """The values the profile takes out (values.py), if any."""
    entries = profile.get("values") or []
    if not entries:
        return []
    out = ["## Values taken out", "",
           "Written to values.csv, one row per value; no statistics are done. "
           "A value is the first number after the name in the same clause, with at "
           "most `window` words between them (an interval may follow); in tables, a "
           "body cell whose column heading, row label or text has the name. See "
           "src/values.py.", ""]
    for n, entry in enumerate(entries):
        out += [f"### {entry['name']}", ""]
        if notes.get(("values", n)):
            out += [joined(notes[("values", n)]), ""]
        out += ["- Name, any of:"]
        if entry.get("pattern"):
            out += [f"  - {m}" for m in members(entry["pattern"], notes, ("values", n, "pattern"))]
        out += phrases_block(entry.get("phrases"), notes, ("values", n, "phrases"), "  ")
        out += [f"- Parts: {', '.join(code(p) for p in entry['parts'])}"
                if entry.get("parts") else "- Parts: all but `references`",
                *([f"- Never in the parts: {', '.join(code(p) for p in entry['not_parts'])}"]
                  if entry.get("not_parts") else []),
                f"- Words allowed between the name and the number: {entry.get('window', 4)}",
                "- Decimal comma (\"75,3\"): " + ("read" if entry.get("decimal_comma") else
                                                     "not read"),
                *(["- P values (\"p = 0.02\"): taken"] if entry.get("p_values") else []),
                *per_paper_lines(entry.get("per_paper")), ""]
    return out


def per_paper_lines(rule):
    """How one number per paper is chosen (paper_values.py), if it is."""
    if not rule:
        return []
    order = [g if isinstance(g, list) else [g] for g in rule.get("order", DEFAULT_ORDER)]
    text = f"the {rule['take']} of " + ", then ".join(" or ".join(code(p) for p in g) for g in order)
    if rule.get("within"):
        text += "; from {} to {}".format(*rule["within"])
    if rule.get("shares_as_percent"):
        text += "; shares as percent"
    return [f"- One number per paper (paper_values.csv): {text}"]


def general_lines(profile, notes):
    out = ["## General rules", "",
           "These apply to every item.", ""]
    vocabularies = use_vocabularies(profile)
    for key in profile:
        if key in ("profile_name", "version", "dimensions", "stages", "values", SHARED, *vocabularies):
            continue
        out += [f"### {code(key)}", ""]
        if notes.get((key,)):
            out += [joined(notes[(key,)]), ""]
        value = profile[key]
        if key in PROFILE_PATTERNS and isinstance(value, list):
            out += ["Any of:", ""] + [f"- {m}" for m in members(value, notes, (key,))]
        elif isinstance(value, dict):
            for k, v in value.items():
                if isinstance(v, list) and (key == "dimension_sections" or k in SCOPE_PATTERNS):
                    note = f" ({joined(notes[(key, k)])})" if notes.get((key, k)) else ""
                    out += [f"- {code(k)}{note}, any of:"]
                    out += [f"  - {m}" for m in members(v, notes, (key, k))]
                else:
                    out += _value_lines(k, v, notes.get((key, k)))
        else:
            out += _value_lines(None, value, None)
        out.append("")
    return out


def _value_lines(name, value, note):
    """One list item for a named value of a setting; a setting with one
    value (name None) gets a plain line, so no bare "-" starts it."""
    if name is None:
        if isinstance(value, str) and len(value) > 40:
            return ["Any of:", ""] + [f"- {code(a)}" for a in alternatives(value)]
        if isinstance(value, list):
            return ["Value: " + ", ".join(code(v) for v in value)]
        if isinstance(value, dict):
            return ["Value: " + ", ".join(f"{k} = {code(v)}" for k, v in value.items())]
        return [f"Value: {code(value)}"]
    head = f"- {code(name)}"
    tail = f" ({joined(note)})" if note else ""
    if isinstance(value, str) and len(value) > 40:
        return [f"{head}{tail}, any of:"] + [f"  - {code(a)}" for a in alternatives(value)]
    if isinstance(value, list):
        return [f"{head}{tail}: " + ", ".join(code(v) for v in value)]
    if isinstance(value, dict):
        return [f"{head}{tail}: " + ", ".join(f"{k} = {code(v)}" for k, v in value.items())]
    return [f"{head}{tail}: {code(value)}"]


def shared_lines(profile, notes):
    """The pieces that the patterns name as {{name}}."""
    pieces = profile.get(SHARED) or {}
    if not pieces:
        return []
    out = ["## Shared patterns", "",
           "Pieces that the patterns name as `{{name}}`: the piece stands in the place "
           "of its name. A piece with several alternatives means any of them.", ""]
    for name, value in pieces.items():
        out += [f"### {code('{{' + name + '}}')}", ""]
        if notes.get((SHARED, name)):
            out += [joined(notes[(SHARED, name)]), ""]
        out += [f"- {m}" for m in members(value, notes, (SHARED, name))] + [""]
    return out


def tool_lines(profile, notes):
    if not (profile.get("dimensions") or {}).get("tools"):
        return []           # a profile without tools (e.g. target trial emulation)
    out = ["## Tools", "",
           "A tool row gets its use from the use words (see the items under "
           "Tools): the nearest use word wins, in the same clause, then the "
           "same sentence, then the sentences around it, then the heading. "
           "The names of tools:", ""]
    for i, entry in enumerate((profile.get("dimensions") or {}).get("tools") or []):
        note = notes.get(("dimensions", "tools", i))
        case = " (case matters)" if entry.get("case_sensitive") else ""
        out.append(f"- **{entry['name']}**{case}" + (f": {joined(note)}" if note else ""))
        if entry.get("pattern"):
            out += [f"  - {m}" for m in members(entry["pattern"], notes,
                                                ("dimensions", "tools", i, "pattern"))]
        out += phrases_block(entry.get("phrases"), notes, ("dimensions", "tools", i, "phrases"), "  ")
    return out + [""]


def other_dimensions(profile, notes, items):
    """Dimensions whose items are judged all together (no item names). The
    tools have a chapter of their own (tool_lines)."""
    whole = []
    for i in items:
        match = i.get("match") or {}
        if (match and not match.get("item") and not match.get("use") and match.get("dimension") != "tools"
                and i.get("status") != "retired" and match.get("dimension") not in whole):
            whole.append(match.get("dimension"))
    if not whole:
        return []
    out = ["## Other dimensions", ""]
    for dimension in whole:
        out += [f"### {code(dimension)}", ""]
        if notes.get(("dimensions", dimension)):
            out += [joined(notes[("dimensions", dimension)]), ""]
        for i, entry in enumerate((profile.get("dimensions") or {}).get(dimension) or []):
            path = ("dimensions", dimension, i)
            out.append(f"**{entry['name']}**" + (f": {joined(notes[path])}"
                                                 if notes.get(path) else ""))
            out.append("")
            out += entry_lines(entry, notes, path, "", negation_on(profile))
            out.append("")
    return out


def other_uses(profile, notes, items):
    """Use words that no item refers to (generic and neutral ones)."""
    used = {(i.get("match") or {}).get("use") for i in items}
    out = []
    for vocab in use_vocabularies(profile):
        for use in profile.get(vocab) or []:
            if use["id"] in used:
                continue
            out += [f"### {code(vocab)}: {code(use['id'])}", ""]
            out += vocab_lines(profile, notes, vocab, use["id"]) + [""]
    if not out:
        return []           # no use words outside the items (or none at all)
    return ["## Other use words", "",
            "Words that decide no item themselves but change the use of a "
            "tool (or the stage of a check).", ""] + out


def cited_floats_text(profile):
    """The rule book's words for include_cited_floats."""
    kinds = list(profile.get("include_cited_floats") or [])
    if not kinds:
        return "no cited figures or tables (`include_cited_floats` is empty)"
    names = " and ".join("tables" if k == "table" else "figures" if k == "figure" else k
                         for k in kinds)
    text = f"{names} those parts cite (`include_cited_floats`)"
    if "table" not in kinds:
        text = (f"{names} those parts cite (`include_cited_floats`; tables are left "
                "out, although the definitions count tables a part cites, since those "
                "tables often list the included studies)")
    return text


def rulebook(profile_path, items_path=None):
    """The rule book of a profile with its items file (the one given, else
    the one the profile names; see run.choose_items)."""
    # load_profile first: it says what is wrong with a file that cannot be used
    items_path = choose_items(items_path, load_profile(profile_path),
                              f"the profile {Path(profile_path).stem}", Path(profile_path).parent)
    text = Path(profile_path).read_text(encoding="utf-8")
    profile = yaml.safe_load(text)
    notes = profile_notes(text)
    with open(items_path, encoding="utf-8") as f:
        items_file = yaml.safe_load(f)
    items = items_file["items"]
    out = [f"# Rule book: {profile.get('profile_name', Path(profile_path).stem)}", "",
           f"Profile version {profile.get('version', '?')}, items version "
           f"{items_file.get('version', '?')}. Made with `methodtrace rulebook` "
           f"from {code(Path(profile_path).name)} and {code(Path(items_path).name)}; "
           "do not edit by hand (change the profile or the items and make it "
           "again).", "",
           "How to read it: for each item, *Reported if* and *Not if* are the "
           "definition a person uses; *What the tool counts* is the rule the "
           "tool follows. Patterns are regular expressions, split into their "
           "alternatives: `\\b` is a word edge, `\\s+` one or more spaces, "
           "`\\w*` any letters, `(a|b)` a or b, `?` optional, `[^.;]{0,60}?` "
           "up to 60 characters within the sentence. Phrases (`phrases:` in the "
           "profile, see `methodtrace phrase --help`) are shown as written, with "
           "the pattern they become. "
           + ("`{{name}}` is a piece that several patterns share (see Shared patterns). "
              if profile.get(SHARED) else "") + "A row is counted only in "
           "the parts of the paper listed in `include_parts`, in "
           + cited_floats_text(profile) + " and, for the dimensions in "
           "`dimension_sections`, in those sections (see General rules). The "
           "tool also writes rows for any profile entries that no active item "
           "uses (such as entries kept for draft or retired items); the paper x "
           "item table counts active items only.", ""]
    groups = []
    for item in items:
        if item.get("status") == "retired":
            continue
        if item.get("group", "other") not in groups:
            groups.append(item.get("group", "other"))
    for group in groups:
        # a title from the items file (group_titles), else a known one
        title = (items_file.get("group_titles") or {}).get(group) or GROUP_TITLES.get(group)
        out += [f"## {title or group.replace('_', ' ').capitalize()}", ""]
        for item in items:
            if item.get("group", "other") == group and item.get("status") != "retired":
                out += item_lines(item, profile, notes)
    out += tool_lines(profile, notes)
    out += other_dimensions(profile, notes, items)
    out += other_uses(profile, notes, items)
    out += value_lines(profile, notes)
    out += shared_lines(profile, notes)
    out += general_lines(profile, notes)
    while out and not out[-1]:
        out.pop()
    return "\n".join(re.sub(r"[ \t]+$", "", line) for line in out) + "\n"


@reported
def main(argv=None):
    ap = argparse.ArgumentParser(description="Write the rules of a profile as a rule book.")
    ap.add_argument("profile", nargs="?", default=DEFAULT_PROFILE,
                    help=f"profile YAML or bundled profile name (default: {DEFAULT_PROFILE})")
    ap.add_argument("--items", help="items file: a YAML file or a bundled name (e.g. "
                    "items_transparency); default: the one the profile names")
    ap.add_argument("--out", help="write the rule book here (Markdown); default: print it")
    args = ap.parse_args(argv)
    book = rulebook(resolve_profile(args.profile), args.items)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:   # not write_text: 3.9
            f.write(book)
    else:
        sys.stdout.write(book)


if __name__ == "__main__":
    main()
