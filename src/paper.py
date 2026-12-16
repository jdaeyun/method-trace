"""The sentences of one paper, with what is known about each of them.

run.read_paper gives one dict per sentence (sentence, page, part,
section, is_heading, and for some sentences table, row, col, ref_id,
cited_rids). The matcher and citations.py used to take these as
separate lists, one per field, so a new field had to be passed through
every function on the way to the hits. A Paper keeps them together:

    paper = Paper.from_records(records, meta={"paper_id": ..., ...})
    rows = search(paper, profile)

texts are the sentences as the matcher sees them (with
pdf_reading.superscripts, superscript digits are written as plain
digits); the records keep the sentences as read. A record's page and
part, and its CELL_FIELDS when not empty, go to the hits columns of
the same name (row_fields, used by matcher.hit_row). Standard library
only.
"""

# where a sentence from a table comes from (hits columns of the same name)
CELL_FIELDS = ("table", "row", "col")


class Paper:
    """The sentences of one paper.

    texts: the sentences the matcher reads.
    pages, sections, parts, headings: one value per sentence, or None
    when not known (a list of sentences given to search() by itself).
    records: one dict per sentence (run.read_paper), or None.
    meta: columns of every row (paper_id, file, file_sha256)."""

    def __init__(self, texts, pages=None, sections=None, parts=None, headings=None,
                 records=None, meta=None):
        self.texts = list(texts)
        self.pages = pages
        self.sections = sections
        self.parts = parts
        self.headings = headings
        self.records = records
        self.meta = dict(meta or {})
        # context sentences must be in the same section (or part): a
        # section title can repeat across parts, and a section without a
        # title keeps the one before it, so use both when both are given
        self.blocks = (list(zip(parts, sections)) if parts and sections
                       else sections or parts)

    @classmethod
    def from_records(cls, records, texts=None, meta=None):
        """A Paper from run.read_paper's sentence dicts. texts: the
        sentences as the matcher should see them (default: as read)."""
        return cls(texts if texts is not None else [r["sentence"] for r in records],
                   pages=[r["page"] for r in records],
                   sections=[r["section"] for r in records],
                   parts=[r["part"] for r in records],
                   headings=[bool(r.get("is_heading")) for r in records],
                   records=records, meta=meta)

    def __len__(self):
        return len(self.texts)

    def section(self, i):
        """The section of sentence i, or ""."""
        return self.sections[i] if self.sections else ""

    def field(self, i, name, default=""):
        """A field of sentence i's record (default if none)."""
        if self.records is None:
            return default
        return self.records[i].get(name, default)

    def row_fields(self, i):
        """The hits columns that come from sentence i itself: page and
        part when known, CELL_FIELDS when not empty (an XML table
        without a label has a row but no table name)."""
        out = {}
        if self.pages:
            out["page"] = self.pages[i]
        if self.parts:
            out["part"] = self.parts[i]
        if self.records is not None:
            for name in CELL_FIELDS:
                value = self.records[i].get(name, "")
                if value != "":
                    out[name] = value
        return out
