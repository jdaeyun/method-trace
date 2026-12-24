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

The same fonts also give some signs the glyph names of other characters:
"=" is named onequarter and the prime zero, so pdfium reads "P = 0.02" as
"P \u00bc 0.02" and "the 5\u2032 end" as "the 50 end". MISREAD has these,
for the characters of these fonts only (the thorn of an Icelandic name is
in the font of the text).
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
# Font name -> character pdfium gives -> the sign printed. Most are the
# place of the sign in TeX's symbol font (zero is place 48, the prime).
_BOTH = {"\u00bc": "=", "\u00fe": "+", "\u00f0": "(", "\u00de": ")", "\u00bd": "[",
         "0": "\u2032", "!": "\u2192", "j": "|", "p": "\u221a", "y": "\u2020"}
MISREAD = {
    "AdvP4C4E74": dict(_BOTH, **{
        "4": "\u25b3", "k": "\u2016", "x": "\u00a7", "z": "\u2021", "{": "\u00b6",
        "\u00c6": "\u00b1"}),
    "TeX_CM_Maths_Symbols": dict(_BOTH, **{
        "\x00": "\u2212", "2": "\u2208", "f": "{", "g": "}", "h": "\u27e8", "i": "\u27e9"}),
}
_MISREAD_CODES = {ord(c) for table in MISREAD.values() for c in table}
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


# A TrueType font without Unicode values gives the numbers of its glyphs.
# Most fonts have them in one order, that of Apple's standard glyph list:
# 3 is the space, 4 to 97 are ASCII 33 to 126 and 98 on the upper half of
# Mac Roman. "stretching" is read as "VWUHWFKLQJ", each letter 29 too low.
GLYPH_CHARS = 40            # unread characters of a font that show its order
GLYPH_SPACES = (0.08, 0.3)  # share of glyph 3 in running text
GLYPH_LETTERS = 0.6         # share of small letters and spaces once read


def glyph_char(code):
    """The character of a glyph number in the standard order, or None."""
    if 3 <= code <= 97:
        return chr(code + 29)
    if 98 <= code <= 223:
        return bytes([code + 30]).decode("mac_roman").replace("\xa0", " ")
    return None


def glyph_text(codes):
    """The characters of a font's unread codes if they are glyph numbers
    in the standard order: read so, they are running text with spaces
    between the words. Else None."""
    if len(codes) < GLYPH_CHARS or not GLYPH_SPACES[0] <= codes.count(3) / len(codes) <= GLYPH_SPACES[1]:
        return None
    read = [glyph_char(code) for code in codes]
    small = sum(c is not None and (c.islower() or c == " ") for c in read)
    return read if small >= GLYPH_LETTERS * len(codes) else None


def glyph_numbers(chars):
    """{index: character} for the fonts of the page (pdf_doc.PageChars)
    whose unread codes are glyph numbers (glyph_text)."""
    import pypdfium2.raw as raw
    if len(chars.unmapped) < GLYPH_CHARS:
        return {}
    fonts, of_object = {}, {}
    for k in sorted(chars.unmapped):
        obj = chars.object_at(k)
        if not obj:
            continue
        if obj not in of_object:    # one text object has one font
            font = raw.FPDFTextObj_GetFont(raw.FPDFText_GetTextObject(chars.textpage.raw, k))
            of_object[obj] = ctypes.addressof(font.contents) if font else 0
        fonts.setdefault(of_object[obj], []).append(k)
    found = {}
    for ks in fonts.values():
        for k, c in zip(ks, glyph_text([chars.codes[k] for k in ks]) or ()):
            # pdfium has put spaces of its own in the wider gaps
            if c and not (c == " " and 32 in chars.codes[max(0, k - 1):k + 2]):
                found[k] = c
    return found


def page_signs(chars, tables_of):
    """{index in pdfium's list: sign} for the characters of a text page
    (pdf_doc.PageChars) that pdfium could not read and whose glyph name says what they are,
    and for those it read as another character (MISREAD). tables_of()
    gives font_tables of the page; it is called only when the page has
    an unreadable character of a SIGNS font."""
    import pypdfium2.raw as raw
    signs, tables, fonts = glyph_numbers(chars), None, {}
    unmapped = chars.unmapped
    for k in [k for k, code in enumerate(chars.codes) if code in _MISREAD_CODES or k in unmapped]:
        if k in signs:
            continue
        code, unread = chars.codes[k], k in unmapped
        obj = chars.object_at(k)
        if obj not in fonts:    # one text object has one font
            fonts[obj] = _font_name(chars.textpage, k, raw)
        font = fonts[obj]
        if unread and font in SIGNS:
            if tables is None:
                tables = tables_of()
            names = {table.get(code) for table in tables.get(font, [])}
            sign = SIGNS[font].get(names.pop()) if len(names) == 1 else None
        else:
            sign = MISREAD.get(font, {}).get(chr(code))
        if sign:
            signs[k] = sign
    return signs
