"""Quality checks for PDFs that may have been read badly (QC flags).

In a batch of thousands of papers a person cannot open every PDF. These
checks give each PDF a few numbers from its text layer and its tables,
and the reasons to look at it by hand when a number passes its limit
(decision by the user, December 2026: such papers are read as usual and
marked; batch.py lists them in qc_review.csv). The limits are tuning
numbers: the open-access check sets have almost no bad PDFs, so they
were set on made-up PDFs and on the spread of the check sets.

- odd_chars: share of the visible characters that are private-use
  characters, control characters or U+FFFD (a font without a usable
  Unicode map often gives these).
- unmapped_chars: share of the characters that pdfium reports as having
  no Unicode mapping (FPDFText_HasUnicodeMapError).
- image_pages: share of the pages with almost no text (fewer than
  MIN_PAGE_CHARS visible characters) and pictures over half the page,
  together (an old scan may be stored as a few strips): scanned pages.
- chars_per_page: visible characters per page; very few means little
  text was read.
- tables / tables_failed: tables found by layout, and those whose grid
  could not be rebuilt (no cells, or fewer than two rows or columns).
"""
import ctypes
import unicodedata

if __package__:
    from .pdf_doc import opened
else:
    from pdf_doc import opened

MIN_PAGE_CHARS = 200     # a page with fewer visible characters has almost no text
IMAGE_SHARE = 0.5        # a picture over this share of the page
LIMITS = dict(odd_chars=0.02, unmapped_chars=0.02, image_pages=0.5)
MIN_CHARS_PER_PAGE = 300
MIN_TABLES, TABLES_FAILED_SHARE = 2, 0.5
QC_COLUMNS = ["qc", "qc_reasons", "qc_odd_chars", "qc_unmapped_chars", "qc_image_pages",
              "qc_chars_per_page", "qc_tables", "qc_tables_failed"]
# BREAK (U+FFFE, a line-end hyphen in pdfium's text) and 0x02 (the same in
# its character list) are not odd
NOT_ODD = {"\ufffe", "\x02"}


def _odd(ch):
    o = ord(ch)
    if 0xE000 <= o <= 0xF8FF or o >= 0xF0000 or ch == "\ufffd":
        return True
    return unicodedata.category(ch) == "Cc" and ch not in NOT_ODD


def text_quality(path):
    """The text-layer numbers of a PDF: pages, chars, odd_chars,
    unmapped_chars, image_pages (shares) and chars_per_page. path: a
    file or an open pdf_doc.PdfDoc."""
    import pypdfium2.raw as raw
    with opened(path) as doc:
        pages = len(doc)
        chars = odd = unmapped = counted = image_pages = 0
        for n in range(pages):
            page = doc.page(n)
            textpage = doc.textpage(n)
            text = textpage.get_text_range()
            visible = [ch for ch in text if not ch.isspace()]
            chars += len(visible)
            odd += sum(_odd(ch) for ch in visible)
            total = textpage.count_chars()
            counted += total
            unmapped += sum(bool(raw.FPDFText_HasUnicodeMapError(textpage.raw, k))
                            for k in range(total))
            if len(visible) < MIN_PAGE_CHARS and _has_page_picture(page, raw):
                image_pages += 1
        return dict(pages=pages, chars=chars,
                    odd_chars=odd / chars if chars else 0.0,
                    unmapped_chars=unmapped / counted if counted else 0.0,
                    image_pages=image_pages / pages if pages else 0.0,
                    chars_per_page=chars / pages if pages else 0.0)


def _has_page_picture(page, raw):
    """Whether pictures cover more than IMAGE_SHARE of the page,
    together: an old scan may be stored as a few strips."""
    area = page.get_width() * page.get_height()
    covered = 0.0
    for obj in page.get_objects():
        if obj.type != raw.FPDF_PAGEOBJ_IMAGE:
            continue
        box = [ctypes.c_float() for _ in range(4)]
        raw.FPDFPageObj_GetBounds(obj.raw, *(ctypes.byref(v) for v in box))
        left, bottom, right, top = (v.value for v in box)
        # abs: a flipped picture has its top below its bottom
        covered += abs((right - left) * (top - bottom))
        if area and covered > IMAGE_SHARE * area:
            return True
    return False


def table_quality(tables):
    """(tables, failed): tables found (dicts with cells, as
    pdf_text.table_rows gives them) and those whose grid has no cells
    or fewer than two rows or two columns."""
    failed = 0
    for t in tables:
        cells = t.get("cells") or []
        rows = {c["row"] for c in cells}
        cols = {c["col"] for c in cells}
        if len(rows) < 2 or len(cols) < 2:
            failed += 1
    return len(tables), failed


def qc_reasons(text, tables=0, failed=0, use_tables=False):
    """Reasons to check a PDF by hand (a list; empty if none). Tables that
    were not rebuilt are a reason only when the profile reads table cells
    (use_tables): on the check sets 23 of 194 PDFs have such tables
    (mostly "continued" parts), which do not matter to a profile that
    does not count tables."""
    reasons = []
    if text["pages"] and text["chars"] == 0:
        return ["no text layer (a scanned PDF?)"]
    if text["image_pages"] >= LIMITS["image_pages"]:
        reasons.append(f"scanned pages ({text['image_pages']:.0%} of pages are pictures "
                       "without text)")
    if text["chars_per_page"] < MIN_CHARS_PER_PAGE:
        reasons.append(f"little text ({text['chars_per_page']:.0f} characters a page)")
    if text["odd_chars"] > LIMITS["odd_chars"]:
        reasons.append(f"garbled text ({text['odd_chars']:.1%} private-use or control "
                       "characters)")
    if text["unmapped_chars"] > LIMITS["unmapped_chars"]:
        reasons.append(f"characters without a Unicode map ({text['unmapped_chars']:.1%})")
    if use_tables and tables >= MIN_TABLES and failed >= TABLES_FAILED_SHARE * tables:
        reasons.append(f"tables not rebuilt ({failed} of {tables} without a grid)")
    return reasons


def qc_row(path, tables=(), use_tables=False, text=None):
    """The QC columns of papers.csv for one PDF (QC_COLUMNS). text: the
    paper's text_quality if already known (it is read from path if not)."""
    if text is None:
        text = text_quality(path)
    n, failed = table_quality(tables)
    reasons = qc_reasons(text, n, failed, use_tables)
    return dict(qc="check" if reasons else "ok", qc_reasons="; ".join(reasons),
                qc_odd_chars=f"{text['odd_chars']:.4f}",
                qc_unmapped_chars=f"{text['unmapped_chars']:.4f}",
                qc_image_pages=f"{text['image_pages']:.2f}",
                qc_chars_per_page=f"{text['chars_per_page']:.0f}",
                qc_tables=n, qc_tables_failed=failed)
