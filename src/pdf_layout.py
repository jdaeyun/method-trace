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
  below it and are one block of words (a line with cells is a table
  row) (when the caption has the size of the running text, only its
  first line, or two lines if the first is a bare label "Table 2").
- Tables: the lines after a table caption, in reading order, up to two
  lines of running text in a row (at least 93% of the running-text
  size, one block of words, 25 characters or more) or one that ends a
  sentence, the next caption, a common heading ("Results" or "3
  RESULTS", at least 93% of the running-text size), a numbered section
  heading with a dot or "|" ("3.4. Analysis", "2.3 | Data synthesis")
  or a box ("Box 1"; a box is running text, as in the XML reader).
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
import re
from collections import Counter

CAPTION_START = re.compile(
    r"^(Table|TABLE|Figure|FIGURE|Fig\.?)\s*([A-Z]?\d+)"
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
GAP = 1.0           # a gap wider than this many character heights splits a line into blocks
PROSE_SIZE = 0.93   # a line at least this share of the running-text size is running text
PROSE_LENGTH = 25   # and has at least this many characters
SAME_SIZE = 0.04    # sizes within 4% are the same
MAX_CAPTION_LINES = 12
TEXT_BOX_LINES = 3  # a drawing with this many lines of running text is a text box
MIN_DRAWING = 30    # points: smaller drawings (icons, rules) are not figures
PAGE_SHARE = 0.8    # a drawing that covers this share of the page is a background


class Line:
    """One line of a page in pdfium's reading order."""

    def __init__(self, chars):
        self.chars = chars  # (char, left, bottom, right, top, index in pdfium's list)
        self.font = None
        self.angle = 0
        self.text = "".join(c[0] for c in chars).strip()
        heights = sorted(round(c[4] - c[2], 1) for c in chars if not c[0].isspace())
        self.size = heights[len(heights) // 2] if heights else 0.0
        self.left = min(c[1] for c in chars)
        self.right = max(c[3] for c in chars)
        self.bottom = min(c[2] for c in chars)
        self.top = max(c[4] for c in chars)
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
        first = None
        for k, c in enumerate(self.chars):
            if c[0].isspace():
                continue
            if first is None:
                first = k
            if last is not None and c[1] - last > 0.2 * size:
                gaps.append((c[1] - last, k, last_k))  # a space between words (or cells)
            elif table and last is not None and c[3] < last - 0.5 * size:
                # back to the left: another cell (pdfium's order on a turned page)
                gaps.append((WIDE_GAP * size + 1, k, last_k))
            last, last_k = c[3], k
        if first is None:
            return [(0, len(self.chars) - 1)] if self.chars else []
        if not gaps:
            return [(first, last_k)]
        # in a table (table=True) every wide gap splits: cells of one word
        # each would look like the wide spaces of justified text
        usual = 0 if table else min(g for g, _, _ in gaps)
        breaks = [(k, before) for g, k, before in gaps
                  if (g > gap * size and g > 2.5 * usual) or g > WIDE_GAP * size]
        if BULLET.match(self.text) and breaks:
            breaks = breaks[1:]  # the gap after a bullet does not split the line
        spans, start = [], first
        for k, before in breaks:
            spans.append((start, before))
            start = k
        spans.append((start, last_k))
        return spans

    def fragments(self, gap=None, table=False):
        """The blocks of the line as (text, left, bottom, right, top)."""
        out = []
        for a, b in self.block_spans(gap, table):
            chars = [c for c in self.chars[a:b + 1]]
            ink = [c for c in chars if not c[0].isspace()] or chars
            out.append(("".join(c[0] for c in chars).strip(),
                        min(c[1] for c in ink), min(c[2] for c in ink),
                        max(c[3] for c in ink), max(c[4] for c in ink)))
        return out


MATCH_AHEAD = 16  # characters of pdfium's list searched for the next text character


def page_lines(textpage):
    """The lines of a page as Line objects. The text is pdfium's own page
    text (as pdf_text reads it); each of its characters is matched to
    pdfium's character list for its box (the list also has some control
    characters that the text leaves out, and marks a line-end hyphen
    with 0x02 where the text has U+FFFE)."""
    import pypdfium2.raw as raw
    text = textpage.get_text_range()
    n = textpage.count_chars()
    rect = raw.FS_RECTF()

    def unit(k):
        """(code point, units used) at index k: pdfium stores a character
        outside the basic range (maths italic "𝑛") as two UTF-16 units."""
        u = raw.FPDFText_GetUnicode(textpage.raw, k)
        if 0xD800 <= u <= 0xDBFF and k + 1 < n:
            low = raw.FPDFText_GetUnicode(textpage.raw, k + 1)
            if 0xDC00 <= low <= 0xDFFF:
                return 0x10000 + ((u - 0xD800) << 10) + (low - 0xDC00), 2
        return u, 1

    lines, current = [], []
    ci = 0
    for ch in text:
        if ch in "\r\n":
            if current:
                lines.append(current)
                current = []
            k = ci
            while k < min(n, ci + MATCH_AHEAD) and unit(k)[0] != ord(ch):
                k += unit(k)[1]
            if k < n and unit(k)[0] == ord(ch):
                ci = k + 1
            continue
        box = None
        k = ci
        while k < min(n, ci + MATCH_AHEAD):
            u, used = unit(k)
            if u == ord(ch) or (u == 2 and ch == "\ufffe"):
                raw.FPDFText_GetLooseCharBox(textpage.raw, k, ctypes.byref(rect))
                box = (rect.left, rect.bottom, rect.right, rect.top, k)
                ci = k + used
                break
            k += used
        if box is None:  # not matched nearby: use the last box (or none), stay put
            box = current[-1][1:5] + (-1,) if current else (0.0, 0.0, 0.0, 0.0, -1)
        current.append((ch,) + tuple(box))
    if current:
        lines.append(current)
    out = [Line(c) for c in lines]
    for ln in out:
        ln.font = line_font(textpage, ln)
        ln.angle = line_angle(textpage, ln)
    return out


def line_angle(textpage, line):
    """The turn of the line's text in degrees (0, 90, 180, 270), from
    its middle character: text on a page turned sideways (a landscape
    table) runs up or down the page."""
    import math
    import pypdfium2.raw as raw
    marked = [c[5] for c in line.chars if c[5] >= 0 and not c[0].isspace()]
    if not marked:
        return 0
    rad = raw.FPDFText_GetCharAngle(textpage.raw, marked[len(marked) // 2])
    if rad < 0:
        return 0
    return int(round(math.degrees(rad) / 90.0)) % 4 * 90


def char_font(textpage, index):
    import pypdfium2.raw as raw
    buf = ctypes.create_string_buffer(128)
    flags = ctypes.c_int()
    raw.FPDFText_GetFontInfo(textpage.raw, index, buf, 128, ctypes.byref(flags))
    return buf.value.decode("latin-1")


def line_font(textpage, line):
    """The font of a line: the font name of its first and last letters if
    they are the same (a heading is set in one font), else None (a line
    that starts with an italic word, for example)."""
    letters = [c for c in line.chars if c[0].isalpha() and c[5] >= 0]
    if not letters:
        return None
    first = char_font(textpage, letters[0][5])
    return first if first == char_font(textpage, letters[-1][5]) else None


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


def line_room(lines):
    """For each line: (room, lead). room = the space left between the end
    of the line and the right edge of its column (where
    the lines that start near the same left edge, within two line
    heights: their upper quartile); lead = the width of the line's first word. If the next
    line's first word would have fitted in the room, the line break was
    meant: the end of a paragraph or of a list item."""
    by_left = sorted(lines, key=lambda o: o.left)
    lefts = [o.left for o in by_left]
    out = []
    for ln in lines:
        reach = 2 * max(ln.size, 1.0)
        lo = bisect.bisect_left(lefts, ln.left - reach)
        hi = bisect.bisect_right(lefts, ln.left + reach)
        near = sorted(o.right for o in by_left[lo:hi])
        edge = near[(3 * len(near)) // 4]  # upper quartile: a wide table line is not the edge
        word = []
        for c in ln.chars:
            if c[0].isspace():
                if word:
                    break
                continue
            word.append(c)
        lead = (word[-1][3] - word[0][1]) if word else 0.0
        # room left over after the next line's first word and a space of
        # one line height (a safe margin over a real space)
        out.append((edge - ln.right - ln.size, lead))
    return out


def is_prose(line, body):
    return (line.size >= PROSE_SIZE * body and line.blocks == 1
            and len(line.text) >= PROSE_LENGTH)


def is_section_heading(line, body):
    return (line.size >= PROSE_SIZE * body and line.blocks == 1
            and bool(SECTION_NUMBER.match(line.text)) and len(line.text.split()) <= 10
            and not SENTENCE_END.search(line.text))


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


def same_size(a, b):
    return abs(a - b) <= SAME_SIZE * max(a, b, 1.0)


def is_caption(lines, k, body):
    m = CAPTION_START.match(lines[k].text)
    if not m:
        return None
    if k > 0:
        before = lines[k - 1]
        far = before.bottom - lines[k].top > 0.6 * max(lines[k].size, 1.0) or before.top < lines[k].bottom
        if not (SENTENCE_END.search(before.text) or before.text.endswith(":") or far
                or not same_size(before.size, lines[k].size)):
            return None
    return "table" if m.group(1).lower().startswith("tab") else "figure"


def caption_end(lines, k, body):
    """Index after the last line of the caption that starts at line k."""
    first = lines[k]
    plain = same_size(first.size, body)
    if plain:
        # A caption in the size of the running text cannot be told from
        # it by size: only its first line, or the line after a bare
        # label ("Table 2" / "Table 2.")
        bare = re.fullmatch(r"(Table|TABLE|Figure|FIGURE|Fig\.?)\s*[A-Z]?\d+\.?", first.text)
        return k + 2 if bare and k + 1 < len(lines) else k + 1
    j = k + 1
    while j < len(lines) and j - k < MAX_CAPTION_LINES:
        ln, prev = lines[j], lines[j - 1]
        close = 0 <= prev.bottom - ln.top <= 0.8 * max(first.size, 1.0)
        if (not (close and same_size(ln.size, first.size)) or ln.blocks > 1
                or CAPTION_START.match(ln.text)):
            break
        j += 1
    return j


def drawings(page):
    """Boxes (left, bottom, right, top) of the drawings and pictures of a
    page, joined when they touch."""
    width, height = page.get_size()
    boxes = []
    for obj in page.get_objects(max_depth=1):
        if obj.type not in (2, 3, 5):  # path, image, form
            continue
        left, bottom, right, top = obj.get_bounds()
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


RULE_HEIGHT = 2.0    # points: a thinner, wide path is a horizontal rule


def rules(page):
    """Rules of a page, as boxes (left, bottom, right, top) of thin, long
    paths (horizontal, or vertical on a page turned sideways)."""
    out = []
    for obj in page.get_objects(max_depth=2):
        if obj.type != 2:  # path
            continue
        left, bottom, right, top = obj.get_bounds()
        if ((top - bottom <= RULE_HEIGHT and right - left >= MIN_DRAWING)
                or (right - left <= RULE_HEIGHT and top - bottom >= MIN_DRAWING)):
            out.append((left, bottom, right, top))
    return out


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


def table_cells(lines, page_rules):
    """Rows and columns of a table from its lines (table_grid). A table
    whose lines run up or down the page (a landscape table) is turned
    first, with its rules."""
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
    # (left, y, right), joining segments at the same height that touch
    # (a rule drawn in one piece per column)
    joined = []
    for a, y, c in sorted((a, (b + t) / 2, c) for a, b, c, t in page_rules
                          if t - b <= RULE_HEIGHT):
        for r in joined:
            if abs(r[1] - y) <= 1 and a <= r[2] + 3:
                r[2] = max(r[2], c)
                break
        else:
            joined.append([a, y, c])
    page_rules = joined
    pieces = [dict(text=t, left=l, bottom=b, right=r, top=tp)
              for ln in lines for t, l, b, r, tp in ln.fragments(TABLE_GAP, table=True)]
    if not pieces:
        return []
    left = min(p["left"] for p in pieces)
    right = max(p["right"] for p in pieces)
    top = max(p["top"] for p in pieces)
    bottom = min(p["bottom"] for p in pieces)
    width = max(right - left, 1.0)
    ys = [(y, (min(b, right) - max(a, left)) / width) for a, y, b in page_rules
          if bottom - 2 <= y <= top + 2 and min(b, right) - max(a, left) >= 0.3 * width]
    return build(pieces, ys)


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


def find_floats(page, lines, body, repeated, is_heading_text):
    """Tables and figures of one page.

    lines: Line objects; repeated(text) is True for a running header or
    footer; is_heading_text(text) is True for a common heading.
    Returns (taken, floats): taken is the set of line indices that leave
    the running text; floats is a list of dicts with kind, label
    (the caption's first line), caption (text) and lines (texts)."""
    taken, floats = set(), []
    captions = []
    k = 0
    while k < len(lines):
        kind = None if repeated(lines[k].text) else is_caption(lines, k, body)
        if not kind:
            k += 1
            continue
        end = caption_end(lines, k, body)
        if any(f["label"] == lines[k].text for f in captions):
            # the same caption twice (a shadow or an overprint): one is enough
            taken.update(range(k, end))
            k = end
            continue
        fl = {"kind": kind, "label": lines[k].text,
              "caption": join_lines(ln.text for ln in lines[k:end]), "lines": [],
              "top": lines[k].top, "bottom": lines[end - 1].bottom}
        taken.update(range(k, end))
        floats.append(fl)
        captions.append(fl)
        j = end
        if kind == "table":
            fl["table_lines"] = []
            while j < len(lines):
                ln = lines[j]
                if repeated(ln.text):
                    j += 1
                    continue
                heading = ((ln.text[:1].isupper() or ln.text[:1].isdigit())  # "3 RESULTS"
                           and ln.size >= PROSE_SIZE * body
                           and is_heading_text(ln.text))
                if (is_caption(lines, j, body) or heading or BOX_START.match(ln.text)
                        or is_section_heading(ln, body) or text_resumes(lines, j, body)):
                    break
                fl["lines"].append(ln.text)
                fl["table_lines"].append(ln)
                taken.add(j)
                j += 1
        k = j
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
    tables = [f for f in floats if f["kind"] == "table"]
    if tables:
        page_rules = rules(page)
        for fl in tables:
            fl["cells"] = table_cells(fl.pop("table_lines"), page_rules)
    return taken, floats


def read_layout(path, repeated_of, is_heading_text):
    """Pages of a PDF without their tables and figures.

    repeated_of(pages_lines) gives a function text -> True for running
    headers and footers, from the raw lines of all pages.
    Returns (texts, floats, styles): the text of each page (lines joined
    with newlines, tables and figures left out), the floats with their
    page number (from 1), and for each page the style of each of its
    lines (line_style)."""
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(path)
    try:
        pages = [pdf[n] for n in range(len(pdf))]
        all_lines = [page_lines(p.get_textpage()) for p in pages]
        body = body_size(all_lines)
        repeated = repeated_of([[ln.text for ln in lines] for lines in all_lines])
        font = body_font(all_lines, body) if body else None
        texts, floats, styles = [], [], []
        for n, (page, lines) in enumerate(zip(pages, all_lines), 1):
            taken, found = find_floats(page, lines, body, repeated, is_heading_text) if body else (set(), [])
            kept = [ln for k, ln in enumerate(lines) if k not in taken]
            texts.append("\n".join(ln.text for ln in kept))
            page_styles = [line_style(ln, body, font) for ln in kept]
            for st, (room, lead) in zip(page_styles, line_room(kept)):
                st["room"], st["lead"] = room, lead
            styles.append(page_styles)
            for fl in found:
                fl["page"] = n
                floats.append(fl)
        return texts, floats, styles
    finally:
        pdf.close()
