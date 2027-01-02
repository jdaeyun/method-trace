"""Turn the hits of one paper into a judgement for each item.

The rule is the one used to measure the tool against the reference
standard (annotation/compare.py imports it from here), so the error rates
measured there apply to the judgements written here:

- An item is found in a paper if at least one hit row matches the item's
  `match` (dimension, and item or use) and is not marked
  negation_suspected ("We did not use CERQual").
- Tool items (items matched by a `use` alone, other than unspecified)
  are judged twice: lenient (any matching row) and strict (only rows
  with use_basis "stated"). Items matched by an item and a use (checking
  by several people, with its stage as the use) are judged once, lenient.
- Only items with status "active" and a `match` are judged. Items without
  a match (draft items) are left to a person.
- An item with `supplements: true` also counts the hits in the paper's
  supplementary files, when the batch reads them (counts_supplements),
  but only rows whose supplement_cue is "yes" (supplement_rows): the
  sentence matches the profile entry's supplement_pattern.
- A `match` may name `parts` (list): only rows from those parts of the
  paper count ("planned" in methods, "done" in results). Rows of a part
  are in the hits only if the profile's include_parts has it (or with
  --all-parts).

"found" means the tool found the item. Whether that is taken as
"reported" depends on the item's measured error (see the evaluation).
"""

LENIENT, STRICT, ALL = "lenient", "strict", "all"
NUMBER = "number"       # kind of an item whose answer is a number
# the examples of an item, and what one is made of
COUNTED, NOT_COUNTED = "counted", "not_counted"
EXAMPLE_FIELDS = ("text", "part", "section", "value")
# The parts a sentence can be in (pdf_text / xml_text), for match.parts
try:
    from .errors import MethodTraceError
    from .profile_options import PART_NAMES  # noqa: F401
except ImportError:
    from errors import MethodTraceError
    from profile_options import PART_NAMES  # noqa: F401


def matches(row, match):
    """Does a hit row belong to an item (its `match` in the items file)?"""
    if row["dimension"] != match["dimension"]:
        return False
    if match.get("parts") is not None and row.get("part") not in match["parts"]:
        return False
    if "item" in match and "use" in match:   # an item at one stage (checking)
        return (row["item"] == match["item"]
                and match["use"] in (row.get("use") or "").split("|"))
    if "use" in match:
        return match["use"] in (row.get("use") or "").split("|")
    if "item" not in match:
        return True                       # any item of the dimension
    return row["item"] == match["item"]


def negated(row):
    """Is the row marked as a suspected negation? Works for rows read from
    a CSV ("True") and rows made by the matcher (True)."""
    return str(row.get("negation_suspected", "")).strip().lower() in ("true", "1", "yes")


def is_tool_item(item):
    match = item.get("match") or {}
    return "use" in match and "item" not in match and match["use"] != "unspecified"


def supplement_problems(profile, items):
    """[(item id, problem)] for items with `supplements: true` when no
    profile entry they match has a supplement_pattern, so no supplement
    hit could count for them (tests/test_consistency.py)."""
    out = []
    for item in items:
        match = item.get("match")
        if not item.get("supplements") or not isinstance(match, dict):
            continue
        entries = [e for e in profile["dimensions"].get(match.get("dimension"), [])
                   if "item" not in match or e["name"] == match["item"]]
        if entries and not any(e.get("supplement_pattern") for e in entries):
            out.append((item["id"], "supplements: true, but no entry it matches has a "
                                    "supplement_pattern"))
    return out


def match_problems(profile, items):
    """[(item id, problem)] for items whose match names a dimension, item
    or use that the profile (as load_profile gives it) does not have, or
    whose parts are not part names."""
    dimensions = {d: {i["name"] for i in its} for d, its in profile["dimensions"].items()}
    if profile.get("stages_as_items"):
        dimensions["stages"] = {s.get("name", s["id"]) for s in profile.get("stages", [])}

    def uses_of(dimension):
        vocab = profile.get("use_vocabularies", {}).get(dimension, "tool_uses")
        return {u["id"] for u in profile.get(vocab, [])}

    out = []
    for item in items:
        match = item.get("match")
        if not isinstance(match, dict):
            continue
        dim = match.get("dimension")
        if dim not in dimensions:
            out.append((item["id"], f"dimension {dim!r} is not in the profile"))
        elif "item" in match and match["item"] not in dimensions[dim]:
            out.append((item["id"], f"item {match['item']!r} is not in dimension {dim!r}"))
        if "parts" in match and (not isinstance(match["parts"], list)
                                 or any(p not in PART_NAMES for p in match["parts"])):
            out.append((item["id"], f"parts {match['parts']!r} are not part names"))
        if "use" in match and dim in dimensions:
            if dim not in profile.get("use_dimensions", []):
                out.append((item["id"], f"dimension {dim!r} has no uses"))
            if match["use"] not in uses_of(dim):
                out.append((item["id"], f"use {match['use']!r} is not a use of {dim!r}"))
    return out


def number_items(items):
    """The items that ask for a number (kind: number) and not only for yes
    or no, retired ones too. The tool's numbers are in paper_values.csv, in the
    column with the item's id, so such an item has no `match`. ValueError
    for another kind, or a number item with match or eligibility."""
    out = []
    for item in items:
        if item.get("kind") is None:
            continue
        if item["kind"] != NUMBER:
            raise ValueError(f"item {item.get('id')}: kind must be {NUMBER}, or left out for a yes / no item")
        if item.get("match") or item.get("eligibility"):
            raise ValueError(f"item {item.get('id')}: a {NUMBER} item has no match and no eligibility")
        out.append(item)
    return out


def examples_of(item):
    """[(whether it must count, example as a dict of EXAMPLE_FIELDS)] of the
    `examples` of an item (check_rules.py says how they are written).
    MethodTraceError if they are written in another way."""
    at = f"item {item.get('id')}: examples"
    given = item.get("examples") or {}
    if not isinstance(given, dict) or set(given) - {COUNTED, NOT_COUNTED}:
        raise MethodTraceError(f"{at} takes {COUNTED} and {NOT_COUNTED}, each a list of sentences")
    out = []
    for key in (COUNTED, NOT_COUNTED):
        if not isinstance(given.get(key) or [], list):
            raise MethodTraceError(f"{at}, {key}: must be a list of sentences")
        for n, example in enumerate(given.get(key) or [], 1):
            where = f"{at}, {key} {n}"
            example = dict(text=example) if isinstance(example, str) else example
            if (not isinstance(example, dict) or set(example) - set(EXAMPLE_FIELDS)
                    or any(not isinstance(example.get(k, "x"), str) for k in ("text", "part", "section"))
                    or not (example.get("text") or "").strip()):
                raise MethodTraceError(f"{where}: must be a sentence, or {{text, part, section, value}}; a sentence with \": \" "
                                       f"or \" #\" in it needs quotes (got {example!r})")
            if "part" in example and example["part"] not in PART_NAMES:
                raise MethodTraceError(f"{where}: part must be one of {', '.join(PART_NAMES)}")
            number = item.get("kind") == NUMBER and key == COUNTED
            if ("value" in example) != number or number and (
                    isinstance(example["value"], bool) or not isinstance(example["value"], (int, float))):
                raise MethodTraceError(f"{where}: " + ("needs value, the number to find" if number else
                                                     "value is only for the counted examples of a number item"))
            out.append((key == COUNTED, example))
    return out


def judged_items(items):
    """Items the tool judges: active, with a match. A match without a
    dimension, or whose parts is not a list of part names (PART_NAMES),
    is refused (ValueError)."""
    number_items(items)
    chosen = [i for i in items if i.get("match") and i.get("status") == "active"]
    for item in chosen:
        if not isinstance(item["match"], dict) or not item["match"].get("dimension"):
            raise ValueError(f"item {item.get('id')}: match needs a dimension")
        if not isinstance(item.get("supplements", False), bool):
            raise ValueError(f"item {item.get('id')}: supplements must be true or false")
        parts = item["match"].get("parts")
        if parts is not None and (not isinstance(parts, list) or not parts
                                  or any(p not in PART_NAMES for p in parts)):
            raise ValueError(f"item {item.get('id')}: match parts must be a list of "
                             f"part names ({', '.join(PART_NAMES)})")
    return chosen


def counts_supplements(item):
    """Does a hit in a supplementary file count for this item (items
    file `supplements: true`)?"""
    return bool(item.get("supplements"))


def supplement_rows(rows):
    """The supplement hit rows that can count for an item with
    `supplements: true`: those whose sentence matched the entry's
    supplement_pattern (supplement_cue "yes")."""
    return [r for r in rows if str(r.get("supplement_cue", "")).strip().lower() == "yes"]


def supplement_item(item):
    """The item as it is judged on supplement hits: without match parts
    (a supplement has no parts)."""
    return dict(item, match={k: v for k, v in item["match"].items() if k != "parts"})


def found_with_supplements(rows, supp_rows, item, mode, keep_negated=False):
    """The rows that make the item found: the paper's hit rows and, for an
    item with `supplements: true`, its supplement hit rows that can count
    (supplement_rows). supp_rows: the paper's supplement hits (empty or
    None: no supplements read)."""
    found = found_rows(rows, item, mode, keep_negated)
    if supp_rows and counts_supplements(item):
        found = found + found_rows(supplement_rows(supp_rows), supplement_item(item), mode,
                                   keep_negated)
    return found


def modes(item):
    return (LENIENT, STRICT) if is_tool_item(item) else (ALL,)


def found_rows(rows, item, mode, keep_negated=False):
    """The hit rows that make the item found in this mode (empty: not found)."""
    found = [r for r in rows if matches(r, item["match"])
             and (keep_negated or not negated(r))]
    if mode == STRICT:
        found = [r for r in found if r.get("use_basis") == "stated"]
    return found


def judge(rows, items, keep_negated=False):
    """[(item, mode, found rows)] for every judged item and mode of one
    paper, in the order of the items file."""
    return [(item, mode, found_rows(rows, item, mode, keep_negated))
            for item in judged_items(items) for mode in modes(item)]


def column_name(item, mode):
    """Column name in the paper x item table: the item id, with "_strict"
    added for the strict judgement of a tool item."""
    return item["id"] + ("_strict" if mode == STRICT else "")
