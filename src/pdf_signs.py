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
leave the character as it was; then its shape may tell (pdf_shapes), and
if not, pdf_quality counts it as a lost sign.

These and other fonts of signs also give some of them as other
characters: "=" is named onequarter and the prime zero, so pdfium reads
"P = 0.02" as "P \u00bc 0.02" and "the 5\u2032 end" as "the 50 end"; the dash
of "0.8\u20131.2" is an "e" in one font, and "=" is U+FFFD, "unknown", in
another. MISREAD has these, for the characters of these fonts only (the
thorn of an Icelandic name is in the font of the text).

Greek letters can have the same fault: a font of Greek letters says that
they are the Latin letters at their places, so "5 \u03bcm" is read as "5 mm"
and "\u03c7\u00b2" as "c\u00b2". GREEK has the letters of such fonts, checked against the XML
of the same papers. The fonts do not agree ("c" is a chi in most and a
gamma in some), so a letter not in the table of its font stays as it is. In a font not in GREEK, an "m" that goes down below the
line as a mu does (MU_BELOW) is one.
"""
import ctypes
import re

# Names of bold fonts: "Helvetica-Bold", "MyriadPro-Semibold", "AdvTT12ab.B", "AdvTT12ab.BI"
BOLD = re.compile(r"bold|black|heavy|semib|demi|[.-]BI?$|-Bd", re.I)

# Font name without its subset prefix -> glyph name -> sign. C0, C1 ... are
# the positions of TeX's symbol font (cmsy).
_NAMES = {
    "C0": "\u2212", "C1": "\u00b7", "C2": "\u00d7", "C3": "*", "C4": "\u00f7",
    "C6": "\u00b1", "C7": "\u2213", "C14": "\u00b0", "C15": "\u2022", "C17": "\u2261",
    "C20": "\u2264", "C21": "\u2265", "C24": "~", "C25": "\u2248",
    "C28": "\u226a", "C29": "\u226b", "C33": "\u2192", "C138": "]"}
SIGNS = {"AdvP4C4E74": _NAMES, "AdvMacMthSyN": _NAMES}
# Font name -> character pdfium gives -> the sign printed. In the fonts of
# _BOTH and _SETS it is the place of the sign in TeX's symbol font (zero is
# place 48, the prime), in those of _PI its place in the font Mathematical
# Pi One; the others have an order of their own. Each font was compared
# with the XML of the same papers.
_BOTH = {"\u00bc": "=", "\u00fe": "+", "\u00f0": "(", "\u00de": ")", "\u00bd": "[",
         "0": "\u2032", "!": "\u2192", "j": "|", "p": "\u221a", "y": "\u2020"}
_SETS = {"2": "\u2208", "f": "{", "g": "}", "h": "\u27e8", "i": "\u27e9", '"': "\u2191", "#": "\u2193"}
_PI = {"1": "+", "2": "\u2212", "3": "\u00d7", "5": "=", "6": "\u00b1", ",": "<", ".": ">",
       "#": "\u2264", "$": "\u2265"}
MISREAD = {
    "AdvP4C4E74": dict(_BOTH, **{
        "4": "\u25b3", "k": "\u2016", "x": "\u00a7", "z": "\u2021", "{": "\u00b6",
        "\u00c6": "\u00b1"}),
    "AdvP4C4E3A": {"\u00a1": "\u2212"},
    "AdvMacMthSyN": dict(_BOTH, **_SETS),
    "TeX_CM_Maths_Symbols": dict(_BOTH, **_SETS, **{"\x00": "\u2212"}),
    "TeX_CM_Bold_Maths_Symbols": dict(_BOTH, **_SETS, **{"\u00a1": "\u2212"}),
    "MT2SYS": {"!": "\u2192"},
    "MinionMathSymbols": {"\ufffd": "="},
    "MathematicalPi-One": _PI, "Universal-GreekwithMathPi": _PI, "AdvP586B": _PI, "AdvPS586B": _PI,
    "AdvP7DED": _PI, "AdvPS7DED": _PI, "AdvPS7DA6": _PI, "AdvPS3D56D5": _PI, "AdvP80675": _PI,
    "AdvOT8817665d": _PI, "MathematicalPi-Four": {"3": "\u00d7"},
    # "0.8e1.2" is a range, "(n [ 21)" and "(n U 200)" are sizes of groups
    "AdvPS44A44B": {"e": "\u2013", "d": "\u2014", "$": "\u00b7", "D": "+"},
    "AdvPS3FDD77": {"Z": "=", "[": "=", ".": "\u2026", "w": "\u223c"},
    "AdvP7CA8": {"U": "=", "R": "+"},
    "AdvPSMP4": {"\\": "<", "[": ">"}, "AdvEls-ent4": {"o": "<"}, "AdvPS4731B1": {"R": "\u2265"},
    "AdvP4C9543": {"\u00bb": "\u223c", "\u00a7": "\u00b1"}, "AdvPS40C6FB": {"/": "\u2192"},
    "AdvEls-ent2": {"w": "\u2020", "y": "\u00a7"}, "AdvEls-ent3": {"=": "\u2021"},
    "AdvPSMPi6": {"d": "\u2022"}, "AdvPSSym": {"\u00aa": "\u00a9"}, "AdvUNVNC": {"U": "\u2713"},
}
# Font name -> letter pdfium gives -> the Greek letter printed. Most fonts
# have the places of Adobe's Symbol font, some an alphabet of their own.
_SYMBOL = {"a": "\u03b1", "b": "\u03b2", "c": "\u03c7", "d": "\u03b4", "e": "\u03b5", "g": "\u03b3", "h": "\u03b7",
           "k": "\u03ba", "l": "\u03bb", "m": "\u03bc", "p": "\u03c0", "q": "\u03b8", "r": "\u03c1", "D": "\u0394"}
_ALPHABET = {"a": "\u03b1", "b": "\u03b2", "c": "\u03b3", "d": "\u03b4", "e": "\u03b5", "l": "\u03bc", "r": "\u03c3", "v": "\u03c7",
             "D": "\u0394"}
GREEK = {
    "SymbolMT": _SYMBOL, "AdvOT3f84ef53": _SYMBOL, "AdvOT94be8fa4.B": _SYMBOL,
    "AdvOT2f02755f.I": _SYMBOL, "AdvP3F4C13": _SYMBOL, "AdvPS3F4C13": dict(_SYMBOL, U="\u03a9"),
    "AdvP4721B4": _SYMBOL, "AdvPS4721B4": dict(_SYMBOL, s="\u03c3", z="\u03b6"),
    "AdvP7DA6": {"a": "\u03b1", "m": "\u03bc", "x": "\u03c7", "D": "\u0394"},
    "AdvPS7DA6": {"a": "\u03b1", "m": "\u03bc", "x": "\u03c7", "D": "\u0394"},
    "AdvPi1": {"e": "\u03b5", "m": "\u03bc", "w": "\u03c7"}, "AdvMathPi1": {"a": "\u03b1", "h": "\u03b7"},
    "AdvP4A5FDB": {"a": "\u03b1", "b": "\u03b2"}, "AdvP10145F": {"x": "\u03c7"}, "AdvPS7DED": {"D": "\u0394"},
    "AdvPS4BD310": {"b": "\u03b2", "c": "\u03c7"}, "AdvPS3D56D5": {"k": "\u03ba"}, "PI_chars_1": {"m": "\u03bc"},
    "AdvPSMP10": _ALPHABET, "AdvPSMP13": _ALPHABET, "MathPackTen": _ALPHABET, "MathPackThirteen": _ALPHABET,
    "MinionGreek-Italic": {"c": "\u03b3"},
}
MU_BELOW = 0.2      # share of an "m" below the line: a mu has 0.29 or more, an m 0.1 at most
SUBSET = re.compile(r"^[A-Z]{6}\+")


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


def page_fonts(chars):
    """{address of a text object (PageChars.objects): (address of its
    font, name of the font without a subset prefix)} of a page
    (pdf_doc.PageChars). A page has far fewer text objects than characters."""
    import pypdfium2.raw as raw
    fonts, names = {}, {}
    for obj in _text_objects(chars.textpage.page, raw):
        font = raw.FPDFTextObj_GetFont(obj)
        if font:
            address = ctypes.addressof(font.contents)
            if address not in names:
                names[address] = _base_name(font, raw)
            fonts[ctypes.addressof(obj.contents)] = address, names[address]
    return fonts


def _below(textpage, k, raw):
    """The share of character k's height that is below the line it stands
    on; None if it is turned or has no height."""
    left, right, bottom, top, x, y = (ctypes.c_double() for _ in range(6))
    if abs(raw.FPDFText_GetCharAngle(textpage.raw, k)) > 0.01 or not (
            raw.FPDFText_GetCharBox(textpage.raw, k, left, right, bottom, top)
            and raw.FPDFText_GetCharOrigin(textpage.raw, k, x, y)) or top.value <= bottom.value:
        return None
    return (y.value - bottom.value) / (top.value - bottom.value)


def greek_letters(chars, fonts):
    """{index: Greek letter} for the letters of a page that its fonts
    (page_fonts) give as Latin ones (GREEK, MU_BELOW)."""
    import pypdfium2.raw as raw
    tables = {font: GREEK.get(name) for font, name in fonts.values()}
    unknown = {font for font, table in tables.items() if table is None}
    for k in [k for k, code in enumerate(chars.codes) if code == 109]:      # an "m"
        if not unknown:
            break
        font, _ = fonts.get(chars.object_at(k), (0, ""))
        if font in unknown:     # the first upright m of the font tells
            below = _below(chars.textpage, k, raw)
            if below is not None:
                tables[font] = {"m": "\u03bc"} if below >= MU_BELOW else {}
                unknown.remove(font)
    found = {}
    if any(tables.values()):
        for k, code in enumerate(chars.codes):
            if 65 <= code <= 122:
                letter = (tables.get(fonts.get(chars.object_at(k), (0, ""))[0]) or {}).get(chr(code))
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
GLYPH_KNOWN = 0.5           # share of codes in the order, in a family that has shown it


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


def unread_fonts(chars, fonts):
    """[(family, [index])] for the unread characters of a page, font by
    font (page_fonts). Family: the first letters of the font's name
    ("Times" of Times-Roman, Times-Bold2)."""
    found = {}
    for k in sorted(chars.unmapped):
        font = fonts.get(chars.object_at(k))
        if font:
            found.setdefault(font, []).append(k)
    return [(re.match(r"[A-Za-z]*", name).group(), ks) for (_, name), ks in found.items()]


def glyph_families(chars):
    """The families of the page's fonts that show the standard order (glyph_text)."""
    if len(chars.unmapped) < GLYPH_CHARS:
        return set()
    return {family for family, ks in unread_fonts(chars, page_fonts(chars))
            if glyph_text([chars.codes[k] for k in ks])}


def glyph_numbers(chars, fonts, families=lambda: ()):
    """{index: character} for the fonts of the page (page_fonts) whose
    unread codes are glyph numbers: they show it themselves (glyph_text),
    or a font of their family does on another page. A table of numbers or
    a list of references never does. families() gives the glyph_families
    of all pages; it is called only when it is needed. "": a space that
    pdfium's list has already."""
    found = {}
    for family, ks in unread_fonts(chars, fonts):
        read = glyph_text([chars.codes[k] for k in ks])
        if read is None and family and family in families():
            read = [glyph_char(chars.codes[k]) for k in ks]
            if sum(c is not None for c in read) < GLYPH_KNOWN * len(read):
                continue
        for k, c in zip(ks, read or ()):
            if c:   # pdfium has put spaces of its own in the wider gaps
                found[k] = "" if c == " " and any(chars.codes[j] == 32 and j not in chars.unmapped
                                                  for j in (k - 1, k + 1) if 0 <= j < len(chars.codes)) else c
    return found


def page_signs(chars, fonts, tables_of, families=lambda: ()):
    """{index in pdfium's list: sign} for the characters of a text page
    (pdf_doc.PageChars) that pdfium could not read and whose glyph name says what they are,
    and for those it read as another character (MISREAD, GREEK). fonts: page_fonts; tables_of()
    gives font_tables of the page; it is called only when the page has
    an unreadable character of a SIGNS font. families(): see glyph_numbers."""
    unmapped = chars.unmapped
    signs = {**greek_letters(chars, fonts), **glyph_numbers(chars, fonts, families)}
    names = {name for _, name in fonts.values()}
    if names.isdisjoint(SIGNS) and names.isdisjoint(MISREAD):
        return signs
    codes = {ord(c) for name in names for c in MISREAD.get(name, ())}
    tables = None
    for k in [k for k, code in enumerate(chars.codes) if code in codes or k in unmapped]:
        if k in signs:
            continue
        code, unread = chars.codes[k], k in unmapped
        _, font = fonts.get(chars.object_at(k), (0, ""))
        if unread and font in SIGNS:
            if tables is None:
                tables = tables_of()
            glyphs = {table.get(code) for table in tables.get(font, [])}
            sign = SIGNS[font].get(glyphs.pop()) if len(glyphs) == 1 else None
        else:
            sign = MISREAD.get(font, {}).get(chr(code))
        if sign:
            signs[k] = sign
    return signs
