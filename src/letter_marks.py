"""Raised and lowered letters of the running text, for `methodtrace parse`:
"CO2" with a lowered 2 is also given as "CO_2", "x" with lowered "ij" as
"x_{ij}", a raised citation "coded12" as "coded^{12}".

The sentences themselves stay as they are read, since the rules look for
"CO2". So the letters of the paper are collected once more, each with its
place in its line (page_letters for a page of a PDF, xml_letters for <sub>,
<sup>, MathML and TeX), and each sentence is looked for among them by its
letters and digits (mark).

In a PDF only the place and the size of a letter tell that it is raised or
lowered: it is smaller than the letters of its line, and its baseline is
higher or lower than theirs.
"""
import re
import unicodedata
from bisect import bisect_left
from functools import lru_cache

try:
    from .pdf_lines import char_origin, upright
    from .sentences import HYPHENS, plain_letters
    from .xml_text import local, tex_text
except ImportError:             # run as a script: python src/parse.py
    from pdf_lines import char_origin, upright
    from sentences import HYPHENS, plain_letters
    from xml_text import local, tex_text

RAISED, LOWERED = "^", "_"
# x the letter height of the line
SMALL = 0.87        # a raised or lowered letter is at most so tall, one of the line itself taller
UP, DOWN = 0.12, 0.06       # its baseline is at least so much higher, or lower
SMALLER = 0.97      # one hardly smaller, or a sign (the boxes of signs may have any height),
MORE_UP, MORE_DOWN = 0.2, 0.1       # is at least so much higher or lower
SIGNS = frozenset("+-*\u2212\u2013\u2020\u2021\u2032\u2217")
SAME = 0.03         # two letters stand on the same baseline
FAR = 0.7           # and not farther away than this: that is another line
APART = 0.5         # a line of raised or lowered letters alone stands so close to its neighbour
OVERLAP = 0.3       # and shares so much of its height
OWN_LETTERS = 3     # letters of its own height that tell where a line stands
NEAREST = 5         # so many of them, the nearest, tell where the line stands at a letter

PIECE = 12          # letters a piece of a sentence has at least, when it is not found whole


@lru_cache(maxsize=4096)
def _plain(char):
    """The letters and digits of a character, small and without accents: a list."""
    return [c for c in unicodedata.normalize("NFKD", char).lower() if c.isalnum()]


class Letters:
    """The letters and digits of a text in small letters, without accents,
    and for each of them how it stands (RAISED, LOWERED or ""); and after a
    letter the other signs up to the next one ("+", "-", ",", "*"), with
    how they stand."""

    def __init__(self):
        self.letters, self.how, self.signs = [], [], {}

    def add(self, text, how=""):
        for char in text:
            plain = _plain(char)
            if plain:
                self.letters += plain
                self.how += [how] * len(plain)
            elif not char.isspace():
                self.signs.setdefault(len(self.letters) - 1, []).append((char.translate(HYPHENS), how))


class _Row:
    """A line of a page, with what tells how its letters stand."""

    def __init__(self, line):
        self.line, line = line, upright(line)
        self.chars, self.angle, self.size = line.chars, line.angle, line.size
        self.big = [k for k, c in enumerate(self.chars)
                    if c[5] >= 0 and c[0].isalnum() and c[4] - c[2] > SMALL * self.size]
        heights = sorted(c[4] - c[2] for c in self.chars if c[0].isalnum())
        self.letter = heights[len(heights) // 2] if heights else 0      # the height of its letters
        self.left, self.right = min(c[1] for c in self.chars), max(c[3] for c in self.chars)
        self.bottom, self.top = min(c[2] for c in self.chars), max(c[4] for c in self.chars)

    def beside(self, other):
        """Whether the other line stands right before or after this one, in the same row."""
        if other.angle != self.angle or not other.size:
            return False
        both = min(self.top, other.top) - max(self.bottom, other.bottom)
        gap = max(self.left - other.right, other.left - self.right)
        return both >= OVERLAP * min(self.size, other.size) and abs(gap) <= APART * other.size


def page_letters(textpage, lines):
    """The Letters of a page. lines: its lines of running text
    (pdf_lines.Line) in reading order; pdfium starts a new line at some
    raised or lowered letters, so a short line in smaller letters is
    compared with the line beside it."""
    out, origins = Letters(), {}
    rows = [_Row(line) for line in lines if line.chars]

    def origin(row, k):
        index = row.chars[k][5]
        if index not in origins:
            origins[index] = char_origin(textpage, index, row.angle)
        return origins[index]

    for n, row in enumerate(rows):
        base, size = row, row.size
        if len(row.big) < OWN_LETTERS or len(row.line.text) <= PIECE:
            near = [r for r in rows[max(n - 1, 0):n] + rows[n + 1:n + 2]
                    if row.beside(r) and r.big and row.letter <= SMALLER * r.size]
            if near:
                base = max(near, key=lambda r: len(r.big))
                size = base.size
        stands = [""] * len(row.chars)
        small = [k for k, c in enumerate(row.chars)
                 if c[5] >= 0 and (c[4] - c[2] <= SMALLER * size or c[0] in SIGNS) and not c[0].isspace()
                 ] if base.big else []
        for k in small:
            # the letters before it, else those after it: one of pdfium's lines may
            # hold two lines of the page, or run up or down a little
            at = bisect_left(base.big, k) if base is row else len(base.big) if base.left < row.left else 0
            for near in (base.big[max(at - NEAREST, 0):at], base.big[at:at + NEAREST]):
                feet = sorted(origin(base, j) for j in near)
                up = (origin(row, k) - feet[len(feet) // 2]) / size if feet else FAR
                if abs(up) < FAR:
                    small_one = row.chars[k][4] - row.chars[k][2] <= SMALL * size
                    stands[k] = (RAISED if up > (UP if small_one else MORE_UP) else
                                 LOWERED if up < -(DOWN if small_one else MORE_DOWN) else "")
                    break
        # letters of another font may have higher boxes: those that touch a raised or
        # lowered one and stand as high as it are so too
        for step, order in ((1, range(1, len(stands))), (-1, range(len(stands) - 2, -1, -1))):
            for k in order:
                if (stands[k - step] and not stands[k] and row.chars[k][5] >= 0 and not row.chars[k][0].isspace()
                        and abs(origin(row, k) - origin(row, k - step)) <= SAME * size):
                    stands[k] = stands[k - step]
        for c, how in zip(row.chars, stands):
            out.add(c[0], how)
    return out


# which children of a MathML element are lowered and raised
IN_MATH = {"msub": {1: LOWERED}, "msup": {1: RAISED}, "msubsup": {1: LOWERED, 2: RAISED}}
UP_MARK, DOWN_MARK, END_MARK = "\ue011", "\ue012", "\ue013"
TEX_SCRIPT = re.compile(r"(?<!\\)([_^])\s*(?:\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}|(\\[A-Za-z]+|[^\s\\{}]))")


def _add_tex(out, tex, how):
    """The formula of a <tex-math>, as xml_text.tex_text reads it."""
    marked = TEX_SCRIPT.sub(lambda m: (UP_MARK if m[1] == "^" else DOWN_MARK) + " "
                            + (m[2] if m[2] is not None else m[3]) + END_MARK, tex)
    now = how
    for char in plain_letters(tex_text(marked)):
        if char in (UP_MARK, DOWN_MARK):
            now = how or (RAISED if char == UP_MARK else LOWERED)
        elif char == END_MARK:
            now = how
        else:
            out.add(char, now)


def xml_letters(root):
    """The Letters of a JATS article."""
    out = Letters()

    def walk(el, how):
        name = local(el.tag)
        scripts = IN_MATH.get(name, {})
        out.add(plain_letters(el.text or ""), how)
        for n, child in enumerate(el):
            kind = local(child.tag)
            if kind == "tex-math":
                if not any(local(c.tag) == "math" for c in el):     # as xml_text.text_of
                    _add_tex(out, "".join(child.itertext()), how)
            elif kind:
                if any(x.get("ref-type") == "bibr" for x in (child, *child)):
                    # a citation, raised or not: the sentence has "[12]"
                    if kind in ("xref", "sup"):
                        out.add(plain_letters("".join(child.itertext())))
                    else:
                        walk(child, how)
                else:
                    walk(child, how or {"sup": RAISED, "sub": LOWERED}.get(kind) or scripts.get(n, ""))
            out.add(plain_letters(child.tail or ""), how)

    walk(root, "")
    return out


def _sentence_letters(text):
    """(the letters of a sentence, the index in the text of each)."""
    out, index = [], []
    for k, char in enumerate(text):
        plain = _plain(char)
        out += plain
        index += [k] * len(plain)
    return "".join(out), index


def _pieces(wanted, text, start, stop, first):
    """[(place in wanted, place in text, letters)] of a sentence in
    text[start:stop]: whole, after first if it can be, else in pieces one
    after the other (a footnote or the end of a page stands in it)."""
    at = text.find(wanted, first, stop)
    if at < 0:
        at = text.find(wanted, start, stop)
    if at >= 0:
        return [(0, at, len(wanted))]
    out, here, n = [], start, 0
    while n + PIECE <= len(wanted):
        at = text.find(wanted[n:n + PIECE], here, stop)
        if at < 0:
            n += 1
            continue
        size = PIECE
        while n + size < len(wanted) and at + size < stop and wanted[n + size] == text[at + size]:
            size += 1
        out.append((n, at, size))
        n, here = n + size, at + size
    return out


def _joined(text, how):
    """how, with the spaces between two letters that stand alike marked as they are: "1, 15"."""
    for m in re.finditer(r"\s+", text):
        if 0 < m.start() and m.end() < len(text) and how[m.start() - 1] == how[m.end()]:
            how[m.start():m.end()] = [how[m.end()]] * len(m.group())
    return how


def _written(text, how):
    """The text with the marks: how has the mark of each character."""
    out, k = [], 0
    while k < len(text):
        end = k + 1
        while end < len(text) and how[end] == how[k]:
            end += 1
        run = text[k:end]
        if how[k] and text[k - 1:k] != "^":       # "10^5" has it already
            run = how[k] + (run if len(run) == 1 else "{" + run + "}")
        out.append(run)
        k = end
    return "".join(out)


def mark(sentences, pages):
    """For each sentence its text with raised and lowered letters marked, or
    None when it has none. sentences: [(page or None, text)] in the order of
    the paper; pages: the Letters of each page, or of the whole article alone."""
    text, starts, how, signs = "", [], [], {}
    for p in pages:
        starts.append(len(text))
        signs.update({len(text) + k: s for k, s in p.signs.items()})
        text += "".join(p.letters)
        how += p.how
    starts += [len(text)] * 2
    marks = "".join(h or " " for h in how)
    marked_signs = {k for k, s in signs.items() if any(h for _, h in s)}
    out, first = [], 0
    for page, sentence in sentences:
        start, stop = (starts[page - 1], starts[page + 1]) if page else (0, len(text))
        wanted, index = _sentence_letters(sentence)
        plain = sentence.translate(HYPHENS)
        pieces = _pieces(wanted, text, start, stop, max(first, start)) if wanted else []
        found = [""] * len(sentence)
        for n, at, size in pieces:
            first = at + size
            if not marks[at:at + size].strip() and marked_signs.isdisjoint(range(at, at + size)):
                continue
            for j in range(size):
                found[index[n + j]] = how[at + j]
                k = index[n + j] + 1
                end = index[n + j + 1] if n + j + 1 < len(index) else len(sentence)
                for sign, sign_how in signs.get(at + j, []):
                    here = plain.find(sign, k, end)
                    if here >= 0:
                        found[here], k = sign_how, here + 1
        written = _written(sentence, _joined(sentence, found)) if any(found) else sentence
        out.append(written if written != sentence else None)      # "10^5" has its mark already
    return out
