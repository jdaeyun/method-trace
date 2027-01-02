"""Find the tables and figures of a PDF page and take them out of the
running text (find_floats).

pdfium gives the text of a page in reading order. A table or a figure
that sits in a column of text comes out as lines of the running text.
Captions are found by pdf_captions.

- Tables: the lines after a table caption, in reading order, up to two
  lines of running text in a row (at least 93% of the running-text
  size, one block of words, 25 characters or more) or one that ends a
  sentence, the next caption, a common heading ("Results" or "3
  RESULTS", at least 93% of the running-text size), a numbered section
  heading with a dot or "|" ("3.4. Analysis", "2.3 | Data synthesis")
  or a box ("Box 1"; a box is running text, as in the XML reader).
  Lines that this leaves out are added when they are in the letters of
  the table (table_letters) or cells between its rules
  (lines_between_rules).
- Figures: text inside the drawings and pictures of a page (path and
  image objects, joined when they touch), if the page has a figure
  caption. A drawing with three or more lines of running text inside,
  or with a "Box N" line, is a text box, not a figure. The text goes to the nearest figure
  caption on the page.

pypdfium2 is imported here, inside the functions.
"""
import ctypes
import re
import unicodedata
from collections import Counter
from functools import cached_property
from itertools import groupby, takewhile
from statistics import median

if __package__:
    from .pdf_boxes import drawings_of, line_box, on_page, shapes, turned, union, with_labels
    from .pdf_captions import (
        caption_end, caption_label, CAPTION_START, caption_to_rule, is_caption, lone_legend)
    from .pdf_doc import page_objects
    from .pdf_lines import (
        apart, char_font, FILL_WHITE, GAP, heading_over_text, inside, is_prose,
        is_section_heading, join_lines, Line, OVERLAP, PROSE_LENGTH, PROSE_SIZE, same_size,
        SIDEWAYS,
        statement_starts, table_letters, text_resumes, turn_box, upright, with_raised_numbers)
    from .pdf_signs import BOLD
    from .pdf_tags import cells_from_tags, same_tagged_table, starts_note, tagged_ids, tagged_tables
    from .section_names import common_part
    from .table_grid import build
    from .table_rows import FULL_RULE
else:
    from pdf_boxes import drawings_of, line_box, on_page, shapes, turned, union, with_labels
    from pdf_captions import (
        caption_end, caption_label, CAPTION_START, caption_to_rule, is_caption, lone_legend)
    from pdf_doc import page_objects
    from pdf_lines import (
        apart, char_font, FILL_WHITE, GAP, heading_over_text, inside, is_prose,
        is_section_heading, join_lines, Line, OVERLAP, PROSE_LENGTH, PROSE_SIZE, same_size,
        SIDEWAYS,
        statement_starts, table_letters, text_resumes, turn_box, upright, with_raised_numbers)
    from pdf_signs import BOLD
    from pdf_tags import cells_from_tags, same_tagged_table, starts_note, tagged_ids, tagged_tables
    from section_names import common_part
    from table_grid import build
    from table_rows import FULL_RULE


# A box ("Box 1 Eligibility criteria") is running text (as in the XML
# reader): it ends a table and stays
BOX_START = re.compile(r"^(Box|BOX)\s*\d+\b")
TABLE_GAP = 0.6     # inside a table, a gap wider than this many heights splits cells
BOX_WORDS = 3       # words in small letters in a line of its text
TEXT_BOX_LINES = 3  # a drawing with this many lines of running text is a text box
TEXT_BOX_SHARE = 0.25   # ... and one that such lines cover this much of (find_boxes)
PAGE_OF_TEXT = 6    # on a page with so many lines of running text, a line of
LABEL_WIDTH = 0.6   # ... less than this share of their usual width may be a label of a figure
MIN_DRAWING = 30    # points: smaller drawings (icons, rules) are not figures
# "A", "(b)", "C D" and "50 \u03bcm" beside a photograph
PICTURE_MARK = re.compile(r"\(?[A-Z]['\u2019]?[).]?(?: \(?[A-Z]['\u2019]?[).]?)*|\([a-z]\)(?: \([a-z]\))*"
                          r"|\d+(?:\.\d+)? ?(?:[\u00b5\u03bcn]m|mm|cm)")
AROUND_DRAWING = 3  # small letters at most this many of their heights outside a drawing belong to it
PAGE_SHARE = 0.8    # a drawing that covers this share of the page is a background


def drawings(page):
    """Boxes (left, bottom, right, top) of the drawings and pictures of a
    page, joined when they touch."""
    boxes = []
    import pypdfium2.raw as raw
    box = [ctypes.c_float() for _ in range(4)]
    for obj, kind in page_objects(page, 1):
        if kind not in (raw.FPDF_PAGEOBJ_PATH, raw.FPDF_PAGEOBJ_IMAGE, raw.FPDF_PAGEOBJ_FORM):
            continue
        if not raw.FPDFPageObj_GetBounds(obj, *box):
            continue
        left, bottom, right, top = (v.value for v in box)
        if right - left < 1 and top - bottom < 1:
            continue
        boxes.append([left, bottom, right, top])
    return joined_drawings(boxes, *page.get_size())


def joined_drawings(boxes, width, height):
    """The boxes, joined when they touch, without small ones and those that
    cover the page (width, height). Taken from left to right, each one is
    compared only with those that reach as far as its left edge: a figure
    may have thousands of points."""
    boxes = [(list(b), k) for k, b in enumerate(boxes)]
    merged = True
    while merged:
        merged = False
        done, near = [], []
        for b, k in sorted(boxes, key=lambda box: box[0][0]):
            still = []
            for o, n in near:
                if o[2] + 2 < b[0]:
                    done.append((o, n))
                elif b[1] <= o[3] + 2 and o[1] <= b[3] + 2:
                    b = [min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3])]
                    k, merged = min(k, n), True
                else:
                    still.append((o, n))
            near = still + [(b, k)]
        boxes = done + near
    return [b for b, _ in sorted(boxes, key=lambda box: box[1])
            if b[2] - b[0] >= MIN_DRAWING and b[3] - b[1] >= MIN_DRAWING
            and (b[2] - b[0]) * (b[3] - b[1]) < PAGE_SHARE * width * height]


FILL_BLACK = 40      # a colour under these values is black
STROKE = 4.0         # points: a line shorter than this is no part of a rule
SIDE = 8.0           # points: strokes that make a line this long are kept (the side of a cell)
STROKE_GAP = 1.0     # points: strokes this near to each other are one line
SAME_LEVEL = 1.0     # points: strokes no further apart than this are on one line
EDGE = 15.0          # points: the box around a table is at most this far from its text
RULE_HEIGHT = 2.0    # points: a thinner, wide path is a horizontal rule


def rules_and_fills(page):
    """(rules, fills) of a page. Rules: boxes (left, bottom, right, top)
    of thin, long paths (horizontal, or vertical on a page turned
    sideways). Fills: coloured boxes (left, bottom, right, top, colour)
    in the order they are drawn: filled paths that are not white, not
    (almost) black and not lines."""
    import pypdfium2.raw as raw
    lines, boxes, short = [], [], []
    mode, stroke = ctypes.c_int(), ctypes.c_int()
    red, green, blue, alpha = (ctypes.c_uint() for _ in range(4))
    box = [ctypes.c_float() for _ in range(4)]
    for obj, kind in page_objects(page, 2):
        if kind != raw.FPDF_PAGEOBJ_PATH or not raw.FPDFPageObj_GetBounds(obj, *box):
            continue
        left, bottom, right, top = (v.value for v in box)
        if min(right - left, top - bottom) <= RULE_HEIGHT:
            length = max(right - left, top - bottom)
            if length >= MIN_DRAWING:
                lines.append((left, bottom, right, top))
            elif length >= STROKE and raw.FPDFPath_GetDrawMode(obj, mode, stroke):
                (raw.FPDFPageObj_GetFillColor if mode.value else raw.FPDFPageObj_GetStrokeColor)(
                    obj, red, green, blue, alpha)
                short.append(((left, bottom, right, top), (red.value, green.value, blue.value)))
            continue
        if not raw.FPDFPath_GetDrawMode(obj, mode, stroke) or not mode.value:
            continue
        raw.FPDFPageObj_GetFillColor(obj, red, green, blue, alpha)
        colour = (red.value, green.value, blue.value)
        if alpha.value and min(colour) < FILL_WHITE and max(colour) >= FILL_BLACK:
            boxes.append((left, bottom, right, top, colour))
    # a sliver of a coloured band is no line
    short = [x for x, colour in short
             if not any(b[4] == colour and x[0] < b[2] + STROKE and b[0] < x[2] + STROKE
                        and x[1] < b[3] + STROKE and b[1] < x[3] + STROKE for b in boxes)]
    return lines + joined_strokes(short, lines), boxes


def joined_strokes(short, lines):
    """The lines that short strokes make together, end to end on one line
    (the rules of a table may be drawn for each of its cells), and those that
    they fill up between the lines. short, lines: boxes (left, bottom, right,
    top)."""
    found = []
    for across in (True, False):        # horizontal, vertical
        a, b = (0, 1) if across else (1, 0)
        flat = [x for x in short if (x[2] - x[0] > x[3] - x[1]) == across]
        if not flat:
            continue
        level = [(x, False) for x in lines if (x[2] - x[0] > x[3] - x[1]) == across]
        level = sorted(((x[b] + x[b + 2]) / 2, is_short, x) for x, is_short in level + [(x, True) for x in flat])
        rows = []       # [height of the first, whether it holds a short one, boxes]
        for y, is_short, x in level:
            if not rows or y - rows[-1][0] > SAME_LEVEL:
                rows.append([y, False, []])
            rows[-1][1] |= is_short
            rows[-1][2].append(x)
        for row in [row for _, has_short, row in rows if has_short]:
            row.sort(key=lambda x: x[a])
            run = list(row[0])
            for x in row[1:] + [None]:
                if x and x[a] <= run[a + 2] + STROKE_GAP:
                    run = [min(run[0], x[0]), min(run[1], x[1]), max(run[2], x[2]), max(run[3], x[3])]
                    continue
                if run[a + 2] - run[a] >= SIDE:
                    found.append(tuple(run))
                run = list(x) if x else None
    return found


BOLD_SHARE = 0.8     # a piece of a table with this share of bold letters is bold


def char_bold(textpage, index):
    """True if a character is set in a bold font (its weight, or its font
    name when the weight is not given)."""
    import pypdfium2.raw as raw
    weight = raw.FPDFText_GetFontWeight(textpage.raw, index)
    if weight and weight > 0 and weight != 400:
        return weight >= 600
    name = char_font(textpage, index)
    return bool(name and BOLD.search(name))


NOTE_SIZE = 0.94     # note lines are at most this share of the table's usual letter size
MARK_RAISED = 0.15   # of a capital's height: a mark stands at least so much higher
NOTE_MARK = 6        # letters: a mark set apart from its note ("a", "Note:") is no cell


def is_note_line(line):
    """One block of text that is not a row of values ("Total 12 (3.1) 14
    (2.9)", a row whose columns are close together)."""
    words = line.text.split()
    values = sum(any(ch.isdigit() for ch in w) or w in "-\u2013\u2014" for w in words)
    return line.blocks == 1 and not (len(words) >= 3 and values >= 0.5 * len(words))


# The DOI of a table, as PLOS prints it under each one: that of the paper with
# the number of the table ("https://doi.org/10.1234/journal.0001.t002")
OWN_DOI = re.compile(r"(?:https?://(?:dx\.)?doi\.org/|doi:\s*)10\.\d{4,9}/\S+\.t\d{3}", re.I)


def _covers(start, end, left, right):
    """True if a rule from start to end covers FULL_RULE of a table."""
    return min(end, right) - max(start, left) >= FULL_RULE * (right - left)


def split_notes(lines, rules):
    """(lines of a table, lines of the notes under it): notes_by_look. The
    table's own DOI alone on a line (OWN_DOI) and all under it are always
    notes, and the others are looked for without it. rules: joined_rules."""
    order = sorted(lines, key=lambda ln: -ln.bottom)
    own = next((k for k, ln in enumerate(order) if OWN_DOI.fullmatch(ln.text.strip())), 0)
    if not own:
        return notes_by_look(lines, rules)
    under = {id(ln) for ln in order[own:]}
    rows = [ln for ln in lines if id(ln) not in under]
    left, right = min(ln.left for ln in rows), max(ln.right for ln in rows)
    full = [y for a, y, c in rules if _covers(a, c, left, right) and order[own].bottom < y < order[0].bottom + 2]
    if len(full) > 3:
        # more lines than under the headings, over the notes and under them:
        # one under each row. Without the DOI, the last row would look like
        # notes under the line above it
        rest, notes = notes_by_look(lines, rules)
        if any(ln is order[own] for ln in notes):
            return rest, notes
        return rows, order[own:]
    rows, notes = notes_by_look(rows, rules)
    return rows, notes + order[own:]


def raised_mark(chars):
    """True if a line starts with a small letter or a number that is set
    higher than the capital after it: the mark of a note."""
    first = [(ch, bottom, top) for ch, _, bottom, _, top, _ in chars if not ch.isspace()][:2]
    if len(first) < 2:
        return False
    (mark, foot, _), (letter, bottom, top) = first
    return mark in "abcdefgh123456789" and letter.isupper() and foot > bottom + MARK_RAISED * (top - bottom)


def looks_like_note(line, over):
    """True if a line starts as a note does (starts_note, raised_mark). Its
    mark can be set as a line of its own: over, the line before it."""
    if starts_note(line.text) or raised_mark(line.chars):
        return True
    return len(over.text) <= 2 and over.bottom < line.top and (
        starts_note(over.text + " " + line.text) or raised_mark([*over.chars, *line.chars]))


def notes_by_look(lines, rules):
    """(lines of a table, lines of the notes under it). The notes are the
    last lines (is_note_line) that lie under the rule that closes the
    table (a rule over FULL_RULE of its width, with another above it and
    rows between the two; not when another closes it under the last line
    and more lines lie under this one than above it), or that are set
    smaller than the table (NOTE_SIZE), or that follow a line which starts
    as a note does (NOTE_START), alone at the table's left edge. Lines
    side by side are cells: then there are no notes.
    rules: joined_rules."""
    order = sorted(lines, key=lambda ln: -ln.bottom)
    n = len(order)
    if n < 3:
        return lines, []
    left, right = min(ln.left for ln in lines), max(ln.right for ln in lines)
    usual = sorted(ln.size for ln in lines)[n // 2]
    tail = n    # from here on all lines can be notes
    while tail > 2 and is_note_line(order[tail - 1]):
        tail -= 1
    cut = n
    while cut > tail and order[cut - 1].size <= NOTE_SIZE * usual:
        cut -= 1
    full = sorted(y for a, y, c in rules
                  if _covers(a, c, left, right) and y <= order[0].top + 2)
    closed = False      # a rule close under the last line
    for k, y in enumerate(full):
        first = next((m for m, ln in enumerate(order) if ln.top < y + 2), None)
        if first is None:   # nothing under this rule
            closed = closed or order[-1].bottom - y <= 2 * usual
            continue
        if closed and first < n - first:
            break       # the rule under the header
        # the rows between it and the next rule above: one row only is a
        # table with a rule under every row
        above = next((o for o in full[k + 1:] if any(y < ln.bottom and ln.top < o + 2 for ln in order[:first])), None)
        between = [ln for ln in order[:first] if above is not None and y < ln.bottom and ln.top < above + 2]
        closes = bool(between) and (max(ln.bottom for ln in between) - min(ln.bottom for ln in between)
                                    > 0.8 * usual)
        if first >= tail and closes and all(ln.top < y + 2 for ln in order[first:]):
            cut = min(cut, first)
        break
    # a note by its words, alone at the table's left edge
    for k in range(max(tail, RULED_LINES), cut):
        ln = order[k]
        if (looks_like_note(ln, order[k - 1]) and ln.left <= left + 2 * usual
                and not any(o is not ln and len(o.text) > NOTE_MARK
                            and o.bottom < (ln.top + ln.bottom) / 2 < o.top for o in order)):
            while k >= RULED_LINES and len(order[k - 1].text) <= 2 and order[k - 1].bottom < ln.top:
                k -= 1      # its mark ("a"), set as a line of its own
            cut = k
            break
    notes = order[cut:]
    beside = sum(
        b.top - a.bottom > 0.5 * b.size and min(len(a.text), len(b.text)) > NOTE_MARK
        for a, b in zip(notes, notes[1:]))
    if not notes or 2 * beside >= len(notes):
        return lines, []
    ids = {id(ln) for ln in notes}
    return [ln for ln in lines if id(ln) not in ids], notes


def words(chars):
    """[(text, left, right)] of the words among the characters of a line."""
    out = []
    for blank, group in groupby(chars, key=lambda c: c[0].isspace()):
        if not blank:
            group = list(group)
            out.append(("".join(c[0] for c in group), min(c[1] for c in group), max(c[3] for c in group)))
    return out


UPENDED = 3         # so many headings set up or down stand side by side over a table
SAME_HEADING = 1.25 # lines of one of them are at most so far apart (times the letter size)


def upended_headings(lines, angle):
    """Headings that run up or down over the columns of a table whose lines
    run at angle, as pieces (see table_cells): each in one line at the
    foot of the headings, as wide as it stands. Only UPENDED or more
    headings side by side with no row of the table beside or above them
    but a heading that starts lower than they do."""
    turned = [(ln, turn_box((ln.left, ln.bottom, ln.right, ln.top), angle)) for ln in lines]
    # the same text twice in one place (drawn twice to look bold) is one heading
    once = {(b, ln.text): ln for ln, b in turned if (ln.angle - angle) % 360 in SIDEWAYS and len(ln.text) > 1}
    up = [(b[0], b, ln) for (b, _), ln in sorted(once.items(), key=lambda item: item[0])]
    groups = []
    for x, b, ln in up:
        if groups and (x + b[2] - groups[-1][-1][1][0] - groups[-1][-1][1][2]) / 2 <= SAME_HEADING * ln.size:
            groups[-1].append((ln, b))
        else:
            groups.append([(ln, b)])
    if len(groups) < UPENDED:
        return []
    foot = min(b[1] for _, b, _ in up)
    size = min(ln.size for _, _, ln in up)
    rows = [b for ln, b in turned if ln.angle == angle]
    if len({round(b[1]) for b in rows if b[3] <= foot + size}) < 2:
        return []
    out = []
    for group in groups:
        if (group[0][0].angle - angle) % 360 == 90:     # it runs down: the first line is the right one
            group = group[::-1]
        out.append(dict(text=join_lines([ln.text for ln, _ in group]), left=min(b[0] for _, b in group),
                        bottom=foot, right=max(b[2] for _, b in group), top=foot + size))
    return out


def table_cells(lines, page_rules, textpage=None, page_fills=(), close=True, side=None):
    """Rows and columns of a table from its lines (table_grid). A table
    whose lines run up or down the page (a landscape table) is turned
    first, with its rules. close: look for columns set close to each other
    too (table_columns.cut_at_wide_spaces); not to tell whether lines are a table.
    side: the angle of its caption."""
    if textpage is not None:
        lines = with_raised_numbers(textpage, lines)
    angles = Counter(ln.angle for ln in lines)
    angle = angles.most_common(1)[0][0] if angles else 0
    if side is not None and (upended_headings(lines, side)
                             or side in SIDEWAYS and sum(ln.angle == side for ln in lines) > 1):
        angle = side        # a footer turned the other way can be a line for every letter
    # lines turned another way are not the table's (a page footer on a
    # page turned sideways), but for headings set up or down over the columns
    upended = upended_headings(lines, angle)
    lines = [ln for ln in lines if ln.angle == angle]
    if angle:
        turned = []
        for ln in lines:
            chars = [(c[0],) + turn_box(c[1:5], angle) + (c[5],) for c in ln.chars]
            t = Line(chars)
            t.angle = 0
            turned.append(t)
        lines = turned
        page_rules = [turn_box(r, angle) for r in page_rules]
        page_fills = [turn_box(f[:4], angle) + (f[4],) for f in page_fills]
    sides = [((a + c) / 2, b, t) for a, b, c, t in page_rules if t - b > c - a]
    page_rules = joined_rules(page_rules)
    # "(Continued)", "(continued on next page)": no row of the table
    goes_on = [ln for ln in lines if CONTINUES.fullmatch(ln.text.strip())
               and not any(o is not ln and o.bottom < (ln.top + ln.bottom) / 2 < o.top for o in lines)]
    if goes_on and len(goes_on) < len(lines):
        lines = [ln for ln in lines if ln not in goes_on]
    lines, notes = split_notes(lines, page_rules)
    pieces = []
    for ln in lines:
        spans = ln.block_spans(TABLE_GAP, table=True)
        for (t, l, b, r, tp), (a, z) in zip(ln.fragments(spans=spans), spans):
            piece = dict(text=t, left=l, bottom=b, right=r, top=tp)
            if close:
                piece["words"] = words(ln.chars[a:z + 1])
            if textpage is not None:
                letters = [c for c in ln.chars[a:z + 1] if c[0].isalnum() and c[5] >= 0]
                if letters:
                    piece["bold"] = (sum(char_bold(textpage, c[5]) for c in letters)
                                     >= BOLD_SHARE * len(letters))
            pieces.append(piece)
    if not pieces:
        return []
    pieces += upended
    left = min(p["left"] for p in pieces)
    right = max(p["right"] for p in pieces)
    top = max(p["top"] for p in pieces)
    bottom = min(p["bottom"] for p in pieces)
    width = max(right - left, 1.0)
    # the rule over the headings too, up to a letter's height above them:
    # it tells a first heading from the rest of the caption (caption_lines)
    over = top + max(2.0, median(ln.size for ln in lines))
    ys = [(y, (min(b, right) - max(a, left)) / width, a, b) for a, y, b in page_rules
          if bottom - 2 <= y <= over and min(b, right) - max(a, left) >= 0.3 * width]
    # shorter ones too: a rule under a heading over some columns
    ys += [(y, 0.0, a, b) for a, y, b in page_rules
           if bottom - 2 <= y <= top + 2 and 0 < min(b, right) - max(a, left) < 0.3 * width]
    sides = [s for s in sides if left - EDGE <= s[0] <= right + EDGE and s[1] < top and s[2] > bottom]
    return build(pieces, ys, [ln.text for ln in notes], page_fills, sides=sides)


# Tables without a caption on their page (option captionless_tables)
RULED_WIDTH = 0.3      # a rule this share of the page's text width or wider
RULED_LINES = 3        # at least this many lines between the rules
RULED_PROSE = 0.3      # at most this share of them running text
RULED_DOUBLE = 4       # points: two rules this close are one (a double rule)
RULED_LONG = 40        # two columns whose cells are this long (median) are running text
RULED_REFERENCES = 0.3  # a region with this share of reference-like lines is a reference list

# a line of a reference list: "12.", "[12]" at the start, a DOI, "et al."
# with a year, or a journal citation "2011; 37: 505" / "14(1):27"
REFERENCE_LINE = re.compile(r"^\[?\d{1,3}[.\]]\s|\bdoi\b|https?://|\bet al\b.*\b(19|20)\d\d\b"
                            r"|\b(19|20)\d\d\s*[;,]\s*\d+\s*[:(]|\d+\s*\(\d+\)\s*:\s*\d+",
                            re.IGNORECASE)

# A table is set in one size: small print or that of the running text. With
# a share of lines in small print between these, the rules enclose running
# text and a figure or a list
RULED_MIXED = (0.12, 0.98)
# Text in small print between rules, such as the funding and the interests of the authors:
RULED_ACROSS = 2 / 3   # its lines are in one piece, from the left end over this share of the width of all lines
ACROSS_WORDS = 4       # and have this many words of letters
RULED_TEXT = 0.55      # with this share of such lines, the rules enclose text
COPY_LINES = 10        # a caption that the page has twice is a copy when, in (at most) this many lines after it,
COPY_WORDS = 0.5       # more than this share of the words are the same
LETTER_WORD = re.compile(r"[^\W\d_]{2,}")
ABSTRACT_LINE = re.compile(r"^(A ?B ?S ?T ?R ?A ?C ?T|Abstract)$")    # in a box with it


def joined_rules(page_rules):
    """Horizontal rules as (left, y, right), segments at one height that
    touch joined (a rule drawn in one piece per column)."""
    joined = []
    for a, y, c in sorted((a, (b + t) / 2, c) for a, b, c, t in page_rules
                          if t - b <= RULE_HEIGHT):
        for r in joined:
            if abs(r[1] - y) <= 1 and a <= r[2] + 3:
                r[2] = max(r[2], c)
                break
        else:
            joined.append([a, y, c])
    return joined


def is_statement(text):
    """A line that starts with a back-matter label ("Conflict of Interest: The author ...")."""
    label, colon, rest = text.partition(":")
    return bool(colon and rest.strip()) and common_part(label) == "back_matter"


def is_text_between_rules(lines):
    """Whether the lines between rules are text, in letters of any size:
    most of them run in one piece from the left end over most of the width.
    The lines of a table are in pieces, or stand in one of its columns."""
    left = min(ln.left for ln in lines)
    width = max(ln.right for ln in lines) - left
    across = sum(ln.blocks == 1 and ln.left <= left + 2 * ln.size and ln.right - ln.left >= RULED_ACROSS * width
                 and len(LETTER_WORD.findall(ln.text)) >= ACROSS_WORDS for ln in lines)
    return across >= RULED_TEXT * len(lines)


def part_heading_line(line, body):
    """A line that names a part of the paper in letters larger than the
    running text: not a line of a table, also between its rules."""
    return line.size > 1.1 * body and common_part(line.text) in ("methods", "results", "discussion")


def headings_over(lines, free, ks, top):
    """The lines (of free) right over the top rule of a table without a
    caption, when its first row stands over that rule: in the letters of the
    lines ks of the table, in two pieces or more side by side."""
    size = median(lines[k].size for k in ks) if ks else 0
    over = [k for k in free if ks and top < (lines[k].top + lines[k].bottom) / 2 < top + 1.5 * size]
    if (not over or any(abs(lines[k].size - size) > 0.1 * size for k in over)
            or sum(lines[k].blocks for k in over) < 2):
        return []
    return over


# "(Table 1 continues on next page)": with the caption under its last part
GOES_ON = re.compile(r"\(?(e?table\s+\w+) continue[sd] on (?:the )?(?:next|following) page\)?", re.IGNORECASE)


def ruled_tables(page, lines, body, taken, repeated, textpage=None, page_rules=None,
                 page_fills=()):
    """Tables without a caption on the page, found by their rules: two or
    more horizontal rules, each at least RULED_WIDTH of the page's text
    width, with at least RULED_LINES lines between the top and the bottom
    one that were not taken by a captioned table or figure, at most
    RULED_PROSE of them running text, fewer than RULED_REFERENCES of
    them like a reference list (a reference list between rules must stay
    text, for the citations), and a grid of two or more columns and two
    or more body rows. A table is set in one letter size: not when the
    lines are partly small print and partly running text (RULED_MIXED: a
    figure or a list and the text around it). Not a box with an abstract
    (ABSTRACT_LINE) or a statement (is_statement: "Conflict of Interest:
    ..."). Not text in small print, such as the statements of the authors
    at the end of a paper (is_text_between_rules). Not a box ("Box 1": boxes stay running text), and
    not two columns of long cells (median >= RULED_LONG characters in
    both: a page of two-column text, such as the back matter, between
    rules). Not on the first page (title, authors and abstract
    boxes between rules). Rules close together (a header rule)
    belong to one table; a gap between rules that holds only running text
    ends it, and so does an empty gap. Rules that do not lie over each other,
    and lines beside the rules, are another column of the page. Returns a list of (line indices, cells); the label is set by
    read_layout (a table continued from an earlier page, or none)."""
    free = [k for k, ln in enumerate(lines) if k not in taken and not repeated(ln.text)]
    # numbers that stand on page after page show no table (the numbers at the
    # axes of figures do too), but they are cells of one that is there
    numbers = [k for k, ln in enumerate(lines) if k not in taken and repeated(ln.text) and number_cell(lines, k)]
    if len(free) < RULED_LINES:
        return []
    left = min(lines[k].left for k in free)
    right = max(lines[k].right for k in free)
    page_rules = rules_and_fills(page)[0] if page_rules is None else page_rules
    wide = sorted((r for r in joined_rules(page_rules) if r[2] - r[0] >= RULED_WIDTH * (right - left)),
                  key=lambda r: -r[1])
    # "(Table 1 continues on next page)" is the end of a table, as a rule is
    ends = [[left, lines[k].bottom - 1, right] for k in free if GOES_ON.fullmatch(lines[k].text.strip())]
    wide += ends
    wide.sort(key=lambda r: -r[1])
    if len(wide) < 2:
        return []

    def over(x0, x1, ks):
        return [k for k in ks if min(lines[k].right, x1) - max(lines[k].left, x0)
                > 0.5 * (lines[k].right - lines[k].left)]

    def between(top, bottom, x0, x1, free=free):
        return over(x0, x1, [k for k in free if bottom < (lines[k].top + lines[k].bottom) / 2 < top])

    out, done = [], set()       # done: the rules of the tables before, but for the last of each
    for i in range(len(wide) - 1):
        if i in done:
            continue
        j, (x0, _, x1) = i, wide[i]
        # extend down while the band to the next rule is not running text
        for n in range(i + 1, len(wide)):
            a, y, b = wide[n]
            if min(b, x1) <= max(a, x0):
                continue        # a rule of the other column
            a, b = min(a, x0), max(b, x1)
            band = between(wide[j][1], y, a, b)
            # an empty gap between rules (not a double rule) ends the table
            if not band and wide[j][1] - y > RULED_DOUBLE:
                break
            if band and sum(is_prose(lines[k], body) for k in band) > RULED_PROSE * len(band):
                break
            done.add(j)
            j, x0, x1 = n, a, b
        if j > i:
            ks = between(wide[i][1], wide[j][1], x0, x1)
            if wide[j] in ends:
                ks = headings_over(lines, over(x0, x1, free), ks, wide[i][1]) + ks
            prose = sum(is_prose(lines[k], body) for k in ks)
            refs = sum(bool(REFERENCE_LINE.search(lines[k].text)) for k in ks)
            small = sum(lines[k].size < PROSE_SIZE * body for k in ks)
            if (len(ks) >= RULED_LINES and prose <= RULED_PROSE * len(ks)
                    and not RULED_MIXED[0] * len(ks) < small < RULED_MIXED[1] * len(ks)
                    and refs < RULED_REFERENCES * len(ks)
                    and not any(BOX_START.match(lines[k].text) or ABSTRACT_LINE.match(lines[k].text)
                                or is_statement(lines[k].text) for k in ks)
                    and not is_text_between_rules([lines[k] for k in ks])):
                cells = table_cells([lines[k] for k in ks], page_rules, textpage, page_fills, close=False)
                cols = sorted({c["col"] for c in cells})
                body_rows = {c["row"] for c in cells if c["role"] == "body"}

                def median_length(col):
                    n = sorted(len(c["text"]) for c in cells if c["col"] == col)
                    return n[len(n) // 2] if n else 0
                text_columns = len(cols) == 2 and all(median_length(c) >= RULED_LONG for c in cols)
                if len(cols) >= 2 and len(body_rows) >= 2 and not text_columns:
                    if any(part_heading_line(lines[k], body) for k in ks):
                        ks = [k for k in ks if not part_heading_line(lines[k], body)]
                    ks = sorted(ks + between(wide[i][1], wide[j][1], x0, x1, numbers))
                    out.append((ks, table_cells([lines[k] for k in ks], page_rules, textpage, page_fills)))
    return out


BARE_NUMBER = re.compile(r"\d+")
PAGE_EDGE = 3    # a number alone on one of this many first or last lines may be the page number


def number_cell(lines, k):
    """Whether line k is a number alone inside the page: a cell, where a
    repeated number at the page's edge is the page number."""
    return bool(BARE_NUMBER.fullmatch(lines[k].text.strip())) and PAGE_EDGE <= k < len(lines) - PAGE_EDGE


def outside_text(lines, k, repeated):
    """Whether line k is a running header or footer or a page number."""
    return repeated(lines[k].text) and not number_cell(lines, k)


def headings_again(lines, k, end, repeated):
    """Whether the repeated line k is the first line of a table and not a
    running head or foot: it comes right after the caption (which ends at
    end), in several pieces, and another line follows close below."""
    if k != end or lines[k].blocks < 2 or k + 1 >= len(lines) or repeated(lines[k + 1].text):
        return False
    return all(-OVERLAP * low.size <= up.bottom - low.top <= 2 * low.size
               for up, low in zip(lines[k - 1:], lines[k:k + 2]))


ABOVE_GAP = 3.0   # a table above its caption is at most this many text heights from it


def is_grid(cells):
    """Whether cells are a table: two rows and two columns or more."""
    return (len({c["row"] for c in cells if c["role"] != "note"}) >= 2
            and len({c["col"] for c in cells}) >= 2)


def block_grid(lines, *page):
    """The cells of lines that may be a table (page: as in table_cells), or
    []. Close columns alone do not make a table: a list has them, too."""
    return table_cells(lines, *page) if is_grid(table_cells(lines, *page, close=False)) else []


def release_lines(lines, tables, taken):
    """Take lines out of a table whose caption is not theirs: they lie
    above it, and the caption of another table without a table below it
    is nearer (a file that gives the caption of Table 2 before the rows
    of Table 1, set above their captions). Returns [(table, line index)]."""
    index = {id(ln): k for k, ln in enumerate(lines)}

    def over(ln, fl):
        return ln.bottom >= fl["top"] - OVERLAP * ln.size and ln.right > fl["left"] and ln.left < fl["right"]
    out = []
    for fl in tables:
        keep = []
        for ln in fl["table_lines"]:
            near = [o for o in tables if over(ln, o)]
            owner = max(near, key=lambda o: o["top"]) if over(ln, fl) else fl
            if owner is fl or any(not over(o, owner) for o in owner["table_lines"]):
                keep.append(ln)
            else:
                k = index[id(ln)]
                taken.discard(k)
                out.append((fl, k))
        if len(keep) < len(fl["table_lines"]):
            fl["table_lines"] = keep
            fl["lines"] = [ln.text for ln in keep]
    return out


def lines_beside(lines, tables):
    """Two tables side by side, in the columns of a page, whose captions
    come one after the other in the file, or the second one last: the
    first has the lines of both and the second none. The lines under the
    caption of the second go to it, when no line of the first lies in both columns."""
    for fl in tables:
        for o in tables:
            if fl["table_lines"] or o is fl or lines[fl["at"]].angle or lines[o["at"]].angle:
                continue
            left, right = sorted((fl, o), key=lambda f: f["left"])
            size = lines[fl["at"]].size
            edge = right["left"] - size
            if left["right"] > edge or any(ln.left < edge < ln.right for ln in o["table_lines"]):
                continue
            own = [ln for ln in o["table_lines"] if (ln.left >= edge) == (fl is right) and ln.top <= fl["bottom"] + size]
            rest = [ln for ln in o["table_lines"] if ln not in own]
            if not own:
                continue
            fl["table_lines"], o["table_lines"] = own, rest
            fl["lines"], o["lines"] = [ln.text for ln in own], [ln.text for ln in rest]


def lines_by_place(lines, up, tables, taken, body):
    """Put right the lines that the order of the file gave to a table but
    that lie outside it on the page. A table lies under its caption when
    at least as many of its lines do. Then:
    - a line at the height of a line of the caption, right beside it, is
      the rest of that line (the end of a caption cut at a sign);
    - a line above the caption is no part of the table. A small line
      above all others of the page is a running head. Another one (the
      text of another column, the notes of the table above) goes to the
      table above when it lies in it or right under it, else back to the
      running text.
    up: the lines turned (upright); body: the size of the running text.
    Changes tables and taken."""
    index = {id(ln): k for k, ln in enumerate(lines)}
    above = []      # (table, line) of the lines above their caption
    for fl in tables:
        own = [index[id(ln)] for ln in fl["table_lines"]]
        head = [up[k] for k in range(fl["at"], fl["end"])]
        if fl.get("own_side") or any(up[k].angle != head[0].angle for k in own):
            continue
        top, size = max(ln.top for ln in head), max(ln.size for ln in head)
        gone = {k for k in own if up[k].bottom >= top - OVERLAP * size}
        if len(own) - len(gone) < max(2, len(gone)):
            continue
        above += [(fl, k) for k in sorted(gone)]
        texts = []
        for n, cap in enumerate(head):
            texts.append(lines[fl["at"] + n].text)
            end = cap.right
            for k in sorted(set(own) - gone, key=lambda k: up[k].left):
                ln = up[k]
                if (cap.bottom < (ln.top + ln.bottom) / 2 < cap.top
                        and -0.5 * size <= ln.left - end <= GAP * size):
                    texts.append(lines[k].text)
                    gone.add(k)
                    end = max(end, ln.right)
        if len(texts) > len(head):
            fl["caption"] = join_lines(texts)
        fl["table_lines"] = [ln for ln in fl["table_lines"] if index[id(ln)] not in gone]
        fl["lines"] = [ln.text for ln in fl["table_lines"]]
    moved = {k for _, k in above}
    highest = {}    # angle -> the top of the highest line
    for k, ln in enumerate(up):
        if k not in moved:
            highest[ln.angle] = max(ln.top, highest.get(ln.angle, ln.top))
    for fl, k in above:
        ln = up[k]
        near = [o for o in tables if o is not fl and o["table_lines"] and not o.get("own_side")
                and o["top"] >= ln.top and ln.angle == 0
                and min(q.left for q in o["table_lines"]) < ln.right
                and max(q.right for q in o["table_lines"]) > ln.left
                and min(q.bottom for q in o["table_lines"]) - ln.top <= ABOVE_GAP * ln.size]
        if near:
            owner = min(near, key=lambda o: o["top"])
            owner["table_lines"].append(lines[k])
            owner["lines"].append(lines[k].text)
        elif ln.size >= PROSE_SIZE * body or ln.top < highest.get(ln.angle, ln.top):
            taken.discard(k)


FRAME_EDGE = 3.0    # points: the rules of one table start and end within this
CUT_EDGE = 2.0      # points: a rule less than this below the last line closes the table
CUT_GAP = 5.0       # x the text height: the next rule lower than this shows rows that were not read
FRAME_GAP = 4.0     # x the text height: an empty space between two rules ends the table
CELLS_SHARE = 0.5   # share of the letters of a table that are in lines cut into cells
UNDER_SHARE = 0.8   # share of the lines between two rules that start where a cell above does
START_OFF = 0.3     # ... at most this many text heights off
SAME_LETTERS = 1.1  # ... and in letters at most this many times as large
TEXT_LINES = 6      # so many lines in a row that are not cut into cells are running text


def lines_between_rules(lines, up, tables, taken, body, repeated, rules):
    """Add to a table the lines between its rules that the reading of its
    lines left out, because rows in letters as large as the running text
    look like it (text_resumes). The rules of a table have the same left
    and right ends (FRAME_EDGE); the first is the highest one under the
    caption that reaches over the table's first lines. From the caption
    down to each next such rule, the lines are the table's when no
    caption and no line of another table is among them and they are cells
    (are_cells) or start where the cells above them do (under_columns); else
    the table ends. A few whole lines between two rules (headings of groups,
    a row with one long cell) are the table's when cells follow, or when they
    are the last ones and in small letters (notes). A line that repeated
    takes for a running head ("Total 120 100.0" in table after table) is the
    table's with others between the same rules, not alone. A table that the
    page holds twice (printed_over) stays as it is.
    rules: joined_rules. Changes tables and taken."""
    captions = caption_lines(up, body) | {k for fl in tables for k in range(fl["at"], fl["end"])}
    for fl in tables:
        head = lines[fl["at"]:fl["end"]]
        if fl.get("own_side") or any(ln.angle for ln in head):
            continue
        size = max(ln.size for ln in head)
        own = [ln for ln in fl["table_lines"] if ln.top < fl["bottom"] + size]
        if not own:
            continue
        left, right = min(ln.left for ln in own), max(ln.right for ln in own)
        under = sorted((r for r in rules if r[1] < fl["bottom"] + size / 2
                        and r[0] <= left + size and r[2] >= right - size), key=lambda r: -r[1])
        if not under:
            continue
        x0, _, x1 = under[0]
        frame = [r[1] for r in under if abs(r[0] - x0) <= FRAME_EDGE and abs(r[2] - x1) <= FRAME_EDGE]
        others = {id(ln) for o in tables if o is not fl for ln in o["table_lines"]}
        added, few = [], []     # few: some whole lines, the table's when more rows follow
        for top, low in zip([fl["bottom"]] + frame, frame):
            band = [k for k, ln in enumerate(lines) if low < (ln.top + ln.bottom) / 2 < min(top, fl["bottom"])
                    and x0 <= (ln.left + ln.right) / 2 <= x1 and ln.angle == 0
                    and any(ch.isalnum() for ch in ln.text)]
            if all(repeated(lines[k].text) and not number_cell(lines, k) for k in band):
                if top - low > FRAME_GAP * size:
                    break
                continue
            if any(k in captions or id(lines[k]) in others for k in band):
                break
            if are_cells([lines[k] for k in band]) or under_columns([lines[k] for k in band], own):
                added += [k for k in few + band if k not in taken]
                few = []
            elif len(band) < TEXT_LINES:
                few += band
            else:
                break
        if added and all(lines[k].size < PROSE_SIZE * body for k in few):
            added += [k for k in few if k not in taken]     # notes under the last rows
        if any(printed_over(lines[k], ln) for k in added for ln in fl["table_lines"]):
            continue        # the page holds the table twice
        if added:
            own = {id(ln) for ln in fl["table_lines"]} | {id(lines[k]) for k in added}
            fl["table_lines"] = [ln for ln in lines if id(ln) in own]
            fl["lines"] = [ln.text for ln in fl["table_lines"]]
            taken.update(added)


def is_box_text(line, body):
    """Whether a line inside a drawing is running text (is_prose), with
    BOX_WORDS words in small letters and more small letters than other
    signs: not the labels and numbers of a flow chart."""
    text = line.text.replace(" ", "")
    return (is_prose(line, body) and len(re.findall(r"\b[a-z]{2,}\b", line.text)) >= BOX_WORDS
            and 2 * sum(ch.islower() for ch in text) >= len(text))


def rules_go_on(lines, rows, low, cells, rules):
    """Whether a table (rows: its lines, low: where it ends) with one row
    of body cells or none seems to end too early: below it and above the
    next caption are rules with the same ends as one of its own (FRAME_EDGE)
    and lines before them. The first one is more than CUT_GAP text heights
    away (a near one may close the table), or lines stand in two or more of
    the spaces between the rules: the table has one after each row. The
    lines of a table turned sideways do not lie between such rules."""
    if len({c["row"] for c in cells if c["role"] == "body"}) > 1 or not rows or rows[0].angle in SIDEWAYS:
        return False
    size = max(ln.size for ln in rows)
    left, right = min(ln.left for ln in rows), max(ln.right for ln in rows)
    full = [r for r in rules if r[0] <= left + size and r[2] >= right - size]
    # (not one far above it, of another table or the head of the page)
    top = max(ln.top for ln in rows) + CUT_GAP * size
    own = [r for r in full if low - CUT_EDGE <= r[1] <= top]
    others = [ln for ln in lines if ln.bottom < low and left <= (ln.left + ln.right) / 2 <= right]
    end = max((ln.top for ln in others if CAPTION_START.match(ln.text)), default=0)
    below = sorted((r[1] for r in full if end < r[1] < low - CUT_EDGE
                    and any(abs(r[0] - o[0]) <= FRAME_EDGE and abs(r[2] - o[2]) <= FRAME_EDGE for o in own)), reverse=True)
    filled = sum(any(b < ln.bottom < a for ln in others) for a, b in zip([low, *below], below))
    return filled > 1 or filled == 1 and low - below[0] > CUT_GAP * size


def under_columns(lines, rows):
    """Whether lines start where the cells of the first of the rows with
    several cells do: UNDER_SHARE of them at one of its left edges, and
    more than one edge used (long texts beside each other, which are_cells
    takes for running text). Lines in larger letters than the rows are the
    running text beside or under the table."""
    if max(ln.size for ln in lines) > SAME_LETTERS * max(ln.size for ln in rows):
        return False
    edges = next((cells for cells in map(cell_starts, rows) if len(cells) > 1), None)
    if not edges:
        return False
    nearest = [min(edges, key=lambda x: abs(x - ln.left)) for ln in lines]
    at_edge = [x for x, ln in zip(nearest, lines) if abs(x - ln.left) <= START_OFF * ln.size]
    return len(set(at_edge)) > 1 and len(at_edge) >= UNDER_SHARE * len(lines)


def cell_starts(line):
    """The left edges of the pieces of a line between its wide gaps."""
    ink = [c for c in line.chars if not c[0].isspace()]
    return [c[1] for c in ink[:1]] + [b[1] for a, b in zip(ink, ink[1:]) if b[1] - a[3] > TABLE_GAP * line.size]


def printed_over(a, b):
    """Whether two lines stand on the same place of the page."""
    return (min(a.top, b.top) - max(a.bottom, b.bottom) > 0.5 * min(a.top - a.bottom, b.top - b.bottom)
            and min(a.right, b.right) - max(a.left, b.left) > 0.5 * min(a.right - a.left, b.right - b.left))


def in_cells(lines):
    """For each of the lines: whether it is cut into cells (is_cut), or
    stands beside one that is or beside a short piece of text."""
    cuts = [is_cut(ln) for ln in lines]
    return [cut or any(o is not ln and o.bottom < (ln.top + ln.bottom) / 2 < o.top
                       and (other or min(len(o.text), len(ln.text)) < PROSE_LENGTH)
                       for o, other in zip(lines, cuts)) for ln, cut in zip(lines, cuts)]


def is_cut(line):
    """Whether a line has several cells: it is in several blocks, most of
    its words are numbers, or a gap in it is much wider than its spaces
    usually are."""
    words = line.text.split()
    if line.blocks > 1 or 2 * sum(any(ch.isdigit() for ch in w) for w in words) >= len(words) > 1:
        return True
    ink = [c for c in line.chars if not c[0].isspace()]
    gaps = sorted(b[1] - a[3] for a, b in zip(ink, ink[1:]) if b[1] - a[3] > 0.15 * line.size)
    return bool(gaps) and gaps[-1] > max(TABLE_GAP * line.size, 2 * gaps[len(gaps) // 2])


def are_cells(lines):
    """Whether lines are a table and not running text: at least
    CELLS_SHARE of their letters are in lines cut into cells (in_cells),
    and never TEXT_LINES lines in a row are not."""
    cells = in_cells(lines)
    whole = max((len(list(run)) for cut, run in groupby(cells) if not cut), default=0)
    letters = [len(ln.text) for ln in lines]
    return (whole < TEXT_LINES
            and sum(n for n, cut in zip(letters, cells) if cut) >= CELLS_SHARE * max(sum(letters), 1))


SMALL_SHARE = 0.9   # of the letters of a table without a rule or caption to show it


def small_print(lines, ks, body):
    """Whether the lines ks are set in letters smaller than the running
    text (SMALL_SHARE of their letters), as nine in ten table lines are."""
    total = sum(len(lines[k].text) for k in ks)
    small = sum(len(lines[k].text) for k in ks if lines[k].size < PROSE_SIZE * body)
    return total > 0 and small >= SMALL_SHARE * total


def small_block(lines, top, taken, body, repeated, is_heading_text, sides=None):
    """The lines from the height top down to the first line of running
    text, caption, heading or statement, when they are small print; else
    []. By position, not in the order of the file (a file may give a
    table's rows before its caption). sides: (left, right), only lines
    that reach between them count."""
    free = [k for k, ln in enumerate(lines)
            if k not in taken and not outside_text(lines, k, repeated) and (ln.top + ln.bottom) / 2 < top
            and (sides is None or (ln.right > sides[0] and ln.left < sides[1]))]
    ends = [lines[k].top for k in free
            if is_prose(lines[k], body) or is_section_heading(lines[k], body)
            or BOX_START.match(lines[k].text) or caption_label(lines[k], body)
            or (lines[k].size >= PROSE_SIZE * body and is_heading_text(lines[k].text))
            or statement_starts(lines, k)]
    low = max(ends, default=float("-inf"))
    block = [k for k in free if (lines[k].top + lines[k].bottom) / 2 > low]
    refs = sum(bool(REFERENCE_LINE.search(lines[k].text)) for k in block)
    if (len(block) < RULED_LINES or not small_print(lines, block, body)
            or refs >= RULED_REFERENCES * len(block)):
        return []
    return block


def caption_lines(lines, body):
    """The indices of the lines of all captions of a page."""
    return {i for k in range(len(lines)) if is_caption(lines, k, body) for i in range(k, caption_end(lines, k, body))}


def lines_above(lines, fl, taken, body, repeated, is_heading_text, gap=ABOVE_GAP):
    """The indices of the lines of a table set above its caption (as in
    Scientific Reports): from the caption (fl) up to the running text, a
    heading or another caption, in the columns of the caption."""
    left, right = fl["left"], fl["right"]
    out, low = [], fl["top"]
    captions = caption_lines(lines, body)
    for k in sorted(range(len(lines)), key=lambda k: lines[k].bottom):
        ln = lines[k]
        if (k in taken or outside_text(lines, k, repeated) or ln.bottom < fl["top"] - OVERLAP * ln.size
                or ln.right <= left or ln.left >= right):
            if k in taken and ln.bottom > fl["top"] and ln.right > left and ln.left < right:
                break  # another table or figure
            continue
        if (is_prose(ln, body) or k in captions or is_section_heading(ln, body)
                or is_heading_text(ln.text) or ln.bottom - low > gap * max(ln.size, 1.0)):
            break
        out.append(k)
        low = max(low, ln.top)
        left, right = min(left, ln.left), max(right, ln.right)
    return sorted(out)


def caption_between(lines, fl, body):
    """Whether another caption stands between the caption of a table (fl)
    and one of the lines above it that follow it in the file."""
    high = max(ln.top for ln in fl["table_lines"])
    return any(fl["top"] < ln.bottom and ln.top < high and is_caption(lines, k, body)
               for k, ln in enumerate(lines))


SIDE_GAP = 4.0      # x the text height: from the caption to its table, in a paper with captions below
RULE_OVER = 0.7     # a rule over this share of a table's width belongs to it
SIDE_ROWS = 3       # rows of small lines next to a caption that show the side of its table


def within_rules(lines, above, fl, taken, body, repeated, rules):
    """above (the lines of a table over its caption) with the other small
    lines between the outer rules of the table: a first column or a
    header that does not reach over the caption."""
    if not above:
        return above
    top, size = max(lines[k].top for k in above), max(lines[above[0]].size, 1.0)
    left, right = min(lines[k].left for k in above), max(lines[k].right for k in above)
    own = [r for r in rules if r[0] < right and r[2] > left and r[2] - r[0] >= RULE_OVER * (right - left)
           and fl["top"] - size <= r[1]]
    # the caption of the next table up the page is the end
    limit = min((lines[k].bottom for k in caption_lines(lines, body) if lines[k].bottom > fl["top"]
                 and lines[k].right > left and lines[k].left < right), default=float("inf"))
    for r in sorted(own, key=lambda r: r[1]):    # up from the caption, over a header of a few lines
        if r[1] - top <= SIDE_GAP * size and r[1] < limit:
            top = max(top, r[1])
    left, right = min([left] + [r[0] for r in own if r[1] <= top + 1]), max(
        [right] + [r[2] for r in own if r[1] <= top + 1])
    more = [k for k, ln in enumerate(lines) if k not in taken and k not in above
            and not outside_text(lines, k, repeated) and not is_prose(ln, body)
            and fl["top"] < (ln.top + ln.bottom) / 2 < top
            and left - size <= ln.left and ln.right <= right + size]
    return sorted(list(above) + more)


SAME_END = 2.0      # points: rules of one table end at the same place
LARGER_LETTERS = 1.2        # x the letters of the caption: a heading, no cell


def ruled_above(up, at, taken, repeated, rules):
    """The indices of the lines between the rules of a table whose caption
    (line at) stands right under its last rule: up to the highest rule with
    the same two ends, as long as no caption, no heading in larger letters and no wide gap without a line
    stands between two of them. Only lines over the width of the rules count:
    beside the table, the running text of the other column may stand. The
    rules are the evidence, so the letters may have the size of the running
    text. up, rules: turned upright (upright)."""
    caption, size = up[at], max(up[at].size, 1.0)
    free = [k for k, ln in enumerate(up) if k != at and ln.angle == caption.angle
            and not outside_text(up, k, repeated)]

    def between(low, high):
        return [k for k in free if low < (up[k].top + up[k].bottom) / 2 < high
                and up[k].right > left and up[k].left < right]
    over = sorted((r for r in rules if r[1] >= caption.top - OVERLAP * size
                   and r[0] < caption.right and r[2] > caption.left), key=lambda r: r[1])
    if not over:
        return []
    left, low, right = over[0]
    if low - caption.top > SIDE_GAP * size or between(caption.top, low):
        return []
    out, high = [], low
    for x0, y, x1 in over[1:]:
        if abs(x0 - left) > SAME_END or abs(x1 - right) > SAME_END:
            continue
        band = between(high, y)
        if (not band and y - high > RULED_DOUBLE or any(k in taken for k in band)
                or any(CAPTION_START.match(up[k].text) for k in band)
                # a line that goes on beside the table, a heading: the rules part the sections of the running text
                or any(up[k].left < left - size or up[k].right > right + size or up[k].size > LARGER_LETTERS * size
                       for k in band)):
            break
        out, high = out + band, y
    return sorted(out)


def rows_below(lines, fl, body, is_heading_text):
    """The number of rows of the lines below a caption, down to the
    running text, a heading, another caption or a wide gap."""
    left, right, low, rows = fl["left"], fl["right"], fl["bottom"], 0
    for ln in sorted(lines, key=lambda o: -o.top):
        if ln.top > fl["bottom"] + OVERLAP * ln.size or ln.right <= left or ln.left >= right:
            continue
        if (is_prose(ln, body) or is_section_heading(ln, body) or caption_label(ln, body)
                or is_heading_text(ln.text) or low - ln.top > ABOVE_GAP * max(ln.size, 1.0)):
            break
        if ln.bottom < low - 0.5 * ln.size or not rows:
            rows += 1
        low = min(low, ln.bottom)
    return rows


def captions_below(all_lines, body, repeated, is_heading_text):
    """Whether this paper sets the captions of its tables below them
    (Scientific Reports, Cureus): most of the captions that have small
    lines on one side only have them above."""
    votes = {"above": 0, "below": 0}
    for lines in all_lines[1:]:
        for k, ln in enumerate(lines):
            if ln.angle in SIDEWAYS or repeated(ln.text) or is_caption(lines, k, body) != "table":
                continue
            end = caption_end(lines, k, body)
            fl = {"top": ln.top, "bottom": lines[end - 1].bottom, "left": min(o.left for o in lines[k:end]),
                  "right": max(o.right for o in lines[k:end])}
            up = lines_above(lines, fl, set(range(k, end)), body, repeated, is_heading_text, SIDE_GAP)
            up = len({round(lines[i].bottom / max(lines[i].size, 1.0)) for i in up})
            down = rows_below([o for i, o in enumerate(lines) if not k <= i < end and not repeated(o.text)],
                              fl, body, is_heading_text)
            if (up >= SIDE_ROWS) != (down >= SIDE_ROWS):
                votes["above" if down >= SIDE_ROWS else "below"] += 1
    return votes["below"] > votes["above"]


# "(Continued)", "(Continues)", "Continued on the next page": no part of the table
CONTINUES = re.compile(r"\(?(?:table \S+ )?continue[sd]\b.{0,20}\)?|\(?(to be )?cont\.?\)?", re.IGNORECASE)


def sideways_block(lines, up, at, taken, repeated):
    """The indices of the lines of a table printed sideways, whose caption
    is line at: the lines that run the same way, below it (seen along the
    text) up to the next caption. By position: on such a page the caption
    can be the last line of the file. up: the lines turned (upright)."""
    caption = up[at]
    if caption.angle not in SIDEWAYS:
        return []
    middle = {k: (ln.top + ln.bottom) / 2 for k, ln in enumerate(up) if ln.angle == caption.angle}
    low = max((m for k, m in middle.items() if m < caption.bottom and CAPTION_START.match(lines[k].text)),
              default=float("-inf"))
    return [k for k, m in middle.items() if low < m < caption.bottom
            and k not in taken and not outside_text(lines, k, repeated)]


def sideways_page(lines, up, taken, repeated):
    """The lines (indices) of a page turned sideways: those of a table that
    goes on over it, when most lines of the page run up or down and none of
    them is a caption. up: the lines turned (upright)."""
    free = [k for k in range(len(lines)) if not outside_text(lines, k, repeated)]
    side = Counter(lines[k].angle for k in free).most_common(1)[0][0] if free else 0
    if side not in SIDEWAYS or any(CAPTION_START.match(up[k].text) for k in free if lines[k].angle == side):
        return []
    return [k for k in free if lines[k].angle == side and k not in taken]


class Sheet:
    """What shows the tables of a page besides its lines: rules, coloured
    bands and tagged tables (each read once, when it is first asked for),
    and the grids made with them.
    chars and tagged: the page's characters (pdf_doc.PageChars; bold
    pieces, tags) and whether the PDF is tagged.
    An error in making the cells of a table is a fault of the tool. It is
    kept in errors, and the table has no cells (or those from positions):
    the paper is read all the same."""

    def __init__(self, page, lines, chars=None, tagged=False):
        self.errors = []
        self.page, self.lines, self.chars = page, lines, chars
        self.tagged = tagged and chars is not None
        self.textpage = chars.textpage if chars is not None else None

    def attempt(self, default, make, *args, **options):
        """make(*args, **options), or default when it fails."""
        try:
            return make(*args, **options)
        except Exception as e:                       # noqa: BLE001
            self.errors.append(e)
            return default

    @cached_property
    def drawn(self):
        """(rules, coloured bands) of the page."""
        return rules_and_fills(self.page)

    @cached_property
    def drawings(self):
        """Boxes of the larger drawings and pictures of the page (drawings)."""
        return drawings(self.page)

    @cached_property
    def shown(self):
        """The same as they are seen on the page (pdf_boxes.shapes)."""
        return joined_drawings(shapes(self.page, PAGE_SHARE), *self.page.get_size())

    @cached_property
    def tags(self):
        """(tagged tables of the page, marked-content id of each character)."""
        tables = self.attempt([], tagged_tables, self.page) if self.tagged else []
        return tables, self.chars.mcids if tables else []

    @cached_property
    def tag_ids(self):
        return tagged_ids(*self.tags, self.lines)

    def grid(self, lines, side=None):
        """The cells of the lines of a table. side: see table_cells."""
        rules, fills = self.drawn
        return self.attempt([], table_cells, lines, rules, self.textpage, fills, side=side)

    def block_grid(self, lines):
        """The cells of lines that may be a table, or []."""
        rules, fills = self.drawn
        return self.attempt([], block_grid, lines, rules, self.textpage, fills)

    def better_grid(self, lines, cells, later=False):
        """The cells of the tagged table that holds the lines, when they are
        better than cells (cells_from_tags); else cells."""
        tables, mcid_of = self.tags
        if tables and self.textpage is not None:
            lines = with_raised_numbers(self.textpage, lines)
        return (self.attempt(None, cells_from_tags, lines, tables, mcid_of, cells, later)
                if tables else None) or cells


def words_in_any_order(lines):
    return Counter(re.findall(r"\w+", unicodedata.normalize("NFKC", " ".join(ln.text for ln in lines)).lower()))


def is_copy(words, others):
    """Are the words after a caption those after the same caption elsewhere on
    the page? Some PDFs hold the page of the manuscript, unseen, under the
    printed one, a few lines higher or lower. Another part of a table has
    other rows."""
    return sum((words & others).values()) > COPY_WORDS * min(sum(words.values()), sum(others.values()))


class FloatFinder:
    """The tables and figures of one page (find_floats): taken holds the
    indices of the lines that leave the running text, floats what was found."""

    def __init__(self, sheet, body, repeated, is_heading_text, below_table):
        self.sheet, self.lines = sheet, sheet.lines
        self.up = [upright(ln) for ln in self.lines]    # the rules for captions and text look along the line
        self.body, self.repeated, self.is_heading_text = body, repeated, is_heading_text
        self.below_table = below_table
        self.taken, self.floats = set(), []
        self.in_figures = set()     # the lines of taken that are text in or beside a drawing

    def pick(self, ks):
        return [self.lines[k] for k in ks]

    # captions, and the lines that follow them

    def read_captions(self):
        """The captions of the page, each table with the lines after its caption."""
        lines, k, after = self.lines, 0, []
        while k < len(lines):
            kind = None if self.repeated(lines[k].text) else is_caption(self.up, k, self.body)
            if not kind:
                k += 1
                continue
            end = self.end_of_caption(k, kind)
            self.taken.update(range(k, end))
            words = words_in_any_order(takewhile(lambda ln, name=lines[k].text: ln.text != name, lines[end:end + COPY_LINES]))
            if any(f["label"] == lines[k].text and f["left"] < lines[k].right and lines[k].left < f["right"]
                   and (f["bottom"] < lines[k].top and lines[k].bottom < f["top"] or is_copy(words, other))
                   for f, other in zip(self.floats, after)):
                # the same caption twice (a shadow, an overprint, or the
                # manuscript under the printed page): one is enough
                k = end
                continue
            after.append(words)
            fl = {"kind": kind, "label": lines[k].text, "at": k, "end": end,
                  "caption": join_lines(ln.text for ln in lines[k:end]), "lines": [],
                  "top": lines[k].top, "bottom": lines[end - 1].bottom,
                  "left": min(ln.left for ln in lines[k:end]),
                  "right": max(ln.right for ln in lines[k:end])}
            self.floats.append(fl)
            if kind == "table":
                end = self.take_rows(fl)
                if self.below_table and lines[k].angle not in SIDEWAYS and self.take_rows_above(fl, end):
                    end = fl["end"]
            k = end

    def end_of_caption(self, k, kind):
        end = caption_end(self.up, k, self.body)
        if kind == "figure":
            return lone_legend(self.up, k, end, self.repeated)
        if kind == "table":
            angle = self.up[k].angle
            rules = self.sheet.drawn[0]
            if angle in SIDEWAYS:
                rules = [turn_box(r, angle) for r in rules]
            end = caption_to_rule(self.up, k, end, joined_rules(rules))
        return end

    def take_rows(self, fl):
        """Give a table the lines after its caption, up to the running text,
        a heading or the next caption. Returns the index of that line."""
        lines, up, body = self.lines, self.up, self.body
        rows = fl["table_lines"] = []
        long_lines = False
        j = fl["end"]
        while j < len(lines):
            ln = lines[j]
            if (self.repeated(ln.text) and not number_cell(lines, j)
                    and not headings_again(lines, j, fl["end"], self.repeated)):
                # a running head, or the page number; a number inside
                # the page is a cell set on a line of its own, and the
                # same column headings may stand in table after table
                j += 1
                continue
            # running text is not set up or down the page
            sideways = ln.angle in SIDEWAYS and lines[fl["at"]].angle == ln.angle
            heading = ((ln.text[:1].isupper() or ln.text[:1].isdigit())  # "3 RESULTS"
                       and ln.size >= PROSE_SIZE * body
                       and self.is_heading_text(ln.text))
            if (is_caption(up, j, body) or heading or BOX_START.match(ln.text)
                    or (not sideways and is_section_heading(up[j], body))
                    or statement_starts(up, j)
                    or long_lines and apart(rows, ln)):
                break
            if (not sideways and text_resumes(up, j, body)
                    and not same_tagged_table(rows, ln, self.sheet.tag_ids if self.sheet.tagged else None)):
                if not table_letters(rows, ln, body) or apart(rows, ln):
                    for _ in range(heading_over_text(rows, ln, body)):
                        # the heading of the text that starts here is no row of the table
                        fl["lines"].pop()
                        self.taken.discard(lines.index(rows.pop(), fl["end"]))
                    break
                long_lines = True   # in the table's letters: rows of text, or notes
            fl["lines"].append(ln.text)
            rows.append(ln)
            self.taken.add(j)
            j += 1
        return j

    def take_rows_above(self, fl, j):
        """In a paper whose captions stand below their tables: give the table
        the lines above its caption instead of those after it (up to line j),
        when they are a table. Returns whether it did."""
        lines, up, body, end = self.lines, self.up, self.body, fl["end"]
        under = [ln for ln in fl["table_lines"] if (ln.top + ln.bottom) / 2 < fl["bottom"]]
        if 2 * len(under) < len(fl["table_lines"]) and not caption_between(up, fl, body):
            return False
        # the lines after it are another table's, when there is one above
        held = set(range(end, j)) & self.taken
        above = lines_above(lines, fl, self.taken - held, body, self.repeated, self.is_heading_text, SIDE_GAP)
        above = within_rules(lines, above, fl, self.taken - held, body, self.repeated,
                             joined_rules(self.sheet.drawn[0]))
        rows = self.pick(above)
        if not (above and are_cells(rows) and self.sheet.block_grid(rows)):
            return False
        self.taken -= held
        self.taken.update(above)
        fl["table_lines"] = rows
        fl["lines"] = [ln.text for ln in rows]
        fl["own_side"] = True
        return True

    # the cells of the tables with a caption

    def read_tables(self):
        """Put right which lines belong to which table, then make the cells."""
        tables = [f for f in self.floats if f["kind"] == "table"]
        if not tables:
            return
        released = release_lines(self.lines, [f for f in tables if not f.get("own_side")], self.taken)
        lines_beside(self.lines, tables)
        lines_by_place(self.lines, self.up, tables, self.taken, self.body)
        lines_between_rules(self.lines, self.up, tables, self.taken, self.body, self.repeated,
                            joined_rules(self.sheet.drawn[0]))
        for fl in tables:
            before = len(self.sheet.errors)
            rows, grid = self.find_grid(fl, fl.pop("table_lines"))
            fl["cells"] = self.sheet.better_grid(rows, grid)
            fl.update(self.error_since(before))
            fl["area"] = union(line_box(ln) for ln in rows)
            fl["low"] = min([fl["bottom"]] + [ln.bottom for ln in rows])
            fl["reach"] = max([fl["right"]] + [ln.right for ln in rows])
            fl["cut"] = not fl.get("own_side") and rules_go_on(
                self.lines, rows, fl["low"], fl["cells"], joined_rules(self.sheet.drawn[0]))
        for fl, k in released:
            if k not in self.taken:  # no table took it: it stays with the first
                fl["lines"].append(self.lines[k].text)
                self.taken.add(k)

    def error_since(self, before):
        """{"error": name} of the first error after the first `before`, or {}."""
        return {"error": type(e).__name__ for e in self.sheet.errors[before:before + 1]}

    def find_grid(self, fl, rows):
        """(lines, cells) of a table: its own lines or, when they make no
        grid, with those in small print below them, those above the caption,
        or (on a page turned sideways) those beside it."""
        grid = self.sheet.grid(rows, self.lines[fl["at"]].angle)
        block = sideways_block(self.lines, self.up, fl["at"], self.taken, self.repeated)
        if is_grid(grid) and len(block) <= len(rows):
            return rows, grid
        if not is_grid(grid):
            around = (self.repeated, self.is_heading_text)
            below = small_block(self.lines, fl["bottom"], self.taken, self.body, *around)
            cells = self.sheet.block_grid(self.pick(below))
            if is_grid(cells):
                fl["lines"] += [ln.text for ln in self.pick(below)]
                self.taken.update(below)
                return rows + self.pick(below), cells
            above = lines_above(self.lines, fl, self.taken, self.body, *around)
            cells = self.sheet.block_grid(self.pick(above))
            if is_grid(cells):
                fl["lines"] = [ln.text for ln in self.pick(above)] + fl["lines"]
                self.taken.update(above)
                return self.pick(above), cells
            angle = self.up[fl["at"]].angle
            rules = self.sheet.drawn[0]
            ruled = ruled_above(self.up, fl["at"], self.taken, self.repeated,
                                joined_rules([turn_box(r, angle) for r in rules] if angle in SIDEWAYS else rules))
            cells = self.sheet.grid(self.pick(ruled), angle)
            if is_grid(cells):
                fl["lines"] = [ln.text for ln in self.pick(ruled)] + fl["lines"]
                fl["own_side"] = True
                self.taken.update(ruled)
                return self.pick(ruled), cells
        own = [ln for ln in rows if not CONTINUES.fullmatch(ln.text.strip())]
        cells = self.sheet.block_grid(own + self.pick(block))
        if block and is_grid(cells):
            fl["lines"] += [ln.text for ln in self.pick(block)]
            self.taken.update(block)
            return own + self.pick(block), cells
        return rows, grid

    # the text inside figures

    def read_figures(self):
        """Give each drawing's text to the nearest figure, unless it is running text."""
        figures = [f for f in self.floats if f["kind"] == "figure"]
        for box in self.sheet.drawings if figures else ():
            within = [k for k, ln in enumerate(self.lines)
                      if k not in self.taken and not self.repeated(ln.text) and inside(ln, box)]
            texts = [ln.text for ln in self.pick(within)]
            if (sum(is_box_text(ln, self.body) for ln in self.pick(within)) >= TEXT_BOX_LINES
                    or any(BOX_START.match(text) for text in texts)):
                continue
            centre = (box[1] + box[3]) / 2
            fl = min(figures, key=lambda f: min(abs(f["top"] - centre), abs(f["bottom"] - centre)))
            around = self.letters_around(box, within)
            fl["lines"].extend(texts + [ln.text for ln in self.pick(around)])
            self.taken.update(within + around)
            self.in_figures.update(within + around)

    def letters_around(self, box, within):
        """The names of axes and panels just outside a drawing: short lines
        smaller than the running text, no common heading. A drawing without
        any text inside may be a photograph, but also a logo: only the letters
        of its panels and the length of a scale bar (PICTURE_MARK), which are
        taken in any size."""
        def near(ln):
            room = AROUND_DRAWING * ln.size
            return (box[0] - room <= (ln.left + ln.right) / 2 <= box[2] + room
                    and box[1] - room <= (ln.bottom + ln.top) / 2 <= box[3] + room)
        return [k for k, ln in enumerate(self.lines)
                if (PICTURE_MARK.fullmatch(ln.text)
                    or within and ln.size < PROSE_SIZE * self.body and len(ln.text) < PROSE_LENGTH) and near(ln)
                and k not in self.taken and k not in within and not self.repeated(ln.text)
                and not self.is_heading_text(ln.text)]

    # where they stand

    def find_table_boxes(self):
        """The box of each table (bbox: its lines with the rules around them,
        as pdf_boxes.on_page gives it; None without lines)."""
        for fl in self.floats:
            if fl["kind"] == "table":
                area = fl.pop("area", None)
                fl["box"] = area if area and (is_grid(fl["cells"]) or len(fl["lines"]) > 1) else None
                if fl["box"]:
                    fl["box"] = self.with_rules(fl["box"], self.body or 10.0)
                fl["bbox"] = on_page(self.sheet.page, fl["box"]) if fl["box"] else None

    def find_boxes(self):
        """The same for the figures and the tables without lines (the drawings;
        None if none was found), and the box of each caption (caption_bbox).
        After find_table_boxes."""
        page, size = self.sheet.page, self.body or 10.0
        tables = [f for f in self.floats if f["kind"] == "table"]
        bare = [f for f in self.floats if f.get("box") is None and "at" in f]
        if bare and self.sheet.shown:
            own = {k for f in self.floats if "at" in f for k in range(f["at"], f["end"])}
            text = [ln for k, ln in enumerate(self.lines) if k not in self.taken and k not in own
                    and not self.repeated(ln.text)]
            boxes = [b for b in self.sheet.shown if not self.is_text_box(b)]
            running = self.running_text([ln for ln in text if not any(inside(ln, b) for b in boxes)])
            held = {id(ln) for ln in running}
            labels = self.pick(self.in_figures) + [ln for ln in text if id(ln) not in held]
            # (a table without a caption may be read from a chart)
            others = [line_box(ln) for ln in running] + [f["box"] for f in tables if f["box"] and "at" in f]
            captions = [self.caption_box(f) for f in self.floats if "at" in f]
            for angle in dict.fromkeys(self.lines[f["at"]].angle for f in bare):
                mine = [f for f in bare if self.lines[f["at"]].angle == angle]
                own = [self.caption_box(f) for f in mine]
                rest = others + [c for c in captions if c not in own]
                groups = drawings_of(turned(own, angle), turned(boxes, angle), turned(rest, angle), size,
                                     all(f["kind"] == "table" for f in mine))
                for fl, group in zip(mine, groups):
                    if group:
                        fl["box"] = with_labels(union(boxes[n] for n in group), labels, others + captions)
                boxes = [b for n, b in enumerate(boxes) if not any(n in group for group in groups)]
        for fl in self.floats:
            box = fl.pop("box", None)
            fl["bbox"] = on_page(page, box) if box else None
            fl["caption_bbox"] = on_page(page, self.caption_box(fl)) if "at" in fl else None

    def running_text(self, lines):
        """Those of the lines that are running text: headings, long lines
        nearly as wide as the others of the page, and shorter ones that go on
        above or below them. The names of axes and panels are none."""
        prose = [ln for ln in lines if is_prose(ln, self.body)]
        widths = sorted(ln.right - ln.left for ln in prose)
        wide = LABEL_WIDTH * widths[len(widths) // 2] if len(widths) >= PAGE_OF_TEXT else 0
        found = [ln for ln in prose if ln.right - ln.left >= wide]
        rest = [ln for ln in lines if ln.right - ln.left < wide or not is_prose(ln, self.body)]
        for ln in found:        # grows on the way
            on = [o for o in rest if same_size(o.size, ln.size) and abs(o.left - ln.left) <= 2 * ln.size
                  and max(o.bottom - ln.top, ln.bottom - o.top) <= 0.8 * ln.size]
            found += on
            rest = [o for o in rest if o not in on]
        return found + [ln for ln in rest if self.is_heading_text(ln.text)]

    def caption_box(self, fl):
        return union(line_box(ln) for ln in self.lines[fl["at"]:fl["end"]])

    def with_rules(self, box, size):
        """The box of a table with the rules above, under and in it (beside
        it on the page when its text runs up or down)."""
        angles = [ln.angle for ln in self.lines if inside(ln, box)]
        angle = max(SIDEWAYS, key=angles.count)
        if 2 * angles.count(angle) <= len(angles):
            angle = 0
        box = turn_box(box, angle)
        near = [(a, y, c, y) for a, y, c in joined_rules(turned(self.sheet.drawn[0], angle))
                if box[1] - size <= y <= box[3] + size and min(c, box[2]) - max(a, box[0]) > (c - a) / 2]
        return turn_box(union([box] + near), 360 - angle)

    def is_text_box(self, box):
        """Whether a drawing is the frame or the ground of running text: its
        long lines cover much of it. Those of a flow chart do not."""
        within = [ln for k, ln in enumerate(self.lines) if k not in self.taken and inside(ln, box)]
        prose = [ln for ln in within if is_box_text(ln, self.body)]
        return (len(prose) >= TEXT_BOX_LINES and any(BOX_START.match(ln.text) for ln in within)
                or sum((ln.right - ln.left) * ln.size for ln in prose)
                > TEXT_BOX_SHARE * (box[2] - box[0]) * (box[3] - box[1]))

    # tables without a caption

    def read_ruled_tables(self, captionless):
        """The tables without a caption that their rules show. A caption
        without a table and one such table are one table. Not captionless:
        only one that may continue a table of the page before."""
        ruled = self.sheet.attempt([], ruled_tables, self.sheet.page, self.lines, self.body, self.taken,
                                   self.repeated, self.sheet.textpage, *self.sheet.drawn)
        ruled = [(ks, *self.later_grid(ks, cells)) for ks, cells in ruled]
        bare = [fl for fl in self.floats if fl["kind"] == "table" and not is_grid(fl["cells"])]
        if len(bare) == 1 and len(ruled) == 1:
            # one caption without a table and one table without a caption
            (ks, cells, error), fl = ruled.pop(), bare[0]
            fl["cells"] = cells
            fl.pop("error", None)       # of the reading without them
            fl.update(error)
            fl["lines"] += [ln.text for ln in self.pick(ks)]
            fl["area"] = union(line_box(ln) for ln in self.pick(ks))
            fl["low"] = min([fl["low"]] + [ln.bottom for ln in self.pick(ks)])
            fl["reach"] = max([fl["reach"]] + [ln.right for ln in self.pick(ks)])
            self.taken.update(ks)
        for ks, cells, error in ruled:
            top = max(ln.top for ln in self.pick(ks))
            # no running text above it on the page: it may continue a table
            page_top = not any(is_prose(ln, self.body) and ln.bottom > top
                               for k, ln in enumerate(self.lines)
                               if k not in self.taken and not self.repeated(ln.text))
            if captionless or page_top:     # without the option: only one that continues a table
                self.floats.append(self.without_caption(ks, cells, page_top, error))

    def read_page_top(self):
        """The rest of a table that filled the page before: a block in small
        print at the top of this page, or a page turned sideways."""
        ks = (sideways_page(self.lines, self.up, self.taken, self.repeated)
              or small_block(self.lines, float("inf"), self.taken, self.body, self.repeated, self.is_heading_text))
        cells = self.sheet.block_grid(self.pick(ks))
        if is_grid(cells):
            cells, error = self.later_grid(ks, cells)
            self.floats.insert(0, self.without_caption(ks, cells, True, error))

    def later_grid(self, ks, cells):
        """(better_grid of a table without a caption, error_since of making it)"""
        before = len(self.sheet.errors)
        return self.sheet.better_grid(self.pick(ks), cells, later=True), self.error_since(before)

    def without_caption(self, ks, cells, page_top, error):
        """A table without a caption, of the lines ks; they leave the running
        text. error: see error_since."""
        rows = self.pick(ks)
        self.taken.update(ks)
        bottom = min(ln.bottom for ln in rows)
        return {"kind": "table", "label": None, "caption": "", "lines": [ln.text for ln in rows],
                "area": union(line_box(ln) for ln in rows),
                "cells": cells, "top": max(ln.top for ln in rows), "bottom": bottom, "low": bottom,
                "reach": max(ln.right for ln in rows), "page_top": page_top, **error}


def find_floats(page, lines, body, repeated, is_heading_text, captionless=False,
                page_number=0, chars=None, tagged=False, continuation=False, to_page_end=False,
                below_table=False, errors=None, boxes=False):
    """Tables and figures of one page.

    lines: Line objects; repeated(text) is True for a running header or
    footer; is_heading_text(text) is True for a common heading.
    Returns (taken, floats): taken is the set of line indices that leave
    the running text; floats is a list of dicts with kind, label
    (the caption's first line), caption (text) and lines (texts).
    captionless: also find tables without a caption (ruled_tables); their
    label is None here (read_layout sets it). continuation: without
    captionless, only a ruled table at the top of the page (it continues
    the table at the end of the page before). chars and tagged: see Sheet
    (cells of a captioned table from its tags, cells_from_tags).
    A caption without a table takes the rows found below it in small
    print, above it, or (on a page turned sideways) by position; if one
    is left on a page with one table without a caption, they are one.
    errors: a list that gets the errors in making the cells of a table
    (Sheet); such a table has the name of its error under "error". A table
    has its place under bbox (FloatFinder.find_table_boxes); boxes: the
    figures and the captions too (find_boxes)."""
    finder = FloatFinder(Sheet(page, lines, chars, tagged), body, repeated, is_heading_text, below_table)
    finder.read_captions()
    finder.read_tables()
    finder.read_figures()
    if (captionless or continuation) and body and page_number > 1:
        finder.read_ruled_tables(captionless)
        if to_page_end and not any(f.get("page_top") for f in finder.floats):
            finder.read_page_top()
    finder.sheet.attempt(None, finder.find_table_boxes)
    if boxes:
        finder.sheet.attempt(None, finder.find_boxes)
    if errors is not None:
        errors += finder.sheet.errors
    return finder.taken, finder.floats
