"""Test src/pdf_places.py (where evidence sentences stand in a PDF) and
what export_json.py and the viewer do with it, on made-up PDFs."""
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
import export_json  # noqa: E402
from export_json import SCHEMA_VERSION, html_page  # noqa: E402
from make_pdf import make_layout_pdf  # noqa: E402
from pdf_doc import PdfDoc  # noqa: E402
from pdf_places import Finder, add_places, letters  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def run(*args, cwd=None):
    r = subprocess.run([sys.executable] + [str(a) for a in args], capture_output=True, cwd=cwd,
                       text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout + r.stderr


def text(x, y, words):
    return ("text", x, y, 10, words)


def marked(place, x, y, width=612, height=842):
    """The boxes of a place that the point x, y (from the bottom left, as in a PDF) is in."""
    return [b for b in place["boxes"] if b[0] <= x / width <= b[2] and b[1] <= 1 - y / height <= b[3]]


def look(ops, sentence, page=1, before="", after="", **more):
    """Finder.places of a sentence in a PDF with these pages."""
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "p.pdf", ops, **more)
        with PdfDoc(Path(tmp) / "p.pdf") as doc:
            return Finder(doc).places(sentence, page, before, after)


check("letters: small, without accents and marks, joined letters apart",
      letters("Caf\u00e9 \ufb01ve-2.")[0] == "cafefive2", letters("Caf\u00e9 \ufb01ve-2."))
check("... a Greek letter is one also when the font gives a sign like it",
      letters("\u2206T 5 \u00b5m")[0] == letters("\u0394T 5 \u03bcm")[0] == "\u03b4t5\u03bcm", letters("\u2206T 5 \u00b5m"))

# one sentence in two lines, the first with others, a word cut at the line end
_two = [text(72, 700, "We looked at tea. The codes were made by two of the re-"), text(72, 686, "searchers in one room. They had cake.")]
_got = look([_two], "The codes were made by two of the researchers in one room.")
check("a sentence in two lines has a box for each", len(_got) == 1 and _got[0]["page"] == 1 and len(_got[0]["boxes"]) == 2, _got)
check("... on its words, not on those before and after",
      len(marked(_got[0], 200, 703)) == 1 and len(marked(_got[0], 100, 689)) == 1
      and not marked(_got[0], 100, 703) and not marked(_got[0], 230, 689), _got)
check("... as shares of the page", all(0 < b[0] < b[2] < 1 and 0 < b[1] < b[3] < 1 for b in _got[0]["boxes"]), _got)

_got = look([[text(72, 700, "The codes were"), text(330, 700, "made by two people.")]], "The codes were made by two people.")
check("a sentence that goes on in the next column, at the same height: two boxes",
      len(_got[0]["boxes"]) == 2 and not marked(_got[0], 250, 703), _got)
_got = look([[text(72, 700, "The codes were"), text(144, 686, "made by two people.")]], "The codes were made by two people.")
check("... and in a line that starts under the end of the one before",
      len(_got[0]["boxes"]) == 2 and not marked(_got[0], 200, 703), _got)

# a footnote stands within the sentence, and its last words are on the page before it too
_got = look([[text(72, 760, "made by two people in the hall"), text(72, 700, "The codes of all the letters were"),
              text(72, 600, "1 The hall is old."), text(72, 500, "made by two people in the hall.")]],
            "The codes of all the letters were made by two people in the hall.")
check("a sentence in pieces: the later ones follow the first", len(_got) == 1 and marked(_got[0], 100, 703)
      and marked(_got[0], 100, 503) and not marked(_got[0], 100, 763) and not marked(_got[0], 100, 603), _got)

# its first words stand by themselves further up too: the longer piece says where it is
_got = look([[text(72, 760, "The quality of the letters"), text(72, 700, "The quality of the letters was not known to"),
              text(72, 600, "1 The hall is old."), text(72, 500, "the two people who read them in the hall.")]],
            "The quality of the letters was not known to the two people who read them in the hall.")
check("a sentence in pieces: the longest piece first, so that its first words are not found elsewhere", len(_got) == 1
      and marked(_got[0], 100, 703) and marked(_got[0], 100, 503) and not marked(_got[0], 100, 763), _got)
_got = look([[text(72, 700, "Three people read"), text(72, 600, "1 The hall is old."), text(72, 500, "all of the letters that were left in the hall.")]],
            "Three people read all of the letters that were left in the hall.")
check("... then what is before it", len(_got) == 1 and marked(_got[0], 100, 703) and marked(_got[0], 100, 503) and not marked(_got[0], 100, 603), _got)
_got = look([[text(72, 700, "All letters were read twice by the participants [*] who lived in the town and had"),
              text(72, 600, "1 The hall is old."), text(72, 500, "never met before.")],
             [text(72, 700, "The participants of tea."), text(72, 600, "Other words.")]],
            "All letters were read twice by the participants of the study who lived in the town and had never met before.")
check("... and words on the next page do not end the search on this one", [p["page"] for p in _got] == [1]
      and marked(_got[0], 100, 703) and marked(_got[0], 400, 703) and marked(_got[0], 100, 503), _got)

# the same words three times on a page
_three = [[text(72, 700, "Contents"), text(72, 686, "Funding"), text(72, 600, "Fundings are listed here."),
           text(72, 500, "Tea was free."), text(72, 486, "Funding"), text(72, 472, "The town paid for the cups.")]]
_got = look(_three, "Funding", before="Tea was free.", after="The town paid for the cups.")
check("words that stand there more than once: the place with the same text around it",
      len(_got) == 1 and len(_got[0]["boxes"]) == 1 and marked(_got[0], 80, 489), _got)
_got = look([_three[0][2:3] + _three[0][4:5]], "Funding")
check("... and not within a longer word", marked(_got[0], 80, 489) and not marked(_got[0], 80, 603), _got)
_got = look([[text(72, 700, "Funding"), text(72, 500, "Funding")]], "Funding")
check("... else the first", marked(_got[0], 80, 703) and not marked(_got[0], 80, 503), _got)

# a sentence that goes on in the next page, under a page header
_pages = [[text(72, 700, "All of the letters were read by two people who had"), text(72, 60, "A note at the foot of the page.")],
          [text(72, 800, "Journal of made-up tea studies"), text(72, 700, "never met before that day. Then they went home.")]]
_got = look(_pages, "All of the letters were read by two people who had never met before that day.")
check("a sentence over two pages has a place on each", [p["page"] for p in _got] == [1, 2], _got)
check("... without the foot of one and the head of the other",
      marked(_got[0], 100, 703) and marked(_got[1], 100, 703) and not marked(_got[0], 100, 63)
      and not marked(_got[1], 100, 803) and not marked(_got[1], 250, 703), _got)
check("a sentence that is not there has no place",
      look(_pages, "A quite different sentence about something else entirely.") == [])
check("... nor one of which only a few words are there",
      look(_pages, "All of the letters were burnt in the yard behind the old house on the hill last winter.") == [])
check("a page that the PDF does not have", look(_pages, "All of the letters", page=9) == [])
check("a sentence without letters", look(_pages, "...") == [])

# a turned page is shown as wide as it was high: 842 by 612
_got = look([[text(72, 700, "The codes were made here.")]], "The codes were made here.", page_keys="/Rotate 90")
check("on a turned page the box stands where the text is shown",
      len(_got[0]["boxes"]) == 1 and _got[0]["boxes"][0][3] - _got[0]["boxes"][0][1] > 0.15
      and marked(_got[0], 703, 612 - 80, 842, 612), _got)
_got = look([[text(72, 700, "The codes were made here.")]], "The codes were made here.", page_keys="/CropBox [50 400 350 800]")
check("a page cut at its edges: shares of what is shown", marked(_got[0], 80 - 50, 703 - 400, 300, 400), _got)
_got = look([[text(72, 700, "The codes were made here.")]], "The codes were made here.", page_keys="/CropBox [300 100 600 800]")
check("text outside the page as it is shown has no place", _got == [], _got)

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "in" / "deep").mkdir(parents=True)
    pdf = tmp / "in" / "deep" / "one.pdf"
    said = "The authors declare no competing interests."
    make_layout_pdf(pdf, [[("text", 72, 700, 14, "Methods"), text(72, 680, "We drank tea with ten people in one town."),
                           ("text", 72, 640, 14, "Competing interests"), text(72, 620, said)]])
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    (tmp / "in" / "two.xml").write_text(
        "<article><body><sec><title>Competing interests</title><p>None declared.</p></sec></body></article>", encoding="utf-8")
    entry = dict(sentence=said, page="1", context_before="", context_after="")
    check("add_places: the first path with this very file",
          add_places([tmp / "gone.pdf", tmp / "in" / "two.xml", pdf], sha, [entry]) == pdf and len(entry["places"]) == 1, entry)
    check("... none when the file is another now", add_places([pdf], "0" * 64, [entry]) is None)

    cli = ROOT / "src" / "cli.py"
    code, out = run(cli, "batch", "transparency", "in", "--recursive", "--out", "out", cwd=tmp)
    code, out = run(cli, "export", "out", "--out", "r.json", "--html", "r.html", cwd=tmp)
    data = json.loads((tmp / "r.json").read_text(encoding="utf-8")) if code == 0 else {}
    papers = {p["id"]: p for p in data.get("papers", [])}
    check("export: a PDF and an XML paper", sorted(papers) == ["one", "two"] and "Warning" not in out, out)
    evidence = {e["sentence"]: e for e in papers["one"]["evidence"]}
    check("the evidence of the PDF has its place",
          said in evidence and evidence[said]["places"][0]["page"] == 1 and marked(evidence[said]["places"][0], 100, 623), evidence)
    check("... that of the XML none", papers["two"]["evidence"] and all(e["places"] == [] for e in papers["two"]["evidence"]))
    check("the file is given by its name, SHA-256 and size, not its folder",
          (papers["one"]["file"], papers["one"]["file_sha256"], papers["one"]["file_size"]) == ("one.pdf", sha, pdf.stat().st_size)
          and papers["two"]["file"] == "two.xml" and "deep" not in (tmp / "r.json").read_text(encoding="utf-8"), papers["one"])
    page = (tmp / "r.html").read_text(encoding="utf-8")
    inside = dict(re.findall(r'<script id="([^"]+)" type="application/json">(.*?)</script>', page))
    js = {name: (ROOT / "viewer" / "pdfjs" / name).read_text(encoding="utf-8") for name in ("pdf.min.js", "pdf.worker.min.js")}
    check("the page holds the data and PDF.js, unchanged",
          json.loads(inside["embedded-data"]) == data and all(json.loads(inside[name]) == code for name, code in js.items()))
    check("... but not the PDF.js of a run without PDFs",
          "pdf.worker.min.js\" type" not in html_page({"papers": [papers["two"]]}))

    # a row of a supplement has a page of the supplement, not of the paper
    make_layout_pdf(tmp / "three.pdf", [[("text", 72, 700, 14, "Methods"),
                                         text(72, 680, "S1 Table. PRISMA 2020 checklist of the review.")]])
    code, out = run(cli, "batch", ROOT / "tests/profiles/thematic_synthesis.yaml", "three.pdf", "--out", "out3", cwd=tmp)
    with open(tmp / "out3" / "hits" / "three.csv", encoding="utf-8-sig", newline="") as f:
        rows = [dict(r, file="s1.pdf", supplement_cue="yes", part="supplement") for r in csv.DictReader(f)]
    (tmp / "out3" / "supplement_hits").mkdir()
    with open(tmp / "out3" / "supplement_hits" / "three.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    code, out = run(cli, "export", "out3", "--out", "s.json", cwd=tmp)
    kinds = {(e["part"] == "supplement", bool(e["places"]))
             for e in json.loads((tmp / "s.json").read_text(encoding="utf-8"))["papers"][0]["evidence"]}
    check("evidence of a supplement has no place in the paper", kinds == {(False, True), (True, False)}, (kinds, out))

    # a file that is no PDF among the papers
    (tmp / "mixed").mkdir()
    (tmp / "mixed" / "broken.pdf").write_bytes(b"%PDF-1.4 not really")
    (tmp / "three.pdf").rename(tmp / "mixed" / "three.pdf")
    code, out = run(cli, "batch", ROOT / "tests/profiles/thematic_synthesis.yaml", "mixed", "--out", "out4", cwd=tmp)
    code, out = run(cli, "export", "out4", "--out", "m.json", cwd=tmp)
    mixed = {p["id"]: p for p in json.loads((tmp / "m.json").read_text(encoding="utf-8"))["papers"]} if code == 0 else {}
    check("export: a PDF that batch could not read does not stop the others", code == 0 and mixed["broken"]["error"] != ""
          and mixed["broken"]["evidence"] == [] and mixed["three"]["evidence"][0]["places"] != [], out)

    # the folder of the papers was moved
    (tmp / "in").rename(tmp / "moved")
    code, out = run(cli, "export", "out", "--out", "gone.json", cwd=tmp)
    gone = json.loads((tmp / "gone.json").read_text(encoding="utf-8"))["papers"]
    check("a PDF that is not there any more: exported without places, with a warning",
          code == 0 and "Warning: 1 PDFs" in out and "(one)" in out and "--pdfs" in out
          and all(e["places"] == [] for p in gone for e in p["evidence"])
          and [p["file_size"] for p in gone if p["id"] == "one"] == [None], out)
    code, out = run(cli, "export", "out", "--out", "moved.json", "--pdfs", "moved", cwd=tmp)
    check("... --pdfs says where it is, in a subfolder too",
          code == 0 and "Warning" not in out and json.loads((tmp / "moved.json").read_text(encoding="utf-8")) == data, out)
    code, out = run(cli, "export", "out", "--out", "x.json", "--pdfs", "nowhere", cwd=tmp)
    check("... a folder that does not exist is refused", code != 0 and "nowhere" in out, out)
    with open(tmp / "out" / "papers.csv", encoding="utf-8-sig") as f:
        check("the hash is the one that the batch wrote", sha in {r["file_sha256"] for r in csv.DictReader(f)})

# the tables, for comparing them with the page
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "in").mkdir()
    cells = [("Drink", "Cups"), ("Black tea", "120"), ("Green tea", "45"), ("Water", "17")]

    def drawn(top):
        return ([("rect", 72, top - y, 300, 0) for y in (8, 26, 80)]
                + [text(76 + 150 * col, top - 20 - 18 * row, t) for row, r in enumerate(cells) for col, t in enumerate(r)])
    def prose(top):
        return [text(72, top - 14 * k, "We asked ten people in one town what they had to drink on the day before, and wrote it down.")
                for k in range(3)]
    # two tables without a caption on page 2: they have the same name
    make_layout_pdf(tmp / "in" / "one.pdf", [prose(780), [*prose(800), *drawn(740), *prose(620), *drawn(560), *prose(440)]])
    (tmp / "in" / "two.xml").write_text(
        "<article><body><sec><title>Results</title><table-wrap><label>Table 1</label><table><tr><th>Drink</th></tr>"
        "<tr><td>Tea</td></tr></table></table-wrap></sec></body></article>", encoding="utf-8")
    code, out = run(cli, "batch", "transparency", "in", "--tables", "--out", "out", cwd=tmp)
    with open(tmp / "out" / "tables.csv", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    boxes = [tuple(r[k] for k in ("left", "top", "right", "bottom")) for r in rows if r["paper_id"] == "one"]
    # drawn from 72 to 372 points; the upper rule 8 points under the given height, the lower one 80; the page is 842 high
    want = [(72, 842 - top + 8, 372, 842 - top + 80) for top in (740, 560)]
    check("tables.csv has the box of the table for each cell",
          len(boxes) == 16 and all(abs(float(a) - b) <= 1.5 for box, w in zip(boxes, [want[0]] * 8 + [want[1]] * 8)
                                   for a, b in zip(box, w)), boxes)
    check("... none for XML", {r[k] for r in rows if r["paper_id"] == "two" for k in ("left", "top", "right", "bottom")} == {""})
    code, out = run(cli, "export", "out", "--out", "t.json", "--tables", cwd=tmp)
    found = {p["id"]: p["tables"] for p in json.loads((tmp / "t.json").read_text(encoding="utf-8"))["papers"]}
    check("export --tables: the level of each table", [t["level"] for t in found["one"] + found["two"]] == ["clear", "clear", ""], found)
    check("export --tables: two tables with one name are two", [len(t["cells"]) for t in found["one"]] == [8, 8]
          and [t["id"] for t in found["one"]] == [0, 1] and [t["page"] for t in found["one"]] == ["2", "2"]
          and len({t["label"] for t in found["one"]}) == 1, found["one"])
    last = found["one"][0]["cells"][-1]
    check("... a cell has its place, heading and row label", last == dict(
        row=4, col=2, row_span=1, col_span=1, role="body", header="Cups", row_group="", row_label="Water", text="17"), last)
    check("... the box as numbers, null for XML", all(isinstance(v, float) for v in found["one"][1]["box"])
          and found["two"][0]["box"] is None and len(found["two"][0]["cells"]) == 2, found["two"])
    code, out = run(cli, "export", "out", "--out", "n.json", cwd=tmp)
    check("without --tables there are none",
          all(p["tables"] == [] for p in json.loads((tmp / "n.json").read_text(encoding="utf-8"))["papers"]))
    # tables.csv of an earlier version has no boxes
    with open(tmp / "out" / "tables.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, [k for k in rows[0] if k not in ("left", "top", "right", "bottom")], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    code, out = run(cli, "export", "out", "--out", "old.json", "--tables", cwd=tmp)
    old = {p["id"]: p["tables"] for p in json.loads((tmp / "old.json").read_text(encoding="utf-8"))["papers"]}
    check("tables.csv without boxes (before 0.7.0): the same tables, no place",
          [(len(t["cells"]), t["box"]) for t in old["one"]] == [(8, None), (8, None)], out)
    (tmp / "out" / "tables.csv").unlink()
    code, out = run(cli, "export", "out", "--out", "x.json", "--tables", cwd=tmp)
    check("--tables without tables.csv says how to get it", code != 0 and "batch with --tables" in out and "Traceback" not in out, out)

viewer = (ROOT / "viewer" / "index.html").read_text(encoding="utf-8")
check("the viewer reads this schema version", f"[1, 2, 3, 4, {SCHEMA_VERSION}].includes(data.schema_version)" in viewer)
policy = re.search(r'Content-Security-Policy" content="([^"]+)"', viewer).group(1)
check("the viewer page may send nothing", "default-src 'none'" in policy and "connect-src blob:;" in policy
      and "form-action 'none'" in policy and "http" not in policy and "*" not in policy, policy)
check("fonts of a PDF run no code (CVE-2024-4367)",
      viewer.count("getDocument(") == viewer.count("isEvalSupported: false }") == 1)
# PDF.js as published (npm, pdfjs-dist 3.11.174, build/): see docs/architecture/outputs.md
published = {"pdf.min.js": "5b5799e6f8c680663207ac5b42ee14eed2a406fa7af48f50c154f0c0b1566946",
             "pdf.worker.min.js": "feabdf309770ed24bba31a5467836cdc8cf639c705af27d52b585b041bb8527b",
             "LICENSE": "0d542e0c8804e39aa7f37eb00da5a762149dc682d7829451287e11b938e94594"}
# (git may write other line ends on Windows)
there = {name: hashlib.sha256((ROOT / "viewer" / "pdfjs" / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
         for name in published}
check("PDF.js is the published one, with its licence", there == published, there)

with tempfile.TemporaryDirectory() as tmp:
    cell = dict(dict.fromkeys(export_json.CELL_FIELDS, ""), paper_id="one", table="", page="", caption="", row_span=1, col_span=1)
    with open(Path(tmp) / "tables.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cell))
        w.writeheader()
        w.writerows(dict(cell, row=1, col=c, text=t) for t in ("tea", "cup") for c in (1, 2))
        w.writerows(dict(cell, paper_id="two", row=r, col=1, text=t) for r, t in ((1, "tea"), (1, "cup"), (2, "pot")))
    found, one = export_json._tables_by_paper(Path(tmp)).values()
    check("two tables of one row that are alike in all else are two", [[c["text"] for c in t["cells"]] for t in found] == [["tea"] * 2, ["cup"] * 2], found)
    check("tables.csv of an older version has no level", [t["level"] for t in found] == ["", ""], found)
    check("... a cell in two parts does not end its table", [[c["text"] for c in t["cells"]] for t in one] == [["tea", "cup", "pot"]], one)

# characters whose text is not that of pdfium's list: the sentences have what the reader makes of them
class _Doc:
    """The part of a PdfDoc that a page of Finder uses, with these codes, 10 points a character, and signs."""

    def __init__(self, codes, signs=()):
        self.codes, self.boxes, self._signs = codes, [(72 + 10 * k, 700, 80 + 10 * k, 710) for k in range(len(codes))], dict(signs)

    def __len__(self):
        return 1

    def chars(self, n):
        return self

    def signs(self, n):
        return self._signs


def found(codes, sentence, signs=()):
    """The letters of the sentence that are found on the page, from first to last, or None."""
    from pdf_places import _Page
    doc = _Doc(codes, signs)
    doc.page = lambda n: None
    page = _Page(doc, 0)
    at = page.letters.find(letters(sentence)[0])
    return None if at < 0 else (page.index[at], page.index[at + len(letters(sentence)[0]) - 1])


_shifted = [3 if c == " " else ord(c) - 29 for c in "Tea was made."]
check("a font whose codes are glyph numbers: the letters that the reader makes of them",
      found(_shifted, "Tea was made.", {k: c for k, c in enumerate("Tea was made.")}) == (0, 11),
      found(_shifted, "Tea was made.", {k: c for k, c in enumerate("Tea was made.")}))
_pairs = [int.from_bytes("\U0001d45b is 7".encode("utf-16-be")[k:k + 2], "big") for k in range(0, 14, 2)]
check("a mathematical letter in two parts of the list is one letter", found(_pairs, "n is 7") == (0, 6), found(_pairs, "n is 7"))


def whole(text, word):
    """Whether the word is a word of its own on a page with this text."""
    from pdf_places import _Page
    units = text.encode("utf-16-be")
    doc = _Doc([int.from_bytes(units[k:k + 2], "big") for k in range(0, len(units), 2)], ())
    doc.page = lambda n: None
    page = _Page(doc, 0)
    at = page.letters.find(word)
    return page.whole_word(at, at + len(word))


check("a word right beside a letter in two parts is no whole word", [whole(t, "tea") for t in ("\U0001d45btea is", "a tea\U0001d45b", "\U0001d45b tea \U0001d45b", "tea", "(tea)")]
      == [False, False, True, True, True])

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
