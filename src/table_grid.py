"""Rebuild the rows and columns of a PDF table from the positions of its
pieces of text.

pdfium gives a table's text in its own order (often cell by cell, down
each column of a row), so the grid is rebuilt from positions only:

- Pieces: the blocks of words of each table line (pdf_layout
  Line.fragments), each with its box.
- Notes: lines at the end of the table that run across the columns
  ("Abbreviations: ...", footnotes) are notes, not rows; a short last
  line that starts where the note line above it starts ends that note.
- Columns: the x positions that (almost) no piece covers are the gaps
  between columns ("rivers" of white space), found without the lines
  of one wide piece (SPAN_SHARE: group rows, headings over several
  columns); a piece belongs to the columns it overlaps. A piece that runs over several columns (a
  heading over two columns, a group row) spans them.
- Rows: the vertical extents of all pieces are joined where they
  overlap. A gap between them is a row break when gaps are of two
  kinds (small ones between the lines of a cell, larger ones between
  rows), or when a horizontal rule lies in it. When all gaps are alike,
  each line is a row (tables of short cells).
  A row whose columns all have the same lines, or whose lines nearly
  all have a piece in the first column and in another column, is split
  into one row per line (short rows that are not spaced apart). Else a
  row with several lines of values (numbers in two or more columns) is
  split at these lines (value_rows).
- Header: the rows above the first rule inside the table that runs
  across most of it (with pieces in two or more columns above it: a
  title line alone does not count; and with no more lines above it than
  below it: the rule under the table is not the header's); without
  such a rule, the leading
  rows that are all bold (pieces with bold=True, a body row after
  them: bold_header; one bold row of two lines stays one header row);
  else the first row.

Each cell: row and column (from 1), column and row span, role (header,
body, note), its text, the column heading (header cells over the
column, top to bottom, joined with " / ") and the row label (the text
in the first column of the row). A row with two or more cells but none
in the first column takes the label of the row above it, unless that
row has nothing but a label (a group row).

Standard library only.
"""
import re

NOTE_SHARE = 0.6     # a last line this wide (share of the table width) over 2+ columns is a note
RIVER_SHARE = 0.02   # x positions covered by at most this share of the pieces can be a gap
RIVER_WIDTH = 0.5    # a gap between columns is at least this many text heights wide
ROW_GAP = 2.0        # a row break is at least this many times the usual gap between lines
SAME_LINE = 0.35     # baselines within this many heights are one line
OVERLAP = 0.3        # pieces overlapping by more than this many heights are one band
FULL_RULE = 0.7      # a rule over this share of the table's width can end the header
SPAN_SHARE = 0.4     # a line of one piece this wide (share of the table width) does not set columns
HEADER_LINES = 3     # a header of more lines than this has at least as many lines below it
INDENT = 0.3         # first-column pieces this many heights apart are indented differently
WIDER = 0.2          # a gap this many heights wider than another is wider
# A cell with a value: no letters but a digit, or a mark for none
VALUE = re.compile(r"[^\W\d_]*[^A-Za-z]*\d[^A-Za-z]*|ref\.?|reference|ns|n/?a|nr|[-\u2013\u2014]", re.I)
# A cell that goes on in the next line ("28.8 (24.8 to", "12 \u00b1")
GOES_ON = re.compile(r"(?:[\u00b1/,\u2013\ufffe]|\bto)$")
DENSE_SHARE = 0.7    # share of a row's lines with a first-column piece and another piece


def _size(pieces):
    sizes = sorted(p["top"] - p["bottom"] for p in pieces)
    return max(sizes[len(sizes) // 2], 1.0) if sizes else 1.0


def _join(texts):
    """Join the lines of a cell; a line-end hyphen mark (U+FFFE) joins
    without a space (pdf_text resolves it later)."""
    out = ""
    for t in texts:
        out += t if (not out or out.endswith("\ufffe")) else " " + t
    return out


def _lines(pieces, size):
    """Group pieces into lines by baseline (bottom), top to bottom."""
    lines = []
    for p in sorted(pieces, key=lambda p: -p["bottom"]):
        if lines and abs(lines[-1][0]["bottom"] - p["bottom"]) <= SAME_LINE * size:
            lines[-1].append(p)
        else:
            lines.append([p])
    return lines


def columns(pieces, size):
    """Column ranges [(left, right), ...] from the gaps that (almost) no
    piece covers. The cover is counted along x from the pieces' exact
    edges (no rounding to whole points, which narrowed close gaps)."""
    if not pieces:
        return []
    left = min(p["left"] for p in pieces)
    right = max(p["right"] for p in pieces)
    # at an edge where one piece ends and another begins, the end first
    events = sorted([(p["left"], 1) for p in pieces] + [(p["right"], -1) for p in pieces],
                    key=lambda e: (e[0], e[1]))
    # one piece may cross a gap (a heading over two columns)
    allowed = max(1, int(RIVER_SHARE * len(pieces)))
    cols, start, cover, low = [], left, 0, None
    for x, step in events:
        before, cover = cover, cover + step
        if before > allowed >= cover:
            low = x  # a gap starts
        elif before <= allowed < cover and low is not None:
            if x - low >= RIVER_WIDTH * size and low > start and x < right:
                cols.append((start, low))
                start = x
            low = None
    cols.append((start, right))
    return cols


def _span(piece, cols):
    """(first column, number of columns) a piece overlaps, from 1."""
    hit = [k for k, (a, b) in enumerate(cols, 1)
           if min(b, piece["right"]) - max(a, piece["left"]) > 0]
    if not hit:  # in a gap: the nearest column by centre
        centre = (piece["left"] + piece["right"]) / 2
        k = min(range(len(cols)), key=lambda k: min(abs(cols[k][0] - centre),
                                                     abs(cols[k][1] - centre)))
        return k + 1, 1
    return hit[0], hit[-1] - hit[0] + 1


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
    # does not end the header)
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
        if len({_span(p, cols)[0] for p in above}) >= min(2, len(cols)):
            first_rule = bands[k][1]
            break
    return rows, first_rule


def is_value(text):
    """Whether a piece is a value: numbers and signs, with one word
    before the number ("Week 12") or a few letters ("12 kg"), or a mark
    such as "ref" or a dash."""
    text = text.strip()
    if VALUE.fullmatch(text):
        return True
    letters = sum(c.isalpha() for c in text)
    digits = sum(c.isdigit() for c in text)
    return digits > 0 and letters <= (letters + digits) / 3


def value_rows(lines, cols, size):
    """Lines not spaced apart, cut into rows at the lines of values: a
    line with values in two or more columns after the first (and at least
    half as many as the line with the most, and half of its pieces)
    starts a row. Not a line that goes on cells of the line above (an
    open bracket, "\u00b1" or "to" at their end), nor one without a label
    whose values are all in brackets (an interval under its estimate).
    The other lines belong to the row above, but a line with a label
    only may be a group row, or start the label of the row below
    (_starts_row). None if fewer than two lines start a row, or fewer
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
    starts = [f["own"] and f["values"] >= max(2, 0.5 * most) and f["values"] >= 0.5 * f["rest"]
              for f in found]
    # rows with a label and other cells, but not of values: not a table of values
    others = sum(bool(f["label"]) and f["rest"] > 0 and not s for f, s in zip(found, starts))
    if sum(starts) < max(2, others):
        return None
    rows = []
    for k, f in enumerate(found):
        if not rows or starts[k] or (f["label"] and not f["rest"] and _starts_row(found, k, size)):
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
    if len(cols) >= 3:
        rows = value_rows(lines, cols, size)
        if rows:
            return rows
    # two or more separate blocks of the first column (a label, lines
    # without one, another label): a new row starts at each block
    starts = [k for k, f in enumerate(first) if 1 in f and (k == 0 or 1 not in first[k - 1])]
    if len(starts) >= 2:
        cuts = [0] + starts[1:] + [len(lines)]
        return [[p for line in lines[a:b] for p in line] for a, b in zip(cuts, cuts[1:])]
    return [row]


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


def build(pieces, rules=(), under=()):
    """Cells of a table. pieces: dicts with text, left, bottom, right, top
    (PDF points, y upwards); rules: horizontal rules over the table, as
    y positions, (y, share of the table's width they cover) or (y, share,
    left, right): with the ends, a heading takes the columns of the short
    rule under it (ruled_span). Returns a list of cell dicts (see the module docstring)."""
    pieces = [p for p in pieces if p["text"].strip()]
    if not pieces:
        return []
    size = _size(pieces)
    table_left = min(p["left"] for p in pieces)
    table_right = max(p["right"] for p in pieces)
    width = max(table_right - table_left, 1.0)
    # notes: last lines that run over most of the table
    lines = _lines(pieces, size)
    notes = []
    body_pieces = list(pieces)
    narrow = [p for p in pieces if p["right"] - p["left"] < NOTE_SHARE * width]
    first_cols = columns(narrow or pieces, size)
    def note_line(line):
        return (len(line) == 1 and line[0]["right"] - line[0]["left"] >= NOTE_SHARE * width
                and _span(line[0], first_cols)[1] >= 2)
    # a short last line of one piece that starts at the left of the line
    # of a note above it ends that note ("deviation.")
    if (len(lines) > 2 and len(lines[-1]) == 1 and not note_line(lines[-1])
            and note_line(lines[-2])
            and abs(lines[-1][0]["left"] - lines[-2][0]["left"]) <= size):
        notes.insert(0, lines[-1][0])
        body_pieces.remove(lines[-1][0])
        lines.pop()
    while lines and len(lines) > 1:
        last = lines[-1]
        if note_line(last):
            notes.insert(0, last[0])
            body_pieces.remove(last[0])
            lines.pop()
        else:
            break
    # columns from the pieces without the lines of one wide piece (a group
    # row or a heading over several columns closes the gap between two
    # columns when there are a few of them)
    narrow_lines = [p for line in _lines(body_pieces, size)
                    if not (len(line) == 1 and line[0]["right"] - line[0]["left"] >= SPAN_SHARE * width)
                    for p in line]
    cols = columns(narrow_lines or body_pieces, size) or [(table_left, table_right)]
    rules = [r if isinstance(r, tuple) else (r, 1.0) for r in rules]
    spanning = [(r[0], r[2], r[3]) for r in rules if len(r) > 2 and len(cols) > 2
                and r[2] >= cols[0][1] - 1 and r[3] - r[2] > 0]
    rules = [r for r in rules if r[1] > 0]
    # a rule over all columns but the first is under a heading over them,
    # not under the header, when a full rule lies one or two lines below
    full = [r[0] for r in rules if r[1] >= FULL_RULE and (len(r) < 3 or r[2] < cols[0][1] - 1)]
    lines_at = [line[0]["bottom"] for line in _lines(body_pieces, size)]
    rules = [(r[0], 0.0) if len(r) > 2 and r[1] >= FULL_RULE and len(cols) > 2
             and r[2] >= cols[0][1] - 1
             and any(f < r[0] and 1 <= sum(f < y < r[0] for y in lines_at) <= 2 for f in full)
             else r for r in rules]
    rules = [r[:2] for r in rules]
    rows, first_rule = _row_groups(body_pieces, size, sorted(rules), cols)
    if first_rule is None:
        first_rule = bold_header(rows, cols)
    parts = []
    for row in rows:
        if first_rule is not None and min(p["bottom"] for p in row) >= first_rule - 1:
            parts.append(row)  # above the first rule: the header, kept whole
        else:
            parts += _split_aligned(row, cols, size)
    if first_rule is not None:
        split = [(min(p["bottom"] for p in row) >= first_rule - 1, row) for row in parts]
    else:
        split = [(n == 0, row) for n, row in enumerate(parts)]
    if len(split) < 2:
        split = [(False, part) for _, part in split]  # one row: no header
    cells = []
    for r, (is_header, row) in enumerate(split, 1):
        by_cell = {}
        head_lines = _lines(row, size) if is_header and spanning else []
        for p in row:
            col, span = _span(p, cols)
            for n, line in enumerate(head_lines):
                if any(q is p for q in line):
                    below = head_lines[n + 1] if n + 1 < len(head_lines) else (
                        _lines(split[r][1], size)[0] if r < len(split) and split[r][0] else [])
                    wide = ruled_span(p, line, below, cols, spanning, size)
                    if wide and wide[0] <= col and wide[1] > span:
                        col, span = wide
            by_cell.setdefault((col, span), []).append(p)
        for (col, span), ps in sorted(by_cell.items()):
            # lines top to bottom, each left to right (a capital or a
            # superscript raises a piece's top a little)
            ps = [p for line in _lines(ps, size) for p in sorted(line, key=lambda p: p["left"])]
            cells.append(dict(row=r, col=col, col_span=span, row_span=1,
                              role="header" if is_header else "body",
                              text=_join(p["text"] for p in ps)))
    last_row = len(split)
    notes += [dict(text=t) for t in under]
    for k, p in enumerate(notes, 1):
        cells.append(dict(row=last_row + k, col=1, col_span=len(cols), row_span=1,
                          role="note", text=p["text"]))
    return label_cells(cells)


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
    labels = {}
    for c in cells:
        if c["role"] == "body" and c["col"] == 1:
            for r in range(c["row"], c["row"] + c["row_span"]):
                labels[r] = c["text"]
    # a row with cells but none in the first column belongs to the label
    # above it (its first cell stands for several rows), unless that is
    # a group row (a label alone)
    filled = {}
    for c in cells:
        if c["role"] == "body" and c["text"]:
            filled.setdefault(c["row"], set()).add(c["col"])
    last = ""
    for r in sorted(filled):
        if labels.get(r):
            last = labels[r] if len(filled[r]) > 1 else ""
        elif last and len(filled[r]) >= 2:
            labels[r] = last
    for c in cells:
        c["header"] = "" if c["role"] == "note" else " / ".join(headings.get(c["col"], []))
        c["row_label"] = labels.get(c["row"], "") if c["role"] == "body" else ""
    return cells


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


def cell_units(cells):
    """The texts a profile with `table_text: cells` matches in a table
    (decision by the user, December 2026), so that an item and its value
    are seen together even when they sit in different cells: each header
    row as one text (cells joined with " | "); each body cell as "row
    label | column heading: text" (parts left out when empty); a
    first-column cell only when the rest of its row is empty (a group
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
