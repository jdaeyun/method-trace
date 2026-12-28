"""Signs by their shape, for characters whose font says nothing of use.

pdf_signs knows the signs of some fonts by name. In any other font a sign
without a Unicode value, or given as another character, is told by what it
looks like: the character is drawn (48 pixels to the letter size) and the
rows of ink are compared with those of - = + \u00b1 \u00d7 < > \u2264 \u2265. A shape that
is not clearly one of them gives nothing.

Only two kinds of characters get a sign so: those without a Unicode value,
and those of a font with FEW_LETTERS different letters or fewer in the paper
(a font of signs, not of text). A letter x stays an x, and a dash stays the
dash it is.
"""
import ctypes
import itertools
import re
import unicodedata

PIXELS = 48             # of the picture, to the letter size
FEW_LETTERS = 8         # different letters of a font of signs, at most
INK = 0.45              # share of the darkest pixel: this dark is ink
FULL = 0.88             # share of the width: a row with one run this long is a bar
DASHES = (0.4, 0.8)     # letter sizes: a shorter line is a hyphen, a longer one an em dash, no minus
ROOM = (0.7, 2.0)       # letter sizes from a space to the next, with a sign between: a space is 0.25, "=" 0.56
UNKNOWN = 0xFFFD        # the character that a font gives for all it has no value for
# A character with a value is only drawn where a sign can stand: a letter or
# digit alone, a comma or stop not after a word, or another sign
PLACE = re.compile(r"\b[^\W_]\b|[^\w\s.,;:()\-\x00-\x1f\ud800-\udfff]|(?<!\w)[.,;:]")
SAMPLE = 31              # each such letter of a page is asked for its font, to tell the fonts of text early
NEAR = 60                # so many characters on each side of a character are asked, too
NEGATIVE = bytes(range(255, -1, -1))
# Characters that look like a sign and are none of it, or are the same sign in another form
ALIKE = {"\u2212": "_\u00ad\u00af\u30fc\u4e00\u2500", "=": "\u2550", "+": "\u271a", "\u00d7": "xX\u0445\u0425\u03c7\u03a7\u2715\u2716\u2a2f",
         "<": "\u2039\u27e8\u2329\u3008\u02c2", ">": "\u203a\u27e9\u232a\u3009\u02c3\u25b8\u25ba\u25b6\u2023\u27a4",
         "\u00b1": "", "\u2264": "\u2a7d\u2266", "\u2265": "\u2a7e\u2267"}


def runs(row, dark):
    """[(start, end)] of the runs of ink in a row of pixels."""
    found, start = [], None
    for x, value in enumerate(row):
        if value >= dark:
            if start is None:
                start = x
        elif start is not None:
            found.append((start, x))
            start = None
    if start is not None:
        found.append((start, len(row)))
    return found


def _stem(rows, width):
    """Whether each row is one narrow run in the middle."""
    return bool(rows) and all(len(r) == 1 and r[0][1] - r[0][0] <= 0.3 * width
                              and abs((r[0][0] + r[0][1]) / 2 - width / 2) <= 0.1 * width for r in rows)


def _plus(rows, width):
    """Whether the rows are a bar with a stem over and under it."""
    n = len(rows)
    bars = [i for i, r in enumerate(rows) if _bar(r, width)]
    if not bars or bars[-1] - bars[0] + 1 != len(bars) or len(bars) > 0.35 * n:
        return False
    over, under = rows[:bars[0]], rows[bars[-1] + 1:]
    if over and not _stem(over[-1:], width):        # a row at the edge of the bar, half inked
        over = over[:-1]
    if under and not _stem(under[:1], width):
        under = under[1:]
    return (_stem(over, width) and _stem(under, width) and abs(len(over) - len(under)) <= 0.2 * n
            and min(len(over), len(under)) >= 0.2 * n)


def _bar(row, width):
    return len(row) == 1 and row[0][1] - row[0][0] >= FULL * width


def _mirrored(rows, width):
    return [[(width - b, width - a) for a, b in reversed(r)] for r in rows]


def _straight(edge, width):
    """Whether the numbers go evenly from the first to the last."""
    last = len(edge) - 1
    return last > 1 and max(abs(x - (edge[0] + (edge[-1] - edge[0]) * i / last)) for i, x in enumerate(edge)) <= 0.1 * width


def _points_left(rows, width):
    """Whether the rows are a "<": one run in each, that goes straight to
    the left edge and back. A filled triangle is none."""
    n = len(rows)
    if n < 8 or any(len(r) != 1 for r in rows):
        return False
    left, right = [r[0][0] for r in rows], [r[0][1] for r in rows]
    near = [i for i, x in enumerate(left) if x <= min(left) + 1]
    tip, end = near[0], near[-1]
    return (end - tip <= 0.3 * n and 0.36 * n <= (tip + end) / 2 <= 0.62 * n and left[tip] <= 0.06 * width
            and right[(tip + end) // 2] <= 0.6 * width
            and max(right[:3]) >= 0.85 * width and max(right[-3:]) >= 0.85 * width
            and min(left[0], left[-1]) >= 0.5 * width
            and _straight(left[1:tip + 1], width) and _straight(left[end:-1], width))


def _angle(rows, width):
    if _points_left(rows, width):
        return "<"
    return ">" if _points_left(_mirrored(rows, width), width) else None


def _over_slanted_bar(rows, width):
    """Whether the rows are a "<" with a line under its lower arm, in the
    direction of the arm: there each row has two runs."""
    two = [i for i, r in enumerate(rows) if len(r) == 2]
    n = len(rows)
    if len(two) < 0.12 * n or any(len(r) not in (1, 2) for r in rows) or two[0] < 0.45 * n or two[-1] < 0.6 * n:
        return False
    return (_points_left([r[-1:] for r in rows[:two[-1] + 1]], width)
            and max([r[0][1] for r in rows[two[-1] + 1:]] or [width]) >= 0.75 * width
            and min(rows[i][0][0] for i in two) <= 0.08 * width)


def _cross(rows, width):
    """Whether two lines cross in the middle, from corner to corner."""
    half = len(rows) / 2
    for i, r in enumerate(rows):
        away = abs(i + 0.5 - half) / half       # 1 in the first and last row, 0 in the middle
        if away > 0.45:
            if len(r) != 2 or any(abs((a + b) / 2 - width * (0.5 + side * 0.42 * away)) > 0.12 * width
                                  for side, (a, b) in zip((-1, 1), r)):
                return False
        elif away < 0.15 and (len(r) != 1 or r[0][1] - r[0][0] > 0.45 * width):
            return False
    return True


def shape(width, height, pixels, box):
    """The sign that a picture shows, or None. pixels: the ink of width x
    height points, row by row (0 to 255); box: the left, right, bottom and
    top of the character in letter sizes, from its place on the line."""
    dark = INK * max(pixels)
    rows = [runs(pixels[y * width:(y + 1) * width], dark) for y in range(height)]
    inked = [y for y, r in enumerate(rows) if r]
    if not dark or not inked:
        return None
    rows = rows[inked[0]:inked[-1] + 1]
    left, h = min(r[0][0] for r in rows if r), len(rows)
    w = max(r[-1][1] for r in rows if r) - left
    # not all of the character: something else is drawn there
    if w < 8 or h < 0.7 * PIXELS * (box[3] - box[2]) - 2 or w < 0.7 * PIXELS * (box[1] - box[0]) - 2:
        return None
    rows = [[(a - left, b - left) for a, b in r] for r in rows]
    kinds = ["bar" if _bar(r, w) else "part" if r else "gap" for r in rows]
    if set(kinds) == {"bar"}:
        middle = (box[2] + box[3]) / 2
        if w < 2.2 * h or h > 0.2 * PIXELS or not 0.1 <= middle <= 0.5:
            return None
        return "-" if w < DASHES[0] * PIXELS else "\u2212" if w <= DASHES[1] * PIXELS else "\u2014"
    if h < 8:
        return None
    bands = []
    for kind in kinds:
        if bands and bands[-1][0] == kind:
            bands[-1][1] += 1
        else:
            bands.append([kind, 1])
    bands = [b for b in bands if b != ["part", 1]]      # a row at an edge, half inked
    if [b[0] for b in bands] == ["bar", "gap", "bar"]:
        first, second = bands[0][1], bands[2][1]
        if abs(first - second) <= 2 and max(first, second) <= 0.45 * h and w >= 0.9 * h:
            return "="
    ratio = w / h
    if 0.8 <= ratio <= 1.25 and _plus(rows, w):
        return "+"
    if 0.6 <= ratio <= 1.6:
        sign = _angle(rows, w)
        if sign:
            return sign
    # a plus, or an angle, over a bar
    end = h
    while end and kinds[end - 1] == "bar":
        end -= 1
    if 0 < h - end <= 0.25 * h and 0.55 <= ratio <= 1.35:
        while end and not rows[end - 1]:
            end -= 1
        over = rows[:end]
        for upper in (over, over[:-1]):
            while upper and not upper[-1]:
                upper = upper[:-1]
            if ratio >= 0.65 and _plus(upper, w):
                return "\u00b1"
            sign = _angle(upper, w)
            if sign:
                return "\u2264" if sign == "<" else "\u2265"
    if 0.55 <= ratio <= 1.35:
        if _over_slanted_bar(rows, w):
            return "\u2264"
        if _over_slanted_bar(_mirrored(rows, w), w):
            return "\u2265"
    if 0.8 <= ratio <= 1.25 and _cross(rows, w):
        return "\u00d7"
    return None


def same_sign(char, sign):
    """Whether a character is the sign already, also a raised or a wide one, or only looks like it (ALIKE)."""
    return (sign == "-" or unicodedata.normalize("NFKC", char) == sign or char in ALIKE.get(sign, ALIKE["\u2212"])
            or sign in "\u2212\u2014" and unicodedata.category(char) == "Pd")


class Pen:
    """Draws characters of one page of a PDF (chars: its PageChars)."""

    def __init__(self, page, chars):
        import pypdfium2.raw as raw
        self.raw, self.page, self.chars, self.text = raw, page.raw, chars, chars.textpage.raw
        corner = [ctypes.c_float() for _ in range(4)]
        self.x = self.y = 0.0       # the corner of the page's box: its picture starts there
        if raw.FPDFPage_GetCropBox(self.page, *corner) or raw.FPDFPage_GetMediaBox(self.page, *corner):
            self.x, self.y = corner[0].value, corner[1].value
        self.height = raw.FPDF_GetPageHeightF(self.page)
        self.turned = bool(raw.FPDFPage_GetRotation(self.page))

    def picture(self, left, bottom, right, top, size):
        """(width, height, pixels) of a part of the page, PIXELS to size points."""
        raw, scale = self.raw, PIXELS / size
        left, right, bottom, top = left - self.x, right - self.x, bottom - self.y, top - self.y
        width, height = max(1, round((right - left) * scale)), max(1, round((top - bottom) * scale))
        bitmap = raw.FPDFBitmap_CreateEx(width, height, raw.FPDFBitmap_Gray, None, 0)
        try:
            raw.FPDFBitmap_FillRect(bitmap, 0, 0, width, height, 0xFFFFFFFF)
            raw.FPDF_RenderPageBitmapWithMatrix(
                bitmap, self.page, raw.FS_MATRIX(scale, 0, 0, scale, -left * scale, (top - self.height) * scale),
                raw.FS_RECTF(0, 0, width, height), raw.FPDF_GRAYSCALE)
            stride = raw.FPDFBitmap_GetStride(bitmap)
            data = ctypes.string_at(raw.FPDFBitmap_GetBuffer(bitmap), stride * height)
        finally:
            raw.FPDFBitmap_Destroy(bitmap)
        return width, height, b"".join(data[y * stride:y * stride + width] for y in range(height)).translate(NEGATIVE)

    def place(self, k):
        """(x, y, letter size) of character k, or None if it is turned."""
        raw, x, y = self.raw, ctypes.c_double(), ctypes.c_double()
        if self.turned or abs(raw.FPDFText_GetCharAngle(self.text, k)) > 0.01 or not raw.FPDFText_GetCharOrigin(self.text, k, x, y):
            return None
        size, matrix = raw.FPDFText_GetFontSize(self.text, k), raw.FS_MATRIX()
        if raw.FPDFText_GetMatrix(self.text, k, matrix):
            size *= abs(matrix.d) or 1
        return (x.value, y.value, size) if size > 0 else None

    def between(self, a, b):
        """The sign that stands between the characters a and b of one line, or None."""
        first, second = self.place(a), self.place(b)
        if not first or not second or abs(first[1] - second[1]) > 0.1 * first[2]:
            return None
        (x, y, size), end = first, second[0]
        if not ROOM[0] * size <= end - x <= ROOM[1] * size:
            return None
        width, height, pixels = self.picture(x, y - 0.1 * size, end, y + 0.8 * size, size)
        inked = [i for i, v in enumerate(pixels) if v >= INK * 255]
        if not inked:
            return None
        rows, across = [i // width for i in inked], [i % width for i in inked]
        up = 0.8 - max(rows) / PIXELS, 0.8 - min(rows) / PIXELS
        return shape(width, height, pixels, [min(across) / PIXELS, max(across) / PIXELS, *up])

    def sign(self, k):
        """The sign that character k of the text page looks like, or None."""
        at = self.place(k)
        left, right, bottom, top = (ctypes.c_double() for _ in range(4))
        if not at or not self.raw.FPDFText_GetCharBox(self.text, k, left, right, bottom, top):
            return None
        x, y, size = at
        box = [v.value for v in (left, right, bottom, top)]
        if not 0 < box[1] - box[0] <= 3 * size or not 0 < box[3] - box[2] <= 3 * size:
            return None
        edge = 0.02 * size
        drawn = self.picture(box[0] - edge, box[2] - edge, box[1] + edge, box[3] + edge, size)
        return shape(*drawn, [(box[0] - x) / size, (box[1] - x) / size, (box[2] - y) / size, (box[3] - y) / size])


def dropped_equals(pen, signs):
    """{index: "="} for the equals signs that pdfium leaves out of its list.
    In a font that gives glyph numbers (pdf_signs.glyph_numbers) "=" is
    32, and pdfium takes it for a second space after one that it has put
    in itself. "n = 45" is then a 3 (the font's space), a space of pdfium, and
    a 3 again, with room for the sign between them, and it stands there."""
    codes, found = pen.chars.codes, {}
    for k, sign in signs.items():
        if codes[k] == 3 and sign == "" and codes[k + 1:k + 3] == [32, 3] and signs.get(k + 2) == "" and k + 1 not in signs:
            if pen.between(k, k + 2) == "=":
                found[k + 2] = "="
    return found


class SignShapes:
    """The signs of a paper by their shape. Each character of a font is
    drawn twice in the paper, at its first places, not at each."""

    def __init__(self, doc, page_fonts):
        """doc: the PdfDoc; page_fonts: that of pdf_signs."""
        self.doc, self.page_fonts = doc, page_fonts
        self.seen = {}      # (font, code, whether unread) -> the signs of the places drawn so far
        self.few = {}       # font name -> whether it has few letters (FEW_LETTERS)
        self.sample = {}    # font name -> some of its letters

    def letters(self, name):
        """The different letters of a font in the paper, at most one more than FEW_LETTERS."""
        letters = set()
        for n in range(len(self.doc)):
            chars = self.doc.chars(n)
            objects = {a for a, (_, other) in self.page_fonts(chars).items() if other == name}
            for k, code in enumerate(chars.codes if objects else ()):
                if (code not in letters and chr(code).isalpha() and k not in chars.unmapped
                        and chars.object_at(k) in objects):
                    letters.add(code)
                    if len(letters) > FEW_LETTERS:
                        return letters
        return letters

    def few_letters(self, name):
        """Whether the font has FEW_LETTERS different letters or fewer in the paper."""
        if name not in self.few:
            self.few[name] = len(self.letters(name)) <= FEW_LETTERS
        return self.few[name]

    def note_letters(self, chars, fonts, places):
        """Marks fonts of text (few) by the letters at these indices of a
        page. The others are not told by it: few_letters looks at all letters."""
        for k in places:
            if chr(chars.codes[k]).isalpha() and k not in chars.unmapped:
                name = fonts.get(chars.object_at(k), (0, ""))[1]
                letters = self.sample.setdefault(name, set())
                letters.add(chars.codes[k])
                if len(letters) > FEW_LETTERS:
                    self.few[name] = False

    def sign_of(self, pen, k, name, unread):
        """The sign that character k looks like, if it is not that already."""
        sign = pen.sign(k)
        if sign and not unread and (same_sign(chr(pen.chars.codes[k]), sign) or not self.few_letters(name)):
            return None
        return sign

    def on_page(self, n, fonts, signs):
        """{index: sign} for the characters of page n that are not in
        signs. fonts: the page_fonts of the page."""
        chars = self.doc.chars(n)
        pen = Pen(self.doc.page(n), chars)
        self.note_letters(chars, fonts, range(0, len(chars.codes), SAMPLE))
        places = [m.start() for m in PLACE.finditer("".join(map(chr, chars.codes)))]
        groups = {}
        looked = set()      # fonts whose letters near a character were asked for: that is faster than to draw it
        for k in sorted(chars.unmapped) + [k for k in places if k not in chars.unmapped]:
            if k not in signs or k in chars.unmapped and "\u0370" <= signs[k] <= "\u03ff":     # a letter by GREEK
                font = fonts.get(chars.object_at(k))
                if font and font[1] not in self.few and font[1] not in looked:
                    looked.add(font[1])
                    self.note_letters(chars, fonts, range(max(k - NEAR, 0), min(k + NEAR, len(chars.codes))))
                if font and (k in chars.unmapped or self.few.get(font[1], True)):
                    groups.setdefault((*font, chars.codes[k], k in chars.unmapped), []).append(k)
        found = dropped_equals(pen, signs)
        for (font, name, code, unread), ks in groups.items():
            seen = self.seen.setdefault((font, code, unread), [])
            # a turned character cannot be drawn, which says nothing about its sign
            for k in itertools.islice((k for k in ks if pen.place(k)), 2 - len(seen)):
                seen.append(self.sign_of(pen, k, name, unread))
            if unread:
                if len(set(seen)) == 1 and seen[0]:
                    found.update(dict.fromkeys(ks, seen[0]))
            elif any(seen) or code == UNKNOWN:      # a font may give several signs as one character
                drawn = {k: self.sign_of(pen, k, name, unread) for k in ks}
                found.update({k: sign for k, sign in drawn.items() if sign})
        return found
