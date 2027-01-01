"""Supplementary files of a paper: read them and search them with the
profile, for a flag shown to a person ("also in a supplement").

Some items are reported only in a supplement (a PRISMA checklist given
as a file while the text does not name PRISMA; a tool named only in a
protocol). Decisions by the user (December 2026): such an item is
reported = no for the paper (as other text outside the Methods), and
supplement hits stay out of the automatic judgement; they are shown to
a person next to the result. On the PMC check papers supplement hits
gave four times more noise (checklist wording, tables of the included
studies, search strategies) than signal, so they are evidence to read,
not a count.

The supplements of a paper are the files in SUPPLEMENTS/PAPER_ID/
(batch.py --supplements; a folder from corpus/fetch_aws.py can be used
as it is: the article's own files PAPER_ID.N.xml/.pdf/.txt/.json are
left out). Each file is read by its type:
  - .docx, .pptx, .ppsx: the XML inside the file (standard library);
  - .xlsx: the XML inside the file, one line per row, cells joined
    with " | " (standard library);
  - .pdf: as a paper (pdf_text), without its parts;
  - .txt: as text;
  - .doc, .ppt, .pps, .xls, .rtf, .odt: converted to text by
    LibreOffice (soffice) when it is installed, run as a separate
    program (it is not part of MethodTrace); otherwise not read;
  - images: not read (OCR of figures and table images is not done);
  - peer review files (BMJ "reviewer_comments", "draft_revisions"):
    left out.
Files not read are listed with the reason, so a person knows what was
not seen.

An item with `supplements: true` in the items file (PRISMA) counts a
supplement hit only when the sentence matches its profile entry's
`supplement_pattern` (column supplement_cue): the file must be the
checklist or flow diagram itself (its title, caption or printed source
line), not a mention of PRISMA.
"""
import codecs
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

import csv
import functools

if __package__:
    from .matcher import COLUMNS, SUPPLEMENT_PART, rx, search
    from .paper import Paper
    from .pdf_doc import PageChars
    from .pdf_lines import hidden_chars
    from .pdf_text import file_sha256
    from .sentences import split_sentences
    from .xml_text import parse_xml
else:
    from matcher import COLUMNS, SUPPLEMENT_PART, rx, search
    from paper import Paper
    from pdf_doc import PageChars
    from pdf_lines import hidden_chars
    from pdf_text import file_sha256
    from sentences import split_sentences
    from xml_text import parse_xml

PART = SUPPLEMENT_PART
IMAGES = {".jpg", ".jpeg", ".png", ".gif", ".tif", ".tiff", ".bmp", ".svg"}
OFFICE_ZIP = {".docx", ".pptx", ".ppsx"}
CONVERT = {".doc", ".ppt", ".pps", ".xls", ".rtf", ".odt"}
TEXT = {".txt"}
REVIEW = re.compile(r"reviewer_comments|draft_revisions|peer[-_]?review", re.I)
CONVERT_TIMEOUT = 180   # seconds for one LibreOffice conversion
# supplement_hits columns: the hits columns and supplement_cue (yes when
# the profile entry's supplement_pattern is in the sentence, no when it is
# not, empty when the entry has none)
SUPPLEMENT_COLUMNS = COLUMNS + ["supplement_cue"]


def local(tag):
    return tag.rsplit("}", 1)[-1]


def _natural(name):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", name)]


# The most a part of a .docx / .pptx / .xlsx may unpack to: a zip bomb
# (a small file that unpacks to gigabytes) is refused, not read into memory
MAX_PART_BYTES = 200 * 1024 * 1024


def read_part(z, name, limit=MAX_PART_BYTES):
    """The bytes of part name of the open zip z, at most limit of them
    (the size in the zip's directory is checked first, and the bytes read
    too, since the directory can lie)."""
    if z.getinfo(name).file_size > limit:
        raise ValueError(f"{name}: unpacks to more than {limit} bytes")
    with z.open(name) as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"{name}: unpacks to more than {limit} bytes")
    return data


def zip_paragraphs(path):
    """Paragraphs of a .docx (w:p, with foot- and endnotes) or of the
    slides of a .pptx (a:p), as text."""
    out = []
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist()
                 # without case, as in xlsx_paragraphs
                 if re.match(r"(word/document|ppt/slides/slide\d+|word/(footnotes|endnotes))\.xml$", n, re.I)]
        for name in sorted(names, key=_natural):
            out += [text for text in _paragraph_texts(parse_xml(read_part(z, name)))
                    if text.strip()]
    return out


def _paragraph_texts(el):
    """The text of each paragraph (w:p / a:p) under el, in document order.
    A paragraph's text leaves out paragraphs nested in it (a text box),
    which come after it as paragraphs of their own; a tab or line break
    is a space (they separate words, as in a checklist's "Item<tab>
    Description"); the Fallback copy of a drawing (mc:AlternateContent
    holds the same text box twice) is skipped."""
    out = []
    for child in el:
        tag = local(child.tag)
        if tag == "Fallback":
            continue
        if tag == "p":
            out.append(_own_text(child))
        out += _paragraph_texts(child)
    return out


def _own_text(p):
    """Text of one paragraph, without the paragraphs nested in it."""
    parts = []
    for child in p:
        tag = local(child.tag)
        if tag in ("p", "Fallback"):
            continue
        if tag == "t":
            parts.append(child.text or "")
        elif tag in ("tab", "br", "cr"):
            parts.append(" ")
        elif tag == "noBreakHyphen":        # "GRADE-CERQual" kept on one line
            parts.append("-")
        else:
            parts.append(_own_text(child))
    return "".join(parts)


def xlsx_paragraphs(path):
    """One line per non-empty row of each sheet of a .xlsx, cells joined
    with " | " (the values as stored; formulas give their last result)."""
    out = []
    with zipfile.ZipFile(path) as z:
        # part names are matched without case ("xl/worksheets/Sheet1.xml"
        # from some writers)
        names = z.namelist()
        shared = []
        strings = next((n for n in names if n.lower() == "xl/sharedstrings.xml"), None)
        if strings:
            for si in parse_xml(read_part(z, strings)):
                shared.append(_string(si))
        sheets = [n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml$", n, re.I)]
        for name in sorted(sheets, key=_natural):
            for row in parse_xml(read_part(z, name)).iter():
                if local(row.tag) != "row":
                    continue
                cells = [_cell_text(c, shared) for c in row if local(c.tag) == "c"]
                cells = [c.strip() for c in cells if c and c.strip()]
                if cells:
                    out.append(" | ".join(cells))
    return out


def _string(el):
    """The text of a string of a workbook, without the phonetic guides
    (rPh: how Japanese words are read) that Excel keeps beside it."""
    return "".join((t.text or "") if local(t.tag) == "t" else _string(t) for t in el if local(t.tag) != "rPh")


def _cell_text(cell, shared):
    kind = cell.get("t", "")
    if kind == "inlineStr":
        return _string(cell)
    value = next((v.text for v in cell if local(v.tag) == "v"), None)
    if value is None:
        return ""
    if kind == "s":
        try:
            return shared[int(value)]
        except (ValueError, IndexError):
            return ""
    return value


def converted_paragraphs(path):
    """Lines of an old Office file or RTF, converted by LibreOffice."""
    # a full path: a file name starting with "-" is not read as an option
    path = Path(path).resolve()
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise RuntimeError("LibreOffice (soffice) is needed for " + path.suffix + " files")
    with tempfile.TemporaryDirectory() as tmp:
        # its own LibreOffice user profile: two conversions at the same
        # time (two batches) share none, which made one of them fail
        profile = (Path(tmp) / "profile").resolve().as_uri()
        out = Path(tmp) / "out"
        out.mkdir()
        subprocess.run([soffice, f"-env:UserInstallation={profile}", "--headless",
                        "--convert-to", "txt:Text", "--outdir", str(out), str(path)],
                       check=True, capture_output=True, timeout=CONVERT_TIMEOUT)
        txt = next(out.glob("*.txt"), None)
        if not txt:
            return []
        # utf-8-sig: LibreOffice starts the text with a byte-order mark
        return [x for x in txt.read_text(encoding="utf-8-sig", errors="replace").splitlines()
                if x.strip()]


def pdf_paragraphs(path):
    """Paragraphs of a PDF's text layer (blank lines between them), without
    the letters nobody sees (pdf_lines.hidden_chars); for
    corpus/media_text.py. The batch reads PDF supplements as papers."""
    import pypdfium2 as pdfium
    out = []
    pdf = pdfium.PdfDocument(str(path))
    try:
        for page in pdf:
            textpage = page.get_textpage()
            try:
                chars = PageChars(textpage)
                text = text_without(chars, hidden_chars(page, chars))
            finally:
                textpage.close()
                page.close()
            out += [x for x in re.split(r"\n\s*\n|\r\n\r\n", text) if x.strip()]
    finally:
        pdf.close()
    return out


def text_without(chars, hidden):
    """The page text (chars: a pdf_doc.PageChars) without the characters
    with these indices. A line of nothing else goes as a whole: an empty
    one would end the paragraph there."""
    if not hidden:
        return chars.text
    import pypdfium2.raw as raw
    places = {raw.FPDFText_GetTextIndexFromCharIndex(chars.textpage.raw, k) for k in hidden}
    out, start = [], 0
    for line in chars.text.splitlines(keepends=True):
        # pdfium counts UTF-16 units: a letter outside the basic range is two
        units = line.encode("utf-16-le", "surrogatepass")
        units = [units[k:k + 2] for k in range(0, len(units), 2)]
        kept = b"".join(u for k, u in enumerate(units, start) if k not in places)
        start += len(units)
        rest = kept.decode("utf-16-le", "ignore")
        if rest == line or rest.strip():
            out.append(rest)
    return "".join(out)


def text_paragraphs(path):
    # Windows editors start a file with a byte-order mark: it says UTF-16
    # ("Unicode") or UTF-8, and is not text (utf-16 and utf-8-sig drop it)
    with open(path, "rb") as f:
        utf16 = f.read(2) in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
    text = Path(path).read_text(encoding="utf-16" if utf16 else "utf-8-sig", errors="replace")
    return [x for x in re.split(r"\n\s*\n", text) if x.strip()]


def paragraph_sentences(paragraphs):
    """Sentences of a list of paragraphs (soft hyphens and runs of
    spaces removed)."""
    out = []
    for p in paragraphs:
        p = re.sub(r"\s+", " ", p.replace("\u00ad", "")).strip()
        out += [x for _, x in split_sentences(p) if x.strip()]
    return out


def is_review_file(name):
    return bool(REVIEW.search(name))


def supplement_files(folder, paper_id, paper_file=None):
    """The files in a paper's supplement folder, sorted (case ignored), without the
    article's own files (PAPER_ID.N.xml/.nxml/.pdf/.txt/.json, as
    fetch_aws.py names them, and a file with the paper's own name)."""
    own = re.compile(rf"^{re.escape(paper_id)}(\.\d+)?\.(xml|nxml|pdf|txt|json)$", re.I)
    skip = Path(paper_file).name.lower() if paper_file else None
    return [p for p in sorted(Path(folder).iterdir(), key=lambda p: _natural(p.name.lower()))
            if p.is_file() and not own.match(p.name) and p.name.lower() != skip
            and not p.name.startswith(".")]


def read_supplement(path, profile=None):
    """(records, reason): the sentences of one file as run.read_paper
    gives them (part "supplement"), or [] and why the file was not read.
    profile: its table_text and pdf_reading are used for a PDF."""
    s = path.suffix.lower()
    if is_review_file(path.name):
        return [], "left out: peer review file"
    if s in IMAGES:
        return [], "not read: image (OCR is not done)"
    try:
        if s == ".pdf":
            from_pdf = _pdf_records(path, profile or {})
            return from_pdf, "" if from_pdf else "not read: no text layer"
        if s in OFFICE_ZIP:
            paragraphs = zip_paragraphs(path)
        elif s == ".xlsx":
            paragraphs = xlsx_paragraphs(path)
        elif s in TEXT:
            paragraphs = text_paragraphs(path)
        elif s in CONVERT:
            paragraphs = converted_paragraphs(path)
        else:
            return [], f"not read: file type {s or '(none)'}"
    except Exception as e:                       # noqa: BLE001 - one bad file is noted
        return [], f"not read: {type(e).__name__}: {e}".replace("\n", " ")[:200]
    records = [dict(sentence=x, page="", part=PART, section="", is_heading=False)
               for x in paragraph_sentences(paragraphs)]
    return records, "" if records else "not read: no text"


def _pdf_records(path, profile):
    if __package__:
        from .pdf_text import extract_sentences
    else:
        from pdf_text import extract_sentences
    # the parts of a paper (methods, references) do not apply: the whole
    # file is searched, with the sections it has. Raised digits are for
    # values and links for citations, which are not taken from supplements
    reading = {k: v for k, v in (profile.get("pdf_reading") or {}).items()
               if k not in ("superscripts", "link_citations")}
    return [dict(r, part=PART) for r in extract_sentences(
                path, table_text=profile.get("table_text") or "rows", pdf_reading=reading)
            if r["sentence"].strip()]


def search_supplements(profile, folder, paper_id, paper_file=None):
    """(hits, files): the hit rows of every supplement file of one paper
    (all sentences of each file are searched; the row's file is the
    supplement's name, its part "supplement"), and one dict per file:
    file, sentences, reason (empty if read)."""
    rows, files = [], []
    for path in supplement_files(folder, paper_id, paper_file):
        records, reason = read_supplement(path, profile)
        files.append(dict(file=path.name, sentences=len(records), reason=reason))
        if not records:
            continue
        # one Paper per file: context sentences stay in the file
        paper = Paper.from_records(records, meta=dict(paper_id=paper_id, file=path.name,
                                                      file_sha256=file_sha256(path)))
        rows += search(paper, profile)
    return mark_cues(rows, profile), files


def mark_cues(rows, profile):
    """Set supplement_cue on each row: "yes" if its profile entry has a
    supplement_pattern (e.g. a PRISMA checklist title or flow diagram
    caption) and the sentence matches it, "no" if it does not, "" if the
    entry has no supplement_pattern. Only rows with "yes" count for an
    item with `supplements: true` (judge.supplement_rows). Several
    entries may share a name: the sentence is checked against each one's
    supplement_pattern."""
    patterns = {}
    for dim, items in (profile.get("dimensions") or {}).items():
        for e in items if isinstance(items, list) else []:
            if isinstance(e, dict) and e.get("supplement_pattern"):
                patterns.setdefault((dim, e.get("name")), []).append(
                    rx(e["supplement_pattern"], bool(e.get("case_sensitive"))))
    for r in rows:
        found = patterns.get((r.get("dimension"), r.get("item")))
        if not found:
            r["supplement_cue"] = ""
            continue
        sentence = r.get("sentence", "")
        r["supplement_cue"] = "yes" if any(p.search(sentence) for p in found) else "no"
    return rows


def write_supplement_hits(rows, stream):
    """Write supplement hit rows (SUPPLEMENT_COLUMNS)."""
    writer = csv.DictWriter(stream, fieldnames=SUPPLEMENT_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)


def supplement_folder(root, paper_id):
    """ROOT/PAPER_ID, or a folder whose name differs only in case; None
    if there is none."""
    root = Path(root)
    if not root.is_dir():
        return None
    # the names as they are on disk (macOS and Windows ignore case when a
    # path is looked up); an exact match first. The listing is kept per
    # folder and its modification time, so a batch does not list the
    # folder again for every paper
    exact, by_lower = _folder_names(str(root), root.stat().st_mtime_ns)
    return exact.get(paper_id) or by_lower.get(paper_id.lower())


@functools.lru_cache(maxsize=8)
def _folder_names(root, mtime):
    """({name: path}, {lower-case name: first path in sorted order}) of
    the subfolders of root (mtime: part of the cache key only)."""
    exact, by_lower = {}, {}
    for p in sorted(p for p in Path(root).iterdir() if p.is_dir()):
        exact[p.name] = p
        by_lower.setdefault(p.name.lower(), p)
    return exact, by_lower
