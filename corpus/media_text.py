"""Text of the figures, table images and supplementary files of a paper.

PMC XML has the text of the article and of most tables, but figures are
images (only the caption is text) and supplementary files are separate
files. This script reads them, so that we can count what a text-only
reading of the article misses.

    python corpus/media_text.py PAPER_DIR OUT.csv [--with-review-history]

PAPER_DIR is one article folder from corpus/fetch_aws.py (PMCxxxx/). The
article's own files (PMCxxxx.N.xml/.pdf/.txt/.json) are skipped. Each other
file is read by its type (the readers are those of src/supplements.py,
which the batch uses for --supplements; this script adds OCR):
  - .docx, .pptx, .ppsx: the XML inside the file (standard library);
  - .xlsx: the XML inside the file (standard library);
  - .doc, .ppt, .pps, .xls, .rtf, .odt: converted to text with LibreOffice
    (soffice);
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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from supplements import (CONVERT, IMAGES, OFFICE_ZIP, REVIEW,  # noqa: E402
                         converted_paragraphs, paragraph_sentences, pdf_paragraphs,
                         xlsx_paragraphs, zip_paragraphs)

# PLOS "pone.0061475.t001.jpg", BMC "...-Tab1", Frontiers "Table1"
TABLE_IMAGE = re.compile(r"(\.t\d{3}\.|[-_]tab(le)?\d|^table\d)", re.I)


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
        return "xlsx_xml", xlsx_paragraphs(path)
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
        sentences = paragraph_sentences(paragraphs)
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
