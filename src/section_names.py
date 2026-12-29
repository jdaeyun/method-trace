"""Names of the parts of a paper, shared by the PDF reader (pdf_text,
pdf_layout) and the XML reader (xml_text): the common heading names and
the part each starts, methods-like headings, and letter-spaced headings.
Standard library only, so the readers import it without importing each
other."""
import functools
import re

REFERENCE_TITLES = re.compile(
    r"^(references(\s+and\s+notes)?|notes\s+and\s+references|bibliography|"
    r"reference\s+list|literature\s+cited|works\s+cited)"
    # a colon, or the number of the first entry on the same line
    # ("REFERENCES AND NOTES 1.")
    r"(\s*:)?(\s+\[?1[.\])])?$", re.I)
# Section names found in most papers, and the part of the paper each one
# starts. A line with only one of these is always a heading, even if the
# line before did not end a sentence. Other headings are subsections: they
# change the section but not the part (see section_part for exceptions).
_SHARED = r"(data|codes?|materials?|software|resources?)"
PARTS = [
    ("abstract", r"abstract|summary"),
    ("keywords", r"keywords?|key\s*words"),
    ("introduction", r"background|introduction|introduction\s+and\s+background|"
                     r"background\s+and\s+introduction"),
    ("methods", r"methods?|methodology|materials?\s+and\s+methods|"
                r"methods\s+and\s+(analysis|design|materials)|patients\s+and\s+methods|"
                # Cell Press: "STAR★METHODS", printed after the Discussion or
                # the references, and its main section
                r"star\W*methods|method\s+details"),
    ("results", r"results|findings|(results|findings)\s+and\s+discussion|"
                # stress test, December 2026
                r"results\s+and\s+findings|findings\s+and\s+results"),
    ("discussion", r"discussion|conclusions?|limitations|strengths\s+and\s+limitations"),
    ("back_matter", r"acknowledge?ments?|funding|"
                    r"supplement(ary|al)\s+(information|data|(online\s+)?materials?)|"
                    r"electronic\s+supplementary\s+materials?|"
                    r"supporting\s+information|appendix|appendices|"
                    # December 2026: names of the publishers ACS and BMC
                    r"associated\s+content|(additional|supplementary)\s+files?|"
                    r"competing\s+interests?|conflicts?\s+of\s+interests?|declarations?|"
                    # December 2026: other names of the statements (development PDFs)
                    r"(declarations?\s+of\s+|potential\s+)?(competing|conflicting)\s+interests?|"
                    r"(potential\s+)?conflicts?\s+of\s+interests?(\s+(disclosures?|statements?))?|"
                    r"disclosures?(\s+statements?)?|financial\s+(support|disclosures?)|"
                    r"funding(\s*/\s*support|\s+sources?|\s+statements?|\s+information)?|"
                    r"sources?\s+of\s+funding|"
                    r"authors?['’]?\s+contributions?|abbreviations|"
                    # 0.1.0 review: other names of the contributions section
                    r"contributions?\s+of\s+(the\s+)?authors?|contributorship|authors?\s+roles?|"
                    r"credit\s+author(ship)?(\s+contributions?)?(\s+statement)?|"
                    r"pre-publication\s+history|contributor\s+information|"
                    r"availability\s+of\s+data(\s+and\s+materials)?|"
                    # December 2026: statement headings in Springer and Wiley PDFs
                    r"(data|code|data\s+and\s+code)\s+availability(\s+statements?)?|"
                    r"data\s+sharing(\s+statements?)?|open\s+access|"
                    r"ethics\s+approval(\s+and\s+consent\s+to\s+participate)?|"
                    r"consent\s+for\s+publication|"
                    # "Data, code, and materials availability" (Science),
                    # "Data and resource availability"; data or code among them
                    r"(?=.*\b(data|codes?)\b)" + _SHARED + r"((,|\s*/|\s*&|,?\s+and)\s*" + _SHARED + r")*\s+"
                    r"(availability|sharing)(\s+statements?)?|"
                    r"grant\s+(information|support)|footnotes\s+and\s+disclosures|"
                    # after the reference list (MDPI, Springer Nature)
                    r"(provenance\s+and\s+)?peer\s+review(\s+information)?|"
                    r"(disclaimer\s*/\s*)?publisher['’]?s['’]?\s+note|disclaimer|"
                    # v0.38: Cochrane reviews
                    r"differences\s+between\s+protocol\s+and\s+review"),
]
COMMON_TITLES = re.compile(
    r"^(" + "|".join(f"(?P<{name}>{rx})" for name, rx in PARTS) + r")$", re.I)
# Headings that describe how a study was done. Used for numbered sections
# with other names, and for papers whose Methods heading has another name.
METHODS_LIKE = re.compile(
    r"\b(methods?|methodology|(study|review|research)\s+design|search(es|ing)?|"
    r"selection|screening|eligibility|inclusion\s+criteria|apprais\w*|"
    r"quality\s+assessment|risk\s+of\s+bias|"
    r"data\s+(extraction|collection|analysis|synthesis)|procedures?|sampling|"
    r"reflexivity)\b", re.I)
# A top-level section about the analysis ("Thematic synthesis") right after
# the Methods is still Methods (post-evaluation revision 2)
ANALYSIS_LIKE = re.compile(r"\b(synthes[ie]s|analys[ie]s)\b", re.I)


# One letter-spaced word ("A B S T R A C T", "R E S U L T S")
_SPACED_WORD = re.compile(r"^[A-Z](?: [A-Z])*$")


@functools.lru_cache(maxsize=4096)
def unspace_heading(line):
    """Join letter-spaced all-caps headings ("A B S T R A C T" -> "ABSTRACT";
    words are split by two or more spaces). Other lines are returned
    stripped. (v0.38)"""
    s = line.strip()
    if len(s) < 5 or any(ch.islower() for ch in s):
        return s
    words = [w.strip() for w in re.split(r"\s*\xa0\s*| {2,}", s) if w.strip()]
    if words and all(_SPACED_WORD.match(w) for w in words):
        joined = [w.replace(" ", "") for w in words]
        if any(len(w) >= 3 for w in joined):
            return " ".join(joined)
    return s


# Statement headings set with letter spacing, which pdfium gives with
# spaces inside the words ("DATA AVA I L A B I L I T Y S TAT EM E N T", Wiley)
_SPACED_NAMES = {name.replace(" ", ""): name for name in (
    "DATA AVAILABILITY STATEMENT", "DATA AVAILABILITY", "ETHICS APPROVAL", "ETHICS STATEMENT",
    "ETHICS APPROVAL STATEMENT", "CONFLICT OF INTEREST", "CONFLICT OF INTEREST STATEMENT",
    "CONFLICTS OF INTEREST", "FUNDING INFORMATION", "ACKNOWLEDGMENTS", "ACKNOWLEDGEMENTS",
    "AUTHOR CONTRIBUTIONS", "SUPPORTING INFORMATION", "KEYWORDS")}


def mend_spacing(line):
    """A line that is one of _SPACED_NAMES but for its spaces, as that
    name; other lines as they are."""
    if not line.isupper():
        return line
    return _SPACED_NAMES.get(re.sub(r"\s+", "", line), line)


def top_level_part(title, part):
    """Part after a top-level heading that is not a common name.
    Methods-like names start the methods part, except after the Results or
    Discussion have started ("Quality assessment" as a Results section);
    an analysis name ("Thematic synthesis") keeps the methods part going;
    anything else is "other"."""
    title = unspace_heading(title)
    if METHODS_LIKE.search(title):
        return part if part in ("results", "discussion") else "methods"
    if part == "methods" and ANALYSIS_LIKE.search(title):
        return "methods"
    return "other"


_AND = r"(\s+and\s+|\s*&\s*|\s*/\s*)"
# Further names of the parts, taken only when they are the whole heading
# (December 2026): "Subjects and methods", "Experimental procedures",
# "Conclusions and future work", "Study limitations", "Glossary",
# "Endnotes" (also with the number of the first note).
WHOLE_TITLES = [(name, re.compile("(" + names + ")$", re.IGNORECASE)) for name, names in (
    ("back_matter", r"glossary|end\s?notes(\s+\d)?|funding\s+support(\s+and\s+author\s+disclosures?)?"),
    ("introduction", r"(background|introduction)\s+and\s+(objectives?|aims?|purpose)"),
    ("methods", r"materials?" + _AND + r"methods?|"
                r"(subjects?|participants?|patients?|data)" + _AND + r"methods?|"
                r"methods?" + _AND + r"data|"
                r"research\s+(design" + _AND + r")?methods?|"
                r"experimental(\s+(sections?|procedures?|methods?|details|part))?"),
    ("results", r"results?|results?" + _AND + r"(discussions?|analys[ei]s)|"
                r"experimental\s+results?(" + _AND + r"discussions?)?"),
    ("discussion", r"discussions?|(general|overall)\s+discussion|"
                   r"discussions?" + _AND + r"(conclusions?|implications?)|"
                   r"conclusions?" + _AND + r"discussions?|"
                   r"(conclusions?|concluding\s+remarks|summary)(" + _AND
                   + r"((future|further)\s+)?(\w+\s+)?(implications?|perspectives?|outlooks?|"
                   r"directions?|works?|prospects?|recommendations?))?|"
                   r"(study|research)\s+limitations?|"
                   r"limitations?" + _AND + r"future\s+(research|directions?|works?)"))]


@functools.lru_cache(maxsize=4096)
def common_part(title):
    """The part a common heading title starts, or None."""
    title = unspace_heading(title)
    m = COMMON_TITLES.match(title)
    if not m:   # with a stop only in the back matter: "Results:" is a label of the abstract
        m = COMMON_TITLES.match(title.rstrip(".: "))
        m = m if m and m.group("back_matter") else None
    if m:
        return next(name for name, _ in PARTS if m.group(name))
    return next((name for name, names in WHOLE_TITLES if names.match(title)), None)
