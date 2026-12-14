"""Text of the figures, table images and supplementary files of a paper.

PMC XML has the text of the article and of most tables, but figures are
images (only the caption is text) and supplementary files are separate
files. This script reads them, so that we can count what a text-only
reading of the article misses.

    python corpus/media_text.py PAPER_DIR OUT.csv [--with-review-history]

PAPER_DIR is one article folder from corpus/fetch_aws.py (PMCxxxx/). The
article's own files (PMCxxxx.N.xml/.pdf/.txt/.json) are skipped. Each other
file is read by its type:
  - .docx, .pptx, .ppsx: the XML inside the file (standard library);
  - .xlsx: openpyxl;
  - .doc, .ppt, .xls, .rtf: converted to text with LibreOffice (soffice);
  - .pdf: pypdfium2 (if a page has no text layer, it is not read);
  - images (.jpg, .png, .gif, .tif): OCR with Tesseract.
LibreOffice and Tesseract are run as separate programs (they are not part
of MethodTrace and not needed for the main tool). Peer review files
(BMJ "reviewer_comments", "draft_revisions") are left out unless asked.

OUT.csv: paper_id, file, kind (figure_image, table_image, supplement,
review_history), method (how it was read), sentence.
OCR text is rough: words may be broken and boxes of a diagram run into
each other. Use it to find where an item is reported, not as exact text.
"""
import argparse
import csv
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pdf_text import split_sentences  # noqa: E402

IMAGES = {".jpg", ".jpeg", ".png", ".gif", ".tif", ".tiff"}
OFFICE_ZIP = {".docx", ".pptx", ".ppsx"}
CONVERT = {".doc", ".ppt", ".pps", ".xls", ".rtf", ".odt"}
REVIEW = re.compile(r"reviewer_comments|draft_revisions|peer[-_]?review", re.I)
# PLOS "pone.0061475.t001.jpg", BMC "...-Tab1", Frontiers "Table1"
TABLE_IMAGE = re.compile(r"(\.t\d{3}\.|[-_]tab(le)?\d|^table\d)", re.I)


def local(tag):
    return tag.rsplit("}", 1)[-1]


def zip_paragraphs(path):
    """Paragraphs of a .docx (w:p) or slides (a:p) as text."""
    out = []
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist()
                 if n == "word/document.xml" or re.match(r"(ppt/slides/slide\d+|word/(footnotes|endnotes))\.xml$", n)]
        for name in sorted(names, key=lambda n: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", n)]):
            root = ET.fromstring(z.read(name))
            for p in root.iter():
                if local(p.tag) != "p":
                    continue
                text = "".join(t.text or "" for t in p.iter() if local(t.tag) == "t")
                if text.strip():
                    out.append(text)
    return out


def xlsx_paragraphs(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    out = []
    try:
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                cells = [str(c) for c in row if c not in (None, "")]
                if cells:
                    out.append(" | ".join(cells))
    finally:
        wb.close()   # read-only workbooks keep the file open
    return out


def converted_paragraphs(path):
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise RuntimeError("LibreOffice (soffice) is needed for " + path.suffix)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([soffice, "--headless", "--convert-to", "txt:Text", "--outdir", tmp,
                        str(path)], check=True, capture_output=True, timeout=180)
        txt = next(Path(tmp).glob("*.txt"), None)
        if not txt:
            return []
        return [x for x in txt.read_text(encoding="utf-8", errors="replace").splitlines() if x.strip()]


def pdf_paragraphs(path):
    import pypdfium2 as pdfium
    out = []
    pdf = pdfium.PdfDocument(str(path))
    try:
        for page in pdf:
            text = page.get_textpage().get_text_range()
            out += [x for x in re.split(r"\n\s*\n|\r\n\r\n", text) if x.strip()]
    finally:
        pdf.close()
    return out


def ocr_paragraphs(path):
    if not shutil.which("tesseract"):
        raise RuntimeError("Tesseract is needed for images")
    # check=True: a failed OCR is an error (logged by the caller), not empty text
    r = subprocess.run(["tesseract", str(path), "stdout"], capture_output=True,
                       timeout=180, check=True)
    text = r.stdout.decode("utf-8", errors="replace")
    # blank lines separate blocks (boxes, paragraphs)
    return [x for x in re.split(r"\n\s*\n", text) if x.strip()]


def read_file(path):
    """(method, [paragraphs])."""
    s = path.suffix.lower()
    if s in OFFICE_ZIP:
        return "office_xml", zip_paragraphs(path)
    if s == ".xlsx":
        return "openpyxl", xlsx_paragraphs(path)
    if s in CONVERT:
        return "libreoffice", converted_paragraphs(path)
    if s == ".pdf":
        return "pdfium", pdf_paragraphs(path)
    if s in IMAGES:
        return "ocr", ocr_paragraphs(path)
    return "not_read", []


def kind_of(name):
    if REVIEW.search(name):
        return "review_history"
    if Path(name).suffix.lower() in IMAGES:
        return "table_image" if TABLE_IMAGE.search(name) else "figure_image"
    return "supplement"


def paper_media(folder, with_review=False):
    """Rows (dicts) for every media file in one article folder."""
    folder = Path(folder)
    pmcid = folder.name
    own = re.compile(rf"^{re.escape(pmcid)}\.\d+\.(xml|pdf|txt|json)$")
    rows = []
    for path in sorted(folder.iterdir()):
        if not path.is_file() or own.match(path.name):
            continue
        kind = kind_of(path.name)
        if kind == "review_history" and not with_review:
            continue
        try:
            method, paragraphs = read_file(path)
        except Exception as e:  # a broken file should not stop the batch
            method, paragraphs = f"error: {type(e).__name__}", []
        sentences = []
        for p in paragraphs:
            p = re.sub(r"\s+", " ", p.replace("\u00ad", "")).strip()
            sentences += [x for _, x in split_sentences(p) if x.strip()]
        if not sentences:
            rows.append(dict(paper_id=pmcid, file=path.name, kind=kind, method=method, sentence=""))
        rows += [dict(paper_id=pmcid, file=path.name, kind=kind, method=method, sentence=x)
                 for x in sentences]
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder")
    ap.add_argument("out")
    ap.add_argument("--with-review-history", action="store_true")
    a = ap.parse_args(argv)
    rows = paper_media(a.folder, a.with_review_history)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["paper_id", "file", "kind", "method", "sentence"])
        w.writeheader()
        w.writerows(rows)
    print(f"{a.folder}: {len({r['file'] for r in rows})} files, {sum(1 for r in rows if r['sentence'])} sentences")


if __name__ == "__main__":
    sys.exit(main())
