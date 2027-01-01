"""Test where formulas stand and which sentences belong to them
(src/pdf_equations.py, "equations" of methodtrace parse) with made-up pages.
Boxes are [left, top, right, bottom] in points from the top left corner of
the page as it is shown; the made pages are 612 x 842 points, and text is
placed at (x, y from below)."""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import parse  # noqa: E402
import pdf_layout  # noqa: E402
from errors import MethodTraceError  # noqa: E402
from make_pdf import make_layout_pdf  # noqa: E402
from parse import markdown, parse_paper  # noqa: E402
from pdf_equations import cited_numbers, equation, lines_before, link, plain_number  # noqa: E402
from sentences import split_sentences  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def text(y, *lines, x=72, size=10):
    """Lines of running text 12 points apart, the first at y."""
    return [("text", x, y - 12 * k, size, line) for k, line in enumerate(lines)]


# lines of nearly the same width (x 72 to about 400)
INTRO = ["The keepers of the old halls walked to the north in every single winter.",
         "They counted the lamps in each of the halls and wrote the number down.",
         "Nobody had asked them for it, and nobody has read their long lists so far."]
AFTER = ["Here the letters stand for the lamps and the halls that the keepers saw.",
         "The lists were kept in a dry room under the roof of the largest of halls.",
         "We read all of them twice, and we wrote down what was not clear to us."]
WIDE = 412      # the right end of the column: a formula's number ends here


def paper(*pages, **options):
    with tempfile.TemporaryDirectory() as d:
        make_layout_pdf(Path(d) / "a.pdf", list(pages), **options)
        return parse_paper(Path(d) / "a.pdf")


def said(found, key="after"):
    """The formulas of a paper with the text of the sentences they point to."""
    text_of = {s["id"]: s["text"] for part in found["sections"] for s in part["sentences"]}
    ids = [e[key] for e in found["equations"]]
    return [[text_of[i] for i in x] if isinstance(x, list) else x and text_of[x] for x in ids]


def near(box, wanted, by=4.0):
    return all(abs(a - b) <= by for a, b in zip(box, wanted))


LEAD = "The share of lamps that were still alight was found with this formula:"

# --- one formula with a fraction and a number ---
page = (text(760, *INTRO, LEAD)
        + [("text", 200, 690, 10, "S ="), ("text", 226, 697, 10, "a + b"), ("rect", 224, 692, 30, 0), ("text", 232, 683, 10, "2c"),
           ("text", 385, 690, 10, "(1)")]
        + text(655, *AFTER, "As Equation (1) shows, the share grows with the number of lamps alight."))
got = paper(page)
one = got["equations"]
check("a formula: its number, its page, one box around its parts and its number",
      [(e["id"], e["number"], e["page"]) for e in one] == [("e1", "1", 1)] and near(one[0]["bbox"], [200, 136, 399, 162]), one)
# (no full stop after the formula: its sentence goes on)
check("... the sentence before it, and the one that names it",
      said(got)[0].startswith(LEAD) and [x[0].startswith("As Equation (1)") for x in said(got, "cited_by")] == [True] and len(one[0]["cited_by"]) == 1,
      (said(got), said(got, "cited_by")))
check("... and no other field", sorted(one[0]) == ["after", "bbox", "cited_by", "id", "number", "page"], one)
check("Markdown has no formulas", "e1" not in markdown(got))

# --- two formulas under each other; what is none ---
page = (text(760, *INTRO, "The two sums that follow give the number of lamps and that of halls:")
        + [("text", 200, 700, 10, "L = a + b"), ("text", 385, 700, 10, "(2)"),
           ("text", 200, 682, 10, "H = c + d"), ("text", 385, 682, 10, "(3)")]
        + text(655, *AFTER))
got = paper(page)["equations"]
check("two numbers: two formulas, each with its own box",
      [e["number"] for e in got] == ["2", "3"] and got[0]["bbox"][3] <= got[1]["bbox"][1], got)

page = text(760, *INTRO, LEAD) + [("text", 200, 700, 10, "L = a + b")] + text(670, *AFTER)
got = paper(page)["equations"]
check("a formula without a number is found by its sign and its indent", [e["number"] for e in got] == [""], got)
for name, line in (("a P value", "p = 0.031"), ("a limit", "n > 300"), ("a mutation", "175C>T"), ("a value", "HR = 0.94 (0.53 - 1.64)"), ("two values", "a = 0.7, b = -1.6"),
                   ("a sentence", "it is = b"), ("a note that ends in a range", "in halls (0.13-0.20)"), ("a sum without a sign of a relation", "a + b"),
                   ("an address", "?id=old&page=b"), ("a line of a program", "max_lamps = b"), ("a DOI", "<z10.1234/lamps.5>")):
    page = text(760, *INTRO, LEAD) + [("text", 200, 700, 10, line)] + text(670, *AFTER)
    got = paper(page)["equations"]
    check(f"no formula: {name}", got == [], got)
for line in ("y = 0.37x + 2.1", "S = 3 / 4", "T = 5 x (a - b)"):
    page = text(760, *INTRO, LEAD) + [("text", 200, 700, 10, line)] + text(670, *AFTER)
    got = paper(page)["equations"]
    check(f"a formula that starts with a number: {line}", len(got) == 1, got)
# a number at the right end without a sign of a relation
for y, found in ((700, ["8"]), (0, [])):
    page = text(760, *INTRO, LEAD) + [("text", 200, 700, 10, "a + b")] + ([("text", 385, y, 10, "(8)")] if y else []) + text(670, *AFTER)
    got = paper(page)["equations"]
    check(f"letters without a sign are a formula with a number only: {found}", [e["number"] for e in got] == found, got)
page = text(760, *INTRO, LEAD) + [("text", 200, 700, 10, "a + b"), ("text", 350, 700, 10, "(0.13-0.20)")] + text(670, *AFTER)
check("a range of values is no number of a formula", paper(page)["equations"] == [], paper(page)["equations"])
# at the left edge: only set apart from the text above
for y, found in ((688, 1), (712, 0)):
    page = text(760, *INTRO, LEAD) + [("text", 72, y, 10, "S = a + b")] + text(y - 40, *AFTER)
    got = paper(page)["equations"]
    check(f"a formula at the left edge {760 - 36 - y} points under the text: {found}", len(got) == found, got)
page = text(760, *INTRO, "In the same winter the lamps were lit in the old way and we found that", "S = 4 in every hall.") + text(670, *AFTER)
check("no formula: the last line of a paragraph", paper(page)["equations"] == [], paper(page)["equations"])
check("a page of text only has none", paper(text(760, *INTRO, *AFTER))["equations"] == [])

# ... and at an indent also right under the text, where its box ends under that line (724 from below)
page = (text(760, *INTRO, LEAD) + [("raw", "BT /F1 10 Tf 1 0 0 1 200 712 Tm (S = ) Tj /F1 26 Tf -4 Ts (\\() Tj 0 Ts /F1 10 Tf (a + c) Tj ET")]
        + text(690, *AFTER))
got = paper(page)["equations"]
check("a formula with an indent right under the text", len(got) == 1, got)
check("... its box does not reach into the line above", got and 842 - 724 <= got[0]["bbox"][1] <= 842 - 720, got)
page = (text(760, *INTRO, LEAD) + [("text", 200, 700, 10, "S = a + b"), ("text", 218, 682, 10, "+ c + d"), ("text", 385, 682, 10, "(9)")]
        + text(655, *AFTER))
got = paper(page)["equations"]
check("a formula over two lines is one", [e["number"] for e in got] == ["9"] and near(got[0]["bbox"], [200, 132, 399, 164]), got)
page = (text(760, *INTRO, LEAD) + text(690, *AFTER)
        + [("text", 72, 640, 9, "Table 1. The lamps of the halls"), ("rect", 72, 632, 340, 0)]
        + [("text", x, 620 - 14 * k, 9, t) for k in range(5) for x, t in ((72, f"Hall {k}"), (180, "S = a + b"), (300, f"{k}2"))]
        + [("rect", 72, 556, 340, 0)] + text(530, *AFTER))
got = paper(page)
check("no formula: a cell of a table", len(got["tables"]) == 1 and got["equations"] == [], got["equations"])

# --- raised letters, and the "^" that the reader puts in ---
page = (text(760, *INTRO, LEAD)
        + [("raw", "BT /F1 10 Tf 1 0 0 1 200 700 Tm (L = 3 x 10) Tj /F1 6 Tf 4 Ts (5) Tj 0 Ts /F1 10 Tf ( a) Tj ET")] + text(670, *AFTER))
got = paper(page)["equations"]
check("a formula with a power of ten is one", len(got) == 1 and near(got[0]["bbox"], [200, 132, 256, 145]), got)

# --- two columns: the formula of the left one is not joined with the text beside it ---
LEFT = ["The keepers walked to the north in winter and", "counted the lamps in every one of the halls, and", "nobody had asked them to do any of this work."]
RIGHT = ["The lists were kept in a dry room for a century", "and nobody has read them before we did so here.", "We wrote down whatever was not clear to us all.",
         "The room was cold, and the paper had suffered in", "many places, so that some numbers are now lost."]
page = (text(760, *LEFT, "The share of the lamps is found with this one:") + [("text", 130, 700, 10, "S = a + b"), ("text", 278, 700, 10, "(4)")]
        + text(676, *LEFT) + text(760, *RIGHT, *RIGHT, x=320))
got = paper(page)
check("two columns: a box in its own column", [e["number"] for e in got["equations"]] == ["4"] and got["equations"][0]["bbox"][2] < 300,
      got["equations"])

# ... a formula at the same height as one in the other column
page = (text(760, *LEFT, "The share of the lamps is found with this one:") + [("text", 130, 700, 10, "S = a + b"), ("text", 278, 700, 10, "(4)")]
        + text(676, *LEFT) + text(760, *RIGHT[:3], "The sum of the lists is found with this one:", x=320)
        + [("text", 380, 700, 10, "T = c + d"), ("text", 528, 700, 10, "(5)")] + text(676, *RIGHT[:3], x=320))
got = paper(page)
check("two columns, a formula in each at the same height: two, each after its own sentence",
      [e["number"] for e in got["equations"]] == ["4", "5"]
      and [(s or "")[:22] for s in said(got)] == ["The share of the lamps", "The sum of the lists i"], (got["equations"], said(got)))

# ... the right column first in the file, a formula at its top
page = ([("text", 380, 760, 10, "T = c + d"), ("text", 528, 760, 10, "(5)")] + text(730, *RIGHT, *RIGHT, x=320)
        + text(760, *LEFT, *LEFT, *LEFT, "The sum of the lists is found with this one:"))
got = paper(page)
check("a formula at the top of a column that the file has first: after the end of the other column",
      [e["number"] for e in got["equations"]] == ["5"] and said(got) == ["The sum of the lists is found with this one:"], (got["equations"], said(got)))

# --- at the top of a page: the sentence before is on the page before ---
first = text(760, *INTRO, *AFTER) + text(100, *INTRO[:2], "At the end of the page we say how the sum of the lamps was then made:")
second = [("text", 200, 760, 10, "L = a + b"), ("text", 385, 760, 10, "(5)")] + text(730, *AFTER, *INTRO)
got = paper(first, second)
check("at the top of a page: the last sentence of the page before",
      [e["page"] for e in got["equations"]] == [2] and said(got) == ["At the end of the page we say how the sum of the lamps was then made:"],
      (got["equations"], said(got)))
# ... with only a short word before it, which is found with the letters of the formula before
second = ([("text", 200, 760, 10, "L = a + b"), ("text", 385, 760, 10, "(5)"), ("text", 72, 740, 10, "which gives:"),
           ("text", 200, 720, 10, "H = c + d"), ("text", 385, 720, 10, "(6)")] + text(690, *AFTER, *INTRO))
got = paper(first, second)
check("a word between two formulas: the sentence that has it",
      [e["number"] for e in got["equations"]] == ["5", "6"] and (said(got)[1] or "").endswith("which gives:"), (got["equations"], said(got)))

# --- the parts of the output ---
with tempfile.TemporaryDirectory() as d:
    pdf, xml = Path(d) / "a.pdf", Path(d) / "a.xml"
    make_layout_pdf(pdf, [text(760, *INTRO, LEAD) + [("text", 200, 700, 10, "L = a + b")] + text(670, *AFTER)])
    got = parse_paper(pdf, ["equations"])
    check("--parts equations: only the formulas, with the ids of the whole paper",
          got["parts"] == ["equations"] and got["sections"] == [] and [e["after"] for e in got["equations"]] == ["s4"], got)
    check("--parts without them", parse_paper(pdf, ["tables"])["equations"] == [])
    check("nothing looked for when places are not wanted", parse_paper(pdf, places=False)["equations"] == [])
    whole = parse_paper(pdf)
    keep, pdf_layout.find_equations = pdf_layout.find_equations, lambda *a: 1 / 0
    got = parse_paper(pdf)
    other = parse_paper(pdf, ["methods"])
    pdf_layout.find_equations = keep
    check("... not when formulas are not asked for", (other["reading"]["status"], other["reading"]["notes"]) == ("ok", []), other["reading"])
    check("an error in looking for formulas is told, and the paper is read all the same",
          got["equations"] == [] and got["reading"]["status"] == "note"
          and got["reading"]["notes"][-1] == "the formulas could not be looked for (ZeroDivisionError)"
          and got["sections"] == whole["sections"], got["reading"])
    keep, parse.link = parse.link, lambda *a: 1 / 0
    got = [parse_paper(pdf, parts) for parts in (None, ["methods"])]
    parse.link = keep
    check("... also one in finding their sentences; when formulas are not asked for it says nothing",
          [(x["equations"], x["reading"]["status"], x["reading"]["notes"]) for x in got]
          == [([], "note", ["the formulas could not be looked for (ZeroDivisionError)"]), ([], "ok", [])]
          and got[0]["sections"] == whole["sections"], [x["reading"] for x in got])
    try:
        parse.main([str(pdf), "--out", str(Path(d) / "a.md"), "--parts", "equations"])
        told = ""
    except (MethodTraceError, SystemExit) as e:
        told = str(e)
    check("--parts equations with Markdown is refused", "Markdown" in told and not (Path(d) / "a.md").exists(), told)
    xml.write_text("<article><body><sec><title>Methods</title><p>The sum is <disp-formula><label>(1)</label>"
                   "<tex-math>a = b</tex-math></disp-formula></p></sec></body></article>", encoding="utf-8")
    check("XML: the formulas have no place on a page and are not listed", parse_paper(xml)["equations"] == [])

# --- the numbers that a sentence names ---
KNOWN = {"1", "2", "3", "4", "5", "a.1", "2.1", "3-5b", "7'"}
for line, wanted in (("as in Equation (1).", {"1"}), ("see Eqs. (1) and (3).", {"1", "3"}), ("Eqs. 2-4 hold", {"2", "3", "4"}),
                     ("Equations (3)\u2013(5) hold", {"3", "4", "5"}), ("Eq. A.1 and Eq. (A 1)", {"a.1"}), ("formula 2.1", {"2.1"}),
                     ("Eq. (7\u2032)", {"7'"}), ("Eq. (3\u20135b)", {"3-5b"}), ("equations 1, 2, and 5", {"1", "2", "5"}), ("Equation 9", set()),
                     ("in 3 of 5 halls (1)", set()), ("Table 1", set()), ("Eqs. 1 to 3", {"1", "2", "3"}), ("Eq. 1 was used 5 times", {"1"})):
    check(f"numbers named: {line}", cited_numbers(line, KNOWN) == wanted, cited_numbers(line, KNOWN))
KNOWN |= {"2.2", "2.3", "3.1", "a1", "a2", "a3"}
for line, wanted in (("The equations in 2 models hold.", set()), ("Equations of 3 kinds", set()), ("Eq. 3A", set()), ("Eqs. (2.1)-(2.3)", {"2.1", "2.2", "2.3"}),
                     ("Eqs. A1 to A3", {"a1", "a2", "a3"}), ("Eqs. (2.1)-(3.1)", {"2.1", "3.1"}), ("EQ. (3)", {"3"}), ("Eqs. (3)-(4.2)", {"3"})):
    check(f"numbers named: {line}", cited_numbers(line, KNOWN) == wanted, cited_numbers(line, KNOWN))
check("a number written like a range is a number when a formula has it", cited_numbers("Eq. (3-5)", {"3-5", "4"}) == {"3-5"},
      cited_numbers("Eq. (3-5)", {"3-5", "4"}))
check("the form of a number", [plain_number(x) for x in ("A 1", "A.1", "(12)", "2.3a")] == ["a.1", "a.1", "12", "2.3a"])

# --- the sentence before, by its letters ---
SENTENCES = [dict(id="s1", page=1, text="The sum of the old lamps is given by"), dict(id="s2", page=4, text="The sum of the old lamps is given by"),
             dict(id="s3", page=5, text="As Eq. (1) says.")]


def linked(number, *before):
    return link([dict(number=number, before=list(before))], SENTENCES)[0]


check("of two sentences alike, the one on the page of the formula", linked("1", (4, "of the old lamps is given by")) == ("s2", ["s3"]))
check("... of two on pages near, the one on its page",
      link([dict(number="", before=[(2, "of the old lamps is given by")])],
           [dict(SENTENCES[0]), dict(SENTENCES[0], id="s9", page=2)]) == [("s9", [])])
check("... and on none of the pages near: none", linked("", (9, "of the old lamps is given by")) == (None, []))
check("the second text is used when the first is not found", linked("", (1, "words that are nowhere"), (1, "old lamps is given by")) == ("s1", []))
check("too few letters say nothing", linked("", (1, "given by")) == (None, []))
twice = link([dict(number="1", before=[]), dict(number="1", before=[])], SENTENCES)
check("a number that two formulas have is not linked", twice == [(None, []), (None, [])], twice)


def piece(text, base, size=10):
    """A part of a line whose letters stand at base."""
    return SimpleNamespace(text=text, base=base, size=size, tall=False, left=200, right=260, bottom=base - 2, top=base + 8,
                           low=base - 2, high=base + 8, line=0)


def box_among(*bases):
    """(low, high) of the box of a formula in rows at 700 and 684, with rows of text at these heights."""
    rows = [SimpleNamespace(base=b, low=b - 2, high=b + 8, text="The lamps of the halls") for b in bases]
    box = equation([piece("S = a + b", 700), piece("+ c + d", 684)], rows, 72, 412, 10)[0]["box"]
    return box[1], box[3]


got = box_among(720, 688, 660, 648)
check("the box of a formula of two rows has both, also when a line of text stands beside them", got[0] < 683 and got[1] > 705, got)
got = box_among(702, 683, 671, 659)
check("... and never ends between them when lines of text stand close", got[0] <= 684 and got[1] >= 700, got)

class Text:
    def __init__(self, text):
        self.text = text


PAGES = [[Text("The sum of all the lamps in the halls is"), Text("7")],
         [Text("Lamps of the north"), Text("L = a + b"), Text("where"), Text("H = c")]]
for name, formulas, wanted in (("only the lines of text", {(2, 1), (2, 3)}, "The sum of all the lamps in the halls is where "),
                               ("all lines", (), "The sum of all the lamps in the halls is 7 L = a + b where ")):
    got = lines_before(PAGES, 2, 3, formulas, lambda text: text == "Lamps of the north")
    check(f"what stands before, {name}, without the running header", got == [(2, wanted)], got)
check("nothing before the first line of a paper", lines_before(PAGES, 1, 0, (), lambda text: False) == [])

# --- "Eq." does not end a sentence ---
for line in ("The sum is given in Eq. (5) of the list.", "We used Eq. 8 for the sum.", "It follows from Eqs. (3) and (4) here.", "See Eqn. 2 above."):
    check(f"one sentence: {line}", [s for _, s in split_sentences(line)] == [line], split_sentences(line))

print(f"\n{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
