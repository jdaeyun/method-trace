"""One open PDF shared by the readers of a paper.

pdf_layout.read_layout, pdf_headings.outline_titles, pdf_links.read_links and
pdf_quality.text_quality each take a path or a PdfDoc. Given a path, a
reader opens the file and closes it again; given a PdfDoc, it uses the
document's pages, text pages and lines (pdf_lines.page_lines), which
are read once and kept. pdf_text.extract_sentences opens one PdfDoc for
the whole paper, so the lines of each page are read once, not again for
the links, and the text checks come from the same text pages.
"""
import contextlib
import ctypes
import functools
import itertools
import struct


ALL_FORMS = 15      # levels of forms in forms: as deep as pypdfium2 looks


def page_objects(page, depth):
    """(object, kind) of the objects of a page as they are drawn, with
    those of its forms, down to depth levels (1: the page's own)."""
    import pypdfium2.raw as raw

    def walk(count, get, holder, level):
        for k in range(count(holder)):
            obj = get(holder, k)
            kind = raw.FPDFPageObj_GetType(obj)
            yield obj, kind
            if kind == raw.FPDF_PAGEOBJ_FORM and level < depth:
                yield from walk(raw.FPDFFormObj_CountObjects, raw.FPDFFormObj_GetObject, obj, level + 1)
    return walk(raw.FPDFPage_CountObjects, raw.FPDFPage_GetObject, page.raw, 1)


NUMBERS = ctypes.sizeof(ctypes.c_void_p) > 4      # not on Windows with 32 bits, which calls pdfium in another way
_ADDRESS, _INT = ctypes.c_void_p, ctypes.c_int
CALLS = {       # result and arguments of the functions of pdfium that are asked about every character
    "FPDFText_GetUnicode": (ctypes.c_uint, _ADDRESS, _INT),
    "FPDFText_HasUnicodeMapError": (_INT, _ADDRESS, _INT),
    "FPDFText_GetLooseCharBox": (_INT, _ADDRESS, _INT, _ADDRESS),
    "FPDFText_GetTextObject": (_ADDRESS, _ADDRESS, _INT)}


@functools.lru_cache(maxsize=None)
def direct(name):
    """A function of CALLS that takes and gives addresses as plain numbers.
    A page has thousands of characters, and this takes ctypes a third less
    time for each than to check and make its pointers."""
    import pypdfium2.raw as raw
    if not NUMBERS:
        return getattr(raw, name)
    return ctypes.PYFUNCTYPE(*CALLS[name])(ctypes.cast(getattr(raw, name), ctypes.c_void_p).value)


def address(pointer):
    """The address that a pointer of pdfium holds (0: none)."""
    if isinstance(pointer, int):
        return pointer
    return ctypes.addressof(pointer.contents) if pointer else 0


class PageChars:
    """The characters of a text page, read from pdfium once: a call to
    pdfium for every character is what reading a PDF spends most time on.

    n: characters in pdfium's list; text: pdfium's page text (without some
    characters of the list); codes: the code unit at each index of the
    list; unmapped: the indices without a usable Unicode value."""

    def __init__(self, textpage):
        self.textpage = textpage
        self.n = n = textpage.count_chars()
        self.text = textpage.get_text_range()
        self._page = page = address(textpage.raw) if NUMBERS else textpage.raw
        self._object_of = direct("FPDFText_GetTextObject")
        code, error = direct("FPDFText_GetUnicode"), direct("FPDFText_HasUnicodeMapError")
        self.codes = list(map(code, itertools.repeat(page, n), range(n)))
        self.unmapped = {k for k, e in enumerate(map(error, itertools.repeat(page, n), range(n))) if e}
        self._objects = None
        self._mcids = None
        self._boxes = None
        self._texts = None

    def object_at(self, k):
        """objects[k], without asking for the whole page."""
        if self._objects is not None:
            return self._objects[k]
        return address(self._object_of(self._page, k) or 0)

    @property
    def objects(self):
        """The address of the text object of each index (0: none): the
        same number for characters set together, which share font and
        marks."""
        if self._objects is None:
            self._objects = [address(obj or 0) for obj in map(
                self._object_of, itertools.repeat(self._page, self.n), range(self.n))]
        return self._objects

    @property
    def texts(self):
        """The text objects of the page, with those of its forms. A page has
        far fewer text objects than characters."""
        if self._texts is None:
            import pypdfium2.raw as raw
            self._texts = [obj for obj, kind in page_objects(self.textpage.page, ALL_FORMS)
                           if kind == raw.FPDF_PAGEOBJ_TEXT]
        return self._texts

    @property
    def boxes(self):
        """The box of each index as (left, bottom, right, top), with left <=
        right and bottom <= top whatever the PDF says; None: no box."""
        if self._boxes is None:
            import pypdfium2.raw as raw
            rects, size = (raw.FS_RECTF * self.n)(), ctypes.sizeof(raw.FS_RECTF)
            start = ctypes.addressof(rects)
            into = range(start, start + size * self.n, size) if NUMBERS else rects
            known = list(map(direct("FPDFText_GetLooseCharBox"), itertools.repeat(self._page, self.n),
                             range(self.n), into))
            self._boxes = [
                (left, bottom, right, top) if ok and left <= right and bottom <= top
                else (min(left, right), min(bottom, top), max(left, right), max(bottom, top)) if ok else None
                for ok, (left, top, right, bottom) in zip(known, struct.iter_unpack("4f", rects))]
        return self._boxes

    @property
    def mcids(self):
        """The marked-content id of each index (-1: none)."""
        if self._mcids is None:
            import pypdfium2.raw as raw
            ids = {a: raw.FPDFPageObj_GetMarkedContentID(ctypes.cast(a, raw.FPDF_PAGEOBJECT)) if a else -1
                   for a in set(self.objects)}
            self._mcids = [ids[a] for a in self.objects]
        return self._mcids


class PdfDoc:
    """An open PDF with its pages, text pages and lines kept as read."""

    def __init__(self, path):
        import pypdfium2 as pdfium
        self.path = path
        import pypdfium2.raw as raw
        self.pdf = pdfium.PdfDocument(path)
        self._pages, self._textpages, self._lines, self._signs = {}, {}, {}, {}
        self._chars = {}
        self._shapes = None    # pdf_shapes.SignShapes
        self._families = None  # pdf_signs.glyph_families of all pages, when a page needs them
        self._joined = None    # whether the PDF gives joined letters as one (_has_joined)
        self._reader = None    # pypdf's view of the file, opened when a page needs it
        # a tagged PDF (its catalog says so) may mark page furniture as
        # /Artifact; an untagged one is not searched for the marks
        self.tagged = bool(raw.FPDFCatalog_IsTagged(self.pdf.raw))

    def __len__(self):
        return len(self.pdf)

    def page(self, n):
        """Page n (from 0)."""
        if n not in self._pages:
            self._pages[n] = self.pdf[n]
        return self._pages[n]

    def textpage(self, n):
        if n not in self._textpages:
            self._textpages[n] = self.page(n).get_textpage()
        return self._textpages[n]

    def chars(self, n):
        """The PageChars of page n."""
        if n not in self._chars:
            self._chars[n] = PageChars(self.textpage(n))
        return self._chars[n]

    def signs(self, n):
        """The signs of page n that pdfium could not read, or read as others:
        those the PDF names (pdf_signs.page_signs; without them if pypdf
        cannot read the file), then the rest by their shape
        (pdf_shapes.SignShapes)."""
        if n not in self._signs:
            try:
                from .pdf_shapes import SignShapes
                from .pdf_signs import joined_letters, page_fonts, page_signs
            except ImportError:
                from pdf_shapes import SignShapes
                from pdf_signs import joined_letters, page_fonts, page_signs
            if self.tagged:     # the marks need the objects of every character
                self.chars(n).objects
            if self._shapes is None:
                self._shapes = SignShapes(self, page_fonts)
            chars = self.chars(n)
            fonts = page_fonts(chars)
            signs = page_signs(chars, fonts, lambda: self._font_tables(n), self._glyph_families)
            if self._has_joined(chars, signs):
                signs.update(joined_letters(chars, fonts, self._font_tables(n, joined=True)))
            self._signs[n] = {**signs, **self._shapes.on_page(n, fonts, signs)}
        return self._signs[n]

    def _glyph_families(self):
        if self._families is None:
            try:
                from .pdf_signs import glyph_families
            except ImportError:
                from pdf_signs import glyph_families
            self._families = set().union(*(glyph_families(self.chars(k)) for k in range(len(self))))
        return self._families

    def _has_joined(self, chars, signs):
        """Whether a page may have joined letters (fi, Th) that pdfium read as
        one letter or not at all: the PDF is asked for its glyphs only then."""
        try:
            from .pdf_signs import lost_joined
        except ImportError:
            from pdf_signs import lost_joined
        if self._joined is None:
            self._joined = any(lost_joined(self.chars(k).text) for k in range(len(self)))
        codes = chars.codes
        unread = chars.unmapped | ({k for k, code in enumerate(codes) if code == 0} if 0 in codes else set())
        return self._joined or any(97 <= code <= 122 for k in unread if k not in signs
                                   for code in (*codes[max(k - 1, 0):k], *codes[k + 1:k + 2]))

    def _font_tables(self, n, joined=False):
        import pypdf
        try:
            from .pdf_signs import font_tables, joined_tables
        except ImportError:
            from pdf_signs import font_tables, joined_tables
        try:
            if self._reader is None:
                self._reader = pypdf.PdfReader(self.path)
            return (joined_tables if joined else font_tables)(self._reader.pages[n])
        except Exception:  # a damaged or locked file: the signs stay unread
            return {}

    def lines(self, n):
        """pdf_lines.page_lines of page n. The Line objects are shared:
        readers must not change them."""
        if n not in self._lines:
            try:
                from .pdf_lines import hidden_chars, page_lines
            except ImportError:
                from pdf_lines import hidden_chars, page_lines
            chars = self.chars(n)
            self._lines[n] = page_lines(chars, self.tagged, self.signs(n), hidden_chars(self.page(n), chars))
        return self._lines[n]

    def close(self):
        """Close the text pages, then the pages, then the document (pdfium
        frees a page's objects when it is closed, not when the document is)."""
        self._lines.clear()
        self._chars.clear()
        if self._reader is not None:
            self._reader.close()
            self._reader = None
        for textpage in self._textpages.values():
            textpage.close()
        for page in self._pages.values():
            page.close()
        self._textpages.clear()
        self._pages.clear()
        self.pdf.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


@contextlib.contextmanager
def opened(source):
    """The PdfDoc of source: source itself if it is one (left open), else
    a new one for the path, closed afterwards."""
    if isinstance(source, PdfDoc):
        yield source
    else:
        with PdfDoc(source) as doc:
            yield doc
