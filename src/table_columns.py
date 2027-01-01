"""The columns of a PDF table, from the positions of its pieces of text
(see table_grid).

The columns: the x positions that (almost) no piece covers are the gaps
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
"""
import functools
import re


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
SAME_LINE = 0.35     # baselines within this many heights are one line
OVERLAP = 0.3        # pieces overlapping by more than this many heights are one band
SPAN_SHARE = 0.4     # a line of one piece this wide (share of the table width) does not set columns
CENTRED = 0.15       # a heading this near (share of the width) to the middle of its columns is centred
RAISED_LETTERS = 3   # a raised or lowered sign has at most this many letters
INDENT = 0.3         # first-column pieces this many heights apart are indented differently

# A cell with a value: no letters but a digit, or a mark for none
VALUE = re.compile(r"[^\W\d_]*[^A-Za-z]*\d[^A-Za-z]*|ref\.?|reference|ns|n/?a|nr|[-\u2013\u2014]", re.I)
FULL_LINES = 0.05    # share of a table's lines that show how many columns it has
CORE = 0.5           # pieces within this many heights share a left end, right end or middle
FEW_LINES = 3        # a table of at most this many lines
TWO_COLUMNS = 0.8    # share of a column's lines of two pieces with the same gap between them
TWO_LINES = 0.4      # ... and share of all its lines
BOTH_SIDES = 0.1     # share of a column's lines with a piece on each side of a gap that divides it

# a value that goes on with the one above it: "(0.89-1.10)", "\u00b1 0.17", "2.4)"
GOES_ON_START = re.compile(r"[(\[\u00b1]|[\u2212-]?\s?\d[\d.,]*\s*[)\]]")

# ... and a value that is not at its end: "82.30 \u00b1", "1.24 (1.13,"
OPEN_VALUE = re.compile(r"\S\s*[\u00b1(\[,\u2013-]$")

# A label that goes on in the next line
OPEN_LABEL = re.compile(r"(?:[,/&\ufffe(\u2013-]|(?<!\d)\+|\b(?:of|the|and|by|for|in|to|with|or|on|at|from|"
                        r"per|than|during|after|before|between|as|via|vs\.?))$", re.I)

# ... in small letters; not a footnote ("a Studies are ...")
NEXT_WORDS = re.compile(r"(?![a-z] [A-Z])[a-z]+(?![A-Za-z\d])")

# A row of its own in small letters under a group row
SMALL_ROW = re.compile(r"\W*(n|%|mean|median|sd|yes|no|male|female|ref)\b", re.I)

# a text that starts with a number: "0 (Referent)"
VALUE_FIRST = re.compile(r"\W?\s?\d")

# Numbers whose form says where a cell ends. A number with its interval,
# share or deviation is whole ("0.41** [0.22, 0.60]", "12 (24.5)",
# "48.2 \u00b1 11.5"): a number after it is the next cell, and so is a
# decimal after a decimal ("3.46 0.52"). An open one goes on in the next
# line ("61.50 (52.10," / "70.90)").
_NUMBER = r"[<>\u2264\u2265=]?\s?[-\u2013\u2212+]?\s?(?:\d+(?:,\d{3})*(?:[.\u00b7]\d+)?|[.\u00b7]\d+)\s?%?"
_DECIMAL = r"[<>\u2264\u2265]?[-\u2013\u2212+]?\d*[.\u00b7]\d+"
_MARKS = r"(?:\^\d{1,3}(?:,\d{1,3})*)?\s?[*\u2020\u2021\u00a7#a-e]{0,4}"
_TO = r"\s?(?:[,;:\u2013\u2212~-]|to)\s?"
_IN_BRACKETS = rf"[(\[]\s?(?:95\s?%\s?CI[:,]?\s?)?(?:{_NUMBER}{_TO})?(?:\u00b1\s?)?{_NUMBER}\s?[)\]]"
WHOLE_VALUE = re.compile(rf"(?:^|\s){_NUMBER}{_MARKS}\s?(?:\u00b1\s?{_NUMBER}(?:\s?{_IN_BRACKETS})?|{_IN_BRACKETS}){_MARKS}$")
NEXT_NUMBER = re.compile(r"[<>\u2264\u2265=]?\s?[-\u2212+]?\s?[.\u00b7]?\d")
DECIMAL_LAST = re.compile(rf"(?:^|\s){_DECIMAL}{_MARKS}$")
DECIMAL_FIRST = re.compile(rf"(?!\u2013){_DECIMAL}{_MARKS}(?:\s|$)")

# a bullet, or the number of a list: "4.", "(ii)", "b)"
LIST_MARK = re.compile(r"\W*|\(?(?:\d{1,2}|[a-z]|[ivx]+)[.)]")

# a row label that is a bracket only: "(IQR)" under "Age (years)" goes on with it,
# and so does the number of a reference, "[12]" under "Smith et al."
CITED = r"\[[\d,; \u2013-]+\]\W?"
BRACKET_LABEL = re.compile(r"\([^()]*\)?\W?|" + CITED)
CORE_OFF = 0.6       # a heading at most this many heights off the middle of several columns stands over them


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
    be read as a line of its own, before the word. It is joined to the last of the piece's words too
    (cut_piece makes the text anew from them)."""
    out, joined = [dict(p) for p in pieces], set()
    for p in out:
        if len(p["text"].strip()) > RAISED_LETTERS and p["text"][0] != "^":     # "^1,2,3" (pdf_lines.with_raised_numbers)
            continue
        for q in out:
            if (id(q) not in joined and q is not p and -INDENT * size <= p["left"] - q["right"] <= 0.15 * size
                    and q["left"] < p["left"] and q["bottom"] < p["top"] and p["bottom"] < q["top"]
                    and p["left"] + p["right"] >= 2 * q["right"]
                    and 0.2 * size <= abs(p["bottom"] - q["bottom"]) <= 0.7 * size):
                q["text"] = q["text"].rstrip() + p["text"].strip()
                q["right"] = max(q["right"], p["right"])
                if q.get("words"):
                    last = q["words"][-1]
                    q["words"] = [*q["words"][:-1], (last[0] + p["text"].strip(), last[1], max(last[2], p["right"]))]
                joined.add(id(p))
                break
    return [p for p in out if id(p) not in joined]


def columns(pieces, size, few=False, river=RIVER_WIDTH):
    """Column ranges [(left, right), ...] from the gaps that (almost) no
    piece covers. The cover is counted along x from the pieces' exact
    edges (no rounding to whole points, which narrowed close gaps). A gap
    that no piece at all covers also ends a column with a few pieces only
    (no more than may cross a gap): two of them, or one in a table of a
    few lines (few). A piece alone between two such gaps is no column; the
    first one is taken to the next column, the last one to that before it."""
    if not pieces:
        return []
    # one piece may cross a gap (a heading over two columns)
    allowed = max(1, int(RIVER_SHARE * len(pieces)))
    blocks, end = [], float("-inf")     # the pieces between two gaps that none covers
    for p in sorted(pieces, key=lambda p: p["left"]):
        if p["left"] - end >= river * size:
            blocks.append([])
        blocks[-1].append(p)
        end = max(end, p["right"])
    cols, start = [], None              # start: the left end of pieces that wait for a column
    for n, held in enumerate(blocks):
        left, right = min(p["left"] for p in held), max(p["right"] for p in held)
        # at an edge where one piece ends and another begins, the end first
        events = sorted([(p["left"], 1) for p in held] + [(p["right"], -1) for p in held])
        found, at, cover, low, dense = [], None, 0, None, False
        for x, step in events:
            before, cover = cover, cover + step
            if before > allowed >= cover:
                low = x  # a gap starts
            elif before <= allowed < cover:
                if low is None:
                    at, dense = left if not cols and start is None else x, True
                elif x - low >= river * size and low > at:
                    found.append((at, low))
                    at = x
                low = None
        if dense:
            found.append((at, low if low is not None and n < len(blocks) - 1 else right))
        elif len(held) > 1 or few:
            found = [(left, right)]
        elif cols and n == len(blocks) - 1:
            cols[-1] = (cols[-1][0], right)
        elif not cols and start is None:
            start = left
        if found and start is not None:
            found[0], start = (start, found[0][1]), None
        cols += found
    return cols or [(start, max(p["right"] for p in pieces))]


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
            if len(ends) < fewest or x - max(ends) < river * size or not left < max(ends) < x < right:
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


def only_values(row, cols):
    """Whether a row has a label and nothing but values beside it, or the
    label alone."""
    return (any(_span(p, cols)[0] == 1 for p in row)
            and all(is_value(p["text"]) for p in row if _span(p, cols)[0] > 1))


@functools.lru_cache(maxsize=10000)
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


def find_columns(pieces, size, river=RIVER_WIDTH):
    """The columns of a table from the pieces of its lines: the gaps that
    (almost) none covers, then the rules for columns that hold several."""
    lines = _lines(pieces, size)
    cols = columns(pieces, size, len(lines) <= FEW_LINES, river)
    cols, before = open_columns(cols, lines, size, river), 0
    while len(cols) > before:       # a column can hold more than two
        before, cols = len(cols), split_columns(cols, lines, size, river)
    cols = value_columns(cols, lines, size, river)
    if any(p.get("words") for line in lines for p in line):     # (pdf_tables.table_cells, close)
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
    (pdf_tables.table_cells, close) are not looked at so closely."""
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
