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
  columns). Gaps that only lines of one piece cross (group headings)
  count too, when enough lines have pieces on both sides (open_columns),
  and a column that still holds two or more is cut (split_columns); a
  piece belongs to the columns it overlaps. A piece that runs over several columns (a
  heading over two columns, a group row) spans them. A long text can lie
  over two columns whose values leave a gap (value_columns). Last, the
  fullest lines of the whole table show how many columns it has
  (whole_lines). Columns set close to each other are found when the pieces
  are cut at their wide spaces (cut_at_wide_spaces), and columns whose gap
  a heading closes in the rows below the header, with the lowest line of
  headings (columns_of_body).
  Vertical lines drawn between the columns show them (boxed_columns), and
  the columns over which a heading stands (boxed_spans).
- Rows: the vertical extents of all pieces are joined where they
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
- Header: the rows above the first rule inside the table that runs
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

Each cell: row and column (from 1), column and row span, role (header,
body, note), its text, the column heading (header cells over the
column, top to bottom, joined with " / ") and the row label (the text
in the first column of the row). A row with two or more cells but none
in the first column takes the label of the row above it, unless that
row has nothing but a label (a group row).

table_doubts names the signs in a finished table that its grid is wrong.

Standard library only.
"""
import re
from collections import Counter

NOTE_SHARE = 0.6     # a last line this wide (share of the table width) over 2+ columns is a note
BOXED = 0.6          # a vertical line over this share of the table's height stands between two columns
SAME_SIDE = 2.0      # points: vertical lines this near to each other are one
RIVER_SHARE = 0.02   # x positions covered by at most this share of the pieces can be a gap
RIVER_WIDTH = 0.5    # a gap between columns is at least this many text heights wide
WIDE_SPACE = 0.35    # a space this many text heights wide inside a piece may lie between two cells
WIDER_SPACE = 1.5    # ... if it is this many times the table's usual space between words
WORD_SPACE = 0.3     # ... which is at most this many text heights
NARROW_RIVER = 0.4   # ... and a gap between columns this many text heights wide is one then
VALUE_GAP = 0.2      # ... or this many between two numbers side by side (beside_values)
VALUE_LINES = 4      # in at least this many lines
TWO_CELLS = 0.15     # ... if this share of the lines at it, and at least three, have a piece on both sides
OPEN_CELL = re.compile(r"[(\[=<>\u00b1,/\u2264\u2265\u2013\u00d7]$")      # the end of a text that goes on
REST_OF_CELL = re.compile(r"[\])(\[=<>\u00b1,;/\u00d7%]|\W*$")     # the start of the rest of one
HALF_LINE = 0.6      # lines this near (in text heights) are the lines of cells centred beside each other
ROW_GAP = 2.0        # a row break is at least this many times the usual gap between lines
SAME_LINE = 0.35     # baselines within this many heights are one line
OVERLAP = 0.3        # pieces overlapping by more than this many heights are one band
RULED_SHARE = 0.6    # a rule over this share of the table's width lies between two lines of headings
FULL_RULE = 0.7      # a rule over this share of the table's width can end the header
SPAN_SHARE = 0.4     # a line of one piece this wide (share of the table width) does not set columns
HEADER_STEP = 2      # lines of headings between two rules of the header
HEADER_LINES = 3     # a header of more lines than this has at least as many lines below it
CENTRED = 0.15       # a heading this near (share of the width) to the middle of its columns is centred
BAND_SHARE = 0.7     # a coloured band over this share of the table's width lies behind its rows
RULED_ROWS = 4       # a table with more rules or band edges than this may have one for each row
RULED_MULTI = 0.1    # ... unless more than this share of the spaces between them hold several rows
SAME_PITCH = 0.95    # ... or their lines are as far apart as lines on both sides of a rule
PART_RULE = 0.3      # a rule over this share of the table's width can lie between two rows
RAISED_LETTERS = 3   # a raised or lowered sign has at most this many letters
INDENT = 0.3         # first-column pieces this many heights apart are indented differently
WIDER = 0.2          # a gap this many heights wider than another is wider
# A cell with a value: no letters but a digit, or a mark for none
VALUE = re.compile(r"[^\W\d_]*[^A-Za-z]*\d[^A-Za-z]*|ref\.?|reference|ns|n/?a|nr|[-\u2013\u2014]", re.I)
# A cell that goes on in the next line ("28.8 (24.8 to", "12 \u00b1")
GOES_ON = re.compile(r"(?:[\u00b1/,\u2013\ufffe]|\bto)$")
DENSE_SHARE = 0.7    # share of a row's lines with a first-column piece and another piece
FULL_LINES = 0.05    # share of a table's lines that show how many columns it has
CORE = 0.5           # pieces within this many heights share a left end, right end or middle
ONE_COLUMN = 0.9     # share of a column's lines that are values: it tells the rows alone
WITH_ANOTHER = 0.7   # ... together with another one
WITH_VALUE = 0.7     # share of a table's lines with a value of such a column
ONE_PITCH = 0.8      # share of the distances between lines that fit one distance
FEW_LINES = 3        # a table of at most this many lines
HEADER_ROWS = 5      # rows are added to a header up to this many
TWO_COLUMNS = 0.8    # share of a column's lines of two pieces with the same gap between them
TWO_LINES = 0.4      # ... and share of all its lines
BOTH_SIDES = 0.1     # share of a column's lines with a piece on each side of a gap that divides it
NEXT_LINE = 2.2      # a label goes on in a line at most this many heights below
PITCH = 0.03         # line distances that differ by at most this many heights are the same
CELL_PITCH = 1.6     # the lines of one cell are at most this many heights apart
PITCH_STEP = 0.05    # rows are at least this many heights further apart than the lines of a cell
CLOSER = 0.95        # lines this much nearer than the rows (share of their distance) are one label
# The rest of a caption: "(continued)", in English and German
CONTINUED = re.compile(r"\W*(continued|cont\.|fortsetzung)\W*", re.I)
# The number of a table on a line of its caption
TABLE_NUMBER = re.compile(r"(table\s+)?\d+\.?", re.I)
# The number of a row or of a list's point in the first column: a row of data
ROW_NUMBER = re.compile(r"\(?([ivx]+|\d+|[a-z])[.)]|\d+")
# A heading over the two limits of an interval
INTERVAL = re.compile(r"\bCIs?\b|\bconfidence interval", re.I)
# A value with more behind it ("5 (3-6) cm", "1 (ref)", "n=15/45"), or yes/no
# (not the heading "Yes (n (%))")
VALUE_START = re.compile(r"\W?\d[\d.,]*%?\s*\(|(yes|no)\b(?!\.|\s*\(?(?:n|no\.?)\s*=|\s*\(n\b)|n\s*=\s*\d+/", re.I)
# a value that goes on with the one above it: "(0.89-1.10)", "\u00b1 0.17", "2.4)"
GOES_ON_START = re.compile(r"[(\[\u00b1]|[\u2212-]?\s?\d[\d.,]*\s*[)\]]")
# ... and a value that is not at its end: "82.30 \u00b1", "1.24 (1.13,"
OPEN_VALUE = re.compile(r"\S\s*[\u00b1(\[,\u2013-]$")
PLUS_MINUS = re.compile(r"\u00b1$|^\W?\s?[\d.]+$")
# A label that goes on in the next line
OPEN_LABEL = re.compile(r"(?:[,/&\ufffe(\u2013-]|(?<!\d)\+|\b(?:of|the|and|by|for|in|to|with|or|on|at|from|"
                        r"per|than|during|after|before|between|as|via|vs\.?))$", re.I)
# ... in small letters; not a footnote ("a Studies are ...")
NEXT_WORDS = re.compile(r"(?![a-z] [A-Z])[a-z]+(?![A-Za-z\d])")
# A word with a capital, not an abbreviation: a new label
CAPITAL = re.compile(r"[A-Z](?![A-Z])")
FEW_COLUMNS = 4      # columns of a table whose rows may hold several full lines of text
LABEL_ROOM = 0.5     # letter heights that are left beside a word that had room on a line
# A row of its own in small letters under a group row
SMALL_ROW = re.compile(r"\W*(n|%|mean|median|sd|yes|no|male|female|ref)\b", re.I)


# a word in a text with a number ("Dose 3", "Qa4")
NAME_WORD = re.compile(r"[A-Za-z]{2}")
LETTER_FIRST = re.compile(r"\W*[^\W\d_]")
# a class of values, which can be a heading: "10-19"
CLASS = re.compile(r"\d[\d.]*\s?[-\u2013]\s?\d[\d.]*")
# the size of a group: "(n = 45)"
ONLY_N = re.compile(r"\W*n\s*=\s*[\d,. ]+\W*", re.I)
# a text that starts with a number: "0 (Referent)"
VALUE_FIRST = re.compile(r"\W?\s?\d")
# Numbers whose form says where a cell ends. A number with its interval,
# share or deviation is whole ("0.41** [0.22, 0.60]", "12 (24.5)",
# "48.2 \u00b1 11.5"): a number after it is the next cell, and so is a
# decimal after a decimal ("3.46 0.52"). An open one goes on in the next
# line ("61.50 (52.10," / "70.90)").
_NUMBER = r"[<>\u2264\u2265=]?\s?[-\u2013\u2212+]?\s?(?:\d+(?:,\d{3})*(?:[.\u00b7]\d+)?|[.\u00b7]\d+)\s?%?"
_DECIMAL = r"[<>\u2264\u2265]?[-\u2013\u2212+]?\d*[.\u00b7]\d+"
_MARKS = r"\s?[*\u2020\u2021\u00a7#a-e]{0,4}"
_TO = r"\s?(?:[,;:\u2013\u2212~-]|to)\s?"
_IN_BRACKETS = rf"[(\[]\s?(?:95\s?%\s?CI[:,]?\s?)?(?:{_NUMBER}{_TO})?(?:\u00b1\s?)?{_NUMBER}\s?[)\]]"
WHOLE_VALUE = re.compile(rf"(?:^|\s){_NUMBER}{_MARKS}\s?(?:\u00b1\s?{_NUMBER}(?:\s?{_IN_BRACKETS})?|{_IN_BRACKETS}){_MARKS}$")
NEXT_NUMBER = re.compile(r"[<>\u2264\u2265=]?\s?[-\u2212+]?\s?[.\u00b7]?\d")
DECIMAL_LAST = re.compile(rf"(?:^|\s){_DECIMAL}{_MARKS}$")
DECIMAL_FIRST = re.compile(rf"(?!\u2013){_DECIMAL}{_MARKS}(?:\s|$)")
OPEN_NUMBER = re.compile(rf"(?:^|\s){_NUMBER}{_MARKS}\s?(?:\u00b1|[(\[]\s?(?:95\s?%\s?CI[:,]?\s?)?(?:{_NUMBER}(?:{_TO})?)?)$")
REST_OF_NUMBER = re.compile(rf"(?:[-\u2013]\s?)?(?:{_NUMBER}{_TO})?{_NUMBER}\s?[)\]]{_MARKS}")
ONE_NUMBER = re.compile(_NUMBER + _MARKS)
# a bullet, or the number of a list: "4.", "(ii)", "b)"
LIST_MARK = re.compile(r"\W*|\(?(?:\d{1,2}|[a-z]|[ivx]+)[.)]")
PART_OF_VALUE = re.compile(r"[(%.]")     # in a value, not in a year or a class ("2019")
# the rest of a heading in the next line: "(n = 45)", "ratio", not "p"
HEADING_GOES_ON = re.compile(r"[(\[]|[Nn]\s*=|(?!p\b)[a-z]{2,}")
HEADING_GAP = 0.8    # ... at most this many heights below it
# a row label that is a bracket only: "(IQR)" under "Age (years)" goes on with it,
# and so does the number of a reference, "[12]" under "Smith et al."
CITED = r"\[[\d,; \u2013-]+\]\W?"
BRACKET_LABEL = re.compile(r"\([^()]*\)?\W?|" + CITED)


CORE_OFF = 0.6       # a heading at most this many heights off the middle of several columns stands over them
HOLE = 0.8           # an empty stretch of a column this many heights high lies between two rows
NAMED = 0.8          # share of the names in a later column that have values beside them, if each is a row
EVEN = 2             # this many cells of two (four) lines around a line of one show that cells are centred
SHARE_OFF = 0.2      # headings that share out the columns under them stand this near (share of the width) to the middle
LEFT_OFF = 1.5       # ... or this near (in heights) to the left edge of the first of them
OFF_LINE = 0.25      # the rest of a cell this many heights off the line of its row belongs to the row above
LEFT_OVER = 0.1      # share of the lines that may not fit cells set in the middle of their rows
LEFT_LABELS = 0.3    # share of the rows that may not fit labels set in the middle of several rows
GROUP_ROWS = 0.3     # share of the rows without a cell in a column whose cells stand for several rows
WRAP_GAP = 0.8       # a cell goes on in a line at most this many heights below
CELL_GAP = 1.0       # a space this many heights wide inside a cell: two columns read as one?
LABEL_LINES = 6      # a row label of this many lines: several rows read as one?
DOUBT_CELLS = 0.02   # ... in at least this share of the table's body cells
DOUBT_COLUMNS = 4    # a table of this many columns has headings over half of them
DOUBT_ROWS = 0.5     # share of the rows with one cell, or in the header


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


def join_raised(pieces, size):
    """The pieces, with a raised or lowered sign joined to the word it
    touches ("R" and a "2" on a baseline of its own: "R2"); else it would
    be read as a line of its own, before the word."""
    out, joined = [dict(p) for p in pieces], set()
    for p in out:
        if len(p["text"].strip()) > RAISED_LETTERS:
            continue
        for q in out:
            if (id(q) not in joined and q is not p and -INDENT * size <= p["left"] - q["right"] <= 0.15 * size
                    and q["left"] < p["left"] and q["bottom"] < p["top"] and p["bottom"] < q["top"]
                    and p["left"] + p["right"] >= 2 * q["right"]
                    and 0.2 * size <= abs(p["bottom"] - q["bottom"]) <= 0.7 * size):
                q["text"] = q["text"].rstrip() + p["text"].strip()
                q["right"] = max(q["right"], p["right"])
                joined.add(id(p))
                break
    return [p for p in out if id(p) not in joined]


def columns(pieces, size, few=False, river=RIVER_WIDTH):
    """Column ranges [(left, right), ...] from the gaps that (almost) no
    piece covers. The cover is counted along x from the pieces' exact
    edges (no rounding to whole points, which narrowed close gaps). A gap
    that no piece at all covers also ends a column with a few pieces only
    (no more than may cross a gap): two of them, or one in a table of a
    few lines (few)."""
    if not pieces:
        return []
    left = min(p["left"] for p in pieces)
    right = max(p["right"] for p in pieces)
    # at an edge where one piece ends and another begins, the end first
    events = sorted([(p["left"], 1) for p in pieces] + [(p["right"], -1) for p in pieces],
                    key=lambda e: (e[0], e[1]))
    # one piece may cross a gap (a heading over two columns)
    allowed = max(1, int(RIVER_SHARE * len(pieces)))
    cols, start, cover, low, empty = [], left, 0, None, None
    for x, step in events:
        before, cover = cover, cover + step
        if not before and low is None and empty is not None and x - empty >= river * size:
            own = sum(p["left"] >= start and p["right"] <= empty for p in pieces)
            if own > 1 or (own and few):
                cols.append((start, empty))
                start = x
        if not cover:
            empty = x
        if before > allowed >= cover:
            low = x  # a gap starts
        elif before <= allowed < cover and low is not None:
            if x - low >= river * size and low > start and x < right:
                cols.append((start, low))
                start = x
            low = None
    cols.append((start, right))
    return cols


def _span(piece, cols):
    """(first column, number of columns) a piece overlaps, from 1."""
    left, right = piece["left"], piece["right"]
    first = last = 0
    for k, (a, b) in enumerate(cols, 1):
        if a < right and left < b and a < b and left < right:
            last = k
            first = first or k
    if not first:  # in a gap: the nearest column by centre
        centre = (left + right) / 2
        k = min(range(len(cols)), key=lambda k: min(abs(cols[k][0] - centre),
                                                     abs(cols[k][1] - centre)))
        return k + 1, 1
    return first, last - first + 1


def open_columns(cols, lines, size, river=RIVER_WIDTH):
    """Columns divided at the gaps that only lines of one piece cross (a
    group heading, a heading over some columns, a note between the rows):
    the gaps are looked for again without these lines. A gap counts when
    BOTH_SIDES of the lines in the column, and at least two, have a piece
    on each side of it: a chance gap in running text has not. A bullet or
    the number of a list ("4.") is no piece of its own on the left."""
    several = [line for line in lines if len(line) > 1]
    if len(several) < 3:
        return cols
    found = columns([p for line in several for p in line], size, river=river)
    out = []
    for left, right in cols:
        held = [[p for p in line if p["left"] < right and p["right"] > left] for line in lines]
        held = [ps for ps in held if ps]
        for (_, a), (b, _) in zip(found, found[1:]):
            if not left < a < b < right:
                continue
            both = sum(any(left <= p["left"] and p["right"] <= a and not LIST_MARK.fullmatch(p["text"].strip())
                           for p in ps) and any(p["left"] >= b for p in ps) for ps in held)
            if both >= max(2, BOTH_SIDES * len(held)):
                out.append((left, a))
                left = b
        out.append((left, right))
    return out


def split_columns(cols, lines, size, river=RIVER_WIDTH):
    """Columns that hold two: a few long labels close the gap between the
    labels and the first values. Where the lines with two pieces in one
    column have the same gap between them (TWO_COLUMNS), and values after
    it, the column ends there. Not where the second piece is the rest of
    a value ("61 | (52-68)")."""
    out = []
    held = [[] for _ in cols]       # for each column: the pieces in it alone, line by line
    for line in lines:
        own = {}
        for p in sorted(line, key=lambda p: p["left"]):
            c, n = _span(p, cols)
            if n == 1:
                own.setdefault(c, []).append(p)
        for c, ps in own.items():
            held[c - 1].append(ps)
    for (left, right), found in zip(cols, held):
        two = [ps for ps in found if len(ps) >= 2]
        gaps = [(a["right"], b["left"]) for ps in two for a, b in zip(ps, ps[1:])
                if b["left"] - a["right"] >= river * size]
        fewest = max(3, TWO_COLUMNS * len(two), TWO_LINES * len(found))
        best = None
        for x in sorted({b for _, b in gaps}):
            ends = [a for a, b in gaps if a < x <= b]
            if len(ends) < fewest or x - max(ends) < river * size:
                continue
            after = [p["text"].strip() for ps in two for p in ps if x <= p["left"] < x + 6 * size]
            if (sum(is_value(text) or bool(VALUE_FIRST.match(text)) for text in after) >= 0.6 * len(ends)
                    and sum(text[:1] in "([\u00b1" for text in after) <= 0.5 * len(ends)
                    and (best is None or len(ends) > best[0])):
                best = (len(ends), max(ends), x)
        out += [(left, best[1]), (best[2], right)] if best else [(left, right)]
    return out


def value_columns(cols, lines, size, river=RIVER_WIDTH):
    """Columns divided where the values alone leave a gap: a long label or
    a group heading that lies over two columns closes it for the other
    rules. A gap counts when at least three lines, and 30% of those with
    a value in the column, have values on both sides, and no more pieces
    lie over it. Not when most values after it start with a bracket (the
    rest of a value: "149 | (63.1)")."""
    values = [[p for p in line if is_value(p["text"].strip())
               or (VALUE_FIRST.match(p["text"].strip()) and len(p["text"]) <= 30)] for line in lines]
    out = []
    for left, right in cols:
        own = [[p for p in ps if p["left"] < right and p["right"] > left] for ps in values]
        own = [ps for ps in own if ps]
        found = columns([p for ps in own for p in ps], size, river=river)
        for (_, a), (b, _) in zip(found, found[1:]):
            if not left < a < b < right:
                continue
            both = sum(any(left <= p["left"] and p["right"] <= a for p in ps)
                       and any(p["left"] >= b for p in ps) for ps in own)
            over = sum(left <= p["left"] < a and b < p["right"] <= right + 1
                       for line in lines for p in line)
            after = [p["text"].strip() for ps in own for p in ps if p["left"] >= b]
            if (both >= max(3, 0.3 * len(own), over)
                    and sum(text[:1] in "([\u00b1" for text in after) <= 0.5 * len(after)):
                out.append((left, a))
                left = b
        out.append((left, right))
    return out


def beside_values(cols, lines, size, river=VALUE_GAP):
    """Columns divided between two numbers that stand side by side: these
    are never one cell, unless the second one is the rest of the first
    (it starts with a bracket or "\u00b1", or the first is open). VALUE_LINES
    lines or more must have the same gap between them, and no line with
    several pieces in the column one over it. One line is enough where two
    headings above all numbers have the gap too: a last column with a
    number in a line or two. A piece alone in its line may
    lie over it (".210 / .450" in the middle of two columns)."""
    out, todo = [], list(cols)[::-1]
    while todo:
        left, right = todo.pop()
        own = [sorted((p for p in line if p["left"] < right and p["right"] > left), key=lambda p: p["left"])
               for line in lines]
        own = [ps for ps in own if len(ps) > 1]
        gaps = [(a["right"], b["left"]) for ps in own for a, b in zip(ps, ps[1:])
                if is_value(a["text"]) and is_value(b["text"])
                and b["text"].strip()[0] not in "([\u00b1=%/,;:)" and not OPEN_CELL.search(a["text"].strip())]
        first = max((p["top"] for ps in own for p in ps if is_value(p["text"])), default=0)
        headings = [(a["right"], b["left"]) for ps in own for a, b in zip(ps, ps[1:])
                    if min(a["bottom"], b["bottom"]) >= first]
        best = None
        for x in sorted({b for _, b in gaps + headings}):
            ends = [a for a, b in gaps if a < x <= b]
            headed = any(a < x <= b and x - max([a] + ends) >= river * size for a, b in headings)
            if (len(ends) >= (1 if headed else VALUE_LINES) and x - max(ends) >= river * size
                    and not any(p["left"] < max(ends) and p["right"] > x for ps in own for p in ps)
                    and (best is None or len(ends) > best[0])):
                best = len(ends), max(ends), x
        if best:
            todo += [(best[2], right), (left, best[1])]
        else:
            out.append((left, right))
    return out


def whole_lines(cols, lines, size, river=RIVER_WIDTH):
    """The columns that the fullest lines show, looked at over the whole
    width of the table, when these are more than cols: the largest number
    of pieces that enough lines have (FULL_LINES of those with two or
    more, at least three), where the pieces of each place in the line
    share a core (their left ends, right ends or middles lie within CORE
    of each other) and no two places overlap. Not when the pieces of a
    place are the rest of a cell ("(1.2)", "=4.75"), or when as
    many pieces lie over a gap as there are such lines (but not the first
    gap: long labels run on over the empty cells beside them)."""
    several = [sorted(line, key=lambda p: p["left"]) for line in lines if len(line) > 1]
    for n in sorted({len(line) for line in several if len(line) > len(cols)}, reverse=True):
        full = [line for line in several if len(line) == n]
        if len(full) < max(3, FULL_LINES * len(several)):
            continue
        places = list(zip(*full))
        found = [(min(p["left"] for p in ps), max(p["right"] for p in ps)) for ps in places]
        if (any(b[0] - a[1] < river * size for a, b in zip(found, found[1:]))
                or not all(share_core(ps, size) for ps in places[1:])
                or any(sum(p["text"].strip()[:1] in "([\u00b1=" for p in ps) > 0.5 * len(ps)
                       for ps in places[1:])
                or any(sum(p["left"] < a[1] and p["right"] > b[0] for line in lines for p in line) >= len(full)
                       for a, b in zip(found[1:], found[2:]))):
            continue
        # what stood outside the places in the old columns stays in the nearest
        edges = [-float("inf")] + [(a[1] + b[0]) / 2 for a, b in zip(found, found[1:])] + [float("inf")]
        return [(min([a] + [x for x, _ in cols if low < x < a]), max([b] + [y for _, y in cols if b < y < high]))
                for (a, b), low, high in zip(found, edges, edges[1:])]
    return cols


def share_core(pieces, size):
    """Whether the left ends, the right ends or the middles of the pieces
    lie within CORE heights of each other (a tenth at each end left out)."""
    for core in (lambda p: p["left"], lambda p: p["right"], lambda p: (p["left"] + p["right"]) / 2):
        at = sorted(core(p) for p in pieces)
        last = len(at) - 1
        if at[int(0.9 * last)] - at[int(0.1 * last)] <= CORE * size:
            return True
    return False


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


def only_values(row, cols):
    """Whether a row has a label and nothing but values beside it, or the
    label alone."""
    return (any(_span(p, cols)[0] == 1 for p in row)
            and all(is_value(p["text"]) for p in row if _span(p, cols)[0] > 1))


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
    """The first line of the header under the rule below a heading, when
    a line of other headings lies between them ("Year" beside "Incidence"
    over "Men | Women"). later: the pieces of the header under its line."""
    def middle(q):
        return (q["left"] + q["right"]) / 2
    over = [r for r in rules if r[0] <= piece["bottom"] + OVERLAP * size and r[1] <= middle(piece) <= r[2]]
    if not over:
        return []
    y, a, b = max(over)
    lines = _lines([q for q in later if q["top"] <= y + OVERLAP * size and a <= middle(q) <= b], size)
    return lines[0] if lines else []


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


def _middle(row):
    return (min(p["bottom"] for p in row) + max(p["top"] for p in row)) / 2


def _value_line(line, cols):
    """A line of values: two of them, or one beside a label in the first column."""
    values = sum(is_value(p["text"]) for p in line)
    return values >= 2 or (values == 1 and len(line) > 1 and any(
        _span(p, cols)[0] == 1 and not is_value(p["text"]) for p in line))


def several_values(lines, cols):
    """Whether the lines hold more than one row of values: in two columns
    (or in the only one with values) a value stands under another and does
    not go on with it, as "(0.89-1.10)" does under "0.99" and "0.17"
    under "82.30 \u00b1"."""
    last, clash, held = {}, set(), set()
    for line in lines:
        for p in line:
            c, v = _span(p, cols)[0], p["text"].strip()
            if c == 1:
                continue
            if is_value(v) or GOES_ON_START.match(v):
                held.add(c)
                if c in last and not (GOES_ON_START.match(v) or OPEN_VALUE.search(last[c])):
                    clash.add(c)
                last[c] = v
    return len(clash) >= min(2, max(1, len(held)))


def joined_headings(cells, at, rules, size):
    """The cells, with a header row that only goes on with the headings
    above it joined to them ("(n = 45)" under "Control"): all cells of
    both rows are in single columns, at least half of those under a
    heading start like the rest of one, the lines are near and no rule
    lies between them. at: the top and the bottom of each header row."""
    n = max((c["row"] for c in cells if c["role"] == "header"), default=0)
    if n < 2:
        return cells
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
    return sorted(out, key=lambda c: (c["row"], c["col"]))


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
    column; none has a label and most of the other cells; a label does not
    start with a capital when its first word had room in the line above
    (widest: the right edge of the labels); no column leaves a line out;
    and no values stand under values."""
    def label(row):
        return [p for p in sorted(row, key=lambda p: p["left"]) if _span(p, cols)[0] == 1]
    first = {_span(p, cols)[0] for p in rows[0]}
    for above, row in zip(rows, rows[1:]):
        here, own = {_span(p, cols)[0] for p in row}, label(row)
        if not here <= first or (own and 1 < len(here) >= 0.75 * len(first)):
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
    either is not judged (rules shorter than pdf_layout.MIN_DRAWING are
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


def _text(cell, size):
    """The text of a cell of several pieces, line by line."""
    return _join(p["text"] for line in _lines(cell, size)
                 for p in sorted(line, key=lambda p: p["left"])).strip()


def _goes_on(a, b, small, cell=False):
    """Whether label b goes on with label a: a bracket is open, a ends in
    a comma, a hyphen or a word such as "of" (OPEN_LABEL), or b starts
    with a small letter (not in a table whose labels do so: small). In a
    cell of several lines (cell) also when b is a bracket alone."""
    return (a.count("(") > a.count(")") and b.count(")") > b.count("(")
            or len(a) > 3 and bool(OPEN_LABEL.search(a))
            or bool(NEXT_WORDS.match(b)) and not small and not SMALL_ROW.match(b)
            or cell and bool(BRACKET_LABEL.fullmatch(b)) and not a.endswith(")"))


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


def _over(piece, first, last, below, cols, size):
    """Whether a heading stands in the middle or at the left edge of the
    headings of the columns first to last under it."""
    left = min((q["left"] for q in below if _span(q, cols)[0] == first), default=cols[first - 1][0])
    right = max((q["right"] for q in below if _span(q, cols)[0] == last), default=cols[last - 1][1])
    return (abs(piece["left"] + piece["right"] - left - right) / 2 <= CENTRED * (right - left)
            or abs(piece["left"] - left) <= 0.5 * size)


def _between(y, line, below, size):
    """Whether a rule at the height y lies between a line and the next."""
    return bool(below) and (max(q["top"] for q in below) - OVERLAP * size <= y
                            <= min(q["bottom"] for q in line) + OVERLAP * size)


def one_in_each(line, cols, first, width, times, size):
    """The headings of a line that stand in the same way over each of
    several groups of columns, as far from the left end of each, or None.
    The groups start at the column first and have width columns each; no
    heading reaches a column of another group."""
    found, off = [], []
    for a in range(first, first + times * width, width):
        b = a + width - 1
        left = cols[a - 2][1] if a > 1 else float("-inf")
        right = cols[b][0] if b < len(cols) else float("inf")
        own = [q for q in line if q["right"] > cols[a - 1][0] and q["left"] < cols[b - 1][1]]
        if len(own) != 1 or not left < own[0]["left"] < own[0]["right"] < right:
            return None
        found.append((own[0], a))
        off.append((own[0]["left"] + own[0]["right"]) / 2 - cols[a - 1][0])
    return found if max(off) - min(off) <= CORE_OFF * size else None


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


def find_columns(pieces, size, river=RIVER_WIDTH):
    """The columns of a table from the pieces of its lines: the gaps that
    (almost) none covers, then the rules for columns that hold several."""
    lines = _lines(pieces, size)
    cols = columns(pieces, size, len(lines) <= FEW_LINES, river)
    cols, before = open_columns(cols, lines, size, river), 0
    while len(cols) > before:       # a column can hold more than two
        before, cols = len(cols), split_columns(cols, lines, size, river)
    cols = value_columns(cols, lines, size, river)
    if any(p.get("words") for line in lines for p in line):     # (pdf_layout.table_cells, close)
        cols = beside_values(cols, lines, size)
    return whole_lines(cols, lines, size, river)


def narrow_pieces(lines, width):
    """The pieces of the lines that are not one wide piece."""
    return [p for line in lines
            if not (len(line) == 1 and line[0]["right"] - line[0]["left"] >= SPAN_SHARE * width) for p in line]


def body_and_columns(pieces, size, river=RIVER_WIDTH):
    """(pieces of the rows, notes, columns): the last lines that run over
    most of the table are notes; the others show the columns."""
    pieces = join_raised(pieces, size)
    table_left = min(p["left"] for p in pieces)
    table_right = max(p["right"] for p in pieces)
    width = max(table_right - table_left, 1.0)
    # notes: last lines that run over most of the table
    lines = _lines(pieces, size)
    notes = []
    body_pieces = list(pieces)
    narrow = [p for p in pieces if p["right"] - p["left"] < NOTE_SHARE * width]
    first_cols = columns(narrow or pieces, size, len(_lines(narrow or pieces, size)) <= FEW_LINES)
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
    narrow_lines = narrow_pieces(_lines(body_pieces, size), width)
    return body_pieces, notes, find_columns(narrow_lines or body_pieces, size, river) or [(table_left, table_right)]


def number_ends(before, after):
    """Whether a cell ends between two parts of a text by the form of the
    numbers: a whole value and a number, or two decimals."""
    return bool(WHOLE_VALUE.search(before) and NEXT_NUMBER.match(after)
                or DECIMAL_LAST.search(before) and DECIMAL_FIRST.match(after)
                and before.count("(") <= before.count(")") and before.count("[") <= before.count("]"))


def wide_spaces(piece, size, usual):
    """[k, ...]: a piece may hold two cells, the second from word k on: the
    space before it is wide (WIDE_SPACE) and wider than the table's usual
    one (WIDER_SPACE), or a number ends there (number_ends). Not after a
    bullet or the number of a list, nor inside a value ("41 ( 8.2%)",
    "= 0.05", "0.72 \u2020")."""
    words, out = piece.get("words") or [], []
    number = [any(ch.isdigit() for ch in w[0]) for w in words]
    for k in range(1, len(words)):
        wide = words[k][1] - words[k - 1][2] >= max(WIDE_SPACE * size, WIDER_SPACE * usual)
        if not (wide or number[k - 1] and number[k]):
            continue
        before, after = (" ".join(w[0] for w in part) for part in (words[:k], words[k:]))
        if (wide and not (LIST_MARK.fullmatch(before) or OPEN_CELL.search(before) or REST_OF_CELL.match(after))
                or number[k - 1] and number[k] and number_ends(before, after)):
            out.append(k)
    return out


def cut_piece(piece, at):
    """A piece cut before the words with these numbers."""
    words = piece.get("words") or []
    if not at:
        return [piece]
    return [dict(piece, text=" ".join(w[0] for w in words[a:b]), left=words[a][1], right=words[b - 1][2],
                 words=words[a:b]) for a, b in zip([0] + at, at + [len(words)])]


def cut_at_wide_spaces(pieces, cols, size):
    """(pieces, columns), the pieces cut at their wide spaces (wide_spaces):
    columns set close to each other come as one piece ("0.050 0.567").
    Two parts in one column are one cell again when the rows are built. When
    the parts show more columns, and enough lines have something on both
    sides of each gap between them (TWO_CELLS), the table has these. A
    part with no column under it stays with the words before it."""
    spaces = sorted(b[1] - a[2] for p in pieces for a, b in zip(p.get("words") or (), (p.get("words") or ())[1:]))
    # where most spaces lie between cells, the usual one is none between words
    usual = min(spaces[len(spaces) // 2], WORD_SPACE * size) if spaces else 0.0
    at = [wide_spaces(p, size, usual) for p in pieces]
    if not any(at):
        return pieces, cols
    loose = [part for p, ks in zip(pieces, at) for part in cut_piece(p, ks)]
    more = body_and_columns(loose, size, NARROW_RIVER)[2]
    if len(more) > len(cols) and all_beside(more, _lines(loose, size)):
        cols = more
    kept = []       # "Town of Arles" | "n (%)": no column under the second part
    for p, ks in zip(pieces, at):
        kept += cut_piece(p, [k for k, part in zip(ks, cut_piece(p, ks)[1:])
                              if any(min(part["right"], right) > max(part["left"], left) for left, right in cols)])
    return kept, cols


def all_beside(cols, lines):
    """Whether each two columns beside each other have cells in the same
    lines: at least three, and TWO_CELLS of those with a cell in either."""
    held = [{_span(p, cols)[0] for p in line} for line in lines]
    return all(sum({c, c + 1} <= here for here in held) >= max(3, TWO_CELLS * sum(bool({c, c + 1} & here) for here in held))
               for c in range(1, len(cols)))


def columns_of_body(split, cols, size, width):
    """The columns that the rows below the header show together with the
    lowest line of headings, when they are one more than those of the
    whole table and all_beside: a heading over two columns can close the
    gap between them. The lowest headings name single columns, those
    above them can stand over several. None if not.
    split: [(is a header row, its pieces)]; pieces without their words
    (pdf_layout.table_cells, close) are not looked at so closely."""
    if not (any(head for head, _ in split) and any(p.get("words") for _, row in split for p in row)):
        return None
    heads = _lines([p for head, row in split if head for p in row], size)
    lines = heads[-1:] + _lines([p for head, row in split if not head for p in row], size)
    narrow = narrow_pieces(lines, width)
    found = find_columns(narrow, size, NARROW_RIVER) if narrow else []
    return found if len(found) == len(cols) + 1 and all_beside(found, _lines(narrow, size)) else None


def cut_at_sides(pieces, sides):
    """The pieces cut where a vertical line runs between two of their words:
    text in two boxes is two cells."""
    out = []
    for p in pieces:
        y, words = (p["bottom"] + p["top"]) / 2, p.get("words") or []
        cuts = [x for x, low, high in sides if low <= y <= high and p["left"] < x < p["right"]] if words else []
        out += cut_piece(p, sorted({k for x in cuts for k in range(1, len(words))
                                    if words[k - 1][2] <= x + 1 and x - 1 <= words[k][1]}))
    return out


def long_sides(pieces, sides):
    """The x positions of the vertical lines with pieces on both sides that
    run over BOXED of the table's height (in parts, one for each cell)."""
    low, high = min(p["bottom"] for p in pieces), max(p["top"] for p in pieces)
    middle = [(p["left"] + p["right"]) / 2 for p in pieces]
    drawn = []      # [x, [(bottom, top) of its parts]]
    for x, a, b in sorted(sides):
        if not drawn or x - drawn[-1][0] > SAME_SIDE:
            drawn.append([x, []])
        drawn[-1][1].append((max(a, low), min(b, high)))
    found = []
    for x, parts in drawn:
        height, end = 0.0, low
        for a, b in sorted(parts):
            height += max(0.0, b - max(a, end))
            end = max(end, b)
        if height >= BOXED * (high - low) and min(middle) < x < max(middle):
            found.append(x)
    return found


def boxed_columns(cols, pieces, sides, size):
    """The columns of a table with vertical lines between them (long_sides):
    each box between two lines is one column, or the columns found in it
    (cols) when a line of the table has pieces in two of them."""
    at = long_sides(pieces, sides)
    if len(at) < 2:
        return cols
    out = []
    for a, b in zip([float("-inf")] + at, at + [float("inf")]):
        held = [p for p in pieces if a - 1 <= p["left"] and p["right"] <= b + 1]
        if not held:
            continue
        left, right = min(p["left"] for p in held), max(p["right"] for p in held)
        inside = [(max(c, left), min(d, right)) for c, d in cols
                  if any(c < p["right"] and p["left"] < d for p in held)]
        beside = any(len({k for p in line for k, (c, d) in enumerate(inside) if c < p["right"] and p["left"] < d}) > 1
                     for line in _lines(held, size) if len(line) > 1)
        out += inside if beside else [(left, right)]
    return out or cols      # every piece lies across a line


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


def build(pieces, rules=(), under=(), fills=(), cols=None, sides=()):
    """Cells of a table. pieces: dicts with text, left, bottom, right, top
    (PDF points, y upwards); rules: horizontal rules over the table, as
    y positions, (y, share of the table's width they cover) or (y, share,
    left, right): with the ends, a heading takes the columns of the short
    rule under it (ruled_span); fills: coloured boxes behind the table, as
    (left, bottom, right, top, colour); cols: the columns, when they are
    known (columns_of_body); sides: vertical lines, as (x, bottom, top).
    Returns a list of cell dicts (see the module docstring)."""
    pieces = [p for p in pieces if p["text"].strip()]
    if not pieces:
        return []
    rules = [r if isinstance(r, tuple) else (r, 1.0) for r in rules]
    if sides:
        pieces = cut_at_sides(pieces, sides)
    given = pieces, rules, under, fills
    size = _size(pieces)
    body_pieces, notes, found = body_and_columns(pieces, size)
    # not the notes: a note in two pieces would be a row of cells
    body_pieces, found = cut_at_wide_spaces(body_pieces, found, size)
    if sides and not cols:
        boxed = boxed_columns(found, body_pieces, sides, size)
        cols = boxed if boxed != found else None
    known, cols = cols, cols or found
    table_left = min(p["left"] for p in pieces)
    table_right = max(p["right"] for p in pieces)
    width = max(table_right - table_left, 1.0)
    drawn = [(r[0], (r[3] - r[2]) / width if len(r) > 3 else r[1]) for r in rules]
    spanning = [(r[0], r[2], r[3]) for r in rules if len(r) > 2 and len(cols) > 2
                and (r[2] >= cols[0][1] - 1 or r[1] < FULL_RULE) and r[3] - r[2] > 0]
    rules = [r for r in rules if r[1] > 0]
    # a rule over all columns but the first is under a heading over them,
    # not under the header, when a full rule lies one or two lines below
    # (HEADER_STEP), or twice as many with a shorter rule on the way (stepped)
    full = [r[0] for r in rules if r[1] >= FULL_RULE and (len(r) < 3 or r[2] < cols[0][1] - 1)]
    lines_at = [line[0]["bottom"] for line in _lines(body_pieces, size)]

    def stepped(r, f):
        return (sum(y > r[0] for y in lines_at) <= HEADER_STEP
                and any(f < q[0] < r[0] - size and len(q) > 2 and r[2] <= q[2] and q[3] <= r[3]
                        and q[3] - q[2] < r[3] - r[2] - size for q in rules))
    rules = [(r[0], 0.0) if len(r) > 2 and r[1] >= FULL_RULE and len(cols) > 2
             and r[2] >= cols[0][1] - 1
             and any(f < r[0] and 1 <= sum(f < y < r[0] for y in lines_at)
                     <= (2 * HEADER_STEP if stepped(r, f) else HEADER_STEP) for f in full)
             else r for r in rules]
    body_lines = _lines(body_pieces, size)
    fills = [f for f in fills if min(f[2], table_right) > max(f[0], table_left)
             and f[3] - f[1] >= 0.8 * size]
    edges = band_edges(fills, body_lines, table_left, table_right, size)
    breaks = [r[:2] for r in rules]
    breaks += [(y, 0.0) for y in edges if all(abs(y - r[0]) > 2 for r in rules)]
    rows, first_rule = _row_groups(body_pieces, size, sorted(breaks), cols)
    if first_rule is None:
        first_rule = bold_header(rows, cols)
    banded = banded_header(body_lines, fills, cols, rules, size)
    if banded is not None:
        first_rule = banded
    parts = []
    for row in rows:
        if first_rule is not None and min(p["bottom"] for p in row) >= first_rule - 1:
            parts.append(row)  # above the first rule: the header, kept whole
        else:
            parts += [r for part in _split_aligned(row, cols, size)
                      for r in rows_of_values(part, cols, size)]
    if first_rule is not None:
        split = [(min(p["bottom"] for p in row) >= first_rule - 1, row) for row in parts]
    else:
        split = [(n == 0, row) for n, row in enumerate(parts)]
    if len(split) < 2:
        split = [(False, part) for _, part in split]  # one row: no header
    split, taken = header_rows(split, cols, rules, size)
    more = None if known else columns_of_body(split, cols, size, width)
    if more:
        return build(*given, cols=more, sides=sides)
    notes = taken + notes
    body = ruled_rows([row for head, row in split if not head], cols, rules, edges, size)
    body = value_under_value(pitched_rows(body, cols, size), cols, size)
    body = wrapped_cells(wrapped_labels(body, cols, size), cols, size)
    body = rows_with_holes(centred_rows(body, cols, size), cols, size)
    body = whole_rows(body, cols, size)
    body = half_lines(rows_between_rules(body, cols, drawn, size), cols, size)
    body, tall = tall_cells(body, cols, rules, size)
    if not tall:
        body, tall = centred_labels(body, cols, size)
    if not tall:
        body = off_line_cells(body, cols, size)
    body = open_numbers(labels_over_rows(body, cols, size), cols, size)
    body = short_labels(full_lines(body, cols, size), cols, size)
    # again, now that the lines of a row are together
    split = more_header_rows([(True, row) for head, row in split if head] + [(False, row) for row in body], cols)
    body = [row for head, row in split if not head]
    cells, cores = [], column_cores(body, cols)
    for r, (is_header, row) in enumerate(split, 1):
        spans = {}
        head_lines = _lines(row, size) if is_header else []
        lower_lines = [line for head, lower in split[r:] if head for line in _lines(lower, size)]
        centred = {}
        for n, line in enumerate(head_lines):
            centred.update(centred_spans(line, head_lines[n + 1:] + lower_lines, cols, cores, size))
        for p in row:
            col, span = _span(p, cols)
            for n, line in enumerate(head_lines):
                if any(q is p for q in line):
                    later = [q for lower in head_lines[n + 1:] for q in lower]
                    later += [q for head, lower in split[r:] if head for q in lower]
                    below = head_lines[n + 1] if n + 1 < len(head_lines) else (
                        _lines(split[r][1], size)[0] if later else [])
                    wide = (ruled_span(p, line, below, cols, spanning, size)
                            or ruled_span(p, line, _under_rule(p, later, spanning, size), cols,
                                          spanning, size))
                    if wide and wide[0] <= col and wide[1] > span:
                        col, span = wide
                        continue
                    ruled = any(share >= RULED_SHARE and _between(y, line, below, size) for y, share in drawn)
                    wide = (repeated_span(p, line, below, cols, size, ruled)
                            or repeated_span(p, line, later, cols, size))
                    if wide and wide[1] > span:
                        col, span = wide
                    else:
                        col, span = centred.get(id(p), (col, span))
            spans[id(p)] = col, span
        for n, line in enumerate(head_lines):
            under_it = head_lines[n + 1:] + lower_lines
            spans.update(headings_on_rule(line, under_it, cols, spans, given[1], size))
            spans.update(shared_spans(line, under_it, cols, spans, size))
            spans.update(over_the_rest(line, under_it, cols, spans, size))
            spans.update(rest_of_heading(line, spans, size))
            if over_table(line, under_it[:1] and under_it[0], table_left, table_right, drawn, size,
                          first=r == 1 and n == 0, after=under_it[1:]):
                spans[id(line[0])] = 1, len(cols)
            spans.update(boxed_spans(line, cols, sides, size))
        by_cell = {}
        for p in row:
            by_cell.setdefault(spans[id(p)], []).append(p)
        # the headings of one column from top to bottom (label_cells)
        for (col, span), ps in sorted(by_cell.items(), key=lambda cell: (
                cell[0][0], -max(p["top"] for p in cell[1]) if is_header else 0, cell[0][1])):
            # lines top to bottom, each left to right (a capital or a
            # superscript raises a piece's top a little)
            ps = [p for line in _lines(ps, size) for p in sorted(line, key=lambda p: p["left"])]
            cells.append(dict(row=r, col=col, col_span=span, row_span=max(tall.get(id(p), 1) for p in ps),
                              role="header" if is_header else "body",
                              text=_join(p["text"] for p in ps),
                              **_looks(ps, size)))
    cells = joined_headings(cells, [(max(p["top"] for p in row), min(p["bottom"] for p in row))
                                    for head, row in split if head], rules, size)
    spans_to_next(cells, len(cols))
    interval_columns(cells, len(cols))
    last_row = max(c["row"] for c in cells)
    notes += [dict(text=t) for t in under]
    for k, p in enumerate(notes, 1):
        cells.append(dict(row=last_row + k, col=1, col_span=len(cols), row_span=1,
                          role="note", text=p["text"]))
    return label_cells(join_indent(name_row(cells)))


def spans_to_next(cells, n):
    """A heading over two or more columns also stands over the columns
    right of it that no header row names, up to the next named one or
    the last (n): the text of a heading does not reach over all of its
    columns when it is set at their left. Changes the cells."""
    heads = [c for c in cells if c["role"] == "header"]
    for c in heads:
        if c["col_span"] < 2 or c["col"] == 1:
            continue
        named = filled_columns(heads)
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
    return reasons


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
        first, second = ([c for c in cells if c["col"] == k] for k in (1, 2))
        beside = {r for c in first if c["col_span"] == 1 for r in range(c["row"], c["row"] + c["row_span"])}
        if (not first or not second or any(c["role"] == "header" for c in second)
                or any(r in beside for c in second for r in range(c["row"], c["row"] + c["row_span"]))
                or 2 * sum(is_value(c["text"]) for c in second) > len(second) and not labels_with_ages(second, cells)
                or not any(c["col"] > 2 for c in cells)):
            return cells
        cells = [dict(c, col=c["col"] - 1) if c["col"] > 1 else dict(c, col_span=max(1, c["col_span"] - 1))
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
    labels = {}
    for c in cells:
        if c["role"] == "body" and c["col"] == 1:
            for r in range(c["row"], c["row"] + c["row_span"]):
                labels[r] = c["text"]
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
    last = ""
    for r in sorted(filled):
        if labels.get(r):
            last = labels[r] if len(filled[r]) > 1 else ""
        elif last and len(filled[r]) >= 2:
            labels[r] = last
        elif len(filled[r]) >= 2 and r in second and not is_value(second[r]["text"]):
            labels[r] = second[r]["text"]
            second[r] = None    # the label itself has none
    of_itself = [c for c in cells if second.get(c["row"], c) is None and c["col"] == 2]
    for c in cells:
        c["header"] = "" if c["role"] == "note" else " / ".join(headings.get(c["col"], []))
        c["row_label"] = labels.get(c["row"], "") if c["role"] == "body" else ""
    for c in of_itself:
        c["row_label"] = ""
    return cells


def tagged_header(cells):
    """The cells of a tagged table (pdf_layout.cells_from_tags) with their
    headings put right: heading cells of a row do not lie over each other,
    and the row under a heading over several columns is a header row too,
    when it holds no values and its first column is empty (or under the
    heading as well). So is it when the first column has no heading yet:
    a row whose first column is empty too, or one with a text in each
    column under a heading over several columns."""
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
        last = max((c["row"] for c in grid if c["role"] == "header"), default=None)
        wide = [c for c in grid if c["role"] == "header" and c["row"] == last
                and 2 <= c["col_span"] < width]
        row = [c for c in grid if c["row"] == (last or 0) + 1 and c["text"].strip()]
        if (len(row) < 2 or max(c["row"] for c in grid) <= last + 1
                or 3 * sum(is_value(c["text"]) for c in row) > len(row)):
            break
        label = any(c["col"] == 1 for c in row)
        named = any(c["col"] == 1 and c["text"].strip() for c in grid if c["role"] == "header")
        if not (wide and (not label or any(c["col"] == 1 for c in wide))
                or not named and (not label or wide and len(row) == width)):
            break
        for c in row:
            c["role"] = "header"
    return label_cells(join_indent(name_row(cells)))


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
   , so that an item and its value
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
