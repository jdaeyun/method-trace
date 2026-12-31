"""One number per paper from its values (paper_values.csv).

A paper gives a number such as I2 many times. To compare papers, one
number of each is needed, and which one is a decision of the study, not of
the tool: a profile writes it down under `per_paper` of a values entry
(values.py):

    values:
      - name: I2
        pattern: ...
        per_paper:
          take: first          # first, median, smallest or largest
          order: [abstract, [results, other, unknown], tables_figures]
          within: [0, 100]     # leave out numbers outside this range
          shares_as_percent: true

Values that count are single estimates: not a range ("0-40%"), and no
bound or cut-off ("> 50%": relation empty, =, or about). order names the
parts of the paper that count, those named first being read first; parts in
one inner list are read together, in the order of the paper. Values of
other parts (the cut-offs of the Methods) do not count. take: first is the first
value in that order; median, smallest and largest are over all values
that count (a value written twice, in the abstract and the results,
counts twice).

shares_as_percent: a paper that writes 0.45 for 45% gets 45. This is done
only when none of its values that count has a % sign or is above 1, and
one is between 0 and 1.

The table has paper_id and one column per entry with per_paper: the
number; NONE for a paper that was read and has no such value; empty for
a paper that was not read. `methodtrace map --numbers` takes it. The rows
of values.csv the number was taken from have used = 1.
"""
from statistics import median

if __package__:
    from .profile_options import PART_NAMES
    from .values import fmt
else:
    from profile_options import PART_NAMES
    from values import fmt

NONE = "none"
TAKE = ("first", "median", "smallest", "largest")
KEYS = ("take", "order", "within", "shares_as_percent")
DEFAULT_ORDER = ["abstract", ["results", "other", "unknown"], "tables_figures"]
# relations of an estimate (values.RELATION): none written, equal, about
ESTIMATE = ("", "=", "~", "\u2248")


def _groups(order):
    return [g if isinstance(g, list) else [g] for g in order]


def check_per_paper(entry, where="profile"):
    """Raise ValueError if the entry's per_paper is not as described above."""
    rule = entry.get("per_paper")
    if rule is None:
        return
    at = f"{where}: values {entry.get('name')}: per_paper"
    if not isinstance(rule, dict) or set(rule) - set(KEYS):
        raise ValueError(f"{at} takes {', '.join(KEYS)}")
    if rule.get("take") not in TAKE:
        raise ValueError(f"{at}: take must be {', '.join(TAKE[:-1])} or {TAKE[-1]}")
    order = rule.get("order", DEFAULT_ORDER)
    parts = [p for g in _groups(order) for p in g] if isinstance(order, list) else []
    if (not parts or any(not isinstance(p, str) or p not in PART_NAMES for p in parts)
            or len(set(parts)) < len(parts)):
        raise ValueError(f"{at}: order must be a list of part names, each once ({', '.join(PART_NAMES)})")
    within = rule.get("within")
    if within is not None and not (isinstance(within, list) and len(within) == 2
                                   and all(isinstance(x, (int, float)) and not isinstance(x, bool)
                                           for x in within) and within[0] < within[1]):
        raise ValueError(f"{at}: within must be two numbers, the smaller one first")
    if not isinstance(rule.get("shares_as_percent", False), bool):
        raise ValueError(f"{at}: shares_as_percent must be true or false")


def numbers_too(profile):
    """The names of the entries that give one number per paper."""
    return [e["name"] for e in profile.get("values") or [] if e.get("per_paper")]


def _is_percent(row):
    """A % sign after the number, or in the heading of its table cell."""
    head = row["sentence"][:row["start"]] if row["source"] == "table" else ""
    return bool(row["unit"]) or "%" in head


def paper_value(rows, rule):
    """(number or None, the rows it is from) of one entry's value rows of
    one paper (values.extract_values)."""
    groups = _groups(rule.get("order", DEFAULT_ORDER))
    rank = {p: k for k, g in enumerate(groups) for p in g}
    use = [(rank[r["part"]], float(r["value"]), r) for r in rows
           if r["value"] != "" and r["relation"] in ESTIMATE and r["part"] in rank]
    if (rule.get("shares_as_percent") and any(0 < x < 1 for _, x, _ in use)
            and all(0 <= x <= 1 and not _is_percent(r) for _, x, r in use)):
        use = [(k, round(100 * x, 10), r) for k, x, r in use]
    low, high = rule.get("within") or (float("-inf"), float("inf"))
    use = sorted((u for u in use if low <= u[1] <= high), key=lambda u: u[0])     # stable
    if not use:
        return None, []
    numbers = [x for _, x, _ in use]
    if rule["take"] == "median":
        return median(numbers), [r for _, _, r in use]
    x = {"first": numbers[0], "smallest": min(numbers), "largest": max(numbers)}[rule["take"]]
    return x, [next(r for _, y, r in use if y == x)]


def paper_line(rows, profile, read=True):
    """The row of paper_values.csv (without paper_id) of one paper, and
    used = 1 in the rows its numbers are from (in place). read: False for
    a paper that could not be read."""
    line = {}
    for entry in profile.get("values") or []:
        if not entry.get("per_paper"):
            continue
        x, used = paper_value([r for r in rows or [] if r["item"] == entry["name"]], entry["per_paper"])
        for r in used:
            r["used"] = 1
        line[entry["name"]] = (fmt(x) if x is not None else NONE) if read else ""
    return line
