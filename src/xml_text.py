"""Read the text of a paper in JATS XML (the format of PubMed Central and
many publishers) and split it into sentences.

The output has the same form as pdf_text.extract_sentences, so the rest of
the tool works the same way. JATS marks sections, so the part of the paper
comes from the XML structure, not from guessing which lines are headings.
There are no page numbers in JATS: page is empty.

Only the Python standard library is used. Python's XML parser does not load
external files or DTDs.
"""
import re
import xml.etree.ElementTree as ET
from xml.parsers import expat

if __package__:
    from .about import ABOUT
    from .letter_marks import LOWERED, RAISED, Letters
    from .pdf_front import mark_unheaded_introduction
    from .sentences import (SIGNS, TEN, TIMES, exponent_sign, normalise_hyphens, plain_letters,
                            split_sentences)
    from .pdf_quality import report_table_errors
    from .section_names import METHODS_LIKE, REFERENCE_TITLES, common_part, top_level_part
    from .table_columns import is_value
    from .table_grid import TABLE_FAULT, cell_units, filled_columns, join_indent, label_cells
    from .table_heads import VALUE_START
else:
    from about import ABOUT
    from letter_marks import LOWERED, RAISED, Letters
    from pdf_front import mark_unheaded_introduction
    from sentences import (SIGNS, TEN, TIMES, exponent_sign, normalise_hyphens, plain_letters,
                           split_sentences)
    from pdf_quality import report_table_errors
    from section_names import METHODS_LIKE, REFERENCE_TITLES, common_part, top_level_part
    from table_columns import is_value
    from table_grid import TABLE_FAULT, cell_units, filled_columns, join_indent, label_cells
    from table_heads import VALUE_START

# sec-type values used in JATS, and the part each one starts
SEC_TYPES = {
    "intro": "introduction", "introduction": "introduction", "background": "introduction",
    "methods": "methods", "materials|methods": "methods", "materials": "methods",
    "subjects": "methods", "cases": "methods",
    "results": "results", "findings": "results",
    "discussion": "discussion", "conclusions": "discussion", "conclusion": "discussion",
    "supplementary-material": "back_matter", "display-objects": "tables_figures",
    # Europe PMC puts the back matter in the body, marked like this
    "ack": "back_matter", "contrib-info": "back_matter", "coi-statement": "back_matter",
    "funding-information": "back_matter", "data-availability": "back_matter",
    "ref-list": "references",
}
# fn-type and notes-type values of statements, and the section name each
# is read under when the footnote or notes have no title of their own
# (review 10, December 2026): profiles find them by section title
STATEMENT_TYPES = {
    "coi-statement": "Competing interests", "conflict": "Competing interests",
    "conflict-of-interest": "Competing interests", "conflicts-of-interest": "Competing interests",
    "financial-disclosure": "Funding", "supported-by": "Funding",
    "funding-information": "Funding", "funding": "Funding", "funding-statement": "Funding",
    "data-availability": "Data availability", "accession-codes": "Accession codes",
    "code-availability": "Code availability",
}


def statement_section(el, default):
    """The section of a footnote or notes: its title, else the name of a
    statement type (STATEMENT_TYPES), else default."""
    title = find(el, "title")
    text = text_of(title) if title is not None else ""
    kind = (el.get("fn-type") or el.get("notes-type") or "").lower()
    return text or STATEMENT_TYPES.get(kind) or default


# Elements whose text is not part of the running text around them
FLOATS = {"table-wrap", "fig", "table-wrap-group", "fig-group", "disp-formula",
          "supplementary-material", "graphic", "media",
          # a funder's registry DOI ("10.13039/501100003453") before its name
          "institution-id"}
# Elements that hold blocks of text (walked into, not read as one sentence)
CONTAINERS = {"list", "list-item", "disp-quote", "boxed-text", "statement",
              "def-list", "def-item", "def", "glossary", "notes", "app", "app-group"}


# Elements that start a new block of text: a space goes around their text,
# so "</p><p>" inside a caption does not join two sentences
BLOCKS = {"p", "title", "label", "caption", "list-item", "td", "th", "tr", "sec",
          "table-wrap-foot", "fn", "ref", "mixed-citation", "element-citation",
          "person-group", "name", "surname", "given-names", "source", "year",
          "article-title", "kwd", "break",
          # an award group's funder and award number ("Council AB-123")
          "funding-source", "award-id", "principal-award-recipient"}


# The TeX of a formula is a whole document ("\documentclass[12pt]{minimal}
# ... \begin{document}$$I^2 \ge 50$$\end{document}"): only the formula is
# text, without the marks of TeX, and with the signs that values and units use
TEX_BODY = re.compile(r"\\begin\{document\}(.*?)\\end\{document\}", re.S)
TEX_SIGNS = {"pm": "±", "ge": "≥", "geq": "≥", "geqslant": "≥", "le": "≤", "leq": "≤",
             "leqslant": "≤", "times": "×", "sim": "~", "approx": "≈", "cdot": "·",
             "neq": "≠", "ne": "≠", "gt": ">", "lt": "<", "rightarrow": "→", "to": "→",
             "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "kappa": "κ",
             "lambda": "λ", "mu": "μ", "rho": "ρ", "sigma": "σ", "tau": "τ", "chi": "χ",
             "omega": "ω", "Delta": "Δ", "circ": "°", "infty": "∞"}


# "10^{-5}" or "{10}^{-5}", not "x_{10}^2"
TEX_POWER = re.compile(rf"(?<!_)(?<!_\{{)({TEN})\s*\}}?\s*\^\s*\{{?\s*([{SIGNS}]?)\s*(?=\d)")
CARET = "\ue010"        # stands for the "^" that stays while the others are taken out


def _tex_sign(m):
    sign = TEX_SIGNS.get(m.group(1), " ")
    return sign + ("" if m.group(3) and (sign.isalpha() or sign == "°") else m.group(2))


def tex_text(tex):
    """The formula of a <tex-math> as plain text: "$$I^2 \\ge 50\\%$$" ->
    "I2 ≥ 50%". The space after a command only ends its name in TeX; it
    is kept after a relation or operator, and before anything but a
    letter or digit ("\\alpha = 0.7", but "37^\\circ C" -> "37°C")."""
    body = TEX_BODY.search(tex)
    tex = body.group(1) if body else tex
    tex = re.sub(r"\\[,:;! ]|~", " ", tex)     # spaces
    tex = re.sub(r"\\([A-Za-z]+)(\s*)(?=(\w?))", _tex_sign, tex)
    # the only "^" that stays is that of a power of ten
    tex = TEX_POWER.sub(rf"\g<1>{CARET}\g<2>", tex)
    return re.sub(r"\s+", " ", re.sub(r"[\\${}^_]", "", tex)).strip().replace(CARET, "^")


# Powers of ten: what stands before the exponent, and an exponent; a sign
# may be raised alone ("10<sup>-</sup>5")
ENDS_IN_TEN = re.compile(rf"{TEN}\s*$")
# ... with decimals, a range or an error ("5.7", "3-4", "7.9±0.1"), not "th" or "3,4"
_EXPONENT = r"\d{1,3}(?:\.\d+)?"
EXPONENT = re.compile(rf"\s*([{SIGNS}]?)\s*({_EXPONENT}(?:\s*[{SIGNS}±]\s*[{SIGNS}]?{_EXPONENT})?)\s*")
TIMES_TEN = re.compile(rf"[{TIMES}]\s*10\s*$")


def exponent(before, child, inner, after):
    """The exponent of a power of ten with "^" before it, if the text before
    ends in 10 and the raised child (inner: its text) is its exponent, else
    None: "5 x 10<sup>5</sup> cells" is "5 x 10^5 cells", not "5 x 105
    cells". after: the element after child, or None."""
    if not ENDS_IN_TEN.search(before) or any(local(c.tag) == "xref" for c in child.iter()):
        return None
    m = EXPONENT.fullmatch(inner)
    if m:
        return "^" + exponent_sign(m[1]) + m[2].rstrip()
    sign = inner.strip()
    if len(sign) == 1 and sign in SIGNS:
        raised = after is not None and local(after.tag) == "sup" and not child.tail and (after.text or "")[:1].isdigit()
        if raised or TIMES_TEN.search(before) and (child.tail or "")[:1].isdigit():
            return "^" + exponent_sign(sign)
    return None


# The text of a citation by number: "3", "[3]", "3-5", "3,5"
# (v0.38: also numbers with only a space between, "102 103" in BMJ Open)
NUMERIC_CITATION = re.compile(r"[\[(]?\s*\d{1,3}(\s*(?:[,–-]|\s)\s*\d{1,3})*\s*[\])]?")


def local(tag):
    """Tag name without a namespace ("{http://...}math" -> "math")."""
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def find(el, name):
    """First child of el with this tag name, with or without a namespace."""
    return next((c for c in el if local(c.tag) == name), None)


def findall(el, name):
    """Children of el with this tag name, with or without a namespace."""
    return [c for c in el if local(c.tag) == name]


CONTRIB_SECTION = "Author contributions"
FUNDING_SECTION = "Funding"
# Springer's metadata names the university that pays the open-access fee as
# a funder, without a number, beside the statement <open-access>
OPEN_ACCESS_SECTION = "Open access"
# a <custom-meta> value with at least this many words is a statement
# ("Data Availability: All relevant data are within the paper"), not a
# flag ("OPEN-ACCESS: TRUE")
META_SENTENCE_WORDS = 2


def is_contrib(fn):
    """A footnote with the authors' contributions (fn-type "con")."""
    return (fn.get("fn-type") or "").lower() in ("con", "contrib", "contribution",
                                                 "contributions")


def find_deep(el, name):
    """First element below el with this tag name, at any depth."""
    return next((c for c in el.iter() if local(c.tag) == name and c is not el), None)


# Marks around an author-year citation while the text is built, so its
# place in the finished text is known (private-use characters, removed
# before the text is returned)
CITE_START, CITE_END = "\ue000", "\ue001"


RAISED_IN_MATH = {"mn", "mrow", "mo", "mstyle"}   # what may be the exponent of a MathML <msup>
AFTER_NUMBER = re.compile(r"\d%?$")
LOOK_BACK = 8           # pieces of text looked at for the "x 10" before an exponent


def text_of(el, skip=FLOATS, cites=None, cell=False):
    """All text in el, without the text of elements in skip, with spaces
    tidied. cites: if a list is given, each citation that is not a number
    ("Thomas and Harden, 2008": author-year style) is added to it as
    (text of the citation, [rid, ...], offset in the returned text), so
    it can be found in the reference list by its id (v0.39) and given to
    the sentence it stands in (not to an earlier sentence with the same
    text, such as a search date "2007"). cell: el is a cell of a table; a
    raised number right after a number gets a "^": "4<sup>1</sup>" is
    "4^1", not 41 (pdf_lines.with_raised_numbers)."""
    parts = []
    found = []

    def walk(e):
        if e.text:
            parts.append(e.text)
        for n, child in enumerate(e):
            name = local(child.tag)
            if name == "xref" and child.get("ref-type") == "bibr":
                cited = "".join(child.itertext()).strip()
                if NUMERIC_CITATION.fullmatch(cited):
                    # "synthesis <sup>3</sup>" -> "synthesis [3]", so the
                    # number is found as a citation (see citations.py)
                    # "102 103" -> "[102,103]"
                    inner = re.sub(r"(?<=\d)\s+(?=\d)", ",", cited.strip("[]() "))
                    parts.append("[" + inner + "]")
                    if child.tail:
                        parts.append(child.tail)
                    continue
                if cites is not None and child.get("rid") and cited:
                    found.append((normalise_hyphens(re.sub(r"\s+", " ", cited)),
                                  child.get("rid").split()))
                    parts.append(CITE_START)
                    walk(child)
                    parts.append(CITE_END)
                    if child.tail:
                        parts.append(child.tail)
                    continue
            if name == "sup" or name in RAISED_IN_MATH and child is not e[0] and local(e.tag) == "msup":
                power = exponent("".join(parts[-LOOK_BACK:]), child, "".join(child.itertext()),
                                 e[n + 1] if n + 1 < len(e) else None)
                if power:
                    while parts and not parts[-1].strip():
                        parts.pop()
                    parts[-1] = parts[-1].rstrip()
                    parts.append(power)
                    if child.tail:
                        parts.append(child.tail)
                    continue
                before = "".join(parts[-LOOK_BACK:])
                if (cell and AFTER_NUMBER.search(before) and not ENDS_IN_TEN.search(before)
                        and "".join(child.itertext())[:1].isdigit()
                        and not any(c.get("ref-type") == "bibr" for c in child.iter())):
                    parts.append("^")
            if name == "tex-math":
                # beside the same formula in MathML it is not read
                if not any(local(c.tag) == "math" for c in e):
                    parts.append(tex_text("".join(child.itertext())))
            elif name not in skip:
                block = name in BLOCKS
                if block:
                    parts.append(" ")
                walk(child)
                if block:
                    parts.append(" ")
            if child.tail:
                parts.append(child.tail)

    walk(el)
    text = plain_letters(join_citations(re.sub(r"\s+", " ", "".join(parts)).strip()))
    if not found:
        return text
    # take the marks out; a space on both sides of a mark becomes one
    out, starts = [], []
    for ch in text:
        if ch == CITE_START:
            starts.append(len(out))
        elif ch == CITE_END:
            pass
        elif ch == " " and out and out[-1] == " ":
            pass
        else:
            out.append(ch)
    clean = "".join(out)
    lead = len(clean) - len(clean.lstrip())
    clean = clean.strip()
    for (label, rids), start in zip(found, starts):
        start = max(start - lead, 0)
        while start < len(clean) and clean[start] == " ":
            start += 1
        cites.append((label, rids, start))
    return clean


# Two citations next to each other: "[1]–[5]", "[1],[2]", "[1] [2]" (a range or list
# written as one <xref> per number). Joined into one citation, "[1–5]" and
# "[1,2]", so the numbers between are counted and the sentence ends after it.
NEXT_CITATIONS = re.compile(r"\[(\d{1,3}(?:\s*[,;–-]\s*\d{1,3})*)\]\s*([,;–-]?)\s*"
                            r"\[(\d{1,3}(?:\s*[,;–-]\s*\d{1,3})*)\]")
DOUBLE_BRACKETS = re.compile(r"\[\[(\d{1,3}(?:\s*[,;–-]\s*\d{1,3})*)\]\]")


def join_citations(text):
    while True:
        # "[14] [15]" (only a space between) is a list too
        joined = NEXT_CITATIONS.sub(lambda m: f"[{m[1]}{m[2] or ','}{m[3]}]", text)
        joined = DOUBLE_BRACKETS.sub(r"[\1]", joined)
        if joined == text:
            return text
        text = joined


# The number and the stop of a title written into it ("3. Results",
# "IV. Discussion", "Methods:"): not part of the name
_TITLE_NUMBER = re.compile(r"^(?:\d{1,2}(?:\.\d{1,2})*|[IVX]{1,5}(?=[.)]))\s*[.)|]?\s*(?=[A-Z])|[.:]$")


def sec_part(sec, title, part, top_level):
    """The part of the paper after this section heading.
    - sec-type, if the XML gives one, decides.
    - Common names start their part ("Methods", "Findings"), also with
      a number or a stop written into the title ("3. Results", "Methods:").
    - A top-level section with another name is "methods" if the name is
      about methods ("Search strategy"), else "other".
    - A methods-like subsection in the introduction, in "other", or before
      any part starts the methods part ("Review approach" > "Searching").
    - Other subsections stay in the part of their section: a subsection of
      the Methods called "Summary" or "Limitations" is still Methods.
    - A subsection of the Results or Discussion stays there, even with
      sec-type "methods" or a methods-like title ("Data synthesis" as a
      Results subsection); only a reference list or supplementary material
      inside leaves it. A top-level Methods after the Results (Nature
      style) still starts methods. (v0.38)
    """
    sec_type = (sec.get("sec-type") or "").lower()
    title = _TITLE_NUMBER.sub("", title.strip())
    if not top_level and part in ("results", "discussion"):
        if sec_type == "ref-list" or REFERENCE_TITLES.match(title.strip()):
            return "references"
        if sec_type == "supplementary-material":
            return "back_matter"
        return part
    if sec_type in SEC_TYPES:
        return SEC_TYPES[sec_type]
    if REFERENCE_TITLES.match(title.strip()):
        return "references"
    if part == "references":
        return "back_matter"             # nothing after these goes back to methods
    if part == "back_matter":
        # a supplementary-material section before the Methods (review of
        # v0.34): a top-level common heading starts its part again
        common = common_part(title) if top_level else None
        return common if common in ("introduction", "methods", "results", "discussion") \
            else "back_matter"
    if not top_level and part not in ("unknown", "introduction", "other"):
        # A subsection of the Methods called "Summary" or "Limitations"
        # stays in the Methods
        return part
    common = common_part(title)
    if common:
        return common
    if top_level:
        return top_level_part(title, part)
    if METHODS_LIKE.search(title):
        return "methods"
    return part


def outside_cells(el, tag):
    """The elements named tag under el, not looking inside table cells
    (td, th): a table nested in a cell is read as the cell's text, not a
    second time as rows of its own."""
    for child in el:
        name = local(child.tag)
        if name == tag:
            yield child
        if name not in ("td", "th"):
            yield from outside_cells(child, tag)


def first_rows_as_header(cells):
    """The cells of an XML table that marks no header (no <thead>, no row
    of <th>), with the row that names the columns made one: the first row,
    or the one under a title over all columns. It has texts in more than
    half of the columns, none of them a value, and most columns after the
    first hold mostly values under it. Under a heading over several
    columns the next row is a header row by the same signs."""
    width = max((c["col"] + c["col_span"] - 1 for c in cells), default=0)
    rows = {}
    for c in cells:
        rows.setdefault(c["row"], []).append(c)

    def names(r):
        row = rows[r]
        below = {k: [is_value(c["text"]) for c in cells if c["row"] > r and c["col"] == k and c["col_span"] == 1]
                 for k in filled_columns(row) - {1}}
        of_values = [2 * sum(v) > len(v) for v in below.values() if v]
        return (not any(is_value(c["text"]) or c["col"] > 1 and VALUE_START.match(c["text"]) for c in row)
                and 2 * sum(of_values) > len(of_values))

    order = sorted(rows)
    at = 0
    if order and len(rows[order[0]]) == 1 and rows[order[0]][0]["col_span"] == width > 1:
        at = 1
    if len(order) <= at + 1 or 2 * len(filled_columns(rows[order[at]])) <= width or not names(order[at]):
        return cells
    if any(1 < c["col_span"] < width for c in rows[order[at]]) and len(order) > at + 2 and names(order[at + 1]):
        at += 1
    return [dict(c, role="header") if c["row"] <= order[at] else c for c in cells]


# spaces that are written on purpose, unlike those of the file's layout
FIXED_SPACES = re.compile(r"[ \t\r\n]*((?:[\u00a0\u2000-\u200a\u3000][ \t\r\n]*)+)")
PADDING = re.compile(r"(?:padding-left|margin-left|text-indent)\s*:\s*(-?\d*\.?\d+)\s*(px|pt|r?em|%)?", re.I)


def cell_indent(cell):
    """How far the text of a table cell is indented: by fixed spaces before
    it or by its style (padding-left, text-indent; also that of the elements
    its text starts in). The unit is about the height of the letters. A
    first line that hangs out to the left of the others takes its part off."""
    m = FIXED_SPACES.match("".join(cell.itertext()))
    indent = 0.5 * sum(ch not in " \t\r\n" for ch in m.group(1)) if m else 0
    el = cell
    while el is not None:
        for size, unit in PADDING.findall(el.get("style") or ""):
            indent += float(size) / (1 if unit.lower().endswith("em") else 10)
        el = None if (el.text or "").strip() else next(iter(el), None)
    return max(indent, 0)


def table_cells_xml(wrap):
    """Cells of the tables in a <table-wrap>, as in table_grid: row and
    column (from 1, over the whole table), spans, role (header: rows in
    <thead>, or rows of <th> cells only when there is no <thead>, or by
    what they say when the table marks none (first_rows_as_header); else
    body), text, column heading and row label. A cell that spans rows or
    columns is given once, at its first row and column; it is the row
    label of every row it spans. Several <table> elements in one wrap
    (a table in parts) follow each other, each with its own header."""
    cells = []
    row_base = 0
    for table in outside_cells(wrap, "table"):
        rows = list(outside_cells(table, "tr"))
        head = {id(tr) for part in outside_cells(table, "thead")
                for tr in outside_cells(part, "tr")}
        taken = set()  # (row, col) covered by an earlier cell
        part_cells = []
        for r, tr in enumerate(rows, 1):
            col = 1
            tds = [c for c in tr if local(c.tag) in ("td", "th")]
            header = id(tr) in head or (not head and tds and all(local(c.tag) == "th" for c in tds))
            for c in tds:
                while (r, col) in taken:
                    col += 1
                try:
                    # at most MAX_SPAN columns, as in HTML (a huge colspan
                    # would fill memory with covered cells)
                    cspan = min(MAX_SPAN, max(1, int(c.get("colspan") or 1)))
                    rspan = max(1, int(c.get("rowspan") or 1))
                except ValueError:
                    cspan = rspan = 1
                rspan = min(rspan, len(rows) - r + 1)
                for dr in range(rspan):
                    for dc in range(cspan):
                        taken.add((r + dr, col + dc))
                text = normalise_hyphens(text_of(c, skip=set(), cell=True))
                if text:
                    part_cells.append(dict(row=row_base + r, col=col, col_span=cspan,
                                           row_span=rspan, indent=cell_indent(c),
                                           role="header" if header else "body", text=text))
                col += cspan
        if not any(c["role"] == "header" for c in part_cells):
            part_cells = first_rows_as_header(part_cells)
        cells += label_cells(join_indent(part_cells))
        row_base += len(rows)
    return cells


class XmlReader:
    """Reads one JATS article into sentence dicts (extract_sentences_xml).
    out: the dicts so far; tables: the list to fill, or None; errors: a
    list of ("", error) for each table whose cells could not be made (a
    fault of the tool): the paper is read all the same."""

    def __init__(self, root, tables=None, table_text="rows"):
        self.root, self.tables, self.table_text = root, tables, table_text
        self.out, self.errors = [], []
        self.seen_tables = set()
        self.float_numbers = {}   # id of a <table-wrap> or <fig> -> its number in the paper
        self.unlabelled = {}   # id of a <table-wrap> without a label -> its name
        # Numbered references: if the text cites references by number ("[54]"),
        # entries without a label get their place in the list as number, as in
        # a PDF ("54. Doe J ..."). See citations.py.
        # position of each reference in the paper (1, 2, 3 ...), by element
        self.position = {id(r): n for n, r in
                         enumerate((r for r in root.iter() if local(r.tag) == "ref"), 1)}
        bibr = ["".join(x.itertext()).strip() for x in root.iter()
                if local(x.tag) == "xref" and x.get("ref-type") == "bibr"]
        self.numbered_refs = bool(bibr) and sum(bool(re.match(r"^[\[(]?\d", b)) for b in bibr) >= 0.6 * len(bibr)

    def add(self, text, part, section, heading=False, cites=()):
        """Sentences of a text (or one heading) as rows."""
        if not text:
            return
        text, section = normalise_hyphens(text), normalise_hyphens(section)
        if heading:
            self.out.append(dict(page="", part=part, section=section, sentence=text,
                                 is_heading=True))
            return
        # author-year citations (text, rids, offset) go to the sentence
        # they stand in, by their place in the text (v0.39)
        for start, s in split_sentences(text):
            start += text[start:].find(s[:1]) if s else 0   # leading spaces
            found = [(rids, label, off - start) for label, rids, off in cites
                     if start <= off < start + len(s)]
            row = dict(page="", part=part, section=section, sentence=s, is_heading=False)
            if found:
                row["cited_rids"] = found
            self.out.append(row)

    def table_name(self, f, label, section):
        """A table's name: its label, or for a table without one "Table
        (no label: section)", numbered from the second in the paper
        ("Table (no label 2: section)")."""
        if label:
            return normalise_hyphens(label)
        if id(f) not in self.unlabelled:
            n = len(self.unlabelled) + 1
            number = f" {n}" if n > 1 else ""
            where = normalise_hyphens(section).strip()
            self.unlabelled[id(f)] = (f"Table (no label{number}: {where})" if where
                                      else f"Table (no label{number})")
        return self.unlabelled[id(f)]

    def floats(self, el, section):
        """Tables and figures inside el: caption sentences, then one row per
        table row."""
        for f in el.iter():
            name = local(f.tag)
            if name not in ("table-wrap", "fig"):
                continue
            label = text_of(find(f, "label")) if find(f, "label") is not None else ""
            sec = label or section
            number = self.float_numbers.setdefault(id(f), len(self.float_numbers) + 1)
            first = len(self.out)
            table = self.table_name(f, label, section) if name == "table-wrap" else ""
            cells, fault = None, ""   # the table's cells, read once
            if name == "table-wrap" and (self.tables is not None or self.table_text == "cells"):
                try:
                    cells = table_cells_xml(f)
                except Exception as e:                       # noqa: BLE001
                    cells, fault = [], TABLE_FAULT.format(type(e).__name__)
                    self.errors.append(("", e))
            if self.tables is not None and name == "table-wrap" and id(f) not in self.seen_tables:
                self.seen_tables.add(id(f))
                cap = find(f, "caption")
                self.tables.append(dict(table=table, page="",
                                        caption=normalise_hyphens(text_of(cap, skip=set()))
                                        if cap is not None else "",
                                        cells=cells, float=number))
                if fault:
                    self.tables[-1]["check"] = fault
            if label:
                self.add(label, "tables_figures", sec, heading=True)
            caption = find(f, "caption")
            if caption is not None:
                self.add(text_of(caption, skip=set()), "tables_figures", sec)
            # rows of a table's cells are marked in_table: values.py reads
            # them from the cells, not from the text
            by_cells = self.table_text == "cells" and name == "table-wrap" and not fault
            if by_cells:
                for u in cell_units(cells):
                    self.out.append(dict(page="", part="tables_figures", section=sec,
                                         sentence=u["text"], is_heading=False, in_table=True,
                                         table=table, row=u["row"],
                                         col=u["col"] or ""))
            n_tr = 0
            for tr in (outside_cells(f, "tr")
                       if not by_cells else ()):
                n_tr += 1
                cells = [text_of(c, skip=set(), cell=True) for c in tr if local(c.tag) in ("td", "th")]
                row = normalise_hyphens(" | ".join(c for c in cells if c))
                if row:
                    self.out.append(dict(page="", part="tables_figures", section=sec,
                                         sentence=row, is_heading=False, in_table=True,
                                         table=table, row=n_tr, col=""))
            for fn in f.iter():
                if local(fn.tag) == "table-wrap-foot":
                    self.add(text_of(fn, skip=set()), "tables_figures", sec)
            for row in self.out[first:]:
                row["float"] = number       # which table or figure: labels can repeat or be missing

    def refs(self, ref_list):
        """One row per reference."""
        for ref in ref_list.iter():
            if local(ref.tag) != "ref":
                continue
            text = text_of(ref, skip=set())
            if self.numbered_refs and find(ref, "label") is None:
                text = f"{self.position[id(ref)]}. {text}"
            self.out.append(dict(page="", part="references", section="References",
                                 sentence=normalise_hyphens(text), is_heading=False,
                                 ref_id=ref.get("id") or ""))

    def block(self, el, state, fixed_part=False):
        """Walk a block of the paper. state: dict with part and section.
        If fixed_part, headings change the section but not the part (in the
        abstract and the back matter)."""
        for child in el:
            name = local(child.tag)
            if name == "sec":
                title_el = find(child, "title")
                title = text_of(title_el) if title_el is not None else ""
                part = state["part"]
                if not fixed_part:
                    part = sec_part(child, title, state["part"], state.get("top", False))
                # A section's part carries on to the sections after it at the
                # top level, and from a subsection only out of an unclear
                # part: a subsection may start the Methods ("Review approach"
                # > "Searching"), and later sections continue in it, as in a
                # PDF. A subsection of the Methods with sec-type
                # "supplementary-material" must not turn the rest of the
                # Methods into back matter, nor one of the Introduction the
                # rest of the paper.
                loose = state["part"] in ("unknown", "introduction", "other")
                if state.get("top", False) or loose and part != "back_matter":
                    state["part"] = part
                if title:
                    state["section"] = title
                    self.add(title, part, title, heading=True)
                inner = dict(state, part=part, top=False)
                self.block(child, inner, fixed_part)
                if loose and inner["part"] != "back_matter":
                    state["part"] = inner["part"]
                state["section"] = inner["section"]
            elif name in ("title", "label"):
                continue                  # handled by the section above
            elif name == "p":
                cites = []
                self.add(text_of(child, cites=cites), state["part"], state["section"], cites=cites)
                self.floats(child, state["section"])
            elif name in ("table-wrap", "fig", "table-wrap-group", "fig-group"):
                self.floats(child, state["section"])
            elif name == "ref-list":
                self.refs(child)
            elif name in ("notes", "app"):
                # their own title names them ("Authors' contributions" in
                # Declarations notes); the section goes back afterwards
                title_el = find(child, "title")
                title = text_of(title_el) if title_el is not None else ""
                kind = (child.get("notes-type") or "").lower()
                if not title and "contrib" in kind:
                    title = CONTRIB_SECTION
                title = title or STATEMENT_TYPES.get(kind, "")
                inner = dict(state, section=title or state["section"], top=False)
                if title_el is not None and title:
                    self.add(title, state["part"], title, heading=True)
                self.block(child, inner, fixed_part)
            elif name == "fn-group":
                self.block(child, state, fixed_part)
            elif name == "fn":
                self.footnote(child, state, fixed_part)
            elif name == "boxed-text":
                self.box(child, state, fixed_part)
            elif name in CONTAINERS:
                self.block(child, state, fixed_part)

    def box(self, box, state, fixed_part=False):
        """A box is running text of the part that it stands in. Its own title
        ("Box 1 Eligibility criteria", "Key messages") names the section
        until the box ends."""
        caption = find(box, "caption")
        title = find(caption if caption is not None else box, "title")
        name = " ".join(text_of(el) for el in (find(box, "label"), title) if el is not None).strip()
        if name:
            self.add(name, state["part"], name, heading=True)
        inner = dict(state, section=name or state["section"], top=False)
        if caption is not None:     # its paragraphs; the title is read
            self.block(caption, inner, fixed_part)
        self.block(box, inner, fixed_part)

    def footnote(self, fn, state, fixed_part=True):
        """A footnote: the authors' contributions get their own section.
        Its text may be in paragraphs or written straight in the <fn>."""
        inner = dict(state, section=CONTRIB_SECTION if is_contrib(fn)
                     else statement_section(fn, state["section"]), top=False)
        if any(local(c.tag) == "p" or local(c.tag) in CONTAINERS for c in fn):
            self.block(fn, inner, fixed_part)
        else:
            self.add(text_of(fn, skip=FLOATS | {"label"}), inner["part"], inner["section"])

    def read(self):
        """All sentence dicts of the article, front to back."""
        meta = find_deep(self.root, "article-meta")
        self.front(meta)
        self.body()
        self.back()
        self.front_statements(meta)
        self.floats_groups()
        return self.out

    def front(self, meta):
        """Front: title, abstracts, keywords."""
        if meta is None:
            return
        group = find_deep(meta, "title-group")
        title = find_deep(group if group is not None else meta, "article-title")
        if title is not None:
            self.add(text_of(title), "title", "Title")
        for abstract in findall(meta, "abstract"):
            kind = abstract.get("abstract-type", "")
            state = {"part": "abstract", "section": "Abstract" + (f" ({kind})" if kind else "")}
            self.block(abstract, state, fixed_part=True)
        for kwd_group in findall(meta, "kwd-group"):
            words = [text_of(k) for k in findall(kwd_group, "kwd")]
            if words:
                self.out.append(dict(page="", part="keywords", section="Keywords",
                                     sentence=normalise_hyphens("; ".join(words)),
                                     is_heading=False))

    def body(self):
        """Body: the parts come from the sections."""
        body = find(self.root, "body")
        if body is not None:
            self.block(body, {"part": "unknown", "section": "", "top": True})

    def back(self):
        """Back: references, acknowledgements, declarations, appendices."""
        back = find(self.root, "back")
        if back is None:
            return
        for child in back:
            name = local(child.tag)
            if name == "ref-list":
                heading = find(child, "title")
                self.add(text_of(heading) if heading is not None else "References",
                         "references", "References", heading=True)
                self.refs(child)
            elif name in ("ack", "fn-group", "app-group", "sec", "notes", "glossary"):
                # an empty <title/> falls back to the statement type too
                heading = find(child, "title")
                section = statement_section(child, name)
                if heading is not None and text_of(heading):
                    self.add(section, "back_matter", section, heading=True)
                self.block(child, {"part": "back_matter", "section": section}, fixed_part=True)

    def front_statements(self, meta):
        """Statements kept in the front matter, read as back matter so that
        profiles can keep them by section (dimension_sections) or by part:
        the footnotes of <author-notes> (authors' contributions as section
        "Author contributions", others under their title or fn-type, e.g.
        "COI-statement"), the <funding-group> (section "Funding": the
        funding statement and each award group's funder and award id) and
        a <custom-meta> whose value is a sentence (PLOS: "Data
        Availability"), and <notes> in <front> beside the article-meta.
        December 2026; before, only the contributions."""
        if meta is None:
            return
        for notes in findall(meta, "author-notes"):
            for fn in notes.iter():
                if local(fn.tag) != "fn":
                    continue
                if is_contrib(fn):
                    section = CONTRIB_SECTION
                else:
                    section = statement_section(fn, fn.get("fn-type") or "Author notes")
                self.footnote(fn, {"part": "back_matter", "section": section})
        # JATS 1.3 puts the funding group inside <support-group>
        groups = findall(meta, "funding-group") + [
            g for sg in findall(meta, "support-group") for g in findall(sg, "funding-group")]
        for group in groups:
            fee = find(group, "open-access") is not None and find(group, "funding-statement") is None
            for child in group:
                name = local(child.tag)
                if name in ("funding-statement", "award-group"):
                    text = text_of(child)
                    if text:
                        payer = fee and name == "award-group" and find(child, "award-id") is None
                        self.add(text, "back_matter",
                                 OPEN_ACCESS_SECTION if payer else FUNDING_SECTION)
        # <front><notes> (beside the article-meta): read like <back><notes>
        front = find_deep(self.root, "front")
        notes_text = ""
        for notes in findall(front, "notes") if front is not None else []:
            heading = find(notes, "title")
            section = statement_section(notes, "notes")
            if heading is not None and text_of(heading):
                self.add(section, "back_matter", section, heading=True)
            self.block(notes, {"part": "back_matter", "section": section}, fixed_part=True)
            notes_text += " " + text_of(notes)
        for meta_group in findall(meta, "custom-meta-group"):
            for item in findall(meta_group, "custom-meta"):
                name = find(item, "meta-name")
                value = find(item, "meta-value")
                if name is None or value is None:
                    continue
                label, text = text_of(name), text_of(value)
                # PLOS gives the data availability statement in the front
                # notes too: read once
                if label and len(text.split()) >= META_SENTENCE_WORDS \
                        and text[:80] not in notes_text:
                    self.add(text, "back_matter", label)

    def floats_groups(self):
        """Tables, figures and boxes collected at the end of the article.
        The text of a box has the part "other": its place in the paper is
        not known."""
        for group in self.root.iter():
            if local(group.tag) != "floats-group":
                continue
            for child in group:
                if local(child.tag) == "boxed-text":
                    self.box(child, {"part": "other", "section": ""})
                else:
                    self.floats(child, "")


MAX_SPAN = 1000


class _Prolog(Exception):
    """The root element starts: the DOCTYPE (where entities are declared)
    is behind us."""


def _refuse_entities(data):
    """Raise ET.ParseError if the document declares an entity. expat reads
    the prolog itself, so a comment inside the DOCTYPE or another encoding
    (UTF-16) cannot hide a declaration; reading stops at the root element."""
    parser = expat.ParserCreate()

    def entity(*args):
        raise ET.ParseError("entity declarations in the DOCTYPE are not read")

    def root(*args):
        raise _Prolog

    parser.EntityDeclHandler = entity
    parser.StartElementHandler = root
    try:
        parser.Parse(data, True)
    except (_Prolog, expat.ExpatError):
        pass        # an error in the XML itself is reported by ET below


def parse_xml(source):
    """The root element of an XML file (a path) or of bytes. A file that
    declares entities of its own is refused (ET.ParseError): entities that
    expand into entities ("billion laughs") can fill the memory with an
    older expat, and JATS papers do not declare any."""
    if isinstance(source, bytes):
        data = source
    else:
        with open(source, "rb") as f:
            data = f.read()
    _refuse_entities(data)
    return ET.fromstring(data)


# dates that are not the publication of the article itself
OTHER_DATES = {"pmc-release", "nihms-submitted", "epreprint", "preprint", "update", "updated", "corrected",
               "retracted", "received", "accepted", "rev-recd"}



def about_xml(root):
    """{ABOUT: text} of a JATS article (its root element). year: the year in
    which the article first appeared, the earliest of its publication dates.
    A quarter of the articles have dates in two years or more, such as online
    in 2023 and in an issue of 2024."""
    out = dict.fromkeys(ABOUT, "")
    journal = find_deep(root, "journal-title")
    if journal is not None:
        out["journal"] = text_of(journal)
    meta = find_deep(root, "article-meta")
    if meta is None:
        return out
    group = find(meta, "title-group")
    title = find(group, "article-title") if group is not None else None
    if title is not None:
        out["title"] = text_of(title)
    for el in findall(meta, "article-id"):
        if el.get("pub-id-type") == "doi" and not out["doi"]:
            out["doi"] = text_of(el)
    years = [text_of(year) for date in findall(meta, "pub-date") for year in findall(date, "year")
             if (date.get("pub-type") or date.get("date-type") or "") not in OTHER_DATES]
    out["year"] = min((y for y in years if re.fullmatch(r"\d{4}", y)), default="")
    return out


def extract_sentences_xml(path, tables=None, table_text="rows", quality=None, boxes=None):
    """Return a list of dicts: page, part, section, sentence, is_heading.
    Parts are as in pdf_text, plus "title" for the article title. Headings
    inside the abstract ("Methods" in a structured abstract) do not change
    the part. If tables is a list, the cells of each table are added to
    it: dicts with table (label), caption and cells (table_cells_xml).
    table_text: "rows" (one sentence per table row, cells joined with
    " | ") or "cells" (table_grid.cell_units: "row label | column
    heading: cell"). quality: a dict that gets the errors in making the
    cells of tables under "table_errors", if any; without it they give a
    warning; and what the article says about itself under "about" (about_xml).
    boxes: a dict that gets the root element under "article"."""
    root = parse_xml(path)
    if local(root.tag) != "article":
        # NCBI efetch wraps articles: <pmc-articleset><article>...
        article = find_deep(root, "article")
        root = article if article is not None else root
    reader = XmlReader(root, tables, table_text)
    rows = reader.read()
    if boxes is not None:
        boxes["article"] = root
    if quality is not None:
        quality["about"] = about_xml(root)
    if reader.errors:
        report_table_errors(reader.errors, path, quality)
    mark_unheaded_introduction(rows)    # as in the PDF reader
    return rows


# which children of a MathML element are lowered and raised
IN_MATH = {"msub": {1: LOWERED}, "msup": {1: RAISED}, "msubsup": {1: LOWERED, 2: RAISED}}
UP_MARK, DOWN_MARK, END_MARK = "\ue011", "\ue012", "\ue013"
TEX_SCRIPT = re.compile(r"(?<!\\)([_^])\s*(?:\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}|(\\[A-Za-z]+|[^\s\\{}]))")


def _add_tex(out, tex, how):
    """The formula of a <tex-math>, as tex_text reads it."""
    marked = TEX_SCRIPT.sub(lambda m: (UP_MARK if m[1] == "^" else DOWN_MARK) + " "
                            + (m[2] if m[2] is not None else m[3]) + END_MARK, tex)
    now = how
    for char in plain_letters(tex_text(marked)):
        if char in (UP_MARK, DOWN_MARK):
            now = how or (RAISED if char == UP_MARK else LOWERED)
        elif char == END_MARK:
            now = how
        else:
            out.add(char, now)


# what the sentences of the running text have no letters of
NO_SENTENCES = FLOATS | {"ref-list"}


def xml_letters(root):
    """The letters of the running text of a JATS article, each with how it
    stands (letter_marks.Letters)."""
    out = Letters()

    def walk(el, how):
        name = local(el.tag)
        scripts = IN_MATH.get(name, {})
        out.add(plain_letters(el.text or ""), how)
        for n, child in enumerate(el):
            kind = local(child.tag)
            if kind == "tex-math":
                if not any(local(c.tag) == "math" for c in el):     # as text_of
                    _add_tex(out, "".join(child.itertext()), how)
            elif kind in ("xref", "sup") and any(x.get("ref-type") == "bibr" for x in child.iter()):
                # a citation, raised or not: the sentence has "[12]"
                out.add(plain_letters("".join(child.itertext())))
            elif kind and kind not in NO_SENTENCES:
                walk(child, how or {"sup": RAISED, "sub": LOWERED}.get(kind) or scripts.get(n, ""))
            out.add(plain_letters(child.tail or ""), how)

    walk(root, "")
    return out
