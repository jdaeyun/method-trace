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

Letters joined in one glyph (fi, ff, ffi, Th) can lose all but the first:
some programs that make PDFs smaller give "f" as the Unicode value of
"fi" ("signifcant", "confict of interest", "Tese"), and some fonts give
none ("e\x00ect"). The names of the glyphs (f_i, f_f, T_h) and their widths
are still in the PDF (joined_tables), and give the letters back
(joined_letters).
"""
import ctypes
import re

if __package__:
    from .pdf_doc import ALL_FORMS
else:
    from pdf_doc import ALL_FORMS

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
    "CMSY10": {"0": "\u2032"}, "CMBSY10": {"0": "\u2032"},      # TeX's symbol font itself, and bold: no digits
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
    "AdvP7DED": _PI, "AdvPS7DED": _PI, "AdvP7DA6": _PI, "AdvPS7DA6": _PI, "AdvPS3D56D5": _PI, "AdvP80675": _PI,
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


def page_fonts(chars):
    """{address of a text object (PageChars.objects): (address of its
    font, name of the font without a subset prefix)} of a page
    (pdf_doc.PageChars)."""
    import pypdfium2.raw as raw
    fonts, names = {}, {}
    for obj in chars.texts:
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


def font_resources(page):
    """The fonts of a pypdf page, with those of its forms (pages within the
    page), down to ALL_FORMS levels, each form once."""
    out, seen, left = [], set(), [(page, 1)]
    while left:
        holder, level = left.pop(0)
        resources = _value(holder.get("/Resources")) or {}
        out += map(_value, (_value(resources.get("/Font")) or {}).values())
        for form in map(_value, (_value(resources.get("/XObject")) or {}).values()) if level < ALL_FORMS else ():
            if form.get("/Subtype") == "/Form" and id(form) not in seen:
                seen.add(id(form))
                left.append((form, level + 1))
    return out


def font_tables(page):
    """{font name: [{code: glyph name}, ...]} of the SIGNS fonts of a
    pypdf page: a list, since two subsets of a font may be on one page."""
    tables = {}
    for font in font_resources(page):
        name = SUBSET.sub("", str(font.get("/BaseFont", "")).lstrip("/"))
        if name in SIGNS:
            tables.setdefault(name, []).append(code_names(_value(font.get("/Encoding"))))
    return tables


# Glyph names of joined letters: "f_i", "T_h", "f_f.alt", and the old names
JOINED = re.compile(r"[A-Za-z](_[A-Za-z])+|ff|fi|fl|ffi|ffl")
JOINED_F = 20       # letters f of a page that show whether ff, fi and fl are ever read on it
JOINED_SHARE = 0.05     # of the f: a page of English has 25%
JOINED_WIDTH = 0.0015   # letter sizes: a box this close to a glyph's width has it


def lost_joined(text):
    """Whether a page's text has many f but hardly ever ff, fi or fl."""
    n = text.count("f")
    return n >= JOINED_F and sum(text.count(x) for x in (
        "ff", "fi", "fl", "\ufb00", "\ufb01", "\ufb02", "\ufb03", "\ufb04")) < JOINED_SHARE * n


def given_chars(table):
    """{code: character} of a font's /ToUnicode table. A code that stands
    for several characters (a joined "ffi") is left out."""
    given = {}
    data = table.get_data().decode("latin-1") if table is not None else ""
    # (spaces may stand anywhere between the digits: "<00 41>")
    data = re.sub(r"<[0-9A-Fa-f\s]*>", lambda m: re.sub(r"\s+", "", m[0]), data)
    for kind, block in re.findall(r"beginbf(char|range)(.*?)endbf", data, re.S):
        if kind == "char":
            found = [(code, code, char) for code, char in
                     re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f\s]*)>", block)]
        else:
            found = []
            for first, last, char, each in re.findall(
                    r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(?:<([0-9A-Fa-f\s]*)>|\[([^\]]*)\])", block):
                # the first character of the range, or a list with that of each code
                found += ([(first, last, char)] if char else
                          [(f"{int(first, 16) + k:x}",) * 2 + (one,)
                           for k, one in enumerate(re.findall(r"<([0-9A-Fa-f\s]*)>", each))])
        for first, last, char in found:
            if len(char) != 4:
                continue
            first, last = int(first, 16), int(last, 16)
            given.update((code, chr(int(char, 16) + code - first)) for code in range(first, min(last, first + 255) + 1))
    return given


def joined_tables(page):
    """{font name: [(code, letters, character given, width)]} of a pypdf
    page, for the fonts that have a glyph of joined letters (JOINED) whose
    character is only its first letter, or that has none: these glyphs and
    those of the single letters given for them. width: in letter sizes."""
    tables = {}
    for font in font_resources(page):
        names = code_names(_value(font.get("/Encoding")))
        names = {code: name.split(".")[0] for code, name in names.items()}
        joined = {code: name.replace("_", "") for code, name in names.items() if JOINED.fullmatch(name)}
        if not joined:
            continue
        given = given_chars(_value(font.get("/ToUnicode")))
        widths, first = _value(font.get("/Widths")) or [], int(_value(font.get("/FirstChar")) or 0)
        letters = {given.get(code) for code, text in joined.items() if given.get(code) == text[0]}
        found = [(code, text, given.get(code), float(_value(widths[code - first])) / 1000)
                 for code, text in {**names, **joined}.items()
                 if (code in joined and given.get(code) in (None, text[0]) or given.get(code) == text in letters)
                 and 0 <= code - first < len(widths)]
        if found:
            tables.setdefault(SUBSET.sub("", str(font.get("/BaseFont", "")).lstrip("/")), []).extend(found)
    return tables


def _right_edge(textpage, k, raw):
    """The right edge of character k's box from its place on the line, in
    letter sizes: the width of its glyph, or more when the letter hangs over
    it (an f); for text turned by a right angle, the edge it runs to."""
    x, y, box, matrix = ctypes.c_double(), ctypes.c_double(), raw.FS_RECTF(), raw.FS_MATRIX()
    if not (raw.FPDFText_GetCharOrigin(textpage.raw, k, x, y) and raw.FPDFText_GetLooseCharBox(textpage.raw, k, box)
            and raw.FPDFText_GetMatrix(textpage.raw, k, matrix)):
        return None
    size = raw.FPDFText_GetFontSize(textpage.raw, k)
    if matrix.a > 0 and abs(matrix.b) < 0.001 * matrix.a:
        size, edge = size * matrix.a, box.right - x.value
    elif abs(matrix.a) < 0.001 * abs(matrix.b):
        size, edge = size * abs(matrix.b), box.top - y.value if matrix.b > 0 else y.value - box.bottom
    else:
        return None
    return edge / size if size > 0 else None


def joined_letters(chars, fonts, tables):
    """{index: letters} for the characters of a page (pdf_doc.PageChars) that
    are glyphs of joined letters (tables: joined_tables of the page). One
    without a Unicode value is told by its code. One given as its first
    letter is told by its width: that of a glyph ending in "i" or "l" is the
    right edge of its box; an "f" at the end hangs over, so the widest of
    those glyphs that is not wider than the box is meant."""
    import pypdfium2.raw as raw
    firsts = {ord(given) for table in tables.values() for _, text, given, _ in table if given and len(text) > 1}
    found = {}
    for k, code in enumerate(chars.codes):
        unread = k in chars.unmapped or code == 0
        if code not in firsts and not unread:
            continue
        table = tables.get(fonts.get(chars.object_at(k), (0, ""))[1])
        if not table:
            continue
        if unread:
            texts = {text for c, text, given, _ in table if c == code and given is None}
            if len(texts) == 1:
                found[k] = texts.pop()
            continue
        glyphs = {(width, text) for _, text, given, width in table if given == chr(code)}
        edge = _right_edge(chars.textpage, k, raw)
        if edge is None or not glyphs:
            continue
        near = min(abs(width - edge) for width, _ in glyphs)
        texts = {text for width, text in glyphs if abs(width - edge) == near <= JOINED_WIDTH}
        if not texts:
            narrower = [(width, text) for width, text in glyphs if width < edge and text[-1] == "f"]
            texts = {max(narrower)[1]} if narrower else set()
        if len(texts) == 1 and len(max(texts)) > 1:
            found[k] = texts.pop()
    return found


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
