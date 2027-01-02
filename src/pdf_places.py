"""Where evidence sentences stand on the pages of a PDF, for the marks in
the browser viewer (export_json.py).

The hits have the sentence and its page, not its place. The reader puts
sentences together from tidied lines (hyphens and line ends taken out,
letters and signs restored), so a sentence is looked for by its letters and
digits alone. A sentence that is not on the page in one piece (it goes on in
the next page, or a footnote stands in it) is put together from pieces.

A place is {"page": number, "boxes": [[left, top, right, bottom], ...]}, one
box for each line, as shares (0 to 1) of the width and height of the page
as it is shown (pdf_boxes.on_page), so it holds at any zoom.
"""
import unicodedata
from pathlib import Path

try:
    from .pdf_boxes import on_page, union
    from .pdf_doc import PdfDoc
    from .pdf_text import file_sha256
    from .sentences import GREEK
except ImportError:             # run as a script: python src/export_json.py
    from pdf_boxes import on_page, union
    from pdf_doc import PdfDoc
    from pdf_text import file_sha256
    from sentences import GREEK

PIECE = 12          # letters a piece of a sentence has at least
ENOUGH = 0.6        # share of the letters of a sentence that must be found
PAGE_END = "\n"     # between the letters of two pages: no piece goes over it
NEAR = 40           # letters of the sentences before and after that are compared


def letters(text):
    """(the letters and digits of a text, or of a list of texts, in small
    letters and without accents; the index in it of each)."""
    out, index = [], []
    for k, char in enumerate(text):
        for c in unicodedata.normalize("NFKD", char.translate(GREEK)).lower():
            if c.isalnum():
                out.append(c)
                index.append(k)
    return "".join(out), index


class _Page:
    """The letters of a page and the boxes of its characters."""

    def __init__(self, doc, n):
        self.chars, self.page, self.number = doc.chars(n), doc.page(n), n + 1
        self.text = [chr(code) for code in self.chars.codes]
        for k, (high, low) in enumerate(zip(self.chars.codes, self.chars.codes[1:])):
            if 0xD800 <= high <= 0xDBFF and 0xDC00 <= low <= 0xDFFF:     # one character in two parts
                self.text[k:k + 2] = chr(0x10000 + ((high - 0xD800) << 10) + low - 0xDC00), ""
        for k, sign in doc.signs(n).items():        # as the sentences have them (pdf_lines.page_lines)
            self.text[k] = sign
        self.letters, self.index = letters(self.text)

    def whole_word(self, start, end):
        """Whether no letter stands right before or after the letters start to end.
        (A character of two parts has "" for the second one.)"""
        before = next(filter(None, reversed(self.text[:self.index[start]])), "")
        after = next(filter(None, self.text[self.index[end - 1] + 1:]), "")
        return not (before[-1:].isalpha() or after[:1].isalpha())

    def boxes(self, start, end):
        """A box for each line of the letters start to end."""
        kept = [on_page(self.page, self.chars.boxes[k]) for k in range(self.index[start], self.index[end - 1] + 1)
                if self.chars.boxes[k] and self.text[k].strip()]
        # characters outside the page as it is shown have no width or height left
        kept = [b for b in kept if b[2] > b[0] and b[3] > b[1]]
        # whether the text runs across the page or, in a turned table, up or down it
        steps = [abs(b[0] - a[0]) > abs(b[1] - a[1]) for a, b in zip(kept, kept[1:])]
        across = 2 * sum(steps) >= len(steps)
        lines, last = [], None
        for box in kept:
            if last and _same_line(last, box, across):
                lines[-1] = union([lines[-1], box])
            else:
                lines.append(box)
            last = box
        width, height = self.page.get_size()
        return [[round(v / size, 4) for v, size in zip(box, (width, height) * 2)] for box in lines]


def _same_line(last, box, across):
    """Whether a character stands in the line of the one before it, a raised one too."""
    a, b = (1, 3) if across else (0, 2)
    size = min(last[b] - last[a], box[b] - box[a])
    gap = max(box[1 - a] - last[3 - a], last[1 - a] - box[3 - a])
    return min(last[b], box[b]) - max(last[a], box[a]) > 0.3 * size and gap < 3 * (last[b] - last[a])


def _alike(a, b):
    """How many letters two texts have in common from their start."""
    n = 0
    for x, y in zip(a[:NEAR], b):
        if x != y:
            break
        n += 1
    return n


def _whole(page, wanted, before, after):
    """Where the letters of a sentence stand on a page in one piece: (start,
    end). When they stand there more than once: whole words first, then
    the place with the same text before and after, then the first."""
    found, at = [], page.letters.find(wanted)
    while at >= 0:
        end = at + len(wanted)
        near = (_alike(before[::-1], page.letters[max(at - NEAR, 0):at][::-1])
                + _alike(after, page.letters[end:end + NEAR]))
        found.append((page.whole_word(at, end), near, -at))
        at = page.letters.find(wanted, at + 1)
    return (-max(found)[2], -max(found)[2] + len(wanted)) if found else None


def _longest(text, wanted, first, last, start, end):
    """The longest piece of wanted[first:last] in text[start:end]: (its
    place in wanted, its place in text, letters), the first of equal
    ones; None when none has PIECE letters."""
    best, size = None, PIECE
    for at in range(first, last - PIECE + 1):
        while at + size <= last:
            here = text.find(wanted[at:at + size], start, end)
            if here < 0:
                break
            best = (at, here, size)
            size += 1
    return best


def _pieces(pages, wanted):
    """[(page, start, end)] of the pieces of a sentence, in reading order.
    The longest piece comes first, since a short one may stand elsewhere too;
    then what is before it is looked for before it, and the rest after it."""
    text = PAGE_END.join(p.letters for p in pages)
    found, left = [], [(0, len(wanted), 0, len(text))]
    while left:
        first, last, start, end = left.pop()
        best = _longest(text, wanted, first, last, start, end)
        if best:
            at, here, size = best
            found.append((here, size))
            left += [(first, at, start, here), (at + size, last, here + size, end)]
    pieces = []
    for here, size in sorted(found):
        n = text.count(PAGE_END, 0, here)
        begin = text.rfind(PAGE_END, 0, here) + 1
        pieces.append((pages[n], here - begin, here - begin + size))
    return pieces


class Finder:
    """Looks for sentences in one open PDF (pdf_doc.PdfDoc)."""

    def __init__(self, doc):
        self.doc, self._pages = doc, {}

    def _page(self, n):
        if n not in self._pages:
            self._pages[n] = _Page(self.doc, n)
        return self._pages[n]

    def places(self, sentence, page, before="", after=""):
        """The places of a sentence that the reader found on a page (its
        number, from 1), or [] when too little of it is found; before,
        after: the sentences around it."""
        wanted, count = letters(sentence)[0], len(self.doc)
        if not wanted or not 1 <= page <= count:
            return []
        first = self._page(page - 1)
        whole = _whole(first, wanted, letters(before)[0], letters(after)[0])
        if whole:
            pieces = [(first, *whole)]
        else:
            pieces = _pieces([self._page(n) for n in range(page - 1, min(page + 1, count))], wanted)
            if sum(end - start for _, start, end in pieces) < ENOUGH * len(wanted):
                return []
        out = []
        for on, start, end in pieces:
            if not out or out[-1]["page"] != on.number:
                out.append({"page": on.number, "boxes": []})
            out[-1]["boxes"] += on.boxes(start, end)
        return [place for place in out if place["boxes"]]


def add_places(paths, sha256, evidence):
    """Give each evidence entry its "places", from the first of the paths
    where the file with this SHA-256 is. Returns that path, or None: no places."""
    path = next((p for p in map(Path, paths) if p.is_file() and file_sha256(p) == sha256), None)
    if path is None:
        return None
    evidence = [e for e in evidence if str(e["page"]).isdigit()]
    if evidence:                # a PDF that batch could not read has none
        with PdfDoc(path) as doc:
            finder = Finder(doc)
            for e in evidence:
                e["places"] = finder.places(e["sentence"], int(e["page"]), e["context_before"], e["context_after"])
    return path
