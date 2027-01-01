"""Test where tables and figures stand on their pages (src/pdf_boxes.py,
FloatFinder.find_boxes) with made-up pages. Boxes are [left, top, right,
bottom] in points from the top left corner of the page as it is shown; the
made pages are 612 x 842 points, and drawn at (x, y from below, width,
height), so a rectangle (100, 500, 200, 150) has the box [100, 192, 300, 342]."""
import contextlib
import io
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import pdf_tables  # noqa: E402
from make_pdf import make_layout_pdf  # noqa: E402
from parse import markdown, parse_paper, parse_to  # noqa: E402
from pdf_boxes import drawings_of, moved, times  # noqa: E402
from run import read_paper  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def near(box, wanted, by=1.0):
    """Whether each side of the box is where it is wanted (a line drawn 0.5
    points wide reaches 0.25 points outside)."""
    return box is not None and all(abs(a - b) <= by for a, b in zip(box, wanted))


def prose(x, y, lines, words=9):
    """Lines of running text, the first at y."""
    text = "keepers of the old halls walked north before the winter came again and again"
    return [("text", x, y - 12 * k, 10, " ".join(text.split()[:words])) for k in range(lines)]


def paper(pages, **options):
    with tempfile.TemporaryDirectory() as d:
        make_layout_pdf(Path(d) / "a.pdf", pages, **options)
        return parse_paper(Path(d) / "a.pdf")


def figures(ops, **options):
    return paper([ops], **options)["figures"]


BODY = prose(72, 300, 12)
CAPTION = ("text", 100, 480, 8, "Figure 1. Plan of the halls.")
PLAN = ("rect", 100, 500, 200, 150)
PLAN_BOX = [100, 192, 300, 342]

# --- drawings that touch are one ---
def joined(*boxes):
    return pdf_tables.joined_drawings([list(b) for b in boxes], 612, 842)


got = joined((100, 100, 150, 150), (151, 100, 200, 150), (300, 100, 350, 150))
check("two boxes a point apart are one, a third far away is not", got == [[100, 100, 200, 150], [300, 100, 350, 150]], got)
got = joined((100, 100, 150, 150), (100, 153, 150, 200), (153, 100, 200, 150))
check("... three points apart they are not", len(got) == 3, got)
got = joined((300, 100, 350, 150), (100, 100, 150, 150), (100, 300, 350, 350), (150, 100, 300, 120), (340, 150, 350, 300))
check("... joined ones touch others in turn; one that is first in the file stays first", got == [[100, 100, 350, 350]], got)
got = joined((300, 100, 350, 150), (100, 400, 150, 450), (200, 100, 299, 150))
check("... in the order of the file, by the first of their boxes", got == [[200, 100, 350, 150], [100, 400, 150, 450]], got)

got = joined((100, 400, 110, 450), (105, 100, 300, 150), (200, 120, 210, 420))
check("... two that together reach a third one, which neither of them touches, are one with it", got == [[100, 100, 300, 450]], got)
got = joined((200, 100, 299, 150), (100, 400, 150, 450), (300, 100, 350, 150))
check("... also when the first in the file is the left one", got == [[200, 100, 350, 150], [100, 400, 150, 450]], got)

# --- a figure over its caption ---
got = paper([[PLAN, CAPTION] + BODY])
fig = got["figures"][0]
check("a figure has the box of the drawing over its caption", near(fig["bbox"], PLAN_BOX), fig)
# (the widths of the letters of Helvetica in "Figure 1. Plan of the halls." add up to 11.617 x its size)
check("its caption has a box of its own: 8 points high, from x = 100, on the line at 480",
      near(fig["caption_bbox"], [100, 354, 192.9, 364]), fig)
check("the size of each page", got["pages"] == [{"page": 1, "width": 612.0, "height": 842.0}], got["pages"])

# --- no guess ---
got = figures([CAPTION] + BODY)[0]
check("a caption without a drawing: no box, but that of the caption",
      got["bbox"] is None and near(got["caption_bbox"], [100, 354, 192.9, 364]), got)
got = figures([("rect", 100, 650, 200, 100)] + prose(72, 620, 8) + [CAPTION] + BODY)[0]
check("running text between a drawing and the caption: not its drawing", got["bbox"] is None, got)
got = figures([("raw", "q 1 1 1 rg 100 500 200 150 re f Q"), CAPTION] + BODY)[0]
check("a white rectangle on white paper is no drawing", got["bbox"] is None, got)
got = figures([("rect", 65, 520, 250, 195)] + prose(72, 700, 14) + [CAPTION] + BODY)[0]
check("the frame of running text is no figure", got["bbox"] is None, got)

# --- where the drawing stands ---
got = figures([CAPTION, ("rect", 100, 340, 200, 120)] + prose(72, 700, 12) + prose(72, 300, 12))[0]
check("a drawing under its caption, when there is none over it", near(got["bbox"], [100, 382, 300, 502]), got)
got = figures([("rect", 90, 460, 300, 200), ("raw", "q 0.8 0.2 0.2 rg 120 510 200 130 re f Q"), CAPTION] + BODY)[0]
check("a frame around the drawing and the caption is the figure", near(got["bbox"], [90, 182, 390, 382]), got)
got = figures([("text", 72, 600, 8, "Figure 1. Plan of the halls."), ("rect", 300, 480, 200, 180)] + BODY)[0]
check("a drawing beside its caption", near(got["bbox"], [300, 182, 500, 362]), got)
got = figures([("text", 72, 480, 8, "Figure 1. Plan."), ("rect", 145, 500, 200, 150)] + BODY)[0]
check("a drawing that starts a little to the right of a short caption", near(got["bbox"], [145, 192, 345, 342]), got)
two = paper([[("rect", 72, 600, 200, 120), ("text", 72, 585, 8, "Figure 1. Plan of the halls."),
              ("rect", 72, 420, 200, 120), ("text", 72, 405, 8, "Figure 2. Doors of the halls.")] + BODY])["figures"]
check("two figures under each other: each has the one over its caption",
      [near(f["bbox"], b) for f, b in zip(two, ([72, 122, 272, 242], [72, 302, 272, 422]))] == [True, True], two)
two = paper([[("text", 72, 730, 8, "Figure 1. Plan of the halls."), ("rect", 72, 600, 200, 120),
              ("text", 72, 585, 8, "Figure 2. Doors of the halls."), ("rect", 72, 455, 200, 120)] + BODY])["figures"]
check("... and with captions on top, the one under it",
      [near(f["bbox"], b) for f, b in zip(two, ([72, 122, 272, 242], [72, 267, 272, 387]))] == [True, True], two)

# --- several panels, and the words around them ---
got = figures([("rect", 100, 500, 100, 150), ("rect", 215, 500, 100, 150), CAPTION] + BODY)[0]
check("panels side by side are one figure", near(got["bbox"], [100, 192, 315, 342]), got)
got = figures([("rect", 100, 500, 100, 90), ("rect", 100, 660, 100, 90), CAPTION] + BODY)[0]
check("... and panels 70 points apart, of the same size", near(got["bbox"], [100, 92, 200, 342]), got)
got = figures([PLAN, ("rect", 100, 720, 40, 35), CAPTION] + BODY)[0]
check("... but no small mark 70 points above", near(got["bbox"], PLAN_BOX), got)
got = figures([PLAN, ("text", 70, 570, 8, "Doors"), CAPTION] + BODY)[0]
check("the name of an axis beside the drawing is in the box", near(got["bbox"], [70, 192, 300, 342]), got)
column = prose(330, 720, 34, 7) + [("text", 330, 312, 10, "the door.")]
got = figures([("rect", 72, 500, 235, 150), ("text", 72, 480, 8, "Figure 1. Plan of the halls.")]
              + prose(72, 450, 24, 7) + column)[0]
check("the text of the next column is not", near(got["bbox"], [72, 192, 307, 342]), got)

got = figures(prose(100, 688, 1) + prose(100, 676, 1) + [("text", 100, 664, 10, "the door."), PLAN, CAPTION] + BODY)[0]
check("... nor the short last line of the text over the drawing", near(got["bbox"], PLAN_BOX), got)
wide = ("text", 200, 662, 8, "Doors and lamps of the halls in the north and in the south")
got = figures([PLAN, wide, CAPTION] + BODY)[0]
check("the name of a panel that is wider than the drawing: its letters add up to 25.347 x its size",
      near(got["bbox"], [100, 173, 402.8, 342]), got)
got = figures([PLAN, wide, CAPTION] + BODY + prose(330, 640, 26, 6))[0]
check("... not when the box would then hold text of the next column", near(got["bbox"], PLAN_BOX), got)
rows = [("text", x, 620 - 14 * k, 9, t) for k in range(22) for x, t in ((330, f"Hall {k}"), (420, str(10 + k)), (500, str(40 + k)))]
got = paper([[PLAN, wide, CAPTION, ("text", 330, 640, 9, "Table 1. Keepers by hall.")] + rows + prose(72, 270, 10)])
check("... nor the caption of a table beside it", len(got["tables"][0]["cells"]) == 66
      and near(got["figures"][0]["bbox"], PLAN_BOX), got["figures"])
got = figures([PLAN, ("rect", 100, 690, 200, 60)] + prose(100, 672, 1) + [CAPTION] + BODY)[0]
check("a drawing on the other side of running text is no panel", near(got["bbox"], PLAN_BOX), got)
got = figures([("rect", 100, 485, 200, 165), CAPTION] + BODY)[0]
check("a drawing whose edge reaches over its caption", near(got["bbox"], [100, 192, 300, 357]), got)
three = paper([[("rect", 72, 640, 200, 100), ("text", 72, 625, 8, "Figure 1. Plan of the halls."),
                ("rect", 72, 480, 200, 100), ("text", 72, 465, 8, "Figure 2. Doors of the halls."),
                ("text", 330, 730, 8, "Figure 3. Lamps of the halls."), ("rect", 330, 600, 200, 100)] + BODY])["figures"]
check("a caption with its drawing on the other side than those of the page",
      [near(f["bbox"], b) for f, b in zip(three, ([72, 102, 272, 202], [72, 262, 272, 362], [330, 142, 530, 242]))]
      == [True] * 3, three)

# --- the page ---
got = paper([[PLAN, CAPTION] + BODY], page_keys="/CropBox [50 100 562 802]")
check("a page that is cut: from the corner of what is shown",
      got["pages"][0] == {"page": 1, "width": 512.0, "height": 702.0}
      and near(got["figures"][0]["bbox"], [50, 152, 250, 302]), (got["pages"], got["figures"]))
got = paper([[PLAN, CAPTION] + BODY], page_keys="/Rotate 180")
check("a page that is shown turned round: as it is shown", near(got["figures"][0]["bbox"], [312, 500, 512, 650]),
      got["figures"])
# a quarter to the right: from the left as far as it was from below, from the top as far as it was from the left;
# to the left: 842 - y from the left, 612 - x from the top
for turn, size, box in ((90, (842.0, 612.0), [500, 100, 650, 300]), (270, (842.0, 612.0), [192, 312, 342, 512])):
    got = paper([[PLAN, CAPTION] + BODY], page_keys=f"/Rotate {turn}")
    check(f"a page that is shown turned by {turn} degrees", [(p["width"], p["height"]) for p in got["pages"]] == [size]
          and near(got["figures"][0]["bbox"], box), (got["pages"], got["figures"]))
got = paper([[("raw", "q 200 0 0 150 100 500 cm BI /W 2 /H 2 /CS /G /BPC 8 ID \x10\x40\x50\x20 EI Q"), CAPTION] + BODY])
check("a figure that is a picture", near(got["figures"][0]["bbox"], PLAN_BOX), got["figures"])
got = paper([[("raw", "q 0.5 0 0 0.5 100 500 cm /Fm Do Q"), CAPTION] + BODY], form="0 0 400 300 re S 40 40 90 90 re S")
check("a drawing in a page within the page, at half its size", near(got["figures"][0]["bbox"], PLAN_BOX),
      got["figures"])
check("the matrix of a form in a moved form: first its own, then that of the other",
      times((2, 0, 0, 2, 0, 0), (1, 0, 0, 1, 10, 20)) == (2, 0, 0, 2, 10, 20)
      and times((1, 0, 0, 1, 10, 20), (2, 0, 0, 2, 0, 0)) == (2, 0, 0, 2, 20, 40))
check("a box turned by a quarter", moved([0, 0, 30, 10], (0, 1, -1, 0, 0, 0)) == [-10, 0, 0, 30])

# --- tables ---
# (the letters of "Table 1. Keepers by hall." add up to 11.061 x their size)
cells = [("text", 80, 600, 9, "Hall"), ("text", 200, 600, 9, "Keepers"), ("text", 300, 600, 9, "Lamps")]
for k, name in enumerate(("North", "South", "East")):
    cells += [("text", 80, 580 - 14 * k, 9, name), ("text", 200, 580 - 14 * k, 9, str(12 + k)),
              ("text", 300, 580 - 14 * k, 9, str(30 + k))]
rules = [("rect", 72, y, 300, 0.1) for y in (612, 594, 545)]
got = paper([[("text", 72, 625, 9, "Table 1. Keepers by hall.")] + rules + cells + BODY])
tab = got["tables"][0]
check("a table: its lines and the rules above and under them, without the caption",
      len(tab["cells"]) == 12 and near(tab["bbox"], [72, 230, 372, 297])
      and near(tab["caption_bbox"], [72, 208.5, 171.6, 219]), tab)
got = paper([[("text", 100, 665, 9, "Table 1. Keepers by hall."), PLAN] + BODY])["tables"][0]
check("a table that is a picture: no cells, and the box of the picture",
      got["cells"] == [] and near(got["bbox"], PLAN_BOX), got)

# --- drawings_of ---
body = [(0, 0, 200, 50)]
check("a caption that the file has twice in one place: both have the drawing",
      drawings_of([(0, 80, 100, 90), (1, 81, 99, 89)], [(0, 100, 100, 200)], body, 10) == [[0], [0]])
got = drawings_of([(0, 80, 30, 90), (1, 81, 99, 91)], [(0, 100, 100, 200)], body, 10)
check("... also when one of the two is only the label", got == [[0], [0]], got)
check("a drawing goes to one caption only",
      drawings_of([(0, 80, 100, 90), (110, 80, 200, 90)], [(0, 95, 200, 200)], [], 10) == [[0], []])
check("one drawing over and one under a single caption: the one over it",
      drawings_of([(0, 80, 100, 90)], [(0, 95, 100, 200), (0, 10, 100, 40)], [(0, 41, 100, 60)], 10) == [[0]])
check("... or under it, for a table",
      drawings_of([(0, 180, 100, 190)], [(0, 230, 100, 300), (0, 70, 100, 140)],
                  [], 10, True)[0][0] == 1)

# (two captions side by side; the first has its drawing over it, and touches that of the second, under both)
got = drawings_of([(0, 300, 100, 310), (110, 300, 210, 310)], [(0, 320, 100, 420), (40, 200, 210, 280)], [], 10)
check("a caption that has its drawing takes none from the next caption", got == [[0], [1]], got)
got = drawings_of([(0, 80, 100, 90), (110, 84, 200, 94)], [(0, 95, 200, 200)], [], 10)
check("of two captions under one drawing the nearer one has it", got == [[], [0]], got)

# --- captions between ---
got = figures([PLAN, ("text", 100, 485, 8, "Figure 1. Plan of the halls."), ("text", 100, 468, 12, "A")] + BODY)[0]
check("a letter under the caption is not in the box of the figure over it", near(got["bbox"], PLAN_BOX), got)


# --- a page with tables and figures turned sideways ---
def up(x, y, size, text):
    """Text that runs up the page from (x, y)."""
    return ("raw", f"BT /F1 {size} Tf 0 1 -1 0 {x} {y} Tm ({text}) Tj ET")


# (the lines of the table stand at x = 125 to 200, its rules at 112, 131 and 206)
side = [up(105, 100, 9, "Table 1. Keepers by hall.")] + [("rect", x, 95, 0.1, 300) for x in (112, 131, 206)]
for k, row in enumerate((("Hall", "Keepers", "Lamps"), ("North", "12", "30"), ("South", "13", "31"), ("East", "14", "32"), ("West", "15", "33"))):
    side += [up(125 + 18 * k + (k > 0) * 3, y, 9, text) for y, text in zip((100, 220, 320), row)]
tab = paper([side + prose(300, 700, 30, 7)])["tables"][0]
check("a table that runs up the page: with the rules beside it on the page",
      len(tab["cells"]) == 15 and near(tab["bbox"], [112, 842 - 395, 206, 842 - 95]), tab)
got = paper([[("rect", 100, 560, 200, 150), ("text", 100, 545, 8, "Figure 1. Plan of the halls."), ("rect", 191, 100, 100, 200),
              up(306, 100, 8, "Figure 2. Doors of the halls."), ("rect", 72, 100, 100, 200), up(187, 100, 8, "Figure 3. Lamps of the halls.")] + prose(330, 700, 20, 7)])["figures"]
check("figures upright and turned on one page: each has its own drawing",
      [near(f["bbox"], b) for f, b in zip(sorted(got, key=lambda f: f["label"]), ([100, 132, 300, 282], [191, 542, 291, 742],
                                                                                 [72, 542, 172, 742]))] == [True] * 3, got)

# --- what does not depend on the boxes ---
with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "a.pdf"
    make_layout_pdf(f, [[PLAN, CAPTION, ("text", 72, 720, 9, "Table 1. Keepers by hall.")] + BODY])
    without, with_boxes = [], []
    check("the text and the tables are the same with and without boxes",
          read_paper(f, tables=without) == read_paper(f, tables=with_boxes, boxes={}) and without == with_boxes)
    kept = pdf_tables.FloatFinder.find_boxes
    pdf_tables.FloatFinder.find_boxes = lambda self: 1 / 0
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            broken = parse_paper(f)
    finally:
        pdf_tables.FloatFinder.find_boxes = kept
    whole = parse_paper(f)
    check("an error in finding the boxes: the paper is read all the same, without them",
          broken["figures"][0]["bbox"] is None and broken["sections"] == whole["sections"]
          and broken["figures"][0]["caption"] == whole["figures"][0]["caption"], broken["figures"])
    check("... and it is named in the notes on the reading", "ZeroDivisionError" in " ".join(broken["reading"]["notes"]),
          broken["reading"])
    pdf_tables.FloatFinder.find_boxes = lambda self: 1 / 0
    try:
        notes = {}
        read_paper(f, tables=[], quality=notes)
    finally:
        pdf_tables.FloatFinder.find_boxes = kept
    check("boxes are looked for only when asked for", not notes.get("table_errors"), notes)
    pdf_tables.FloatFinder.find_boxes = lambda self: 1 / 0
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            rows = [parse_to(f, "a", Path(d) / f"a.{form}", form) for form in ("md", "json")]
    finally:
        pdf_tables.FloatFinder.find_boxes = kept
    check("Markdown does without them: an error in finding them is not in its notes",
          ["ZeroDivisionError" in row["reading_notes"] for row in rows] == [False, True]
          and "ZeroDivisionError" not in (Path(d) / "a.md").read_text(encoding="utf-8"), rows)
    check("Markdown has no boxes", "192" not in markdown(whole) and "Plan of the halls" in markdown(whole))
    x = Path(d) / "a.xml"
    x.write_text("<article><body><sec><title>Methods</title><p>We counted.</p><fig><label>Figure 1</label>"
                 "<caption><p>Plan.</p></caption></fig></sec></body></article>", encoding="utf-8")
    got = parse_paper(x)
    check("XML has no pages: no sizes and no boxes",
          got["pages"] == [] and got["figures"][0]["bbox"] is None and got["figures"][0]["caption_bbox"] is None, got)

print(f"{sum(checks)}/{len(checks)} ok")
sys.exit(0 if all(checks) else 1)
