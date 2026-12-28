"""Find tables, figures and their captions in a PDF page by layout.

pdfium gives the text of a page in reading order, line by line, and the
box and size of each character. A table or a figure that sits in a
column of text comes out as lines of the running text. This module
finds them and takes them out of the running text:

- Captions: a line that starts with "Table N", "Figure N" or "Fig. N"
  followed by ".", ":", "|", a capital letter, "continued" or the end
  of the line,
  at the start of a block (the line before ends a sentence, is far
  above, or has another size). "Table 1 shows ..." is not a caption.
  A caption goes on over the next lines of the same size that are close
  below it (their boxes may overlap a little: OVERLAP) and are one
  block of words, without a gap between two words wider than
  CAPTION_GAP character heights (a line with cells is a table row,
  such as a first header row set in the caption's size) (when the
  caption has the size of the running text, only its first line, or
  two lines if the first is a bare label "Table 2").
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

Running headers and footers are never taken into a table or figure (the
caller removes them). The size of the running text is the largest size
that has at least 15% of the characters in long lines (tables,
references and footnotes are smaller).

pypdfium2 is imported here, inside the functions, like in pdf_text.
"""
import bisect
import ctypes
import math
import re
from collections import Counter
from itertools import groupby

if __package__:
    from .pdf_doc import opened, page_objects
    from .pdf_signs import BOLD
    from .section_names import common_part
else:
    from pdf_doc import opened, page_objects
    from pdf_signs import BOLD
    from section_names import common_part

CAPTION_START = re.compile(
    r"^(e?Table|TABLE|e?Figure|FIGURE|Fig\.?)\s*((?:[A-Za-z]?\d+|[IVX]{1,5}(?![A-Za-z])))"
    r"(\s*[.:|]|\s+\(?[A-Z]|\s+\(?cont(inued)?\b|\s*$)")
# A box ("Box 1 Eligibility criteria") is running text (as in the XML
# reader): it ends a table and stays
BOX_START = re.compile(r"^(Box|BOX)\s*\d+\b")
# a superscript citation may follow ("summarised below.12"), as in
# pdf_text.SUPERSCRIPT
SENTENCE_END = re.compile(r"[.!?][\"')\]’”]*"
                          r"(?:(?<=[A-Za-z)][.!?])(?:\d{1,3}(?:[,–-]\d{1,3})*"
                          r"|\[\d{1,3}(?:\s*[,–-]\s*\d{1,3})*\]))?$")
BULLET = re.compile(r"^[\u2022\u25cf\u25aa\u2023\u2013\u2014*-]\s")
# A numbered section heading with a dot ("3.4. Evaluation method",
# "2.1 Search"); table rows numbered "1 Job requirements" have no dot
SECTION_NUMBER = re.compile(r"^\d{1,2}(\.\d{1,2})*\.\s*[A-Z]|^\d{1,2}(\.\d{1,2})+\s+[A-Z]|^\d{1,2}(\.\d{1,2})*\s*\|\s*[A-Z]")
WIDE_GAP = 3.0      # a gap wider than this many heights is always a cell break
TABLE_GAP = 0.6     # inside a table, a gap wider than this many heights splits cells
TALL = 1.3          # a character box over this many times the usual height of its block
GAP = 1.0           # a gap wider than this many character heights splits a line into blocks
PROSE_SIZE = 0.93   # a line at least this share of the running-text size is running text
PROSE_LENGTH = 25   # and has at least this many characters
SAME_SIZE = 0.04    # sizes within 4% are the same
MAX_CAPTION_LINES = 12
MAX_LEGEND_LINES = 60     # of a figure, in letters smaller than the running text
TEXT_BOX_LINES = 3  # a drawing with this many lines of running text is a text box
MIN_DRAWING = 30    # points: smaller drawings (icons, rules) are not figures
PAGE_SHARE = 0.8    # a drawing that covers this share of the page is a background


class Line:
    """One line of a page in pdfium's reading order."""

    def __init__(self, chars):
        self.chars = chars  # (char, left, bottom, right, top, index in pdfium's list)
        self.font = None
        self.angle = 0
        self.artifact = 0.0    # share of its letters marked /Artifact (page_lines)
        self.run_in_head = False
        self.run_in_rest = False
        self.of_caption = False
        self.base = None    # where its letters stand (baseline)
        letters, lefts, bottoms, rights, tops, _ = zip(*chars)
        self.text = "".join(letters).strip()
        heights = sorted([t - b for ch, b, t in zip(letters, bottoms, tops) if not ch.isspace()])
        self.size = round(heights[len(heights) // 2], 1) if heights else 0.0
        self.left, self.right = min(lefts), max(rights)
        self.bottom, self.top = min(bottoms), max(tops)
        self.blocks = self._blocks()

    def _blocks(self):
        """Number of blocks of words (table cells): see block_spans."""
        return len(self.block_spans())

    def block_spans(self, gap=None, table=False):
        """The blocks of words of the line (table cells), as (first, last)
        indices into chars. A gap wider than GAP x the size and 2.5 times
        wider than the smallest space of the line (justified text has
        wide spaces), or wider than WIDE_GAP x the size, starts a new
        block. The gap after a bullet does not split the line."""
        size = max(self.size, 1.0)
        gap = GAP if gap is None else gap
        gaps, last, last_k = [], None, None  # gaps: (width, index of the char after it)
        first, space, back = None, 0.2 * size, 0.5 * size
        for k, (ch, left, _, right, _, _) in enumerate(self.chars):
            if ch.isspace():
                continue
            if last is None:
                first = k
            elif left - last > space:
                gaps.append((left - last, k, last_k))  # a space between words (or cells)
            elif table and right < last - back:
                # back to the left: another cell (pdfium's order on a turned page)
                gaps.append((WIDE_GAP * size + 1, k, last_k))
            last, last_k = right, k
        if first is None:
            return [(0, len(self.chars) - 1)] if self.chars else []
        if not gaps:
            return [(first, last_k)]
        # in a table (table=True) every wide gap splits: cells of one word
        # each would look like the wide spaces of justified text
        usual = 0 if table else min(g for g, _, _ in gaps)
        breaks = [(k, before) for g, k, before in gaps
                  if (g > gap * size and g > 2.5 * usual) or g > WIDE_GAP * size]
        if breaks and breaks[0][1] == first and BULLET.match(self.text):
            breaks = breaks[1:]  # the gap after a bullet does not split the line
        spans, start = [], first
        for k, before in breaks:
            spans.append((start, before))
            start = k
        spans.append((start, last_k))
        return spans

    def fragments(self, gap=None, table=False, spans=None):
        """The blocks of the line as (text, left, bottom, right, top).
        spans: its block_spans, if they are known already.
        Characters over TALL x the usual height of the block do not count
        for its bottom and top: the box of a symbol from another font (a
        plus-minus or "at least" sign) can be almost twice as tall as
        the letters', and would move the block out of its line."""
        out = []
        for a, b in spans or self.block_spans(gap, table):
            chars = [c for c in self.chars[a:b + 1]]
            ink = [c for c in chars if not c[0].isspace()] or chars
            usual = sorted(c[4] - c[2] for c in ink)[len(ink) // 2]
            even = [c for c in ink if c[4] - c[2] <= TALL * usual]
            out.append(("".join(c[0] for c in chars).strip(),
                        min(c[1] for c in ink), min(c[2] for c in even),
                        max(c[3] for c in ink), max(c[4] for c in even)))
        return out


MATCH_AHEAD = 16  # characters of pdfium's list searched for the next text character




ARTIFACT = "Artifact\0".encode("utf-16-le")      # the name of the mark as pdfium gives it


def artifact_chars(chars):
    """The indices of the characters whose text object is marked as an
    /Artifact (tagged PDFs mark running heads, footers and page numbers
    so; untagged PDFs have none). chars: the page's pdf_doc.PageChars."""
    import pypdfium2.raw as raw
    # one buffer for all names; a longer name than /Artifact is not put in it
    name, size, marked = ctypes.create_string_buffer(len(ARTIFACT)), ctypes.c_ulong(), {0: False}
    as_name = ctypes.cast(name, ctypes.POINTER(raw.FPDF_WCHAR))

    def is_artifact(mark):
        return (raw.FPDFPageObjMark_GetName(mark, as_name, len(ARTIFACT), size)
                and size.value == len(ARTIFACT) and name.raw == ARTIFACT)

    for address in set(chars.objects) - {0}:
        obj = ctypes.cast(address, raw.FPDF_PAGEOBJECT)
        marked[address] = any(is_artifact(raw.FPDFPageObj_GetMark(obj, j))
                              for j in range(raw.FPDFPageObj_CountMarks(obj)))
    return {k for k, address in enumerate(chars.objects) if marked[address]}


HIDDEN_STROKE = 5.0  # points: a line drawn this thick can lie under white letters


def hidden_chars(page, chars):
    """The indices of the characters that nobody sees: white (FILL_WHITE),
    or without any colour (alpha 0), with nothing drawn under them. Such
    letters line up numbers in tables ("4 (9.3)" with a white "6" before
    the "9" is else read as "4 (69.3)") or are notes of the publisher's software
    ("Vol.:(0123456789)"). Drawn: a filled path that is not white, a line
    as thick as HIDDEN_STROKE, a picture, a shading; its whole box counts,
    so white letters are kept when in doubt. White letters with an outline
    in a colour are seen. The text layer of a scanned page (render mode
    "invisible") has a colour and is kept too.
    chars: the page's pdf_doc.PageChars."""
    import pypdfium2.raw as raw
    colour = [ctypes.c_uint() for _ in range(4)]

    def unseen(ok):
        return ok and (not colour[3].value or min(c.value for c in colour[:3]) >= FILL_WHITE)

    if not any(unseen(raw.FPDFPageObj_GetFillColor(obj, *colour))
               for obj in chars.texts):
        return set()        # most pages: what is drawn need not be known
    drawn = []
    mode, stroke, width = ctypes.c_int(), ctypes.c_int(), ctypes.c_float()
    left, bottom, right, top = box = [ctypes.c_float() for _ in range(4)]
    forms = [(raw.FPDFPage_CountObjects(page.raw), raw.FPDFPage_GetObject, page.raw, ())]
    while forms:
        count, get, holder, matrices = forms.pop()
        for k in range(count):
            obj = get(holder, k)
            kind = raw.FPDFPageObj_GetType(obj)
            if kind == raw.FPDF_PAGEOBJ_FORM:
                m = raw.FS_MATRIX()
                raw.FPDFPageObj_GetMatrix(obj, m)
                forms.append((raw.FPDFFormObj_CountObjects(obj), raw.FPDFFormObj_GetObject, obj, (m,) + matrices))
                continue
            if kind == raw.FPDF_PAGEOBJ_TEXT:
                continue
            if kind == raw.FPDF_PAGEOBJ_PATH:
                raw.FPDFPath_GetDrawMode(obj, mode, stroke)
                if mode.value:
                    if unseen(raw.FPDFPageObj_GetFillColor(obj, *colour)):
                        continue
                elif not (stroke.value and raw.FPDFPageObj_GetStrokeWidth(obj, width)
                          and width.value >= HIDDEN_STROKE):
                    continue
            raw.FPDFPageObj_GetBounds(obj, left, bottom, right, top)
            corners = [(x.value, y.value) for x in (left, right) for y in (bottom, top)]
            for m in matrices:      # from the form's own measure to the page's
                corners = [(m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f) for x, y in corners]
            xs, ys = zip(*corners)
            drawn.append((min(xs), min(ys), max(xs), max(ys)))
    white, out, textpage, rect = [], set(), chars.textpage.raw, raw.FS_RECTF()
    for k, code in enumerate(chars.codes):
        if code <= 32 or not unseen(raw.FPDFText_GetFillColor(textpage, k, *colour)):
            continue
        white.append(k)
        if raw.FPDFText_GetLooseCharBox(textpage, k, rect):
            x, y = (rect.left + rect.right) / 2, (rect.bottom + rect.top) / 2
            if not any(a <= x <= c and b <= y <= d for a, b, c, d in drawn):
                out.add(k)
    # a text set in one go that sticks out of what is drawn is not meant to be seen
    texts = {chars.object_at(k) for k in out} - {0}
    for a in list(texts):
        obj = ctypes.cast(a, raw.FPDF_PAGEOBJECT)
        if (raw.FPDFTextObj_GetTextRenderMode(obj) in OUTLINED
                and not unseen(raw.FPDFPageObj_GetStrokeColor(obj, *colour))):
            texts.discard(a)        # white letters with a coloured outline are seen
            out = {k for k in out if chars.object_at(k) != a}
    return out | {k for k in white if chars.object_at(k) in texts} if out else out


def without_hidden(chars, hidden):
    """The characters of a line without the hidden ones, and with one space
    where these stood between two, none at the ends of the line."""
    if not any(ch[5] in hidden for ch in chars):
        return chars
    out, left_out = [], False
    for ch in chars:
        if ch[5] in hidden:
            left_out = True
        elif not ch[0].isspace():
            out.append(ch)
            left_out = False
        elif not (left_out and (not out or out[-1][0].isspace())):
            out.append(ch)
    while left_out and out and out[-1][0].isspace():
        out.pop()
    return out


def one_by_one(char):
    """Joined letters ("fi" in one box) as characters of their own, each
    with its share of the box."""
    text, left, bottom, right, top, k = char
    step = (right - left) / len(text)
    return [(c, left + i * step, bottom, left + (i + 1) * step, top, k) for i, c in enumerate(text)]


def page_lines(read, artifacts=False, signs=None, hidden=()):
    """The lines of a page (read: its pdf_doc.PageChars) as Line objects. The text is pdfium's own page
    text (as pdf_text reads it); each of its characters is matched to
    pdfium's character list for its box (the list also has some control
    characters that the text leaves out, and marks a line-end hyphen
    with 0x02 where the text has U+FFFE). artifacts: look for /Artifact
    marks (PdfDoc does so for a tagged PDF): Line.artifact is the share
    of a line's letters marked so. signs: {index in pdfium's list: sign},
    the signs pdfium could not read (pdf_signs.page_signs), put in place
    of its characters ("": nothing to put); those with the codes 2 and 3 are not in its page
    text at all and are put back at their place in the list. hidden: the
    indices to leave out (hidden_chars)."""
    textpage, text, n, codes, boxes = read.textpage, read.text, read.n, read.codes, read.boxes

    def unit(k):
        """(code point, units used) at index k: pdfium stores a character
        outside the basic range (maths italic "𝑛") as two UTF-16 units."""
        u = codes[k]
        if 0xD800 <= u <= 0xDBFF and k + 1 < n:
            low = codes[k + 1]
            if 0xDC00 <= low <= 0xDFFF:
                return 0x10000 + ((u - 0xD800) << 10) + (low - 0xDC00), 2
        return u, 1

    def box_at(k):
        """The box of index k with k, or None if it has no box."""
        return boxes[k] and (*boxes[k], k)

    signs = {k: sign for k, sign in (signs or {}).items() if sign}

    def left_out(start, end):
        """The signs from index start to end that the page text left out."""
        return [(signs[k],) + box_at(k) for k in range(start, end)
                if k in signs and box_at(k)] if signs else []

    lines, current = [], []
    ci = 0
    for ch in text:
        if ch in "\r\n":
            k = ci
            while k < min(n, ci + MATCH_AHEAD) and unit(k)[0] != ord(ch):
                k += unit(k)[1]
            if k < n and unit(k)[0] == ord(ch):
                current += left_out(ci, k)
                ci = k + 1
            if current:
                lines.append(current)
                current = []
            continue
        if ci < n and codes[ci] == ord(ch) and boxes[ci]:     # the usual case, the next in the list
            current.append((signs.get(ci, ch) if signs else ch, *boxes[ci], ci))
            ci += 1
            continue
        box = None
        k = ci
        while k < min(n, ci + MATCH_AHEAD):
            u, used = unit(k)
            if u == ord(ch) or (u == 2 and ch == "\ufffe"):
                current += left_out(ci, k)
                # no box: the last one (or none), as for a character not matched
                box = box_at(k) or (current[-1][1:5] + (k,) if current
                                    else (0.0, 0.0, 0.0, 0.0, k))
                ci = k + used
                ch = signs.get(k, ch)
                break
            k += used
        if box is None:  # not matched nearby: use the last box (or none), stay put
            box = current[-1][1:5] + (-1,) if current else (0.0, 0.0, 0.0, 0.0, -1)
        current.append((ch,) + tuple(box))
    current += left_out(ci, n)
    if current:
        lines.append(current)
    if any(len(sign) > 1 for sign in signs.values()):
        lines = [[c for char in line for c in one_by_one(char)] for line in lines]
    if hidden:
        lines = [chars for chars in (without_hidden(line, hidden) for line in lines) if chars]
    out = []
    # with artifacts (a tagged PDF): each line's share of letters marked
    # /Artifact (Line.artifact), for drop_artifacts
    artifacts = artifact_chars(read) if artifacts else set()
    body = first_font(textpage, lines)
    for chars in lines:
        for turn in [p for t in split_turns(textpage, chars) for p in split_jumps(textpage, t)]:
            out += run_in_lines(textpage, turn, out[-1] if out else None, artifacts, body)
    return out


def first_font(textpage, lines):
    """The font in which most lines of the page start, or None."""
    first = (next((c[5] for c in chars if c[0].isalpha() and c[5] >= 0), None) for chars in lines)
    fonts = Counter(SUBSET.sub("", char_font(textpage, k) or "") for k in first if k is not None)
    return fonts.most_common(1)[0][0] if fonts else None


def run_in_lines(textpage, chars, before, artifacts=(), body=None):
    """The Line of these characters, or the two of a run-in heading and
    the text after it (split_run_in, _last_line_cut). before: the Line
    before them, or None; artifacts: the indices marked /Artifact; body:
    the font in which most lines of the page start (first_font)."""
    out = []
    starts = before is None or bool(SENTENCE_END.search(before.text))
    if not starts and before.font and len(before.text) <= RUN_IN_CHARS:
        last = next((c for c in reversed(chars) if c[0].isalpha() and c[5] >= 0), None)
        # the line before is a heading, not the text of this line
        starts = bool(last) and SUBSET.sub("", char_font(textpage, last[5]) or "") != before.font
    pieces = split_run_in(textpage, chars, starts)
    if len(pieces) == 1 and before and before.font not in (None, body) and not before.run_in_rest:
        cut = _last_line_cut(textpage, chars, before)
        pieces = [chars[:cut], chars[cut:]] if cut else pieces
    for k, piece in enumerate(pieces):
        ln = Line(piece)
        ln.run_in_head = len(pieces) > 1 and k == 0   # a run-in heading
        ln.run_in_rest = k > 0      # the text after it
        ln.font = line_font(textpage, ln)
        ln.angle = line_angle(textpage, ln)
        if ln.angle in SIDEWAYS:
            ln.size = upright(ln).size
        above = out[-1] if out else before      # a caption goes on in its size, line under line
        ln.of_caption = bool(FLOAT_NAME.match(ln.text))
        if not ln.of_caption and above and above.of_caption and same_size(above.size, ln.size):
            down = space_above(above, ln)
            ln.of_caption = down is not None and down <= NEXT_LINE * ln.size
        letters = [c for c in ln.chars if c[0].strip()]
        ln.artifact = (sum(c[5] in artifacts for c in letters) / len(letters)
                       if letters and artifacts else 0.0)
        out.append(ln)
    return out


# Line numbers in the margin (preprints, accepted manuscripts)
DIGITS = frozenset("0123456789")
NUMBER_EDGE = 3.0       # points: how far the numbers' common edge may vary
NUMBER_RUN = 10         # numbers that go up one by one on a page (or half as many by fives)


def number_tokens(line):
    """The whole numbers that stand alone in a line: (first index, index
    after the last, value, left edge, right edge)."""
    out, k, chars = [], 0, line.chars
    while k < len(chars):
        end = k
        while end < len(chars) and chars[end][0] in DIGITS:
            end += 1
        if end > k and end - k <= 4 and (k == 0 or chars[k - 1][0].isspace()) and (
                end == len(chars) or chars[end][0].isspace()):
            out.append((k, end, int("".join(c[0] for c in chars[k:end])), chars[k][1], chars[end - 1][3]))
        k = max(end, k + 1)
    return out


def number_edge(lines):
    """Where the line numbers of a page stand: (3 or 4, x), the place of
    their left or right edge in number_tokens; None: the page has none.
    They start most lines of the page, share an edge and go up by one
    (or by five) from line to line."""
    first = sorted(((-ln.top, t) for ln in lines if ln.chars[0][0] in DIGITS
                    for t in number_tokens(ln)[:1] if t[0] == 0))
    rows = len({round(ln.bottom / 4) for ln in lines})
    for side in (4, 3):
        for x in dict.fromkeys(round(t[side]) for _, t in first):
            values = [t[2] for _, t in first if abs(t[side] - x) <= NUMBER_EDGE]
            for step, least in ((1, max(NUMBER_RUN, rows / 2)), (5, NUMBER_RUN / 2)):
                if sum(b - a == step and b % step == 0 for a, b in zip(values, values[1:])) >= least - 1:
                    return side, x
    return None


def drop_line_numbers(doc, all_lines):
    """The lines of each page without the line numbers of a manuscript
    ("339 Results" -> "Results"), if at least a third of the pages have
    them (number_edge): a numbered list or a table has its numbers on a
    page or two."""
    edges = [number_edge(lines) for lines in all_lines]
    found = [e for e in edges if e]
    if len(found) < 2 or len(found) < sum(len(lines) >= NUMBER_RUN for lines in all_lines) / 3:
        return all_lines
    usual = max(set(found), key=found.count)
    out = []
    for n, (lines, edge) in enumerate(zip(all_lines, edges)):
        side, x = edge or usual
        page = []
        fonts = Counter(ln.font for ln in lines if ln.font)
        body = fonts.most_common(1)[0][0] if fonts else None
        for ln in lines:
            cut = {k for t in number_tokens(ln) if abs(t[side] - x) <= NUMBER_EDGE for k in range(t[0], t[1])}
            if not cut:
                page.append(ln)
                continue
            rest = [c for k, c in enumerate(ln.chars) if k not in cut]
            while rest and rest[0][0].isspace():
                rest.pop(0)
            if rest:
                artifacts = {c[5] for c in rest} if ln.artifact > 0.5 else ()
                page += run_in_lines(doc.textpage(n), rest, page[-1] if page else None, artifacts, body)
        out.append(page)
    return out


def char_angle(textpage, k):
    """The turn of character k in degrees (0, 90, 180, 270)."""
    import pypdfium2.raw as raw
    rad = raw.FPDFText_GetCharAngle(textpage.raw, k)
    return 0 if rad <= 0 else int(round(math.degrees(rad) / 90.0)) % 4 * 90


def split_turns(textpage, chars):
    """The characters of one of pdfium's lines, split where the text
    turns: on a page turned sideways pdfium can join the running header
    (across the page) and the first line of the table caption (up the
    page) in one line, and a caption that does not start its line is not
    found. Only a line whose first and last characters turn differently
    is looked at."""
    def ink(c):
        return c[5] >= 0 and not c[0].isspace()
    first, last = next(filter(ink, chars), None), next(filter(ink, reversed(chars)), None)
    if first is last or char_angle(textpage, first[5]) == char_angle(textpage, last[5]):
        return [chars]
    marked = [k for k, c in enumerate(chars) if ink(c)]
    pieces, start, last = [], 0, None
    for k in marked:
        a = char_angle(textpage, chars[k][5])
        if last is not None and a != last:
            pieces.append(chars[start:k])
            start = k
        last = a
    pieces.append(chars[start:])
    return [p for p in pieces if "".join(c[0] for c in p).strip()]


SIDEWAYS = (90, 270)   # the angles of text that runs up or down the page
JUMP = 2.0    # text this many heights below a line-end hyphen is not its next line


def split_jumps(textpage, chars):
    """The characters of one of pdfium's lines, split where the text goes
    on somewhere else. pdfium does not end a line at a line-end hyphen
    (U+FFFE), so the last line of a column can run on into a table's
    caption at the top of the page; and on a page turned sideways it can
    give a whole table as one line. A line running across the page is cut
    after a hyphen when the text goes on higher up, or more than JUMP
    heights further down; sideways text is cut wherever the next
    character is on another line."""
    marked = [k for k, c in enumerate(chars) if c[5] >= 0 and not c[0].isspace()]
    if len(marked) < 2:
        return [chars]
    angle = char_angle(textpage, chars[marked[len(marked) // 2]][5])
    if angle not in SIDEWAYS and not any(c[0] == "\ufffe" for c in chars[:-1]):
        return [chars]
    pieces, start, before, last = [], 0, None, None
    for k in marked:
        box = turn_box(chars[k][1:5], angle)
        if before is not None:
            _, last_bottom, _, last_top = last
            if angle in SIDEWAYS:
                cut = box[1] > last_top or box[3] < last_bottom
            else:
                size = max(box[3] - box[1], last_top - last_bottom, 1.0)
                cut = chars[before][0] == "\ufffe" and (
                    box[1] > last_top or last_bottom - box[3] > JUMP * size)
            if cut:
                pieces.append(chars[start:k])
                start = k
        last, before = box, k
    pieces.append(chars[start:])
    return pieces


def upright(line):
    """The line with its boxes in the frame of its own text (turn_box)
    if it runs up or down the page, else the line itself."""
    if line.angle not in SIDEWAYS:
        return line
    turned = Line([(c[0],) + turn_box(c[1:5], line.angle) + (c[5],) for c in line.chars])
    turned.angle, turned.font = line.angle, line.font
    turned.run_in_head, turned.run_in_rest = line.run_in_head, line.run_in_rest
    return turned


RUN_IN_CHARS, RUN_IN_WORDS = 60, 6          # a run-in heading is at most this long
LONG_RUN_IN_CHARS, LONG_RUN_IN_WORDS = 120, 15      # where a paragraph starts
RUN_IN_NUMBER = r"(?:\d{1,2}(?:\.\d{1,2})*\.?\s*(?:\|\s*)?)?"      # "2.4. " before it


def split_run_in(textpage, chars, starts=False):
    """The characters of one line, split after a run-in heading
    ("Data source. We used ...", "Methods: We searched ..."): the line
    starts with a capital letter (or a number, "2.4. Data analysis."), a
    full stop, colon or dash comes within RUN_IN_CHARS characters and
    after at most RUN_IN_WORDS words (starts: the line before ended a
    sentence, so a paragraph may start here: LONG_RUN_IN_CHARS and
    _WORDS), the letters before it are in one font and the text after it in another
    (the bold heading, then the running text); or the letters before
    the first change of font are a back-matter title without a stop
    (_back_matter_cut), or bold where a paragraph may start (_bold_cut). Only lines whose first and last letters differ
    in font are looked at."""
    letters = [k for k, c in enumerate(chars) if c[0].isalpha() and c[5] >= 0]
    if len(letters) < 2 or not chars[letters[0]][0].isupper():
        return [chars]
    head_font = char_font(textpage, chars[letters[0]][5])
    if head_font is None or head_font == char_font(textpage, chars[letters[-1]][5]):
        return [chars]
    text = "".join(c[0] for c in chars)
    cut = (_stop_cut(textpage, chars, letters, head_font, text, starts)
           or _back_matter_cut(textpage, chars, letters, head_font, text)
           or (_bold_cut(textpage, chars, letters, head_font, text) if starts else None))
    return [chars[:cut], chars[cut:]] if cut else [chars]


NEXT_LINE = 1.8         # x the letter height: a line further down is not the next one of a caption
FLOAT_NAME = re.compile(r"\s*(Supplementa\w*\s+)?(Table|TABLE|Figure|FIGURE|Fig|FIG|Box|BOX|Panel)")
LEVEL_NUMBER = re.compile(r"\s*\d{1,2}\.\d")       # "2.1. Sampling."
HEAD_SHARE = 0.85       # of the letters of a run-in heading are in one font


def _stop_cut(textpage, chars, letters, head_font, text, starts):
    """Where a run-in heading ending in a full stop, colon or dash ends, or None."""
    chars_most, words_most = ((LONG_RUN_IN_CHARS, LONG_RUN_IN_WORDS) if starts
                              else (RUN_IN_CHARS, RUN_IN_WORDS))
    if FLOAT_NAME.match(text):
        return None
    # the dash first: "Author contributions\u2014L. M. wrote ..." has a stop too
    for pattern in (r"\s*%s([^.:\u2014]{1,%d}\u2014)\s*(?=[A-Z0-9(])", r"\s*%s([^.:]{1,%d}[.:])\s+(?=[A-Z0-9(])"):
        m = re.match(pattern % (RUN_IN_NUMBER, chars_most), text)
        if not m or len(m.group(1).split()) > words_most:
            continue
        head = [k for k in letters if k < m.end()]
        rest = [k for k in letters if k >= m.end()]
        fonts = [char_font(textpage, chars[k][5]) for k in head]
        # a raised number or a joined letter ("fl") may be in another font
        same = (sum(f == head_font for f in fonts) >= HEAD_SHARE * len(fonts)
                and fonts[-1:] == [head_font])
        if not rest or not same:
            continue
        after = [char_font(textpage, chars[k][5]) for k in rest]
        # after a number, the text may start in the heading's font: "2.1.
        # Mite sampling. Varroa destructor was ..." (a species in italics),
        # but not "2.1. Growth, wild type vs. mutant: The ..."
        change = next((k for k, f in zip(rest, after) if f != head_font), None)
        if after[0] not in fonts or (
                LEVEL_NUMBER.match(text) and set(fonts) == {head_font} and change is not None
                and not re.search(r"[.:]\s*$", text[m.end():change])):
            return m.end()
    return None


def _back_matter_cut(textpage, chars, letters, head_font, text):
    """Where a back-matter heading without a stop ends, or None: the
    letters before the first change of font are a back-matter title
    ("Funding This study was funded by ...", "Acknowledgements We
    thank ...", Springer) and the text after it starts with a capital."""
    change = next((k for k in letters if char_font(textpage, chars[k][5]) != head_font), None)
    # the font must change at a space: a word set in two fonts ("Funding"
    # bold, then "Agency") is not a heading and its text
    if change is None or not chars[change][0].isupper() or not text[change - 1:change].isspace():
        return None
    head_text = text[:change].strip()
    if not head_text or len(head_text) > RUN_IN_CHARS or common_part(head_text) != "back_matter":
        return None
    return change


HEAVIER = 100           # of a font's weight (400: regular, 700: bold): so much more is bold beside the text
# What is bold at the start of a line and is no heading: labels of floats
# and files, "Trial registration" (a label of the abstract), keywords,
# dates, addresses of the journal
NO_RUN_IN = re.compile(
    r"(?:(?:supplementa\w*\s+|additional\s+)?"
    r"(?:tab(?:le)?|fig(?:ure)?|box|panel|scheme|file|video|movie|data|dataset|text)\b|S\d|"
    r"(?:[\w-]+ ){0,3}registration\b|key\s?words|schl\u00fcsselw|article (?:history|info)|received|accepted|revised|published|available|"
    r"cite|citation|\S+\.(?:org|com))", re.I)


def bolder(textpage, a, b):
    """Whether character a is set bold and character b is not, by the
    names of their fonts, or else by the weights that the fonts give."""
    import pypdfium2.raw as raw
    name_a, name_b = (char_font(textpage, k) or "" for k in (a, b))
    if BOLD.search(name_a) or BOLD.search(name_b):
        return not BOLD.search(name_b)
    a, b = (raw.FPDFText_GetFontWeight(textpage.raw, k) for k in (a, b))
    return a > 0 and b > 0 and a - b >= HEAVIER


def _bold_cut(textpage, chars, letters, head_font, text):
    """Where a bold heading without a stop ends, or None: "Growth of the
    seedlings The first leaves ...", "Theorem 2 Let ...". All letters up to
    the first change of font are bold and none after it is in that font;
    the text after it starts with a capital or a number. Not a part name
    ("Results": a label of the abstract) and not a single word in capitals
    (an entry of a list of abbreviations)."""
    change = next((k for k in letters if char_font(textpage, chars[k][5]) != head_font), None)
    if change is None or not bolder(textpage, chars[letters[0]][5], chars[change][5]):
        return None
    cut = change
    while cut and not text[cut - 1].isspace():      # a bracket or a number before the first letter
        cut -= 1
    head = text[:cut].strip()
    if (sum(c.isalpha() for c in head) < 4 or len(head) > LONG_RUN_IN_CHARS or head[-1] in ",;"
            or re.search(r"[\u2022|\u00b7]|\.(?:org|com)\b", head)       # a line at the edge of the page: "8 | Journal"
            or head.isupper() and " " not in head or NO_RUN_IN.match(head) or common_part(head.rstrip(".: "))
            or not re.match(r"[(\[\"'\u2018\u201c]*[A-Z0-9]", text[cut:])
            or any(char_font(textpage, chars[k][5]) == head_font for k in letters if k > change)):
        return None
    return cut


def _last_line_cut(textpage, chars, before):
    """Where a run-in heading that started in the line before ends, or None
    ("Growth of the seedlings in the" / "second year. We saw ..."): the
    line before is long, right above this one and no caption; the letters
    before the first change of font are in its font, and none after it. The
    heading ends in a stop, a colon, a question mark or a dash, or is bold,
    and the text after it starts with a capital or a number."""
    letters = [k for k, c in enumerate(chars) if c[0].isalpha() and c[5] >= 0]
    if before.of_caption or len(before.text) < 30 or not letters or SENTENCE_END.search(before.text):
        return None

    def font(k):
        return SUBSET.sub("", char_font(textpage, chars[k][5]) or "")

    if font(letters[0]) != before.font or font(letters[-1]) == before.font:
        return None
    fonts = [font(k) for k in letters]
    change = next(n for n, f in enumerate(fonts) if f != before.font)
    if before.font in fonts[change:]:
        return None
    text = "".join(c[0] for c in chars)
    if FLOAT_NAME.match(text) or not 0 < (space_above(before, Line(chars)) or 0) <= NEXT_LINE * before.size:
        return None
    cut = letters[change]
    while cut and not text[cut - 1].isspace():      # a bracket or a number before the first letter
        cut -= 1
    if cut <= letters[change - 1] or not re.match(r"[(\[\"'\u2018\u201c]*[A-Z0-9]", text[cut:]):
        return None
    if text[:cut].rstrip()[-1:] not in tuple(".:?\u2014") and not bolder(textpage, chars[letters[0]][5], chars[letters[change]][5]):
        return None
    return cut


def line_angle(textpage, line):
    """The turn of the line's text in degrees (0, 90, 180, 270), from
    its middle character: text on a page turned sideways (a landscape
    table) runs up or down the page."""
    marked = [c[5] for c in line.chars if c[5] >= 0 and not c[0].isspace()]
    if not marked:
        return 0
    return char_angle(textpage, marked[len(marked) // 2])


# Superscripts (pdf_reading.superscripts): a digit whose box starts at
# least SUP_RAISE x the line's letter height above the letters' baseline
# and is at most SUP_HEIGHT x that height tall is raised.
SUP_RAISE = 0.25
SUP_HEIGHT = 0.85
PLAIN_LETTER = 0.8  # of a line's letter height: smaller ones are raised or lowered
SUBSET = re.compile(r"^[A-Z]{6}\+")     # before the name of a font of which a PDF holds a part
FONT_NAME = 128     # characters of a font's name read at once
_FLAGS, _NAME = ctypes.c_int(), ctypes.create_string_buffer(FONT_NAME)      # what char_font reads into
SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079")


def superscript_text(line):
    """The line's text with raised digits written as superscript digits
    ("I2" with a raised 2 -> "I\u00b2", "synthesis.12" -> "synthesis.\u00b9\u00b2").
    The baseline and height come from the line's letters; a line without
    letters is left as it is. One character for one, so offsets stay."""
    letters = [c for c in line.chars if c[0].isalpha()]
    if not letters:
        return line.text
    bottoms = sorted(c[2] for c in letters)
    heights = sorted(c[4] - c[2] for c in letters)
    base, height = bottoms[len(bottoms) // 2], heights[len(heights) // 2]
    if height <= 0:
        return line.text
    out = "".join(c[0].translate(SUPERSCRIPT_DIGITS)
                  if c[0] in "0123456789" and c[2] >= base + SUP_RAISE * height
                  and c[4] - c[2] <= SUP_HEIGHT * height else c[0]
                  for c in line.chars)
    return out.strip()


def char_font(textpage, index):
    """The font name of character index, or None."""
    import pypdfium2.raw as raw
    flags, buf = _FLAGS, _NAME
    # gives the length of the name (0: no font), and the name if it fits
    size = raw.FPDFText_GetFontInfo(textpage.raw, index, buf, FONT_NAME, ctypes.byref(flags))
    if not size:
        return None
    if size > FONT_NAME:        # a longer name is not cut short
        buf = ctypes.create_string_buffer(size)
        raw.FPDFText_GetFontInfo(textpage.raw, index, buf, size, ctypes.byref(flags))
    return buf.value.decode("latin-1")


def line_font(textpage, line):
    """The font of a line: the font name of its first and last letters if
    they are the same (a heading is set in one font), else None (a line
    that starts with an italic word, for example). If they differ, Greek
    and small letters are not asked ("Expression of TGF-\u03b2" ends in a
    symbol font). The mark of a font's subset ("ABCDEF+") is left out:
    one PDF may hold the same font twice."""
    letters = [c for c in line.chars if c[0].isalpha() and c[5] >= 0]
    if not letters:
        return None
    def ends(chars):    # a font may have an empty name; None: no font
        fonts = [char_font(textpage, c[5]) for c in (chars[0], chars[-1])]
        return [f and SUBSET.sub("", f) for f in fonts]
    first, last = ends(letters)
    if first is not None and first != last:
        plain = [c for c in letters if c[0].isascii() and c[4] - c[2] > PLAIN_LETTER * line.size]
        if plain and len(plain) < len(letters):
            first, last = ends(plain)
    return first if first is not None and first == last else None


def body_size(pages):
    """Size of the running text: the largest size with at least 15% of
    the characters in lines of 30 characters or more."""
    counts, total = Counter(), 0
    for lines in pages:
        for ln in lines:
            if len(ln.text) >= 30:
                counts[ln.size] += len(ln.text)
                total += len(ln.text)
    if not counts:
        return 0.0
    big = [s for s, n in counts.items() if n >= 0.15 * total]
    return max(big) if big else counts.most_common(1)[0][0]


def body_font(pages, body):
    """Font of the running text: the font with the most characters in
    long lines of the running-text size."""
    weights = Counter()
    for lines in pages:
        for ln in lines:
            if ln.font and len(ln.text) >= 30 and same_size(ln.size, body):
                weights[ln.font] += len(ln.text)
    return weights.most_common(1)[0][0] if weights else None


def line_style(line, body, font):
    """The style of a line for heading rules: its font and size, and
    whether it looks different from the running text (another font,
    such as the bold or italic cut, or another size). styled is None
    when the font is not known."""
    if line.font is None or font is None:
        return {"key": None, "styled": None}
    return {"key": (line.font, round(line.size, 1)),
            "styled": line.font != font or not same_size(line.size, body)}


BESIDE_GAP = 0.12       # x the letter height: a smaller gap is no space


def beside(before, line):
    """Whether a line goes on at the end of the line before, on the same
    baseline (pdfium starts a new line after a raised or lowered character:
    "mRNA m6" / "A writer"): 0 without a space between them, 1 with one;
    None for a line of its own."""
    if before.angle or line.angle or line.run_in_rest or not before.chars or not line.chars:
        return None
    ink = [c for c in before.chars if not c[0].isspace()]
    start = next((c for c in line.chars if not c[0].isspace()), None)
    if not ink or not start or not same_size(before.size, line.size):
        return None
    size = max(line.size, 1.0)
    gap = start[1] - max([c[3] for c in ink])
    if not -0.3 * size <= gap <= 0.6 * size:    # most lines: a new line of the text
        return None
    base = sorted(c[2] for c in ink)[len(ink) // 2]
    own = sorted(c[2] for c in line.chars if not c[0].isspace())
    if abs(base - own[len(own) // 2]) > 0.15 * size:
        return None
    return int(gap > BESIDE_GAP * size)


def baseline(line):
    """The height on the page of the line that its letters stand on: the
    middle one of their lower edges."""
    if line.base is None:
        low = sorted([c[2] for c in line.chars if c[0] > " "])
        line.base = low[len(low) // 2] if low else line.bottom
    return line.base


def space_above(before, line):
    """The distance from the line before down to a line of the same column
    (baseline to baseline, in points), or None: the line is the first of
    its column, or stands beside the line before."""
    if before.angle or line.angle or min(before.right, line.right) <= max(before.left, line.left):
        return None
    down = baseline(before) - baseline(line)
    return round(down, 1) if down > 0.3 * line.size else None


def line_room(lines):
    """For each line: (room, lead, firm). room = the space left between
    the end of the line and the right edge of its column (where the
    lines end that start near the same left edge, within two line
    heights: their upper quartile); lead = the width of the line's first
    word. If the next line's first word would have fitted in the room,
    the line break was meant: the end of a paragraph or of a list item.
    firm: at least four of those lines (this one may be one of them)
    reach that edge, so it is the column's and not only the end of the
    longest of a few short lines."""
    by_left = sorted(lines, key=lambda o: o.left)
    lefts = [o.left for o in by_left]
    out = []
    for ln in lines:
        reach = 2 * max(ln.size, 1.0)
        lo = bisect.bisect_left(lefts, ln.left - reach)
        hi = bisect.bisect_right(lefts, ln.left + reach)
        near = sorted(o.right for o in by_left[lo:hi])
        edge = near[(3 * len(near)) // 4]  # upper quartile: a wide table line is not the edge
        lead = first_word(ln)
        # room left over after the next line's first word and a space of
        # one line height (a safe margin over a real space)
        firm = sum(r >= edge - ln.size for r in near) > 3
        out.append((edge - ln.right - ln.size, lead, firm))
    return out


def is_prose(line, body):
    return (line.size >= PROSE_SIZE * body and line.blocks == 1
            and len(line.text) >= PROSE_LENGTH)


def is_section_heading(line, body):
    return (line.size >= PROSE_SIZE * body and line.blocks == 1
            and bool(SECTION_NUMBER.match(line.text)) and len(line.text.split()) <= 10
            and not SENTENCE_END.search(line.text))


def statement_starts(lines, j):
    """Whether a statement of the back matter starts at line j, in letters
    of any size: its heading ("Funding", or the run-in "Funding:"), and
    under it (or after the run-in heading) a line of text in one piece."""
    ln = lines[j]
    if j + 1 >= len(lines) or not ln.text[:1].isupper() or ln.blocks > 1:
        return False
    nxt = lines[j + 1]
    name = ln.text.strip().rstrip(":.").strip()
    if (common_part(name) != "back_matter" or TABLE_NOTE_NAMES.match(name)
            or nxt.blocks > 1 or len(nxt.text) < PROSE_LENGTH):
        return False
    return ln.run_in_head or (nxt.top <= ln.bottom + OVERLAP * ln.size
                              and abs(nxt.left - ln.left) <= ln.size
                              and ln.font != nxt.font)


# back-matter names that also stand in the notes of a table
TABLE_NOTE_NAMES = re.compile(r"abbreviations?|append|supp|open\s+access|footnotes", re.I)


def text_resumes(lines, j, body):
    """True if the running text starts again at line j: two lines of
    running text, a line of running text that ends a sentence, or a line
    of the running text's size that ends with ":" before one ("Main
    observations are:")."""
    ln = lines[j]
    nxt = lines[j + 1] if j + 1 < len(lines) else None
    if is_prose(ln, body) and (nxt is None or is_prose(nxt, body)
                               or SENTENCE_END.search(ln.text)):
        return True
    return (ln.size >= PROSE_SIZE * body and ln.blocks == 1 and ln.text.endswith(":")
            and nxt is not None and is_prose(nxt, body))


def table_letters(table, line, body):
    """Whether a line is in the letters of the table's lines so far, of
    another size than the running text."""
    if len(table) < 3 or same_size(line.size, body):
        return False
    return sum(same_size(ln.size, line.size) for ln in table) > len(table) / 2


HEADING_LINES = 3       # a heading over the running text has at most so many lines
HEADING_OVER = 0.8      # x the text height: the least space over it, under the table


def heading_over_text(table, text, body):
    """How many of the last lines of a table are the heading of the running
    text that starts right under them: lines in one piece (a number may
    stand apart) and one font, neither the text's nor that of the line
    before them, or larger than both, with space over the first one (or it
    is the first of its column), which starts with a capital letter or a
    number."""
    for n in range(1, min(HEADING_LINES, len(table) - 2) + 1):
        heading, before = table[-n:], table[-n - 1]
        first, last = heading[0], heading[-1]
        if last.font != first.font or not same_size(last.size, first.size):
            return 0
        if first.top <= before.top and before.bottom - first.top < HEADING_OVER * first.size:
            continue
        larger = first.size > 1.1 * max(text.size, before.size)
        apart = (first.font and first.font not in (text.font, before.font) or larger)
        return n if (apart and first.size >= 0.8 * body
                     and not any(ln.blocks > 1 + bool(SECTION_NUMBER.match(ln.text)) for ln in heading)
                     and (first.text[:1].isupper() or first.text[:1].isdigit())
                     and re.search(r"[^\W\d_]{4}", first.text) and not re.search(r"[.,;:]$", last.text)
                     and last.bottom - text.top <= 2 * last.size
                     and abs(first.left - text.left) <= 3 * last.size) else 0
    return 0


LETTERS_GAP = 1.5   # x the text height: long lines in a table's letters follow each other closer


def apart(table, line):
    """Whether a line stands further under the lines of a table than
    rows of text or notes do."""
    low = min(table, key=lambda ln: ln.bottom)
    return low.bottom - line.top > LETTERS_GAP * min(low.size, line.size)


def same_size(a, b):
    return abs(a - b) <= SAME_SIZE * max(a, b, 1.0)


# Captions CAPTION_START leaves out: a title after a dash or in quotes
# ("Table 1 - Characteristics", "Table 2 \u2018Experience\u2019 items"), or one
# that starts with a small letter or a number ("TABLE 1 siRNA sequences").
# The last kind is also how a sentence goes on ("Table 1 shows"): not
# with one of these words, and only with the label in capitals or in
# another size than the running text (is_caption).
LOOSE_CAPTION = re.compile(
    r"^(Table|TABLE|Figure|FIGURE|Fig\.?)\s*(?:[A-Za-z]?\d+|[IVX]{1,5}(?![A-Za-z]))\s+"
    r"(?:(?P<marked>[-\u2013\u2014]\s+\S|[\"'\u2018\u201c]\w)|(?=[a-z0-9])"
    r"(?!(?:shows?|showed|presents?|lists?|gives?|summari[sz]es?|provides?|reports?|describes?|"
    r"displays?|depicts?|demonstrates?|illustrates?|compares?|details?|contains?|outlines?|"
    r"includes?|indicates?|reveals?|suggests?|represents?|highlights?|offers?|reflects?|"
    r"and|or|to|for|in|of|the|with|is|are|was|were|as|by|from|on|at|that|which|also|below|above)"
    r"\b)\S)")
# "Table. Characteristics" (the only table, without a number) and the
# "Extended Data Table 2" of the Nature journals
UNNUMBERED_CAPTION = re.compile(r"(Table|TABLE)[.:]\s+[A-Z]")
EXTENDED_CAPTION = re.compile(r"Extended Data (Table|Figure|Fig\.?)\s*\d+\b")


def caption_label(line, body):
    """The word of a caption's label ("Table", "Fig.") that starts a
    line, or None."""
    text = line.text
    m = (CAPTION_START.match(text) or UNNUMBERED_CAPTION.match(text)
         or EXTENDED_CAPTION.match(text))
    if m:
        return m.group(1)
    m = LOOSE_CAPTION.match(text)
    if m and (m.group("marked") or m.group(1).isupper() or not same_size(line.size, body)):
        return m.group(1)
    return None


def is_caption(lines, k, body):
    label = caption_label(lines[k], body)
    if not label:
        return None
    if k > 0:
        before = lines[k - 1]
        far = before.bottom - lines[k].top > 0.6 * max(lines[k].size, 1.0) or before.top < lines[k].bottom
        if not (SENTENCE_END.search(before.text) or before.text.endswith(":") or far
                or not same_size(before.size, lines[k].size) or wide_gap(before, CAPTION_GAP)):
            return None     # the words go on from the line before (not from the cells of a table)
    return "table" if label.lower().lstrip("e").startswith("tab") else "figure"


OVERLAP = 0.3  # share of the caption size two caption lines' boxes may overlap
CAPTION_GAP = 1.5  # a gap between words this many heights wide: not a caption line
CAPTION_RULE = 0.5  # a rule over this share of the caption's width ends it
BARE_LABEL = re.compile(r"\W*e?Table\s*[A-Za-z]?\w+\W*", re.IGNORECASE)     # "Table 2." without a title


def wide_gap(line, gap):
    """Whether two words of the line, side by side, are more than gap x
    its size apart (the gutter between two cells; a wrapped line, back to
    the left, does not count)."""
    last = None
    for c in line.chars:
        if c[0].isspace():
            continue
        if last is not None and c[1] - last > gap * max(line.size, 1.0):
            return True
        last = c[3]
    return False


def wrapped_caption(lines, k, j):
    """Index after the last line of a caption in the size of the running
    text, whose lines up to j are known: the next lines are its own when
    they follow closely, in one piece, and go on the line before (a line
    as long as running text, or the short end of a sentence). A block of
    more than MAX_CAPTION_LINES lines is not a caption: j."""
    end = j
    while end < len(lines):
        ln, prev = lines[end], lines[end - 1]
        close = -OVERLAP * ln.size <= prev.bottom - ln.top <= 0.8 * max(ln.size, 1.0)
        if (not close or not same_size(ln.size, lines[j - 1].size) or ln.blocks > 1
                or wide_gap(ln, CAPTION_GAP) or CAPTION_START.match(ln.text)
                or (len(ln.text) < PROSE_LENGTH and not (
                    not SENTENCE_END.search(prev.text)
                    and (ln.text[:1].islower() or SENTENCE_END.search(ln.text))))):
            break
        end += 1
        if end - k > MAX_CAPTION_LINES:
            return j
    # a line is wrapped when the first word of the next one had no room
    # left on it; else the next line is not the caption's (a table row, text)
    edge = max(ln.right for ln in lines[j - 1:end])
    for i in range(j, end):
        if lines[i - 1].right + first_word(lines[i]) + lines[i].size < edge:
            return i
    return end


def first_word(line):
    """The width of the first word of a line."""
    word = []
    for c in line.chars:
        if c[0].isspace():
            if word:
                break
            continue
        word.append(c)
    return word[-1][3] - word[0][1] if word else 0.0


def caption_end(lines, k, body):
    """Index after the last line of the caption that starts at line k.
    For a table, a description under the caption in the size of the
    running text (PMC author manuscripts) belongs to it when it ends at
    smaller type close below, the table."""
    end = j = title_end(lines, k, body)
    if not caption_label(lines[k], body).lower().lstrip("e").startswith("tab"):
        return end
    angle = lines[k].angle
    while j < len(lines) and j - k < MAX_CAPTION_LINES:
        ln = lines[j]
        if (ln.size < PROSE_SIZE * body or ln.blocks > 1 or ln.angle != angle
                or wide_gap(ln, CAPTION_GAP) or CAPTION_START.match(ln.text)
                or not -OVERLAP * ln.size <= lines[j - 1].bottom - ln.top <= 0.8 * ln.size):
            break
        j += 1
    if (end < j < len(lines) and lines[j].size < PROSE_SIZE * body and lines[j].angle == angle
            and -OVERLAP * body <= lines[j - 1].bottom - lines[j].top <= 2 * body):
        return j
    return end


def rule_between(lines, k, i, rules):
    """The rule between line i - 1 and line i, over CAPTION_RULE of the
    width of the lines from k on, or None. rules: (left, y, right) of
    each (joined_rules)."""
    before, ln = lines[i - 1], lines[i]
    left = min(x.left for x in lines[k:i + 1])
    right = max(x.right for x in lines[k:i + 1])
    slack = OVERLAP * ln.size
    return next(((a, y, b) for a, y, b in rules
                 if ln.top - slack <= y <= before.bottom + slack
                 and min(b, right) - max(a, left) >= CAPTION_RULE * (right - left)), None)


def goes_on(before, ln, right):
    """Whether line ln goes on with the text of the line before: its first
    word had no room left before the point right, and it starts with a
    small letter or, at the same left edge and in one piece, is itself
    full or ends like a sentence."""
    first = re.match(r"\S+", ln.text)
    if not first or before.right + (ln.right - ln.left) * (len(first[0]) + 1) / len(ln.text) <= right:
        return False
    return ln.text[0].islower() or (
        abs(ln.left - before.left) <= 0.5 * ln.size and ln.blocks == 1 and not wide_gap(ln, 1.0)
        and (ln.right >= right - 3 * ln.size or ln.text.rstrip()[-1:] in ".;"))


def caption_to_rule(lines, k, end, rules):
    """The end of a table's caption (caption_end) put right by the rules
    of the page: many tables have one between the caption and the column
    headings, which are often set in the caption's size. A line of the
    caption under a rule is the table's first line (not the title under a
    bare label, "Table 2", nor the rest of a sentence, goes_on: some
    journals draw a rule under every line). Without such a line, the next
    lines are the caption's when a rule lies under them: each in one
    piece, close to the line above, at the caption's left edge or in its
    middle."""
    for i in range(k + 1, end):
        rule = rule_between(lines, k, i, rules)
        if rule and not (i == k + 1 and BARE_LABEL.fullmatch(lines[k].text)
                         or goes_on(lines[i - 1], lines[i], rule[2])):
            return i
    i = end
    while i + 1 < len(lines) and i - end < MAX_CAPTION_LINES and not rule_between(lines, k, i, rules):
        ln, before = lines[i], lines[i - 1]
        aside = (ln.left > min(x.left for x in lines[k:end]) + ln.size
                 and abs(ln.left + ln.right - before.left - before.right) > 2 * ln.size)
        # the rest of the line, cut by a raised or lowered letter ("R2")
        rest = (abs(ln.bottom - before.bottom) <= 0.5 * ln.size
                and before.left < ln.left <= before.right + 0.5 * ln.size)
        if (ln.angle != before.angle or wide_gap(ln, 1.0) or CAPTION_START.match(ln.text)
                or not rest and (aside or not -0.5 * ln.size <= before.bottom - ln.top <= ln.size)):
            return end
        i += 1
        if rule_between(lines, k, i, rules):
            return i
    return end


def title_end(lines, k, body):
    """Index after the last line of the caption's own type (caption_end).
    A figure's legend in small letters may have MAX_LEGEND_LINES lines and
    go on at the top of the next column."""
    first = lines[k]
    plain = same_size(first.size, body)
    bare = re.fullmatch(r"(e?Table|TABLE|e?Figure|FIGURE|Fig\.?)\s*([A-Za-z]?\d+|[IVX]+)\.?", first.text)
    title = lines[k + 1] if bare and k + 1 < len(lines) else None
    # a bare label over a title in the size of the running text
    titled = (title and same_size(title.size, body) and title.blocks == 1
              and -OVERLAP * title.size <= first.bottom - title.top <= 0.8 * title.size)
    if plain or titled:
        # A caption in the size of the running text cannot be told from
        # it by size: only its first line, or the line after a bare
        # label ("Table 2" / "Table 2.")
        j = k + 2 if title else k + 1
        return wrapped_caption(lines, k, j)
    j = k + 1
    figure = caption_label(first, body).lower().lstrip("e").startswith("fig")
    limit = (MAX_LEGEND_LINES if figure and first.size < PROSE_SIZE * body
             else MAX_CAPTION_LINES)
    while j < len(lines) and j - k < limit:
        ln, prev = lines[j], lines[j - 1]
        if (limit == MAX_LEGEND_LINES and ln.bottom > prev.top and ln.left > prev.left
                and same_size(ln.size, first.size) and ln.blocks == 1 and len(ln.text) >= PROSE_LENGTH
                and not CAPTION_START.match(ln.text)
                and (ln.text[:1] in "([" or ln.text[:1].islower() and not SENTENCE_END.search(prev.text))):
            j += 1      # the legend goes on at the top of the next column
            continue
        # the boxes of tight lines may overlap a little (tall letters)
        close = -OVERLAP * first.size <= prev.bottom - ln.top <= 0.8 * max(first.size, 1.0)
        aside = (not figure and ln.left > max(x.right for x in lines[k:j]) + ln.size
                 and ln.top < prev.bottom + OVERLAP * ln.size)
        if (not (close and same_size(ln.size, first.size)) or ln.blocks > 1 or aside
                # a gap of a table between words: a header row of the
                # table, set in the caption's size
                or wide_gap(ln, CAPTION_GAP)
                or CAPTION_START.match(ln.text)):
            break
        j += 1
    return j


def drawings(page):
    """Boxes (left, bottom, right, top) of the drawings and pictures of a
    page, joined when they touch."""
    width, height = page.get_size()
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
    merged = True
    while merged:
        merged = False
        out = []
        for b in boxes:
            for o in out:
                if b[0] <= o[2] + 2 and o[0] <= b[2] + 2 and b[1] <= o[3] + 2 and o[1] <= b[3] + 2:
                    o[:] = [min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3])]
                    merged = True
                    break
            else:
                out.append(list(b))
        boxes = out
    return [b for b in boxes
            if b[2] - b[0] >= MIN_DRAWING and b[3] - b[1] >= MIN_DRAWING
            and (b[2] - b[0]) * (b[3] - b[1]) < PAGE_SHARE * width * height]


OUTLINED = (1, 2, 5, 6)     # the text render modes that draw the outlines of the letters
FILL_WHITE = 250     # a colour of these values (0 to 255) or more is white
FILL_BLACK = 40      # a colour under these values is black
STROKE = 4.0         # points: a line shorter than this is no part of a rule
SIDE = 8.0           # points: strokes that make a line this long are kept (the side of a cell)
STROKE_GAP = 1.0     # points: strokes this near to each other are one line
SAME_LEVEL = 1.0     # points: strokes no further apart than this are on one line
EDGE = 15.0          # points: the box around a table is at most this far from its text
RULE_HEIGHT = 2.0    # points: a thinner, wide path is a horizontal rule
# "Table 2", "TABLE A1" at the start of a table's label (for continuations)
CONTINUED_FROM = re.compile(r"^((?:e?Table|TABLE)\s*(?:[A-Za-z]?\d+|[IVX]{1,5}(?![A-Za-z])))")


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


def turn_box(box, angle):
    """A box (left, bottom, right, top) in the frame of text turned by
    angle degrees, so that the text runs left to right."""
    left, bottom, right, top = box
    # pdfium counts the angle clockwise
    if angle == 270:    # text runs up the page
        return bottom, -right, top, -left
    if angle == 90:     # text runs down the page
        return -top, left, -bottom, right
    if angle == 180:
        return -right, -top, -left, -bottom
    return box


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
NOTE_MARK = 6        # letters: a mark set apart from its note ("a", "Note:") is no cell


# The start of a note under a table: "Note.", "Abbreviations:", "Values are
# mean", "* P < 0.05 against", "CI, confidence interval;", "BMI: body mass index"
NOTE_START = re.compile(
    r"(?:notes?\s*[.:\u2014-]|abbreviations?\b|sources?\s*:|level of significance|significance (?:codes?|levels?)\b"
    r"|statistical(?:ly)? significan\w+|adjusted for\b|models?\s(?:\S\s)?(?:was|were|is|are)?\s?adjusted\b"
    r"|(?:values?|data|results|numbers)\s+(?:in\s\w+\s)?(?:are|is|were|was|represent|presented|expressed|shown)\b"
    r"|p[\s-]*values?\s+(?:are|is|were|was|from|calculated|obtained)\b"
    r"|[*\u2020\u2021\u00a7\u00b6#]+\s*[^\W\d_].{12,}"
    r"|(?-i:(?=[\w-]*[A-Z][\w-]*[A-Z])[A-Za-z][\w%/&+-]{1,9})\s*(?:[,:=]|indicates?\b|denotes?\b)\s*[a-z][\w' -]{5,})", re.I)


def is_note_line(line):
    """One block of text that is not a row of values ("Total 12 (3.1) 14
    (2.9)", a row whose columns are close together)."""
    words = line.text.split()
    values = sum(any(ch.isdigit() for ch in w) or w in "-\u2013\u2014" for w in words)
    return line.blocks == 1 and not (len(words) >= 3 and values >= 0.5 * len(words))


def split_notes(lines, rules):
    """(lines of a table, lines of the notes under it). The notes are the
    last lines (is_note_line) that lie under the rule that closes the
    table (a rule over FULL_RULE of its width, with another above it and
    rows between the two; not when another closes it under the last line
    and more lines lie under this one than above it), or that are set
    smaller than the table (NOTE_SIZE), or that follow a line which starts
    as a note does (NOTE_START), alone at the table's left edge. Lines
    side by side are cells: then there are no notes.
    rules: joined_rules."""
    try:
        from .table_grid import FULL_RULE
    except ImportError:
        from table_grid import FULL_RULE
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
                  if min(c, right) - max(a, left) >= FULL_RULE * (right - left) and y <= order[0].top + 2)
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
        if (NOTE_START.match(ln.text) and ln.left <= left + 2 * usual
                and not any(o is not ln and len(o.text) > NOTE_MARK
                            and o.bottom < (ln.top + ln.bottom) / 2 < o.top for o in order)):
            while k > RULED_LINES and len(order[k - 1].text) <= 2 and order[k - 1].bottom < ln.top:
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


def table_cells(lines, page_rules, textpage=None, page_fills=(), close=True):
    """Rows and columns of a table from its lines (table_grid). A table
    whose lines run up or down the page (a landscape table) is turned
    first, with its rules. close: look for columns set close to each other
    too (table_grid.cut_at_wide_spaces); not to tell whether lines are a table."""
    try:
        from .table_grid import build
    except ImportError:
        from table_grid import build
    angles = Counter(ln.angle for ln in lines)
    angle = angles.most_common(1)[0][0] if angles else 0
    # lines turned another way are not the table's (a page footer on a
    # page turned sideways)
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
    left = min(p["left"] for p in pieces)
    right = max(p["right"] for p in pieces)
    top = max(p["top"] for p in pieces)
    bottom = min(p["bottom"] for p in pieces)
    width = max(right - left, 1.0)
    ys = [(y, (min(b, right) - max(a, left)) / width, a, b) for a, y, b in page_rules
          if bottom - 2 <= y <= top + 2 and min(b, right) - max(a, left) >= 0.3 * width]
    # shorter ones too: a rule under a heading over some columns
    ys += [(y, 0.0, a, b) for a, y, b in page_rules
           if bottom - 2 <= y <= top + 2 and 0 < min(b, right) - max(a, left) < 0.3 * width]
    sides = [s for s in sides if left - EDGE <= s[0] <= right + EDGE and s[1] < top and s[2] > bottom]
    return build(pieces, ys, [ln.text for ln in notes], page_fills, sides=sides)


# Tables from the structure tree of a tagged PDF (Table > TR > TH / TD):
# used for a captioned table when the tagged table holds TAG_COVER of its
# letters, else the grid is rebuilt from positions (table_grid)
TAG_COVER = 0.8
TAG_OUT = 0.2    # a last line with less of its letters in the tagged table is a note


def _wide(fn, *args):
    """A UTF-16 string from a pdfium getter that takes (..., buffer, length)."""
    n = fn(*args, None, 0)
    if n <= 2:
        return ""
    buf = ctypes.create_string_buffer(n)
    fn(*args, ctypes.cast(buf, ctypes.c_void_p), n)
    return buf.raw[:n - 2].decode("utf-16-le", "replace")


# Spans of more rows or columns are cut to this, as in HTML and for XML
MAX_SPAN = 1000


def _span_attr(el, name):
    """The ColSpan / RowSpan of a structure element (1 if not given or not
    readable with this pdfium), at most MAX_SPAN."""
    import pypdfium2.raw as raw
    if not hasattr(raw, "FPDF_StructElement_Attr_GetValue"):
        return 1
    for i in range(raw.FPDF_StructElement_GetAttributeCount(el)):
        attr = raw.FPDF_StructElement_GetAttributeAtIndex(el, i)
        if not attr:
            continue
        value = raw.FPDF_StructElement_Attr_GetValue(attr, name.encode())
        if value:
            out = ctypes.c_float()
            if raw.FPDF_StructElement_Attr_GetNumberValue(value, ctypes.byref(out)):
                # an endless span (or not a number) is not a span
                return int(min(MAX_SPAN, max(1, out.value))) if out.value == out.value else 1
    return 1


def _mcids(el, out):
    import pypdfium2.raw as raw
    k = raw.FPDF_StructElement_GetMarkedContentID(el)
    if k >= 0:
        out.add(k)
    for i in range(raw.FPDF_StructElement_CountChildren(el)):
        child = raw.FPDF_StructElement_GetChildAtIndex(el, i)
        if child:
            _mcids(child, out)
        else:
            m = raw.FPDF_StructElement_GetChildMarkedContentID(el, i)
            if m >= 0:
                out.add(m)
    return out


def tagged_tables(page):
    """The tables of a page's structure tree: for each, a list of cells
    (row, col, col_span, row_span, header, marked-content ids), rows and
    columns from 1 (row spans shift the cells of the rows below)."""
    import pypdfium2.raw as raw
    tree = raw.FPDF_StructTree_GetForPage(page.raw)
    if not tree:
        return []
    tables = []

    def rows_of(el, in_head, out):
        kind = _wide(raw.FPDF_StructElement_GetType, el)
        if kind == "TR":
            out.append((el, in_head))
            return
        for i in range(raw.FPDF_StructElement_CountChildren(el)):
            child = raw.FPDF_StructElement_GetChildAtIndex(el, i)
            if child and _wide(raw.FPDF_StructElement_GetType, child) != "Table":
                rows_of(child, in_head or kind == "THead", out)

    def walk(el):
        kind = _wide(raw.FPDF_StructElement_GetType, el)
        if kind == "Table":
            rows = []
            for i in range(raw.FPDF_StructElement_CountChildren(el)):
                child = raw.FPDF_StructElement_GetChildAtIndex(el, i)
                if child:
                    rows_of(child, False, rows)
            cells, taken = [], set()
            for r, (tr, in_head) in enumerate(rows, 1):
                col = 1
                for i in range(raw.FPDF_StructElement_CountChildren(tr)):
                    td = raw.FPDF_StructElement_GetChildAtIndex(tr, i)
                    if not td:
                        continue
                    ck = _wide(raw.FPDF_StructElement_GetType, td)
                    if ck not in ("TD", "TH"):
                        continue
                    while (r, col) in taken:
                        col += 1
                    cs, rs = _span_attr(td, "ColSpan"), _span_attr(td, "RowSpan")
                    for dr in range(rs):
                        for dc in range(cs):
                            taken.add((r + dr, col + dc))
                    cells.append(dict(row=r, col=col, col_span=cs, row_span=rs, th=ck == "TH",
                                      head=in_head, mcids=_mcids(td, set())))
                    col += cs
            if cells:
                tables.append(cells)
            return
        for i in range(raw.FPDF_StructElement_CountChildren(el)):
            child = raw.FPDF_StructElement_GetChildAtIndex(el, i)
            if child:
                walk(child)

    for i in range(raw.FPDF_StructTree_CountChildren(tree)):
        el = raw.FPDF_StructTree_GetChildAtIndex(tree, i)
        if el:
            walk(el)
    raw.FPDF_StructTree_Close(tree)
    return tables


TAGGED_PAGE_SHARE = 0.6   # a tagged table with more of the page's letters is not trusted


def tagged_ids(tables, mcid_of, lines):
    """(mcid of each character index, [set of marked-content ids of each
    tagged table of the page]), leaving out a table that holds more than
    TAGGED_PAGE_SHARE of the page's letters (a broken tree that tags the
    running text as a table)."""
    if not tables:
        return [], []
    letters = [mcid_of[c[5]] for ln in lines for c in ln.chars
               if c[0].strip() and 0 <= c[5] < len(mcid_of)]
    out = []
    for cells in tables:
        ids = set().union(*(c["mcids"] for c in cells))
        if letters and sum(m in ids for m in letters) <= TAGGED_PAGE_SHARE * len(letters):
            out.append(ids)
    return mcid_of, out


def same_tagged_table(taken, line, tag_ids):
    """Whether line is in the tagged table that holds most of the table
    lines taken so far (TAG_COVER of the letters of each): it is a cell,
    though it looks like running text."""
    if not tag_ids or not tag_ids[1] or not taken:
        return False
    mcid_of, tables = tag_ids

    def share(lines, ids):
        ms = [mcid_of[c[5]] for ln in lines for c in ln.chars
              if c[0].strip() and 0 <= c[5] < len(mcid_of)]
        return sum(m in ids for m in ms) / len(ms) if ms else 0.0

    best = max(tables, key=lambda ids: share(taken, ids))
    return share(taken, best) >= TAG_COVER and share([line], best) >= TAG_COVER


def cells_from_tags(lines, tables, mcid_of, grid=None, later=False):
    """Cells of a table from a tagged table (tagged_tables) that holds
    TAG_COVER of the letters of its lines, or None. Each cell's text: its
    characters in the order of the lines, lines joined with a space. A
    row is a header row when it is in THead, or (no THead) when it is
    the first row and all its cells are TH. grid: the cells rebuilt from
    positions. They are the better ones (None is returned) when the tags
    put two cells of a row in the first column or leave out the headings
    (untagged_head; not asked when the table may be a later part of one
    (later): repeated headings are often not tagged and come from the
    first part). They also show which headings stand over several columns
    when the tags do not (spans_from_grid)."""
    try:
        from .table_grid import tagged_header
    except ImportError:
        from table_grid import tagged_header
    letters = [(c, k) for k, ln in enumerate(lines) for c in ln.chars if c[0].strip() and c[5] >= 0]
    if not letters or not tables:
        return None
    # of the tables that cover the lines, the one with the most letters: a
    # heading row tagged as a table of its own covers all lines up to its end
    best, most, best_end, inside_best = None, 0, len(lines), []
    for cells in tables:
        ids = set().union(*(c["mcids"] for c in cells))
        inside = [0] * len(lines)
        count = [0] * len(lines)
        for c, k in letters:
            count[k] += 1
            inside[k] += c[5] < len(mcid_of) and mcid_of[c[5]] in ids
        end = len(lines)
        while end > 0 and inside[end - 1] < TAG_OUT * max(count[end - 1], 1):
            end -= 1    # the notes under the table have no tag of it
        if sum(inside) > most and sum(inside[:end]) >= TAG_COVER * sum(count[:end]):
            best, most, best_end, inside_best = cells, sum(inside), end, inside
    if best is None or len({c["row"] for c in best}) < 2:
        return None
    owner = {}
    for n, c in enumerate(best):
        for m in c["mcids"]:
            owner[m] = n
    texts, extent = {}, {}
    angles = Counter(ln.angle for ln in lines)
    angle = angles.most_common(1)[0][0] if angles else 0
    for ln in lines:
        parts, last = {}, None
        for ch in ln.chars:
            n = owner.get(mcid_of[ch[5]]) if 0 <= ch[5] < len(mcid_of) else None
            if n is None and ch[0].isspace():
                n = last    # a space without a tag, between two words of a cell
            last = n if n is not None else last
            if n is not None:
                parts.setdefault(n, []).append(ch[0])
                if ch[0].strip():
                    x0, _, x1, _ = turn_box(ch[1:5], angle)
                    a, b = extent.get(n, (x0, x1))
                    extent[n] = (min(a, x0), max(b, x1))
        for n, chars in parts.items():
            piece = "".join(chars).strip()
            if piece:
                texts.setdefault(n, []).append(piece)
    # rows with no text (empty tagged rows) are left out
    filled = sorted({c["row"] for n, c in enumerate(best) if texts.get(n)})
    renum = {r: k for k, r in enumerate(filled, 1)}
    cells = [(n, c) for n, c in enumerate(best) if c["row"] in renum]
    rows = sorted(renum.values())

    def row_cells(r):
        return [(n, c) for n, c in cells if renum[c["row"]] == r and texts.get(n)]
    # header rows: THead; else the leading rows of TH cells only; else
    # the leading rows whose texts are header cells of the grid rebuilt
    # from positions; else the first row
    head = {renum[c["row"]] for _, c in cells if c["head"]}
    if not head:
        for r in rows:
            if all(c["th"] for _, c in row_cells(r)):
                head.add(r)
            else:
                break
    if not head and grid:
        norm = lambda s: re.sub(r"\W+", "", s).lower()
        grid_head = {norm(c["text"]) for c in grid if c["role"] == "header"}
        for r in rows:
            if all(norm(" ".join(texts[n])) in grid_head for n, _ in row_cells(r)):
                head.add(r)
            else:
                break
    if not head or len(head) == len(rows):
        head = {rows[0]} if len(rows) > 1 else set()
    # columns from the x positions of the rows with the most cells (a
    # row tagged without its empty cells, or without the span of a cell
    # over several columns, would shift its cells to the left)
    per_row = {r: [(n, c) for n, c in cells if renum[c["row"]] == r] for r in rows}
    most = max(len(v) for v in per_row.values())
    ranges = {}
    for r, v in per_row.items():
        if len(v) == most and all(c["col_span"] == 1 for _, c in v):
            for n, c in v:
                if n in extent:
                    a, b = ranges.get(c["col"], extent[n])
                    ranges[c["col"]] = (min(a, extent[n][0]), max(b, extent[n][1]))
    place = {}
    spans = sorted(ranges.items())
    # only when the columns lie side by side, in order
    if len(spans) >= 2 and all(spans[k][1][1] <= spans[k + 1][1][0] + 1
                               for k in range(len(spans) - 1)):
        for n, c in cells:
            if n not in extent:
                continue
            a, b = extent[n]
            hit = [k for k, (x, y) in spans if min(b, y) - max(a, x) > 0]
            if hit and len(hit) < c["col_span"] <= len(spans):
                # a short heading centred over the columns of its span:
                # the columns around it whose middle is nearest to its own
                keys = [k for k, _ in spans]
                first, last = keys.index(hit[0]), keys.index(hit[-1])
                starts = range(max(0, last - c["col_span"] + 1),
                               min(first, len(keys) - c["col_span"]) + 1)
                if starts:
                    s = min(starts, key=lambda s: abs(
                        ranges[keys[s]][0] + ranges[keys[s + c["col_span"] - 1]][1] - a - b))
                    hit = keys[s:s + c["col_span"]]
            if hit:
                place[n] = (hit[0], hit[-1] - hit[0] + 1)
            elif b < spans[0][1][0] and spans[0][0] > 1:
                # left of all: a label, when the rows with the most cells have none
                place[n] = (spans[0][0] - 1, 1)
            else:  # between columns: the nearest
                place[n] = (min(spans, key=lambda s: max(s[1][0] - b, a - s[1][1]))[0], 1)
    out = []
    for n, c in cells:
        col, span = place.get(n, (c["col"], c["col_span"]))
        out.append(dict(row=renum[c["row"]], col=col, col_span=span,
                        row_span=c["row_span"], role="header" if renum[c["row"]] in head else "body",
                        text=join_lines(texts.get(n, []))))
    single = {id(o) for o, (_, c) in zip(out, cells) if 1 in (c["col_span"], o["col_span"])}
    width = max((c["col"] + c["col_span"] - 1 for c in out), default=1)
    # the last rows, one cell each, from one that starts as a note does:
    # notes that were tagged as rows
    alone = {}
    for c in out:
        if c["text"].strip():
            alone.setdefault(c["row"], []).append(c)
    first = len(rows) + 1
    while first - 1 > 2 and len(alone.get(first - 1, [])) == 1 and alone[first - 1][0]["role"] == "body":
        first -= 1
    first = next((r for r in range(first, len(rows) + 1) if NOTE_START.match(alone[r][0]["text"])), None)
    if first:
        out = [c for c in out if c["row"] < first] + [
            dict(alone[r][0], col=1, col_span=width, row_span=1, role="note") for r in range(first, len(rows) + 1)]
    out += [dict(row=len(rows) + k, col=1, col_span=width, row_span=1, role="note", text=ln.text)
            for k, ln in enumerate((ln for ln in lines[best_end:] if ln.text), 1)]
    if grid and (not later and untagged_head(lines, inside_best, grid) or two_labels(out)):
        return None     # the grid from the positions is the better one
    if grid:
        spans_from_grid(out, grid, single)
        places_from_grid(out, grid)
    return tagged_header(out)


def two_labels(cells):
    """Whether a body row has two cells in the first column."""
    at = Counter(c["row"] for c in cells if c["col"] == 1 and c["role"] == "body" and c["text"].strip())
    return any(n > 1 for n in at.values())


def untagged_head(lines, inside, grid):
    """Whether the tags leave out the headings: the first lines of the
    table have no letter in them, and all headings of the grid rebuilt
    from positions (two or more) are in these lines. inside: the number
    of tagged letters of each line."""
    def norm(text):
        return re.sub(r"\W+", "", text).lower()
    first = next((k for k, n in enumerate(inside) if n), len(lines))
    above = norm("".join(ln.text for ln in lines[:first]))
    heads = [norm(c["text"]) for c in grid if c["role"] == "header" and norm(c["text"])]
    return len(heads) >= 2 and all(head in above for head in heads)


def spans_from_grid(cells, grid, single):
    """Headings over several columns that the tags give one column
    (single: the id of each such cell). A heading that stands over
    several columns of values, its own among them, in the grid rebuilt
    from positions does here too, when the tags have nothing else there
    in its row. So does a heading over the whole grid. Only when both
    have as many columns: else a column of one is another in the other.
    Changes the cells."""
    def norm(text):
        return re.sub(r"\W+", "", text).lower()

    def columns(c):
        return set(range(c["col"], c["col"] + c["col_span"]))
    width = max(g["col"] + g["col_span"] - 1 for g in grid)
    if max(c["col"] + c["col_span"] - 1 for c in cells) != width:
        return
    heads = [g for g in grid if g["role"] == "header" and (g["col"] > 1 or g["col_span"] == width)]
    for c in [c for c in cells if id(c) in single and c["role"] == "header" and c["text"].strip()]:
        wide = [g for g in heads if g["col_span"] > c["col_span"] and c["col"] in columns(g)
                and norm(g["text"]) == norm(c["text"])]
        beside = [o for o in cells if o is not c and o["row"] == c["row"]]
        if len(wide) == 1 and not any(o["text"].strip() and columns(o) & columns(wide[0]) for o in beside):
            c["col"], c["col_span"] = wide[0]["col"], wide[0]["col_span"]
            cells[:] = [o for o in cells if o["text"].strip() or o["row"] != c["row"] or not columns(o) & columns(c)]


def places_from_grid(cells, grid):
    """Rows of headings that the tags put in the wrong columns: a heading
    lies over another one of its row, or one over several columns starts
    at the first column, where the grid rebuilt from positions has it
    further right. The headings of such a row take their columns from the
    grid, where each has one place, when they do not lie over each other
    there. Not when a heading over several columns has only one in the
    grid (it was not seen there), but for one that starts at the first
    column (tags often draw a heading over the labels as well); and only
    when both have as many columns. Changes the cells."""
    def norm(text):
        return re.sub(r"\W+", "", text).lower()

    def columns(place):
        return set(range(place[0], place[0] + place[1]))
    if max(c["col"] + c["col_span"] for c in cells) != max(g["col"] + g["col_span"] for g in grid):
        return
    known, rows = {}, {}
    for g in grid:
        if g["role"] == "header":
            known.setdefault(norm(g["text"]), set()).add((g["col"], g["col_span"]))
    for c in cells:
        if c["role"] == "header" and norm(c["text"]):
            rows.setdefault(c["row"], []).append(c)
    for row in rows.values():
        old = [(c["col"], c["col_span"]) for c in row]
        new = [min(at) if len(at) == 1 else None for at in (known.get(norm(c["text"]), ()) for c in row)]
        wrong = [k for k, (a, b) in enumerate(zip(old, new))
                 if any(columns(a) & columns(o) for j, o in enumerate(old) if j != k)
                 or a[0] == 1 < a[1] and b and b[0] > 1]
        places = [b or a for a, b in zip(old, new)]
        if (wrong and all(new[k] and (new[k][1] > 1 or 1 in (old[k][0], old[k][1])) for k in wrong)
                and sum(p[1] for p in places) == len(set().union(*map(columns, places)))):
            for c, (col, span) in zip(row, places):
                c["col"], c["col_span"] = col, span


def inside(line, box):
    """True if most characters of the line are inside the box."""
    chars = [c for c in line.chars if not c[0].isspace()]
    if not chars:
        return False
    n = sum(box[0] - 1 <= (c[1] + c[3]) / 2 <= box[2] + 1
            and box[1] - 1 <= (c[2] + c[4]) / 2 <= box[3] + 1 for c in chars)
    return n >= 0.6 * len(chars)


def join_lines(texts):
    """Join lines with spaces, but not after a line-end hyphen mark."""
    out = ""
    for t in texts:
        out += t if (not out or out.endswith("\ufffe")) else " " + t
    return out


# Tables without a caption on their page (option captionless_tables)
RULED_WIDTH = 0.3      # a rule this share of the page's text width or wider
RULED_LINES = 3        # at least this many lines between the rules
RULED_PROSE = 0.3      # at most this share of them running text
RULED_CONTINUED = "(continued)"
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


def part_heading_line(line, body):
    """A line that names a part of the paper in letters larger than the
    running text: not a line of a table, also between its rules."""
    return line.size > 1.1 * body and common_part(line.text) in ("methods", "results", "discussion")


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
    ..."). Not a box ("Box 1": boxes stay running text), and
    not two columns of long cells (median >= RULED_LONG characters in
    both: a page of two-column text, such as the back matter, between
    rules). Not on the first page (title, authors and abstract
    boxes between rules). Rules close together (a header rule)
    belong to one table; a gap between rules that holds only running text
    ends it, and so does an empty gap. Returns a list of (line indices, cells); the label is set by
    read_layout (a table continued from an earlier page, or none)."""
    free = [k for k, ln in enumerate(lines) if k not in taken and not repeated(ln.text)]
    if len(free) < RULED_LINES:
        return []
    left = min(lines[k].left for k in free)
    right = max(lines[k].right for k in free)
    page_rules = rules_and_fills(page)[0] if page_rules is None else page_rules
    wide = sorted((r for r in joined_rules(page_rules) if r[2] - r[0] >= RULED_WIDTH * (right - left)),
                  key=lambda r: -r[1])
    if len(wide) < 2:
        return []

    def between(top, bottom):
        return [k for k in free if bottom < (lines[k].top + lines[k].bottom) / 2 < top]

    out, i = [], 0
    while i < len(wide) - 1:
        j = i
        # extend down while the band to the next rule is not running text
        while j + 1 < len(wide):
            band = between(wide[j][1], wide[j + 1][1])
            # an empty gap between rules (not a double rule) ends the table
            if not band and wide[j][1] - wide[j + 1][1] > RULED_DOUBLE:
                break
            if band and sum(is_prose(lines[k], body) for k in band) > RULED_PROSE * len(band):
                break
            j += 1
        if j > i:
            ks = between(wide[i][1], wide[j][1])
            prose = sum(is_prose(lines[k], body) for k in ks)
            refs = sum(bool(REFERENCE_LINE.search(lines[k].text)) for k in ks)
            small = sum(lines[k].size < PROSE_SIZE * body for k in ks)
            if (len(ks) >= RULED_LINES and prose <= RULED_PROSE * len(ks)
                    and not RULED_MIXED[0] * len(ks) < small < RULED_MIXED[1] * len(ks)
                    and refs < RULED_REFERENCES * len(ks)
                    and not any(BOX_START.match(lines[k].text) or ABSTRACT_LINE.match(lines[k].text)
                                or is_statement(lines[k].text) for k in ks)):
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
                    out.append((ks, table_cells([lines[k] for k in ks], page_rules, textpage, page_fills)))
        i = max(j, i + 1)
    return out


BARE_NUMBER = re.compile(r"\d+")
PAGE_EDGE = 3    # a number alone on one of this many first or last lines may be the page number


def number_cell(lines, k):
    """Whether line k is a number alone inside the page: a cell, where a
    repeated number at the page's edge is the page number."""
    return bool(BARE_NUMBER.fullmatch(lines[k].text.strip())) and PAGE_EDGE <= k < len(lines) - PAGE_EDGE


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
    highest = max((ln.top for k, ln in enumerate(up) if k not in moved), default=0)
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
        elif ln.size >= PROSE_SIZE * body or ln.top < highest:
            taken.discard(k)


FRAME_EDGE = 3.0    # points: the rules of one table start and end within this
FRAME_GAP = 4.0     # x the text height: an empty space between two rules ends the table
CELLS_SHARE = 0.5   # share of the letters of a table that are in lines cut into cells
TEXT_LINES = 6      # so many lines in a row that are not cut into cells are running text


def lines_between_rules(lines, up, tables, taken, body, repeated, rules):
    """Add to a table the lines between its rules that the reading of its
    lines left out, because rows in letters as large as the running text
    look like it (text_resumes). The rules of a table have the same left
    and right ends (FRAME_EDGE); the first is the highest one under the
    caption that reaches over the table's first lines. From the caption
    down to each next such rule, the lines are the table's when no
    caption and no line of another table is among them and they are cells
    (are_cells); else the table ends. A few whole lines (headings of
    groups) are the table's when cells follow, or when they are the last
    ones and in small letters (notes). A table that the page
    holds twice (printed_over) stays as it is.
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
                    and (not repeated(ln.text) or number_cell(lines, k)) and any(ch.isalnum() for ch in ln.text)]
            if not band:
                if top - low > FRAME_GAP * size:
                    break
                continue
            if any(k in captions or id(lines[k]) in others for k in band):
                break
            if are_cells([lines[k] for k in band]):
                added += [k for k in few + band if k not in taken]
                few = []
            elif len(few) + len(band) < TEXT_LINES:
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
            if k not in taken and not repeated(ln.text) and (ln.top + ln.bottom) / 2 < top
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
        if (k in taken or repeated(ln.text) or ln.bottom < fl["top"] - OVERLAP * ln.size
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
            and not repeated(ln.text) and not is_prose(ln, body)
            and fl["top"] < (ln.top + ln.bottom) / 2 < top
            and left - size <= ln.left and ln.right <= right + size]
    return sorted(list(above) + more)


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
CONTINUES = re.compile(r"\(?continue[sd]\b.{0,20}\)?|\(?(to be )?cont\.?\)?", re.IGNORECASE)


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
            and k not in taken and not repeated(lines[k].text)]


def find_floats(page, lines, body, repeated, is_heading_text, captionless=False,
                page_number=0, chars=None, tagged=False, continuation=False, to_page_end=False,
                below_table=False):
    """Tables and figures of one page.

    lines: Line objects; repeated(text) is True for a running header or
    footer; is_heading_text(text) is True for a common heading.
    Returns (taken, floats): taken is the set of line indices that leave
    the running text; floats is a list of dicts with kind, label
    (the caption's first line), caption (text) and lines (texts).
    captionless: also find tables without a caption (ruled_tables); their
    label is None here (read_layout sets it). continuation: without
    captionless, only a ruled table at the top of the page (it continues
    the table at the end of the page before). chars and tagged: the
    page's characters (pdf_doc.PageChars; bold pieces, tags) and whether the PDF is tagged (cells
    of a captioned table from its tags, cells_from_tags).
    A caption without a table takes the rows found below it in small
    print, above it, or (on a page turned sideways) by position; if one
    is left on a page with one table without a caption, they are one."""
    textpage = chars.textpage if chars is not None else None
    taken, floats = set(), []
    captions = []
    up = [upright(ln) for ln in lines]    # the rules for captions and text look along the line
    # the tagged tables of the page and the marked-content id of each
    # character, read once and only when a table needs them
    tags = mcid_of = tag_ids = None
    page_rules = page_fills = None      # read when a table needs them

    def read_tags():
        nonlocal tags, mcid_of
        if tags is None:
            tags = tagged_tables(page) if tagged and chars is not None else []
            mcid_of = chars.mcids if tags else []
        return tags, mcid_of

    k = 0
    while k < len(lines):
        kind = None if repeated(lines[k].text) else is_caption(up, k, body)
        if not kind:
            k += 1
            continue
        end = caption_end(up, k, body)
        if kind == "table":
            if page_rules is None:
                page_rules, page_fills = rules_and_fills(page)
            turned = up[k].angle in SIDEWAYS
            end = caption_to_rule(up, k, end, joined_rules(
                turn_box(r, up[k].angle) if turned else r for r in page_rules))
        if any(f["label"] == lines[k].text for f in captions):
            # the same caption twice (a shadow or an overprint): one is enough
            taken.update(range(k, end))
            k = end
            continue
        fl = {"kind": kind, "label": lines[k].text, "at": k, "end": end,
              "caption": join_lines(ln.text for ln in lines[k:end]), "lines": [],
              "top": lines[k].top, "bottom": lines[end - 1].bottom,
              "left": min(ln.left for ln in lines[k:end]),
              "right": max(ln.right for ln in lines[k:end])}
        taken.update(range(k, end))
        floats.append(fl)
        captions.append(fl)
        j = end
        if kind == "table":
            fl["table_lines"] = []
            long_lines = False
            own_side = below_table and lines[k].angle not in SIDEWAYS
            if tagged and tag_ids is None:
                tag_ids = tagged_ids(*read_tags(), lines)
            while j < len(lines):
                ln = lines[j]
                if repeated(ln.text) and not number_cell(lines, j) and not headings_again(lines, j, end, repeated):
                    # a running head, or the page number; a number inside
                    # the page is a cell set on a line of its own, and the
                    # same column headings may stand in table after table
                    j += 1
                    continue
                # running text is not set up or down the page
                sideways = ln.angle in SIDEWAYS and lines[k].angle == ln.angle
                heading = ((ln.text[:1].isupper() or ln.text[:1].isdigit())  # "3 RESULTS"
                           and ln.size >= PROSE_SIZE * body
                           and is_heading_text(ln.text))
                if (is_caption(up, j, body) or heading or BOX_START.match(ln.text)
                        or (not sideways and is_section_heading(up[j], body))
                        or statement_starts(up, j)
                        or long_lines and apart(fl["table_lines"], ln)):
                    break
                if (not sideways and text_resumes(up, j, body)
                        and not same_tagged_table(fl["table_lines"], ln, tag_ids)):
                    if not table_letters(fl["table_lines"], ln, body) or apart(fl["table_lines"], ln):
                        for _ in range(heading_over_text(fl["table_lines"], ln, body)):
                            # the heading of the text that starts here is no row of the table
                            fl["lines"].pop()
                            taken.discard(lines.index(fl["table_lines"].pop(), end))
                        break
                    long_lines = True   # in the table's letters: rows of text, or notes
                fl["lines"].append(ln.text)
                fl["table_lines"].append(ln)
                taken.add(j)
                j += 1
            under = [ln for ln in fl["table_lines"] if (ln.top + ln.bottom) / 2 < fl["bottom"]]
            if own_side and (2 * len(under) >= len(fl["table_lines"])
                             or caption_between(up, fl, body)):
                # this paper's captions stand below their tables: these
                # lines are another table's, when there is one above
                held = set(range(end, j)) & taken
                above = lines_above(lines, fl, taken - held, body, repeated, is_heading_text, SIDE_GAP)
                above = within_rules(lines, above, fl, taken - held, body, repeated,
                                     joined_rules(page_rules))
                if (above and are_cells([lines[i] for i in above])
                        and block_grid([lines[i] for i in above], page_rules, textpage, page_fills)):
                    taken -= held
                    taken.update(above)
                    fl["table_lines"] = [lines[i] for i in above]
                    fl["lines"] = [ln.text for ln in fl["table_lines"]]
                    fl["own_side"] = True
                    j = end
        k = j
    tables = [f for f in floats if f["kind"] == "table"]
    if page_rules is None and (captionless or continuation) and body and page_number > 1:
        page_rules, page_fills = rules_and_fills(page)
    if tables:
        read_tags()
        released = release_lines(lines, [f for f in tables if not f.get("own_side")], taken)
        lines_by_place(lines, up, tables, taken, body)
        lines_between_rules(lines, up, tables, taken, body, repeated, joined_rules(page_rules or ()))
        for fl in tables:
            table_lines = fl.pop("table_lines")
            grid = table_cells(table_lines, page_rules, textpage, page_fills)
            if not is_grid(grid):
                below = small_block(lines, fl["bottom"], taken, body, repeated, is_heading_text)
                cells = block_grid([lines[k] for k in below], page_rules, textpage, page_fills)
                if is_grid(cells):
                    table_lines, grid = table_lines + [lines[k] for k in below], cells
                    fl["lines"] += [lines[k].text for k in below]
                    taken.update(below)
            if not is_grid(grid):
                above = lines_above(lines, fl, taken, body, repeated, is_heading_text)
                cells = block_grid([lines[k] for k in above], page_rules, textpage, page_fills)
                if is_grid(cells):
                    table_lines, grid = [lines[k] for k in above], cells
                    fl["lines"] = [ln.text for ln in table_lines] + fl["lines"]
                    taken.update(above)
            if not is_grid(grid):
                block = sideways_block(lines, up, fl["at"], taken, repeated)
                own = [ln for ln in table_lines if not CONTINUES.fullmatch(ln.text.strip())]
                cells = block_grid(own + [lines[k] for k in block], page_rules, textpage, page_fills)
                if block and is_grid(cells):
                    table_lines, grid = own + [lines[k] for k in block], cells
                    fl["lines"] += [lines[k].text for k in block]
                    taken.update(block)
            fl["cells"] = (cells_from_tags(table_lines, tags, mcid_of, grid) if tags else None) or grid
            fl["low"] = min([fl["bottom"]] + [ln.bottom for ln in table_lines])
            fl["reach"] = max([fl["right"]] + [ln.right for ln in table_lines])
        for fl, k in released:
            if k not in taken:  # no table took it: it stays with the first
                fl["lines"].append(lines[k].text)
                taken.add(k)
    figures = [f for f in captions if f["kind"] == "figure"]
    if figures:
        for box in drawings(page):
            within = [k for k, ln in enumerate(lines)
                      if k not in taken and not repeated(ln.text) and inside(ln, box)]
            if (not within or sum(is_prose(lines[k], body) for k in within) >= TEXT_BOX_LINES
                    or any(BOX_START.match(lines[k].text) for k in within)):
                continue
            centre = (box[1] + box[3]) / 2
            fl = min(figures, key=lambda f: min(abs(f["top"] - centre), abs(f["bottom"] - centre)))
            fl["lines"].extend(lines[k].text for k in within)
            taken.update(within)
    if (captionless or continuation) and body and page_number > 1:
        def with_tags(ks, cells):
            """The cells of a table that may go on from the page before:
            from its tags when they hold it, else as they are."""
            if tagged:
                read_tags()
            return (cells_from_tags([lines[k] for k in ks], tags, mcid_of, cells, True) if tags else None) or cells
        ruled = [(ks, with_tags(ks, cells)) for ks, cells in
                 ruled_tables(page, lines, body, taken, repeated, textpage, page_rules, page_fills)]
        bare = [fl for fl in tables if not is_grid(fl["cells"])]
        if len(bare) == 1 and len(ruled) == 1:
            # one caption without a table and one table without a caption
            (ks, cells), fl = ruled.pop(), bare[0]
            fl["cells"] = cells
            fl["lines"] += [lines[k].text for k in ks]
            fl["low"] = min([fl["low"]] + [lines[k].bottom for k in ks])
            fl["reach"] = max([fl["reach"]] + [lines[k].right for k in ks])
            taken.update(ks)
        for ks, cells in ruled:
            top = max(lines[k].top for k in ks)
            # no running text above it on the page: it may continue a table
            page_top = not any(is_prose(ln, body) and ln.bottom > top
                               for k, ln in enumerate(lines)
                               if k not in taken and not repeated(ln.text))
            if not captionless and not page_top:
                continue  # without the option: only a table that continues one
            floats.append({"kind": "table", "label": None, "caption": "",
                           "lines": [lines[k].text for k in ks], "cells": cells,
                           "top": top, "bottom": min(lines[k].bottom for k in ks),
                           "low": min(lines[k].bottom for k in ks),
                           "reach": max(lines[k].right for k in ks),
                           "page_top": page_top})
            taken.update(ks)
        if to_page_end and not any(f.get("page_top") for f in floats):
            ks = small_block(lines, float("inf"), taken, body, repeated, is_heading_text)
            cells = block_grid([lines[k] for k in ks], page_rules, textpage, page_fills)
            if is_grid(cells):
                cells = with_tags(ks, cells)
                floats.insert(0, {"kind": "table", "label": None, "caption": "",
                                  "lines": [lines[k].text for k in ks], "cells": cells,
                                  "top": max(lines[k].top for k in ks),
                                  "bottom": min(lines[k].bottom for k in ks), "page_top": True,
                                  "low": min(lines[k].bottom for k in ks),
                                  "reach": max(lines[k].right for k in ks)})
                taken.update(ks)
    return taken, floats


# Reading order by recursive XY-cut (pdf_reading.reading_order): a gap
# between columns must be at least XY_COLUMN_GAP x the text size wide to
# be cut; a gap between rows of lines at least XY_ROW_GAP x the size. A
# line across XY_WIDE of its region's width is a wide line.
XY_COLUMN_GAP = 0.5
XY_ROW_GAP = 0.2
XY_WIDE = 0.6
XY_MARGIN = 0.5
XY_MARGIN_LINES = 3


# A small line above or below the running text of its page that names a
# licence, copyright, DOI, link or dates is a page note, not text
MARGIN_NOTE = re.compile(
    r"\u00a9|\bcopyright\b|\bcreative\s+commons\b|\blicen[cs]\w*|\bdoi\b|https?://|www\.|"
    r"\b(received|accepted|published|revised)\b\s*:?\s*\d|\bcorrespond\w*|\be-?mail\b|\bpage\s+\d+",
    re.IGNORECASE)
# ... unless it is a statement set in small type below the text ("Data are
# available at https://osf.io/...", "from the corresponding author upon
# request"): only a link, DOI, e-mail or "corresponding" in it is not
# enough to drop it (review 10, December 2026)
STRONG_NOTE = re.compile(
    r"\u00a9|\bcopyright\b|\bcreative\s+commons\b|\blicen[cs]\w*|"
    r"\b(received|accepted|published|revised)\b\s*:?\s*\d|\bpage\s+\d+", re.IGNORECASE)
STATEMENT_WORDS = re.compile(
    r"\b(available|availability|request|deposited|repository|archived|code|scripts?|data(set)?s?|"
    r"fund(ed|ing)|supported|grants?|registered|registration)\b", re.IGNORECASE)


def is_page_note(text):
    """Whether a small line outside the running text is a page note
    (MARGIN_NOTE): a licence, copyright or dates always; a link, DOI
    or e-mail only in a line without STATEMENT_WORDS."""
    if not MARGIN_NOTE.search(text) or REFERENCE_LIKE.search(text):
        return False
    return bool(STRONG_NOTE.search(text)) or not STATEMENT_WORDS.search(text)


# ... but not an entry of a reference list ("12. Smith J, et al. ... 2019;")
REFERENCE_LIKE = re.compile(r"^\s*(\[\d{1,3}\]|\d{1,3}[.)]?\s)|\bet\s+al\b|\b(19|20)\d{2}\s*[;:(]")


ARTIFACT_LINE = 0.9    # a line is page furniture when this share of its letters is marked
ARTIFACT_DOC = 0.25    # marks not used in a PDF with more of its letters marked


def artifact_share(all_lines):
    """The share of a PDF's letters marked /Artifact."""
    if not any(ln.artifact for lines in all_lines for ln in lines):
        return 0.0
    marked = total = 0
    for lines in all_lines:
        for ln in lines:
            n = sum(1 for c in ln.chars if c[0].strip())
            total += n
            marked += ln.artifact * n
    return marked / total if total else 0.0


def drop_artifacts(lines, body):
    """lines without those marked /Artifact (ARTIFACT_LINE) that lie wholly
    outside the running text of the page (above, below, left or right of
    its lines of running-text size and PROSE_LENGTH characters): running
    heads, footers, side banners. A marked line inside the running text
    is kept (some PDFs mark statements in the back matter so)."""
    prose = [ln for ln in lines if ln.size >= PROSE_SIZE * body and len(ln.text) >= PROSE_LENGTH
             and ln.artifact < ARTIFACT_LINE]
    if len(prose) < 3:
        return lines
    top, bottom = max(ln.top for ln in prose), min(ln.bottom for ln in prose)
    left, right = min(ln.left for ln in prose), max(ln.right for ln in prose)
    return [ln for ln in lines
            if not (ln.artifact >= ARTIFACT_LINE
                    and (ln.bottom >= top or ln.top <= bottom or ln.right <= left or ln.left >= right))]


def drop_margin_notes(lines, body):
    """lines without the page notes: lines smaller than the running text,
    wholly above or below the running text of the page (its lines of
    running-text size and PROSE_LENGTH characters), that are page notes
    (is_page_note)."""
    prose = [ln for ln in lines if ln.size >= PROSE_SIZE * body and len(ln.text) >= PROSE_LENGTH]
    if len(prose) < 3:
        return lines
    top = max(ln.top for ln in prose)
    bottom = min(ln.bottom for ln in prose)
    return [ln for ln in lines
            if not (ln.size < PROSE_SIZE * body and (ln.bottom >= top or ln.top <= bottom)
                    and is_page_note(ln.text))]


def xy_order(lines):
    """The lines of a page in reading order by recursive XY-cut. A region
    is cut down at its widest gap between columns that no line crosses
    (left part first); a region without one is cut across (top part
    first) at its widest gap between rows of lines that has a wide line
    right above or below it (a title over two columns), or else at its
    widest gap. Each part is cut again; a region without a gap keeps
    pdfium's order. Turned lines (angle not 0) keep their order and go
    last. The top and bottom bands of at most XY_MARGIN_LINES lines set
    apart by a gap of XY_MARGIN x the size (headers, footers, page
    numbers) are not cut: the top band goes first and the bottom band
    last, each in pdfium's order."""
    flat = [ln for ln in lines if not ln.angle]
    turned = [ln for ln in lines if ln.angle]
    sizes = sorted(ln.size for ln in flat if ln.size)
    size = sizes[len(sizes) // 2] if sizes else 10.0
    bands = {1: set(), -1: set()}
    for sign in (1, -1):  # the top band, then the bottom band
        order = sorted(range(len(flat)), key=lambda k: -sign * (flat[k].top if sign > 0 else flat[k].bottom))
        edge = None
        for n, k in enumerate(order[:XY_MARGIN_LINES + 1]):
            ln = flat[k]
            if edge is not None and n and (edge - ln.top if sign > 0 else ln.bottom - edge) >= XY_MARGIN * size:
                bands[sign].update(order[:n])
                break
            near = ln.bottom if sign > 0 else ln.top
            edge = near if edge is None else (min(edge, near) if sign > 0 else max(edge, near))
    # by where they are on the page, not by where pdfium put them (a
    # footer stored first stays at the end)
    margin = bands[1] | bands[-1]
    head = [ln for k, ln in enumerate(flat) if k in bands[1]]
    foot = [ln for k, ln in enumerate(flat) if k in bands[-1] and k not in bands[1]]
    flat = [ln for k, ln in enumerate(flat) if k not in margin]

    def gaps(spans, least):
        """(width, middle) of each gap of at least least between the
        merged spans."""
        out, end = [], None
        for lo, hi in sorted(spans):
            if end is not None and lo - end >= least:
                out.append((lo - end, (lo + end) / 2))
            end = hi if end is None else max(end, hi)
        return out

    def cut(items):
        if len(items) < 2:
            return items
        down = gaps([(ln.left, ln.right) for ln in items], XY_COLUMN_GAP * size)
        if down:
            at = max(down)[1]
            first = [ln for ln in items if ln.right <= at]
            rest = [ln for ln in items if ln.right > at]
            if first and rest:      # (a cut that leaves a part empty would never end)
                return cut(first) + cut(rest)
        across = gaps([(-ln.top, -ln.bottom) for ln in items], XY_ROW_GAP * size)
        if not across:
            return items
        width = max(ln.right for ln in items) - min(ln.left for ln in items)

        def by_wide(gap):
            above = min((ln for ln in items if -ln.bottom <= gap[1]), key=lambda ln: ln.bottom)
            below = max((ln for ln in items if -ln.top >= gap[1]), key=lambda ln: ln.top)
            wide = any(ln.right - ln.left >= XY_WIDE * width for ln in (above, below))
            return (wide, gap[0])

        at = max(across, key=by_wide)[1]
        first = [ln for ln in items if -ln.bottom <= at]
        rest = [ln for ln in items if -ln.bottom > at]
        return cut(first) + cut(rest) if first and rest else items

    return head + cut(flat) + foot + turned


def text_after(fl, kept, body, is_heading_text):
    """Whether running text or a heading ("References") comes after the
    table fl on its page: below it, or in a column to its right. kept:
    the page's lines that are not in a table or figure."""
    return any((is_prose(ln, body) or is_heading_text(ln.text)) and (ln.top <= fl["low"] + ln.size or ln.left >= fl["reach"])
               for ln in kept)


NO_CAPTION = "Table (no caption, page {})"


def caption_of(found, taken, lines, repeated):
    """The table of a page whose caption belongs to a table that the page
    before ends with: its caption stands under its last rows (own_side),
    or no table was found for it, and nothing stands over it on the page.
    found, taken: from find_floats."""
    if not found:
        return None
    fl = max(found, key=lambda f: f["top"])
    if fl["kind"] != "table" or not fl["label"] or not (fl.get("own_side") or not is_grid(fl["cells"])):
        return None
    over = [ln for k, ln in enumerate(lines) if k not in taken and ln.bottom > fl["top"] and not repeated(ln.text)]
    return None if over else fl


def read_layout(path, repeated_of, is_heading_text, captionless=False, reading_order=False,
                superscripts=False):
    """Pages of a PDF without their tables and figures.

    repeated_of(pages_lines) gives a function text -> True for running
    headers and footers, from the raw lines of all pages.
    Returns (texts, floats, styles): the text of each page (lines joined
    with newlines, tables and figures left out), the floats with their
    page number (from 1), and for each page the style of each of its
    lines (line_style). captionless: also find tables without a caption
    on their page (ruled_tables); without it, only a ruled table at the
    top of a page after a page whose last float is a table "Table N" is
    found. Such a table at the top of a page, after
    a page whose last float is a table, is labelled "Table N (continued)"
    (so it gets the first part's header); one whose first line starts
    with "Table N" takes that line as its label; otherwise "Table (no
    caption, page P)". reading_order: put the running text of each page
    in order by XY-cut (xy_order) instead of pdfium's order.
    superscripts: raised digits of the running text become superscript
    digits (superscript_text). path: a file or an open pdf_doc.PdfDoc."""
    with opened(path) as doc:
        pages = [doc.page(n) for n in range(len(doc))]
        all_lines = drop_line_numbers(doc, [doc.lines(n) for n in range(len(doc))])
        body = body_size(all_lines)
        repeated = repeated_of([[ln.text for ln in lines] for lines in all_lines])
        font = body_font(all_lines, body) if body else None
        use_artifacts = 0 < artifact_share(all_lines) <= ARTIFACT_DOC
        texts, floats, styles = [], [], []
        begun = []      # the parts of a table without a caption that the page before ends with
        last = None     # the last table or figure of the page before
        below_table = bool(body and captions_below(all_lines, body, repeated, is_heading_text))
        for n, (page, lines) in enumerate(zip(pages, all_lines), 1):
            # the last float of the page before is a table "Table N": a
            # ruled table at the top of this page may continue it (not
            # when its caption stands under it: that is where it ends)
            continuation = (last is not None and last["kind"] == "table" and not last.get("own_side")
                            and bool(CONTINUED_FROM.match(last["label"] or "")))
            taken, found = (find_floats(page, lines, body, repeated, is_heading_text, captionless,
                                        n, doc.chars(n - 1), doc.tagged, continuation,
                                        continuation and not text_after(last, kept, body, is_heading_text),
                                        below_table)
                            if body else (set(), []))
            kept = [ln for k, ln in enumerate(lines) if k not in taken]
            if body and use_artifacts:
                kept = drop_artifacts(kept, body)
            kept = drop_margin_notes(kept, body) if body else kept
            if reading_order:
                kept = xy_order(kept)
            texts.append("\n".join(superscript_text(ln) if superscripts else ln.text for ln in kept))
            page_styles = [dict(line_style(ln, body, font), run_in=ln.run_in_head,
                                rest=ln.run_in_rest, sideways=ln.angle in SIDEWAYS,
                                size=ln.size, body=body)
                           for ln in kept]
            for st, (room, lead, firm) in zip(page_styles, line_room(kept)):
                st["room"], st["lead"], st["firm"] = room, lead, firm
            for before, ln, st in zip(kept, kept[1:], page_styles[1:]):
                st["beside"], st["above"] = beside(before, ln), space_above(before, ln)
            styles.append(page_styles)
            named = caption_of(found, taken, lines, repeated) if begun else None
            if named:   # the caption stands under the last part
                for fl in begun:
                    fl["label"], fl["caption"] = named["label"], named["caption"]
            tops = [fl for fl in found if fl.get("page_top")]
            for fl in found:
                fl["page"] = n
                own = (CONTINUED_FROM.match(fl["lines"][0]) if fl["label"] is None
                       and fl["lines"] else None)
                if own:
                    # its first line is a caption the caption rules missed
                    fl.pop("page_top", None)
                    fl["label"] = fl["lines"][0]
                elif fl["label"] is None:
                    m = CONTINUED_FROM.match(last["label"]) if continuation else None
                    # the first of the page; above the caption of a figure it may be the figure
                    if (fl.pop("page_top") and m and fl is max(found, key=lambda o: o["top"])
                            and all(o["kind"] == "table" for o in found)):
                        fl["label"] = f"{m.group(1)} {RULED_CONTINUED}"
                    else:
                        fl.pop("page_top", None)
                        fl["label"] = NO_CAPTION.format(n)
                floats.append(fl)
            foot = found[-1] if found else None
            if (foot and foot["label"] == NO_CAPTION.format(n)
                    and not text_after(foot, kept, body, is_heading_text)):
                begun = (begun if any(fl is foot for fl in tops) else []) + [foot]
            else:
                begun = []
            # the last of the page; one that continues a table stands at the top
            last = next((fl for fl in found[::-1] if not (fl["label"] or "").endswith(RULED_CONTINUED)),
                        found[-1] if found else None)
        return texts, floats, styles
