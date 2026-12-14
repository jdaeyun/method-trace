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

if __package__:
    from .pdf_text import (METHODS_LIKE, top_level_part, REFERENCE_TITLES, common_part,
                           normalise_hyphens, split_sentences)
else:
    from pdf_text import (METHODS_LIKE, top_level_part, REFERENCE_TITLES, common_part,
                          normalise_hyphens, split_sentences)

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
# Elements whose text is not part of the running text around them
FLOATS = {"table-wrap", "fig", "table-wrap-group", "fig-group", "disp-formula",
          "supplementary-material", "graphic", "media"}
# Elements that hold blocks of text (walked into, not read as one sentence)
CONTAINERS = {"list", "list-item", "disp-quote", "boxed-text", "statement",
              "def-list", "def-item", "def", "glossary", "notes", "app", "app-group"}


# Elements that start a new block of text: a space goes around their text,
# so "</p><p>" inside a caption does not join two sentences
BLOCKS = {"p", "title", "label", "caption", "list-item", "td", "th", "tr", "sec",
          "table-wrap-foot", "fn", "ref", "mixed-citation", "element-citation",
          "person-group", "name", "surname", "given-names", "source", "year",
          "article-title", "kwd"}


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


def text_of(el, skip=FLOATS, cites=None):
    """All text in el, without the text of elements in skip, with spaces
    tidied. cites: if a list is given, each citation that is not a number
    ("Thomas and Harden, 2008": author-year style) is added to it as
    (text of the citation, [rid, ...], offset in the returned text), so
    it can be found in the reference list by its id (v0.39) and given to
    the sentence it stands in (not to an earlier sentence with the same
    text, such as a search date "2007")."""
    parts = []
    found = []

    def walk(e):
        if e.text:
            parts.append(e.text)
        for child in e:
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
            if name not in skip:
                block = name in BLOCKS
                if block:
                    parts.append(" ")
                walk(child)
                if block:
                    parts.append(" ")
            if child.tail:
                parts.append(child.tail)

    walk(el)
    text = join_citations(re.sub(r"\s+", " ", "".join(parts)).strip())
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


def sec_part(sec, title, part, top_level):
    """The part of the paper after this section heading.
    - sec-type, if the XML gives one, decides.
    - Common names start their part ("Methods", "Findings").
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


def extract_sentences_xml(path):
    """Return a list of dicts: page, part, section, sentence, is_heading.
    Parts are as in pdf_text, plus "title" for the article title. Headings
    inside the abstract ("Methods" in a structured abstract) do not change
    the part."""
    root = ET.parse(path).getroot()
    if local(root.tag) != "article":
        # NCBI efetch wraps articles: <pmc-articleset><article>...
        article = find_deep(root, "article")
        root = article if article is not None else root
    out = []

    def add(text, part, section, heading=False, cites=()):
        if not text:
            return
        text, section = normalise_hyphens(text), normalise_hyphens(section)
        if heading:
            out.append(dict(page="", part=part, section=section, sentence=text,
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
            out.append(row)

    def floats(el, section):
        """Tables and figures inside el: caption sentences, then one row per
        table row."""
        for f in el.iter():
            name = local(f.tag)
            if name not in ("table-wrap", "fig"):
                continue
            label = text_of(find(f, "label")) if find(f, "label") is not None else ""
            sec = label or section
            if label:
                add(label, "tables_figures", sec, heading=True)
            caption = find(f, "caption")
            if caption is not None:
                add(text_of(caption, skip=set()), "tables_figures", sec)
            for tr in f.iter():
                if local(tr.tag) == "tr":
                    cells = [text_of(c, skip=set()) for c in tr
                             if local(c.tag) in ("td", "th")]
                    row = " | ".join(c for c in cells if c)
                    if row:
                        out.append(dict(page="", part="tables_figures", section=sec,
                                        sentence=row, is_heading=False))
            for fn in f.iter():
                if local(fn.tag) == "table-wrap-foot":
                    add(text_of(fn, skip=set()), "tables_figures", sec)

    # Numbered references: if the text cites references by number ("[54]"),
    # entries without a label get their place in the list as number, as in
    # a PDF ("54. Doe J ..."). See citations.py.
    # position of each reference in the paper (1, 2, 3 ...), by element
    position = {id(r): n for n, r in
                enumerate((r for r in root.iter() if local(r.tag) == "ref"), 1)}
    bibr = ["".join(x.itertext()).strip() for x in root.iter()
            if local(x.tag) == "xref" and x.get("ref-type") == "bibr"]
    numbered = bool(bibr) and sum(bool(re.match(r"^[\[(]?\d", b)) for b in bibr) >= 0.6 * len(bibr)

    def refs(ref_list):
        """One row per reference."""
        for ref in ref_list.iter():
            if local(ref.tag) != "ref":
                continue
            text = text_of(ref, skip=set())
            if numbered and find(ref, "label") is None:
                text = f"{position[id(ref)]}. {text}"
            out.append(dict(page="", part="references", section="References",
                            sentence=normalise_hyphens(text), is_heading=False,
                            ref_id=ref.get("id") or ""))

    def block(el, state, fixed_part=False):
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
                # Methods into back matter.
                loose = state["part"] in ("unknown", "introduction", "other")
                if state.get("top", False) or loose:
                    state["part"] = part
                if title:
                    state["section"] = title
                    add(title, part, title, heading=True)
                inner = dict(state, part=part, top=False)
                block(child, inner, fixed_part)
                if loose:
                    state["part"] = inner["part"]
                state["section"] = inner["section"]
            elif name in ("title", "label"):
                continue                  # handled by the section above
            elif name == "p":
                cites = []
                add(text_of(child, cites=cites), state["part"], state["section"], cites=cites)
                floats(child, state["section"])
            elif name in ("table-wrap", "fig", "table-wrap-group", "fig-group"):
                floats(child, state["section"])
            elif name == "ref-list":
                refs(child)
            elif name in ("notes", "app"):
                # their own title names them ("Authors' contributions" in
                # Declarations notes); the section goes back afterwards
                title_el = find(child, "title")
                title = text_of(title_el) if title_el is not None else ""
                kind = (child.get("notes-type") or "").lower()
                if not title and "contrib" in kind:
                    title = CONTRIB_SECTION
                inner = dict(state, section=title or state["section"], top=False)
                if title_el is not None and title:
                    add(title, state["part"], title, heading=True)
                block(child, inner, fixed_part)
            elif name == "fn-group":
                block(child, state, fixed_part)
            elif name == "fn":
                footnote(child, state, fixed_part)
            elif name in CONTAINERS:
                block(child, state, fixed_part)

    def footnote(fn, state, fixed_part=True):
        """A footnote: the authors' contributions get their own section.
        Its text may be in paragraphs or written straight in the <fn>."""
        inner = dict(state, section=CONTRIB_SECTION if is_contrib(fn) else state["section"],
                     top=False)
        if any(local(c.tag) == "p" or local(c.tag) in CONTAINERS for c in fn):
            block(fn, inner, fixed_part)
        else:
            add(text_of(fn, skip=FLOATS | {"label"}), inner["part"], inner["section"])

    # Front: title, abstracts, keywords
    meta = find_deep(root, "article-meta")
    if meta is not None:
        group = find_deep(meta, "title-group")
        title = find_deep(group if group is not None else meta, "article-title")
        if title is not None:
            add(text_of(title), "title", "Title")
        for abstract in findall(meta, "abstract"):
            kind = abstract.get("abstract-type", "")
            state = {"part": "abstract", "section": "Abstract" + (f" ({kind})" if kind else "")}
            block(abstract, state, fixed_part=True)
        for kwd_group in findall(meta, "kwd-group"):
            words = [text_of(k) for k in findall(kwd_group, "kwd")]
            if words:
                out.append(dict(page="", part="keywords", section="Keywords",
                                sentence="; ".join(words), is_heading=False))

    # Body: the parts come from the sections
    body = find(root, "body")
    if body is not None:
        block(body, {"part": "unknown", "section": "", "top": True})

    # Back: references, acknowledgements, declarations, appendices
    back = find(root, "back")
    if back is not None:
        for child in back:
            name = local(child.tag)
            if name == "ref-list":
                heading = find(child, "title")
                add(text_of(heading) if heading is not None else "References",
                    "references", "References", heading=True)
                refs(child)
            elif name in ("ack", "fn-group", "app-group", "sec", "notes", "glossary"):
                heading = find(child, "title")
                section = text_of(heading) if heading is not None else name
                if heading is not None:
                    add(section, "back_matter", section, heading=True)
                block(child, {"part": "back_matter", "section": section}, fixed_part=True)

    # Authors' contributions written as a footnote in the front matter
    # (<author-notes><fn fn-type="con">): read as back matter, so profiles
    # can keep them for some dimensions (dimension_sections; 0.1.0)
    if meta is not None:
        for fn in meta.iter():
            if local(fn.tag) == "fn" and is_contrib(fn):
                footnote(fn, {"part": "back_matter", "section": CONTRIB_SECTION})

    # Tables and figures collected at the end of the article
    for group in root.iter():
        if local(group.tag) == "floats-group":
            floats(group, "")
    return out
