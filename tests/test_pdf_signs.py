"""Signs read from their glyph names (src/pdf_signs.py), with a made-up PDF.
Run: python tests/test_pdf_signs.py"""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from make_pdf import _write  # noqa: E402
from pdf_doc import PdfDoc  # noqa: E402
from pdf_quality import text_quality  # noqa: E402
from pdf_lines import char_size  # noqa: E402
from pdf_signs import code_names, given_chars  # noqa: E402

# a font made for this test (CFF, as hex): a box for each of the names C0,
# C6, C20, C21, C97, C98 and C99 (pdfium skips characters without ink)
BOXES = (
    "010004010001010106426f7865730001010110bd8bf8baf88805cd0f8bf74612d111000701010305080b0e1114"
    "43304336433230433231433937433938433939000001018706000801010d1925313d495561f8ecbd16f888f888"
    "fc88060ef8ecbd16f888f888fc88060ef8ecbd16f888f888fc88060ef8ecbd16f888f888fc88060ef8ecbd16f8"
    "88f888fc88060ef8ecbd16f888f888fc88060ef8ecbd16f888f888fc88060ef8ecbd16f888f888fc88060e")
# the same font with the names m, n, o, p, q, r and s; in LOW the box of the m
# (after that of the missing glyph) goes down from the line, not up
LETTERS = BOXES.replace("01018706", "01004e06")
LOW = LETTERS.replace("f8ecbd16f888f888fc88060e" * 2, "f8ecbd16f888f888fc88060ef8ecbd16f888fc88fc88060e", 1)
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def sign_pdf(path, lines, fonts, program=BOXES, first="", form=False, later=()):
    """A PDF of one page, or of two (later: the lines of the second). lines: lists of (font, text); the font "F1" is
    Helvetica, the others are fonts: {name: (BaseFont, Differences)}.
    first: page content before the lines; form: all of it in a form."""
    def content(lines):
        body = []
        for n, line in enumerate(lines):
            body.append(f"BT 72 {770 - 20 * n} Td")
            body += [f"/{font} 10 Tf <{text.encode('latin-1').hex()}> Tj" for font, text in line]
            body.append("ET")
        return "\n".join(body)

    stream = first + "\n" + content(lines)
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None,
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
               f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream"]
    refs = "/F1 3 0 R"
    widths = " ".join(["600"] * 256)
    objects.append(f"<< /Subtype /Type1C /Filter /ASCIIHexDecode "
                   f"/Length {len(program) + 1} >>\nstream\n{program}>\nendstream")
    for name, (base, differences) in fonts.items():
        objects.append(f"<< /Type /FontDescriptor /FontName /{base} /Flags 4 /ItalicAngle 0 "
                       "/Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 "
                       "/FontBBox [0 -200 1000 800] /FontFile3 5 0 R >>")
        objects.append(f"<< /Type /Font /Subtype /Type1 /BaseFont /{base} /FirstChar 0 "
                       f"/LastChar 255 /Widths [{widths}] /FontDescriptor {len(objects)} 0 R "
                       f"/Encoding << /Type /Encoding /Differences [{differences}] >> >>")
        refs += f" /{name} {len(objects)} 0 R"
    if form:
        objects[3] = (f"<< /Type /XObject /Subtype /Form /BBox [0 0 612 842] /Resources << /Font << {refs} >> >> "
                      f"/Length {len(stream)} >>\nstream\n{stream}\nendstream")
        objects.append("<< /Length 6 >>\nstream\n/X1 Do\nendstream")
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
                       f"/Resources << /XObject << /X1 4 0 R >> >> /Contents {len(objects)} 0 R >>")
        _write(path, objects, [f"{len(objects)} 0 R"])
        return
    page = ("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
            f"/Resources << /Font << {refs} >> >> /Contents %d 0 R >>")
    objects.append(page % 4)
    pages = [f"{len(objects)} 0 R"]
    if later:
        stream = content(later)
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        objects.append(page % len(objects))
        pages.append(f"{len(objects)} 0 R")
    _write(path, objects, pages)


def read(path, page=0):
    with PdfDoc(path) as doc:
        return [line.text for line in doc.lines(page)]


check("Differences: a code counts up over the names after it",
      code_names({"/Differences": [1, "/C0", 3, "/C6", "/C15"]}) == {1: "C0", 3: "C6", 4: "C15"}
      and code_names("/WinAnsiEncoding") == {} and code_names(None) == {})

SYMBOL = "ABCDEF+AdvP4C4E74"
with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "signs.pdf"
    lines = [[("F1", "Mean "), ("F2", "\x01"), ("F1", "0.67 and 2.1 "), ("F2", "\x03"),
              ("F1", " 0.4 here")],
             [("F2", "\x02"), ("F1", "5 kg at the start")],
             [("F1", "at the end 7"), ("F2", "\x03")]]
    sign_pdf(pdf, lines, {"F2": (SYMBOL, "1 /C0 /C21 /C6")})
    want = ["Mean \u22120.67 and 2.1 \u00b1 0.4 here", "\u22655 kg at the start", "at the end 7\u00b1"]
    check("signs come from the glyph names, also codes 2 and 3 that pdfium leaves out",
          read(pdf) == want, read(pdf))
    q = text_quality(pdf)
    check("a sign that was read is not a lost sign, an odd or an unmapped character",
          (q["lost_signs"], q["odd_chars"], q["unmapped_chars"]) == (0, 0, 0), q)

    # the same font in a form (a page within the page), once in another form
    sign_pdf(pdf, lines, {"F2": (SYMBOL, "1 /C0 /C21 /C6")}, form=True)
    check("signs of a font that only a form of the page names", read(pdf) == want, read(pdf))
    sign_pdf(pdf, lines, {"F2": (SYMBOL, "1 /C6 /C20 /C0")})
    check("the same codes with other names are other signs",
          read(pdf)[0] == "Mean \u00b10.67 and 2.1 \u2212 0.4 here", read(pdf))

    sign_pdf(pdf, lines, {"F2": ("ABCDEF+OtherFont", "1 /C0 /C21 /C6")})
    check("another font's names are not used, and its signs stay lost",
          "\u2212" not in "".join(read(pdf)) and text_quality(pdf)["lost_signs"] == 3,
          (read(pdf), text_quality(pdf)["lost_signs"]))

    sign_pdf(pdf, lines, {"F2": (SYMBOL, "1 /C99 /C98 /C97")})
    check("a name without a known sign is not guessed", text_quality(pdf)["lost_signs"] == 3)

    sign_pdf(pdf, lines, {"F2": (SYMBOL, "1 /C0 /C21 /C6"),
                          "F3": ("GHIJKL+AdvP4C4E74", "1 /C6 /C21 /C6")})
    check("two fonts of one name that disagree on a code: only the codes they share",
          "\u2212" not in read(pdf)[0] and read(pdf)[1:] == want[1:], read(pdf))

    # other characters stand for signs in these fonts; Helvetica's own stay
    misread = [[("F1", "P "), ("F2", "\xbc"), ("F1", " 0.02 at the 5"), ("F2", "0"),
                ("F1", " end of 50 \xfe")],
               [("F1", "CD3"), ("F2", "\xfe"), ("F1", " cells "), ("F2", "\xf0"), ("F1", "n"),
                ("F2", "\xde")]]
    unicode_names = "48 /zero 188 /onequarter 222 /Thorn 240 /eth 254 /thorn"
    sign_pdf(pdf, misread, {"F2": (SYMBOL, unicode_names)})
    check("signs named as other characters are read as printed, in these fonts only",
          read(pdf) == ["P = 0.02 at the 5\u2032 end of 50 \u00fe", "CD3+ cells (n)"], read(pdf))
    sign_pdf(pdf, misread, {"F2": ("ABCDEF+OtherFont", unicode_names)})
    # fonts of signs with an order of their own, or that of Mathematical Pi One
    def in_font(base, *parts, names="35 /numbersign 49 /one 50 /two 91 /bracketleft 101 /e 188 /uniFFFD"):
        sign_pdf(pdf, [list(parts)], {"F2": ("ABCDEF+" + base, names)})
        return read(pdf)

    size = [("F1", "one group [n "), ("F2", "\xbc"), ("F1", " 45]")]
    got = in_font("MinionMathSymbols", *size)
    check("a sign the font gives as unknown (U+FFFD)", got == ["one group [n = 45]"], got)
    got = in_font("OtherFont", *size)
    check("... stays unknown in another font", got == ["one group [n \ufffd 45]"], got)
    got = in_font("AdvPS44A44B", ("F1", "ten were 0.8"), ("F2", "e"), ("F1", "1.2 here"))
    check("a dash that its font gives as an e", got == ["ten were 0.8\u20131.2 here"], got)
    got = in_font("AdvPS3FDD77", ("F1", "[n "), ("F2", "["), ("F1", " 45]"))
    check("an equals sign that its font gives as a bracket", got == ["[n = 45]"], got)
    got = in_font("AdvP586B", ("F1", "12 is "), ("F2", "2"), ("F1", "5, "), ("F2", "1"), ("F1", "3 or "), ("F2", "#"), ("F1", " 9"))
    check("signs at the places of Mathematical Pi One", got == ["12 is \u22125, +3 or \u2264 9"], got)
    got = in_font("AdvP7DA6", ("F1", "12 is "), ("F2", "2"), ("F1", "5, not 2"))
    check("... in each font of this kind, and a 2 of the text stays", got == ["12 is \u22125, not 2"], got)
    got = [in_font(base, ("F1", "60"), ("F2", "0"), ("F1", " and 10"), names="48 /zero") for base in ("CMSY10", "CMBSY10", "CMR10")]
    check("a zero of TeX's symbol font is a prime, one of its text font is not", got == [["60\u2032 and 10"]] * 2 + [["600 and 10"]], got)
    got = in_font("AdvMacMthSyN", ("F1", "K "), ("F2", "["), ("F1", "Na"), ("F2", "\x02"), ("F1", " up"), names="2 /C138 91 /onehalf")
    check("a closing bracket by its glyph name", got == ["K [Na] up"], got)
    # Greek letters that their font gives as Latin ones; Helvetica's own stay
    greek = [[("F1", "5 m and 5 "), ("F2", "m"), ("F1", "m, "), ("F2", "c"), ("F1", "2 = 3, a "),
              ("F2", "a"), ("F1", " of "), ("F2", "z")]]
    names = "97 /a 99 /c 109 /m 122 /z"

    def as_font(base, program=LETTERS, **more):
        sign_pdf(pdf, greek, {"F2": ("ABCDEF+" + base, names)}, program, **more)
        return read(pdf)

    check("Greek letters given as Latin ones, by the table of the font; one not in it stays",
          as_font("AdvPS3F4C13") == ["5 m and 5 \u03bcm, \u03c72 = 3, a \u03b1 of z"], as_font("AdvPS3F4C13"))
    check("... in another font c is a gamma and m is not known",
          as_font("AdvPSMP13") == ["5 m and 5 mm, \u03b32 = 3, a \u03b1 of z"], as_font("AdvPSMP13"))
    check("a font not in the table: an m below the line is a mu, one on the line an m",
          [as_font("NewFont", LOW), as_font("NewFont")]
          == [["5 m and 5 \u03bcm, c2 = 3, a a of z"], ["5 m and 5 mm, c2 = 3, a a of z"]],
          [as_font("NewFont", LOW), as_font("NewFont")])
    turned = "BT /F2 10 Tf 0 1 -1 0 40 300 Tm <6d> Tj ET"
    check("... an m that is turned does not tell",
          "5 m and 5 \u03bcm, c2 = 3, a a of z" in as_font("NewFont", LOW, first=turned),
          as_font("NewFont", LOW, first=turned))
    check("... also in a form on the page",
          as_font("NewFont", LOW, form=True) == ["5 m and 5 \u03bcm, c2 = 3, a a of z"],
          as_font("NewFont", LOW, form=True))
    sign_pdf(pdf, misread, {"F2": ("ABCDEF+OtherFont", unicode_names)})
    check("the same characters of another font stay",
          "\u2032" not in "".join(read(pdf)) and "=" not in "".join(read(pdf)), read(pdf))

from pdf_signs import glyph_text, page_fonts  # noqa: E402
_words = "the people of the town were asked twice, and 60% of them came"
_codes = [ord(c) - 29 for c in _words]
check("glyph numbers in the standard order are read as letters",
      "".join(glyph_text(_codes) or []) == _words, glyph_text(_codes))
check("... with the signs of the upper half", glyph_text(_codes + [3, 149, 3])[-2:] == ["\u2265", " "])
check("codes without spaces among them, or few of them, are left",
      glyph_text([c for c in _codes if c != 3]) is None and glyph_text(_codes[:30]) is None)

# A font whose codes are glyph numbers in the standard order, without
# Unicode values: the names (g3, g4 ...) say nothing to pdfium
NUMBERS = " ".join(f"{k} /g{k}" for k in range(3, 256))


def numbered(text):
    """The text as such a font has it: each letter's glyph number."""
    return "".join(chr(ord(c) - 29) for c in text)


with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "glyphs.pdf"
    running = [[("F2", numbered(_words))]]
    table = [[("F1", "Age "), ("F3", numbered("61.5")), ("F1", " and "), ("F3", numbered("(48-72)"))]]
    want = ["Age 61.5 and (48-72)"]

    def second(regular, bold, numbers=table):
        """The second page: numbers in the font bold, after a page of
        running text in the font regular."""
        sign_pdf(pdf, running, {"F2": (regular, NUMBERS), "F3": (bold, NUMBERS)}, later=numbers)
        return read(pdf, 1)

    got = second("ABCDEF+Times-Roman", "GHIJKL+Times-Bold2")
    check("glyph numbers: the running text shows the order, a font of its family is read on another page too",
          (read(pdf), got) == ([_words], want), (read(pdf), got))
    q = text_quality(pdf)
    check("... and the page is not counted as unread", (q["unmapped_chars"], q["lost_signs"]) == (0, 0), q)
    got = second("ABCDEF+Times-Roman", "GHIJKL+Arial-Bold")
    check("... a font of another family is not", "61.5" not in got[0] and "48" not in got[0], got)
    got = second("ABCDEF+123", "GHIJKL+456")
    check("... nor one whose name does not start with letters", "61.5" not in got[0], got)
    # three of its seven codes have a letter in the order, four have none
    odd = [[("F1", "Age "), ("F3", numbered("61.") + "\xf0\xf1\xf2\xf3")]]
    got = second("ABCDEF+Times-Roman", "GHIJKL+Times-Bold2", odd)
    check("... nor a font of the family with most codes outside the order", "61." not in got[0], got)
    odd[0][1] = ("F3", numbered("61.5") + "\xf0\xf1\xf2")
    got = second("ABCDEF+Times-Roman", "GHIJKL+Times-Bold2", odd)
    check("... but with few of them", got[0].startswith("Age 61.5"), got)
    sign_pdf(pdf, table, {"F3": ("GHIJKL+Times-Bold2", NUMBERS)})
    check("... and without running text nothing is guessed", "61.5" not in read(pdf)[0], read(pdf))

    from pdf_lines import page_lines  # noqa: E402
    sign_pdf(pdf, [[("F1", "a b c")]], {})
    with PdfDoc(pdf) as doc:
        got = [line.text for line in page_lines(doc.chars(0), signs={2: "", 4: "d"})]
    check("a sign with nothing to put in leaves the text as it is", got == ["a b d"], got)


# what is asked of pdfium in one go is what it says about each character
import ctypes  # noqa: E402

import pdf_doc  # noqa: E402
import pypdfium2.raw as raw  # noqa: E402


def read_chars(path):
    """(boxes, codes, unmapped characters, whether each character has an object, text objects) of the first page."""
    with PdfDoc(path) as doc:
        chars = doc.chars(0)
        return chars.boxes, chars.codes, chars.unmapped, [bool(a) for a in chars.objects], len(chars.texts)


with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "boxes.pdf"
    sign_pdf(pdf, [[("F1", "a b")], [("F1", "Oak")]], {})
    boxes, codes, unmapped, objects, texts = read_chars(pdf)
    with PdfDoc(pdf) as doc:
        page, rect, want = doc.chars(0).textpage.raw, raw.FS_RECTF(), []
        for k in range(len(codes)):
            ok = raw.FPDFText_GetLooseCharBox(page, k, ctypes.byref(rect))
            want.append((rect.left, rect.bottom, rect.right, rect.top) if ok else None)
        objects_want = [bool(raw.FPDFText_GetTextObject(page, k)) for k in range(len(codes))]
        codes_want = [raw.FPDFText_GetUnicode(page, k) for k in range(len(codes))]
    check("the boxes, codes and objects of all characters are those that pdfium gives for each",
          boxes == want and codes == codes_want and objects == objects_want and unmapped == set() and "O" in map(chr, codes), (boxes, want))
    check("a page has a text object for each piece of text", texts == 2, texts)
    from make_pdf import make_layout_pdf  # noqa: E402
    make_layout_pdf(Path(tmp) / "rule.pdf", [[("text", 72, 700, 9, "Oak"), ("rect", 72, 690, 100, 0), ("text", 72, 680, 9, "Elm")]])
    got = read_chars(Path(tmp) / "rule.pdf")[-1]
    check("... and a rule on it is none", got == 2, got)
    pdf_doc.direct.cache_clear()
    pdf_doc.NUMBERS = False
    try:
        got = read_chars(pdf)
    finally:
        pdf_doc.NUMBERS = True
        pdf_doc.direct.cache_clear()
    check("... also through pypdfium2's own functions (Windows with 32 bits)", got == (boxes, codes, unmapped, objects, texts), got)


class Chars:
    """What pdf_signs asks of a page: codes, and which have no Unicode value."""

    def __init__(self, codes, unmapped):
        self.codes, self.unmapped = codes, unmapped

    def object_at(self, k):
        return 1


from pdf_signs import glyph_numbers  # noqa: E402
_equal = Chars([81, 3, 32, 3, 21], {0, 1, 2, 3, 4})
got = glyph_numbers(_equal, {1: (1, "Times-Roman")}, lambda: {"Times"})
check("glyph number 32 is an equals sign, and the spaces beside it stay", got == dict(enumerate("n = 2")), got)
_fonts = {1: (1, "Times-Roman")}
# "a b": pdfium has put a space of its own beside the font's; then "c d" without one
_page = Chars([68, 32, 3, 69, 70, 3, 71], {0, 2, 3, 4, 5, 6})
got = glyph_numbers(_page, _fonts, lambda: {"Times"})
check("a space that pdfium has put there already is read, but not put in twice",
      got == {0: "a", 2: "", 3: "b", 4: "c", 5: " ", 6: "d"}, got)


def _not_asked():
    raise AssertionError("the other pages were read")


_page = Chars(_codes, set(range(len(_codes))))
check("the other pages are read only when a page does not show the order itself",
      "".join(glyph_numbers(_page, _fonts, _not_asked).values()) == _words
      and glyph_numbers(Chars([65, 66], set()), _fonts, _not_asked) == {})


# ---- signs by their shape (src/pdf_shapes.py) ----
from pdf_shapes import Pen, SignShapes, dropped_equals, runs, same_sign, shape  # noqa: E402

# A font made for this test (CFF, as hex) with drawn signs. s1 to s12 have no
# Unicode value: minus, =, +, plus-minus, times, <, >, "at most" with a slanted
# line, "at least", a filled triangle, a hyphen and an em dash. Others are given as
# another character: nine and x are drawn as times, X as "at least", plus as
# plus-minus. greater and endash are what they say; a to i are boxes.
SIGN_FONT = (
    "0100040200010101065369676e7300010101118b86fa7cf90a05e30f8bf9e712f70811000d0101030507090b0d0f111316191c2373317332733373"
    "3473357336733773387339733130733131733132756e694646464400000101870b001a00003900005900000c00001f00006f00019300004208001d"
    "02000100040010002600460070009d00b800d300fe0122012f013b01460173019701c401ee0209021502350241024d025902650271027d02890295"
    "02a1f8ec0ef8ecb3f77a15bdf89c59070ef8ecb3f72a15bdf89c5907fc9cf73415bdf89c59070ef8ecb3f77a15bdf89c5907fbb1bd15f77fbdfb7f"
    "0759fbb115f77fbdfb7f070ef8ecb3f7ca15bdf89c5907fbb1bd15f75cbdfb5c0759fb8e15f75cbdfb5c07fbb1fb0215bdf89c59070ef8ecc7ae15"
    "f761f76bfb61f76baeaef761fb6bf761f76bae68fb61fb6bf761fb6b6868fb61f76bfb61fb6b050ef8ecf8c416fc88f77f8ba9f888f77f8b54fc38"
    "fb57f838fb57050ef8ecb3c215f838f757fc38f7578bc2f888fb7f8b6dfc88fb7f050ef8ecf8c4f71615fc88f77f8ba9f888f77f8b54fc38fb57f8"
    "38fb5705fb4d04fc88f77f8bc2f888fb7f050ef8ecb3f74315f838f757fc38f7578bc2f888fb7f8b6dfc88fb7f05fb0c04bdf89c59070ef8ecdb16"
    "f88807f860fb8e050ef8ecb3f75c15c7f7c04f070efa7cf77a04bdfa7c59070ef8ecc7ae15f761f76bfb61f76baeaef761fb6bf761f76bae68fb61"
    "fb6bf761fb6b6868fb61f76bfb61fb6b050ef8ecb3f74315f838f757fc38f7578bc2f888fb7f8b6dfc88fb7f05fb0c04bdf89c59070ef8ecc7ae15"
    "f761f76bfb61f76baeaef761fb6bf761f76bae68fb61fb6bf761fb6b6868fb61f76bfb61fb6b050ef8ecb3f7ca15bdf89c5907fbb1bd15f75cbdfb"
    "5c0759fb8e15f75cbdfb5c07fbb1fb0215bdf89c59070ef8ecb3c215f838f757fc38f7578bc2f888fb7f8b6dfc88fb7f050ef8ecb3f77a15bdf89c"
    "59070ef8ecb3f77a15bdf89c5907fbb1bd15f77fbdfb7f0759fbb115f77fbdfb7f070ef8ecbd16f888f888fc88070ef8ecbd16f888f888fc88070e"
    "f8ecbd16f888f888fc88070ef8ecbd16f888f888fc88070ef8ecbd16f888f888fc88070ef8ecbd16f888f888fc88070ef8ecbd16f888f888fc8807"
    "0ef8ecbd16f888f888fc88070ef8ecbd16f888f888fc88070e")
SIGN_CODES = "1 " + " ".join(f"/s{k}" for k in range(1, 10)) + (" 14 /s10 /s11 /s12"
    " 43 /plus 57 /nine 62 /greater 88 /X 97 /a /b /c /d /e /f /g /h /i 120 /x 150 /endash")
def read_again(path, turned):
    """What SignShapes finds for character 3 of a page that comes once for
    each value of turned: True where its text is turned and cannot be drawn."""
    with PdfDoc(path) as doc:
        again, found = SignShapes(doc, page_fonts), []
        for lying in turned:
            with mock.patch.object(Pen, "place", (lambda self, k: None) if lying else Pen.place):
                again.sign_of = lambda pen, k, name, unread: "=" if pen.place(k) else None
                found.append(again.on_page(0, page_fonts(doc.chars(0)), {}).get(3))
    return found


with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "shapes.pdf"

    def drawn(*lines, base="ABCDEF+NewSigns", codes=SIGN_CODES, **more):
        """The lines of a page as read; a str is text in Helvetica, a bytes in the font of signs."""
        sign_pdf(pdf, [[("F2", p.decode("latin-1")) if isinstance(p, bytes) else ("F1", p) for p in line] for line in lines],
                 {"F2": (base, codes)}, SIGN_FONT, **more)
        return read(pdf)

    for _code, _want in enumerate("\u2212=+\u00b1\u00d7<>\u2264\u2265", 1):
        got = drawn(["is ", bytes([_code]), " 5 here"])
        check(f"a sign without a Unicode value by its shape: {_want}", got == [f"is {_want} 5 here"], got)
    q = text_quality(pdf)
    check("... it is not counted as lost", (q["lost_signs"], q["unmapped_chars"]) == (0, 0), q)
    got = drawn(["is ", bytes([14]), " 5 here"])
    check("a filled triangle is no sign", got == ["is \x0e 5 here"] and text_quality(pdf)["lost_signs"] == 1, got)
    got = drawn(["well", bytes([15]), "known and so", bytes([16])], ["or not"])
    check("a short line is a hyphen and a long one a dash, no minus", got == ["well-known and so\u2014", "or not"], got)
    got = drawn(["is ", b"9", " 5, ", b"X", " 6, ", b"+", " 7, ", b">", " 8 and 9 X +"])
    check("signs that a font of signs gives as other characters; those of the text stay",
          got == ["is \u00d7 5, \u2265 6, \u00b1 7, > 8 and 9 X +"], got)
    got = drawn(["is ", b"x", " 5"], ["1", bytes([150]), "2"])
    check("a letter x stays, and a dash stays the dash it is", got == ["is x 5", "1\u20132"], got)
    text = ["one ", b"abcdefghi", " two"]
    got = drawn(["is ", b"9", " 5"], ["one ", b"abcdefgh", " two"])
    check("a font with eight letters is one of signs", got[0] == "is \u00d7 5", got)
    got = drawn(["is ", b"9", " 5"], text)
    check("... with nine it is a font of text, and its characters stay", got[0] == "is 9 5", got)
    got = drawn(["is ", b"9", " 5"], later=[[("F2", "abcdefghi")]])
    check("... also when the letters are on another page", got[0] == "is 9 5", got)
    got = drawn(["is ", bytes([1]), " 5"], text)
    check("... but a character without a value is read by its shape there too", got[0] == "is \u2212 5", got)
    got = drawn(["is ", bytes([1]), " 5"], base="ABCDEF+AdvP4C4E74")
    check("a font known by its glyph names is read by its shapes where a name says nothing", got == ["is \u2212 5"], got)
    got = drawn(["is ", b"9", " 5"], base="ABCDEF+MathematicalPi-One"), drawn(["is ", b"+", " 5"], base="ABCDEF+AdvP7CA8")
    check("... also where its table does not have a character", got == (["is \u00d7 5"], ["is \u00b1 5"]), got)
    got = drawn(["is ", b"X", " 5"], base="ABCDEF+AdvP7DA6"), drawn(["is ", b"x", " 5"], base="ABCDEF+AdvP7DA6")
    check("... and the table goes first", got == (["is \u2265 5"], ["is \u03c7 5"]), got)
    got = drawn(["is ", b"9", " 5 ", bytes(range(97, 106))], codes="57 /nine 97 " + " ".join(f"/s{k}" for k in range(1, 10)))
    check("letters that stand for characters without a value make no font of text", got[0].startswith("is \u00d7 5"), got)
    got = drawn(["is 5"], first="BT /F2 10 Tf 0 1 -1 0 40 300 Tm <03> Tj ET")
    check("a turned character is not judged", "+" not in "".join(got) and "is 5" in got, got)
    got = drawn(["is ", b"9", " 5 ", b"9", " 6"])
    for _corner in (b"/MediaBox [9 9 621 851]", b"/CropBox [9 9 600 800] /MediaBox [0 0 612 842]"):
        pdf.write_bytes(pdf.read_bytes().replace(b"/MediaBox [0 0 612 842]", _corner))
        check(f"a page that does not start at 0, 0: {_corner.decode()}", read(pdf) == got == ["is \u00d7 5 \u00d7 6"], (read(pdf), got))
        got = drawn(["is ", b"9", " 5 ", b"9", " 6"])

    def judged(line, votes, signs=()):
        """What SignShapes finds for the characters of line in the font of signs, where their shapes are votes."""
        drawn(["is ", line, " 5"])
        votes = iter(votes)
        with PdfDoc(pdf) as doc:
            shapes = SignShapes(doc, page_fonts)
            shapes.sign_of = lambda pen, k, name, unread: next(votes) if name == "NewSigns" else None
            found = shapes.on_page(0, page_fonts(doc.chars(0)), dict(signs))
            return [found.get(k) for k in range(3, 3 + len(line))]

    got = [judged(bytes([1]) * 3, "=="), judged(bytes([1]) * 3, ["=", None]), judged(bytes([1]) * 3, "=+")]
    check("a character without a value is judged by two of its places, which must agree", got == [["="] * 3, [None] * 3, [None] * 3], got)
    drawn(["is ", bytes([1]), " 5"])
    got = read_again(pdf, (True, False, True, False))
    check("a turned place says nothing about a character: it is read on the pages after it", got == [None, "=", "=", "="], got)
    got = [judged(b"+++", [None, "=", None, "=", "\u00b1"]), judged(b"+++", [None, None])]
    check("one with a value is looked at in each place when one of the two is a sign", got == [[None, "=", "\u00b1"], [None] * 3], got)
    got = [judged(b"9", [], {3: "\u00a7"}), judged(bytes([1]), [], {3: "+"}), judged(bytes([1]), ["\u2264"], {3: "\u03b4"})]
    check("one that a table has read is not drawn, but for a Greek letter in place of a character without a value",
          got == [[None], [None], ["\u2264"]], got)
    got = drawn(["is ", bytes([20]), " 5 ", bytes([20]), " 6 ", bytes([20]), " 7"], codes="20 /uniFFFD")
    check("the character that a font gives for all it has no value for (U+FFFD) is read by its shape", got == ["is + 5 + 6 + 7"], got)
    with PdfDoc(pdf) as doc:
        shapes, votes = SignShapes(doc, page_fonts), iter([None, None, None, None, "+"])
        shapes.sign_of = lambda pen, k, name, unread: next(votes) if name == "NewSigns" else None
        got = list(shapes.on_page(0, page_fonts(doc.chars(0)), {}).values())
    check("... in each place, since it may be another sign there", got == ["+"], got)


def picture(*lines, size=(48, 48)):
    """A picture (width, height, pixels) of lines given as (x, y, x, y) in it, three pixels wide."""
    w, h = size
    pixels = bytearray(w * h)
    for a, b, c, d in lines:
        for i in range(4 * max(w, h) + 1):
            x, y = a + (c - a) * i / (4 * max(w, h)), b + (d - b) * i / (4 * max(w, h))
            for p in range(max(0, round(x) - 1), min(w, round(x) + 2)):
                for q in range(max(0, round(y) - 1), min(h, round(y) + 2)):
                    pixels[q * w + p] = 255
    return w, h, bytes(pixels)


for _what, _lines, _want in (
        ("a plus", [(24, 4, 24, 44), (4, 24, 44, 24)], "+"), ("a T", [(24, 4, 24, 44), (4, 5, 44, 5)], None),
        ("a cross with a long lower arm", [(24, 4, 24, 44), (8, 14, 40, 14)], None),
        ("two bars", [(4, 16, 44, 16), (4, 30, 44, 30)], "="), ("three bars", [(4, 12, 44, 12), (4, 23, 44, 23), (4, 34, 44, 34)], None),
        ("an angle", [(44, 6, 4, 24), (4, 24, 44, 42)], "<"), ("a letter V", [(6, 4, 24, 44), (24, 44, 42, 4)], None),
        ("a letter K", [(5, 4, 5, 44), (42, 4, 6, 24), (6, 24, 42, 44)], None),
        ("crossed lines", [(6, 6, 42, 42), (6, 42, 42, 6)], "\u00d7"), ("a letter N", [(6, 4, 6, 44), (6, 4, 42, 44), (42, 4, 42, 44)], None),
        ("an angle over a bar", [(44, 4, 4, 18), (4, 18, 44, 32), (4, 42, 44, 42)], "\u2264"),
        ("an angle over a slanted line", [(44, 4, 4, 17), (4, 17, 44, 31), (4, 28, 44, 43)], "\u2264"),
        ("the same the other way round", [(4, 4, 44, 17), (44, 17, 4, 31), (44, 28, 4, 43)], "\u2265"),
        ("a box", [(4, 4, 44, 4), (4, 44, 44, 44), (4, 4, 4, 44), (44, 4, 44, 44)], None),
        ("nothing", [], None)):
    _got = shape(*picture(*_lines), [0.0, 0.9, 0.0, 0.3])
    check(f"the shape of {_what}: {_want}", _got == _want, _got)
_bar = picture((4, 6, 34, 6), size=(38, 12))
_got = [shape(*_bar, [0.0, 0.65, at, at + 0.07]) for at in (0.25, 0.6, -0.1)]
check("a line is a minus in the middle of the letters, not over them or under them", _got == ["\u2212", None, None], _got)
_got = shape(*_bar, [0.0, 0.65, 0.0, 0.7])
check("a line in the place of a much higher character is not that character", _got is None, _got)
check("the runs of ink in a row", runs([0, 9, 9, 0, 9], 5) == [(1, 3), (4, 5)] and runs([0, 0], 5) == [])
_got = [same_sign(c, s) for c, s in (("\u2013", "\u2212"), ("\u207a", "+"), ("\uff1c", "<"), ("\u0445", "\u00d7"), ("\u25b8", ">"), ("X", "\u2265"), ("9", "\u00d7"))]
check("a character that is the sign in another form, or only looks like it", _got == [True] * 5 + [False] * 2, _got)


# "=" is 32 in a font of glyph numbers: after a space of its own pdfium drops it as a second one
with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "equals.pdf"
    sign_pdf(pdf, [[("F1", "n = 45 + 6 a 7")], [("F1", "bbbb")]], {},
             first="BT /F1 10 Tf 40 300 Td (n = ) Tj 40 0 Td (5) Tj ET")
    with PdfDoc(pdf) as doc:
        pen = Pen(doc.page(0), doc.chars(0))
        codes = "".join(map(chr, doc.chars(0).codes))
        line, below = codes.index("n = 45 +"), codes.index("bbbb")
        at = [k for k in range(line, below) if codes[k] == " "]
        got = [pen.between(a, b) for a, b in zip(at, at[1:])]
        check("the sign between two spaces", got == ["=", None, "+", None, None], got)
        got = pen.between(at[0], below + 3)
        check("... not in two lines", got is None, got)
        got = pen.between(codes.index(" "), codes.index("5"))
        check("... nor when they are far apart", got is None, got)


class Spaces:
    """A pen that sees this sign between any two characters."""

    def __init__(self, codes, sign="="):
        self.chars, self.sign = Chars(codes, set()), sign

    def between(self, a, b):
        return self.sign


_codes = [81, 3, 32, 3, 32, 23]     # n, space, pdfium's space, space, pdfium's space, 4
_read = {0: "n", 1: "", 3: "", 5: "4"}
got = dropped_equals(Spaces(_codes), _read)
check("an equals sign that pdfium has dropped stands at the second space", got == {3: "="}, got)
got = [dropped_equals(Spaces(_codes, None), _read), dropped_equals(Spaces(_codes, "+"), _read),
       dropped_equals(Spaces(_codes), {**_read, 2: "="}), dropped_equals(Spaces(_codes), {0: "n", 1: "", 5: "4"}),
       dropped_equals(Spaces([81, 32, 3, 23]), {0: "n", 2: "", 3: "4"})]
check("... not without a sign there, where it was read, or at a single space", got == [{}] * 5, got)

# letters joined in one glyph; the PDF gives only the first of them (or nothing) as the character
JOINED_FONT = BOXES.replace(b"C0C6C20C21C97C98C99".hex(), b"f1f2f_if_fT_hf_lf_k".hex())


def joined_pdf(path, text, given, names="1 /f_i /f_f /T_h /f_l", widths=(700, 500, 1071, 690), kind="char", turn="1 0 0 1 72 770"):
    """A PDF of one line; a character of text with a code below 5 is in a
    font with joined letters, the others in Helvetica. given: {code: the
    character of the font's /ToUnicode table}; kind: how the table gives it;
    turn: the matrix of the text."""
    runs, body = [], [f"BT {turn} Tm"]
    for ch in text:
        font = "F2" if ord(ch) < 5 else "F1"
        if runs and runs[-1][0] == font:
            runs[-1][1] += ch
        else:
            runs.append([font, ch])
    body += [f"/{font} 10 Tf <{part.encode('latin-1').hex()}> Tj" for font, part in runs] + ["ET"]
    pairs = [f"<{code:02x}> " + (f"<{code:02x}> " if kind == "range" else "") + f"<{ord(char):04x}>"
             for code, char in given.items()]
    table = (f"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /X def /CMapType 2 def\n"
             f"1 begincodespacerange <00> <ff> endcodespacerange\n{len(pairs)} beginbf{kind}\n" + "\n".join(pairs)
             + f"\nendbf{kind}\nendcmap end end")

    def stream(data, more=""):
        return f"<< {more}/Length {len(data)} >>\nstream\n{data}\nendstream"
    first = int(names.split()[0])
    _write(path, [
        "<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        stream("\n".join(body)), stream(JOINED_FONT + ">", "/Subtype /Type1C /Filter /ASCIIHexDecode "), stream(table),
        "<< /Type /FontDescriptor /FontName /ABCDEF+Reader /Flags 4 /ItalicAngle 0 /Ascent 800 /Descent -200 "
        "/CapHeight 700 /StemV 80 /FontBBox [0 -200 1000 800] /FontFile3 5 0 R >>",
        f"<< /Type /Font /Subtype /Type1 /BaseFont /ABCDEF+Reader /FirstChar {first} /LastChar {first + len(widths) - 1} "
        f"/Widths [{' '.join(map(str, widths))}] /FontDescriptor 7 0 R /ToUnicode 6 0 R "
        f"/Encoding << /Type /Encoding /Differences [{names}] >> >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
        "/Resources << /Font << /F1 3 0 R /F2 8 0 R >> >> /Contents 4 0 R >>"], ["9 0 R"])


class Table:
    """A /ToUnicode table of a font with this text."""

    def __init__(self, text):
        self.text = text

    def get_data(self):
        return self.text.encode("latin-1")


got = given_chars(Table("1 beginbfrange\n<03> <05> <0066>\nendbfrange\n1 beginbfchar\n<09> <0054>\nendbfchar"))
check("/ToUnicode: a range of codes counts up, a single code has its own character", got == {3: "f", 4: "g", 5: "h", 9: "T"}, got)
got = given_chars(Table("3 beginbfchar\n<0001> <00660069>\n<0002> <0054>\n<0003> <0068>\nendbfchar"))
check("... a code for two characters is left out and does not move the others", got == {2: "T", 3: "h"}, got)
got = given_chars(Table("3 beginbfrange\n<01> <03> [<0066> <00660069> <0054>]\n<04> <05> <0061>\n<06> <07> <00660069>\nendbfrange"))
check("... a range with a list has the character of each code", got == {1: "f", 3: "T", 4: "a", 5: "b"}, got)

got = [given_chars(Table(text)) for text in ("2 beginbfchar\n<00 01> <00 54>\n<0002> < 0068\n>\nendbfchar",
                                              "1 beginbfrange\n<0 3> <05> <00 66>\nendbfrange")]
check("... spaces between the digits are nothing", got == [{1: "T", 2: "h"}, {3: "f", 4: "g", 5: "h"}], got)

# "fi" at the start of a page, read as the code 0
_got = [PdfDoc._has_joined(SimpleNamespace(_joined=False), SimpleNamespace(codes=[ord(c) for c in text], unmapped=set()), {})
        for text in ("\0nd the hall", "\0 the hall", "the \0nd", "the hall")]
check("an unread character beside a small letter may be joined letters, also at the start of a page", _got == [True, False, True, False], _got)

# the f of a text that never has ff, fi or fl show that joined letters are lost
JOINED_TEXT = "\x03e signi\x01cant sta\x02 con\x04ict " + "of for from " * 8
JOINED_WANT = "The significant staff conflict " + "of for from " * 8
FIRST_ONLY = {1: "f", 2: "f", 3: "T", 4: "f"}
with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "joined.pdf"
    for kind in ("char", "range"):
        joined_pdf(pdf, JOINED_TEXT, FIRST_ONLY, kind=kind)
        check(f"joined letters given as the first one come back from the widths of their glyphs ({kind})",
              read(pdf)[0].strip() == JOINED_WANT.strip(), read(pdf))
    joined_pdf(pdf, JOINED_TEXT, FIRST_ONLY, names="1 /fi /ff /T_h /fl")
    check("... also when the glyphs have the old names fi, ff and fl", read(pdf)[0].strip() == JOINED_WANT.strip(), read(pdf))
    for name, turn in (("up", "0 1 -1 0 300 72"), ("down", "0 -1 1 0 300 770"), ("up, twice as large", "0 2 -2 0 300 20")):
        joined_pdf(pdf, "\x03e signi\x01cant sta\x02 con\x04ict", FIRST_ONLY, turn=turn)
        with PdfDoc(pdf) as doc:
            doc._joined = True      # a page this short does not show it
            got = [letters for _, letters in sorted(doc.signs(0).items())]
        check(f"... in text turned by a right angle ({name})", got == ["Th", "fi", "ff", "fl"], got)
    joined_pdf(pdf, "The sta\x00 of e\x00ect", {}, names="0 /f_f", widths=(500,))
    check("joined letters without a character come from their code", read(pdf) == ["The staff of effect"], read(pdf))
    joined_pdf(pdf, "The sta\x00 of e\x00ect", {}, names="0 /f_x", widths=(500,))
    check("... not when the glyph has another name", "ff" not in read(pdf)[0], read(pdf))
    asked = []
    real = PdfDoc._font_tables

    def noted(self, n, joined=False):
        asked.append(joined)
        return real(self, n, joined)
    PdfDoc._font_tables = noted
    try:
        joined_pdf(pdf, "of for from " * 8 + "staff find flour", FIRST_ONLY)
        got = read(pdf)
        check("a page with ff, fi and fl is not asked for its glyphs", True not in asked and "staff find flour" in got[0], (asked, got))
        joined_pdf(pdf, JOINED_TEXT, FIRST_ONLY)
        read(pdf)
        check("... one without is", True in asked, asked)
    finally:
        PdfDoc._font_tables = real
    with PdfDoc(pdf) as doc:
        line = doc.lines(0)[0]
    check("the letters of a joined glyph share its box",
          "".join(c[0] for c in line.chars[:2]) == "Th" and abs(line.chars[0][3] - line.chars[1][1]) < 0.01
          and line.chars[0][1] < line.chars[0][3] < line.chars[1][3], line.chars[:3])

# the size of a letter, also where the matrix of its text makes it larger, or turns it
with tempfile.TemporaryDirectory() as _tmp:
    _sizes = Path(_tmp) / "sizes.pdf"
    sign_pdf(_sizes, [[("F1", "text")]], {}, first="BT /F1 1 Tf 12 0 0 12 72 800 Tm (A) Tj 0 9 -9 0 300 800 Tm (B) Tj ET")
    with PdfDoc(_sizes) as _doc:
        _page = _doc.chars(0)
        _got = {ch: round(char_size(_page.textpage, _page.text.index(ch)), 2) for ch in "ABt"}
check("char_size: as set on the page", _got == {"A": 12.0, "B": 9.0, "t": 10.0}, _got)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
