"""Test title, DOI, year and journal of a paper (src/about.py,
xml_text.about_xml) and papers that are there twice, with made-up papers
and DOIs."""
import contextlib
import csv
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

import pypdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import about  # noqa: E402
import cli  # noqa: E402
import parse  # noqa: E402
import pdf_text  # noqa: E402
from about import dois, mark_same, own_doi, same_note  # noqa: E402
from make_pdf import make_pdf  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def equal(name, got, want):
    check(name, got == want, f"{got!r}, not {want!r}")


# --- the DOIs of a text ---
equal("a DOI in a link, without the full stop", dois("See https://doi.org/10.1234/lamps.2021.17. The halls"), ["10.1234/lamps.2021.17"])
equal("letters keep their case", dois("doi:10.1234/LAMPS.S17"), ["10.1234/LAMPS.S17"])
equal("a closing bracket around the DOI goes, one in it stays", dois("(10.1234/lamps.17) 10.1234/S0140(21)0017"),
      ["10.1234/lamps.17", "10.1234/S0140(21)0017"])
equal("a line that ends in a full stop goes on with a small letter or a digit", dois("10.1234/j.\r\nlamps.2021.17 and 10.1234/lamps.\r\n0017"),
      ["10.1234/j.lamps.2021.17", "10.1234/lamps.0017"])
equal("a full stop before a new sentence or an address ends the DOI",
      dois("10.1234/lamps.17.\r\nAuthor contributions 10.1234/lamps.18.\r\nwww.halls.example"), ["10.1234/lamps.17", "10.1234/lamps.18"])
equal("a line that ends in / - _ or ( goes on", dois("10.1234/\r\nlamps17 10.1234/lamps-\r\nA17 10.1234/lamps_\r\nB17 10.1234/S01(\r\n21)17"),
      ["10.1234/lamps17", "10.1234/lamps-A17", "10.1234/lamps_B17", "10.1234/S01(21)17"])
equal("a line that ends in the DOI does not go on", dois("10.1234/lamps17\r\nhalls"), ["10.1234/lamps17"])
equal("the end of a web address is not in it", dois("https://halls.example/doi/10.1234/lamps.17/full"), ["10.1234/lamps.17"])
equal("a journal, a table, a figure and a cut DOI are no papers",
      dois("10.1234/(ISSN)1234-5678 10.1234/lamps.0017.t002 10.1234/lamps.0017.g001 10.1234/j"), [])

# --- the DOI of the paper ---
A, B, C = "10.1234/lamps.17", "10.1234/lamps.18", "10.1234/lamps.19"
equal("the only one on page 1", own_doi([], [f"Lamps {A}", f"we follow {B}"]), A)
equal("the same one twice on page 1", own_doi([], [f"{A} and https://doi.org/{A.upper()}"]), A)
equal("of two on page 1, the one that is on another page too", own_doi([], [f"{B} {A}", f"{C}", f"{A}"]), A)
equal("two on page 1, both on other pages: not clear", own_doi([], [f"{B} {A}", f"{A} {B}"]), "")
equal("two on page 1, none elsewhere: not clear, whatever page 2 has", own_doi([], [f"{B} {A}", f"{C}"]), "")
equal("none on page 1: page 2", own_doi([], ["Lamps", f"{A}"]), A)
equal("page 3 is not asked: it may cite another paper", own_doi([], ["Lamps", "halls", f"{A}"]), "")
equal("the file's description comes first", own_doi(["Lamps", f"Halls 4 doi:{B}"], [f"{A}"]), B)
equal("a description with the journal only", own_doi(["10.1234/(ISSN)1234-5678"], [f"{A}"]), A)
equal("no page, no DOI", own_doi([], []), "")

# --- papers that are there twice ---


def rows(*papers):
    out = [dict(paper_id=p, file_sha256=sha, doi=doi) for p, sha, doi in papers]
    mark_same(out)
    return out


def same(*papers):
    return [r["same_as"] for r in rows(*papers)]


equal("the same file", same(("a", "1", ""), ("b", "2", ""), ("c", "1", "")), ["", "", "a"])
equal("the same DOI in another file, small or capital letters", same(("a", "1", "10.1234/LAMPS"), ("b", "2", "10.1234/lamps")), ["", "a"])
equal("papers without a DOI are not the same", same(("a", "1", ""), ("b", "2", "")), ["", ""])
equal("files that could not be read are not the same", same(("a", "", ""), ("b", "", "")), ["", ""])
equal("three times: each names the first", same(("a", "1", A), ("b", "2", A), ("c", "2", "")), ["", "a", "a"])
equal("nothing there twice: no note", same_note(rows(("a", "1", A), ("b", "2", B))), "")
note = same_note(rows(*[(f"p{k}", "1", "") for k in range(8)]))
check("the note counts them and names five", "7 of 8 (p1 = p0, p2 = p0, p3 = p0, p4 = p0, p5 = p0, ...;" in note, note)

# --- XML ---
XML = """<article xmlns:xlink="http://www.w3.org/1999/xlink"><front><journal-meta><journal-title-group>
<journal-title>Annals of <italic>Lamps</italic></journal-title></journal-title-group></journal-meta><article-meta>
<article-id pub-id-type="pmid">17</article-id><article-id pub-id-type="doi">{doi}</article-id>
<title-group><article-title>Lamps in <italic>old</italic> halls</article-title></title-group>{dates}
<related-article ext-link-type="doi" xlink:href="10.1234/other"/></article-meta></front>
<body><sec><title>Methods</title><p>We counted the lamps of nine halls.</p></sec></body></article>"""
DATES = """<pub-date pub-type="epub"><day>3</day><year>2021</year></pub-date>
<pub-date pub-type="collection"><year>2022</year></pub-date><pub-date pub-type="{early}"><year>2019</year></pub-date>"""


def write_xml(path, doi=A, dates=DATES.format(early="pmc-release")):
    path.write_text(XML.format(doi=doi, dates=dates), encoding="utf-8")


def read_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def command(*args):
    """What the command writes on the screen: (output, messages)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        cli.main([str(a) for a in args])
    return out.getvalue(), err.getvalue()


KNOWN = dict(title="Lamps in old halls", doi=A, year="2021", journal="Annals of Lamps")
EMPTY = dict(title=None, doi=None, year=None, journal=None)
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    papers = d / "papers"
    papers.mkdir()
    write_xml(papers / "a.xml")
    equal("XML: title, DOI, journal, and the earliest year of publication", parse.parse_paper(papers / "a.xml")["about"], KNOWN)
    for early in ("epreprint", "nihms-submitted", "received"):
        write_xml(d / "x.xml", dates=DATES.format(early=early))
        equal(f"XML: the date {early} is no publication", parse.parse_paper(d / "x.xml")["about"]["year"], "2021")
    write_xml(d / "x.xml", dates=DATES.format(early="ppub").replace("pub-type", "date-type"))
    equal("XML: a printed issue is one, also with date-type", parse.parse_paper(d / "x.xml")["about"]["year"], "2019")
    write_xml(d / "x.xml", dates=DATES.format(early="preprint").replace("pub-type", "date-type"))
    equal("XML: a preprint is none, also with date-type", parse.parse_paper(d / "x.xml")["about"]["year"], "2021")
    (d / "bare.xml").write_text("<article><body><sec><title>Methods</title><p>We counted lamps.</p></sec></body></article>", encoding="utf-8")
    equal("XML without metadata: nothing is guessed", parse.parse_paper(d / "bare.xml")["about"], EMPTY)

    # --- PDF ---
    page = ["Lamps in old halls", f"https://doi.org/{A}", "", "Methods"] + ["We counted the lamps of nine halls in the north."] * 12
    make_pdf(papers / "b.pdf", [page, ["We went to more halls of the south in winter."] * 12])
    equal("PDF: the DOI only", parse.parse_paper(papers / "b.pdf")["about"], dict(EMPTY, doi=A))
    for key in ("/doi", "/WPS-ARTICLEDOI", "/Subject"):
        writer = pypdf.PdfWriter()
        writer.append(str(papers / "b.pdf"))
        writer.add_metadata({key: f"Annals of Lamps {B}"})
        writer.write(str(d / "x.pdf"))
        equal(f"PDF: the DOI in its description ({key})", parse.parse_paper(d / "x.pdf")["about"]["doi"], B)
    make_pdf(d / "late.pdf", [["Methods", "We counted lamps."]] + [["Halls."]] * 3 + [[A]])
    kept, seen = about.own_doi, []
    about.own_doi = lambda info, pages: seen.append(len(pages)) or ""
    try:
        parse.parse_paper(d / "late.pdf")
    finally:
        about.own_doi = kept
    equal("PDF: only its first four pages are looked at", seen, [4])

    def fails(doc):
        raise ValueError("made up")
    kept, pdf_text.about_pdf = pdf_text.about_pdf, fails
    try:
        found = parse.parse_paper(papers / "b.pdf")
    finally:
        pdf_text.about_pdf = kept
    check("PDF: an error in looking for the DOI does not lose the paper",
          found["about"] == EMPTY and found["methods_found"] and found["reading"]["status"] == "ok", found)

    # --- the commands: a.xml and b.pdf have one DOI, c.xml another ---
    write_xml(papers / "c.xml", doi=B, dates='<pub-date pub-type="epub"><year>2023</year></pub-date>')
    told = "by the same file or the same DOI: 1 of 3 (b = a; column same_as"
    out, err = command("batch", "transparency", papers, "--out", d / "run")
    run = read_rows(d / "run" / "papers.csv")
    equal("batch: papers.csv", [[r[k] for k in ("paper_id", "title", "doi", "year", "journal", "same_as")] for r in run],
          [["a", *KNOWN.values(), ""], ["b", "", A, "", "", "a"], ["c", KNOWN["title"], B, "2023", KNOWN["journal"], ""]])
    check("batch tells that a paper is there twice", told in err, err)
    table = read_rows(d / "run" / "paper_item_table.csv")
    equal("batch: no paper is left out for it", [r["paper_id"] for r in table], ["a", "b", "c"])
    out, err = command("map", d / "run" / "paper_item_table.csv", "--out", d / "map", "--papers", d / "run" / "papers.csv", "--by", "year")
    check("map tells it too", told in err, err)
    equal("map --by year takes the year from papers.csv", sorted({r["group"] for r in read_rows(d / "map" / "rates.csv")} - {"all"}),
          ["(empty)", "2021", "2023"])
    out, err = command("annotate", d / "j.csv", "--from-batch", d / "run", "--sample", 3, "--html", d / "j.html")
    check("so does the draw of a sample", told in out + err, out + err)
    out, err = command("parse", papers, "--out", d / "parsed")
    check("parse tells it", told in err, err)
    equal("parse: papers.csv", [[r[k] for k in ("doi", "year", "same_as")] for r in read_rows(d / "parsed" / "papers.csv")],
          [[A, "2021", ""], [A, "", "a"], [B, "2023", ""]])
    equal("parse: the JSON", json.loads((d / "parsed" / "a.json").read_text(encoding="utf-8"))["about"], KNOWN)

    (papers / "b.pdf").unlink()
    shutil.rmtree(d / "run")
    out, err = command("batch", "transparency", papers, "--out", d / "run")
    out2, err2 = command("map", d / "run" / "paper_item_table.csv", "--out", d / "map")
    check("no paper twice: nothing is told", "there twice" not in out + err + out2 + err2, err + err2)
    # a run of an older version has no column same_as
    old = read_rows(d / "run" / "papers.csv")
    with open(d / "run" / "papers.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[k for k in old[0] if k != "same_as"], extrasaction="ignore")
        w.writeheader()
        w.writerows(old)
    out, err = command("map", d / "run" / "paper_item_table.csv", "--out", d / "map")
    check("the papers.csv of an older version is read", "there twice" not in err and (d / "map" / "rates.csv").is_file(), err)

# the sign that pdfium gives for a hyphen at the end of a line, with nothing of the line end
equal("a DOI broken at a hyphen at a line end", dois("https://doi.org/10.1234/s17\ufffe021-00017-5"), ["10.1234/s17-021-00017-5"])
equal("... with the older sign for it", dois("doi:10.1234/s17\x02021-00017-5"), ["10.1234/s17-021-00017-5"])

print(f"\n{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
