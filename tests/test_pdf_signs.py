"""Signs read from their glyph names (src/pdf_signs.py), with a made-up PDF.
Run: python tests/test_pdf_signs.py"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from make_pdf import _write  # noqa: E402
from pdf_doc import PdfDoc  # noqa: E402
from pdf_quality import text_quality  # noqa: E402
from pdf_signs import code_names  # noqa: E402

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
    checks.append(ok)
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

from pdf_signs import glyph_text  # noqa: E402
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

    from pdf_layout import page_lines  # noqa: E402
    sign_pdf(pdf, [[("F1", "a b c")]], {})
    with PdfDoc(pdf) as doc:
        got = [line.text for line in page_lines(doc.chars(0), signs={2: "", 4: "d"})]
    check("a sign with nothing to put in leaves the text as it is", got == ["a b d"], got)


class Chars:
    """What pdf_signs asks of a page: codes, and which have no Unicode value."""

    def __init__(self, codes, unmapped):
        self.codes, self.unmapped = codes, unmapped

    def object_at(self, k):
        return 1


from pdf_signs import glyph_numbers  # noqa: E402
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

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
