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

"found" means the tool found the item. Whether that is taken as
"reported" depends on the item's measured error (see the evaluation).
"""

LENIENT, STRICT, ALL = "lenient", "strict", "all"


def matches(row, match):
    """Does a hit row belong to an item (its `match` in the items file)?"""
    if row["dimension"] != match["dimension"]:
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


def judged_items(items):
    """Items the tool judges: active, with a match."""
    return [i for i in items if i.get("match") and i.get("status") == "active"]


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
