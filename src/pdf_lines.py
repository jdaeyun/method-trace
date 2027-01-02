"""The lines of a PDF page from the characters that pdfium gives, with
their size, fonts and place: which characters are left out, where a line
is cut (columns, run-in headings), how it is set, and whether it is
running text.
"""
import bisect
import ctypes
import math
import re
from collections import Counter
from copy import copy

if __package__:
    from .pdf_doc import ALL_FORMS
    from .pdf_signs import BOLD
    from .section_names import common_part
    from .sentences import SIGNS, TEN, TIMES, exponent_sign
else:
    from pdf_doc import ALL_FORMS
    from pdf_signs import BOLD
    from section_names import common_part
    from sentences import SIGNS, TEN, TIMES, exponent_sign


# a superscript citation may follow ("summarised below.12"), as in
# sentences.SUPERSCRIPT
SENTENCE_END = re.compile(r"[.!?][\"')\]’”]*"
                          r"(?:(?<=[A-Za-z)][.!?])(?:\d{1,3}(?:[,–-]\d{1,3})*"
                          r"|\[\d{1,3}(?:\s*[,–-]\s*\d{1,3})*\]))?$")
BULLET = re.compile(r"^[\u2022\u25cf\u25aa\u2023\u2013\u2014*-]\s")

# A numbered section heading with a dot ("3.4. Evaluation method",
# "2.1 Search"); table rows numbered "1 Job requirements" have no dot
SECTION_NUMBER = re.compile(r"^\d{1,2}(\.\d{1,2})*\.\s*[A-Z]|^\d{1,2}(\.\d{1,2})+\s+[A-Z]|^\d{1,2}(\.\d{1,2})*\s*\|\s*[A-Z]")
WIDE_GAP = 3.0      # a gap wider than this many heights is always a cell break
MIXED_HEIGHTS = 1.1     # a letter over this many times the size of its line: look at the heights (line_size)
INK_HEIGHT = 0.05   # points: a letter's height is that of its ink
TALL = 1.3          # a character box over this many times the usual height of its block
GAP = 1.0           # a gap wider than this many character heights splits a line into blocks
PROSE_SIZE = 0.93   # a line at least this share of the running-text size is running text
PROSE_LENGTH = 25   # and has at least this many characters
SAME_SIZE = 0.04    # sizes within 4% are the same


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
            # without the "^" that has no size (with_raised_numbers)
            ink = [c for c in chars if not (c[0].isspace() or c[0] == "^" and c[1:3] == c[3:5])] or chars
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
    red, green, blue, alpha = colour = [ctypes.c_uint() for _ in range(4)]

    def unseen(ok):
        return ok and (not alpha.value or red.value >= FILL_WHITE and green.value >= FILL_WHITE
                       and blue.value >= FILL_WHITE)

    if not any(unseen(raw.FPDFPageObj_GetFillColor(obj, *colour))
               for obj in chars.texts):
        return set()        # most pages: what is drawn need not be known
    drawn = []
    mode, stroke, width = ctypes.c_int(), ctypes.c_int(), ctypes.c_float()
    left, bottom, right, top = [ctypes.c_float() for _ in range(4)]
    forms = [(raw.FPDFPage_CountObjects(page.raw), raw.FPDFPage_GetObject, page.raw, ())]
    while forms:
        count, get, holder, matrices = forms.pop()
        for k in range(count):
            obj = get(holder, k)
            kind = raw.FPDFPageObj_GetType(obj)
            if kind == raw.FPDF_PAGEOBJ_FORM:
                m = raw.FS_MATRIX()
                raw.FPDFPageObj_GetMatrix(obj, m)
                if len(matrices) + 1 < ALL_FORMS:       # not a form within itself without end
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


def with_powers(textpage, chars):
    """The characters of a line with a "^" before the exponent of each power
    of ten, which pdfium gives as plain digits: "5 x 105 cells" -> "5 x 10^5
    cells". An exponent stands higher than the 10, in smaller digits
    (POWER_RAISE, SUP_HEIGHT); a minus before it becomes "-". Raised digits
    before a raised comma, bracket or number ("10" and "12,13", "12)" or
    "12 13") are citations."""
    text = "".join(c[0] for c in chars)
    if "10" not in text:
        return chars
    out, done = [], 0
    for m in LINE_TEN.finditer(text):
        end = m.end()
        zero = chars[end - 1]
        start = end + (text[end:end + 1] == " ")
        if zero[5] < 0 or start >= len(chars):
            continue
        angle = char_angle(textpage, zero[5])
        foot, box = char_origin(textpage, zero[5], angle), turn_box(zero[1:5], angle)
        height = box[3] - box[1]

        def raised(k):
            """Whether character k stands higher, close to the one before it."""
            if k >= len(chars) or chars[k][5] < 0 or height <= 0:
                return False
            place = turn_box(chars[k][1:5], angle)
            return (POWER_RAISE * height <= char_origin(textpage, chars[k][5], angle) - foot <= height
                    and abs(place[0] - turn_box(chars[k - 1][1:5], angle)[2]) <= height / 2
                    and (text[k] in SIGNS or place[3] - place[1] <= SUP_HEIGHT * height))

        sign = text[start] in SIGNS and raised(start)
        first = last = start + sign
        while last < len(chars) and text[last] in DIGITS and raised(last):
            last += 1
        alone = sign and first < len(chars) and text[first] in DIGITS and ENDS_IN_TIMES.search(text[:m.start()])
        if not (1 <= last - first <= 3 or last == first and alone) or (
                text[last:last + 1] in tuple(",;)]") and raised(last)) or (
                last > first and text[last:last + 1] == " " and text[last + 1:last + 2] in DIGITS and raised(last + 1)):
            continue
        out += chars[done:end] + [("^", zero[3], zero[2], zero[3], zero[4], -1)]
        if sign:
            out.append((exponent_sign(text[start]),) + tuple(chars[start][1:]))
        done = first
    return out + chars[done:] if out else chars


def with_raised_numbers(textpage, lines):
    """The lines with a "^" between a number and a raised number right after
    it: a "4" with footnote 1 is "4^1", not 41, and "2021" with citation 134
    is "2021^134". For the cells of tables. A raised number may start a line
    of its own: pdfium cuts a line there. A 10 is left to with_powers, which
    tells an exponent from a list of citations. The "^" has no size, so the
    cells stand where they stood without it."""
    def raised(before, ch, angle):
        """Whether the digit ch stands higher than the character before it, right after it and in smaller digits."""
        low, high = (before[1:5], ch[1:5]) if not angle else (turn_box(before[1:5], angle), turn_box(ch[1:5], angle))
        height = low[3] - low[1]
        return (height > 0 and before[5] >= 0 and ch[5] >= 0        # both in pdfium's list
                and high[3] - high[1] <= SUP_HEIGHT * height and abs(high[0] - low[2]) <= height / 2
                and POWER_RAISE * height <= char_origin(textpage, ch[5], angle)
                - char_origin(textpage, before[5], angle) <= height)

    out, last, turn = [], [], None      # last: the last three characters of the line before, turn: its angle
    for line in lines:
        chars, text = line.chars, "".join(c[0] for c in line.chars)
        starts = [m.end() for m in NUMBER_GOES_ON.finditer(text) if not ENDS_IN_TEN.search(text[:m.end()])
                  and raised(chars[m.end() - 1], chars[m.end()], line.angle)]
        if last and turn == line.angle and text[:1] in DIGITS and (last[-1][0] in DIGITS or last[-1][0] == "%") and (
                not ENDS_IN_TEN.search("".join(c[0] for c in last)) and raised(last[-1], chars[0], line.angle)):
            starts = [0] + starts
        last, turn = [c for c in chars[-9:] if not c[0].isspace()][-3:], line.angle
        if starts:
            marked = copy(line)
            marked.chars = list(chars)
            for k in reversed(starts):
                _, left, bottom, _, _, _ = chars[k]
                marked.chars.insert(k, ("^", left, bottom, left, bottom, -1))
            marked.text = "".join(c[0] for c in marked.chars).strip()
            line = marked
        out.append(line)
    return out


def join_powers(textpage, lines):
    """The lines (lists of characters) with the powers of ten marked
    (with_powers). Where pdfium starts a new line at the raised exponent,
    the exponent goes back to the line of its 10."""
    out, end = [], ""       # end: the text of the last line
    for chars in lines:
        if ENDS_IN_TEN.search(end):
            n = len(end)
            joined = with_powers(textpage, out[-1][:n] + chars)
            if joined[n:n + 1] and joined[n][0] == "^":
                stop = n + 1 + EXPONENT.match("".join(c[0] for c in joined[n + 1:])).end()
                out[-1], chars = joined[:stop], joined[stop:]
                if not "".join(c[0] for c in chars).strip():
                    end = "".join(c[0] for c in out[-1]).rstrip()
                    continue
        text = "".join(c[0] for c in chars)
        if "10" in text:
            chars = with_powers(textpage, chars)
            text = "".join(c[0] for c in chars)
        out.append(chars)
        end = text.rstrip()
    return out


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
    lines = join_powers(textpage, lines)
    out = []
    # with artifacts (a tagged PDF): each line's share of letters marked
    # /Artifact (Line.artifact), for drop_artifacts
    artifacts = artifact_chars(read) if artifacts else set()
    body, captions = first_font(textpage, lines), CaptionsBeside()
    for chars in lines:
        for turn in [p for t in split_turns(textpage, chars) for j in split_jumps(textpage, t)
                     for p in captions.split(j)]:
            out += run_in_lines(textpage, turn, out[-1] if out else None, artifacts, body)
    return out


def first_font(textpage, lines):
    """The font in which most of the page's text starts its lines (a long line
    counts for more than a label in a figure), or None."""
    fonts = Counter()
    for chars in lines:
        k = next((c[5] for c in chars if c[0].isalpha() and c[5] >= 0), None)
        if k is not None:
            fonts[SUBSET.sub("", char_font(textpage, k) or "")] += len(chars)
    return fonts.most_common(1)[0][0] if fonts else None


def run_in_lines(textpage, chars, before, artifacts=(), body=None):
    """The Line of these characters, or the two of a run-in heading and
    the text after it (split_run_in, _last_line_cut). before: the Line
    before them, or None; artifacts: the indices marked /Artifact; body:
    the font of the page's running text (first_font)."""
    out = []
    starts = before is None or bool(SENTENCE_END.search(before.text))
    if not starts and before.font and len(before.text) <= RUN_IN_CHARS:
        last = first_letter(reversed(chars))
        # the line before is a heading, not the text of this line
        starts = bool(last) and SUBSET.sub("", char_font(textpage, last[5]) or "") != before.font
    pieces = split_run_in(textpage, chars, starts, body)
    if len(pieces) == 1 and before and before.font not in (None, body) and not before.run_in_rest:
        cut = _last_line_cut(textpage, chars, before)
        pieces = [chars[:cut], chars[cut:]] if cut else pieces
    for k, piece in enumerate(pieces):
        ln = Line(piece)
        ln.run_in_head = len(pieces) > 1 and k == 0   # a run-in heading
        ln.run_in_rest = k > 0      # the text after it
        ln.font = line_font(textpage, ln)
        ln.size = line_size(textpage, ln)
        ln.angle = line_angle(textpage, ln)
        if ln.angle in SIDEWAYS:
            ln.size = upright(ln).size
        above = out[-1] if out else before      # a caption goes on in its size, line under line
        ln.of_caption = bool(FLOAT_NAME.match(ln.text))
        if not ln.of_caption and above and above.of_caption and same_size(above.size, ln.size):
            down = space_above(above, ln)
            ln.of_caption = down is not None and down <= NEXT_LINE * ln.size
        if artifacts:
            letters = [c[5] for c in ln.chars if c[0].strip()]
            ln.artifact = sum(k in artifacts for k in letters) / len(letters) if letters else 0.0
        out.append(ln)
    return out


# Powers of ten (with_powers)
LINE_TEN = re.compile(TEN)
ENDS_IN_TEN = re.compile(rf"{TEN}$")
NUMBER_GOES_ON = re.compile(r"[0-9%](?=[0-9])")     # where a raised number may start (with_raised_numbers)
EXPONENT = re.compile(r"[-+]?\d*")
ENDS_IN_TIMES = re.compile(rf"[{TIMES}]\s?$")
POWER_RAISE = 0.12      # x the height of the 10: an exponent stands at least so much higher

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


def char_origin(textpage, k, angle=0):
    """The height at which character k stands, in the frame of text turned by angle."""
    import pypdfium2.raw as raw
    x, y = ctypes.c_double(), ctypes.c_double()
    raw.FPDFText_GetCharOrigin(textpage.raw, k, x, y)
    return turn_box((x.value, y.value) * 2, angle)[1]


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
JUMP = 1.5    # text this many heights below a line-end hyphen is not its next line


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
    if angle not in SIDEWAYS and "\ufffe" not in [c[0] for c in chars[:-1]]:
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


CAPTION_NAME = r"(?:e?Table|TABLE|e?Figure|FIGURE|Fig\.?)\s*(?:[A-Za-z]?\d+|[IVX]{1,5}(?![A-Za-z]))"
CAPTION_STARTS = ("e", "T", "F")        # the first letters of CAPTION_NAME
TWO_CAPTIONS = re.compile(rf"\s*{CAPTION_NAME}.*?\s(?={CAPTION_NAME}(?:\s*[.:|]|\s+\(?[A-Z]|\s+\(?cont|\s*$))")
CAPTIONS_APART = 1.5     # ... with a gap this many heights wide before the second
ONE_SIDED = 8            # so many lines on one side only, one after the other, end the two columns,
FAR_BELOW = 10.0         # ... and so does a line this many heights below the last one with both


class CaptionsBeside:
    """Cuts a line of pdfium's with two captions side by side ("Table 1 Trees
    of the towns" in the left column of a page, "Table 1 (Continued)" in the
    right one) before the second, and the lines after it at the same place,
    where they have a gap, up to one that runs over it. They end too after
    ONE_SIDED lines on one side only, or a space of FAR_BELOW heights: a table over
    the whole page below them keeps its rows."""

    def __init__(self):
        self.edge, self.low, self.alone = None, None, 0    # low: the bottom of the last line cut

    def split(self, chars):
        k = self.second_caption(chars)
        if k:
            self.edge, self.low, self.alone = chars[k][1], min(c[2] for c in chars[k:] if not c[0].isspace()), 0
        elif self.edge is not None:
            ink = [n for n, c in enumerate(chars) if not c[0].isspace()]
            k = next((n for n in ink if chars[n][1] >= self.edge - (chars[n][4] - chars[n][2])), 0)
            left, right = [n for n in ink if n < k], [n for n in ink if n >= k]
            if not left or not right:
                self.alone += bool(ink)
                if self.alone >= ONE_SIDED:
                    self.edge = None
                return [chars]
            if self.low - max(chars[n][4] for n in ink) > FAR_BELOW * (chars[k][4] - chars[k][2]):
                self.edge = None
                return [chars]
            if (max(chars[n][3] for n in left) > self.edge - (chars[k][4] - chars[k][2])
                    or min(chars[n][1] for n in right) < chars[k][1]):
                self.edge = None
                return [chars]
            self.low, self.alone = min(chars[n][2] for n in ink), 0
        return [chars[:k], chars[k:]] if k else [chars]

    def second_caption(self, chars):
        """The place of the second caption of a line, or None."""
        if next((c[0][:1] for c in chars if not c[0].isspace()), "") not in CAPTION_STARTS:
            return None         # most lines
        text = "".join(c[0] for c in chars)
        found = TWO_CAPTIONS.match(text)
        if not found or len(text) != len(chars):
            return None
        k = found.end()
        before = next(c for c in reversed(chars[:k]) if not c[0].isspace())
        return k if chars[k][1] - before[3] > CAPTIONS_APART * max(before[4] - before[2], 1.0) else None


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


def first_letter(chars):
    """The first letter among the characters with a place in pdfium's list, or None."""
    return next((c for c in chars if c[0].isalpha() and c[5] >= 0), None)


def split_run_in(textpage, chars, starts=False, body=None):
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
    first, last = first_letter(chars), first_letter(reversed(chars))
    if first is last or not first[0].isupper():
        return [chars]
    head_font = char_font(textpage, first[5])
    if head_font is None or head_font == char_font(textpage, last[5]):
        return [chars]
    letters = [k for k, c in enumerate(chars) if c[0].isalpha() and c[5] >= 0]
    text = "".join(c[0] for c in chars)
    cut = (_stop_cut(textpage, chars, letters, head_font, text, starts)
           or _back_matter_cut(textpage, chars, letters, head_font, text)
           or (_bold_cut(textpage, chars, letters, head_font, text) if starts else None)
           or (_level_cut(textpage, chars, letters, body, text) if starts else None))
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


# "2.1.3 ": the number of a subheading, which no list and no sentence starts with
SUBHEADING_NUMBER = re.compile(r"\s*\d{1,2}(?:\.\d{1,2}){1,3}\.?\s+(?=[A-Z])")
TEXT_LETTERS = 8        # so many letters after a heading are in the font of the text
TEXT_WORDS = 4          # so many words of it, half of them in small letters: a sentence starts


def _level_cut(textpage, chars, letters, body, text):
    """Where a numbered subheading in a font of its own ends, without a stop
    and in letters that need not be bold ("2.1.3 Choice of the gardens We
    visited ...", the heading in italics), or None: all letters after its number up
    to the first change of font are in one font, and the text after it is in
    the font of the running text (body; not "2.2 Growth of Malus domestica", the
    species in italics) and reads like a sentence (not "2.6 In vitro Growth
    Rate", the first words in italics)."""
    m = SUBHEADING_NUMBER.match(text)
    if not m:
        return None
    title = [k for k in letters if k >= m.end()]
    fonts = [SUBSET.sub("", char_font(textpage, chars[k][5]) or "") for k in title[:LONG_RUN_IN_CHARS + TEXT_LETTERS]]
    change = next((n for n, f in enumerate(fonts) if f != fonts[0]), None)
    after = fonts[change:change + TEXT_LETTERS] if change else []
    if not change or change < 4 or len(after) < TEXT_LETTERS or set(after) != {body}:
        return None
    cut = title[change]
    head, rest = text[m.end():cut].strip(), re.findall(r"[^\W\d_][\w'\u2019-]*", text[cut:])
    if (not text[cut].isupper() or len(head.split()) > LONG_RUN_IN_WORDS or head[-1] in ",;("
            or head[-1] not in ".:?" and (len(rest) < TEXT_WORDS
                                          or 2 * sum(w[0].islower() for w in rest) < len(rest))):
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
    def ends(*chars):    # a font may have an empty name; None: no font
        return [f and SUBSET.sub("", f) for f in (char_font(textpage, c[5]) for c in chars)]
    start = first_letter(line.chars)
    if not start:
        return None
    first, last = ends(start, first_letter(reversed(line.chars)))
    if first is not None and first != last:
        letters = [c for c in line.chars if c[0].isalpha() and c[5] >= 0]
        plain = [c for c in letters if c[0].isascii() and c[4] - c[2] > PLAIN_LETTER * line.size]
        if plain and len(plain) < len(letters):
            first, last = ends(plain[0], plain[-1])
    return first if first is not None and first == last else None


def char_size(textpage, k):
    """The size in which character k is set, in points of the page."""
    import pypdfium2.raw as raw
    turn = raw.FS_MATRIX()
    if not raw.FPDFText_GetMatrix(textpage.raw, k, turn):
        return 0.0
    return raw.FPDFText_GetFontSize(textpage.raw, k) * math.hypot(turn.a, turn.b)


def line_size(textpage, line):
    """The size of a line: the middle height of its letters. For some letters
    of a font pdfium gives the height of their ink in place of that of the
    font: these are left out where all others of the line have one larger
    height and all letters one size, or the size of a heading would hang on
    its word ("Discussion" has many of them, "Results" few)."""
    letters = [c for c in line.chars if not c[0].isspace() and c[5] >= 0]
    if line.font is None or max((c[4] - c[2] for c in letters), default=0) <= MIXED_HEIGHTS * line.size:
        return line.size

    def of_font(c):
        _, bottom, _, top = textpage.get_charbox(c[5])
        return abs((c[4] - c[2]) - (top - bottom)) > INK_HEIGHT
    heights = [c[4] - c[2] for c in letters if of_font(c)]
    one_height = len(heights) > 1 and max(heights) - min(heights) <= 2 * INK_HEIGHT
    if not one_height or len({round(char_size(textpage, c[5]), 1) for c in letters}) > 1:
        return line.size
    return round(max(heights), 1)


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


def raised_number(before, line):
    """Whether a line of digits alone is a raised or lowered number right at the
    end of the line before ("I" / "2" / "= 0%"), not a page number."""
    if (not ALONE_NUMBER.fullmatch(line.text) or before.angle or line.angle or not before.chars
            or line.size > SMALLER_NUMBER * before.size):
        return False
    gap = line.left - max(c[3] for c in before.chars if not c[0].isspace()) if before.text else before.size
    shared = min(before.top, line.top) - max(before.bottom, line.bottom)
    return abs(gap) <= 0.3 * before.size and shared >= 0.3 * line.size


ALONE_NUMBER = re.compile(r"\d{1,4}")
SMALLER_NUMBER = 0.97   # x the size of the line before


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


OVERLAP = 0.3  # share of the caption size two caption lines' boxes may overlap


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


OUTLINED = (1, 2, 5, 6)     # the text render modes that draw the outlines of the letters
FILL_WHITE = 250     # a colour of these values (0 to 255) or more is white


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
