"""The rows of a PDF table, from the positions of its pieces of text
(see table_grid).

Rows: the vertical extents of all pieces are joined where they
overlap. A gap between them is a row break when gaps are of two
kinds (small ones between the lines of a cell, larger ones between
rows), or when a horizontal rule lies in it. When all gaps are alike,
each line is a row (tables of short cells).
A row whose columns all have the same lines, or whose lines nearly
all have a piece in the first column and in another column, is split
into one row per line (short rows that are not spaced apart). Else a
row with several lines of values (numbers in two or more columns) is
split at these lines (value_rows). The edges of coloured bands behind
the rows (row stripes) are row breaks too (band_edges). In a table with
a rule or a band for each row, what lies between two of them is one
row (ruled_rows); a rule that leaves out the first column lies between
the rows of one group, whose label is one cell over them (tall_cells).
Rows are then joined where the lines are of two distances, nearer in
a cell than between rows (pitched_rows), where the lines of a cell lie
around the line of the other cells (centred_rows), and where a line only goes on
with the values or the cells above it (value_under_value, wrapped_cells).
In a table of texts the rows are found from how their cells are set, when
the distances do not show them (aligned_rows).
A row is cut where a column goes on after an empty line
(rows_with_holes). A label in the middle of several rows is one cell
over them (centred_labels). The lines of a tall label that came into the
rows beside it go back to its first row (off_line_cells,
labels_over_rows), and so does the rest of a number (open_numbers).
The columns of values show the rows over the whole height of the table
(whole_rows).
Last, a rule between lines with cells in several columns ends a row
(rows_between_rules), and lines half a line apart in other columns are
one (half_lines).
"""
import re
from collections import Counter

if __package__:
    from .table_columns import (
        _goes_on, _join, _lines, _MARKS, _middle, _NUMBER, _span, _text, _TO, _value_line, CITED, GOES_ON_START, INDENT, is_value, NEXT_WORDS, only_values, OPEN_LABEL, OPEN_VALUE,
        OVERLAP, several_values, SMALL_ROW)
else:
    from table_columns import (
        _goes_on, _join, _lines, _MARKS, _middle, _NUMBER, _span, _text, _TO, _value_line, CITED, GOES_ON_START, INDENT, is_value, NEXT_WORDS, only_values, OPEN_LABEL, OPEN_VALUE,
        OVERLAP, several_values, SMALL_ROW)


HALF_LINE = 0.6      # lines this near (in text heights) are the lines of cells centred beside each other
ROW_GAP = 2.0        # a row break is at least this many times the usual gap between lines
FULL_RULE = 0.7      # a rule over this share of the table's width can end the header
HEADER_LINES = 3     # a header of more lines than this has at least as many lines below it
RULED_ROWS = 4       # a table with more rules or band edges than this may have one for each row
RULED_MULTI = 0.1    # ... unless more than this share of the spaces between them hold several rows
SAME_PITCH = 0.95    # ... or their lines are as far apart as lines on both sides of a rule
PART_RULE = 0.3      # a rule over this share of the table's width can lie between two rows
WIDER = 0.2          # a gap this many heights wider than another is wider

# A cell that goes on in the next line ("28.8 (24.8 to", "12 \u00b1")
GOES_ON = re.compile(r"(?:[\u00b1/,\u2013\ufffe]|\bto)$")
DENSE_SHARE = 0.7    # share of a row's lines with a first-column piece and another piece
ONE_COLUMN = 0.9     # share of a column's lines that are values: it tells the rows alone
WITH_ANOTHER = 0.7   # ... together with another one
WITH_VALUE = 0.7     # share of a table's lines with a value of such a column
ONE_PITCH = 0.8      # share of the distances between lines that fit one distance
NEXT_LINE = 2.2      # a label goes on in a line at most this many heights below
PITCH = 0.03         # line distances that differ by at most this many heights are the same
CELL_PITCH = 1.6     # the lines of one cell are at most this many heights apart
PITCH_STEP = 0.05    # rows are at least this many heights further apart than the lines of a cell
CLOSER = 0.95        # lines this much nearer than the rows (share of their distance) are one label
PLUS_MINUS = re.compile(r"\u00b1$|^\W?\s?[\d.]+$")

# A word with a capital, not an abbreviation: a new label
CAPITAL = re.compile(r"[A-Z](?![A-Z])")
STARTS = re.compile(r"[A-Z\d<>\u2264\u2265+]|[-\u2212\u2013\u2014](?:\s?[\d.]|$)|\.\d")      # the start of a label or a value
FEW_COLUMNS = 4      # columns of a table whose rows may hold several full lines of text
LABEL_ROOM = 0.5     # letter heights that are left beside a word that had room on a line
OPEN_NUMBER = re.compile(rf"(?:^|\s){_NUMBER}{_MARKS}\s?(?:\u00b1|[(\[]\s?(?:95\s?%\s?CI[:,]?\s?)?(?:{_NUMBER}(?:{_TO})?)?)$")
REST_OF_NUMBER = re.compile(rf"(?:[-\u2013]\s?)?(?:{_NUMBER}{_TO})?{_NUMBER}\s?[)\]]{_MARKS}")
ONE_NUMBER = re.compile(_NUMBER + _MARKS)
IN_BRACKETS = re.compile(rf"[(\[][^()\[\]]*\d[^()\[\]]*[)\]]{_MARKS}")
WITH_BRACKET = re.compile(rf"{_NUMBER}{_MARKS}\s?{IN_BRACKETS.pattern}")
HOLE = 0.8           # an empty stretch of a column this many heights high lies between two rows
NAMED = 0.8          # share of the names in a later column that have values beside them, if each is a row
EVEN = 2             # this many cells of two (four) lines around a line of one show that cells are centred
OFF_LINE = 0.25      # the rest of a cell this many heights off the line of its row belongs to the row above
LEFT_OVER = 0.1      # share of the lines that may not fit cells set in the middle of their rows
LEFT_LABELS = 0.3    # share of the rows that may not fit labels set in the middle of several rows
MIDDLE_OFF = 0.35    # a label this near (in distances of rows) to the middle of the rows between two rules is theirs
GROUP_ROWS = 0.3     # share of the rows without a cell in a column whose cells stand for several rows
WRAP_GAP = 0.8       # a cell goes on in a line at most this many heights below
AS_FAR = 0.97         # lines at least this share of the distance of rows apart are as far apart as rows
MARK_LENGTH = 2        # a cell of so few letters is a mark (x, NR), not the start of a text
BRACKET_LINES = 3       # a bracket closes at most this many rows further down
# Rows found from how their cells are set (aligned_rows)
LINE_OFF = 0.2       # pieces this many heights apart are on one line
VALUE_CELLS = 0.2    # ... not in a table with more than this share of values
BLOCK_LINES = 60     # a row has at most this many lines
ONE_STEP = 1.3       # lines further apart than this (in line distances) have an empty line between them
OFF_PLACE = 0.25     # a cell this far (in line distances) from the top or the middle of its row is not set there
SHORT_CELLS = 8      # this many cells shorter than their rows show how the cells are set
UNFIT = 0.05         # share of the cells that may not be set like the others
FULL_ROWS = 0.75     # share of the rows that have a label and half of the columns


def _row_groups(pieces, size, rules, cols=()):
    """Pieces grouped into rows, top to bottom."""
    bands = []  # [top, bottom, pieces]
    for p in sorted(pieces, key=lambda p: -p["top"]):
        # overlapping by more than a superscript or a loose box
        if bands and p["top"] - bands[-1][1] > OVERLAP * size:
            bands[-1][1] = min(bands[-1][1], p["bottom"])
            bands[-1][2].append(p)
        else:
            bands.append([p["top"], p["bottom"], [p]])
    if len(bands) < 2:
        return [b[2] for b in bands], None
    gaps = [bands[k][1] - bands[k + 1][0] for k in range(len(bands) - 1)]
    usual = sorted(gaps)[len(gaps) // 2]
    cut = max(ROW_GAP * usual, usual + 0.25 * size)
    two_kinds = any(g > cut for g in gaps)
    breaks, ruled = [], []
    for k, g in enumerate(gaps):
        low, high = bands[k + 1][0], bands[k][1]
        here = [share for y, share in rules if low - 1 <= y <= high + 1]
        rule = bool(here)
        if rule:
            ruled.append((k, max(here)))
        if rule or not two_kinds or g > cut:
            breaks.append(k)
    rows, current = [], []
    for k, band in enumerate(bands):
        current += band[2]
        if k in breaks or k == len(bands) - 1:
            rows.append(current)
            current = []
    # the header ends at the first rule across most of the table
    # (FULL_RULE) with pieces in two or more columns above it (not a
    # title line alone; a short rule under a heading over some columns
    # does not end the header), or in one when a row of values follows
    # (only_values; not a title over several columns with a rule under
    # that row too: "Trial A" over "Dose | 10 | 20")
    first_rule = None
    for k, share in ruled:
        above = [p for band in bands[:k + 1] for p in band[2]]
        if share < FULL_RULE:
            continue
        # more lines above it than below it: the rule under the table
        # (the rules further down are no header rules either)
        n_above = len(_lines(above, size))
        if n_above > max(HEADER_LINES,
                         len(_lines([p for band in bands[k + 1:] for p in band[2]], size))):
            break
        at = {_span(p, cols) for p in above}
        alone = (only_values(bands[k + 1][2], cols)
                 and (all(n == 1 for _, n in at) or dict(ruled).get(k + 1, 0) < FULL_RULE))
        if len({c for c, _ in at}) >= min(2, len(cols)) or alone:
            first_rule = bands[k][1]
            break
    return rows, first_rule


def value_rows(lines, cols, size):
    """Lines not spaced apart, cut into rows at the lines of values: a
    line with values in two or more columns after the first (and at least
    half as many as the line with the most, and half of its pieces)
    starts a row; in a table with one column of values, a line with a
    value and a text after the first column does. Not a line that goes on cells of the line above (an
    open bracket, "\u00b1" or "to" at their end), nor one without a label
    whose values are all in brackets (an interval under its estimate).
    The other lines belong to the row above, but a line with a label
    only may be a group row, or start the label of the row below
    (_starts_row), and so may one with values that are too few to start a row,
    right under a row of values with a label ("HF, n (%)" with its P
    value under "Male | 774 | 544"). A name in a later column with nothing
    but values beside it starts one too (NAMED). None if fewer than two lines start a row, or fewer
    than there are other lines with a label and cells."""
    found, goes_on = [], {}
    for line in lines:
        rest = [p for p in line if _span(p, cols)[0] > 1]
        values = [p["text"].strip() for p in rest if is_value(p["text"])]
        carried = 0
        for p in line:
            col, text = _span(p, cols)[0], p["text"].strip()
            is_open = goes_on.get(col, (False, 0))
            carried += col > 1 and is_open[0]
            depth = max(0, is_open[1] + sum(text.count(c) for c in "([")
                        - sum(text.count(c) for c in ")]"))
            goes_on[col] = (depth > 0 or bool(GOES_ON.search(text)), depth)
        label = [p for p in line if _span(p, cols)[0] == 1]
        in_brackets = not label and all(v[:1] in "([" for v in values)
        found.append(dict(line=line, label=min(label, key=lambda p: p["left"]) if label else None,
                          rest=len(rest), values=len(values),
                          own=not in_brackets and carried < max(1, 0.5 * len(rest))))
    most = max(f["values"] for f in found)
    # one column of values: a value beside a text that is not in the first
    # column ("Women | 20" under a label over several rows) starts a row
    fewest = 2 if most > 1 else 1
    starts = [f["own"] and f["values"] >= max(fewest, 0.5 * most) and f["values"] >= 0.5 * f["rest"]
              and f["rest"] >= 2 for f in found]
    # names in a later column, nearly each with nothing but values beside
    # it ("Men | 21" and "Women | 22", next to "Sex | ... | 0.31")
    names = {}
    for k, line in enumerate(lines):
        for p in line:
            c, span = _span(p, cols)
            if c > 1 and span == 1 and not is_value(p["text"]):
                names.setdefault(c, []).append(k)
    for on in names.values():
        beside = [k for k in on if found[k]["values"] == found[k]["rest"] - 1 > 0 and found[k]["own"]]
        if len(beside) >= max(3, NAMED * len(on)):
            for k in beside:
                starts[k] = True
    # rows with a label and other cells, but not of values: not a table of values
    others = sum(bool(f["label"]) and f["rest"] > 0 and not s for f, s in zip(found, starts))
    if sum(starts) < max(2, others):
        return None
    rows = []
    for k, f in enumerate(found):
        opens = f["label"] and not f["rest"]
        if k and starts[k - 1] and found[k - 1]["label"] and f["label"] and f["own"] and 0 < f["values"] == f["rest"]:
            opens = True
        if not rows or starts[k] or (opens and _starts_row(found, k, size)):
            rows.append([])
        rows[-1] += f["line"]
    return rows


def _starts_row(found, k, size):
    """Whether line k of value_rows, a label without other cells, starts
    a row (a group row, "Age group") rather than going on the label
    above it. By the wider gap, else the indent (a label goes on
    indented; the rows of a group are indented under its name), else a
    capital letter."""
    def edge(n, side, pick):
        return pick(p[side] for p in found[n]["line"])
    own = found[k]["label"]
    above = edge(k - 1, "bottom", min) - own["top"]
    below = own["bottom"] - edge(k + 1, "top", max) if k + 1 < len(found) else above
    if abs(above - below) > WIDER * size:
        return above > below
    before = next((f["label"] for f in reversed(found[:k]) if f["label"]), None)
    after = next((f["label"] for f in found[k + 1:] if f["label"]), None)
    indent = INDENT * size
    if before and own["left"] - before["left"] > indent:
        return False
    if after and after["left"] - own["left"] > indent:
        return True
    if before and before["left"] - own["left"] > indent:
        return True
    return own["text"].strip()[:1].isupper()


def _split_aligned(row, cols, size):
    """A row that holds several rows not spaced apart, split: one row per
    line when its columns all have the same lines (same baselines), or
    when most of its lines (DENSE_SHARE) have a piece in the first column
    and a piece in another column (a list of short cells); else at the
    lines of values, if there are two or more (value_rows); else a new
    row at each block of lines with a first-column piece, when there are
    two or more blocks (long cells that run over several lines)."""
    lines = _lines(row, size)
    if len(lines) < 2 or len(cols) < 2:
        return [row]
    first = [{_span(p, cols)[0] for p in line} for line in lines]
    used = set().union(*first)
    if len(used) >= 2 and all(f == used for f in first):
        return lines
    with_first = sum(1 in f for f in first)
    with_other = sum(bool(f - {1}) for f in first)
    if (len(lines) >= 3 and with_first >= DENSE_SHARE * len(lines)
            and with_other >= DENSE_SHARE * len(lines)):
        return lines
    rows = numbered_lines(lines, cols)
    if rows:
        return rows
    if len(cols) >= 3:
        rows = value_rows(lines, cols, size)
        if rows:
            return rows
    # two columns: a list of labels, most of them with a value ("Gender",
    # "Male/female | 37/28", "Age", "Median | 56.5"); wrapped_labels joins
    # the labels over several lines
    if len(cols) == 2 and all(1 in f for f in first):
        with_value = [k for k, line in enumerate(lines)
                      if any(_span(p, cols)[0] == 2 and is_value(p["text"]) for p in line)]
        if len(with_value) >= 3 and len(with_value) >= 0.9 * with_other and several_values(lines, cols):
            return lines
    # two or more separate blocks of the first column (a label, lines
    # without one, another label): a new row starts at each block
    starts = [k for k, f in enumerate(first) if 1 in f and (k == 0 or 1 not in first[k - 1])]
    if len(starts) >= 2:
        cuts = [0] + starts[1:] + [len(lines)]
        return [[p for line in lines[a:b] for p in line] for a, b in zip(cuts, cuts[1:])]
    return [row]


def group_titles_off(row, cols, size):
    """A row with the bold title of a group of rows in it ("Heart disease"
    over "Doe (3) | UK | 25"), cut over and under each: the title stands
    alone and in bold, and the next line, not in bold, has a cell beside its
    label (inside the row two: there a label in bold may stand beside a
    long text)."""
    lines, cuts = _lines(row, size), {0}
    for k, (line, after) in enumerate(zip(lines, lines[1:])):
        label = min(after, key=lambda p: p["left"])
        if (len(line) == 1 and line[0].get("bold") and _span(line[0], cols)[0] == 1
                and len(after) > (k > 0) + 1 and not label.get("bold", True)):
            cuts |= {k, k + 1}
    ends = sorted(cuts) + [len(lines)]
    return [[p for line in lines[a:b] for p in line] for a, b in zip(ends, ends[1:])]


def rows_of_values(row, cols, size):
    """A row in which values stand under values (several_values) that do
    not go on with them, cut once more at its lines of values: a line
    with few values beside one with many ("Normal | 119 (58.9%) | 286
    (54.2%)" under a line with an odds ratio, an interval and a P value)."""
    lines = _lines(row, size)
    if len(lines) < 2 or len(cols) < 3 or not several_values(lines, cols):
        return [row]
    rows = value_rows(lines, cols, size)
    if not rows or len(rows) < 2:
        return [row]
    return [r for part in rows for r in rows_of_values(part, cols, size)]


def numbered_lines(lines, cols):
    """The lines cut into rows at the numbers of a list ("1", "2", "3")
    in the first column, or None: at least three, each one more than the
    number before and on a line of its own, and nothing else in that column."""
    first = [(k, p["text"].strip()) for k, line in enumerate(lines) for p in line
             if _span(p, cols)[0] == 1]
    if len(first) < 3 or not all(re.fullmatch(r"\d{1,3}\.?", text) for _, text in first):
        return None
    numbers = [int(text.rstrip(".")) for _, text in first]
    if any(b != a + 1 for a, b in zip(numbers, numbers[1:])) or len({k for k, _ in first}) < len(first):
        return None  # two numbers on one line would give a row without cells
    cuts = [0] + [k for k, _ in first[1:]] + [len(lines)]
    return [[p for line in lines[a:b] for p in line] for a, b in zip(cuts, cuts[1:])]


def value_under_value(rows, cols, size):
    """The body rows, with a row that only goes on with the values above
    it joined to them: values in brackets without a row label ("(0.89-
    1.10)" under "0.99"), or a value cut at its \u00b1 sign ("0.17" under
    "82.30 \u00b1"), in two or more columns."""
    out = [list(rows[0])] if rows else []
    for row in rows[1:]:
        above = {_span(p, cols)[0]: p["text"].strip() for p in _lines(out[-1], size)[-1]}
        here = {_span(p, cols)[0]: p["text"].strip() for p in row}
        values = [c for c in here if c > 1]
        label = 1 in here
        cut = (len(values) >= 2 and all(
            c in above and PLUS_MINUS.search(above[c])
            and (above[c].endswith("\u00b1") or here[c].startswith("\u00b1")) for c in values)
            and not (label and any(_span(p, cols)[0] == 1 for p in out[-1])))
        # every value of the row goes on with an open "\u00b1" above: no row of
        # its own, even with the rest of a label ("Average Hearing | 20.67
        # \u00b1" over "Threshold | 13.23")
        cut = cut or bool(values) and all(
            c in above and above[c].endswith("\u00b1") and is_value(here[c]) for c in values)
        bracket = (not label and len(row) >= 2 and all(_span(p, cols)[1] == 1 for p in row)
                   and all(GOES_ON_START.match(p["text"].strip()) for p in row)
                   and all(c in above for c in values)
                   and not all(GOES_ON_START.match(v) for c, v in above.items() if c > 1))
        if cut or bracket:
            out[-1] += row
        else:
            out.append(list(row))
    return out


def whole_rows(rows, cols, size):
    """The body rows, with those divided that hold several rows by the
    columns of values, looked at over the whole height of the table. A
    column of values has a whole value (whole_values) in nearly each of
    its lines. A row is divided at the lines in which
    - one such column (ONE_COLUMN of its lines are values) has a value,
      when most lines of the table (WITH_VALUE) have one and they lie at
      even distances from the top to the bottom (even_lines); or
    - two such columns (WITH_ANOTHER of their lines) both have one.
    The other pieces go to the nearest of these lines."""
    found = [whole_values(row, cols) for row in rows]

    def columns_of_values(share):
        own = Counter(_span(p, cols)[0] for row in rows for p in row if _span(p, cols)[1] == 1)
        whole = Counter(c for values in found for c, _ in values)
        return {c for c, n in own.items() if c > 1 and n >= 4 and whole[c] >= share * n}

    alone = columns_of_values(ONE_COLUMN)
    heights = {y for values in found for c, y in values if c in alone}
    lines = _lines([p for row in rows for p in row], size)
    heights = [y for y in (next((_middle([p]) for p in line if _middle([p]) in heights), None) for line in lines)
               if y is not None]
    if len(heights) < WITH_VALUE * len(lines) or not even_lines(heights, size):
        alone = set()
    pairs = columns_of_values(WITH_ANOTHER)
    out = []
    for row, values in zip(rows, found):
        at = {}     # {height of a line: its columns with a value}
        for c, y in values:
            at.setdefault(next((z for z in at if abs(z - y) <= 0.5 * size), y), set()).add(c)
        at = sorted((y for y, named in at.items() if named & alone or len(named & pairs) > 1), reverse=True)
        if len(at) < 2:
            out.append(row)
            continue
        parts = [[] for _ in at]
        for p in row:
            parts[min(range(len(at)), key=lambda k: abs(at[k] - _middle([p])))].append(p)
        out += parts
    return out


def whole_values(row, cols):
    """[(column, height), ...] of the values with a digit in a row that
    are whole: no value cut at the end of its line ("0.72-", "82.30
    \u00b1"), and not a part of one that is, or of one whose next line
    starts as the rest of a value does ("\u00b1 5.28", "(0.89-1.10)")."""
    columns_of = {}
    for p in sorted(row, key=lambda p: -p["top"]):
        c, n = _span(p, cols)
        if n == 1:
            columns_of.setdefault(c, []).append((p["text"].strip(), _middle([p])))
    out = []
    for c, own in columns_of.items():
        # whether each piece goes on with the one above it
        rest = [False] + [bool(OPEN_VALUE.search(above) or GOES_ON.search(above) or GOES_ON_START.match(text))
                          for (above, _), (text, _) in zip(own, own[1:])]
        for (text, y), before, after in zip(own, rest, rest[1:] + [False]):
            if not before and not after and is_value(text) and any(ch.isdigit() for ch in text):
                out.append((c, y))
    return out


def even_lines(heights, size):
    """Whether lines lie at even distances: most of the distances (ONE_PITCH)
    are the middle one, or a whole number of times it."""
    heights = sorted(heights, reverse=True)
    steps = sorted(a - b for a, b in zip(heights, heights[1:]) if a - b > 0.5 * size)
    if len(steps) < 3:
        return False
    pitch = steps[len(steps) // 2]
    return sum(round(s / pitch) >= 1 and abs(s / pitch - round(s / pitch)) <= 0.15 for s in steps) >= ONE_PITCH * len(steps)


def pitched_rows(rows, cols, size):
    """The body rows joined by the distances between their lines, when
    there are two kinds: the lines of one cell a fixed distance apart,
    the rows a little more. Not when more than a few of the rows so
    joined are not the lines of one (_one_row)."""
    if len(rows) < 5 or len(cols) < 2:
        return rows
    low = [min(p["bottom"] for p in row if p["bottom"] <= min(q["bottom"] for q in row) + 1) for row in rows]
    apart = [a - b for a, b in zip(low, low[1:])]
    near = min(apart)
    tight = [d <= near + PITCH * size for d in apart]
    wide = sorted(d for d, same in zip(apart, tight) if not same)
    if (near > CELL_PITCH * size or min(sum(tight), len(wide)) < 2
            or wide[0] < near + PITCH_STEP * size):
        return rows
    groups = [[0]]
    for k, same in enumerate(tight, 1):
        if same:
            groups[-1].append(k)
        else:
            groups.append([k])
    usual = wide[len(wide) // 2] + PITCH_STEP * size
    widest = max((p["right"] for row in rows for p in row if _span(p, cols) == (1, 1)), default=0)
    several = [g for g in groups if len(g) > 1]
    wrong = [g for g in several
             if (g[-1] < len(apart) and apart[g[-1]] > usual and _label_only(rows[g[-1]], cols))
             or not _one_row([rows[k] for k in g], cols, near, widest, size)]
    if len(wrong) > RULED_MULTI * len(several):
        return rows      # among others: group headings nearer to the row above
    out = []
    for g in groups:
        out += [rows[k] for k in g] if g in wrong else [[p for k in g for p in rows[k]]]
    return out


def _label_only(row, cols):
    return all(_span(p, cols)[0] == 1 for p in row)


def _one_row(rows, cols, near, widest, size):
    """Whether rows near to each other can be the lines of one row. All
    its cells start in its first line, so the later ones have no new
    column, and none has a label and most of the other cells (unless more
    of the texts go on from line to line than start, and no value but one
    in brackets stands in the new column); a label does not
    start with a capital when its first word had room in the line above
    (widest: the right edge of the labels); no column leaves a line out;
    and no values stand under values."""
    def label(row):
        return [p for p in sorted(row, key=lambda p: p["left"]) if _span(p, cols)[0] == 1]
    first = {_span(p, cols)[0] for p in rows[0]}
    texts = sum(_more_go_on(above, row, cols, size) for above, row in zip(rows, rows[1:])) > 0
    for above, row in zip(rows, rows[1:]):
        here, own = {_span(p, cols)[0] for p in row}, label(row)
        new = [p for p in row if _span(p, cols)[0] not in first]
        if (any(is_value(p["text"]) and not GOES_ON_START.match(p["text"]) for p in new) if texts else
                new or (own and 1 < len(here) >= 0.75 * len(first))):
            return False
        before = label(above)
        if here == {1} and before:
            text = _join(p["text"] for p in own)
            if text[:1].isupper():
                word = (own[-1]["right"] - own[0]["left"]) * (len(text.split()[0]) + 1) / len(text)
                if before[-1]["right"] + word <= widest:
                    return False
    lines, at = _lines([p for row in rows for p in row], size), {}
    for line in lines:
        for p in line:
            at.setdefault(_span(p, cols)[0], []).append(p["bottom"])
    if any(a - b > 1.5 * near for ys in at.values() for a, b in zip(ys, ys[1:])):
        return False
    return not several_values(lines, cols)


def ruled_rows(rows, cols, rules, edges, size):
    """The body rows of a table with a rule or the edge of a band (edges)
    for each row: what lies between two of them is one row, whose further
    lines are wrapped text. Not when more than RULED_MULTI of the spaces
    hold several lines of values, or when the lines in them are as far
    apart as the lines on both sides of a rule (each line is a row)."""
    ys = {round(r[0]) for r in rules if r[1] >= FULL_RULE} | {round(y) for y in edges}
    if len(ys) <= RULED_ROWS or len(rows) < RULED_ROWS:
        return rows
    ys |= {round(r[0]) for r in rules if len(r) > 2 and r[1] >= PART_RULE}
    spaces = {}
    for row in rows:
        spaces.setdefault(sum(y > _middle(row) for y in ys), []).append(row)
    if len(spaces) < RULED_ROWS:
        return rows
    spaces = [spaces[k] for k in sorted(spaces)]
    lines = [_lines([p for row in space for p in row], size) for space in spaces]
    several = [sum(_value_line(line, cols) for line in found) >= 2 for found in lines]
    if sum(several) > RULED_MULTI * len(spaces):
        several = [several_values(found, cols) for found in lines]
    if sum(several) > RULED_MULTI * len(spaces):
        return rows
    at = [[min(p["bottom"] for p in line) for line in found] for found in lines]
    within = sorted(a - b for ys_ in at for a, b in zip(ys_, ys_[1:]))
    across = sorted(a[-1] - b[0] for a, b in zip(at, at[1:]))
    if within and within[len(within) // 2] >= SAME_PITCH * across[len(across) // 2]:
        return rows
    out = []
    for space, keep in zip(spaces, several):
        out += space if keep else [[p for row in space for p in row]]
    return out


def centred_rows(rows, cols, size):
    """The body rows, with the lines of cells set in the middle of their
    row joined: by the cores of the rows. The core of a row is the line of
    a cell of one line; the lines of the other cells lie around it, so
    that their middle is the core (a label of two lines, half a line above
    and half a line below its values). A label of an even number of lines
    around a core is never found where cells start at the top of the row;
    tables without EVEN such labels are left as they are."""
    lines = _lines([p for row in rows for p in row], size)
    at = {}      # column: [(y, pieces)]
    for line in lines:
        here = {}
        for p in line:
            here.setdefault(_span(p, cols), []).append(p)
        for (c, span), ps in here.items():
            if span == 1:
                at.setdefault(c, []).append((sum(p["bottom"] for p in ps) / len(ps), ps))
    steps = [a - b for cells in at.values() for (a, _), (b, _) in zip(cells, cells[1:])]
    steps = [d for d in steps if d > 0.4 * size]
    if not steps:
        return rows
    pitch = min(steps)
    # quickly: lines that stand halfway between the lines of a cell
    between = sum(any(c not in here and c in above and abs((above[c] + below[c]) / 2 - y) <= 0.15 * pitch
                      for c in below) for above, (y, here), below in _neighbours(at))
    if between < EVEN:
        return rows
    best = None
    for core_col, own in at.items():
        cores = [y for y, _ in own]
        found, even, left = {}, 0, 0
        for c, cells in at.items():
            if c == core_col:
                continue
            blocks = _centred_blocks([y for y, _ in cells], cores, pitch)
            left += len(cells) - sum(b - a for _, a, b in blocks)
            if any(b - a > 1 for _, a, b in blocks):    # labels, texts: seldom an empty cell
                left += len(cores) - len(blocks)
            for k, a, b in blocks:
                if b - a > 1:
                    found.setdefault(k, []).append((c, a, b))
                    even += (b - a) % 2 == 0
        # a label in the middle of several rows is no core: most cells of
        # the row have one line, on the core, and no values stand under
        # values
        for k in list(found):
            if any(sum(any(is_value(p["text"].strip()) for p in ps) for _, ps in at[c][a:b]) > 1
                   for c, a, b in found[k]):
                even -= sum((b - a) % 2 == 0 for _, a, b in found.pop(k))
                continue
            alone = sum(any(abs(y - cores[k]) <= 0.15 * pitch for y, _ in cells)
                        for c, cells in at.items() if c not in {b[0] for b in found[k]})
            if alone < len(found[k]):
                even -= sum((b - a) % 2 == 0 for _, a, b in found.pop(k))
        if (even >= EVEN and left <= LEFT_OVER * sum(len(cells) for cells in at.values())
                and (best is None or left < best[0])):
            best = (left, core_col, found)
    if best is None:
        return rows
    _, core_col, found = best
    cores = [y for y, _ in at[core_col]]
    out = [list(row) for row in rows]
    for k, blocks in found.items():
        take = [p for c, a, b in blocks for _, ps in at[c][a:b] for p in ps]
        take += [p for c, cells in at.items() if c not in {b[0] for b in blocks}
                 for y, ps in cells if abs(y - cores[k]) <= 0.15 * pitch for p in ps]
        ids = {id(p) for p in take}
        out = [[p for p in row if id(p) not in ids] for row in out] + [take]
    out = [row for row in out if row]
    return sorted(out, key=lambda row: -(max(p["bottom"] for p in row) + min(p["bottom"] for p in row)))


def _neighbours(at):
    """For each line: the columns of the line above, (height, columns) of
    the line, the columns of the line below."""
    lines = {}
    for c, cells in at.items():
        for y, _ in cells:
            lines.setdefault(round(y), {})[c] = y
    lines = [lines[y] for y in sorted(lines, reverse=True)]
    return [(a, (sum(b.values()) / len(b), b), c) for a, b, c in zip(lines, lines[1:], lines[2:])]


def centred_labels(rows, cols, size):
    """(rows, {id of a piece: number of rows}): the cells that stand in
    the middle of several rows, without a rule that shows it ("Sex | 0.31"
    halfway between "Male | 21" and "Female | 22"). Here the label is the
    core, and the rows lie around it. The label moves to the first of its
    rows. Only when nearly all rows fit such groups, and a label stands
    between two rows, or every label has three rows or five and stands
    beside the middle one."""
    in_row = [{_span(p, cols)[0] for p in row if _span(p, cols)[1] == 1} for row in rows]
    count = {c: sum(c in own for own in in_row) for c in range(1, len(cols) + 1)}
    sub = {c for c, n in count.items() if c > 1 and n > count[1]}
    label = [k for k, own in enumerate(in_row) if 1 in own]
    under = [k for k, own in enumerate(in_row) if own & sub]
    if not sub or len(label) < 2 or len(under) < 4:
        return rows, {}

    def middle(k, which):
        ys = [p["bottom"] for p in rows[k] if (_span(p, cols)[0] in sub) == which]
        return (max(ys) + min(ys)) / 2
    ys = [middle(k, True) for k in under]
    steps = [a - b for a, b in zip(ys, ys[1:]) if a - b > 0.4 * size]
    if not steps:
        return rows, {}
    blocks = _centred_blocks(ys, [middle(k, False) for k in label], sorted(steps)[len(steps) // 2])
    even = sum((b - a) % 2 == 0 for _, a, b in blocks)
    left = len(ys) - sum(b - a for _, a, b in blocks) + len(label) - len(blocks)
    odd = all(b - a > 1 for _, a, b in blocks)
    if not (even or odd) or left > LEFT_LABELS * len(under):
        return rows, {}
    out, tall = [list(row) for row in rows], {}
    for k, a, b in blocks:
        if b - a > 1:
            move = [p for p in rows[label[k]] if _span(p, cols)[0] not in sub]
            ids = {id(p) for p in move}
            out[label[k]] = [p for p in out[label[k]] if id(p) not in ids]
            out[under[a]] += move
            tall.update((i, b - a) for i in ids)
    return [row for row in out if row], tall


def _centred_blocks(ys, cores, pitch):
    """The lines ys of a column shared out to the cores of the rows:
    [(core, first line, end)]. A core takes lines whose middle it is, so
    that as few lines and cores as possible are left over."""
    off = 0.15 * pitch
    best = {0: (0.0, ())}      # lines used: (cost, blocks, the last one first)
    for k, core in enumerate(cores):
        above = sum(y >= core - off for y in ys)    # these lie too high for the next core
        new = {}
        for used, (cost, blocks) in best.items():
            options = [(used, cost + 1.0, blocks)]
            for a in range(used, above):
                for b in range(a + 1, min(a + 8, len(ys)) + 1):
                    middle = (ys[a] + ys[b - 1]) / 2
                    if middle < core - off or (b - a > 1 and ys[b - 2] - ys[b - 1] > 1.3 * pitch):
                        break
                    if middle <= core + off:
                        options.append((b, cost + (a - used) + 0.01 * (b - a - 1), ((k, a, b), blocks)))
            for end, c, found in options:
                if end < above:
                    end, c = above, c + above - end
                if end not in new or c < new[end][0]:
                    new[end] = (c, found)
        best = new
    _, blocks = min(((cost + len(ys) - used, blocks) for used, (cost, blocks) in best.items()),
                    key=lambda found: found[0])
    out = []
    while blocks:
        out.append(blocks[0])
        blocks = blocks[1]
    return out[::-1]


def rows_with_holes(rows, cols, size):
    """The body rows, cut where a column goes on after an empty line
    (HOLE): the text of a cell has none, so what follows is another row."""
    out = []
    for row in rows:
        lines, start, low = _lines(row, size), 0, {}     # low: where each column ended
        for n, line in enumerate(lines):
            here = {}
            for p in line:
                here.setdefault(_span(p, cols)[0], []).append(p)
            if any(c in low and n > low[c][0] + 1
                   and low[c][1] - max(p["top"] for p in ps) > HOLE * size for c, ps in here.items()):
                out.append([p for ln in lines[start:n] for p in ln])
                start, low = n, {}
            low.update({c: (n, min(p["bottom"] for p in ps)) for c, ps in here.items()})
        out.append([p for ln in lines[start:] for p in ln])
    return out


def rows_between_rules(rows, cols, rules, size):
    """Rows cut at the rules that lie between their lines (PART_RULE of
    the width), when both parts have cells in two or more columns: a rule
    under one column alone is no end of a row."""
    out = []
    for row in rows:
        parts = [[]]
        for line in _lines(row, size):
            if parts[-1]:
                above, below = min(p["bottom"] for p in parts[-1]), max(p["bottom"] for p in line)
                if any(share >= PART_RULE and below + 0.5 * size < y < above + 0.3 * size for y, share in rules):
                    parts.append([])
            parts[-1] += line
        kept = [parts[0]]
        for part in parts[1:]:
            if all(len({_span(p, cols)[0] for p in ps}) > 1 for ps in (kept[-1], part)):
                kept.append(part)
            else:
                kept[-1] = kept[-1] + part
        out += kept
    return out


def half_lines(rows, cols, size):
    """The body rows, with those joined that lie half a line apart: a cell
    of two lines, set beside cells of one or three lines and centred on
    them, has its lines between theirs. Three or more such rows in a
    chain (HALF_LINE), none with a cell in a column of the one before,
    are one row, unless values stand under values in them."""
    chains = []
    for row in rows:
        if chains:
            above = _lines(chains[-1][-1], size)[-1]
            apart = min(p["bottom"] for p in above) - max(p["bottom"] for p in row)
            if (apart <= HALF_LINE * size
                    and not {_span(p, cols)[0] for p in above} & {_span(p, cols)[0] for p in row}):
                chains[-1].append(row)
                continue
        chains.append([row])
    out = []
    for chain in chains:
        joined = [p for row in chain for p in row]
        if len(chain) > 2 and not several_values(_lines(joined, size), cols):
            out.append(joined)
        else:
            out += chain
    return out


def tall_cells(rows, cols, rules, size):
    """(rows, {id of a piece: number of rows}) where the rules between the
    rows leave out some columns. Between two rules that reach the first
    column, the text of a column that no rule crosses is one cell over all
    the rows (the label "Sex" halfway between "Male" and "Female"): it
    moves to the first of them. Not when a column has as many lines as
    there are rows. A column without a rule at the edges of a group
    either is not judged (rules shorter than pdf_tables.MIN_DRAWING are
    not known)."""
    if len(rows) < 3 or len(cols) < 3:
        return rows, {}
    levels = []     # [height, columns under a rule at this height]
    for y, a, b in sorted(((r[0], r[2], r[3]) for r in rules if len(r) > 2), reverse=True):
        under = {k for k, (left, right) in enumerate(cols, 1)
                 if min(b, right) - max(a, left) > 0.5 * (right - left)}
        if levels and levels[-1][0] - y <= 1:
            levels[-1][1] |= under
        else:
            levels.append([y, under])
    inner = [(y, under) for y, under in levels if under and 1 not in under]
    if not inner:
        return rows, {}
    most = max(len(under) for _, under in inner)
    outer = [(y, under) for y, under in levels if 1 in under and len(under) > most]
    if not outer:
        return rows, {}
    unknown = set(range(1, len(cols) + 1)) - set().union(*(under for _, under in outer))
    groups = {}
    for row in rows:
        groups.setdefault(sum(y > _middle(row) for y, _ in outer), []).append(row)
    out, tall = [], {}
    for key in sorted(groups):
        group = groups[key]
        top = max(p["top"] for row in group for p in row)
        low = min(p["bottom"] for row in group for p in row)
        inside = [under for y, under in inner if low < y < top]
        crossed = set().union(unknown, *inside)
        whole, rest = {}, []
        for row in group if inside else []:
            left = []
            for p in row:
                col, span = _span(p, cols)
                (left if span > 1 or col in crossed else whole.setdefault(col, [])).append(p)
            if left:
                rest.append(left)
        found = [_lines(ps, size) for ps in whole.values()]
        if (1 not in whole or len(rest) < 2 or any(len(lines) >= len(rest) for lines in found)
                or any(min(q["bottom"] for q in a) - max(q["top"] for q in b) > 0.8 * size
                       for lines in found for a, b in zip(lines, lines[1:]))):
            out += group
            continue
        for lines in found:
            pieces = [p for line in lines for p in line]
            rest[0] = rest[0] + pieces
            tall.update((id(p), len(rest)) for p in pieces)
        out += rest
    return out, tall


def ruled_labels(rows, cols, rules, size):
    """(rows, {id of a piece: number of rows}): the labels set in the middle
    of the rows between two rules over the whole table ("Scene" over "1"
    beside three rows of values), at most MIDDLE_OFF from it. Such a label
    is one cell and goes to the first of these rows. Only when two groups or
    more are like this. Not when two lines of the first column stand on the
    lines of rows: they are the labels of two rows. rules: (y, share of the
    width)."""
    full = [y for y, share in rules if share >= FULL_RULE]
    groups, out, tall, found = {}, [], {}, 0
    for row in rows:
        groups.setdefault(sum(y > _middle(row) for y in full), []).append(row)
    for _, group in sorted(groups.items()):
        label = [p for row in group for p in row if _span(p, cols) == (1, 1)]
        rest = [row for row in ([p for p in row if _span(p, cols) != (1, 1)] for row in group) if row]
        if label and len(rest) > 1:
            at = [_middle(row) for row in rest]
            on_row = sum(any(abs(line[0]["bottom"] - p["bottom"]) <= OFF_LINE * size for row in rest for p in row)
                         for line in _lines(label, size))
            if on_row < 2 and (abs(_middle(label) - (at[0] + at[-1]) / 2)
                               <= MIDDLE_OFF * min(a - b for a, b in zip(at, at[1:]))):
                rest[0] = rest[0] + label
                tall.update((id(p), len(rest)) for p in label)
                found += 1
                group = rest
        out += group
    return (out, tall) if found > 1 else (rows, {})


def wrapped_labels(rows, cols, size):
    """The body rows, with a label over several lines joined. Of two rows
    one of which has nothing but a label (or the second is a number of a
    reference beside further lines of the first), the second goes on the first
    when a bracket is open, the first ends in a comma, a hyphen or a word
    such as "of" (OPEN_LABEL), or the second starts with a small letter
    (not in a table whose labels do so); or when it is indented, nearer
    to the row above than the rows are to each other, and the next row is
    not (by the lines of the table's rows)."""
    if len(rows) < 3 or len(cols) < 2:
        return rows

    def edge(label):
        return min(p["left"] for p in label)

    def columns(row):
        return {_span(p, cols)[0] for p in row}
    found = []
    for row in rows:
        label = [p for p in row if _span(p, cols)[0] == 1]
        found.append(dict(label=label, rest=len(label) < len(row), text=_text(label, size),
                          top=max(p["bottom"] for p in row), low=min(p["bottom"] for p in row)))
    apart = sorted(a["low"] - b["top"] for a, b in zip(found, found[1:])
                   if a["label"] and a["rest"] and b["label"] and b["rest"])
    usual = apart[len(apart) // 2] if len(apart) >= 3 else None
    full = [min(f["label"], key=lambda p: p["left"])["text"].strip()
            for f in found if f["label"] and f["rest"]]
    small = sum(name[:1].islower() for name in full) >= 0.2 * max(1, len(full))

    def under(k):
        """Whether row k, a label alone, is set as a further line."""
        gap, x = found[k - 1]["low"] - found[k]["top"], edge(found[k]["label"])
        if usual is None or gap > CLOSER * usual or x - edge(found[k - 1]["label"]) <= INDENT * size:
            return False
        if k + 1 == len(found):
            return True
        after = found[k + 1]
        return (found[k]["low"] - after["top"] >= 0.98 * usual
                and (not after["label"] or x - edge(after["label"]) > INDENT * size))
    out, rest = [list(rows[0])], found[0]["rest"]      # rest: the row so far has other cells
    for k in range(1, len(rows)):
        a, b = found[k - 1], found[k]
        apart_from = rest and b["rest"] and not (re.fullmatch(CITED, b["text"]) and columns(rows[k]) < columns(out[-1]))
        if (a["label"] and b["label"] and not apart_from
                and a["low"] - b["top"] <= NEXT_LINE * size
                and (_goes_on(a["text"], b["text"], small, rest or a["low"] - b["top"] <= HALF_LINE * size)
                     or (rest and under(k)))):
            out[-1] += rows[k]
            rest = rest or b["rest"]
        else:
            out.append(list(rows[k]))
            rest = b["rest"]
    return out


def wrapped_cells(rows, cols, size):
    """The body rows, with a row that only goes on with the cells above it
    joined to that row. Each of its cells that stands under one is a
    bracket under a number, in a column that has both in one cell
    elsewhere ("16" / "(29.6)"), or, in a row without a label, the rest
    of a text: the text above is open (OPEN_LABEL), it starts with a
    small letter or a bracket, or its row is nearer to the row above than
    rows with a label are to each other. A row with a label goes on too
    when it has fewer cells and all of them, the label aside, are texts
    that go on ("maceration" under "Decoction or")."""
    def cells(row):
        found = {}
        for p in sorted(row, key=lambda p: -p["top"]):
            found.setdefault(_span(p, cols)[0], []).append(p["text"].strip())
        return found
    whole = {c for row in rows for c, texts in cells(row).items()
             if any(re.match(r"\W*\d[\d.,]*%?\s*[(\[]", text) for text in texts)}
    spots = [(max(p["top"] for p in row), min(p["bottom"] for p in row),
              any(_span(p, cols)[0] == 1 for p in row) and len(row) > 1) for row in rows]
    apart = sorted(a[1] - b[0] for a, b in zip(spots, spots[1:]) if a[2] and b[2])
    near = CLOSER * apart[len(apart) // 2] - PITCH_STEP * size if len(apart) >= 3 else None
    out = list(rows[:1])
    for k in range(1, len(rows)):
        above, here = cells(out[-1]), cells(rows[k])
        gap = spots[k - 1][1] - spots[k][0]
        pairs = [(c, above[c][-1], here[c][0]) for c in here if c > 1 and c in above]
        rest = [b[:1] in "([" and c in whole and is_value(a) and "(" not in a and "[" not in a
                for c, a, b in pairs]
        texts = [not is_value(a) and not is_value(b) for _, a, b in pairs]
        goes_on = [bool(OPEN_LABEL.search(a) or NEXT_WORDS.match(b) or b[:1] in "([") for _, a, b in pairs]
        close = near is not None and gap <= near and 1 in above
        if (pairs and len(pairs) == len(here) - 1 and len(here) < len(above)
                and gap < WRAP_GAP * size and all(texts) and all(goes_on)):
            out[-1] = out[-1] + rows[k]
            continue
        if (pairs and gap < WRAP_GAP * size
                and not any(SMALL_ROW.match(b) for _, _, b in pairs)
                and (all(rest) or (1 not in here and all(
                    r or (t and (g or close)) for r, t, g in zip(rest, texts, goes_on))))):
            out[-1] = out[-1] + rows[k]
        else:
            out.append(rows[k])
    return out


def off_line_cells(rows, cols, size):
    """The body rows, with the rest of a cell over several lines taken
    out of the rows beside it. The lines of a tall label next to rows of
    values ("Nutritional qual-" / "ity" / "indicators") come into the
    rows they are nearest to. They go back to the row the cell begins in,
    from row to row, when the text so far ends in a hyphen, or when it
    goes on with them (an open bracket, OPEN_LABEL, NEXT_WORDS,
    BRACKET_LABEL) and they stand off the line of the other cells of
    their row (OFF_LINE)."""
    def middle(p):
        return (p["top"] + p["bottom"]) / 2
    by_col = [{} for _ in rows]
    for row, cells in zip(rows, by_col):
        for p in row:
            cells.setdefault(_span(p, cols)[0], []).append(p)
    out = [list(row) for row in rows]
    for c in range(1, len(cols) + 1):
        texts = [(cells[c][0]["text"] if len(cells[c]) == 1 else
                  _text(cells[c], size)).strip() if c in cells else ""
                 for cells in by_col]
        names = [text for text in texts if text]
        small = sum(text[0].islower() for text in names) >= 0.2 * len(names)
        first = 0       # the row in which the cell so far begins
        for k in range(1, len(rows)):
            above, text = texts[k - 1], texts[k]
            if not (above and text and len(by_col[k - 1]) > 1 and len(by_col[k]) > 1
                    and not is_value(above) and not is_value(text)):
                first = k
                continue
            if not above.endswith("\ufffe"):
                top = max(by_col[k][c], key=middle)
                apart = min(abs(middle(p) - middle(top)) for col, ps in by_col[k].items() if col != c for p in ps)
                if apart < OFF_LINE * size or not _goes_on(above, text, small, True):
                    first = k
                    continue
            moved = {id(p) for p in by_col[k][c]}
            out[k] = [p for p in out[k] if id(p) not in moved]
            out[first] += by_col[k][c]
    return [row for row in out if row]


def labels_over_rows(rows, cols, size):
    """The body rows, with the further lines of a cell that stands for
    several rows taken out of the rows beside them ("Age of respondents"
    beside "18-24", "(years)" beside "25-34"). In a column of names in
    which GROUP_ROWS of the rows have no cell, a cell belongs to the one
    above it when it is as near as the lines of a cell are and goes on
    with it (as in wrapped_labels). Not in a table of two columns, which
    has no names of rows beside such a cell."""
    if len(cols) < 3:
        return rows
    for c in range(1, len(cols)):
        own = [[p for p in row if _span(p, cols) == (c, 1)] for row in rows]
        rest = [any(_span(p, cols)[0] > c for p in row) for row in rows]
        full = [k for k, cell in enumerate(own) if cell and rest[k]]
        empty = sum(more and not cell for cell, more in zip(own, rest))
        if (not full or empty < GROUP_ROWS * (len(full) + empty)
                or sum(is_value(p["text"]) for cell in own for p in cell) > 0.2 * len(full)):
            continue
        near, low = set(), None     # the rows whose cell is near the one above it
        for k, cell in enumerate(own):
            if cell:
                if rest[k] and low is not None and low - max(p["bottom"] for p in cell) <= CELL_PITCH * size:
                    near.add(k)
                low = min(p["bottom"] for p in cell)
        alone = [_text(cell, size) for k, cell in enumerate(own) if cell and k not in near]
        small = sum(text[:1].islower() for text in alone) >= 0.2 * len(alone)
        rows, begin = [list(row) for row in rows], None     # begin: the row in which the cell so far begins
        for k, cell in enumerate(own):
            if not cell:
                begin = begin if rest[k] else None
            elif (k in near and begin is not None and rest[begin]
                    and _goes_on(_text(own[begin], size), _text(cell, size), small, True)):
                rows[k] = [p for p in rows[k] if not any(p is q for q in cell)]
                rows[begin] += cell
                own[begin] = own[begin] + cell
            else:
                begin = k
    return [row for row in rows if row]


def short_labels(rows, cols, size):
    """Two labels in one row of the body ("Gender", under it "Male"): the
    next line starts with a capital (not an abbreviation) and its first
    word had room on the line above, so the line was not broken for the
    width of the column. The other cells go to the label at their height.
    Not a row where that would cut a text of another column in two."""
    names = [p for row in rows for p in row if _span(p, cols) == (1, 1)]
    right, out = max((p["right"] for p in names), default=0), []
    for row in rows:
        parts, above = [], None
        for line in _lines([p for p in row if _span(p, cols) == (1, 1)], size):
            text = _text(line, size)
            if above:
                before, end = _text(above, size), max(p["right"] for p in above)
                width = max(p["right"] for p in line) - min(p["left"] for p in line)
                word = width * (len(text.split()[0]) + 1) / len(text)
            if not above or (CAPITAL.match(text) and end + word + LABEL_ROOM * size <= right
                             and re.search(r"\w", before) and not OPEN_LABEL.search(before)):
                parts.append([])
            parts[-1] += line
            above = line
        rest = [p for p in row if _span(p, cols) != (1, 1)]
        if len(parts) < 2 or not rest:
            out.append(row)
            continue
        heights = [(min(p["bottom"] for p in part), max(p["bottom"] for p in part)) for part in parts]
        seen, cut = {}, False
        for p in rest:
            k = min(range(len(parts)), key=lambda k: max(heights[k][0] - p["bottom"], p["bottom"] - heights[k][1]))
            parts[k].append(p)
            seen.setdefault(_span(p, cols)[0], {}).setdefault(k, []).append(p["text"])
        for by_part in seen.values():
            cut = cut or any(not is_value(text) or GOES_ON_START.match(text)
                             for k in sorted(by_part)[1:] for text in by_part[k])
        out += [row] if cut else parts
    return out


def full_lines(rows, cols, size):
    """A row with a text in every column (three or more) on two or more of
    its lines is several rows: each full line starts one. Not a line
    whose texts go on from the line above in two or more columns (that
    one ends in a word or a sign that wants another, or the text starts
    small or with a sign that cannot start a cell), and only where a text
    could have stood on the line above: its first word had the room
    there, so the line was not broken for the width of the column. In a
    table of few columns (`FEW_COLUMNS`) the cells of one row often have
    several lines each: there, two thirds of the lines are full, or two
    full lines have a value."""
    if len(cols) < 3:
        return rows
    widest, out = {}, []
    for p in (p for row in rows for p in row):
        c, n = _span(p, cols)
        if n == 1:
            widest[c] = max(widest.get(c, p["right"]), p["right"])
    for row in rows:
        lines = _lines(row, size)
        full = [len({_span(p, cols)[0] for p in line if _span(p, cols)[1] == 1}) == len(cols) for line in lines]
        values = sum(any(is_value(p["text"]) for p in line) for line, whole in zip(lines, full) if whole)
        if sum(full) < 2 or (len(cols) <= FEW_COLUMNS and 3 * sum(full) < 2 * len(lines) and values < 2):
            out.append(row)
            continue
        above, parts = {}, []
        for line, whole in zip(lines, full):
            goes_on = room = 0
            for p in line:
                c, text = _span(p, cols)[0], p["text"].strip()
                if c in above:
                    before, right = above[c]
                    goes_on += bool(OPEN_LABEL.search(before) or OPEN_VALUE.search(before) or GOES_ON_START.match(text)
                                    or text[:1].islower() and before[-1:] not in ".;")
                    word = (p["right"] - p["left"]) * len(text.split()[0]) / len(text)
                    room += right + word <= widest.get(c, 0)
                above[c] = text, p["right"]
            if not parts or whole and goes_on < 2 and room:
                parts.append([])
            parts[-1] += line
        out += parts
    return out


def _apart(rows):
    """The distances of the rows from each other, sorted: from the lowest line of one to the first of the next."""
    return sorted(min(p["bottom"] for p in a) - max(p["bottom"] for p in b) for a, b in zip(rows, rows[1:]))


def lines_as_rows(rows, cols, size):
    """The body rows, with a line that is as far below the line above as the
    rows of the table are from each other a row of its own, when a text
    starts in it under another text (with a capital, a number or a sign).
    None of its texts goes on from the line above; and in the column of
    one that starts, no text of the table goes on in a line this far
    down: there, the lines of one text are nearer to each other. Not in a
    list with running numbers, whose numbers tell where the rows start."""
    apart = _apart(rows)
    if len(apart) < 2 or numbered_lines([line for row in rows for line in _lines(row, size)], cols):
        return rows
    usual = AS_FAR * apart[len(apart) // 2]
    goes_on, found = {}, []         # goes_on: the distances of lines of one text, by column
    for row in rows:
        lines, above = _lines(row, size), {}
        for k, line in enumerate(lines):
            starts, height = [], line[0]["bottom"]
            for col in {_span(p, cols) for p in line}:
                text = _text([p for p in line if _span(p, cols) == col], size)
                before, high = above.get(col, ("", height))
                if col in above:
                    if STARTS.match(text) and not OPEN_LABEL.search(before) and not OPEN_VALUE.search(before):
                        starts.append(col)
                    else:
                        goes_on.setdefault(col, []).append(high - height)
                        starts.append(None)
                above[col] = text, height
            found.append((line, lines[k - 1][0]["bottom"] - height if k else None, starts))
    out = []
    for line, gap, starts in found:
        if gap is None or (gap >= usual and None not in starts
                           and any(all(far < AS_FAR * gap for far in goes_on.get(col, ())) for col in starts)):
            out.append([])
        out[-1] += line
    return out


def _continues(before, text):
    """Does the text of a cell go on from the text of the cell above it?"""
    if is_value(before) and is_value(text):
        return False
    return bool(OPEN_LABEL.search(before) or text[:1] in ")];," or text[:1] in "([" and before[:1] not in "(["
                or text[:1].islower() and not is_value(before) and not before.endswith((".", ";", ":"))
                and len(before) > MARK_LENGTH)


def _more_go_on(above, row, cols, size):
    """How many texts of a row go on from the row above, less those that start."""
    more = 0
    for col in {_span(p, cols) for p in row}:
        before, text = (_text([p for p in r if _span(p, cols) == col], size) for r in (above, row))
        if before:
            more += 1 if _continues(before, text) else -1
    return more


def rows_that_go_on(rows, cols, size):
    """The body rows, with a row nearer to the row above than the rows of
    the table are from each other joined to it, when more of its texts go
    on from the row above than start in it."""
    apart = _apart(rows)
    if not apart:
        return rows
    usual, out = AS_FAR * apart[len(apart) // 2], rows[:1]
    for row in rows[1:]:
        near = min(p["bottom"] for p in out[-1]) - max(p["bottom"] for p in row) < usual
        if near and _more_go_on(out[-1], row, cols, size) > 0:
            out[-1] = out[-1] + row
        else:
            out.append(row)
    return out


def open_numbers(rows, cols, size):
    """The body rows, with the rest of a number that a line break cuts in
    two ("61.50 (52.10," / "70.90)", "12.3 \u00b1" / "4.5") in the row the
    number begins in, whatever else the lower row has."""
    rows = [list(row) for row in rows]
    for above, below in zip(rows, rows[1:]):
        for c in range(1, len(cols) + 1):
            first, rest = ([p for p in row if _span(p, cols) == (c, 1)] for row in (above, below))
            if not first or not rest:
                continue
            text, more = _text(first, size), _text(rest, size)
            if (OPEN_NUMBER.search(text)
                    and (ONE_NUMBER if text.endswith("\u00b1") else REST_OF_NUMBER).fullmatch(more)
                    and min(p["bottom"] for p in first) - max(p["bottom"] for p in rest) <= CELL_PITCH * size):
                below[:] = [p for p in below if not any(p is q for q in rest)]
                above += rest
    return [row for row in rows if row]


def bracket_rows(rows, cols, size):
    """The body rows, with a row whose values all stand in brackets ("(3.9%)",
    "(1.2-3.4)") joined to the row right above, which has values without
    brackets in these columns, when its label goes on from the one above
    ("Death" / "before 30 days"), or when it has no label and another column
    above has both on one line ("88.6 (72.5, 95.6)"). Not else: errors in
    brackets under each estimate may be rows of their own."""
    out = rows[:1]
    for row in rows[1:]:
        if sum("(" in p["text"] or "[" in p["text"] for p in row) < 2:
            out.append(row)         # most rows
            continue
        above, below = ({}, {})
        for r, cells in ((out[-1], above), (row, below)):
            for c in {_span(p, cols) for p in r}:
                cells[c] = _text([p for p in r if _span(p, cols) == c], size)
        label, first = below.pop((1, 1), ""), above.pop((1, 1), "")
        under = (len(below) > 1 and all(IN_BRACKETS.fullmatch(text) and ONE_NUMBER.fullmatch(above.get(c, ""))
                                        for c, text in below.items()))
        near = min(p["bottom"] for p in out[-1]) - max(p["bottom"] for p in row) <= CELL_PITCH * size
        if under and near and (_continues(first, label) if label and first else not label and any(
                WITH_BRACKET.fullmatch(text) for c, text in above.items() if c not in below)):
            out[-1] = out[-1] + row
        else:
            out.append(row)
    return out


def _brackets(text):
    """(open, closed): how many brackets a text leaves open, and how many it
    closes that it did not open."""
    left = closed = 0
    for sign in text:
        if sign in "([":
            left += 1
        elif sign in ")]":
            left, closed = (left - 1, closed) if left else (left, closed + 1)
    return left, closed


def open_brackets(rows, cols, size):
    """The body rows, with a cell that closes a bracket in the row in which
    the bracket opens ("Aspirin (100 mg" / "daily)"), at most BRACKET_LINES
    rows above. The rows become one; only the cell itself goes up when two
    of them have a label or values in the same column."""
    rows, k = [list(row) for row in rows], 0

    def cell(row, c):
        return [p for p in row if _span(p, cols) == (c, 1)]

    def end_of(k, c):
        """The row in which the bracket closes that column c opens in row k."""
        if not _brackets(_text(cell(rows[k], c), size))[0]:
            return None
        for j in range(k + 1, min(k + 1 + BRACKET_LINES, len(rows))):
            here = cell(rows[j], c)
            if not here:
                return None
            left, closed = _brackets(_text(here, size))
            if left or closed:
                return None if left else j
        return None

    def apart(block, c):
        """Whether rows are rows of their own but for column c."""
        columns = [[_text(cell(row, d), size) for row in block if cell(row, d)]
                   for d in range(1, len(cols) + 1) if d != c]
        return (c > 1 and bool(cell(block[0], 1)) and len(columns[0]) > 1
                or any(sum(is_value(text) for text in texts) > 1 for texts in columns))

    while k < len(rows):
        c, j = next(((c, j) for c in range(1, len(cols) + 1) for j in [end_of(k, c)] if j), (0, 0))
        if not c:
            k += 1
            continue
        below = rows[k + 1:j + 1]
        if apart(rows[k:j + 1], c):
            rows[k] += [p for row in below for p in cell(row, c)]
            below = [[p for p in row if _span(p, cols) != (c, 1)] for row in below]
        else:
            rows[k] += [p for row in below for p in row]
            below = []
        rows[k + 1:j + 1] = [row for row in below if row]
    return rows


def rows_left(tall, before, after):
    """tall (the rows that a cell stands over, by the id of its pieces),
    once rows of the table (before) were put together (after)."""
    at = {id(p): k for k, row in enumerate(after) for p in row}
    out = {}
    for k, row in enumerate(before):
        for p in row:
            if id(p) in tall:
                last = before[min(k + tall[id(p)], len(before)) - 1]
                out[id(p)] = max(1, max(at[id(q)] for q in last) - at[id(p)] + 1)
    return out


def aligned_rows(rows, cols, size):
    """The body rows of a table of texts, found from how the cells of a row
    are set: all start at its first line, or all stand around its middle.
    A cell has no empty line. So the rows are the fewest blocks of lines in
    which every column is one run of lines, set like the others; a text that
    comes back in a column after an empty line starts a row, however near.
    Not in a table with many values (VALUE_CELLS), with
    too few cells that are shorter than their row (SHORT_CELLS), when more
    than a few cells do not fit (UNFIT), or when too few of the blocks have a
    label and half of the columns, or a cell over several (FULL_ROWS)."""
    if len(rows) < 4 or len(cols) < 3:
        return rows
    lines = []
    for p in sorted((p for row in rows for p in row), key=lambda p: -p["bottom"]):
        if lines and lines[-1][0]["bottom"] - p["bottom"] <= LINE_OFF * size:
            lines[-1].append(p)
        else:
            lines.append([p])
    at, table = {id(p): k for k, row in enumerate(rows) for p in row}, []
    for line in lines:
        cells = {}
        for p in line:
            cells.setdefault(_span(p, cols)[0], []).append(p)
        table.append(dict(y=line[0]["bottom"], cells={c: _text(ps, size) for c, ps in cells.items()},
                          over=any(_span(p, cols)[1] > 1 for p in line), rows={at[id(p)] for p in line}))
    texts = [text for line in table for text in line["cells"].values()]
    if sum(is_value(text) for text in texts) > VALUE_CELLS * len(texts):
        return rows
    last, steps = {}, Counter()     # the distances between the lines of the columns
    for line in table:
        steps.update(round(last[c][0] - line["y"], 1) for c in line["cells"] if c in last)
        # whether a text goes on (1) from the one above it in its column or starts (-1)
        line["goes"] = {c: 1 if _continues(last[c][1], text) else -1 for c, text in line["cells"].items() if c in last}
        last.update({c: (line["y"], text) for c, text in line["cells"].items()})
    pitch = min(steps, key=lambda d: (-steps[d], d), default=0)
    if not 0 < pitch <= CELL_PITCH * size:
        return rows
    at_top, around = (_fewest_blocks(table, top, pitch) for top in (True, False))
    top = at_top[0] <= around[0]
    _, blocks, unfit, short = at_top if top else around
    full = cells = 0
    for a, b in blocks:
        held = {c for line in table[a:b] for c in line["cells"]}
        named = table[a]["cells"].keys() if top else held
        full += table[a]["over"] or (1 in named and 2 * len(named) >= len(cols))
        cells += len(held)
    if short < SHORT_CELLS or unfit > UNFIT * cells or full < FULL_ROWS * len(blocks):
        return rows
    return [[p for line in lines[a:b] for p in line] for a, b in blocks]


def _fewest_blocks(table, top, pitch):
    """(cost, blocks, unfit, short): the lines of a table (aligned_rows)
    shared out to blocks (first line, end), as few as possible, in which the
    cells start at the first line (top) or stand around the middle; unfit:
    how many cells do not, or have an empty line; short: how many end before
    the last line (top) or start after the first. In a block made of several
    of the rows found so far, more texts go on from line to line than start."""
    best = [(0, 0, 0, 0)] + [None] * len(table)      # by the lines used: (cost, unfit, short, start of the last block)
    for a, first in enumerate(table):
        if not best[a]:
            continue
        found, going, held = {}, 0, set()     # found: column: [height of its first line, of its last, empty lines]
        for b in range(a, min(a + BLOCK_LINES, len(table))):
            line, y = table[b], table[b]["y"]
            for c in line["cells"]:
                if c in found:
                    going += line["goes"][c]
                    found[c][1:] = y, found[c][2] + (found[c][1] - y > ONE_STEP * pitch)
                else:
                    found[c] = [y, y, 0]
            held |= line["rows"]
            if len(held) > 1 and going <= 0:
                continue
            unfit = short = 0
            for start, end, holes in found.values():
                off = first["y"] - start if top else abs(start + end - first["y"] - y) / 2
                fits = off <= OFF_PLACE * pitch
                unfit += holes + (not fits)
                short += end > y + 0.5 if top else fits and start < first["y"] - 0.5
            now = (best[a][0] + 1 + 2 * unfit, best[a][1] + unfit, best[a][2] + short, a)
            if not best[b + 1] or now[0] < best[b + 1][0]:
                best[b + 1] = now
    if not best[-1]:
        return float("inf"), [], 0, 0
    blocks, end = [], len(table)
    while end:
        blocks.append((best[end][3], end))
        end = best[end][3]
    return best[-1][0], blocks[::-1], best[-1][1], best[-1][2]


def _body_rows(body, cols, drawn, size):
    """(rows, tall): the body rows with the lines of a row put together and
    rows of their own cut apart, one rule after the other; tall: the rows
    that a cell stands over, by the id of its pieces."""
    body = ruled_rows(body, cols, drawn.under_header, drawn.edges, size)
    pitched = pitched_rows(body, cols, size)
    if len(pitched) == len(body):
        pitched = aligned_rows(body, cols, size)
    body = value_under_value(pitched, cols, size)
    body = wrapped_cells(wrapped_labels(body, cols, size), cols, size)
    body = rows_with_holes(centred_rows(body, cols, size), cols, size)
    body = whole_rows(body, cols, size)
    body = half_lines(rows_between_rules(body, cols, drawn.share, size), cols, size)
    body, tall = tall_cells(body, cols, drawn.under_header, size)
    if not tall:
        body, tall = centred_labels(body, cols, size)
    if not tall:
        body, tall = ruled_labels(body, cols, drawn.share, size)
    if not tall:
        body = off_line_cells(body, cols, size)
    whole = body
    body = open_numbers(labels_over_rows(body, cols, size), cols, size)
    body = short_labels(full_lines(body, cols, size), cols, size)
    if not tall:
        body = lines_as_rows(body, cols, size)
    body = bracket_rows(open_brackets(rows_that_go_on(body, cols, size), cols, size), cols, size)
    return body, rows_left(tall, whole, body)
