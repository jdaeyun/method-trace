"""Signs that pdfium cannot read, from the names of their glyphs.

Some publishers' PDFs set the minus, plus-minus and "at least" signs in a
symbol font without a table of Unicode values. Its codes are given anew
in each PDF (code 1 is a minus in one paper and a plus-minus in the
next), so pdfium gives a control character: "-0.67" is read as "0.67"
with an unreadable character before it. The PDF still says which glyph
each code is (/Encoding /Differences: "1 /C0 3 /C6"), and in the fonts
of SIGNS a glyph name always means the same sign.

pdfium does not give /Differences, so pypdf reads them, only for a page
that has such a character. Nothing is guessed: a font not in SIGNS, a
name not in its table, or two fonts of one name on a page that disagree
leave the character as it was (pdf_quality counts it as a lost sign).
"""
import ctypes
import re

# Font name without its subset prefix -> glyph name -> sign. C0, C1 ... are
# the positions of TeX's symbol font (cmsy).
SIGNS = {
    "AdvP4C4E74": {
        "C0": "\u2212", "C1": "\u00b7", "C2": "\u00d7", "C3": "*", "C4": "\u00f7",
        "C6": "\u00b1", "C7": "\u2213", "C14": "\u00b0", "C15": "\u2022", "C17": "\u2261",
        "C20": "\u2264", "C21": "\u2265", "C24": "~", "C25": "\u2248",
        "C28": "\u226a", "C29": "\u226b", "C33": "\u2192"},
}
SUBSET = re.compile(r"^[A-Z]{6}\+")


def _font_name(textpage, k, raw):
    """The name of character k's font, without a subset prefix."""
    obj = raw.FPDFText_GetTextObject(textpage.raw, k)
    if not obj:
        return ""
    name = ctypes.create_string_buffer(128)
    raw.FPDFFont_GetBaseFontName(raw.FPDFTextObj_GetFont(obj), name, len(name))
    return SUBSET.sub("", name.value.decode("utf-8", "replace"))


def _value(obj):
    return obj.get_object() if hasattr(obj, "get_object") else obj


def code_names(encoding):
    """{code: glyph name} of a font's /Encoding, from its /Differences."""
    names, code = {}, 0
    differences = encoding.get("/Differences") if isinstance(encoding, dict) else None
    for item in _value(differences) or []:
        item = _value(item)
        if isinstance(item, (int, float)):
            code = int(item)
        else:
            names[code] = str(item).lstrip("/")
            code += 1
    return names


def font_tables(page):
    """{font name: [{code: glyph name}, ...]} of the SIGNS fonts of a
    pypdf page: a list, since two subsets of a font may be on one page."""
    resources = _value(page.get("/Resources")) or {}
    tables = {}
    for font in (_value(resources.get("/Font")) or {}).values():
        font = _value(font)
        name = SUBSET.sub("", str(font.get("/BaseFont", "")).lstrip("/"))
        if name in SIGNS:
            tables.setdefault(name, []).append(code_names(_value(font.get("/Encoding"))))
    return tables


def page_signs(textpage, tables_of):
    """{index in pdfium's list: sign} for the characters of a text page
    that pdfium could not read and whose glyph name says what they are.
    tables_of() gives font_tables of the page; it is called only when
    the page has an unreadable character of a SIGNS font."""
    import pypdfium2.raw as raw
    signs, tables = {}, None
    for k in range(textpage.count_chars()):
        if not raw.FPDFText_HasUnicodeMapError(textpage.raw, k):
            continue
        font = _font_name(textpage, k, raw)
        if font not in SIGNS:
            continue
        if tables is None:
            tables = tables_of()
        code = raw.FPDFText_GetUnicode(textpage.raw, k)
        names = {table.get(code) for table in tables.get(font, [])}
        sign = SIGNS[font].get(names.pop()) if len(names) == 1 else None
        if sign:
            signs[k] = sign
    return signs
