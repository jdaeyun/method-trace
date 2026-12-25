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

Greek letters can have the same fault: a font of Greek letters says that
they are the Latin letters at their places, so "5 \u03bcm" is read as "5 mm"
and "\u03c7\u00b2" as "c\u00b2". GREEK has the letters of such fonts, checked against the XML
of the same papers. The fonts do not agree ("c" is a chi in most and a
gamma in some), so a letter not in the table of its font stays as it is. In a font not in GREEK, an "m" that goes down below the
line as a mu does (MU_BELOW) is one.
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
# Font name -> letter pdfium gives -> the Greek letter printed. Most fonts
# have the places of Adobe's Symbol font, some an alphabet of their own.
_SYMBOL = {"a": "\u03b1", "b": "\u03b2", "c": "\u03c7", "d": "\u03b4", "e": "\u03b5", "g": "\u03b3", "h": "\u03b7",
           "k": "\u03ba", "l": "\u03bb", "m": "\u03bc", "p": "\u03c0", "q": "\u03b8", "r": "\u03c1", "D": "\u0394"}
_ALPHABET = {"a": "\u03b1", "c": "\u03b3", "d": "\u03b4", "e": "\u03b5", "l": "\u03bc", "r": "\u03c3", "v": "\u03c7", "D": "\u0394"}
GREEK = {
    "SymbolMT": _SYMBOL, "AdvOT3f84ef53": _SYMBOL, "AdvOT94be8fa4.B": _SYMBOL,
    "AdvOT2f02755f.I": _SYMBOL, "AdvP3F4C13": _SYMBOL, "AdvPS3F4C13": dict(_SYMBOL, U="\u03a9"),
    "AdvP4721B4": _SYMBOL, "AdvPS4721B4": _SYMBOL,
    "AdvP7DA6": {"a": "\u03b1", "m": "\u03bc", "x": "\u03c7", "D": "\u0394"},
    "AdvPS7DA6": {"a": "\u03b1", "m": "\u03bc", "x": "\u03c7", "D": "\u0394"},
    "AdvPi1": {"e": "\u03b5", "m": "\u03bc", "w": "\u03c7"}, "AdvMathPi1": {"a": "\u03b1", "h": "\u03b7"},
    "AdvP4A5FDB": {"a": "\u03b1", "b": "\u03b2"}, "AdvP10145F": {"x": "\u03c7"}, "AdvPS7DED": {"D": "\u0394"},
    "AdvPS4BD310": {"c": "\u03c7"}, "AdvPS3D56D5": {"k": "\u03ba"}, "PI_chars_1": {"m": "\u03bc"},
    "AdvPSMP10": _ALPHABET, "AdvPSMP13": _ALPHABET, "MathPackTen": _ALPHABET, "MathPackThirteen": _ALPHABET,
    "MinionGreek-Italic": {"c": "\u03b3"},
}
MU_BELOW = 0.2      # share of an "m" below the line: a mu has 0.29 or more, an m 0.1 at most
_MISREAD_CODES = {ord(c) for table in MISREAD.values() for c in table}
SUBSET = re.compile(r"^[A-Z]{6}\+")


def _font_name(textpage, k, raw):
    """The name of character k's font, without a subset prefix."""
    obj = raw.FPDFText_GetTextObject(textpage.raw, k)
    return _base_name(raw.FPDFTextObj_GetFont(obj), raw) if obj else ""


def _base_name(font, raw):
    name = ctypes.create_string_buffer(128)
    raw.FPDFFont_GetBaseFontName(font, name, len(name))
    return SUBSET.sub("", name.value.decode("utf-8", "replace"))


def _text_objects(page, raw):
    """The text objects of a page, with those of the forms on it."""
    todo = [(raw.FPDFPage_CountObjects, raw.FPDFPage_GetObject, page.raw)]
    while todo:
        count, get, holder = todo.pop()
        for k in range(count(holder)):
            obj = get(holder, k)
            kind = raw.FPDFPageObj_GetType(obj)
            if kind == raw.FPDF_PAGEOBJ_TEXT:
                yield obj
            elif kind == raw.FPDF_PAGEOBJ_FORM:
                todo.append((raw.FPDFFormObj_CountObjects, raw.FPDFFormObj_GetObject, obj))


def _below(textpage, k, raw):
    """The share of character k's height that is below the line it stands
    on; None if it is turned or has no height."""
    left, right, bottom, top, x, y = (ctypes.c_double() for _ in range(6))
    if abs(raw.FPDFText_GetCharAngle(textpage.raw, k)) > 0.01 or not (
            raw.FPDFText_GetCharBox(textpage.raw, k, left, right, bottom, top)
            and raw.FPDFText_GetCharOrigin(textpage.raw, k, x, y)) or top.value <= bottom.value:
        return None
    return (y.value - bottom.value) / (top.value - bottom.value)


def greek_letters(chars):
    """{index: Greek letter} for the letters of a page that its fonts give
    as Latin ones (GREEK, MU_BELOW). The fonts are looked up from the
    page's text objects, which are far fewer than its characters."""
    import pypdfium2.raw as raw
    font_of, tables = {}, {}    # text object -> font; font -> its table
    for obj in _text_objects(chars.textpage.page, raw):
        font = raw.FPDFTextObj_GetFont(obj)
        if font:
            address = font_of[ctypes.addressof(obj.contents)] = ctypes.addressof(font.contents)
            if address not in tables:
                tables[address] = GREEK.get(_base_name(font, raw))
    for k, code in enumerate(chars.codes):
        if code == ord("m"):
            font = font_of.get(chars.object_at(k))
            if font and tables[font] is None:     # the first upright m of the font tells
                below = _below(chars.textpage, k, raw)
                if below is not None:
                    tables[font] = {"m": "\u03bc"} if below >= MU_BELOW else {}
    found = {}
    if any(tables.values()):
        for k, code in enumerate(chars.codes):
            if 65 <= code <= 122:
                letter = (tables.get(font_of.get(chars.object_at(k))) or {}).get(chr(code))
                if letter:
                    found[k] = letter
    return found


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
    and for those it read as another character (MISREAD, GREEK). tables_of()
    gives font_tables of the page; it is called only when the page has
    an unreadable character of a SIGNS font."""
    import pypdfium2.raw as raw
    signs, tables, fonts = {**greek_letters(chars), **glyph_numbers(chars)}, None, {}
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
