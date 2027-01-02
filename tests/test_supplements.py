"""Test the supplementary files of a paper (src/supplements.py) and the
batch flag --supplements (src/batch.py), with made-up files."""
import csv
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from errors import MethodTraceError  # noqa: E402
from batch import batch  # noqa: E402
from export_json import export  # noqa: E402
from make_pdf import make_pdf  # noqa: E402
from matcher import load_profile  # noqa: E402
from supplements import (mark_cues, read_supplement, search_supplements, supplement_files,  # noqa: E402
                         supplement_folder, xlsx_paragraphs, zip_paragraphs)

PROFILE = ROOT / "tests/profiles/thematic_synthesis.yaml"
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def make_docx(path, paragraphs):
    body = "".join(f"<w:p><w:r><w:t>{p[:10]}</w:t></w:r><w:r><w:t>{p[10:]}</w:t></w:r></w:p>"
                   for p in paragraphs)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml",
                   f'<w:document xmlns:w="{W}"><w:body>{body}</w:body></w:document>')


def make_xlsx(path, rows, sheet="xl/worksheets/sheet1.xml", strings_part="xl/sharedStrings.xml"):
    """A .xlsx with shared strings, an inline string and a number."""
    strings = sorted({c for r in rows for c in r if isinstance(c, str)})
    sst = "".join(f"<si><t>{s}</t></si>" for s in strings)
    xml_rows = ""
    for n, r in enumerate(rows, 1):
        cells = ""
        for c in r:
            if isinstance(c, str):
                cells += f'<c t="s"><v>{strings.index(c)}</v></c>'
            else:
                cells += f"<c><v>{c}</v></c>"
        xml_rows += f'<row r="{n}">{cells}</row>'
    xml_rows += '<row r="99"><c t="inlineStr"><is><t>An inline note.</t></is></c></row>'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(strings_part, f'<sst xmlns="{S}">{sst}</sst>')
        z.writestr(sheet,
                   f'<worksheet xmlns="{S}"><sheetData>{xml_rows}</sheetData></worksheet>')


PAPER = """<?xml version="1.0" encoding="UTF-8"?>
<article><body>
  <sec sec-type="methods"><title>Methods</title>
    <p>The review was registered with PROSPERO.</p>
    <p>Findings were coded line by line in NVivo 12.</p></sec>
  <sec sec-type="results"><title>Results</title><p>We found three themes.</p></sec>
</body></article>
"""

profile = load_profile(PROFILE)
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "in").mkdir()
    (tmp / "in" / "PMC1.xml").write_text(PAPER, encoding="utf-8")
    (tmp / "in" / "PMC2.xml").write_text(PAPER, encoding="utf-8")
    supp = tmp / "supp" / "pmc1"          # the case of the folder name may differ
    supp.mkdir(parents=True)
    make_docx(supp / "S1_checklist.docx",
              ["S1 Table. PRISMA 2009 Checklist.",
               "Each item is listed with its page."])
    make_xlsx(supp / "S2_extraction.xlsx",
              [["Study", "Year", "Notes"], ["Made-up study", 2012, "Coded with ATLAS.ti 7."]])
    make_pdf(supp / "S3_protocol.pdf",
             [["Protocol of a made-up review.",
               "We will appraise the studies with the CASP checklist."]])
    (supp / "S4_figure.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (supp / "bmj_reviewer_comments.pdf").write_bytes(b"%PDF-1.4")
    (supp / "S5_data.zip").write_bytes(b"PK")
    (supp / "PMC1.1.xml").write_text(PAPER, encoding="utf-8")   # the article itself
    (supp / "PMC1.xml").write_text(PAPER, encoding="utf-8")

    # --- reading the files ------------------------------------------------
    check("docx: paragraphs, runs joined",
          zip_paragraphs(supp / "S1_checklist.docx")[0]
          == "S1 Table. PRISMA 2009 Checklist.")
    check("xlsx: one line per row, shared and inline strings, numbers",
          xlsx_paragraphs(supp / "S2_extraction.xlsx")
          == ["Study | Year | Notes", "Made-up study | 2012 | Coded with ATLAS.ti 7.",
              "An inline note."], xlsx_paragraphs(supp / "S2_extraction.xlsx"))
    upper = tmp / "upper.xlsx"
    make_xlsx(upper, [["Study", "Year"]], sheet="xl/worksheets/Sheet1.xml",
              strings_part="xl/SharedStrings.xml")
    check("xlsx: part names in another case are read",
          xlsx_paragraphs(upper) == ["Study | Year", "An inline note."], xlsx_paragraphs(upper))
    names = [p.name for p in supplement_files(supp, "PMC1", tmp / "in" / "PMC1.xml")]
    check("the article's own files are left out",
          names == ["bmj_reviewer_comments.pdf", "S1_checklist.docx", "S2_extraction.xlsx",
                    "S3_protocol.pdf", "S4_figure.png", "S5_data.zip"], names)
    records, reason = read_supplement(supp / "S3_protocol.pdf")
    check("PDF supplement: its sentences, part supplement",
          not reason and any("CASP" in r["sentence"] for r in records)
          and {r["part"] for r in records} == {"supplement"}, (reason, records))
    check("images are not read (no OCR)",
          read_supplement(supp / "S4_figure.png") == ([], "not read: image (OCR is not done)"))
    check("peer review files are left out",
          read_supplement(supp / "bmj_reviewer_comments.pdf")[1] == "left out: peer review file")
    check("other file types are noted",
          read_supplement(supp / "S5_data.zip")[1] == "not read: file type .zip")
    check("a broken file is noted, not raised",
          read_supplement((lambda p: (p.write_bytes(b"not a zip"), p)[1])(tmp / "bad.docx"))[1]
          .startswith("not read: BadZipFile"))
    check("supplement folder: the case may differ; none if missing",
          supplement_folder(tmp / "supp", "PMC1") == supp
          and supplement_folder(tmp / "supp", "PMC2") is None)

    # PRISMA in a supplement counts only as the checklist or flow diagram
    # itself (profile supplement_pattern), not as a mention or a pointer
    cue_rows = [dict(dimension="guidelines", item="PRISMA", sentence=s) for s in (
        "S3 Table. PRISMA Checklist", "Figure S1 PRISMA diagram of study flow",
        "From: Moher D, Liberati A, Tetzlaff J, Altman DG, The PRISMA Group (2009).",
        "The reporting of this review follows the PRISMA statement.",
        "Exclusions are presented in the PRISMA chart (See Figure 1, Results).",
        "See Figure 1 Prisma Flowchart")]
    check("PRISMA cue: checklist title, diagram caption, source line; not a mention",
          [r["supplement_cue"] for r in mark_cues(cue_rows, profile)]
          == ["yes", "yes", "yes", "no", "no", "no"])
    entreq_rows = [dict(dimension="guidelines", item="ENTREQ", sentence=s) for s in (
        "S1 Table \u2013 ENTREQ Checklist", "ENTREQ statement.",
        "S2 Table. Enhancing transparency in reporting the synthesis of qualitative "
        "research checklist",
        "The review will be reported in accordance with the ENTREQ guidelines.",
        "Enhancing the transparency in reporting the synthesis of qualitative research: "
        "the ENTREQ statement.")]
    check("ENTREQ cue: checklist titles; not a protocol's plan or a reference",
          [r["supplement_cue"] for r in mark_cues(entreq_rows, profile)]
          == ["yes", "yes", "yes", "no", "no"])
    check("no cue for an entry without supplement_pattern",
          mark_cues([dict(dimension="registration", item="PROSPERO", sentence="PROSPERO")],
                    profile)[0]["supplement_cue"] == "")

    rows, files = search_supplements(profile, supp, "PMC1")
    items = {(r["file"], r["item"]) for r in rows}
    check("hits in each readable file, with the file name",
          {f for f, _ in items} == {"S1_checklist.docx", "S2_extraction.xlsx",
                                    "S3_protocol.pdf"}, sorted(items))
    check("hit rows have part supplement",
          {r["part"] for r in rows} == {"supplement"}, {r["part"] for r in rows})

    # --- the batch -----------------------------------------------------------
    out = tmp / "out"
    batch(PROFILE, [tmp / "in" / "PMC1.xml", tmp / "in" / "PMC2.xml"], out, log=None,
          supplements=tmp / "supp")
    read = lambda name: list(csv.DictReader(open(out / name, encoding="utf-8-sig")))  # noqa: E731
    papers = {r["paper_id"]: r for r in read("papers.csv")}
    check("papers.csv: supplement files and sentences",
          papers["PMC1"]["supplement_files"] == "3"
          and int(papers["PMC1"]["supplement_sentences"]) >= 5, papers["PMC1"])
    check("papers.csv: files not read, with the reason",
          "S4_figure.png (not read: image" in papers["PMC1"]["supplement_not_read"]
          and "bmj_reviewer_comments.pdf (left out" in papers["PMC1"]["supplement_not_read"],
          papers["PMC1"]["supplement_not_read"])
    check("papers.csv: a paper without a folder says so",
          papers["PMC2"]["supplement_not_read"] == "no supplement folder", papers["PMC2"])
    long = {(r["paper_id"], r["item_id"], r["mode"]): r for r in read("paper_items.csv")}
    casp = long[("PMC1", "appraisal_tool_named", "all")]
    check("item only in a supplement: found no, in_supplement yes, with evidence",
          casp["found"] == "no" and casp["in_supplement"] == "yes"
          and casp["supplement_evidence"].startswith("[supplement | S3_protocol.pdf"), casp)
    prisma = long[("PMC1", "guideline_prisma", "all")]
    check("PRISMA (supplements: true): a supplement counts as found, with its evidence",
          prisma["found"] == "yes" and prisma["in_supplement"] == "yes"
          and prisma["evidence"].startswith("[supplement | S1_checklist.docx]"), prisma)
    reg = long[("PMC1", "registration", "all")]
    check("item in the text only: in_supplement no",
          reg["found"] == "yes" and reg["in_supplement"] == "no", reg)
    check("no supplement folder: in_supplement empty",
          long[("PMC2", "guideline_prisma", "all")]["in_supplement"] == "")
    table = {r["paper_id"]: r for r in read("paper_item_table.csv")}
    check("the paper x item table counts supplements only for PRISMA",
          table["PMC1"]["guideline_prisma"] == "1" and table["PMC1"]["appraisal_tool_named"] == "0"
          and table["PMC1"]["registration"] == "1"
          and table["PMC2"]["guideline_prisma"] == "0", table)
    data = export(out, ROOT / "tests" / "profiles" / "items_ts.yaml")
    res = {(p["id"], r["item_id"]): r for p in data["papers"] for r in p["results"]}
    ev = {p["id"]: {e["id"]: e for e in p["evidence"]} for p in data["papers"]}
    pr = res[("PMC1", "guideline_prisma")]
    check("export judges as the batch: PRISMA found from the supplement",
          pr["found"] and not res[("PMC1", "appraisal_tool_named")]["found"]
          and ev["PMC1"][pr["evidence"][0]]["part"] == "supplement"
          and ev["PMC1"][pr["evidence"][0]]["section"] == "S1_checklist.docx", pr)
    supp_csv = list(csv.DictReader(open(out / "supplement_hits" / "PMC1.csv",
                                        encoding="utf-8-sig")))
    check("supplement hits have supplement_cue",
          {r["supplement_cue"] for r in supp_csv if r["item"] == "PRISMA"} == {"yes"}
          and "supplement_cue" in supp_csv[0], supp_csv[:1])
    check("supplement hits written for papers with a folder",
          sorted(p.name for p in (out / "supplement_hits").iterdir()) == ["PMC1.csv"])
    check("hits of the paper itself have no supplement rows",
          all(r["part"] != "supplement"
              for r in csv.DictReader(open(out / "hits" / "PMC1.csv", encoding="utf-8-sig"))))

    # without --supplements the columns are empty
    out2 = tmp / "out2"
    batch(PROFILE, [tmp / "in" / "PMC1.xml"], out2, log=None)
    rows2 = list(csv.DictReader(open(out2 / "paper_items.csv", encoding="utf-8-sig")))
    check("without --supplements: no flag, no folder",
          all(r["in_supplement"] == "" for r in rows2)
          and not (out2 / "supplement_hits").exists())
    try:
        batch(PROFILE, [tmp / "in" / "PMC1.xml"], tmp / "out3", log=None,
              supplements=tmp / "nowhere")
        check("a missing supplements folder is refused", False)
    except MethodTraceError:
        check("a missing supplements folder is refused", True)

# docx text: a tab or line break separates words; a text box is its own
# paragraph, once (not inside its anchor paragraph, not again from the
# Fallback copy of mc:AlternateContent) (review 8)
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
box = ("<w:txbxContent><w:p><w:r><w:t>Box text.</w:t></w:r></w:p></w:txbxContent>")
body = ("<w:p><w:r><w:t>Item</w:t><w:tab/><w:t>Checklist item</w:t><w:br/>"
        "<w:t>next line</w:t></w:r></w:p>"
        f"<w:p><w:r><w:t>Anchor</w:t><mc:AlternateContent><mc:Choice>{box}</mc:Choice>"
        f"<mc:Fallback>{box}</mc:Fallback></mc:AlternateContent></w:r></w:p>")
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "boxes.docx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{W}" xmlns:mc="{MC}">'
                                        f"<w:body>{body}</w:body></w:document>")
    got = zip_paragraphs(path)
check("docx: tabs and breaks are spaces, a text box once on its own",
      got == ["Item Checklist item next line", "Anchor", "Box text."], got)

# two entries with the same name: each one's supplement_pattern is tried
# (review 8)
twin = {"dimensions": {"d": [{"name": "X", "pattern": "x", "supplement_pattern": "^Alpha"},
                             {"name": "X", "pattern": "y"},
                             {"name": "X", "pattern": "z", "supplement_pattern": "^Beta"}]}}
check("mark_cues: every entry of a name is tried",
      [r["supplement_cue"] for r in mark_cues(
          [dict(dimension="d", item="X", sentence=s) for s in ("Alpha.", "Beta.", "Gamma.")],
          twin)] == ["yes", "yes", "no"])

# old Office files and RTF through LibreOffice, several at the same time (two
# batches at once): each conversion has its own LibreOffice profile
# (review 8). Only where LibreOffice is installed.
import shutil  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402

from supplements import converted_paragraphs, text_paragraphs  # noqa: E402

soffice = shutil.which("soffice") or shutil.which("libreoffice")
if soffice:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        copies = [tmp / f"plan{k}.rtf" for k in range(3)]
        for c in copies:
            c.write_text("{\\rtf1\\ansi S1 Table. PRISMA 2009 Checklist.\\par}", encoding="ascii")

        def lines(path):
            try:
                return converted_paragraphs(path)
            except Exception as e:      # noqa: BLE001
                return repr(e)
        with ThreadPoolExecutor(3) as ex:
            got = list(ex.map(lines, copies))
        check("three RTF files converted at the same time",
              all(g == ["S1 Table. PRISMA 2009 Checklist."] for g in got), got)
else:
    print("skip: LibreOffice not installed (parallel conversion not tested)")

# a zip part that unpacks to more than the limit is not read
from supplements import read_part  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "bomb.docx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", "<a>" + " " * 5000 + "</a>")
    with zipfile.ZipFile(path) as z:
        try:
            read_part(z, "word/document.xml", limit=1000)
            refused = False
        except ValueError as e:
            refused = "more than 1000 bytes" in str(e)
        check("a part larger than the limit is refused", refused)
        check("a part within the limit is read",
              len(read_part(z, "word/document.xml", limit=10000)) == 5007)

# a supplementary file has no parts of a paper: an entry's parts do not
# keep its rows out there (review 15; judge.supplement_item does the same)
import copy  # noqa: E402
from matcher import search  # noqa: E402
from paper import Paper  # noqa: E402
_prof = load_profile(ROOT / "config/profiles/transparency.yaml")
_prof = copy.deepcopy(_prof)
for _items in _prof["dimensions"].values():
    for _e in _items:
        if isinstance(_e, dict):
            _e["parts"] = ["back_matter"]
_supp = Paper.from_records([dict(sentence="This work was funded by the Example Trust (grant 12).",
                                 page="", part="supplement", section="", is_heading=False)])
_main = Paper.from_records([dict(sentence="This work was funded by the Example Trust (grant 12).",
                                 page="", part="methods", section="", is_heading=False)])
check("supplement sentences pass an entry's parts", bool(search(_supp, _prof))
      and not search(_main, _prof), (search(_supp, _prof), search(_main, _prof)))

# a text file starting with a byte-order mark: the mark is not text
with tempfile.TemporaryDirectory() as _tmp:
    _txt = Path(_tmp) / "notes.txt"
    _txt.write_bytes("\ufeffWe followed the PRISMA statement.".encode("utf-8"))
    check("byte-order mark of a text file", text_paragraphs(_txt)
          == ["We followed the PRISMA statement."], text_paragraphs(_txt))

# a text file saved as "Unicode" (UTF-16) by a Windows editor
with tempfile.TemporaryDirectory() as _tmp:
    _got = []
    for _coding in ("utf-16-le", "utf-16-be"):
        _txt = Path(_tmp) / f"{_coding}.txt"
        _txt.write_bytes("\ufeffWe followed the PRISMA statement.\r\n\r\nSecond.".encode(_coding))
        _got.append([x.strip() for x in text_paragraphs(_txt)])
    check("UTF-16 text file", _got == [["We followed the PRISMA statement.", "Second."]] * 2, _got)

# Word's hyphen that does not break the line is a hyphen
from supplements import zip_paragraphs  # noqa: E402
_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
with tempfile.TemporaryDirectory() as _tmp:
    _docx = Path(_tmp) / "s1.docx"
    with zipfile.ZipFile(_docx, "w") as _z:
        _z.writestr("word/document.xml", f"<w:document {_W}><w:body><w:p><w:r><w:t>GRADE</w:t>"
                    "<w:noBreakHyphen/><w:t>CERQual was used.</w:t></w:r></w:p></w:body></w:document>")
    check("no-break hyphen of a .docx", zip_paragraphs(_docx) == ["GRADE-CERQual was used."],
          zip_paragraphs(_docx))

# a PDF supplement is read with the profile's table_text and pdf_reading;
# raised digits and links are for the paper itself
import pdf_text  # noqa: E402
from unittest import mock  # noqa: E402
_seen = []
with mock.patch.object(pdf_text, "extract_sentences", lambda path, **options: _seen.append(options) or []):
    read_supplement(Path("S1.pdf"), {"table_text": "cells", "pdf_reading": {
        "reading_order": True, "heading_numbers": False, "superscripts": True, "link_citations": True}})
    read_supplement(Path("S1.pdf"))
check("a PDF supplement is read as the profile says",
      _seen == [dict(table_text="cells", pdf_reading={"reading_order": True, "heading_numbers": False}),
                dict(table_text="rows", pdf_reading={})], _seen)

# the reading of a word in kana that Excel keeps beside it, and part names in other letters
from supplements import xlsx_paragraphs, zip_paragraphs  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    _read = '<r><t>\u89e3\u6790</t></r><r><t>\u624b\u6cd5</t></r><rPh sb="0" eb="2"><t>\u30ab\u30a4\u30bb\u30ad</t></rPh><phoneticPr fontId="1"/>'
    with zipfile.ZipFile(Path(tmp) / "a.xlsx", "w") as z:
        z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{S}"><si>{_read}</si></sst>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{S}"><sheetData><row r="1"><c t="s"><v>0</v></c><c t="inlineStr"><is>{_read}</is></c></row></sheetData></worksheet>')
    _got = xlsx_paragraphs(Path(tmp) / "a.xlsx")
    check("a workbook: the text of a cell without its reading in kana", _got == ["\u89e3\u6790\u624b\u6cd5 | \u89e3\u6790\u624b\u6cd5"], _got)
    with zipfile.ZipFile(Path(tmp) / "a.docx", "w") as z:
        for _name, _text in (("Word/Document.xml", "The halls."), ("word/FootNotes.xml", "A note."), ("word/document.xml.rels", "no")):
            z.writestr(_name, f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>{_text}</w:t></w:r></w:p></w:body></w:document>')
    _got = zip_paragraphs(Path(tmp) / "a.docx")
    check("a document whose parts are named in other letters is read", sorted(_got) == ["A note.", "The halls."], _got)

print(f"\n{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
