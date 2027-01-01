"""Notes on the reading of PDFs that may have been read badly.

In a batch of thousands of papers a person cannot open every PDF. These
checks give each PDF a few numbers from its text layer and its tables,
and a note when a number passes its limit (such papers are read as
usual; batch.py lists them in reading_notes.csv). They find files
without usable text (scans, unreadable fonts, another language), not
errors of layout. The limits are tuning
numbers: the open-access check sets have almost no bad PDFs, so they
were set on made-up PDFs and on the spread of the check sets.

- odd_chars: share of the visible characters that are private-use
  characters, control characters or U+FFFD (a font without a usable
  Unicode map often gives these).
- unmapped_chars: share of the characters that pdfium reports as having
  no Unicode mapping (FPDFText_HasUnicodeMapError).
- lost_signs: characters without a usable Unicode value (as in the two
  numbers above) right before a number ("?0.67"): a minus, plus-minus or
  "at least" sign from a font that does not say which sign it is. They
  are few among all characters, but the value read is wrong ("0.67" for
  "-0.67"). A sign read as another character (a "$" for a "at least"
  sign) is not seen.
- image_pages: share of the pages with almost no text (fewer than
  MIN_PAGE_CHARS visible characters) and pictures over half the page,
  together (an old scan may be stored as a few strips): scanned pages.
- english_words: share of the words that are common English words
  (COMMON_WORDS: the, of, and ...). An English paper has about a fifth;
  a paper in another language has few (the rules are written for
  English).
- shifted_words: words that are a common English word with each letter
  moved SHIFT places on ("wkh" for "the", "ri" for "of"), per common
  English word: a font whose codes are off by a few letters gives text
  that has no odd characters and no Unicode error, but cannot be read.
- lost_letters: share of some common words that have lost their first
  letters ("(is" or ",is" for "This") or the joined letters inside them
  ("signi cant" for "significant"), counted for each kind apart (the
  larger share): a font that gives "Th" or "fi" as another character, or
  as none. The text looks normal to the checks above. Unlike them it is
  taken from the lines as they were read, after repairs.
- chars_per_page: visible characters per page; very few means little
  text was read.
- tables / tables_failed: tables found by layout, and those whose grid
  could not be rebuilt (no cells, or fewer than two rows or columns).
- tagged: whether the PDF says that it is tagged (its structure, such as
  the cells of a table, is marked in the file). It is no reason to look
  at a paper; it says something of the PDFs of a sample.
"""
import ctypes
import re
import unicodedata
import warnings
from collections import Counter

if __package__:
    from .pdf_boxes import moved, placed_objects
    from .pdf_doc import opened
    from .pdf_signs import GLYPH_CHARS
    from .sentences import LIGATURES, spell_ligatures
else:
    from pdf_boxes import moved, placed_objects
    from pdf_doc import opened
    from pdf_signs import GLYPH_CHARS
    from sentences import LIGATURES, spell_ligatures

MIN_PAGE_CHARS = 200     # a page with fewer visible characters has almost no text
IMAGE_SHARE = 0.5        # a picture over this share of the page
LIMITS = dict(odd_chars=0.02, unmapped_chars=0.02, image_pages=0.5)
COMMON_WORDS = {"the", "of", "and", "in", "to", "a", "with", "for", "was", "were",
                "is", "that", "on", "by"}
SHIFT = 3                # the shift seen in the development PDFs ("RI SDWLHQWV")
SHIFTED_WORDS = {"".join(chr((ord(c) - 97 + SHIFT) % 26 + 97) for c in w)
                 for w in COMMON_WORDS if len(w) > 1}
MIN_WORDS = 500          # fewer words: no language check
MIN_ENGLISH = 0.05       # a smaller share of common English words: not in English?
MAX_SHIFTED = 0.1        # more shifted words per common word: garbled
WORD = re.compile(r"[^\W\d_]+")
SIGNED = re.compile(r"\s?\.?\d")
MIN_LOST_SIGNS = 5       # this many unreadable signs before numbers: values are not reliable
# "This", "The" ... after their "Th" was read as one sign; words with their
# "fi", "ff", "fl" or "ffi" read as a sign or a space, or left out
TH_WORDS = "e|is|ese|ere|us|ey|eir|erefore"
LIGATURE_WORDS = dict(
    fi="significant significantly findings specific identified defined confidence scientific classified modified",
    ff="different difference differences", fl="influence", ffi="sufficient coefficient")


def _without(word, letters):
    before, after = word.split(letters, 1)
    return rf"{before}(?:[^\w\s]| )?{after}"


# (the words as they are, the words that lost letters)
LOST_LETTERS = [
    (re.compile(rf"(?<!\S)Th(?:{TH_WORDS})(?= [a-z])"), re.compile(rf"(?<!\S)[^\w\s](?:{TH_WORDS})(?= [a-z])")),
    (re.compile(rf"\b(?:{'|'.join(LIGATURE_WORDS.values()).replace(' ', '|')})\b"),
     re.compile(r"(?<![^\W\d_])(?:" + "|".join(
         _without(w, letters) for letters, words in LIGATURE_WORDS.items() for w in words.split())
         + r")(?![^\W\d_])"))]
MIN_LOST_WORDS = 5       # fewer such words say nothing
MAX_LOST_LETTERS = 0.2   # a larger share: garbled
MIN_CHARS_PER_PAGE = 300
MIN_TABLES, TABLES_FAILED_SHARE = 2, 0.5
READING_COLUMNS = ["reading", "reading_notes"] + [f"reading_{name}" for name in (
    "odd_chars", "unmapped_chars", "image_pages", "chars_per_page", "english_words", "shifted_words",
    "lost_letters", "lost_signs", "tables", "tables_failed", "tables_doubtful", "tagged")]
# BREAK (U+FFFE, a line-end hyphen in pdfium's text) and 0x02 (the same in
# its character list) are not odd
NOT_ODD = {"\ufffe", "\x02"}


def _odd(ch):
    o = ord(ch)
    if ch in LIGATURES:
        return False            # read as its letters (sentences.spell_ligatures)
    if 0xE000 <= o <= 0xF8FF or o >= 0xF0000 or ch == "\ufffd":
        return True
    return unicodedata.category(ch) == "Cc" and ch not in NOT_ODD


def text_quality(path):
    """The text-layer numbers of a PDF: pages, chars, odd_chars,
    unmapped_chars, image_pages, english_words, shifted_words, lost_letters (shares),
    words and chars_per_page. path: a file or an open pdf_doc.PdfDoc."""
    import pypdfium2.raw as raw
    odd_chars = _OddChars()
    with opened(path) as doc:
        pages = len(doc)
        chars = odd = unmapped = counted = image_pages = words = common = shifted = lost = 0
        for n in range(pages):
            read = doc.chars(n)
            text = read.text
            visible = Counter({ch: c for ch, c in Counter(text).items() if not ch.isspace()})
            n_visible = sum(visible.values())
            chars += n_visible
            odd += sum(c for ch, c in visible.items() if odd_chars[ch])
            counted += read.n
            signs = doc.signs(n)    # read from their glyph names: not lost
            codes = Counter(chr(read.codes[k]) for k in signs)
            odd -= sum(min(c, visible[ch]) for ch, c in codes.items() if odd_chars[ch])
            bad = {k for k in read.unmapped if k not in signs}
            unmapped += len(bad)
            lost += _lost_signs(read.codes, bad, signs, odd_chars)
            if n_visible < MIN_PAGE_CHARS and _has_page_picture(doc.page(n), raw):
                image_pages += 1
            if len(signs) >= GLYPH_CHARS:
                # letters read from their glyph numbers: the text with them
                text = "".join(signs.get(k, chr(c) if c else "") for k, c in enumerate(read.codes))
            for w in WORD.findall(text.lower()):
                words += 1
                common += w in COMMON_WORDS
                shifted += w in SHIFTED_WORDS
        return dict(pages=pages, chars=chars, words=words, tagged=doc.tagged,
                    english_words=common / words if words else 0.0,
                    shifted_words=shifted / common if common else float(shifted > 0),
                    odd_chars=odd / chars if chars else 0.0,
                    unmapped_chars=unmapped / counted if counted else 0.0,
                    lost_letters=_lost_letters(
                        " ".join(ln.text for n in range(pages) for ln in doc.lines(n))),
                    lost_signs=lost,
                    image_pages=image_pages / pages if pages else 0.0,
                    chars_per_page=chars / pages if pages else 0.0)


def _lost_letters(text):
    """The larger of the two shares of LOST_LETTERS in the text of a paper."""
    text = spell_ligatures(text)
    lost = [(len(gone.findall(text)), len(whole.findall(text))) for whole, gone in LOST_LETTERS]
    return max(n / (n + good) if n >= MIN_LOST_WORDS else 0.0 for n, good in lost)


class _OddChars(dict):
    """_odd of each character, worked out once."""

    def __missing__(self, ch):
        self[ch] = _odd(ch)
        return self[ch]


def _lost_signs(codes, bad, signs=(), odd_chars=None):
    """codes: the code of each character of pdfium's list (0: none). How
    many characters without a usable Unicode value (bad: their indices in
    the list; or _odd) stand right before a number, with
    at most a space or a decimal point between, and not after a letter
    (an odd letter or a bullet inside a word is no sign)."""
    odd_chars = _OddChars() if odd_chars is None else odd_chars
    text = [chr(c) if c else "" for c in codes]

    def char(k):
        return text[k] if 0 <= k < len(text) else ""
    found = 0
    odd = {ch for ch in set(text) if ch and odd_chars[ch]}
    for k in [k for k, ch in enumerate(text) if ch in odd or k in bad]:
        if k in signs or text[k].isspace():
            continue  # line ends are control characters too
        after = "".join(char(n) for n in range(k + 1, k + 4))
        if SIGNED.match(after) and not char(k - 1).isalpha():
            found += 1
    return found


def _has_page_picture(page, raw):
    """Whether pictures cover more than IMAGE_SHARE of the page,
    together: an old scan may be stored as a few strips."""
    area = page.get_width() * page.get_height()
    covered = 0.0
    box = [ctypes.c_float() for _ in range(4)]
    for obj, kind, place in placed_objects(page):
        if kind != raw.FPDF_PAGEOBJ_IMAGE or not raw.FPDFPageObj_GetBounds(obj, *box):
            continue
        left, bottom, right, top = moved([v.value for v in box], place)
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


def table_error_note(errors):
    """The note on errors of the tool in reading tables ([(page, error)]; page ""
    for XML), or ""."""
    where = Counter(type(e).__name__ + (f" on page {page}" if page else "") for page, e in errors)
    return ("an error of the tool in reading tables (" + ", ".join(where) + "): please report it"
            if errors else "")


def report_table_errors(errors, path, quality):
    """Put the errors into the dict quality, or warn when there is none."""
    if quality is not None:
        quality["table_errors"] = errors
    else:
        warnings.warn(f"{getattr(path, 'path', path)}: {table_error_note(errors)}", stacklevel=3)


def reading_notes(text, tables=0, failed=0, use_tables=False, doubtful=0):
    """Reasons to doubt the reading of a PDF (a list; empty if none). Tables that
    were not rebuilt, and signs lost before numbers, are a reason only
    when the profile reads table cells or values are asked for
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
    if text.get("lost_letters", 0) > MAX_LOST_LETTERS and text.get("english_words", 0) >= MIN_ENGLISH:
        reasons.append(f"garbled text (letters lost in {text['lost_letters']:.0%} of some common "
                       "words, such as the Th of This or the fi of significant)")
    if text.get("words", 0) >= MIN_WORDS:
        if text["shifted_words"] >= MAX_SHIFTED:
            reasons.append(f"garbled text (letters shifted: {text['shifted_words']:.0%} "
                           "as many shifted common words as common words)")
        elif text["english_words"] < MIN_ENGLISH:
            reasons.append(f"not in English? ({text['english_words']:.1%} common English words)")
    if use_tables and text.get("lost_signs", 0) >= MIN_LOST_SIGNS:
        reasons.append(f"signs not read ({text['lost_signs']} unreadable characters before "
                       "numbers, such as a minus)")
    if use_tables and tables >= MIN_TABLES and failed >= TABLES_FAILED_SHARE * tables:
        reasons.append(f"tables not rebuilt ({failed} of {tables} without a grid)")
    elif use_tables and tables >= MIN_TABLES and doubtful >= TABLES_FAILED_SHARE * tables:
        reasons.append(f"doubtful tables ({doubtful} of {tables}, see table_check in tables.csv)")
    return reasons


def reading_row(path, tables=(), use_tables=False, text=None):
    """The columns of papers.csv on the reading of one PDF (READING_COLUMNS). text: the
    paper's text_quality if already known (it is read from path if not)."""
    if text is None:
        text = text_quality(path)
    n, failed = table_quality(tables)
    doubtful = sum(bool(t.get("check")) for t in tables)
    reasons = reading_notes(text, n, failed, use_tables, doubtful)
    return dict(reading="note" if reasons else "ok", reading_notes="; ".join(reasons),
                reading_odd_chars=f"{text['odd_chars']:.4f}",
                reading_unmapped_chars=f"{text['unmapped_chars']:.4f}",
                reading_image_pages=f"{text['image_pages']:.2f}",
                reading_chars_per_page=f"{text['chars_per_page']:.0f}",
                reading_english_words=f"{text.get('english_words', 0.0):.3f}",
                reading_shifted_words=f"{text.get('shifted_words', 0.0):.3f}",
                reading_lost_letters=f"{text.get('lost_letters', 0.0):.3f}",
                reading_lost_signs=text.get("lost_signs", 0),
                reading_tables=n, reading_tables_failed=failed, reading_tables_doubtful=doubtful,
                reading_tagged="yes" if text.get("tagged") else "no")
