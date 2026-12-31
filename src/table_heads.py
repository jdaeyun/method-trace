"""The header of a PDF table: which rows it has, and over which columns
each heading stands (see table_grid).

Header: the rows above the first rule inside the table that runs
across most of it (with pieces in two or more columns above it: a
title line alone does not count; and with no more lines above it than
below it: the rule under the table is not the header's); without
such a rule, the leading
rows that are all bold (pieces with bold=True, a body row after
them: bold_header; one bold row of two lines stays one header row);
else the first row. A header on a coloured band ends where the colour
ends (banded_header). A heading stands over the columns of the short
rule under it (ruled_span), or over the columns whose headings repeat
under it and its neighbours: "n | %" under "Men" and under "Women"
(repeated_span), or over those in whose middle it stands
(centred_spans), and over the columns after these without a heading
(spans_to_next). The headings of a line share out the named columns
under them (shared_spans), and all of those under a rule they stand
on (headings_on_rule; over_table: one heading over the whole table).
"95% CI" stands over both limits (interval_columns).
A header row that only goes on with the headings above it ("(n = 45)")
is joined to them (joined_headings).
"""
import re

if __package__:
    from .table_columns import (
        _between, _join, _lines, _over, _span, BRACKET_LABEL, CORE, CORE_OFF, is_value,
        one_in_each, OVERLAP, SAME_LINE, WORD_SPACE)
    from .table_rows import FULL_RULE, HEADER_LINES
else:
    from table_columns import (
        _between, _join, _lines, _over, _span, BRACKET_LABEL, CORE, CORE_OFF, is_value,
        one_in_each, OVERLAP, SAME_LINE, WORD_SPACE)
    from table_rows import FULL_RULE, HEADER_LINES


RULED_SHARE = 0.6    # a rule over this share of the table's width lies between two lines of headings
BAND_SHARE = 0.7     # a coloured band over this share of the table's width lies behind its rows
HEADER_ROWS = 5      # rows are added to a header up to this many

# The rest of a caption: "(continued)", in English and German
CONTINUED = re.compile(r"\W*(continued|cont\.|fortsetzung)\W*", re.I)

# The number of a table on a line of its caption
TABLE_NUMBER = re.compile(r"(table\s+)?\d+\.?", re.I)

# The number of a row or of a list's point in the first column: a row of data
ROW_NUMBER = re.compile(r"\(?([ivx]+|\d+|[a-z])[.)]|\d+")

# A value with more behind it ("5 (3-6) cm", "1 (ref)", "n=15/45"), or yes/no
# (not the heading "Yes (n (%))")
VALUE_START = re.compile(r"\W?\d[\d.,]*%?\s*\(|(yes|no)\b(?!\.|\s*\(?(?:n|no\.?)\s*=|\s*\(n\b)|n\s*=\s*\d+/", re.I)

# a word in a text with a number ("Dose 3", "Qa4")
NAME_WORD = re.compile(r"[A-Za-z]{2}")
LETTER_FIRST = re.compile(r"\W*[^\W\d_]")

# a class of values, which can be a heading: "10-19"
CLASS = re.compile(r"\d[\d.]*\s?[-\u2013]\s?\d[\d.]*")

# the size of a group: "(n = 45)"
ONLY_N = re.compile(r"\W*n\s*=\s*[\d,. ]+\W*", re.I)
PART_OF_VALUE = re.compile(r"[(%.]")     # in a value, not in a year or a class ("2019")

# the rest of a heading in the next line: "(n = 45)", "ratio", not "p"
HEADING_GOES_ON = re.compile(r"[(\[]|[Nn]\s*=|(?!p\b)[a-z]{2,}")
HEADING_GAP = 0.8    # ... at most this many heights below it
SHARE_OFF = 0.2      # headings that share out the columns under them stand this near (share of the width) to the middle
CLOSE = 0.3          # a heading beside another starts at least this far above its foot (in heights)
ONE_MIDDLE = 0.2     # the lines of one heading have their middles (or left edges) this near (in heights)
LEFT_OFF = 1.5       # ... or this near (in heights) to the left edge of the first of them


def bold_header(rows, cols):
    """Without a rule under the header: the header ends under the leading
    rows that are all bold (pieces in two or more columns, or the first
    row), when a later row is not all bold; one such row too, so that
    its lines are kept together. Returns the bottom of the header, or
    None."""
    def bold(row):
        known = [p for p in row if "bold" in p]
        return bool(known) and len(known) == len(row) and all(p["bold"] for p in known)
    k = 0
    while k < len(rows) and bold(rows[k]) and (
            k == 0 or len({_span(p, cols)[0] for p in rows[k]}) >= 2):
        k += 1
    if k == 0 or k == len(rows) or bold(rows[k]):
        return None  # no bold row at the top, or no body row after
    return min(p["bottom"] for p in rows[k - 1])


def ruled_span(piece, line, below, cols, rules, size):
    """The columns over which a heading stands by the short rule under it:
    (first column, number of columns), or None. The heading must be the
    only one of its line over the rule, with two or more headings under
    it. line, below: the pieces of its line and of the next line of the
    header; rules: (y, left, right) of the rules that do not reach the
    first column."""
    if not below:
        return None
    floor = max(q["top"] for q in below)

    def middle(q):
        return (q["left"] + q["right"]) / 2
    centre = middle(piece)
    under = [(a, b) for y, a, b in rules
             if floor - OVERLAP * size <= y <= piece["bottom"] + OVERLAP * size and a <= centre <= b]
    if not under:
        return None
    a, b = max(under, key=lambda r: r[1] - r[0])
    if (any(q is not piece and a <= middle(q) <= b for q in line)
            or sum(a <= middle(q) <= b for q in below) < 2):
        return None
    hit = [k for k, (x, y) in enumerate(cols, 1) if min(b, y) - max(a, x) > 0.5 * (y - x)]
    return (hit[0], hit[-1] - hit[0] + 1) if hit else None


def _under_rule(piece, later, rules, size):
    """The first two lines of the header under the rule below a heading, when
    a line of other headings lies between them ("Year" beside "Incidence"
    over "Men | Women"), or the next line has one heading alone, over
    some of the columns. later: the pieces of the header under its line."""
    def middle(q):
        return (q["left"] + q["right"]) / 2
    over = [r for r in rules if r[0] <= piece["bottom"] + OVERLAP * size and r[1] <= middle(piece) <= r[2]]
    if not over:
        return []
    y, a, b = max(over)
    lines = _lines([q for q in later if q["top"] <= y + OVERLAP * size and a <= middle(q) <= b], size)
    return [q for line in lines[:2] for q in line]


def banded_header(lines, fills, cols, rules, size):
    """The bottom of a header on a coloured band (fills), or None: the
    lines from the top whose pieces all lie on the colour of the first
    line, when lines on another colour (or none) follow. A last line of
    one piece that starts in the first column, under a rule, is a group
    row on the same band. fills: (left, bottom, right, top, colour), in the
    order they were drawn (the last one is on top)."""
    def colour(p):
        x, y = (p["left"] + p["right"]) / 2, (p["bottom"] + p["top"]) / 2
        hit = [f[4] for f in fills if f[0] - 2 <= x <= f[2] + 2 and f[1] <= y <= f[3]]
        return hit[-1] if hit else None
    if not fills:
        return None
    first = colour(lines[0][0])
    if first is None:
        return None
    k = 0
    while k < len(lines) and all(colour(p) == first for p in lines[k]):
        k += 1
    while (k > 1 and len(lines[k - 1]) == 1 and _span(lines[k - 1][0], cols)[0] == 1
           and any(lines[k - 1][0]["top"] - SAME_LINE * size <= r[0]
                   <= min(p["bottom"] for p in lines[k - 2]) + SAME_LINE * size for r in rules)):
        k -= 1
    if k in (0, len(lines)) or k > max(HEADER_LINES, len(lines) - k):
        return None
    return min(p["bottom"] for line in lines[:k] for p in line)


def band_edges(fills, lines, left, right, size):
    """The heights where a coloured band behind the table's rows starts or
    ends (a band: a box, or boxes side by side, over BAND_SHARE of the
    width), without those that run through a line."""
    bands = {}
    for a, b, c, d, colour in fills:
        if min(c, right) - max(a, left) >= BAND_SHARE * (right - left):
            bands[(a, b, c, d)] = [right - left]
        else:
            bands.setdefault((round(b), round(d), colour), []).append(min(c, right) - max(a, left))
    ys = set()
    for key, widths in bands.items():
        if sum(widths) >= BAND_SHARE * (right - left):
            ys.update((round(key[1], 1), round(key[3], 1)) if len(key) == 4 else key[:2])
    return [y for y in ys if not any(
        min(p["bottom"] for p in line) + OVERLAP * size < y < max(p["top"] for p in line) - OVERLAP * size
        for line in lines)]


def joined_headings(cells, at, rules, size):
    """The cells, with a header row that only goes on with the headings
    above it joined to them ("(n = 45)" under "Control"): all cells of
    both rows are in single columns, at least half of those under a
    heading start like the rest of one, the lines are near and no rule
    lies between them. at: the top and the bottom of each header row.
    Second, the row number that each header row has now."""
    n = max((c["row"] for c in cells if c["role"] == "header"), default=0)
    if n < 2:
        return cells, list(range(1, n + 1))
    rows = {r: {c["col"]: c for c in cells if c["row"] == r} for r in range(1, n + 1)}
    single = {r: all(c["col_span"] == 1 for c in cells if c["row"] == r) for r in rows}
    into, gone = {}, set()
    for r in range(2, n + 1):
        above = into.get(r - 1, r - 1)
        both = [c for c in rows[r] if c in rows[above]]
        goes = sum(bool(HEADING_GOES_ON.match(rows[r][c]["text"])) for c in both)
        high, low = at[r - 2][1], at[r - 1][0]
        if (single[r] and single[r - 1] and both and goes >= 0.5 * len(both)
                and high - low <= HEADING_GAP * size
                and not any(low - 1 <= rule[0] <= high + 1 for rule in rules)):
            into[r] = above
            for c, cell in rows[r].items():
                if c in rows[above]:
                    rows[above][c]["text"] += " " + cell["text"]
                    gone.add(id(cell))
                else:
                    rows[above][c] = cell
                    cell["row"] = above
    left = sorted({c["row"] for c in cells if id(c) not in gone})
    number = {r: k for k, r in enumerate(left, 1)}
    out = [c for c in cells if id(c) not in gone]
    for c in out:
        c["row"] = number[c["row"]]
    return sorted(out, key=lambda c: (c["row"], c["col"])), [number[into.get(r, r)] for r in range(1, n + 1)]


def numbered(row, cols):
    """Whether the first column of a row holds a number alone ("15",
    "i.", "(a)")."""
    return any(ROW_NUMBER.fullmatch(p["text"].strip()) for p in row if _span(p, cols)[0] == 1)


def caption_lines(split, cols, rules, size):
    """The header's first lines that are the rest of the caption: one piece
    from the table's left edge over two or more columns (or with the
    table's number before it, or "(continued)"), and a short last line
    of it over a full rule. The headings must follow, not a
    numbered row. Not a line under a full rule: the rule ends the
    caption. split: (whether it is the header, pieces) of each row."""
    left, right = min(p["left"] for _, row in split for p in row), cols[-1][1]
    head = _lines([p for is_head, row in split if is_head for p in row], size)
    body = [line for is_head, row in split if not is_head for line in _lines(row, size)]
    if head and len(head[0]) == 1 and not CONTINUED.fullmatch(head[0][0]["text"]) and any(
            r[1] >= FULL_RULE and r[0] >= head[0][0]["top"] - OVERLAP * size for r in rules):
        return []
    k = 0
    while k < len(head):
        line = sorted(head[k], key=lambda p: p["left"])
        first, last = line[0], line[-1]
        if (abs(first["left"] - left) > size or len(line) > 2
                or (len(line) == 2 and not TABLE_NUMBER.fullmatch(first["text"].strip()))):
            break
        ends = (k > 0 and k + 1 < len(head) and _span(head[k - 1][-1], cols)[1] >= 2
                and last["right"] - first["left"] > 0.15 * (right - left)
                and any(r[1] >= FULL_RULE and head[k + 1][0]["bottom"] < r[0] <= first["bottom"] + 2
                        for r in rules))
        if _span(last, cols)[1] < 2 and not CONTINUED.fullmatch(last["text"]) and not ends:
            break
        k += 1
    after = (head + body[:1])[k:k + 1]
    if not k or len(split) <= 2 or not after or len(after[0]) < 2:
        return []
    return [] if numbered(after[0], cols) else head[:k]


def bold_lines(split, cols, size):
    """How many of the header's first lines are bold, when rows that are
    not bold and start in the first column follow them in what was taken
    as the header (the rule under the header is not known); else None."""
    lines = _lines([p for is_head, row in split if is_head for p in row], size)
    k = 0
    while k < len(lines) and all(p.get("bold") for p in lines[k]):
        k += 1
    if (0 < k < len(lines) and len(lines[k]) >= 2
            and not any(p.get("bold") for line in lines[k:] for p in line)
            and any(_span(p, cols)[0] == 1 for p in lines[k])):
        return k
    return None


def first_values(split, cols, size):
    """The number of the header's first lines, when a line of values with
    its own label follows them in what was taken as the header ("Sex,
    female | 91 (80%)" under "Variable | Treated"): the lines above it name
    all its columns already, or none but the first ("Outcomes" alone over
    "Death, n (%) | 4 (6.6%)": then only the first line is the header).
    Else None."""
    lines = _lines([p for is_head, row in split if is_head for p in row], size)
    named = set()
    # rows with numbers: "1" is a label when the next one is "2" ("Case 1", "Case 2")
    second = next((p["text"].strip().rstrip(".") for is_head, row in split if not is_head
                   for p in row if _span(p, cols)[0] == 1), "")
    for k, line in enumerate(lines):
        at = {_span(p, cols)[0] for p in line}
        rest = [p["text"].strip() for p in line if _span(p, cols)[0] > 1]
        values = sum(is_value(v) for v in rest)
        label = [p["text"].strip() for p in line if _span(p, cols)[0] == 1]
        if (k and 1 in at and at <= named and rest and values >= 0.5 * len(rest)
                and (not is_value(label[0]) or second == re.sub(r"1\.?$", "2", label[0]) != label[0])
                and not HEADING_GOES_ON.match(label[0])):
            return k
        if (k and len(lines[0]) == 1 and named == {1} and at >= {1, 2}
                and all(is_value(v) and PART_OF_VALUE.search(v) for v in rest)):
            return 1
        for p in line:
            c, n = _span(p, cols)
            named |= set(range(c, c + n))
    return None


def bold_names(split, n, cols):
    """Whether row n, the first one under the header, names three or more
    columns in bold ("Author | Year | Country" under "Study details"),
    while no row under it has two cells in bold."""
    def at(row):
        return {_span(p, cols)[0] for p in row}
    return (len(at(split[n][1])) > 2 and all(p.get("bold") for p in split[n][1])
            and not any(len(at([p for p in row if p.get("bold")])) > 1 for _, row in split[n + 1:]))


def is_header_row(split, n, cols):
    """Whether row n, the first one under the header, is a header row too
    ("n | %" under "Men | Women", with a rule between them): no values in
    it, but values under it in more than half of its columns. Not when
    the header names every column already, or when a row like it with
    other words stands further down: these head a group of rows each."""
    head = [_span(p, cols) for is_head, row in split[:n] if is_head for p in row]
    row = split[n][1]
    at = {_span(p, cols)[0] for p in row}
    cells = {}      # a heading in two lines ("95%" over "CI") is one text
    for p in sorted(row, key=lambda p: (-round(p["bottom"]), p["left"])):
        cells.setdefault(_span(p, cols)[0], []).append(p["text"])
    cells = {c: _join(texts).strip() for c, texts in cells.items()}
    others = [text for c, text in cells.items() if c > 1]
    # "Dose 3", "\u03c72" are names while most columns have no heading yet, "(n = 45)" always
    named = {k for c, n_cols in head for k in range(c, c + n_cols)} - {1}
    bare = 2 * len(named) <= len(cols) - 1

    # classes ("10-19 | 20-29 | p") are names when the header has none for the
    # first column and this row has one for (almost) every column
    classes = (1 not in {c for c, _ in head} and 1 in at and len(at) >= len(cols) - 1 > 2
               and any(LETTER_FIRST.match(text) and not is_value(text) for text in others))

    def named_so(text):
        return (classes and CLASS.fullmatch(text)
                or bare and NAME_WORD.search(text)
                or len(cols) > 2 and (bare and LETTER_FIRST.match(text) or ONLY_N.fullmatch(text)))
    # "\u03c72 | df | \u03c72 | df": names, though they look like values; not "ref | ns | ref | ns"
    names = [text for c, text in sorted(cells.items()) if c > 1]
    k = len(names) // 2
    twice = (1 not in at and k >= 2 and names == 2 * names[:k]
             and all(LETTER_FIRST.match(text) and (not is_value(text) or re.search(r"\d", text)) for text in names))
    if (len(at) < 2 or any(is_value(text) and not named_so(text) for text in cells.values()) and not twice
            or any(VALUE_START.match(text) for text in others)
            or numbered(row, cols)):
        return False
    first = {c for c, _ in head}
    if 1 in first and 1 in at and len(first) == len(cols) and all(k == 1 or c == 1 for c, k in head):
        return False
    if bold_names(split, n, cols):
        return True
    values_seen = False
    for _, later in split[n + 1:]:      # a row like it under rows of values: both are group rows
        if any(is_value(p["text"]) or VALUE_START.match(p["text"].strip()) for p in later):
            values_seen = True
        elif (values_seen and {_span(p, cols)[0] for p in later} - {1} == at - {1}
                and {p["text"].strip() for p in later if _span(p, cols)[0] > 1} != set(others)):
            return False
    of_values = known = 0
    for c in at - {1}:
        below = [is_value(p["text"]) for _, r in split[n + 1:] for p in r if _span(p, cols) == (c, 1)]
        known += bool(below)
        of_values += bool(below) and sum(below) >= 0.5 * len(below)
    return of_values > 0.5 * known


def header_rows(split, cols, rules, size):
    """(rows, notes): the rows with the end of the header put right.
    split: (whether it is the header, pieces) of each row. The rest of
    the caption is taken out of the header (caption_lines; returned as
    notes), rows of data too (bold_lines, first_values), and header rows
    under a rule are added (is_header_row)."""
    taken = [p for line in caption_lines(split, cols, rules, size)
             for p in sorted(line, key=lambda p: p["left"])]
    if taken:
        ids = {id(p) for p in taken}
        split = [(is_head, [p for p in row if id(p) not in ids]) for is_head, row in split]
        split = [s for s in split if s[1]]
        split[0] = (True, split[0][1])
    k = bold_lines(split, cols, size) or first_values(split, cols, size)
    if k:
        lines = _lines([p for is_head, row in split if is_head for p in row], size)
        split = ([(True, [p for line in lines[:k] for p in line])] + [(False, line) for line in lines[k:]]
                 + [s for s in split if not s[0]])
    n = sum(is_head for is_head, _ in split)
    if 0 < n < len(split) - 1 and rest_of_headings(split[n][1], split[n + 1][1], cols):
        split = split[:n] + [(True, split[n][1])] + split[n + 1:]
    return more_header_rows(split, cols), taken


def rest_of_headings(row, after, cols):
    """Whether the first row under the header is the last line of its
    headings ("or n (%)" under "Median (IQR)"): no label, and each cell
    starts with a small letter or is a bracket alone. The row after it
    has a label."""
    texts = [p["text"].strip() for p in row]
    return (all(_span(p, cols)[0] > 1 for p in row) and any(_span(p, cols)[0] == 1 for p in after)
            and all(not is_value(text) and (BRACKET_LABEL.fullmatch(text)
                                            or text[:1] not in "([" and HEADING_GOES_ON.match(text))
                    for text in texts))


def more_header_rows(split, cols):
    """split with the rows under the header that belong to it
    (is_header_row) made header rows; also one that stands over the row
    that names all columns ("Items | Place | Age" over "No. | Answer |
    Town | Country | p | Median | p")."""
    n = sum(is_head for is_head, _ in split)
    while 0 < n < min(HEADER_ROWS, len(split) - 1):
        added = split[:n] + [(True, split[n][1])] + split[n + 1:]
        if not is_header_row(split, n, cols) and not (
                n + 2 < len(split) and stands_over(split[n][1], split[n + 1][1], cols)
                and is_header_row(added, n + 1, cols)):
            break
        split, n = added, n + 1
    return split


def stands_over(row, names, cols):
    """Whether a row without values has fewer cells than the next one,
    which has one in each column."""
    at = {_span(p, cols)[0] for p in row}
    return (2 <= len(at) < len(cols) and {_span(p, cols)[0] for p in names} == set(range(1, len(cols) + 1))
            and not any(is_value(p["text"]) for p in row))


def repeated_span(piece, line, below, cols, size, ruled=False):
    """The columns over which a heading stands when the headings under its
    line repeat: (first column, number of columns), or None. Either the
    columns are repeats of one series ("n | % | n | %") with one heading
    of the line over each (one_in_each too when a rule lies between the
    lines: ruled); or the headings from its column on are those from the
    column of another heading of the line. line: the pieces of the
    heading's line; below: the pieces of the header under it."""
    n = len(cols)
    at = {id(q): _span(q, cols) for q in line}
    starts = sorted({col for col, _ in at.values()} | {n + 1})
    if not below or len(starts) < 3:
        return None     # no second heading in the line
    names = [""] * (n + 1)
    for q in sorted(below, key=lambda q: (-q["top"], q["left"])):
        col, span = _span(q, cols)
        for k in range(col, col + span):
            names[k] += (re.sub(r"\W+", "", q["text"]) or q["text"].strip()).lower()   # "%"
    best = None
    for size_ in range(2, n // 2 + 1):
        for s in range(1, n - 2 * size_ + 2):
            series = names[s:s + size_]
            if not all(series) or any(size_ % d == 0 and series == series[:d] * (size_ // d)
                                      for d in range(1, size_)):
                continue
            times = 1
            while names[s + times * size_:s + (times + 1) * size_] == series:
                times += 1
            heads = []
            for a in range(s, s + times * size_, size_):
                own = [q for q in line if cols[a - 1][0] - 1 <= (q["left"] + q["right"]) / 2
                       <= cols[a + size_ - 2][1] + 1]
                if len(own) != 1 or not _over(own[0], a, a + size_ - 1, below, cols, size):
                    break
                heads.append((own[0], a))
            if ruled and s > 1 and times > 1 and len(heads) < times:
                heads = one_in_each(line, cols, s, size_, times, size) or []
            if times > 1 and len(heads) == times and (best is None or times * size_ > best[0]):
                best = (times * size_, size_, heads)
    if best:
        for q, a in best[2]:
            if q is piece:
                return a, best[1]

    def reach(q):   # from its column to the next heading of the line, all with a heading under them
        col = at[id(q)][0]
        end = next(k for k in starts if k > col)
        found = names[col:end]
        return found[:found.index("")] if "" in found else found
    col, span = at[id(piece)]
    mine, same = reach(piece), 0
    for q in line:
        if at[id(q)][0] == col:
            continue
        k = 0
        for a, b in zip(mine, reach(q)):
            if a != b:
                break
            k += 1
        same = max(same, k)
    if same >= max(2, span) and _over(piece, col, col + same - 1, below, cols, size):
        return col, same
    return None


def column_cores(rows, cols):
    """Where the usual cell of each column stands: the median left and
    right edge of its cells in the body, or None."""
    def median(values):
        values = sorted(values)
        return (values[(len(values) - 1) // 2] + values[len(values) // 2]) / 2
    cores = []
    for c in range(1, len(cols) + 1):
        own = [p for row in rows for p in row if _span(p, cols) == (c, 1)]
        cores.append((median([p["left"] for p in own]), median([p["right"] for p in own])) if own else None)
    return cores


def centred_spans(line, below, cols, cores, size):
    """{id(heading): (first column, number of columns)} for the headings
    of a line that stand between the cores of the columns (column_cores),
    in the middle of several, each with a heading under it. Not one that
    stands over its own column: in the middle of its core or at one of
    its edges. When headings could take the same column, as many as
    possible get theirs, those nearest to the middle first. below: the
    lines of the header under this one."""
    under = [{k for p in low for k in range(_span(p, cols)[0], sum(_span(p, cols)))} for low in below]

    def off(p, a, b):
        """How far (in heights) p stands from the middle of columns a to b."""
        return abs(p["left"] + p["right"] - cores[a - 1][0] - cores[b - 1][1]) / 2 / size
    line = sorted(line, key=lambda p: p["left"])
    best = {0: (0, 0.0, [])}    # last column taken: (headings widened, minus their distance, spans)
    for p in line:
        col, span = _span(p, cols)
        last = col + span - 1
        options = [(col, last, 0.0)]
        if cores[col - 1] and cores[last - 1]:
            own = min(off(p, col, last), abs(p["left"] - cores[col - 1][0]) / size,
                      abs(p["right"] - cores[last - 1][1]) / size)
            for a in range(2, col + 1):
                for b in range(last, len(cols) + 1):
                    if b - a < span or not cores[a - 1] or not cores[b - 1]:
                        continue
                    wide = set(range(a, b + 1))
                    first = next((names for names in under if names & wide), set())
                    if (wide <= set().union(*under) and set(range(col, last + 1)) <= first
                            and off(p, a, b) <= CORE_OFF and own > max(CORE_OFF, 2 * off(p, a, b))):
                        options.append((a, b, off(p, a, b)))
        found = {}
        for end, (n, near, spans) in best.items():
            for a, b, far in options:
                got = (n + (b - a >= span), near - far, spans + [(a, b - a + 1)])
                if a > end and (b not in found or got[:2] > found[b][:2]):
                    found[b] = got
        if not found:
            return {}
        best = found
    spans = max(best.values(), key=lambda found: found[:2])[2]
    return {id(p): s for p, s in zip(line, spans) if s != _span(p, cols)}


def _names(below, cols):
    """(the columns with a heading in the lines below, left(k), right(k):
    the edges of the headings of column k alone, or of the column)."""
    names, named = {}, set()
    for low in below:
        for p in low:
            col, span = _span(p, cols)
            named.update(range(col, col + span))
            if span == 1:
                names.setdefault(col, []).append(p)

    def left(k):
        return min(p["left"] for p in names[k]) if k in names else cols[k - 1][0]

    def right(k):
        return max(p["right"] for p in names[k]) if k in names else cols[k - 1][1]
    return named, left, right


def shared_spans(line, below, cols, now, size):
    """{id(heading): (first column, number of columns)} for the headings
    of a line that share out the columns under them. Of columns next to
    each other that all have a heading in one line under this one, some
    have none over them yet: each heading of the line then takes two or
    more of them, so that none is left. Either each stands near the
    middle of its columns (SHARE_OFF) and not over the first or last of
    them alone, or all start at the left edge of their first column and
    take the same number. below: the lines of the header under this one;
    now: {id(heading): (first column, number of columns)} so far."""
    named, left, right = _names(below, cols)
    named -= {1}
    lines = [_names([low], cols)[0] for low in below]
    line = sorted(line, key=lambda p: p["left"])
    taken = {k for p in line for k in range(now[id(p)][0], sum(now[id(p)]))}
    if named <= taken:
        return {}

    def off(p, a, b):
        return abs(p["left"] + p["right"] - left(a) - right(b)) / 2
    found, start = {}, None
    for k in range(2, len(cols) + 2):
        if k in named:
            start = start or k
            continue
        run, start = range(start or k, k), None
        heads = [p for p in line if now[id(p)][0] in run and sum(now[id(p)]) - 1 in run]
        if not heads or not any(set(run) <= of_line for of_line in lines):
            continue
        # the next line names the columns beside a heading but not its own: it is the name of that one
        without = set(run) - next(of_line for of_line in lines if of_line & set(run))
        if without and without <= {k for p in heads for k in range(now[id(p)][0], sum(now[id(p)]))}:
            continue
        best = {run[0] - 1: (0.0, [])}      # last column taken: (distances from the middle, spans)
        for p in heads:
            col, span = now[id(p)]
            last = col + span - 1
            own = min(off(p, col, last), abs(p["left"] - left(col)), abs(p["right"] - right(last)))
            longer = {}
            for end, (far, spans) in best.items():
                for b in range(max(last, end + 2), run[-1] + 1) if end < col else ():
                    a, near = end + 1, off(p, end + 1, b)
                    if (near <= max(CORE_OFF * size, SHARE_OFF * (right(b) - left(a)))
                            and (own > CORE_OFF * size or (a, b) == (col, last))
                            and (b not in longer or far + near < longer[b][0])):
                        longer[b] = far + near, spans + [(a, b - a + 1)]
            best = longer
        each = len(run) // len(heads)
        if run[-1] in best:
            found.update((id(p), s) for p, s in zip(heads, best[run[-1]][1]))
        elif (len(heads) > 1 and each > 1 and len(run) == each * len(heads)
              and all(now[id(p)][0] == a and now[id(p)][1] <= each and abs(p["left"] - left(a)) <= CORE * size
                      for p, a in zip(heads, run[::each]))):
            found.update((id(p), (a, each)) for p, a in zip(heads, run[::each]))
    return found


def headings_on_rule(line, below, cols, now, rules, size):
    """{id(heading): (first column, number of columns)} for the headings
    of a line with a rule under it and other headings under the rule. A
    heading that goes on in the next line has no rule between, so each of
    these stands over columns under the rule: together over all of them
    that have a heading, all in the middle of their columns or all at the
    left edge of the first. When the rule reaches the first column, only a
    heading alone over it, in the middle of the others. below: the lines
    of the header under this one; now: {id(heading): (first column,
    number of columns)} so far, of the row; rules: (y, share, left,
    right)."""
    if not below:
        return {}
    named, left, right = _names(below, cols)
    y = min(p["bottom"] for p in line) + OVERLAP * size
    drawn = []      # [left, right] of the rules under the line, with those that touch joined
    for r in sorted((r for r in rules if len(r) > 3
                     and max(p["top"] for p in below[0]) - OVERLAP * size <= r[0] <= y), key=lambda r: r[2]):
        if drawn and r[2] <= drawn[-1][1] + 2:
            drawn[-1][1] = max(drawn[-1][1], r[3])
        else:
            drawn.append([r[2], r[3]])
    taken = {k for col, span in now.values() for k in range(col, col + span)}
    first = max((sum(now[id(p)]) for p in line if now[id(p)][0] == 1), default=2)
    found = {}
    for a, b in drawn:
        at = [k for k in range(1, len(cols) + 1) if a - 1 <= (left(k) + right(k)) / 2 <= b + 1]
        run = [k for k in at if k >= first and k in named]
        heads = sorted((p for p in line if a - 1 <= (p["left"] + p["right"]) / 2 <= b + 1
                        and now[id(p)][0] > 1), key=lambda p: p["left"])
        own = {k for p in heads for k in range(now[id(p)][0], sum(now[id(p)]))}
        if (not heads or len(run) < 2 or run[-1] - run[0] + 1 != len(run) or not own <= set(run)
                or set(run) <= taken or (1 in at and (len(heads) > 1 or set(run) & taken - own))):
            continue
        ways = []       # (distances, spans): all in the middle, all at the left edge
        for middle in (True, False):
            best = {run[0] - 1: (0.0, [])}      # last column taken: (distances, spans)
            for p in heads:
                longer = {}
                for end, (far, spans) in best.items():
                    c = end + 1
                    for k in range(max(sum(now[id(p)]) - 1, c), run[-1] + 1) if c <= now[id(p)][0] else ():
                        off = (abs(p["left"] + p["right"] - left(c) - right(k)) / 2 if middle
                               else abs(p["left"] - left(c)))
                        most = (size if 1 in at else SHARE_OFF * (right(k) - left(c)) if middle
                                else LEFT_OFF * size)
                        if ((off <= most or len(heads) == 1 and 1 not in at)
                                and (k not in longer or far + off < longer[k][0])):
                            longer[k] = far + off, spans + [(c, k - c + 1)]
                best = longer
            if run[-1] in best and (middle or 1 not in at):
                ways.append(best[run[-1]])
        if ways:
            found.update((id(p), s) for p, s in zip(heads, min(ways)[1]))
    return found


def widest_on_rule(line, below, cols, now, rules, size):
    """{id(heading): (first column, number of columns)} for the headings
    of a line with a rule under it that reaches the first column and other
    headings under the rule ("Soil depth" over "0-10 | 10-20 | 20-30"),
    when a heading stands in the middle of more columns than it has so
    far: the most columns next to it that have a heading under the rule
    and none of this line over it. Not one at the left edge of its own column. below:
    the lines of the header under this one; now: {id(heading): (first
    column, number of columns)} so far; rules: (y, share, left, right)."""
    if not below:
        return {}
    named, left, right = _names(below, cols)
    low = max(p["top"] for p in below[0]) - OVERLAP * size
    high = min(p["bottom"] for p in line) + OVERLAP * size
    found = {}
    for p in line:
        col, span = now[id(p)]
        if (col == 1 or abs(p["left"] - left(col)) <= CORE * size
                or not any(len(r) > 3 and low <= r[0] <= high and r[2] <= cols[0][1] and p["right"] <= r[3]
                           for r in rules)):
            continue
        # the headings beside it (now has the lines under this one too)
        spans = {id(q): found.get(id(q), now[id(q)]) for q in line}
        free = named - {1} - {k for q, (a, n) in spans.items() if q != id(p) for k in range(a, a + n)}
        a = b = col
        while a - 1 in free:
            a -= 1
        while b + 1 in free:
            b += 1
        ways = [(k - j + 1, j) for j in range(a, col + 1) for k in range(col + span - 1, b + 1)
                if k - j >= span and abs(p["left"] + p["right"] - left(j) - right(k)) / 2 <= CORE_OFF * size]
        if ways:
            most, first = max(ways)
            found[id(p)] = first, most
    return found


def rest_of_heading(line, spans, size):
    """{id(piece): (first column, number of columns)} for the pieces of a
    header line that go on with a heading over several columns: no wider
    than a space right of it and within its columns ("Intake (servings",
    a raised letter, "/week)"). spans: the same for all pieces so far."""
    found = {}
    line = sorted(line, key=lambda p: p["left"])
    for p, q in zip(line, line[1:]):
        col, span = found.get(id(p), spans[id(p)])
        if span > 1 and q["left"] - p["right"] <= WORD_SPACE * size and spans[id(q)][0] < col + span:
            found[id(q)] = col, span
    return found


def over_the_rest(line, below, cols, now, size):
    """{id(heading): (first column, number of columns)} for the headings
    of a line, when the next line of the header names only columns that
    neither this line nor the one after names ("Variable" and "p", set in
    the middle of the header, between "Age group" and "0-5 | 6-11 |
    12-17"). A heading of the upper line then stands over the columns of
    the lower one, up to these, when it is in their middle. below: the
    lines of the header under this one; now: {id(heading): (first column,
    number of columns)} so far."""
    if len(below) < 2:
        return {}

    def columns(row):
        return {k for p in row for k in range(_span(p, cols)[0], sum(_span(p, cols)))}
    named = columns(below[1])
    if columns(below[0]) & named:
        return {}
    _, left, right = _names(below[1:2], cols)
    found = {}
    for p in line:
        a = b = _span(p, cols)[0]
        if a == 1 or a not in named:        # the labels have a heading of their own
            continue
        while a - 1 in named and a > 2:
            a -= 1
        while b + 1 in named:
            b += 1
        if (b > a and sum(a <= now[id(q)][0] <= b for q in line) == 1
                and abs(p["left"] + p["right"] - left(a) - right(b)) / 2 <= max(size, 0.1 * (right(b) - left(a)))):
            found[id(p)] = a, b - a + 1
    return found


def over_table(line, below, left, right, rules, size, first=False, after=()):
    """Whether the one heading of a line stands over the whole table: in
    the middle between its edges left and right, or at the left edge in
    the first line of the table (first), with a rule over the table under
    it and other headings under the rule. A second line alone in the
    middle may lie between ("All patients" over "(N = 45)"). below: the
    next line of the header; after: the lines after that one; rules: (y,
    share of the table's width)."""
    if len(line) != 1 or not below:
        return False
    p, floor = line[0], max(q["top"] for q in below)


    def off(q):
        return abs(q["left"] + q["right"] - left - right) / 2
    if after and len(below) == 1 and max(off(p), off(below[0])) <= CORE * size and over_table(
            below, after[0], left, right, rules, size):
        return True
    return ((off(p) <= CORE * size or first and abs(p["left"] - left) <= CORE * size)
            and any(r[1] >= FULL_RULE and floor - OVERLAP * size <= r[0] <= p["bottom"] + OVERLAP * size
                    for r in rules))


def boxed_spans(line, cols, sides, size):
    """{id(heading): (first column, number of columns)} for the headings
    of a line in a box: the columns between the vertical lines left and
    right of it, wherever it stands in the box. A box over several columns
    has a line between two of them that starts lower down. sides: (x,
    bottom, top) of the vertical lines."""
    found = {}
    for p in line:
        y, middle = (p["bottom"] + p["top"]) / 2, (p["left"] + p["right"]) / 2
        beside = [x for x, low, high in sides if low <= y <= high]
        a = max((x for x in beside if x <= middle), default=None)
        b = min((x for x in beside if x > middle), default=None)
        if a is None or b is None or a > p["left"] + CORE * size or b < p["right"] - CORE * size:
            continue
        inside = [k for k, (left, right) in enumerate(cols, 1) if a < (left + right) / 2 < b]
        alone = all(q["left"] > b or q["right"] < a or _span(q, cols)[0] == _span(p, cols)[0] for q in line)
        if (alone and 1 < len(inside) < len(cols)
                and any(a + size < x < b - size and high <= y for x, _, high in sides)):
            found[id(p)] = inside[0], len(inside)
    return found


def names_in_body(split, r, cols, size):
    """The lines of the first row of the body, when it is next after header
    row r (from 1) and names columns that this row does not: two or more
    texts beside the row label, none of them a value ("N | M (SD) | N |
    M (SD)" under "Men | Women"). They stay in the body, but show which
    columns the headings share."""
    if r >= len(split) or split[r][0]:
        return []

    def columns(row):
        return {k for p in row for k in range(_span(p, cols)[0], sum(_span(p, cols)))}
    names = [p for p in split[r][1] if _span(p, cols)[0] > 1]
    if len(names) < 2 or not columns(names) - columns(split[r - 1][1]) or any(is_value(p["text"]) for p in names):
        return []
    return _lines(split[r][1], size)


def _heading_spans(split, r, cols, cores, drawn, size):
    """{id of a piece: (column, columns it spans)} for header row r (from 1)
    of split, line by line: a heading may stand over several columns."""
    row = split[r - 1][1]
    lines = _lines(row, size)
    # the header rows below: their pieces, and their lines
    lower = [q for head, below in split[r:] if head for q in below]
    heads = [line for head, below in split[r:] if head for line in _lines(below, size)]
    lower_lines = heads or names_in_body(split, r, cols, size)
    centred = {}
    for n, line in enumerate(lines):
        centred.update(centred_spans(line, lines[n + 1:] + lower_lines, cols, cores, size))
    spans = {id(p): _span(p, cols) for p in row}
    for n, line in enumerate(lines):
        later = [q for below in lines[n + 1:] for q in below] + lower
        below = lines[n + 1] if n + 1 < len(lines) else _lines(split[r][1], size)[0] if later else []
        for p in line:
            spans[id(p)] = _heading_span(p, line, below, later, spans[id(p)], centred, cols, drawn, size)
    for n, line in enumerate(lines):
        under_it = lines[n + 1:] + lower_lines
        spans.update(headings_on_rule(line, under_it, cols, spans, drawn.rules, size))
        spans.update(shared_spans(line, under_it, cols, spans, size))
        spans.update(over_the_rest(line, under_it, cols, spans, size))
        spans.update(rest_of_heading(line, spans, size))
        if over_table(line, under_it[:1] and under_it[0], drawn.left, drawn.right, drawn.share, size,
                      first=r == 1 and n == 0, after=under_it[1:]):
            spans[id(line[0])] = 1, len(cols)
        spans.update(boxed_spans(line, cols, drawn.sides, size))
        spans.update(widest_on_rule(line, under_it, cols, spans, drawn.rules, size))
    for line, below in reversed(list(zip(lines, lines[1:]))):
        spans.update(goes_on_below(line, below, spans, drawn.rules, size))
    spans.update(wrapped_headings(lines, heads, spans, cols, drawn.rules, size))
    return spans


def _rest_under(p, line, below, rules, size):
    """The heading of the line below that may be the rest of p: the only
    one under p, with only p over it, close to it and no rule between; or
    None."""
    def meet(a, b):
        return min(a["right"], b["right"]) > max(a["left"], b["left"])
    under = [q for q in below if meet(p, q)]
    if len(under) != 1 or sum(meet(o, under[0]) for o in line) != 1:
        return None
    q = under[0]
    ruled = any(q["bottom"] < r[0] < p["bottom"] and (len(r) < 4 or r[2] < p["right"] and p["left"] < r[3])
                for r in rules)
    return None if ruled or p["bottom"] - q["top"] > HEADING_GAP * size else q


def _one_middle(p, q, size):
    return abs(p["left"] + p["right"] - q["left"] - q["right"]) / 2 <= ONE_MIDDLE * size


def goes_on_below(line, below, spans, rules, size):
    """{id(heading): (first column, number of columns)} for the headings of a
    line that go on in the next one ("Label claim" over "(mg) per day",
    _rest_under), with the same middle. They stand over
    the columns of their last line. spans: the same for all pieces so far."""
    rest = {id(p): _rest_under(p, line, below, rules, size) for p in line}
    return {id(p): spans[id(rest[id(p)])] for p in line if rest[id(p)] and _one_middle(p, rest[id(p)], size)}


def wrapped_headings(lines, lower, spans, cols, rules, size):
    """{id(heading): (first column, number of columns)} for the headings of
    these lines that go on in the next one (_rest_under) with a bracket or a
    small letter, from the same left edge or around the same middle: the
    columns under the text of both. Else the first line stands over all
    columns up to the next "(95% CI)" in "Crude OR | Adjusted OR" over
    "(95% CI) | P | (95% CI) | P". Not when they name a group: a heading
    further down, over another of its columns, has no other one over it.
    lower: the lines of the header rows below."""
    def meet(p, q):
        return min(p["right"], q["right"]) > max(p["left"], q["left"])
    every, found, whole = lines + lower, {}, {}     # whole: the pieces of a heading from this one down
    for n, line in reversed(list(enumerate(lines))):
        for p in line if n + 1 < len(every) else ():
            q = _rest_under(p, line, every[n + 1], rules, size)
            if (not q or not HEADING_GOES_ON.match(q["text"].strip())
                    or abs(p["left"] - q["left"]) > ONE_MIDDLE * size and not _one_middle(p, q, size)):
                continue
            first, width = spans[id(p)]
            if any(first <= _span(o, cols)[0] < first + width and _span(o, cols)[0] != _span(q, cols)[0]
                   and not any(meet(h, o) for above in every[:m] for h in above if h is not p and h is not q)
                   for m in range(n + 2, len(every)) for o in every[m]):
                continue
            own = whole[id(p)] = [p] + whole.get(id(q), [q])
            over = _span(dict(left=min(o["left"] for o in own), right=max(o["right"] for o in own)), cols)
            found.update((id(o), over) for o in own)
    return {k: v for k, v in found.items() if k in spans}


def _heading_span(p, line, below, later, own, centred, cols, drawn, size):
    """(column, columns it spans) of piece p of a header line: by the short
    rule under it, by the headings repeated under it, by its place in the
    middle of several columns (centred), or its own."""
    wide = (ruled_span(p, line, below, cols, drawn.spanning, size)
            or ruled_span(p, line, _under_rule(p, later, drawn.spanning, size), cols, drawn.spanning, size))
    if wide and wide[0] <= own[0] and wide[1] > own[1]:
        return wide
    ruled = any(share >= RULED_SHARE and _between(y, line, below, size) for y, share in drawn.share)
    wide = (repeated_span(p, line, below, cols, size, ruled)
            or repeated_span(p, line, later, cols, size))
    if wide and wide[1] > own[1] and not beside(p, line + below + later, wide, cols, size):
        return wide
    return centred.get(id(p), own)


def beside(p, others, wide, cols, size):
    """Whether a heading of one of the columns wide stands beside p, not
    under it: "95% CI", halfway between the lines "Low" and "dose"."""
    return any(wide[0] <= _span(q, cols)[0] < wide[0] + wide[1] and q is not p
               and q["top"] > p["bottom"] + CLOSE * size for q in others)
