"""Test citations from a PDF's internal links (pdf_reading.link_citations)
with made-up PDFs."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from make_pdf import make_layout_pdf  # noqa: E402
from matcher import load_profile  # noqa: E402
from pdf_links import (_agrees_with_entry, link_numbers, name_number, place_links,  # noqa: E402
                       read_links, resolve_targets)
from pdf_doc import PdfDoc, opened  # noqa: E402
from pdf_quality import text_quality  # noqa: E402
from pdf_headings import outline_titles  # noqa: E402
from pdf_text import extract_sentences, read_pages_and_floats  # noqa: E402
from run import run  # noqa: E402

checks = []


def raises(f):
    try:
        f()
    except Exception:                       # noqa: BLE001
        return True
    return False


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


# Destination names and link texts
for name, number in [("link_CR12", 12), ("bmk_R3", 3), ("Rpone.0127359.ref001", 1),
                     ("bibCIT0007", 7), ("cite.B1-journal-04-00032", 1), ("cite.bib41", 41),
                     ("r55", 55), ("0a1b9333-17ab.indd:R7:1961", 7), ("table.1f", None),
                     ("chapter3", None), ("sub2", None)]:
    check(f"number in destination name {name!r}", name_number(name) == number, name_number(name))
for text, numbers in [("12", {12}), ("[3–5]", {3, 4, 5}), ("7 8", {7, 8}), ("[1", {1}),
                      ("Table 1", set()), ("a", set())]:
    check(f"numbers in link text {text!r}", link_numbers(text) == numbers, link_numbers(text))

check("an author in capitals agrees with the entry",
      _agrees_with_entry("THOMAS J, 2008", "Thomas J, Harden A. Methods. 2008."))
check("a link to no page (dest_page 0) is left out",
      resolve_targets([dict(name="ref1", text="1", dest_page=0, dest_x=None, dest_y=None)],
                      [], True) == {})

PROSE = ["The review followed the steps of a qualitative evidence synthesis and the",
         "two reviewers read every included paper in full before the analysis began.",
         "They met each week to compare their notes and to agree on the next steps.",
         "All disagreements were settled by talking them through with a third person."]


def paper(cite_x, link_text, name, dests, entries, author_year=False):
    """Two pages: Methods with one citation that has a link, then the
    reference list. The citation is written with a space before it, so
    the number patterns do not see it."""
    page1 = [("text", 72, 770, 14, "Methods", "bold")]
    y = 740
    for line in PROSE:
        page1.append(("text", 72, y, 10, line))
        y -= 14
    page1 += [("text", 72, y, 10, "We report the study as the guideline asks"),
              ("text", cite_x, y, 10, link_text),
              ("text", cite_x + 6 * len(link_text) + 6, y, 10, "and as agreed by the team."),
              ("link", cite_x - 1, y - 2, cite_x + 6 * len(link_text), y + 9, name)]
    y -= 14
    for line in PROSE:
        page1.append(("text", 72, y, 10, line))
        y -= 14
    page2 = [("text", 72, 770, 14, "References", "bold")]
    y = 740
    for k, entry in enumerate(entries, 1):
        page2.append(("text", 72, y, 10, entry))
        y -= 20
    return [page1, page2]


NUMBERED = [f"{k}. Doe J{k}. A study of reviews number {k}. Med J 2019;{k}:1-2." for k in (1, 2)]
NUMBERED += ["3. Tong A, Sainsbury P, Craig J. Consolidated criteria for reporting "
             "qualitative research. Int J Qual Health Care 2007;19:349-57."]
NUMBERED += [f"{k}. Roe R{k}. Another study number {k}. Med J 2018;{k}:3-4." for k in (4, 5, 6)]

profile = load_profile(ROOT / "config/profiles/thematic_synthesis.yaml")
on = dict(profile, pdf_reading={"link_citations": True})


def coreq_rows(path, prof):
    _, hits = run(prof, path, all_parts=True)
    return [h for h in hits if h["item"] == "COREQ" and h["part"] != "references"]


with tempfile.TemporaryDirectory() as tmp:
    # Numbered list: "guideline 3 and" is a citation only the link shows
    good = Path(tmp) / "numbered.pdf"
    make_layout_pdf(good, paper(330, "3", "link_CR3", None, NUMBERED),
                    dests={"link_CR3": (1, None, None)})
    links, _ = read_links(good)
    check("read_links: the link's text, page, name and destination page",
          [(ln["text"], ln["page"], ln["name"], ln["dest_page"]) for ln in links]
          == [("3", 1, "link_CR3", 2)], links)
    # One open PDF shared by the readers (pdf_doc): the same output as paths
    with PdfDoc(good) as doc:
        shared, shared_lines = read_links(doc)
        check("pdf_doc: read_links of an open PdfDoc equals that of the path",
              shared == links, shared)
        check("pdf_doc: the page lines are read once and shared",
              shared_lines[0] is doc.lines(0) and read_links(doc)[1][0] is doc.lines(0))
        check("pdf_doc: text_quality and the layout give the same from a PdfDoc",
              text_quality(doc) == text_quality(good)
              and read_pages_and_floats(doc)[0] == read_pages_and_floats(good)[0])
    marked = Path(tmp) / "bookmarks.pdf"
    make_layout_pdf(marked, [[("text", 72, 700, 10, f"Page {k}")] for k in (1, 2, 3)],
                    outline=[("2.1 Study (design)", 1), ("Results", 2), ("Results", 0), ("Extra", None), ("No", 0)])
    titles = {"21studydesign": {2}, "studydesign": {2}, "results": {1, 3}, "extra": set()}
    with PdfDoc(marked) as doc:
        check("pdf_doc: outline_titles of a PdfDoc: the bookmarks and their pages; not a title of two letters",
              (outline_titles(doc), outline_titles(marked), outline_titles(good)) == (titles, titles, {}), outline_titles(doc))
    make_layout_pdf(Path(tmp) / "actions.pdf", [
        [("text", 72, 700, 10, "See [3] and the web page."), ("link", 90, 695, 104, 712, {"page": 1, "x": 70, "y": 650}),
         ("link", 130, 695, 170, 712, {"uri": "https://example.org/a"})], [("text", 72, 700, 10, "3. A book.")]])
    links, _ = read_links(Path(tmp) / "actions.pdf")
    check("read_links: a link with an action that goes to a point is one, a link to the web is not",
          [(ln["text"], ln["name"], ln["dest_page"], ln["dest_x"], ln["dest_y"]) for ln in links] == [("[3]", "", 2, 70, 650)], links)
    with opened(good) as doc:
        pass
    check("pdf_doc: opened(path) closes the document it opened",
          raises(lambda: doc.pdf[0]), doc)
    with PdfDoc(good) as outer:
        with opened(outer) as doc:
            pass
        check("pdf_doc: opened(PdfDoc) leaves it open",
              doc is outer and not raises(lambda: outer.pdf[0]))
    quality = {}
    check("extract_sentences: the same sentences with the text checks asked for",
          extract_sentences(good, quality=quality) == extract_sentences(good)
          and quality == {"about": {"title": "", "doi": "", "year": "", "journal": ""},
                          "text": text_quality(good)}, quality)
    check("off by default: no row from the link", not coreq_rows(good, profile),
          coreq_rows(good, profile))
    rows = coreq_rows(good, on)
    check("link_citations: the linked number cites COREQ (rule pdf_link:3)",
          [(r["rule"], r["match"], r["part"]) for r in rows] == [("pdf_link:3", "[3]", "methods")],
          rows)
    # A paper whose link names do not agree with their text: links not used
    bad = Path(tmp) / "disagree.pdf"
    make_layout_pdf(bad, paper(330, "3", "link_CR4", None, NUMBERED),
                    dests={"link_CR4": (1, None, None)})
    check("names that disagree with the link text: links left out", not coreq_rows(bad, on),
          coreq_rows(bad, on))
    # Author-year list: the destination's point gives the entry
    entries = ["Doe J (2019) A study of reviews. Med J 1:1-2.",
               "Tong A, Sainsbury P, Craig J (2007) Consolidated criteria for reporting "
               "qualitative research. Int J Qual Health Care 19:349-57.",
               "Roe R (2018) Another study. Med J 2:3-4."]
    ay = Path(tmp) / "author_year.pdf"
    make_layout_pdf(ay, paper(300, "(Tong, 2007)", "cite.bib2", None, entries),
                    dests={"cite.bib2": (1, 72, 730)})
    rows = coreq_rows(ay, on)
    check("author-year: the link to the entry at its point cites COREQ (pdf_link:cite.bib2)",
          [(r["rule"], r["match"]) for r in rows] == [("pdf_link:cite.bib2", "(Tong, 2007)")], rows)
    wrong = Path(tmp) / "author_year_wrong.pdf"
    make_layout_pdf(wrong, paper(300, "(Tong, 2007)", "cite.bib2", None, entries),
                    dests={"cite.bib2": (1, 72, 750)})
    check("author-year: a point on another entry (Doe 2019) disagrees: no row",
          not coreq_rows(wrong, on), coreq_rows(wrong, on))

# place_links: the cite's offset and label are the citation as the
# sentence has it, brackets included, so offset + len(label) is its end
# (review 8: the offset was that of the first letter or digit)
sentence = "We followed COREQ [12] and the guide (Tong,  2007) closely."
links = [dict(name="a", text="[12]", page=1, before="We followed COREQ", after="and the"),
         dict(name="b", text="(Tong, 2007)", page=1, before="and the guide", after="closely")]
placed = place_links([dict(page=1, sentence=sentence, is_heading=False, part="methods")], links, {"a": 1, "b": 1})[0]
spans = [(c[0], c[1], sentence[c[2]:c[2] + len(c[1])]) for c in placed.get("link_cites", [])]
check("place_links: offset and label span the citation, brackets included",
      spans == [("a", "[12]", "[12]"), ("b", "(Tong,  2007)", "(Tong,  2007)")], spans)

# Numbered references whose destination names carry other numbers (an
# id one or two off): the entries at the points are used instead
from pdf_lines import Line  # noqa: E402


def ref_line(text, y):
    return Line([(ch, 72 + 5 * k, y, 77 + 5 * k, y + 10, k) for k, ch in enumerate(text)])


entries = [ref_line(f"{n}. Author{n} J. A made-up study number {n}. 2020.", 700 - 14 * n)
           for n in range(1, 4)]
off_by_two = [dict(name=f"bib_cr{n + 2}", text=str(n), dest_page=1, dest_x=72.0,
                   dest_y=712.0 - 14 * n) for n in range(1, 4)]
got = resolve_targets(off_by_two, [entries], True)
check("numbered list, names off by two: the entries at the points",
      sorted(got) == ["bib_cr3", "bib_cr4", "bib_cr5"]
      and got["bib_cr3"][0] == "entry" and got["bib_cr3"][1].startswith("1. Author1"), got)

# the text in a link's box: the characters whose middle is in it
from types import SimpleNamespace  # noqa: E402
from pdf_lines import Line  # noqa: E402
from pdf_links import _text_in  # noqa: E402


def in_box(left, bottom, right, top):
    """(before, text, after) in the box, on two lines of letters 5 wide and
    10 high from x = 50: "as shown in [12]" at y 700 and "and in [3] too" at y 680."""
    lines = [Line([(ch, 50 + 5 * k, y, 55 + 5 * k, y + 10, k) for k, ch in enumerate(text)])
             for y, text in ((700, "as shown in [12]"), (680, "and in [3] too"))]
    got = _text_in(lines, SimpleNamespace(left=left, bottom=bottom, right=right, top=top))
    return got and (got["before"], got["text"], got["after"])


_got = in_box(109, 699, 131, 711)
check("the text in a link's box, also when the box is a little larger than the line",
      _got == ("as shown in ", "[12]", " and in [3] too"), _got)
_got = in_box(84, 691, 101, 679)
check("... on the second line, in a box stored upside down", _got == ("as shown in [12] and in ", "[3]", " too"), _got)
_got = [in_box(200, 699, 220, 711), in_box(10, 699, 40, 711), in_box(84, 692, 101, 698)]
check("... none beside or between the lines", _got == [None] * 3, _got)

# a ligature before the citation, and mathematical letters: the sentence has them as plain letters
for _name, _before, _sentence in (("joined letters", "The rise was signi\ufb01cant", "The rise was significant [12] in towns."),
                                  ("... a private sign for them", "The rise was signi\ue103cant", "The rise was significant [12] in towns."),
                                  ("... mathematical letters", "the size \U0001d45b", "We saw the size n [12] in towns.")):
    _placed = place_links([dict(page=1, sentence=_sentence, is_heading=False, part="methods")],
                          [dict(name="a", text="[12]", page=1, before=_before, after="in towns")], {"a": 1})[0].get("link_cites", [])
    check(f"place_links: {_name} before a citation", [(c[1], c[2]) for c in _placed] == [("[12]", _sentence.index("["))], _placed)

print(f"\n{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
