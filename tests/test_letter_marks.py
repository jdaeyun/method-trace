"""Test raised and lowered letters (src/letter_marks.py, "marked" of
methodtrace parse) with made-up pages and articles. In the pages "~" starts
lowered letters, "^" raised ones, and "|" ends them."""
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import letter_marks  # noqa: E402
import parse  # noqa: E402
from letter_marks import Letters, mark  # noqa: E402
from make_pdf import make_layout_pdf  # noqa: E402
from pdf_lines import Line, raised_number  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def line(y, text, small=6.5, up=3.5, down=-1.5, size=10):
    """A line with raised and lowered letters, as one text of the page."""
    out, how = [f"BT /F1 {size} Tf 72 {y} Td"], ""
    for piece in re.split(r"([~^|])", text):
        if piece in ("~", "^", "|"):
            how = piece
            out.append({"~": f"/F1 {small} Tf {down} Ts", "^": f"/F1 {small} Tf {up} Ts", "|": f"/F1 {size} Tf 0 Ts"}[how])
        elif piece:
            piece = piece.replace("(", "\\(").replace(")", "\\)")
            out.append(f"({piece}) Tj")
    return ("raw", " ".join(out) + " ET")


BEFORE = ["The keepers of the old halls walked to the north in every single winter.",
          "They counted the lamps in each of the halls and wrote the number down."]
AFTER = ["Nobody had asked them for it, and nobody has read their long lists so far.",
         "The lists were kept in a dry room under the roof of the largest of halls."]


def pdf(*lines, pages=None, **how):
    """The sentences of a paper with these lines between plain ones: {text: marked or None}."""
    texts = [[("text", 72, 760 - 12 * k, 10, x) for k, x in enumerate(BEFORE)]
             + [line(736 - 12 * k, x, **how) for k, x in enumerate(lines)]
             + [("text", 72, 736 - 12 * (len(lines) + k), 10, x) for k, x in enumerate(AFTER)]]
    return sentences("a.pdf", lambda path: make_layout_pdf(path, pages or texts))


def xml(*paragraphs):
    body = "".join(f"<p>{p}</p>" for p in paragraphs)
    text = f'<article xmlns:m="http://www.w3.org/1998/Math/MathML"><body><sec><title>Methods</title>{body}</sec></body></article>'
    return sentences("a.xml", lambda path: Path(path).write_text(text, encoding="utf-8"))


def sentences(name, write):
    with tempfile.TemporaryDirectory() as d:
        write(Path(d) / name)
        found = parse.parse_paper(Path(d) / name)
    return {x["text"]: x.get("marked") for s in found["sections"] for x in s["sentences"]}


def one(found, text, marked):
    """Whether the sentence is there with these marks, and no other has any."""
    return found.get(text, "not there") == marked and sum(bool(m) for m in found.values()) == bool(marked)


# --- pages ---
for name, given, text, marked in (
        ("a lowered digit", "The lamps gave off CO~2| in the halls.", "The lamps gave off CO2 in the halls.", "The lamps gave off CO_2 in the halls."),
        ("several lowered letters", "Each lamp has the weight w~ij| in the sum.", "Each lamp has the weight wij in the sum.", "Each lamp has the weight w_{ij} in the sum."),
        ("a raised digit", "The value of R^2| was high in the halls.", "The value of R2 was high in the halls.", "The value of R^2 was high in the halls."),
        ("a minus before a raised digit", "We counted five lamps m^-1| in the halls.", "We counted five lamps m-1 in the halls.", "We counted five lamps m^{-1} in the halls."),
        ("a raised sign alone", "The water had much Na^+| in the halls.", "The water had much Na+ in the halls.", "The water had much Na^+ in the halls."),
        ("two raised numbers with a comma", "Others have counted them before^12,13| in the halls.", "Others have counted them before12,13 in the halls.",
         "Others have counted them before^{12,13} in the halls."),
        ("lowered and raised at one letter", "The variance s~k|^2| was low in the halls.", "The variance sk2 was low in the halls.", "The variance s_k^2 was low in the halls."),
        ("two in one sentence", "Both CO~2| and N~2|O were high in the halls.", "Both CO2 and N2O were high in the halls.", "Both CO_2 and N_2O were high in the halls."),
        ("lowered letters with a space", "The test gave F~1, 15| in the halls.", "The test gave F1, 15 in the halls.", "The test gave F_{1, 15} in the halls."),
        ("a power of ten has its mark in the text", "They saw 5 x 10^5| lamps in the halls.", "They saw 5 x 10^5 lamps in the halls.", None),
        ("nothing raised or lowered", "The lamps gave off CO2 in the halls.", "The lamps gave off CO2 in the halls.", None)):
    found = pdf(given)
    check(f"page: {name}", one(found, text, marked), found)

for name, given, text, marked in (
        ("a sharp s before the mark", "The Stra\u00dfe of flowers gave CO~2| here.", "The Stra\u00dfe of flowers gave CO2 here.", "The Stra\u00dfe of flowers gave CO_2 here."),):
    found = pdf(given)
    check(f"page: {name}", one(found, text, marked), found)
found = pdf("The value of R^2| was high in the halls.", small=9, up=3.3)
check("page: a raised digit hardly smaller than the letters", one(found, "The value of R2 was high in the halls.", "The value of R^2 was high in the halls."), found)
found = pdf("The value of R^2| was high in the halls.", small=6.5, up=0)
check("page: small letters on the line itself are neither", one(found, "The value of R2 was high in the halls.", None), found)
found = pdf("The value of R~2| was high in the halls.", small=6.5, down=-0.85)
check("page: a small digit only a little lower", one(found, "The value of R2 was high in the halls.", "The value of R_2 was high in the halls."), found)
found = pdf("The lamps gave off CO~2|", "in all the halls of the north.")
check("page: at the end of a line", one(found, "The lamps gave off CO2 in all the halls of the north.",
                                       "The lamps gave off CO_2 in all the halls of the north."), found)

first = [("text", 72, 760 - 12 * k, 10, x) for k, x in enumerate(BEFORE)] + [line(736, "The lamps of the northern halls gave off much more CO~2| than those")]
second = [line(760, "of the south, and the value of R^2| was high in all of them.")] + [("text", 72, 748 - 12 * k, 10, x) for k, x in enumerate(AFTER)]
found = pdf(pages=[first, second])
check("page: a sentence over two pages", one(
    found, "The lamps of the northern halls gave off much more CO2 than those of the south, and the value of R2 was high in all of them.",
    "The lamps of the northern halls gave off much more CO_2 than those of the south, and the value of R^2 was high in all of them."), found)



def places(*pieces):
    """The Letters of a line made of (text, bottom, height), and its characters by how they stand."""
    chars = [(c, bottom, height) for text, bottom, height in pieces for c in text]
    made = Line([(c, 72 + 5 * k, bottom, 77 + 5 * k, bottom + height, k) for k, (c, bottom, height) in enumerate(chars)])
    kept, letter_marks.char_origin = letter_marks.char_origin, lambda page, k, angle: chars[k][1]
    try:
        out = letter_marks.page_letters(None, [made])
    finally:
        letter_marks.char_origin = kept
    return {how: "".join(c for c, h in zip(out.letters, out.how) if h == how) for how in "^_"}


got = places(("the relative 2", 700, 10), ("XX", 705, 9.9), ("ct", 705, 6), (" method was used", 700, 10))
check("letters of a font with higher boxes beside a raised letter are raised too", got == {"^": "xxct", "_": ""}, got)
got = places(("the halls of the north", 700, 10), ("a", 692, 6), ("lamps of the south", 688, 10))
check("a raised letter that starts the second line of the page in one of pdfium's lines", got == {"^": "a", "_": ""}, got)
got = places(("the halls of the north ", 700, 10), ("lamps of the south", 688, 10))
check("two lines of the page in one of pdfium's lines: neither is raised", got == {"^": "", "_": ""}, got)


flat = Line([(c, 72 + 5 * k, 700, 77 + 5 * k, 700, k) for k, c in enumerate("halls")])
flat.chars[0] = (*flat.chars[0][:4], 707, 0)
flat.size = 0
check("a line whose letters have no height, but one", "".join(letter_marks.page_letters(None, [flat]).letters) == "halls")


def number(left, bottom, size, text="2"):
    """A line of digits after "The value of I", which ends at 140 and stands at 700."""
    letters = [(c, 80 + 6 * k, 700, 86 + 6 * k, 710, k) for k, c in enumerate("The value of I"[-10:])]
    return Line(letters), Line([(c, left + 4 * k, bottom, left + 4 * k + 4, bottom + size, 20 + k) for k, c in enumerate(text)])


# pdfium gives a raised number right after a lowered letter as a line of its own, as a page number is
for name, given, wanted in (("raised", (140, 705, 7), True), ("lowered", (140, 697, 7), True), ("of two digits", (141, 705, 7, "12"), True),
                            ("that stands apart", (160, 705, 7), False), ("of the same height", (140, 700, 10), False),
                            ("in the next line", (140, 688, 7), False), ("with a letter", (140, 705, 7, "2a"), False)):
    check(f"a number at the end of the line before, {name}: {wanted}", raised_number(*number(*given)) is wanted)

# --- articles ---
MATH = "<inline-formula><m:math>{}</m:math></inline-formula>"
for name, given, text, marked in (
        ("sub", "The lamps gave off CO<sub>2</sub> here.", "The lamps gave off CO2 here.", "The lamps gave off CO_2 here."),
        ("sup in italics", "The <italic>R<sup>2</sup></italic> was high.", "The R2 was high.", "The R^2 was high."),
        ("sup with a sign", "Five lamps m<sup>\u22121</sup> here.", "Five lamps m-1 here.", "Five lamps m^{-1} here."),
        ("a raised citation has brackets", 'As before.<sup><xref ref-type="bibr" rid="r1">12</xref></sup>', "As before.[12]", None),
        ("a citation around a raised number", 'As before.<xref ref-type="bibr" rid="r1"><sup>12</sup></xref>', "As before.[12]", None),
        ("two raised citations with a dash", 'As before.<sup><xref ref-type="bibr" rid="r1">3</xref>\u2013<xref ref-type="bibr" rid="r2">5</xref></sup>', "As before.[3\u20135]", None),
        ("a raised mark that is no citation", 'Lamps<xref ref-type="fn" rid="f1"><sup>a</sup></xref> were here.', "Lampsa were here.", "Lamps^a were here."),
        ("MathML", "Here " + MATH.format("<m:msub><m:mi>w</m:mi><m:mrow><m:mi>i</m:mi><m:mi>j</m:mi></m:mrow></m:msub>") + " is it.",
         "Here wij is it.", "Here w_{ij} is it."),
        ("MathML, both", "Here " + MATH.format("<m:msubsup><m:mi>s</m:mi><m:mi>k</m:mi><m:mn>2</m:mn></m:msubsup>") + " is it.",
         "Here sk2 is it.", "Here s_k^2 is it."),
        ("TeX", "Here <inline-formula><tex-math>$x_{ij}^2 + y_k$</tex-math></inline-formula> is it.", "Here xij2 + yk is it.", "Here x_{ij}^2 + y_k is it."),
        ("TeX beside MathML is read once", "Here <inline-formula><alternatives><tex-math>$w_i$</tex-math><m:math><m:msub><m:mi>w</m:mi><m:mi>i</m:mi></m:msub></m:math>"
         "</alternatives></inline-formula> is it.", "Here wi is it.", "Here w_i is it."),
        ("a raised citation in italics", 'As before.<sup><italic><xref ref-type="bibr" rid="r1">12</xref></italic></sup>', "As before.[12]", None),
        ("two raised citations with a dash in italics", 'As before.<sup><italic><xref ref-type="bibr" rid="r1">3</xref>\u2013<xref ref-type="bibr" rid="r2">5</xref></italic></sup>', "As before.[3\u20135]", None),
        ("lowered letters around a citation", 'The weight w<sub>a <xref ref-type="bibr" rid="r1">12</xref></sub> here.', "The weight wa [12] here.", "The weight w_a [12] here."),
        ("a table within a paragraph", "The lamps of the halls <table-wrap><table><tr><td>CO<sub>9</sub></td></tr></table></table-wrap>gave CO<sub>2</sub> here.",
         "The lamps of the halls gave CO2 here.", "The lamps of the halls gave CO_2 here."),
        ("a power of ten with its sign on the line", "They saw 5 \u00d7 10<sup>-</sup><sup>5</sup> lamps.", "They saw 5 \u00d7 10^-5 lamps.", None),
        ("a hat before a lowered letter", "The weight w^<sub>i</sub> here.", "The weight w^i here.", "The weight w^_i here."),
        ("a power of ten", "They saw 5 \u00d7 10<sup>\u22125</sup> lamps.", "They saw 5 \u00d7 10^-5 lamps.", None)):
    found = xml(given)
    check(f"article: {name}", one(found, text, marked), found)


# --- sentences among the letters ---
def letters(*pieces):
    out = Letters()
    for text, how in pieces:
        out.add(text, how)
    return out


PAGE = letters(("The lamps of CO", ""), ("2", "_"), (" were out. A note stands here. All the halls had CO", ""), ("2", ""), (" in them.", ""))
got = mark([(1, "The lamps of CO2 were out."), (1, "All the halls had CO2 in them.")], [PAGE])
check("each sentence has the marks of its own place", got == ["The lamps of CO_2 were out.", None], got)
got = mark([(1, "All the halls had CO2 in them."), (1, "The lamps of CO2 were out.")], [PAGE])
check("a sentence that the reader moved behind a later one is found too", got == [None, "The lamps of CO_2 were out."], got)
got = mark([(1, "The salt had Na+."), (1, "+5% of the lamps were out.")],
           [letters(("The salt had Na", ""), ("+", "^"), (". +5% of the lamps were out.", ""))])
check("a sign at the start of a sentence is not the raised one at the end of the sentence before",
      got == ["The salt had Na^+.", None], got)
got = mark([(1, "The salt had Na+."), (1, "*Of all halls.")],
           [letters(("The salt had Na", ""), ("+", "^"), (".", ""), ("*", "^"), ("Of all halls.", ""))])
check("... and has its own mark", got == ["The salt had Na^+.", "^*Of all halls."], got)
got = mark([(1, "A soft CO2.")], [letters(("A so\ue09d CO", ""), ("2", "_"), (".", ""))])
check("letters that a font joins are spelled out, as in the sentence", got == ["A soft CO_2."], got)
got = mark([(1, "TGF-\u03b2 of CO2.")], [letters(("TGF-\u00df of CO", ""), ("2", "_"), (".", ""))])
check("a sharp s that stands for a beta is one, as in the sentence", got == ["TGF-\u03b2 of CO_2."], got)
got = mark([(1, "The \u0394 of CO2.")], [letters(("The \u2206 of CO", ""), ("2", "_"), (".", ""))])
check("... and the increment sign is a Greek letter", got == ["The \u0394 of CO_2."], got)
got = mark([(1, "They saw 10^-5 lamps.")], [letters(("They saw 10-", ""), ("5", "^"), (" lamps.", ""))])
check("a power of ten has its mark, also when its sign is not raised", got == [None], got)
TWICE = letters(("See CO2. ", ""), ("See CO", ""), ("2", "_"), (". ", ""))
got = mark([(None, "See CO2."), (None, "See CO2.")], [TWICE])
check("of two sentences alike, the second is looked for after the first", got == [None, "See CO_2."], got)
got = mark([(1, "The lamps of Na+ were out."), (2, "*All of them.")], [letters(("The lamps of Na", ""), ("+", "^"), (" were out", "")), letters(("*", "^"), ("All of them.", ""))])
check("a sign that starts a page does not take the place of the last one of the page before", got == ["The lamps of Na^+ were out.", "^*All of them."], got)
got = mark([(1, "The lamps of the hall gave Na+"), (2, "*All of them.")], [letters(("The lamps of the hall gave Na", ""), ("+", "^")), letters(("*", ""), ("All of them.", ""))])
check("... nor its mark", got == ["The lamps of the hall gave Na^+", None], got)
NOTE = letters(("The lamps of the north gave off CO", ""), ("2", "_"), (" in the 1 A note about the keepers. winter and N", ""), ("2", "_"), ("O in all the summers.", ""))
got = mark([(None, "The lamps of the north gave off CO2 in the winter and N2O in all the summers.")], [NOTE])
check("a sentence with a note in it is found in pieces",
      got == ["The lamps of the north gave off CO_2 in the winter and N_2O in all the summers."], got)
got = mark([(None, "Nothing of this is on the page 2 at all.")], [NOTE])
check("a sentence that is not there has no marks", got == [None], got)

kept = [dict(sentences=[dict(page=1, text="The lamps of CO2 were out."), dict(page=1, text="All the halls had CO2 in them.")])]
parse.mark_letters(kept, dict(letters=[PAGE]))
check("only a sentence with such letters has the field", ["marked" in x for x in kept[0]["sentences"]] == [True, False], kept)

# --- a fault does not lose the paper ---
PAGE_FULL = [f"In the winter of the year {year} the keepers saw every one of the old lamps." for year in range(1801, 1813)]
for name, module, function in (("page", __import__("pdf_layout"), "page_letters"), ("sentences", parse, "mark")):
    kept = getattr(module, function)

    def fails(*args):
        raise ValueError("made up")
    setattr(module, function, fails)
    try:
        with tempfile.TemporaryDirectory() as d:
            make_layout_pdf(Path(d) / "a.pdf", [[("text", 72, 700 - 12 * k, 10, x) for k, x in enumerate(PAGE_FULL)]])
            found = parse.parse_paper(Path(d) / "a.pdf")
    finally:
        setattr(module, function, kept)
    check(f"an error ({name}): the text is there, with a note", [x["text"] for s in found["sections"] for x in s["sentences"]] == PAGE_FULL
          and found["reading"] == dict(status="note", notes=["raised and lowered letters could not be marked (ValueError)"]), found["reading"])

got = mark([(1, "They saw 10^+5 lamps.")], [letters(("They saw 10+", ""), ("5", "^"), (" lamps.", ""))])
check("a power of ten with a plus has its mark once", got == [None], got)

print(f"\n{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
