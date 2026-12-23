"""One open PDF shared by the readers of a paper.

pdf_layout.read_layout, pdf_text.outline_titles, pdf_links.read_links and
pdf_quality.text_quality each take a path or a PdfDoc. Given a path, a
reader opens the file and closes it again; given a PdfDoc, it uses the
document's pages, text pages and lines (pdf_layout.page_lines), which
are read once and kept. pdf_text.extract_sentences opens one PdfDoc for
the whole paper, so the lines of each page are read once, not again for
the links, and the QC numbers come from the same text pages.
"""
import contextlib


class PdfDoc:
    """An open PDF with its pages, text pages and lines kept as read."""

    def __init__(self, path):
        import pypdfium2 as pdfium
        self.path = path
        import pypdfium2.raw as raw
        self.pdf = pdfium.PdfDocument(path)
        self._pages, self._textpages, self._lines, self._signs = {}, {}, {}, {}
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

    def signs(self, n):
        """pdf_signs.page_signs of page n: the signs pdfium could not read
        but the PDF names. Empty if pypdf cannot read the file."""
        if n not in self._signs:
            try:
                from .pdf_signs import page_signs
            except ImportError:
                from pdf_signs import page_signs
            self._signs[n] = page_signs(self.textpage(n), lambda: self._font_tables(n))
        return self._signs[n]

    def _font_tables(self, n):
        import pypdf
        try:
            from .pdf_signs import font_tables
        except ImportError:
            from pdf_signs import font_tables
        try:
            if self._reader is None:
                self._reader = pypdf.PdfReader(self.path)
            return font_tables(self._reader.pages[n])
        except Exception:  # a damaged or locked file: the signs stay unread
            return {}

    def lines(self, n):
        """pdf_layout.page_lines of page n. The Line objects are shared:
        readers must not change them."""
        if n not in self._lines:
            try:
                from .pdf_layout import page_lines
            except ImportError:
                from pdf_layout import page_lines
            self._lines[n] = page_lines(self.textpage(n), self.tagged, self.signs(n))
        return self._lines[n]

    def close(self):
        """Close the text pages, then the pages, then the document (pdfium
        frees a page's objects when it is closed, not when the document is)."""
        self._lines.clear()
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
