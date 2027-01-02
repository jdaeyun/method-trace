"""Rebuild the rows and columns of a PDF table from the positions of its
pieces of text.

pdfium gives a table's text in its own order (often cell by cell, down
each column of a row), so the grid is rebuilt from positions only:

- Pieces: the blocks of words of each table line (pdf_lines
  Line.fragments), each with its box.
- Notes: lines at the end of the table that run across the columns
  ("Abbreviations: ...", footnotes) are notes, not rows; a short last
  line that starts where the note line above it starts ends that note.
- Columns: table_columns. Rows: table_rows. Header: table_heads.

Each cell: row and column (from 1), column and row span, role (header,
body, note), its text, the column heading (header cells over the
column, top to bottom, joined with " / ") and the row label (the text
in the first column of the row). A row with two or more cells but none
in the first column takes the label of the row above it, unless that
row has nothing but a label (a group row). The row group: the names the
row stands under ("Sex" over an indented "Male"; row_groups).

table_doubts names the signs in a finished table that its grid is wrong;
table_level says how plain its layout is (clear, ordinary, doubtful).

Standard library only.
"""
import re
from collections import Counter

if __package__:
    from .table_columns import (
        _join, _lines, _size, _span, body_and_columns, boxed_columns, columns_of_body, CORE_OFF, cut_at_sides,
        cut_at_wide_spaces, is_value)
    from .table_heads import (
        _heading_spans, band_edges, banded_header, bold_header, column_cores, HEADING_GOES_ON, header_rows,
        joined_headings, more_header_rows, VALUE_START)
    from .table_rows import _body_rows, _row_groups, _split_aligned, FULL_RULE, group_titles_off, rows_of_values
else:
    from table_columns import (
        _join, _lines, _size, _span, body_and_columns, boxed_columns, columns_of_body, CORE_OFF, cut_at_sides,
        cut_at_wide_spaces, is_value)
    from table_heads import (
        _heading_spans, band_edges, banded_header, bold_header, column_cores, HEADING_GOES_ON, header_rows,
        joined_headings, more_header_rows, VALUE_START)
    from table_rows import _body_rows, _row_groups, _split_aligned, FULL_RULE, group_titles_off, rows_of_values


HEADER_STEP = 2      # lines of headings between two rules of the header

# A heading over the two limits of an interval
INTERVAL = re.compile(r"\bCIs?\b|\bconfidence interval", re.I)
GROUP_INDENT = 0.4   # x the letter height: a label that starts this much further right is indented
CELL_GAP = 1.0       # a space this many heights wide inside a cell: two columns read as one?
LABEL_LINES = 6      # a row label of this many lines: several rows read as one?
DOUBT_CELLS = 0.02   # ... in at least this share of the table's body cells
DOUBT_COLUMNS = 4    # a table of this many columns has headings over half of them
DOUBT_TEXTS = 0.05   # share of the body cells whose text goes on in the next row
LONG_TEXT = 12       # ... a text of more characters than this
SMALL_STARTS = 0.6   # ... in a column where at most this share of the texts starts with a small letter
OPEN_END = re.compile(r"[^\W\d_]$|[,-]$")
REST = re.compile(r"[^\W\d_A-Z]{2}|[,;)]")
MIDDLE = 1.0         # a name of rows this near (in text heights) to the middle of the table is set there
SAME_PLACE = 0.3     # texts whose left edges or middles are this near (in text heights) are set alike
DOUBT_ROWS = 0.5     # share of the rows with one cell, or in the header
LEVELS = ("clear", "ordinary", "doubtful")
CLEAR_HEADER = 2     # a clear table has at most this many header rows
CLEAR_FILLED = 0.8   # ... and a text in at least this share of the places of its body
# a value that is no heading: a decimal, a number with one in brackets or after a plus-minus sign
RESULT = re.compile(r"\d[.\u00b7]\d|\d%?\s*[(\[\u00b1]\s*\d")


def interval_columns(cells, n):
    """A heading "95% CI" over the lower limit, with no heading over the
    column of values right of it, stands over both limits: when the
    headings above it stand over both columns or neither. Changes the
    cells; n: the number of columns."""
    heads = [c for c in cells if c["role"] == "header"]

    def over(c, k):
        return c["col"] <= k < c["col"] + c["col_span"]

    def values(k):
        found = [is_value(c["text"]) for c in cells
                 if c["role"] == "body" and c["col"] == k and c["col_span"] == 1]
        return 2 * sum(found) > len(found)
    for c in heads:
        k = c["col"] + 1
        if (c["col_span"] == 1 < c["col"] < n and INTERVAL.search(c["text"])
                and not any(over(h, k) for h in heads if h["row"] >= c["row"])
                and all(over(h, k) == over(h, k - 1) for h in heads if h["row"] < c["row"])
                and values(k - 1) and values(k)):
            c["col_span"] = 2


class Grid(list):
    """The cells of a table made from positions (build), with what they were
    made of: cols, body (the pieces of its rows), size, and again(cols), the
    same table with other columns."""
    cols = body = size = again = None


def build(pieces, rules=(), under=(), fills=(), cols=None, sides=()):
    """Cells of a table. pieces: dicts with text, left, bottom, right, top
    (PDF points, y upwards); rules: horizontal rules over the table, as
    y positions, (y, share of the table's width they cover) or (y, share,
    left, right): with the ends, a heading takes the columns of the short
    rule under it (ruled_span); fills: coloured boxes behind the table, as
    (left, bottom, right, top, colour); cols: the columns, when they are
    known (columns_of_body); sides: vertical lines, as (x, bottom, top).
    Returns the cell dicts (see the module docstring) as a Grid."""
    given, given_rules = pieces, rules
    pieces = [p for p in pieces if p["text"].strip()]
    if not pieces:
        return []
    rules = [r if isinstance(r, tuple) else (r, 1.0) for r in rules]
    if sides:
        pieces = cut_at_sides(pieces, sides)
    size = _size(pieces)
    body_pieces, notes, found = body_and_columns(pieces, size)
    # not the notes: a note in two pieces would be a row of cells
    body_pieces, found = cut_at_wide_spaces(body_pieces, found, size)
    known = cols
    if sides and not cols:
        boxed = boxed_columns(found, body_pieces, sides, size)
        known = boxed if boxed != found else None
    cols = known or found
    drawn = _Drawn(pieces, body_pieces, rules, fills, sides, cols, size)
    split, taken = header_rows(_first_rows(body_pieces, cols, drawn, size), cols, drawn.over + drawn.under_header, size)
    more = None if known else columns_of_body(split, cols, size, drawn.width)
    if more:
        return build(pieces, rules, under, fills, cols=more, sides=sides)
    body, tall = _body_rows([row for head, row in split if not head], cols, drawn, size)
    # again, now that the lines of a row are together
    split = more_header_rows([(True, row) for head, row in split if head] + [(False, row) for row in body], cols)
    cores = column_cores([row for head, row in split if not head], cols)
    cells = []
    for r, (is_header, row) in enumerate(split, 1):
        spans = (_heading_spans(split, r, cols, cores, drawn, size) if is_header
                 else dict.fromkeys(map(id, row), (1, 1)) if _name_in_the_middle(row, split, cols, drawn, size)
                 else {id(p): _span(p, cols) for p in row})
        cells += _row_cells(r, row, is_header, spans, tall, size, cols[0][0])
    cells, now = joined_headings(cells, [(max(p["top"] for p in row), min(p["bottom"] for p in row))
                                    for head, row in split if head], drawn.under_header, size)
    spans_to_next(cells, len(cols))
    heads = [(True, [p for k, (_, row) in zip(now, split) if k == r for p in row]) for r in sorted(set(now))]
    over_unnamed(cells, heads, cols, cores, size)
    interval_columns(cells, len(cols))
    cells = stacked_headings(cells)
    last_row = max(c["row"] for c in cells)
    for k, text in enumerate([p["text"] for p in taken + notes] + list(under), 1):
        cells.append(dict(row=last_row + k, col=1, col_span=len(cols), row_span=1, role="note", text=text))
    out = Grid(label_cells(join_indent(name_row(cells))))
    out.cols, out.body, out.size = cols, body_pieces, size
    out.again = lambda other: build(given, given_rules, under, fills, other, sides)
    return out


class _Drawn:
    """The rules and coloured bands of a table (build), sorted by their use.
    left, right, width: of the table; over: the rules above its first line
    (only header_rows asks for them); rules: the others, as given; share:
    (y, share of the width) of these; spanning: (y, left, right) of those
    under some columns; under_header: the rules that may lie under the header;
    edges: the y positions of the edges of its coloured bands (fills)."""

    def __init__(self, pieces, body_pieces, rules, fills, sides, cols, size):
        self.left = min(p["left"] for p in pieces)
        self.right = max(p["right"] for p in pieces)
        self.width = max(self.right - self.left, 1.0)
        top = max(p["top"] for p in pieces) + 2
        self.over = [r for r in rules if r[0] > top]
        self.rules, self.sides = [r for r in rules if r[0] <= top], sides
        rules = self.rules
        self.share = [(r[0], (r[3] - r[2]) / self.width if len(r) > 3 else r[1]) for r in rules]
        self.spanning = [(r[0], r[2], r[3]) for r in rules if len(r) > 2 and len(cols) > 2
                         and (r[2] >= cols[0][1] - 1 or r[1] < FULL_RULE) and r[3] - r[2] > 0]
        self.lines = _lines(body_pieces, size)
        self.under_header = self._rules_under_header([r for r in rules if r[1] > 0], cols, size)
        self.fills = [f for f in fills if min(f[2], self.right) > max(f[0], self.left)
                      and f[3] - f[1] >= 0.8 * size]
        self.edges = band_edges(self.fills, self.lines, self.left, self.right, size)

    def _rules_under_header(self, rules, cols, size):
        """The rules, with share 0 for a rule over all columns but the first
        that is under a heading over them, not under the header: when a full
        rule lies one or two lines below (HEADER_STEP), or twice as many with
        a shorter rule on the way."""
        full = [r[0] for r in rules if r[1] >= FULL_RULE and (len(r) < 3 or r[2] < cols[0][1] - 1)]
        lines_at = [line[0]["bottom"] for line in self.lines]

        def stepped(r, f):
            return (sum(y > r[0] for y in lines_at) <= HEADER_STEP
                    and any(f < q[0] < r[0] - size and len(q) > 2 and r[2] <= q[2] and q[3] <= r[3]
                            and q[3] - q[2] < r[3] - r[2] - size for q in rules))

        def under_heading(r):
            return (len(r) > 2 and r[1] >= FULL_RULE and len(cols) > 2 and r[2] >= cols[0][1] - 1
                    and any(f < r[0] and 1 <= sum(f < y < r[0] for y in lines_at)
                            <= (2 * HEADER_STEP if stepped(r, f) else HEADER_STEP) for f in full))
        return [(r[0], 0.0) if under_heading(r) else r for r in rules]


def _first_rows(pieces, cols, drawn, size):
    """[(whether it is above the first rule: the header, row)] from the
    gaps, rules and bands of a table; without a rule, the first row is the
    header."""
    breaks = [r[:2] for r in drawn.under_header]
    breaks += [(y, 0.0) for y in drawn.edges if all(abs(y - r[0]) > 2 for r in drawn.under_header)]
    rows, first_rule = _row_groups(pieces, size, sorted(breaks), cols)
    if first_rule is None:
        first_rule = bold_header(rows, cols)
    banded = banded_header(drawn.lines, drawn.fills, cols, drawn.under_header, size)
    if banded is not None:
        first_rule = banded

    def above(row):
        return first_rule is not None and min(p["bottom"] for p in row) >= first_rule - 1
    parts = []
    for row in rows:
        if above(row):
            parts.append(row)       # the header, kept whole
        else:
            parts += [r for titled in group_titles_off(row, cols, size) for part in _split_aligned(titled, cols, size)
                      for r in rows_of_values(part, cols, size)]
    if len(parts) < 2:
        return [(False, row) for row in parts]      # one row: no header
    return [(above(row) if first_rule is not None else n == 0, row) for n, row in enumerate(parts)]


def _name_in_the_middle(row, split, cols, drawn, size):
    """Whether a body row is the name of the rows under it, set in the
    middle of the table: one text, whose middle is
    that of the table (MIDDLE), and which is not set like the other cells of
    its column, at their left edge or around their middle (SAME_PLACE)."""
    left, right = min(p["left"] for p in row), max(p["right"] for p in row)
    own = {_span(p, cols) for p in row}
    if (len(own) > 1 or is_value(row[0]["text"])
            or abs(left + right - drawn.left - drawn.right) / 2 > MIDDLE * size):
        return False
    others = [p for head, other in split if not head and len({_span(p, cols) for p in other}) > 1
              for p in other if _span(p, cols) in own]
    return sum(min(abs(p["left"] - left), abs(p["left"] + p["right"] - left - right) / 2) <= SAME_PLACE * size
               for p in others) <= 0.1 * len(others)


def _row_cells(r, row, is_header, spans, tall, size, left):
    """The cells of one row: the pieces with the same place are one cell.
    left: of the table; indent: how far from there a row label starts, in
    text heights."""
    by_cell = {}
    for p in row:
        by_cell.setdefault(spans[id(p)], []).append(p)
    out = []
    # the headings of one column from top to bottom (label_cells)
    for (col, span), ps in sorted(by_cell.items(), key=lambda cell: (
            cell[0][0], -max(p["top"] for p in cell[1]) if is_header else 0, cell[0][1])):
        # lines top to bottom, each left to right (a capital or a
        # superscript raises a piece's top a little)
        ps = [p for line in _lines(ps, size) for p in sorted(line, key=lambda p: p["left"])]
        indent = round((min(p["left"] for p in ps) - left) / size, 1) if col == 1 else 0
        out.append(dict(row=r, col=col, indent=indent, col_span=span, row_span=max(tall.get(id(p), 1) for p in ps),
                        role="header" if is_header else "body",
                        text=_join(p["text"] for p in ps), top=max(p["top"] for p in ps),
                        **_looks(ps, size)))
    return out


def stacked_headings(cells):
    """The cells, without their key top, with each header row in which a
    heading lies over another one ("Dose" over "Low | High", no rule
    between them) cut into rows: a heading goes to the row under the
    headings it stands below, and reaches down to the next heading under
    it or to the last of these rows. One alone under another that only goes
    on with it ("(n = 45)" under "Dose") is joined to it."""
    def meet(c, d):
        return c["col"] < d["col"] + d["col_span"] and d["col"] < c["col"] + c["col_span"]
    rows, out, more = {}, [], 0
    for c in cells:
        rows.setdefault(c["row"], []).append(c)
    for _, row in sorted(rows.items()):
        level = {}
        if row[0]["role"] == "header":
            row.sort(key=lambda c: -c["top"])
            for c in row[1:]:
                over = [d for d in row if d is not c and meet(c, d)]
                if len(over) == 1 and HEADING_GOES_ON.match(c["text"]) and over[0]["top"] > c["top"] and not any(
                        d is not c and d is not over[0] and meet(d, over[0]) for d in row):
                    over[0]["text"] += " " + c["text"]
                    row = [d for d in row if d is not c]
            for c in row:
                level[id(c)] = max((level[id(d)] + 1 for d in row if id(d) in level and meet(c, d)), default=0)
        depth = max(level.values(), default=0) + 1
        for c in row:
            c["row"] += more
            c.pop("top")
            if depth > 1:
                n = level[id(c)]
                c["row"] += n
                c["row_span"] = min((level[id(d)] for d in row if meet(c, d) and level[id(d)] > n), default=depth) - n
        out += sorted(row, key=lambda c: (c["row"], c["col"]))
        more += depth - 1
    return out


def over_unnamed(cells, split, cols, cores, size):
    """A heading without another one under it also stands over the columns
    beside it that no header row names, when it is in the middle of them
    (between their cores, column_cores) and not of its own columns or at an
    edge of these. One set at the left edge of its columns, and not in the
    middle of them, stands over those right of it. Changes the cells."""
    heads = [c for c in cells if c["role"] == "header"]
    bare, at_left = set(range(2, len(cols) + 1)) - filled_columns(heads), []
    for c in heads:
        first, last = c["col"], c["col"] + c["col_span"] - 1
        a, b = first, last
        while a - 1 in bare:
            a -= 1
        while b + 1 in bare:
            b += 1
        ps = [p for p in split[c["row"] - 1][1] if first <= _span(p, cols)[0] <= last]
        under = any(d["row"] > c["row"] and d["col"] <= last and first < d["col"] + d["col_span"] for d in heads)
        if first == 1 or under or not ps or not all(cores[a - 1:b]):
            continue
        left, right = min(p["left"] for p in ps), max(p["right"] for p in ps)

        def off(j, k):
            return abs(left + right - cores[j - 1][0] - cores[k - 1][1]) / 2 / size
        own = min(off(first, last), abs(left - cores[first - 1][0]) / size, abs(right - cores[last - 1][1]) / size)
        near, _, j, k = min((off(j, k), j - k, j, k) for j in range(a, first + 1) for k in range(last, b + 1))
        if near <= CORE_OFF and own > max(CORE_OFF, 2 * near):
            c["col"], c["col_span"] = j, k - j + 1
            bare -= set(range(j, k + 1))
        elif b > last and off(first, last) > CORE_OFF and abs(left - cores[first - 1][0]) / size <= CORE_OFF:
            at_left.append(c)       # and not in the middle of its own
    for c in at_left:       # after those in the middle, which show more
        while c["col"] + c["col_span"] in bare:
            c["col_span"] += 1


def spans_to_next(cells, n):
    """A heading over two or more columns also stands over the columns
    right of it that no header row names, up to the next named one or
    the last (n): the text of a heading does not reach over all of its
    columns when it is set at their left. Changes the cells."""
    heads = [c for c in cells if c["role"] == "header"]
    named = filled_columns(heads)
    for c in heads:
        if c["col_span"] < 2 or c["col"] == 1:
            continue
        end = c["col"] + c["col_span"]
        while end <= n and end not in named:
            end += 1
        c["col_span"] = end - c["col"]


def _looks(pieces, size):
    """What table_doubts asks of a cell of positions: lines (its number
    of lines) and gap (True if a line of it has a space of CELL_GAP)."""
    lines = [sorted(line, key=lambda p: p["left"]) for line in _lines(pieces, size)]
    return dict(lines=len(lines), gap=any(b["left"] - a["right"] >= CELL_GAP * size
                                          for line in lines for a, b in zip(line, line[1:])))


TABLE_FAULT = "an error of the tool while reading it ({})"     # in table_check, with the error's name


def table_doubts(cells):
    """Reasons to look at a table of a PDF by hand: signs in its cells
    that the grid is wrong (a list; empty if none)."""
    grid = [c for c in cells if c["role"] != "note"]
    body = [c for c in grid if c["role"] == "body" and c["text"].strip()]
    if len({c["row"] for c in grid}) < 2 or len({c["col"] for c in grid}) < 2 or not body:
        return ["no grid (fewer than two rows or columns)"]
    reasons = []
    if sum(bool(c.get("gap")) for c in body) >= DOUBT_CELLS * len(body) and any(c.get("gap") for c in body):
        reasons.append("wide spaces inside cells (columns not separated?)")
    in_row = {}
    for c in body:
        in_row[c["row"]] = in_row.get(c["row"], 0) + 1
    if sum(n == 1 for n in in_row.values()) >= max(3, DOUBT_ROWS * len(in_row)):
        reasons.append("rows with one cell (rows or columns not found?)")
    long = sum(c["col"] == 1 and c.get("lines", 1) >= LABEL_LINES for c in body)
    if long and long >= DOUBT_CELLS * len(body):
        reasons.append("long row labels (rows not separated?)")
    names = filled_columns(c for c in grid if c["role"] == "header")
    every = filled_columns(body)
    if names and len(every) >= DOUBT_COLUMNS and 2 * len(every - names) > len(every):
        reasons.append("most columns without a heading (header not found?)")
    head = len({c["row"] for c in grid if c["role"] == "header"})
    if head >= max(2, DOUBT_ROWS * len({c["row"] for c in grid})):
        reasons.append("as many header rows as body rows (header not found?)")
    if two_in_one_place([c for c in grid if c["text"].strip()]):
        reasons.append("two texts in one place (columns not found?)")
    cut = texts_going_on(body)
    if cut >= max(2, DOUBT_TEXTS * len(body)):
        reasons.append("texts that go on in the row below (rows cut?)")
    return reasons


def table_level(cells, check=""):
    """One of LEVELS. "doubtful": the table has a check (table_doubts).
    "clear": its layout is plain, so little can go wrong: a header of at most
    CLEAR_HEADER rows without results in it (RESULT), a heading and a row
    label for every value, and a body with few empty places (CLEAR_FILLED;
    a row with a label alone, the name of the rows under it, is not counted).
    Else "ordinary". It says nothing about the texts of the cells."""
    if check:
        return "doubtful"
    grid = [c for c in cells if c["role"] != "note" and c["text"].strip()]
    head = [c for c in grid if c["role"] == "header"]
    body = [c for c in grid if c["role"] == "body"]
    values = [c for c in body if c["col"] > 1 and is_value(c["text"])]
    beside = {c["row"] for c in body if c["col"] > 1}
    rows = [c for c in body if c["row"] in beside]
    clear = (head and rows and len({c["row"] for c in head}) <= CLEAR_HEADER
             and not any(is_value(c["text"]) and RESULT.search(c["text"]) for c in head)
             and all(c["header"].strip() and c["row_label"].strip() for c in values)
             and len(rows) >= CLEAR_FILLED * len(beside) * len(filled_columns(grid)))
    return "clear" if clear else "ordinary"


def two_in_one_place(cells):
    """Whether two texts stand in the same row and column, one of them over
    several, in a row above the last one without such texts. (Below it they
    are mostly notes: "Note." beside a line over all columns.)"""
    held = Counter((r, k) for c in cells for r in range(c["row"], c["row"] + c.get("row_span", 1))
                   for k in range(c["col"], c["col"] + c.get("col_span", 1)))
    twice = {row for (row, _), n in held.items() if n > 1}
    return bool(twice) and min(twice) < max((c["row"] for c in cells if c["row"] not in twice), default=0)


def texts_going_on(cells):
    """The number of cells whose text goes on in the next row of the column:
    a text of more than LONG_TEXT characters that ends in a letter, a comma
    or a hyphen, over one that starts with a small letter or a sign that
    closes. Not in a column in which most texts start with a small letter
    (SMALL_STARTS), as in a list of such names."""
    at = {(c["row"], c["col"]): c["text"].strip() for c in cells}
    small = {}
    for (_, col), text in at.items():
        first = next((ch for ch in text if ch.isalpha()), "")
        if first:
            small.setdefault(col, []).append(first.islower())
    lists = {col for col, starts in small.items() if sum(starts) > SMALL_STARTS * len(starts)}
    return sum(len(text) > LONG_TEXT and col not in lists and bool(OPEN_END.search(text))
               and bool(REST.match(at.get((row + 1, col), ""))) for (row, col), text in at.items())


def filled_columns(cells):
    """The columns in which a cell with text stands."""
    return {k for c in cells if c["text"].strip() for k in range(c["col"], c["col"] + c.get("col_span", 1))}


def name_row(cells):
    """The cells with the row that names the columns made a header row,
    when the header found is one cell alone (a heading over the columns,
    or a line of the caption): one of the next two rows, with at least
    three cells in more than half of the columns, few values in it and
    values under most of its columns."""
    grid = [c for c in cells if c["role"] != "note" and c["text"].strip()]
    head = [c for c in grid if c["role"] == "header"]
    if len(head) != 1:
        return cells
    width = len(filled_columns(grid))
    for r in (head[0]["row"] + 1, head[0]["row"] + 2):
        row = [c for c in grid if c["row"] == r]
        if (3 * sum(is_value(c["text"]) for c in row) > len(row)
                or any(c["col"] > 1 and VALUE_START.match(c["text"].strip()) for c in row)):
            break
        at = filled_columns(row)
        if len(row) < 3 or 2 * len(at) <= width:
            continue
        below = {k: [is_value(c["text"]) for c in grid if c["row"] > r and c["col"] == k and c["col_span"] == 1]
                 for k in at - {1}}
        of_values = [2 * sum(v) >= len(v) for v in below.values() if v]
        if 2 * sum(of_values) > len(of_values):
            for c in cells:
                if c["role"] == "body" and c["row"] <= r:
                    c["role"] = "header"
        break
    return cells


def join_indent(cells):
    """The cells of a table with its first two columns made one when the first
    is only the indent of the second: "Sex" over both, "Male" and "Female"
    in the second under an empty first one, as many XML tables write it.
    The page shows one column of labels. Not when a row has a text in each
    of the two, a cell of the first column stands beside several rows, the
    second has a heading of its own or mostly values (ages, "18-44", do if
    names stand among them and cells right of nearly all), or no column follows.
    Again for a deeper indent."""
    while True:
        first, second = ([c for c in cells if c["col"] == k and c["text"].strip()] for k in (1, 2))
        beside = {r for c in first if c["col_span"] == 1 for r in range(c["row"], c["row"] + c["row_span"])}
        if (not first or not second or any(c["role"] == "header" for c in second)
                or any(r in beside for c in second for r in range(c["row"], c["row"] + c["row_span"]))
                or 2 * sum(is_value(c["text"]) for c in second) > len(second) and not labels_with_ages(second, cells)
                or not any(c["col"] > 2 for c in cells)):
            return cells
        # an empty cell before a label makes room for it
        inner = {c["row"] for c in second}
        cells = [c for c in cells if c["col"] > 1 or c["text"].strip() or c["row"] not in inner]
        cells = [dict(c, col=c["col"] - 1, indent=c.get("indent", 0) + 1) if c["col"] > 1 else dict(c, col_span=max(1, c["col_span"] - 1))
                 for c in cells]


def labels_with_ages(second, cells):
    """Whether the cells of the second column are labels though most look
    like values: two or more are names, and nearly all have a cell right
    of them."""
    more = {c["row"] for c in cells if c["col"] > 2}
    return (sum(not is_value(c["text"]) for c in second) >= 2
            and sum(c["row"] in more for c in second) >= 0.8 * len(second))


def label_cells(cells):
    """Add the column heading and the row label to each cell (shared by
    the PDF and the XML readers). A header cell over several columns
    heads each of them."""
    headings = {}
    for c in sorted((c for c in cells if c["role"] == "header"),
                    key=lambda c: (c["row"], c["col"])):
        for col in range(c["col"], c["col"] + c["col_span"]):
            if c["text"] and c["text"] not in headings.get(col, []):
                headings.setdefault(col, []).append(c["text"])
    labels, beside = {}, {}     # beside: the first row of the label
    for c in cells:
        if c["role"] == "body" and c["col"] == 1 and c["text"]:
            for r in range(c["row"], c["row"] + c["row_span"]):
                labels[r] = c["text"]
                beside[r] = c["row"]
    # a row with cells but none in the first column belongs to the label
    # above it (its first cell stands for several rows), unless that is
    # a group row (a label alone): then a text in the second column is the
    # label of the others ("Sex", under it and further right "Male")
    filled, second = {}, {}
    for c in cells:
        if c["role"] == "body" and c["text"]:
            filled.setdefault(c["row"], set()).add(c["col"])
            if c["col"] == 2:
                second[c["row"]] = c
    groups = row_groups(cells)
    last, above = "", 0
    for r in sorted(filled):
        if labels.get(r):
            last, above = labels[r] if len(filled[r]) > 1 else "", r
            if beside[r] in groups:
                groups[r] = groups[beside[r]]
        elif last and len(filled[r]) >= 2:
            labels[r] = last
            groups[r] = groups.get(above, "")
        elif len(filled[r]) >= 2 and r in second and not is_value(second[r]["text"]):
            labels[r] = second[r]["text"]
            groups[r] = " / ".join(filter(None, (groups.get(above), labels.get(above))))
            second[r] = None    # the label itself has none
    of_itself = [c for c in cells if second.get(c["row"], c) is None and c["col"] == 2]
    for c in cells:
        c["header"] = "" if c["role"] == "note" else " / ".join(headings.get(c["col"], []))
        c["row_label"] = labels.get(c["row"], "") if c["role"] == "body" else ""
        c["row_group"] = groups.get(c["row"], "")
    for c in of_itself:
        c["row_label"] = ""
    return cells


# the level that others are compared with: its row is often empty
# ("Never (ref)", "<40")
REFERENCE_LEVEL = re.compile(r"^[^A-Za-z]*\d[^A-Za-z]*[a-z]?$|(?:^|[(\[,:]\s*)(?:ref|reference|referent|rc)\.?(?:\s(?:group|category|level))?[)\]]?\W{0,3}$", re.I)


def row_groups(cells, titles=True):
    """{row: the names it stands under}, of the body rows of a table, joined
    with " / ". A row label stands under the last one above it that starts
    further left ("Sex" over the indented "Male" and "Female"), and under
    the last title of a block: a row with nothing but a label, and no
    indented row below it. The level that others are compared with
    ("Never (ref)", "<40") is no title. titles=False: without those titles,
    only the names that a row stands further right than."""
    labels = {}
    filled = {c["row"] for c in cells if c["role"] == "body" and c["col"] > 1 and c["text"]}
    for c in cells:
        if c["role"] == "body" and c["col"] == 1 and c["text"]:
            labels[c["row"]] = (c["text"], c.get("indent", 0))
            if any(r in filled for r in range(c["row"], c["row"] + c["row_span"])):
                filled.add(c["row"])        # a label over several rows, with cells in a later one only
    # rows without a label but with a level in the second column and values:
    # the label over them ("Sex" over "Male") is theirs, no title of the later labels
    of_values = {c["row"] for c in cells if c["role"] == "body" and c["col"] > 2 and is_value(c["text"])}
    levels = {c["row"] for c in cells if c["role"] == "body" and c["col"] == 2 and c["text"] and not is_value(c["text"])
              and c["row"] in of_values and c["row"] not in labels}
    rows = sorted(filled | labels.keys())
    filled |= {r for r, below in zip(rows, rows[1:]) if below in levels}
    order = sorted(labels)
    out, over, title = {}, [], ""
    for r, below in zip(order, order[1:] + [None]):
        text, indent = labels[r]
        opens = below is not None and labels[below][1] > indent + GROUP_INDENT
        if r not in filled and not opens and not REFERENCE_LEVEL.search(text):
            title, over = text, []
            continue
        while over and over[-1][1] >= indent - GROUP_INDENT:
            over.pop()
        out[r] = " / ".join([title] * bool(title and titles) + [name for name, _ in over])
        if opens:
            over.append((text, indent))
    return out


def tagged_header(cells):
    """The cells of a tagged table (pdf_tags.cells_from_tags) with their
    headings put right: heading cells of a row do not lie over each other,
    and the row under a heading over several columns is a header row too,
    when it holds no values and its first column is empty (or under the
    heading as well). So is it when the first column has no heading yet:
    a row whose first column is empty too, or one with a text in each
    column under a heading over several columns."""
    # an empty heading cell under the place of another heading of its row is none
    named = {}
    for c in cells:
        if c["role"] == "header" and c["text"].strip():
            named.setdefault(c["row"], set()).update(range(c["col"], c["col"] + c["col_span"]))
    cells = [c for c in cells if c["role"] != "header" or c["text"].strip()
             or not named.get(c["row"], set()) & set(range(c["col"], c["col"] + c["col_span"]))]
    grid = [c for c in cells if c["role"] != "note"]
    width = max((c["col"] + c["col_span"] - 1 for c in grid), default=0)
    head = [c for c in grid if c["role"] == "header"]
    for r in {c["row"] for c in head}:
        end, moved = 0, []
        for c in sorted((c for c in head if c["row"] == r), key=lambda c: c["col"]):
            moved.append((c, max(c["col"], end + 1)))
            end = moved[-1][1] + c["col_span"] - 1
        if end <= width:
            for c, col in moved:
                c["col"] = col
    for _ in range(2):
        last = max((c["row"] for c in grid if c["role"] == "header"), default=0)
        wide = [c for c in grid if c["role"] == "header" and c["row"] == last
                and 2 <= c["col_span"] < width]
        row = [c for c in grid if c["row"] == last + 1 and c["text"].strip()]
        if (len(row) < 2 or max(c["row"] for c in grid) <= last + 1
                or 3 * sum(is_value(c["text"]) for c in row) > len(row)):
            break
        label = any(c["col"] == 1 for c in row)
        named = any(c["col"] == 1 and c["text"].strip() for c in grid if c["role"] == "header")
        if not (wide and (not label or any(c["col"] == 1 for c in wide))
                or not named and (not label or wide and len(row) == width)):
            break
        for c in grid:
            if c["row"] == last + 1:
                c["role"] = "header"        # the empty ones too
    # in the order of their places, also where the tags have another (tables.csv, export_json)
    return sorted(label_cells(join_indent(name_row(cells))), key=lambda c: (c["row"], c["col"]))


def fitted_columns(cols, part):
    """The columns cols of another part of the same table, moved to the
    place of this one (a Grid, whose table may start further left or right on
    its page), or None when they do not fit: a piece of this part lies
    across the gap between two of them, at both of its ends."""
    move = min(p["left"] for p in part.body) - cols[0][0]
    cols = [(a + move, b + move) for a, b in cols]
    edges = [float("-inf")]
    for (_, end), (start, _) in zip(cols, cols[1:]):
        free = [x for x in (start - 0.1 * part.size, end + 0.1 * part.size)
                if not any(p["left"] < x < p["right"] for p in part.body)]
        if not free:
            return None
        edges.append(free[0])
    out = []
    for col, low, high in zip(cols, edges, edges[1:] + [float("inf")]):
        held = [p for p in part.body if p["left"] >= low and p["right"] <= high]
        out.append((min(p["left"] for p in held), max(p["right"] for p in held)) if held else col)
    return out


def common_columns(parts):
    """The parts of a table that goes on over several pages, with the same
    columns: each page shows them anew, and two columns look like one where
    a page has long texts in them. The parts with fewer columns are built
    again with those of the part with the most, where they fit
    (fitted_columns)."""
    grids = [p for p in parts if isinstance(p, Grid) and p.cols]
    most = max(grids, key=lambda p: len(p.cols), default=None)
    out = []
    for part in parts:
        cols = (fitted_columns(most.cols, part)
                if isinstance(part, Grid) and part.cols and len(part.cols) < len(most.cols) else None)
        out.append(part.again(cols) if cols else part)
    return out


def continue_table(first, cells):
    """Cells of a later part of a table (a page with "Table 2
    (continued)") given the cells of its first part. If the later part
    does not repeat the header (its first row is not the first part's
    header) and has as many columns, its first row is a body row and the
    first part's header heads its columns. Otherwise it is returned as
    it is."""
    head = [c for c in first if c["role"] == "header"]
    if not head or not cells:
        return cells
    def width(cs):
        return max(c["col"] + c["col_span"] - 1 for c in cs)
    own = [c for c in cells if c["role"] == "header"]
    if own and sorted(c["text"] for c in own) == sorted(c["text"] for c in head):
        return cells
    if width(cells) != width(first):
        return cells
    top = min(c["row"] for c in head)
    copies = [dict(c, row=c["row"] - top - 1000) for c in head]
    body = [dict(c, role="body" if c["role"] == "header" else c["role"]) for c in cells]
    out = label_cells(copies + body)
    return [c for c in out if c["row"] > -500]


def under_last_names(before, cells):
    """The cells of a later part of a table with the names of its first rows
    that stand on a page before. before: the body cells of the parts before
    it (rows_after). label_cells names the rows of all parts together: from
    there, a row takes its label, and the names that stand on a page before.
    These are the names of the last row with values on that page, or the first
    of them (then no other name came between). Names that the part itself has
    come after the first ones, when they stand further right than these and so
    take the place of the last ("A / B", then C as far right as B); after all
    of them a name further right is none of theirs: two pages do not start
    equally far left. Not when the part has another number of columns. Changes the cells."""
    def width(cs):
        return max((c["col"] + c["col_span"] - 1 for c in cs), default=0)
    body = [c for c in cells if c["role"] == "body"]
    if not before or width(before) != width(body):
        return cells
    above = [c for c in before if c["col"] > 1 and c["text"]]
    names = max(above, key=lambda c: c["row"])["row_group"] if above else ""
    together = label_cells([dict(c) for c in rows_after(before, body)])
    indented = row_groups(together, titles=False)
    for c, found in zip(body, together[len(before):]):
        c["row_label"] = found["row_label"] or c["row_label"]
        own, group = c["row_group"], found["row_group"]
        earlier = group[:-len(" / " + own)] if own else group
        if own and (earlier == names or not indented.get(found["row"], "").endswith(" / " + own)):
            continue
        if f"{names} / ".startswith(earlier + " / "):
            c["row_group"] = group
    return cells


def last_row(cells):
    """The last row in which one of the cells stands, 0 without cells."""
    return max((c["row"] + c["row_span"] - 1 for c in cells), default=0)


def rows_after(before, cells):
    """The body cells of the parts of a table before the next one, their
    rows counted on: those of before with those of cells."""
    return before + [dict(c, row=c["row"] + last_row(before)) for c in cells if c["role"] == "body"]


def cell_units(cells):
    """The texts a profile with `table_text: cells` matches in a table, so
    that an item and its value are seen together even when they sit in
    different cells: each header row as one text (cells joined with
    " | "); each body cell as "row label | column heading: text" (parts
    left out when empty); a first-column cell only when the rest of its row is empty (a group
    row such as "Primary outcomes", or a table of one column), since
    otherwise it is the label of the other cells; each note. Dicts with
    text, row, col (0 for a header row) and role, in reading order."""
    units = []
    for r in sorted({c["row"] for c in cells if c["role"] == "header"}):
        row = sorted((c for c in cells if c["role"] == "header" and c["row"] == r),
                     key=lambda c: c["col"])
        text = " | ".join(c["text"] for c in row if c["text"])
        if text:
            units.append(dict(text=text, row=r, col=0, role="header"))
    body = sorted((c for c in cells if c["role"] == "body" and c["text"]),
                  key=lambda c: (c["row"], c["col"]))
    filled = {r for c in body if c["col"] > 1
              for r in range(c["row"], c["row"] + c["row_span"])}
    for c in body:
        if c["col"] == 1:
            if not any(r in filled for r in range(c["row"], c["row"] + c["row_span"])):
                units.append(dict(text=c["text"], row=c["row"], col=1, role="body"))
            continue
        head = c["header"].rstrip(": ")
        text = f"{head}: {c['text']}" if head else c["text"]
        if c["row_label"]:
            text = f"{c['row_label']} | {text}"
        units.append(dict(text=text, row=c["row"], col=c["col"], role="body"))
    units += [dict(text=c["text"], row=c["row"], col=c["col"], role="note")
              for c in sorted(cells, key=lambda c: (c["row"], c["col"]))
              if c["role"] == "note" and c["text"]]
    return units
