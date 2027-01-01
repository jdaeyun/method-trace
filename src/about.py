"""What a paper says about itself: title, DOI, year and journal, and which
papers of a run are the same one twice.

XML: from the article's own metadata (xml_text.about_xml). PDF: only the DOI, and only when it is
clear which DOI is that of the paper; the title, year and journal of a PDF
would be guesses. With the DOI they can be looked up elsewhere (OpenAlex,
Crossref). Nothing is looked up here: no name or DOI leaves the computer.
"""
import re

if __package__:
    from .accuracy import read_csv
else:
    from accuracy import read_csv

ABOUT = ["title", "doi", "year", "journal"]
DOI_KEYS = ("doi", "WPS-ARTICLEDOI")     # where publishers write the DOI in a PDF's description
DOI_PAGES = 4       # pages looked at: a DOI printed on every page is on them
DOI = re.compile(r"10\.\d{4,9}/[^\s\"<>\ufeff\ufffe\u0002\u200b]+")
AFTER_SLASH = re.compile(r"(10\.\d{4,9}/)\s+")
# a DOI that goes on in the next line: broken after "/", "-", "_" or "(", or
# after a full stop if a digit or a small letter follows ("10.1016/j." +
# "envint.2023.1"), not a new sentence or address
BROKEN = re.compile(r"(10\.\d{4,9}/\S*(?:[/_\-(](?=[ ]?\r?\n\w)|\.(?=[ ]?\r?\n(?!www)[0-9a-z])))[ ]?\r?\n")
ENDS = ".,;:|]}'\u2019\u201d*"
PAGE_OF_DOI = re.compile(r"/(full|pdf|epdf|abstract)$")
# the DOI of a journal, or of a table, figure or file of a paper
NOT_A_PAPER = re.compile(r"\(issn\)|\.[tgs]\d{3}$", re.I)
SHORTEST = 4        # characters after "10.1234/": fewer are a cut DOI ("10.1016/j")


def _clean(doi):
    doi = PAGE_OF_DOI.sub("", doi.rstrip(ENDS))
    while doi.endswith(")") and doi.count(")") > doi.count("("):
        doi = doi[:-1].rstrip(ENDS)
    return doi


def dois(text):
    """The DOIs of papers written in a text, in order."""
    # pdfium gives one of these for a hyphen at the end of a line, and no line end
    text = text.replace("\ufffe", "-").replace("\x02", "-")
    text = BROKEN.sub(r"\1", AFTER_SLASH.sub(r"\1", text))
    return [d for d in map(_clean, DOI.findall(text))
            if len(d.split("/", 1)[1]) >= SHORTEST and not NOT_A_PAPER.search(d)]


def own_doi(info, pages):
    """The DOI of a PDF, "" if it is not clear. info: the values of the file's
    own description (its author, subject ...); pages: the text of its first
    pages. The description comes first. Then the first page that has a DOI
    decides (only page 1 or 2): the paper's is the only one there, or the
    only one of them that is also on another page. Letters and corrections
    name the DOI of another paper too, so of several none is taken."""
    for value in info:
        found = dois(value)
        if found:
            return found[0]
    on_page = [{d.lower(): d for d in reversed(dois(text))} for text in pages]
    for n, here in enumerate(on_page[:2]):
        if len(here) > 1:
            here = {k: d for k, d in here.items()
                    if any(k in other for m, other in enumerate(on_page) if m != n)}
            if len(here) != 1:
                return ""
        if here:
            return next(iter(here.values()))
    return ""


def about_pdf(doc):
    """{ABOUT: text} of an open pdf_doc.PdfDoc."""
    info = [str(v) for v in doc.pdf.get_metadata_dict().values()]
    info = [doc.pdf.get_metadata_value(key) for key in DOI_KEYS] + info
    pages = [doc.chars(n).text for n in range(min(DOI_PAGES, len(doc)))]
    return dict(dict.fromkeys(ABOUT, ""), doi=own_doi(info, pages))


def mark_same(rows):
    """Give each row of papers.csv (paper_id, file_sha256, doi) the column
    same_as: the first paper of the run with the same file or the same DOI,
    "" if there is none."""
    first = {}
    for row in rows:
        keys = [k for k in (row.get("file_sha256"), (row.get("doi") or "").lower()) if k]
        row["same_as"] = next((first[k] for k in keys if k in first), "")
        for k in keys:
            first.setdefault(k, row["same_as"] or row["paper_id"])


def same_note(rows):
    """What to tell about papers that are there twice ("" if none)."""
    same = [r for r in rows if r.get("same_as")]
    if not same:
        return ""
    names = ", ".join(f"{r['paper_id']} = {r['same_as']}" for r in same[:5])
    return (f"Papers that seem to be there twice, by the same file or the same DOI: {len(same)} of "
            f"{len(rows)} ({names}{', ...' if len(same) > 5 else ''}; column same_as of papers.csv). "
            "Each counts as a paper of its own in rates and samples: leave one of the two out and "
            "run the papers again.")


def same_note_of(papers_csv, ids):
    """same_note of a batch run's papers.csv, among the papers ids; "" if
    there is no such file, or an older one without same_as."""
    if not papers_csv.is_file():
        return ""
    return same_note([r for r in read_csv(papers_csv) if r.get("paper_id") in ids])
