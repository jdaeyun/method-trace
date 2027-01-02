"""Tests for reading a PDF. The PDF is made here from our own sentences,
in a temporary folder, and deleted afterwards."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from make_pdf import make_pdf  # noqa: E402
from pdf_text import extract_sentences  # noqa: E402
from sentences import Vocabulary, split_sentences  # noqa: E402
from run import run  # noqa: E402

PAGES = [
    ["Journal of Made-Up Tests", "Keywords", "synthesis; coding",
     "Introduction",
     "Many reviews do not report their tools (Smith et al. 2020). NVivo is",
     "often named in reviews that cite Thomas and Harden.",
     "Methods",
     "Stage 1: line-by-line coding",
     "We used NVivo 12 for line-by-line cod-",
     "ing of the included studies. Codes were then grouped",
     "into descriptive themes in a spread-",
     "sheet. NVivo 12 (NVivo) also held the patient-",
     "Doe et al. Page 1"],
    ["Journal of Made-Up Tests",
     "navigator notes. Analytical themes were developed by the team, e.g. through",
     "discussion. We followed Thomas and Harden.4",
     "Team meetings",
     "We met every week.",
     "Results", "We report the themes for each patient and navigator. The analysis continued",
     "Doe et al. Page 2"],
    ["Journal of Made-Up Tests",
     "across pages without a break. A codebook is in the supplement.",
     "References",
     "Thomas J, Harden A. Methods for the thematic synthesis. 2008.",
     "Using NVivo in reviews. 2019.",
     "Table 1",
     "Tools used in the included studies: NVivo.",
     "Doe et al. Page 3"],
]

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    if not ok:
        print(f"NG {name} {detail}")


check("split: abbreviations",
      [s for _, s in split_sentences("We used e.g. NVivo (Smith et al. 2020). Then we stopped.")]
      == ["We used e.g. NVivo (Smith et al. 2020).", "Then we stopped."])
check("split: U.S. does not end a sentence",
      [s for _, s in split_sentences("Funded by the U.S. Department of Energy. We thank them.")]
      == ["Funded by the U.S. Department of Energy.", "We thank them."])
check("split: superscript citation",
      [s for _, s in split_sentences("Data went into Dedoose.35 We then met. It was 3.5 Hz.")]
      == ["Data went into Dedoose.35", "We then met.", "It was 3.5 Hz."])
for name, text, wanted in (("a closing quotation mark", "They felt \u2018in the dark.\u201914 Some of them left.", ["They felt \u2018in the dark.\u201914", "Some of them left."]),
                           ("a percent sign", "The share was 77%.3 Some of them left.", ["The share was 77%.3", "Some of them left."]),
                           ("a number: that is a decimal", "The mean was 1.73 Hz.", ["The mean was 1.73 Hz."]),
                           ("a number, before a capital", "The mean was 1.73 Hz and 3.5 Then it fell.", ["The mean was 1.73 Hz and 3.5 Then it fell."])):
    check(f"split: superscript citation after {name}", [s for _, s in split_sentences(text)] == wanted, split_sentences(text))
check("split: a bracketed citation after a question does not start a sentence",
      [s for _, s in split_sentences("Were methods described?) [34]. Next one.")]
      == ["Were methods described?) [34].", "Next one."])
check("split: abbreviation after a bracket (review of v0.25)",
      [s for _, s in split_sentences("Coding was done in software (e.g. NVivo). See the steps (Fig. 1) for details.")]
      == ["Coding was done in software (e.g. NVivo).", "See the steps (Fig. 1) for details."])

vocab = Vocabulary(["We used self-report and patient data. The navigator helped. qualitative "
                    "as previously agreed, while applying it"])
for left, right, keep in [("Qual", "itative", False), ("esti", "mates", False),
                          ("patient", "navigator", True), ("HIV", "related", True),
                          ("household", "based", True), ("Hallum", "Montes", True),
                          ("self", "report", True), ("self", "care", True),
                          ("previously", "validated", True), ("apply", "ing", False)]:
    check(f"hyphen {left}|{right}", vocab.keep_hyphen(left, right) == keep)

with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "test-paper.pdf"
    make_pdf(pdf, PAGES)
    profile_path = ROOT / "config/profiles/thematic_synthesis.yaml"
    items, rows = run(profile_path, pdf)
    _, all_rows = run(profile_path, pdf, all_parts=True)

text = [x["sentence"] for x in items]
check("running header removed", not any("Made-Up" in s for s in text), text)
check("footer removed, also when glued to a word",
      not any("Page" in s or "Doe" in s for s in text), text)
check("headings found",
      [x["sentence"] for x in items if x["is_heading"]]
      == ["Keywords", "Introduction", "Methods", "Stage 1: line-by-line coding",
          "Team meetings", "Results", "References"],
      [x["sentence"] for x in items if x["is_heading"]])
check("parts", [(x["part"], x["sentence"][:12]) for x in items if x["is_heading"]]
      == [("keywords", "Keywords"), ("introduction", "Introduction"), ("methods", "Methods"),
          ("methods", "Stage 1: lin"), ("methods", "Team meeting"), ("results", "Results"),
          ("references", "References")],
      [(x["part"], x["sentence"]) for x in items if x["is_heading"]])
check("hyphen at line end joined",
      "We used NVivo 12 for line-by-line coding of the included studies." in text, text)
check("broken word joined", "Codes were then grouped into descriptive themes in a spreadsheet."
      in text, text)
check("real hyphen kept across pages",
      any(x["sentence"] == "NVivo 12 (NVivo) also held the patient-navigator notes."
          and x["page"] == 1 for x in items), text)
check("sentence across pages",
      any(x["sentence"] == "The analysis continued across pages without a break."
          and x["page"] == 2 for x in items), items)
check("table after references has its own section",
      any(x["section"] == "Table 1" and "Tools used" in x["sentence"] for x in items), items)

def summary(rs):
    return sorted((r["item"], r["page"], r["part"], r["section"], r["stage"], r["match"])
                  for r in rs)


S1, S2, S3 = ("Stage 1: line-by-line coding", "Stage 2: descriptive themes",
              "Stage 3: analytical themes")
STAGE1 = "Stage 1: line-by-line coding"  # the subsection heading in the test paper
expected = sorted([
    (S1, 1, "methods", STAGE1, "stage_1_line_by_line", "Stage 1; line-by-line"),  # the heading
    (S1, 1, "methods", STAGE1, "stage_1_line_by_line", "line-by-line"),
    ("NVivo", 1, "methods", STAGE1, "stage_1_line_by_line", "NVivo 12"),
    (S2, 1, "methods", STAGE1, "stage_2_descriptive", "Codes were then grouped into; descriptive themes"),
    ("Excel / Spreadsheet", 1, "methods", STAGE1, "stage_2_descriptive", "spreadsheet"),
    ("NVivo", 1, "methods", STAGE1, "stage_2_descriptive", "NVivo 12; NVivo"),
    (S3, 2, "methods", STAGE1, "stage_3_analytical", "Analytical themes"),
    ("Thomas & Harden", 2, "methods", STAGE1, "stage_3_analytical", "Thomas and Harden"),
    # checking by several people (0.1.0): the sentence and the heading
    ("Discussed", 2, "methods", STAGE1, "stage_3_analytical", "discussion"),
    ("Discussed", 2, "methods", "Team meetings", "unassigned", "Team meetings"),
    # the stages in the original words (strict)
    ("Term: analytical themes", 2, "methods", STAGE1, "stage_3_analytical", "Analytical themes"),
    ("Term: descriptive themes", 1, "methods", STAGE1, "stage_2_descriptive", "descriptive themes"),
    ("Term: line-by-line coding", 1, "methods", STAGE1, "stage_1_line_by_line", "line-by-line coding"),
    ("Term: line-by-line coding", 1, "methods", STAGE1, "stage_1_line_by_line", "line-by-line coding"),
])
check("hits (methods only)", summary(rows) == expected, "\n".join(map(str, summary(rows))))
dropped = sorted(set(summary(all_rows)) - set(expected))
check("hits outside methods are dropped, and kept with all_parts",
      [(d[0], d[2]) for d in dropped]
      == sorted([("NVivo", "introduction"), ("Thomas & Harden", "introduction"),
                 ("Codebook / Coding tree", "results"), ("NVivo", "references"),
                 ("NVivo", "tables_figures")]),
      "\n".join(map(str, dropped)))
check("tool uses", sorted((r["item"], r["use"]) for r in rows if r["dimension"] == "tools")
      == [("Excel / Spreadsheet", "analysis"), ("NVivo", "analysis"), ("NVivo", "analysis")],
      sorted((r["item"], r["use"], r["use_rule"]) for r in rows if r["dimension"] == "tools"))
check("every tool row has a use basis",
      all(r["use_basis"] in ("stated", "context", "unspecified", "conflict")
          for r in all_rows if r["dimension"] == "tools"))
check("file info", all(r["paper_id"] == "test-paper" and len(r["file_sha256"]) == 64
                       for r in rows))

# A paper with unnumbered headings and a numbered list of stages in the
# Methods, a word left alone on a line, and a table column "Methods" that
# repeats on three pages (code review, v0.15)
TABLE = ["Study | Methods | Country", "Doe 2019 | Interviews | UK"]
PAGES2 = [
    ["Introduction", "Reviews use many tools.", "Methods",
     "We followed the three stages of thematic synthesis.",
     "1. Line-by-line coding", "We coded the findings in NVivo 12.",
     "2. Development of descriptive themes", "Codes were grouped into themes.",
     "Table 1"] + TABLE + ["The table lists the included studies."],
    ["3. Generation of analytical themes",
     "Analytical themes went beyond the", "findings", "of the primary studies.",
     "Table 2"] + TABLE + ["Rayyan was used to screen the records.",
                           "The THEMA-", "TIC SYNTHESIS team met weekly.", "End of page."],
    ["Results", "We found twelve studies.", "Table 3"] + TABLE + ["The results follow."],
]
with tempfile.TemporaryDirectory() as tmp:
    pdf2 = Path(tmp) / "list-paper.pdf"
    make_pdf(pdf2, PAGES2)
    items2, rows2 = run(ROOT / "config/profiles/thematic_synthesis.yaml", pdf2)
part2 = {x["sentence"]: x["part"] for x in items2}
check("numbered list in Methods stays Methods",
      part2.get("We coded the findings in NVivo 12.") == "methods"
      and part2.get("Codes were grouped into themes.") == "methods", items2)
check("a lone common word does not start a part",
      any(x["part"] == "methods" and "beyond the findings of the primary" in x["sentence"]
          for x in items2), items2)
check("words repeated in the body are kept",
      [x["sentence"] for x in items2 if x["is_heading"] and x["sentence"] == "Methods"]
      == ["Methods"] and part2.get("Rayyan was used to screen the records.") == "methods",
      items2)
check("Results heading still found", part2.get("We found twelve studies.") == "results", items2)
check("Methods hits kept", {"NVivo", "Rayyan"} <= {r["item"] for r in rows2},
      sorted({r["item"] for r in rows2}))
vocab2 = Vocabulary(["thematic synthesis was used"])
check("hyphen THEMA|TIC joined in capitals", not vocab2.keep_hyphen("THEMA", "TIC"))
check("hyphen kept after re, co, pre before the same vowel",
      vocab2.keep_hyphen("re", "engagement") and vocab2.keep_hyphen("co", "occurrence")
      and vocab2.keep_hyphen("pre", "existing") and vocab2.keep_hyphen("intra", "aortic"))
check("hyphen dropped after re, de before another letter",
      not vocab2.keep_hyphen("re", "search") and not vocab2.keep_hyphen("de", "scriptive"))

# A back-matter heading inside the body is a note, not the end of the
# paper (stress test, December 2026): "Ethics approval" right after
# "Methods" (Methods after the Discussion), "Abbreviations" inside the
# Methods with Results later; at the end of a paper the back matter stays.
NOTE_PAGES = [
    ["Introduction", "Reviews use many tools.", "Results", "We found twelve studies.",
     "Discussion", "The findings were clear.", "Methods", "Ethics approval",
     "The study was approved by the board.", "Data sources",
     "We searched three registries of patients."],
    ["Introduction", "Reviews use many tools.", "Methods", "We used a cohort.",
     "Abbreviations", "IPW inverse probability weighting.", "Outcomes",
     "The outcome was death within one year.", "Results", "We found twelve deaths.",
     "Acknowledgements", "We thank the staff.", "Author roles",
     "All authors wrote the paper."],
]
with tempfile.TemporaryDirectory() as tmp:
    for n, page in enumerate(NOTE_PAGES):
        npdf = Path(tmp) / f"note{n}.pdf"
        make_pdf(npdf, [page])
        parts = {x["sentence"]: x["part"] for x in extract_sentences(npdf)}
        if n == 0:
            check("Methods after the Discussion: 'Ethics approval' is a note",
                  parts.get("The study was approved by the board.") == "back_matter"
                  and parts.get("We searched three registries of patients.") == "methods", parts)
        else:
            check("'Abbreviations' inside the Methods is a note",
                  parts.get("IPW inverse probability weighting.") == "back_matter"
                  and parts.get("The outcome was death within one year.") == "methods", parts)
            check("back matter at the end of the paper stays back matter",
                  parts.get("All authors wrote the paper.") == "back_matter", parts)
# A box of abbreviations beside the Methods, with run-in subheadings only
# (no heading after it to go back on): it ends with its page
with tempfile.TemporaryDirectory() as tmp:
    bpdf = Path(tmp) / "box.pdf"
    make_pdf(bpdf, [["Introduction", "Reviews use many tools.", "Methods", "We used a cohort.",
                     "Abbreviations", "IPW inverse probability weighting."],
                    ["The outcome was death within one year.", "Results", "We found twelve deaths.",
                     "Acknowledgements", "We thank the staff."]])
    got = extract_sentences(bpdf)
    parts = {x["sentence"]: x["part"] for x in got}
    sections = {x["sentence"]: x["section"] for x in got}
    check("a box of abbreviations ends with its page",
          parts.get("IPW inverse probability weighting.") == "back_matter"
          and parts.get("The outcome was death within one year.") == "methods"
          and parts.get("We thank the staff.") == "back_matter", parts)
    check("after the box, the section it interrupted comes back",
          sections.get("The outcome was death within one year.") == "Methods", sections)
    # a box ending in a citation after the full stop (".[12]") is a
    # finished sentence: it stays in the box
    cpdf = Path(tmp) / "box_cite.pdf"
    make_pdf(cpdf, [["Introduction", "Reviews use many tools.", "Methods", "We used a cohort.",
                     "Abbreviations",
                     "IPW, inverse probability weighting, as defined by the authors of the method.[12]"],
                    ["The outcome was death within one year.", "Results",
                     "We found twelve deaths."]])
    parts = {x["sentence"]: x["part"] for x in extract_sentences(cpdf)}
    check("a box ending in '.[12]' keeps its sentence",
          parts.get("IPW, inverse probability weighting, as defined by the authors of the "
                    "method.[12]") == "back_matter"
          and parts.get("The outcome was death within one year.") == "methods", parts)
    # ... also when it is short (it was taken as a heading)
    make_pdf(cpdf, [["Introduction", "Reviews use many tools.", "Methods", "We used a cohort.",
                     "Abbreviations", "IPW inverse probability weighting.[12]"],
                    ["The outcome was death within one year.", "Results",
                     "We found twelve deaths."]])
    parts = {x["sentence"]: x["part"] for x in extract_sentences(cpdf)}
    check("a short line ending in '.[12]' is no heading",
          parts.get("IPW inverse probability weighting.[12]") == "back_matter"
          and parts.get("The outcome was death within one year.") == "methods", parts)
# No "Introduction" heading (stress test, December 2026): with a Methods
# heading somewhere, the unknown text before the first body part is the
# introduction; without one it stays unknown (it may be a Methods section
# with another name).
UNHEADED = [
    ["Care at home after a stroke", "Reviews of care at home are few, and none use registries.",
     "Results", "We found twelve deaths.", "Discussion", "The findings were clear.",
     "Methods", "We used a cohort of patients."],
    ["Care at home after a stroke", "Two reviewers screened all records independently.",
     "Results", "We found twelve studies."],
]
with tempfile.TemporaryDirectory() as tmp:
    found = []
    for n, page in enumerate(UNHEADED):
        updf = Path(tmp) / f"unheaded{n}.pdf"
        make_pdf(updf, [page])
        found.append({x["sentence"]: x["part"] for x in extract_sentences(updf)})
check("no Introduction heading: text before Results is the introduction",
      found[0].get("Reviews of care at home are few, and none use registries.") == "introduction"
      and found[0].get("We used a cohort of patients.") == "methods", found[0])
check("no Methods heading anywhere: text before Results stays unknown",
      found[1].get("Two reviewers screened all records independently.") == "unknown", found[1])

# v0.38: letter-spaced headings, "2 Methods", brackets with "Ltd."
from pdf_headings import is_heading, numbered_heading  # noqa: E402
from section_names import common_part, unspace_heading  # noqa: E402
check("letter-spaced heading joined", unspace_heading("A B S T R A C T") == "ABSTRACT"
      and common_part("R E S U L T S") == "results")
check("'Results and findings' starts the results (stress test)",
      common_part("Results and findings") == "results" and common_part("FINDINGS AND RESULTS") == "results")
check("mixed-case line not changed", unspace_heading("Data synthesis") == "Data synthesis")
check("'2 Methods' is a heading", numbered_heading("2 Methods", 1) == ([2], "Methods"))
check("'7 Holl and Burnett' after section 3 is not", numbered_heading("7 Holl and Burnett", 3) is None)
check("no split inside brackets after 'Ltd.'",
      [s for _, s in split_sentences("Coded in NVivo (QSR International Pty Ltd. Version 12). Two authors met.")]
      == ["Coded in NVivo (QSR International Pty Ltd. Version 12).", "Two authors met."])

# 0.1.0 (external review, December 2026)
from pdf_sections import section_part  # noqa: E402
from sentences import in_open_bracket  # noqa: E402

for _text, _open in (("a (b (c) d", True), ("a (b (c) d)", False), ("a) (b", True), ("a) b", False), ("a [b (c)", True),
                     ("a [b] (c]", True), ("(" + "a" * 119, True), ("(" + "a" * 120, False), ("(" + "a (b) " * 30, False)):
    check(f"in an open bracket: {_text[:12]!r}, {len(_text)} characters", in_open_bracket(_text) == _open)

check("numbered question is not a heading", numbered_heading("2. What helps people stay?", 1) is None)
check("numbered common heading after a long list resets the count",
      numbered_heading("3 | RESULTS", 7) == ([3], "RESULTS"))
check("numbered other heading after a long list is still not taken",
      numbered_heading("3 | Holl and Burnett", 7) is None)
check("methods-like heading after keywords starts methods",
      section_part("Search strategy", "keywords", None) == "methods")
check("methods-like subheading in an 'other' section starts methods (as in XML)",
      section_part("Search methods", "other", None) == "methods"
      and section_part("Theme one", "other", None) == "other")
check("Summary inside the Methods stays in the Methods",
      section_part("Summary", "methods", None) == "methods"
      and section_part("Summary", "unknown", None) == "abstract")
from pdf_headings import join_heading_lines  # noqa: E402
H = {"key": ("Bold", 10.0), "styled": True}
joined, _ = join_heading_lines([(2, "2.1 | SEARCH STRATEGY AND"), (2, "SUMMARY"),
                                (2, "We searched three databases for papers.")],
                               [H, H, {"key": ("Reg", 10.0), "styled": False}])
check("a heading line that runs on joins a part name",
      joined[0] == (2, "2.1 | SEARCH STRATEGY AND SUMMARY"), joined)
joined, _ = join_heading_lines([(2, "2.1 | SEARCH STRATEGY"), (2, "RESULTS")], [H, H])
check("a part name after a complete heading line is not joined", len(joined) == 2, joined)

# 0.1.0: table text in the running text (made-up rows)
from pdf_text import mark_table_text  # noqa: E402
table_rows = [{"part": "methods", "section": "Data extraction", "is_heading": False, "sentence": s}
              for s in ("Smith 12 34 RCT UK NVivo was used.", "Norway 16 - FG NVivo", "We used NVivo 12 - QSR.",
                        "Table 2 (continued) Study Country Design Participants Findings",
                        "In 2019 and 2020 two reviewers coded 12 studies in NVivo.",
                        "Table 2 lists the included studies.")]
mark_table_text(table_rows)
check("table-like sentences moved to tables_figures, prose kept",
      [r["part"] for r in table_rows] == ["tables_figures", "tables_figures", "methods", "tables_figures", "methods", "methods"],
      table_rows)

# Review (December 2026): edge cases of the table rule
from pdf_text import table_continued_like, table_row_like  # noqa: E402
for text in ("2.1 - STAGE 1: LINE-BY-LINE CODING", "2.3 - DATA SYNTHESIS", "2.4 \u2013 STUDY SELECTION",
             "CASP \u2013 2 reviewers appraised 15 studies independently.",
             "MMAT - 2 authors independently assessed all 12 studies."):
    check(f"not a table row: {text}", not table_row_like(text))
for text in ("Stage 1: line-by-line coding (continued)", "2.4 Data synthesis (continued)"):
    check(f"not a continued table: {text}", not table_continued_like(text))
moved = [dict(part="methods", section="Quality appraisal", is_heading=True,
              sentence="Quality appraisal"),
         dict(part="methods", section="Norway 16 - FG", is_heading=True, sentence="Norway 16 - FG"),
         dict(part="methods", section="Norway 16 - FG", is_heading=False,
              sentence="Two reviewers appraised the studies independently."),
         dict(part="methods", section="2.3 Data synthesis", is_heading=True,
              sentence="2.3 Data synthesis"),
         dict(part="methods", section="2.3 Data synthesis", is_heading=False,
              sentence="Codes were grouped.")]
mark_table_text(moved)
check("a table row read as a heading is moved, and the text after it gets the section back",
      [(r["part"], r["section"], r["is_heading"]) for r in moved] == [
          ("methods", "Quality appraisal", True),
          ("tables_figures", "Table text (PDF)", False),
          ("methods", "Quality appraisal", False),
          ("methods", "2.3 Data synthesis", True),
          ("methods", "2.3 Data synthesis", False)], moved)

# Review (December 2026): other names of the contributions section
import yaml  # noqa: E402
from matcher import rx  # noqa: E402
contrib = yaml.safe_load((Path(__file__).resolve().parent.parent / "config/profiles/thematic_synthesis.yaml")
                         .read_text(encoding="utf-8"))["dimension_sections"]["checking"]
for title in ("5. Authors' contributions", "6 | AUTHOR CONTRIBUTIONS", "CRediT author statement",
              "CRediT authorship contribution statement", "Author roles",
              "Contributions of the authors"):
    check(f"contributions section: {title}", bool(rx(contrib).search(title))
          and section_part(title, "discussion", None) == "back_matter"
          if not title[0].isdigit() else bool(rx(contrib).search(title)))
check("not contributions: Contributor information",
      not rx(contrib).search("Contributor information"))

# Tables, figures and captions found by layout (pdf_layout)
from make_pdf import make_layout_pdf  # noqa: E402
BODY = [
    "We searched four databases and screened the records in Rayyan.",
    "The included studies are listed in Table 1 and the stages are in",
    "Figure 1, which shows how the codes were grouped into themes.",
]
LAYOUT = [[("text", 72, 780, 12, "Methods")]
          + [("text", 72, 760 - 14 * k, 10, t) for k, t in enumerate(BODY)]
          + [("text", 72, 700, 8, "Table 1. Characteristics of the included studies"),
             ("text", 72, 688, 8, "Study"), ("text", 200, 688, 8, "Country"),
             ("text", 300, 688, 8, "Analysis"),
             ("text", 72, 678, 8, "Doe 2019"), ("text", 200, 678, 8, "UK"),
             ("text", 300, 678, 8, "Grounded theory"),
             ("text", 72, 650, 10, "Two reviewers coded the studies independently and met"),
             ("text", 72, 636, 10, "weekly to discuss the codes until they agreed on all of them."),
             ("rect", 70, 520, 300, 90),
             ("text", 90, 580, 8, "Coded line by line in EPPI-Reviewer"),
             ("text", 90, 560, 8, "Descriptive themes"),
             ("text", 72, 505, 8, "Figure 1. Stages of the synthesis"),
             ("text", 72, 480, 10, "The analytical themes were discussed by the whole team."),
             ("text", 72, 466, 10, "Table 1 shows that most studies used interviews with staff.")]]
with tempfile.TemporaryDirectory() as tmp:
    lpdf = Path(tmp) / "layout.pdf"
    make_layout_pdf(lpdf, LAYOUT)
    from pdf_text import extract_sentences  # noqa: E402
    lrows = extract_sentences(lpdf)
    litems, lhits = run(ROOT / "config/profiles/thematic_synthesis.yaml", lpdf)
where = {r["sentence"]: (r["part"], r["section"]) for r in lrows}
check("table caption and rows leave the Methods",
      where.get("Doe 2019 UK Grounded theory", ("",))[0] == "tables_figures"
      and where.get("Table 1.", ("", ""))[1].startswith("Table 1."), lrows)
check("running text after the table stays in the Methods",
      where.get("Two reviewers coded the studies independently and met weekly to discuss "
                "the codes until they agreed on all of them.", ("",))[0] == "methods", lrows)
check("text inside a figure goes to the figure's caption",
      where.get("Coded line by line in EPPI-Reviewer", ("", ""))
      == ("tables_figures", "Figure 1. Stages of the synthesis"), lrows)
check("'Table 1 shows ...' is not a caption",
      where.get("Table 1 shows that most studies used interviews with staff.", ("",))[0]
      == "methods", lrows)
check("table text gives no Methods hit; the cited figure's text is kept",
      "Grounded theory" not in {r["item"] for r in lhits}
      and any(r["item"] == "EPPI-Reviewer" and r["part"] == "tables_figures" for r in lhits),
      sorted((r["item"], r["part"]) for r in lhits))

# Tables above their captions (as in Scientific Reports): captions of two
# lines in the size of the running text, and the caption of Table 2 given
# in the file before the rows of Table 1
TEXT = ["The records were screened by two reviewers who worked apart from",
        "each other and met every week to settle what they did not agree on."]


def rows_at(y, rows):
    return [("text", x, y - 12 * k, 8, t) for k, row in enumerate(rows)
            for x, t in zip((72, 200, 300), row)]


ABOVE = [[("text", 72, 780, 12, "Methods")]
         + [("text", 72, 760 - 12 * k, 10, t) for k, t in enumerate(TEXT)]
         + rows_at(545, [("Reason", "Usual", "New"), ("Moved away", "3", "5"), ("Too busy", "7", "2")])
         + [("text", 72, 500, 10, "Table 2. Reasons for leaving the study in each of the two arms and"),
            ("text", 72, 489, 10, "the number of people who gave each of these reasons at the end.")]
         + rows_at(700, [("Arm", "People", "Women"), ("Usual care", "41", "20"), ("New care", "43", "22")])
         + [("text", 72, 655, 10, "Table 1. People in each of the two arms of the study at baseline and"),
            ("text", 72, 644, 10, "the number of women among them as counted by the study nurses.")]]
STATEMENT = [[("text", 72, 780, 12, "Methods")]
             + [("text", 72, 760 - 12 * k, 10, t) for k, t in enumerate(TEXT * 4)]
             + [("text", 72, 600, 8, "Table S1. Primers used in the study.")]
             + rows_at(588, [("Gene", "Forward", "Reverse"), ("Alpha", "12", "15")])
             + [("text", 72, 550, 8, "Funding", "bold"),
                ("text", 72, 539, 8, "This work was supported by a grant from the Made-up Fund.")]]
with tempfile.TemporaryDirectory() as tmp:
    apdf, spdf = Path(tmp) / "above.pdf", Path(tmp) / "statement.pdf"
    make_layout_pdf(apdf, ABOVE)
    make_layout_pdf(spdf, STATEMENT)
    above = []
    arows = extract_sentences(apdf, tables=above)
    srows = extract_sentences(spdf)
got = {t["table"][:8]: sorted(c["text"] for c in t["cells"]) for t in above}
check("a table above its caption gets its own rows",
      "Usual care" in got.get("Table 1.", []) and "Moved away" not in got["Table 1."]
      and "Moved away" in got.get("Table 2.", []) and "Usual care" not in got["Table 2."], got)
check("the second line of a caption is not running text",
      all(r["part"] == "tables_figures" for r in arows if "study nurses" in r["sentence"]
          or "at the end" in r["sentence"]) and any("study nurses" in r["sentence"] for r in arows),
      [(r["part"], r["sentence"]) for r in arows])
check("a small Funding heading ends a table",
      any(r["part"] == "back_matter" and "Made-up Fund" in r["sentence"] for r in srows)
      and any(r["part"] == "tables_figures" and "Alpha" in r["sentence"] for r in srows),
      [(r["part"], r["sentence"]) for r in srows])

# Headings by font (pdf_layout styles): a numbered line set in the
# running-text font is a list item; a heading over two lines is joined
FONTS = [[("text", 72, 780, 10, "1. Introduction", "bold"),
          ("text", 72, 766, 10, "Qualitative evidence syntheses are used more and more in health care."),
          ("text", 72, 752, 10, "We set out to review how nurses experience the handover of patients."),
          ("text", 72, 730, 10, "2. Methods", "bold"),
          ("text", 72, 716, 10, "The review followed the three stages of a thematic synthesis study."),
          ("text", 72, 702, 10, "3. Coding the included studies"),
          ("text", 72, 688, 10, "The findings of each study were coded line by line in NVivo 12 by"),
          ("text", 72, 674, 10, "two reviewers, who then met to compare the codes and the themes."),
          ("text", 72, 652, 10, "3. RESULTS OF THE SEARCH AND", "bold"),
          ("text", 72, 638, 10, "THE INCLUDED STUDIES", "bold"),
          ("text", 72, 624, 10, "We found twelve studies from six countries, most of them in hospitals.")]]
with tempfile.TemporaryDirectory() as tmp:
    fpdf = Path(tmp) / "fonts.pdf"
    make_layout_pdf(fpdf, FONTS)
    frows = extract_sentences(fpdf)
fwhere = {r["sentence"]: r for r in frows}
coded = [r for r in frows if "findings of each study were coded" in r["sentence"]]
check("a numbered line in the running-text font is not a heading",
      bool(coded) and coded[0]["part"] == "methods" and coded[0]["section"] == "2. Methods",
      [(r["part"], r["section"], r["sentence"]) for r in frows])
check("a heading over two lines in the heading font is joined",
      bool(fwhere.get("3. RESULTS OF THE SEARCH AND THE INCLUDED STUDIES", {}).get("is_heading"))
      and fwhere["We found twelve studies from six countries, most of them in hospitals."]["section"]
      == "3. RESULTS OF THE SEARCH AND THE INCLUDED STUDIES",
      [(r["part"], r["sentence"]) for r in frows if r["is_heading"]])

# The paper's part-heading style: a part name in another style, inside a
# part and before that part's own heading, is a subsection
LONG = "The included studies were read several times by the two authors of this review."
STYLES = [[("text", 72, 780, 12, "Introduction", "bold"),
           ("text", 72, 764, 10, LONG),
           ("text", 72, 740, 12, "Methods", "bold"),
           ("text", 72, 724, 10, LONG),
           ("text", 72, 702, 10, "Results"),
           ("text", 72, 688, 10, "The findings were coded line by line in NVivo 12 by both of us."),
           ("text", 72, 674, 10, LONG)],
          [("text", 72, 780, 12, "Results", "bold"),
           ("text", 72, 764, 10, LONG),
           ("text", 72, 740, 12, "Discussion", "bold"),
           ("text", 72, 724, 10, LONG)]]
with tempfile.TemporaryDirectory() as tmp:
    spdf = Path(tmp) / "styles.pdf"
    make_layout_pdf(spdf, STYLES)
    srows = extract_sentences(spdf)
nvivo = [r for r in srows if "NVivo" in r["sentence"]]
check("a part name in another style before the part's own heading is a subsection",
      bool(nvivo) and nvivo[0]["part"] == "methods" and nvivo[0]["section"] == "Results"
      and [r["part"] for r in srows if r["sentence"] == "Results" and r["page"] == 2] == ["results"],
      [(r["page"], r["part"], r["section"], r["sentence"][:30]) for r in srows])

# A structured abstract on page 1 with its labels set as headings in
# another style than the part headings: the labels stay in the abstract
ABSTRACT = [[("text", 72, 780, 10, "Background", "bold"),
             ("text", 72, 766, 10, LONG),
             ("text", 72, 744, 10, "Methods", "bold"),
             ("text", 72, 730, 10, "The findings were coded line by line in NVivo 12 by both of us."),
             ("text", 72, 708, 10, "Results", "bold"),
             ("text", 72, 694, 10, LONG),
             ("text", 72, 664, 12, "Introduction", "bold"),
             ("text", 72, 648, 10, LONG)],
            [("text", 72, 780, 12, "Methods", "bold"),
             ("text", 72, 764, 10, "We searched five databases and screened the records in Rayyan."),
             ("text", 72, 740, 12, "Results", "bold"),
             ("text", 72, 724, 10, LONG),
             ("text", 72, 700, 12, "Discussion", "bold"),
             ("text", 72, 684, 10, LONG)]]
with tempfile.TemporaryDirectory() as tmp:
    apdf = Path(tmp) / "abstract.pdf"
    make_layout_pdf(apdf, ABSTRACT)
    arows = extract_sentences(apdf)
apart = {r["sentence"][:20]: r["part"] for r in arows if not r["is_heading"]}
check("labels of a structured abstract set as headings stay in the abstract",
      apart.get("The findings were co") == "abstract"
      and apart.get("We searched five dat") == "methods",
      [(r["page"], r["part"], r["section"], r["sentence"][:30]) for r in arows])

# An abstract without an "Abstract" heading: labels in the text on page 1
from pdf_front import mark_unheaded_abstract  # noqa: E402
ab = [dict(page=1, part="unknown", is_heading=False, sentence=t) for t in (
    "A Review of Reviews", "Background.", "Many patients wait too long.", "Methods.",
    "We searched five databases.", "Results.", "We found ten studies.", "Conclusions.",
    "Waiting is common.", "It harms patients.", "Waiting times are long in many countries.",
    "One study found this.", "Another did not.")]
mark_unheaded_abstract(ab)
check("an abstract without a heading: from the first label to 3 sentences after the last",
      [r["part"] for r in ab] == ["unknown"] + ["abstract"] * 10 + ["unknown"] * 2,
      [r["part"] for r in ab])
one = [dict(page=1, part="unknown", is_heading=False, sentence=t)
       for t in ("Methods: we searched.", "Methods: we coded.", "More text.")]
mark_unheaded_abstract(one)
check("one kind of label is not an abstract", all(r["part"] == "unknown" for r in one))
# review 10: a run-in "Setting:" (a heading row) of a BMJ-style abstract
# does not end it
bmj = [dict(page=1, part="unknown", is_heading=h, sentence=t) for h, t in (
    (False, "A Trial"), (True, "Objective:"), (False, "To test a drug."), (True, "Setting:"),
    (False, "Two hospitals."), (True, "Results:"), (False, "The drug worked."))]
mark_unheaded_abstract(bmj)
check("a structured abstract label such as Setting: does not end the abstract",
      [r["part"] for r in bmj] == ["unknown"] + ["abstract"] * 6, [r["part"] for r in bmj])

from pdf_headings import outline_heading, outline_key  # noqa: E402
outline = {outline_key("Methods/design"): {2}, outline_key("Data synthesis"): set()}
check("a line named in the PDF outline on its page is a heading",
      outline_heading("Methods/design", 2, outline))
check("not on another page", not outline_heading("Methods/design", 3, outline))
check("outline without a page: any page", outline_heading("Data synthesis", 5, outline))
check("not a line the outline does not name", not outline_heading("Data analysis", 2, outline))
check("a numbered line: with its number or without it",
      outline_heading("2 Data synthesis", 5, {outline_key("2 Data synthesis"): set()})
      and outline_heading("2.1 Data synthesis", 5, outline)
      and not outline_heading("2.1 Data analysis", 5, outline))

# Numbered headings chosen for the whole paper (pdf_reading.heading_numbers)
from pdf_headings import chain_step, numbered_chain  # noqa: E402
from pdf_text import extract_sentences  # noqa: E402

check("chain: 2 after 1.3, 2.2 after 2.1.4, 3.4.1 after 3.3 skips one",
      (chain_step([1, 3], [2]), chain_step([2, 1, 4], [2, 2]), chain_step([3, 3], [3, 4, 1]))
      == (0, 0, 1))
check("chain: the same number again, or a parent, does not follow",
      chain_step([2], [2]) is None and chain_step([2, 1], [2]) is None)
CHAIN_PAGES = [
    ["A made-up review of support for carers", "1. Introduction",
     "Carers were offered several kinds of help. The main kinds were these:",
     "2. Peer support groups", "3. Online forums", "4. Home visits",
     "We reviewed studies of these services.",
     "2. Data sources and searches", "We searched three databases in 2020.",
     "2.1 Coding of findings", "Two reviewers coded the findings line by line."],
    ["3. Themes found", "Three themes were developed from the codes.",
     "4. Discussion", "The themes agree with earlier work.",
     "5. Conclusions", "Support should be offered early.",
     "This page has some more text so that it is not the last half.",
     "More text here to fill the page."],
    ["References", "Doe J. A made-up paper. J Made Up. 2011."],
]
with tempfile.TemporaryDirectory() as tmp:
    cpdf = Path(tmp) / "chain.pdf"
    make_pdf(cpdf, CHAIN_PAGES)
    by_line = {}
    for mode in ("off", "on"):
        rows = extract_sentences(cpdf, pdf_reading={"heading_numbers": mode == "on"})
        by_line[mode] = {r["sentence"]: r for r in rows}
    on, off = by_line["on"], by_line["off"]
    check("chain off: a numbered list in the Introduction hides the next headings",
          off.get("2. Peer support groups", {}).get("is_heading")
          and not off.get("2. Data sources and searches", {}).get("is_heading"),
          {k: (v["is_heading"], v["part"]) for k, v in off.items()})
    check("chain on: the list is not taken, the paper's own numbering is",
          not on.get("2. Peer support groups", {}).get("is_heading")
          and on.get("2. Data sources and searches", {}).get("is_heading")
          and on["2. Data sources and searches"]["part"] == "methods"
          and on.get("3. Themes found", {}).get("is_heading")
          and on.get("4. Discussion", {}).get("part") == "discussion",
          {k: (v["is_heading"], v["part"]) for k, v in on.items()})
    check("chain on: a sentence under the methods heading is in methods",
          any(k.startswith("Two reviewers coded") and v["part"] == "methods" for k, v in on.items()))

# Reading order by XY-cut (pdf_reading.reading_order): a two-column page
# whose right column comes first in the file
from pdf_text import read_pages_and_floats  # noqa: E402

LEFT = ["Left one: the first column starts with this line of text",
        "Left two: and goes on with this second line of text",
        "Left three: then ends with a third line of the column"]
RIGHT = ["Right one: the second column starts on this line here",
         "Right two: and carries on with another line of text",
         "Right three: before it ends with this last line here"]
XY_PAGE = [("text", 72, 800, 9, "Made-up Journal 2026 page 2"),
           ("text", 72, 760, 14, "A Title Set Across Both Columns of the Page")]
XY_PAGE += [("text", 312, 730 - 14 * i, 8, t) for i, t in enumerate(RIGHT)]
XY_PAGE += [("text", 72, 730 - 14 * i, 8, t) for i, t in enumerate(LEFT)]
XY_PAGE += [("text", 72, 40, 9, "Footer of the made-up page")]
with tempfile.TemporaryDirectory() as tmp:
    xpdf = Path(tmp) / "columns.pdf"
    make_layout_pdf(xpdf, [XY_PAGE])
    off_lines = read_pages_and_floats(xpdf)[0][0].split("\n")
    on_lines = read_pages_and_floats(xpdf, {"reading_order": True})[0][0].split("\n")
    check("xy-cut off: pdfium reads the right column first",
          off_lines.index(RIGHT[0]) < off_lines.index(LEFT[0]), off_lines)
    check("xy-cut on: header, title, left column, right column, footer",
          on_lines == ["Made-up Journal 2026 page 2", "A Title Set Across Both Columns of the Page"]
          + LEFT + RIGHT + ["Footer of the made-up page"], on_lines)

# Superscripts from character boxes (pdf_reading.superscripts)
from values import extract_values  # noqa: E402


def raised(x, y, pieces):
    """One line of text pieces (text, raised?) set with text rise."""
    ops = [f"BT 1 0 0 1 {x} {y} Tm"]
    for text, up in pieces:
        text = text.replace("(", "\\(").replace(")", "\\)")
        ops.append(f"/F1 {6 if up else 10} Tf {4 if up else 0} Ts ({text}) Tj")
    return ("raw", " ".join(ops) + " 0 Ts ET")


SUP_PAGE = [raised(72, 760, [("Heterogeneity was high (I", False), ("2", True),
                             (" = 75%) in the main analysis.", False)]),
            raised(72, 740, [("The Q statistic ", False), ("32", True),
                             (" was reported in most reviews.", False), ("4", True),
                             (" Pain was the outcome.", False)]),
            raised(72, 720, [("This line gives the running text its size and its font here.", False)]),
            raised(72, 700, [("Another line of running text to settle the size of the text.", False)])]
with tempfile.TemporaryDirectory() as tmp:
    spdf = Path(tmp) / "superscripts.pdf"
    make_layout_pdf(spdf, [SUP_PAGE])
    plain = " ".join(read_pages_and_floats(spdf)[0][0].split())
    sup = " ".join(read_pages_and_floats(spdf, {"superscripts": True})[0][0].split())
    check("superscripts off: raised digits stay digits", "(I2 = 75%)" in plain, plain)
    check("superscripts on: raised digits become superscript digits",
          "(I\u00b2 = 75%)" in sup and "statistic \u00b3\u00b2 was" in sup
          and "reviews.\u2074 Pain" in sup, sup)
    rows = extract_sentences(spdf, pdf_reading={"superscripts": True})
    check("superscripts on: a raised citation after a full stop ends the sentence",
          any(r["sentence"].endswith("reviews.\u2074") for r in rows)
          and any(r["sentence"].startswith("Pain was") for r in rows),
          [r["sentence"] for r in rows])
    vprof = {"version": "0", "scope_rules": {"clause_delimiters": [";"]},
             "values": [{"name": "Q", "pattern": r"\bQ statistic\b"},
                        {"name": "I2", "pattern": r"\bI\s?(\u00b2|2)(?![\d.])"}]}
    got = {(v["item"], v["value"]) for v in extract_values(rows, [], vprof)}
    check("superscripts on: I\u00b2 is read, a raised citation is not a value",
          got == {("I2", "75")}, got)
    off_rows = extract_sentences(spdf)
    got_off = {(v["item"], v["value"]) for v in extract_values(off_rows, [], vprof)}
    check("superscripts off: the raised citation is taken as a value (known limit)",
          ("Q", "32") in got_off, got_off)

# A page turned sideways: pdfium can join the running header (across the
# page) and the table caption (up the page) in one line; the line is split
# where the text turns, so the caption starts its own line (stress test)
from pdf_doc import PdfDoc  # noqa: E402


def turned(x, y, size, text):
    """Text set up the page (turned 90 degrees)."""
    return ("raw", f"BT /F1 {size} Tf 0 1 -1 0 {x} {y} Tm ({text}) Tj ET")


TURN_PAGE = [("text", 72, 800, 8, "Made-up et al. Journal (2026) 1:2 Page 5 of 9"),
             turned(80, 60, 9, "Table 2 Summary of the made-up studies in this review"),
             turned(100, 60, 8, "Study one      Country A      Interviews"),
             ("text", 72, 30, 8, "Footer line")]
with tempfile.TemporaryDirectory() as tmp:
    tpdf = Path(tmp) / "turned.pdf"
    make_layout_pdf(tpdf, [TURN_PAGE])
    doc = PdfDoc(tpdf)
    try:
        got = [(ln.angle, ln.text) for ln in doc.lines(0)]
    finally:
        doc.close()
    check("turned page: the header and the caption are split where the text turns",
          got[0] == (0, "Made-up et al. Journal (2026) 1:2 Page 5 of 9")
          and got[1][0] == 270 and got[1][1].startswith("Table 2 Summary"), got)

# The part-heading style: the labels of a structured abstract (four parts,
# all on page 1, one style) must not win over the part headings set in
# another style on several pages (review 8)
from pdf_headings import part_heading_lines  # noqa: E402
LABEL, HEAD, BODY = ("Sans-Bold", 9.0), ("Serif-Bold", 12.0), ("Serif", 10.0)
lines = [(1, "Background", LABEL), (1, "Some text.", BODY), (1, "Methods", LABEL),
         (1, "Results", LABEL), (1, "Conclusions", LABEL), (2, "Introduction", HEAD),
         (2, "Some text.", BODY), (3, "Methods", HEAD), (4, "Results", HEAD),
         (5, "Discussion", HEAD)]
flat = [(pg, text) for pg, text, _ in lines]
styles = [{"key": key, "styled": key != BODY} for _, _, key in lines]
got = part_heading_lines(flat, styles)
check("part-heading style: the headings on several pages, not the abstract labels",
      got == {"introduction": {5}, "methods": {7}, "results": {8}, "discussion": {9}}, got)
check("part-heading style: none when every candidate is on one page",
      part_heading_lines(flat[:5], styles[:5]) == {})

# xy_order: a column cut that would leave a part empty (lines with their
# right edge left of their left edge) ends instead of recursing for ever
from pdf_layout import CONTINUED_FROM, xy_order  # noqa: E402
from pdf_lines import Line  # noqa: E402
odd = [Line([("a", 100.0, 700.0, 10.0, 710.0, 0)]), Line([("b", 300.0, 700.0, 50.0, 710.0, 1)])]
check("xy_order ends with inverted boxes", len(xy_order(odd)) == 2)


def text_line(text, x, y):
    return Line([(ch, x + 5 * k, y, x + 5 * k + 5, y + 10, k) for k, ch in enumerate(text)])


# a footer that pdfium lists first stays at the end of the page
page = [text_line("Page 7 of 12", 72, 30), text_line("Running head", 72, 780)] + [
    text_line(f"Body line {k}", 72, 700 - 14 * k) for k in range(4)]
got = [ln.text for ln in xy_order(page)]
check("xy_order: footer stored first goes last, header first",
      got[0] == "Running head" and got[-1] == "Page 7 of 12", got)

# A page whose right column the file has first (without the option reading_order)
from pdf_layout import right_first  # noqa: E402
_col = lambda x, n, word: [text_line(f"{word} line {k} of the text", x, 700 - 14 * k) for k in range(n)]  # noqa: E731
_left, _right = _col(72, 10, "Left"), _col(320, 10, "Right")
_over = [text_line("A line of the text that stands across both of the columns of this made-up page", 72, 500 - 14 * k) for k in range(4)]
check("the right column first in the file", [right_first(_right + _left), right_first(_left + _right)] == [True, False])
check("... with one line of the left column before it, or three",
      [right_first(_left[:n] + _right + _left[n:]) for n in (1, 3)] == [True, False])
check("... two lines across the page may stand under them, not four",
      [right_first(_right + _left + _over[:n]) for n in (2, 4)] == [True, False])
check("... not with seven lines in a column", [right_first(_right[:n] + _left) for n in (8, 7)] == [True, False])
check("... nor on an empty page", right_first([]) is False)
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "p.pdf", [[("text", x, 700 - 14 * k, 9, f"{word} line {k} goes on with the words of the text")
                                           for x, word in ((320, "Right"), (72, "Left")) for k in range(10)]])
    _got = [ln.split()[0] for ln in read_pages_and_floats(Path(tmp) / "p.pdf")[0][0].split("\n")]
check("... such a page is read left column first", _got == ["Left"] * 10 + ["Right"] * 10, _got)

# A block over both columns (an abstract) that the file has after the text under it
from pdf_layout import late_block_first  # noqa: E402
_block = [text_line("A line of the abstract that stands across both of the columns of this made-up page", 72, 780 - 14 * k)
          for k in range(3)]
_head = [text_line("Running head", 72, 810)]
check("a late block comes before the columns under it", late_block_first(_left + _right + _block) == _block + _left + _right)
check("... and after a line over it that the file has first",
      late_block_first(_head + _left + _right + _block) == _head + _block + _left + _right)
check("... and the columns are put in order too", late_block_first(_right + _left + _block) == _block + _left + _right)
check("... text that follows the block in the file follows the columns",
      late_block_first(_left + _right + _block + _over) == _block + _left + _right + _over)
for _what, _lines in (("a block in its place", _block + _left + _right), ("two lines over both columns", _left + _right + _block[:2]),
                      ("three lines in a column", _left[:3] + _right + _block), ("text in one column only", _left + _block),
                      ("a part of the columns even before", _left[:5] + _head + _left[5:] + _right + _block),
                      ("a block under the columns", _left + _right + _over),
                      ("a block after another one", _left + _right + _over + _block), ("an empty page", [])):
    check(f"no late block: {_what}", late_block_first(_lines) == _lines)
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "p.pdf", [[("text", x, 640 - 14 * k, 9, f"{word} line {k} goes on with the words of the text")
                                           for x, word in ((72, "Left"), (320, "Right")) for k in range(10)]
                                          + [("text", 72, 740 - 14 * k, 9, f"Abstract line {k} goes on over both of the columns of "
                                              "this made-up page to its right edge, as it does in many journals") for k in range(4)]])
    _got = [ln.split()[0] for ln in read_pages_and_floats(Path(tmp) / "p.pdf")[0][0].split("\n")]
check("... a page with one is read from the block on", _got == ["Abstract"] * 4 + ["Left"] * 10 + ["Right"] * 10, _got)

# Run-in headings: a bold "Data sources." at the start of a line of
# running text is split off as a heading; a bold "Table 2." is not
def run_in(x, y, head, text):
    esc = lambda s: s.replace("(", "\\(").replace(")", "\\)")
    return ("raw", f"BT 1 0 0 1 {x} {y} Tm /F2 10 Tf ({esc(head)}) Tj /F1 10 Tf ({esc(text)}) Tj ET")


RUN_IN = [[("text", 72, 780, 12, "Methods", "bold"),
           ("text", 72, 760, 10, "The review followed the three stages of a thematic synthesis study."),
           ("text", 72, 746, 10, "Two reviewers worked on each stage and met to compare their work."),
           run_in(72, 724, "Data sources.", " We searched three databases for studies of nurses."),
           ("text", 72, 710, 10, "The searches were run again before the analysis to find new studies."),
           run_in(72, 688, "Table 2.", " Studies by country and the setting of the care given."),
           ("text", 72, 674, 10, "Most of the included studies came from hospitals in three countries.")]]
with tempfile.TemporaryDirectory() as tmp:
    rpdf = Path(tmp) / "run_in.pdf"
    make_layout_pdf(rpdf, RUN_IN)
    rrows = extract_sentences(rpdf)
searched = [r for r in rrows if r["sentence"].startswith("We searched three databases")]
check("a run-in heading is split off its line",
      any(r["is_heading"] and r["sentence"] == "Data sources." for r in rrows)
      and bool(searched) and searched[0]["section"] == "Data sources."
      and searched[0]["part"] == "methods" and not searched[0]["is_heading"],
      [(r["is_heading"], r["section"], r["sentence"]) for r in rrows])
# review 10: a sentence in the running text's font followed by a sentence
# in another font is not a run-in heading; a bold "Funding:" followed by
# "(1) ..." is
def plain_then_bold(x, y, head, text):
    esc = lambda s: s.replace("(", "\\(").replace(")", "\\)")
    return ("raw", f"BT 1 0 0 1 {x} {y} Tm /F1 10 Tf ({esc(head)}) Tj /F2 10 Tf ({esc(text)}) Tj ET")


RUN_IN2 = [[("text", 72, 780, 12, "Methods", "bold"),
            ("text", 72, 760, 10, "The review followed the three stages of a thematic synthesis study."),
            ("text", 72, 746, 10, "Two reviewers worked on each stage and met to compare their work."),
            plain_then_bold(72, 724, "We searched MEDLINE.", " In addition we searched two more sources."),
            ("text", 72, 710, 10, "The searches were run again before the analysis to find new studies."),
            run_in(72, 688, "Funding:", " (1) a grant from the Example Trust paid for the reviewers."),
            ("text", 72, 674, 10, "Most of the included studies came from hospitals in three countries.")]]
with tempfile.TemporaryDirectory() as tmp:
    rpdf2 = Path(tmp) / "run_in2.pdf"
    make_layout_pdf(rpdf2, RUN_IN2)
    rrows2 = extract_sentences(rpdf2)
check("a plain sentence before a sentence in another font is not a heading",
      not any(r["is_heading"] and r["sentence"].startswith("We searched") for r in rrows2),
      [(r["is_heading"], r["sentence"]) for r in rrows2])
check("a run-in heading before text that starts with a bracket",
      any(r["is_heading"] and r["sentence"] == "Funding:" for r in rrows2),
      [(r["is_heading"], r["sentence"]) for r in rrows2])
check("a bold table label at the start of a line is not a run-in heading",
      not any(r["is_heading"] and r["sentence"].startswith("Table 2") for r in rrows),
      [(r["is_heading"], r["sentence"]) for r in rrows])

# December 2026: a back-matter heading without a stop, in its own font
# ("Funding This study ...", Springer) is split off and, in the second half
# of the paper, starts the back matter; a bold word that is not a
# back-matter title is not split off
RUN_IN3 = [[("text", 72, 780, 12, "Methods", "bold"),
            ("text", 72, 760, 10, "The review followed the three stages of a thematic synthesis study."),
            ("text", 72, 746, 10, "Two reviewers worked on each stage and met to compare their work.")],
           [("text", 72, 780, 12, "Conclusion", "bold"),
            ("text", 72, 760, 10, "Nurses need more time with patients, as the included studies show."),
            run_in(72, 738, "Funding", " This study was funded by the Example Trust for nurses."),
            run_in(72, 716, "Nurses", " in the included studies worked in hospitals in three countries."),
            run_in(72, 694, "Data availability", " All data are in the article and its tables.")]]
with tempfile.TemporaryDirectory() as tmp:
    rpdf3 = Path(tmp) / "run_in3.pdf"
    make_layout_pdf(rpdf3, RUN_IN3)
    rrows3 = extract_sentences(rpdf3)
funded = [r for r in rrows3 if r["sentence"].startswith("This study was funded")]
check("a back-matter heading without a stop is split off and starts the back matter",
      any(r["is_heading"] and r["sentence"] == "Funding" for r in rrows3)
      and bool(funded) and funded[0]["section"] == "Funding" and funded[0]["part"] == "back_matter",
      [(r["is_heading"], r["part"], r["section"], r["sentence"]) for r in rrows3])
check("a bold word that is not a back-matter title is not split off",
      not any(r["is_heading"] and r["sentence"] == "Nurses" for r in rrows3),
      [(r["is_heading"], r["sentence"]) for r in rrows3])
shared = [r for r in rrows3 if r["sentence"].startswith("All data are in the article")]
check("a data availability heading without a stop is split off",
      bool(shared) and shared[0]["section"] == "Data availability",
      [(r["is_heading"], r["part"], r["section"], r["sentence"]) for r in rrows3])

# December 2026: other names of the statements start the back matter
# ("Declaration of competing interest", "Disclosure statement",
# "Funding/Support"); a body heading that is not one keeps its part
from section_names import common_part  # noqa: E402
check("other names of the statements are back-matter headings",
      all(common_part(t) == "back_matter" for t in (
          "Declaration of competing interest", "Declaration of Conflicting Interests",
          "Potential conflicts of interest", "Disclosure statement", "Funding/Support",
          "Conflict of Interest Disclosures", "Sources of funding", "Financial support"))
      and common_part("Financial outcomes") is None and common_part("Disclosure of diagnosis") is None)

# December 2026: a statement after the reference list ("Competing
# interests: none", "Acknowledgments Funding: ...") starts the back matter;
# a numbered reference entry after it goes back to the reference list
AFTER_REFS = [[("text", 72, 780, 12, "Methods", "bold"),
               ("text", 72, 760, 10, "The review followed the three stages of a thematic synthesis study."),
               ("text", 72, 740, 12, "References", "bold"),
               ("text", 72, 720, 10, "1. Smith J, Jones K. A study of nurses. Nurs Res. 2020;3:1-9."),
               ("text", 72, 706, 10, "Competing interests: The authors declare no competing interests."),
               ("text", 72, 692, 10, "Acknowledgments Funding: This work was supported by the Example Trust."),
               ("text", 72, 678, 10, "2. Brown A, Green B. Funding of care homes. Lancet. 2021;4:2-8.")]]
with tempfile.TemporaryDirectory() as tmp:
    apdf = Path(tmp) / "after_refs.pdf"
    make_layout_pdf(apdf, AFTER_REFS)
    arows = extract_sentences(apdf)
declared = [r for r in arows if "declare no competing" in r["sentence"]]
supported = [r for r in arows if "supported by the Example Trust" in r["sentence"]]
brown = [r for r in arows if "Brown A" in r["sentence"]]
check("a statement after the reference list is back matter",
      bool(declared) and declared[0]["part"] == "back_matter"
      and declared[0]["section"] == "Competing interests"
      and bool(supported) and supported[0]["part"] == "back_matter",
      [(r["part"], r["section"], r["sentence"]) for r in arows])
check("a reference entry after the statements is back in the reference list",
      bool(brown) and brown[0]["part"] == "references",
      [(r["part"], r["section"], r["sentence"]) for r in arows])

# A reference list without a heading we know: its numbered entries start it;
# a numbered list of the body (no years) does not
from pdf_sections import reference_list_start  # noqa: E402

ENTRIES = [f"[{k}] A. Doe, B. Roe, Made-up J. {2000 + k}, {k}, 12." for k in range(1, 8)]
STEPS = [f"{k}. Read the papers again and write notes on them" for k in range(1, 8)]
NO_HEADING = [[("text", 72, 780, 12, "Introduction", "bold"),
               ("text", 72, 760, 10, "Care homes were studied in many countries before this review.")],
              [("text", 72, 780, 12, "Discussion", "bold"),
               ("text", 72, 760, 10, "The review followed the three stages of a thematic synthesis study."),
               ("text", 72, 740, 10, "Published online: December 2, 2020")]
              + [("text", 72, 720 - 14 * k, 10, entry) for k, entry in enumerate(ENTRIES)]]
with tempfile.TemporaryDirectory() as tmp:
    hpdf = Path(tmp) / "no_heading.pdf"
    make_layout_pdf(hpdf, NO_HEADING)
    hrows = extract_sentences(hpdf)
check("a reference list without a heading starts at its first entry",
      [r["part"] for r in hrows if r["sentence"].startswith("[1]")] == ["references"]
      and all(r["part"] == "references" for r in hrows if "Made-up J." in r["sentence"])
      and all(r["part"] != "references" for r in hrows if "Published online" in r["sentence"]),
      [(r["part"], r["sentence"]) for r in hrows])
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "first_page.pdf", [NO_HEADING[1], [
        ("text", 72, 780, 10, "We report the case of a person who lived in a care home.")]])
    frows = extract_sentences(Path(tmp) / "first_page.pdf")
check("a list on page 1 with the text after it starts no reference list",
      all(r["part"] != "references" for r in frows), [(r["part"], r["sentence"]) for r in frows])
_flat = lambda lines: [(1, x) for x in lines]  # noqa: E731
check("reference_list_start: entries need years, a run from 1, and no body heading after them",
      reference_list_start(_flat(["Text"] + ENTRIES), -1) == 1
      and reference_list_start(_flat(ENTRIES[:3] + ENTRIES[4:]), -1) == 0      # a label lost
      and reference_list_start(_flat(STEPS), -1) is None
      and reference_list_start(_flat(ENTRIES[:4]), -1) is None
      and reference_list_start(_flat(ENTRIES[1:]), -1) is None
      and reference_list_start(_flat(ENTRIES), 3) is None)

# "Open access" over the title of a letter is no back matter; at the end of
# the paper (over the licence) it is
LETTER = [[("text", 72, 780, 12, "Open access", "bold"),
           ("text", 72, 740, 16, "Care homes after the storm", "bold"),
           ("text", 72, 700, 10, "Many care homes were closed for some weeks after the storm.")],
          [("text", 72, 780, 10, "The staff told us that they had slept in the building."),
           ("text", 72, 750, 12, "Open access", "bold"),
           ("text", 72, 730, 10, "This made-up article is free to read.")]]
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "letter.pdf", LETTER)
    lrows = extract_sentences(Path(tmp) / "letter.pdf")
lparts = {r["sentence"][:9]: r["part"] for r in lrows}
check("Open access on page 1 of a letter does not start the back matter",
      lparts["Many care"] == "unknown" and lparts["The staff"] == "unknown"
      and lparts["This made"] == "back_matter", [(r["part"], r["sentence"]) for r in lrows])

LONG = LETTER[:1] + [[("text", 72, 780, 10, f"Page {k} of the made-up report goes on here.")]
                     for k in range(2, 6)]
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "long.pdf", LONG)
    lparts = [r["part"] for r in extract_sentences(Path(tmp) / "long.pdf")]
check("... nor on page 1 of a longer paper", set(lparts) == {"unknown"}, lparts)
check("titles after the reference list: the publisher's note",
      [common_part(t) for t in ("Publisher’s Note", "Disclaimer/Publisher’s Note",
                                "Publisher's note", "Note")] == ["back_matter"] * 3 + [None])


# a statement in small print on an early page (PLOS): back matter, and the
# running text after it goes on in its part; in the text's size it is not
def _aside(size):
    small = lambda y, head, text: ("raw", f"BT 1 0 0 1 72 {y} Tm /F2 {size} Tf ({head}) Tj "
                                          f"/F1 {size} Tf ({text}) Tj ET")
    body = [("text", 72, 740 - 14 * k, 10, "The nurses of the made-up homes told us how they work.")
            for k in range(12)]
    first = [("text", 72, 780, 12, "Introduction", "bold")] + body + [
        small(560, "Funding:", " The Example Trust paid for the study of the homes."),
        small(548, "Supplementary Materials:", " The forms are on the site of the journal."),
        ("text", 72, 520, 10, "Many homes were also closed for weeks after the storm.")]
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "aside.pdf", [first] + [body] * 4)
        rows = extract_sentences(Path(tmp) / "aside.pdf")
    return {r["sentence"][:9]: r["part"] for r in rows if not r["is_heading"]}


_small, _same = _aside(8), _aside(10)
check("a statement in small print on an early page is back matter; the text goes on",
      (_small.get("The Examp"), _small.get("The forms"), _small.get("Many home"))
      == ("back_matter", "back_matter", "introduction"), _small)
check("... in the size of the running text it is not", _same.get("The Examp") == "introduction", _same)

# December 2026: the reference list in the first half of the PDF (figures
# and tables printed after it), other titles of it, and Cell Press methods


def parts_of(pages):
    """{first 20 characters of a sentence: part} of a made-up PDF."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "refs.pdf"
        make_pdf(path, pages)
        return {r["sentence"][:20]: r["part"] for r in extract_sentences(path)}


BODY_PAGE = ["Introduction", "Nurses support patients at home.", "Methods",
             "We interviewed twenty nurses.", "Results", "Three themes were found."]
ENTRY = "Smith J, Jones K. A study of nurses. Nurs Res. 2020."
FILLER = [["Some text of a figure is here."], ["More text of a figure is here."],
          ["Last text of a figure is here."]]
got = parts_of([BODY_PAGE, ["Discussion", "The themes agree.", "Funding", "The Example Trust paid.",
                            "References", ENTRY]] + FILLER)
check("References in the first half, after the back matter, starts the list",
      got.get("Smith J, Jones K. A ") == "references" and got.get("The Example Trust pa") == "back_matter", got)
got = parts_of([["Introduction", "Nurses support patients at home."],
                ["References", "A column of a table of studies.", "Methods",
                 "We interviewed twenty nurses."]] + FILLER)
check("References before a later body heading does not",
      got.get("We interviewed twent") == "methods", got)
got = parts_of([["Introduction", "Nurses support patients at home."],
                ["References", "A column of a table of studies.", "Care at home differs by place."]]
               + FILLER + [["References", ENTRY]])
check("nor a table column in a review whose own reference list comes later",
      got.get("Care at home differs") == "introduction" and got.get("Smith J, Jones K. A ") == "references", got)
for title in ("REFERENCES AND NOTES", "References:", "REFERENCES AND NOTES 1.", "REFERENCE"):
    got = parts_of([BODY_PAGE, ["Funding", "The Example Trust paid.", title, ENTRY]])
    check(f"{title}: starts the reference list", got.get("Smith J, Jones K. A ") == "references", got)
# an award number, or thanks to a funder over two lines, is not a heading:
# the statement stays under its own
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "awards.pdf"
    make_pdf(path, [BODY_PAGE, ["Funding", "NIH R01HL000001", "Example Trust 12345678",
                                "AB acknowledges the Example Trust", "Early Career Fellowship 42."]])
    awards = [r for r in extract_sentences(path) if r["page"] == 2]
check("award numbers and thanks to a funder are not headings",
      [r["sentence"] for r in awards if r["is_heading"]] == ["Funding"]
      and {(r["part"], r["section"]) for r in awards} == {("back_matter", "Funding")}, awards)
check("a heading with a year or a gene name stays one",
      [is_heading(s, "The next line") for s in ("Cohort of 2019", "Loss of BRCA1 in cells")]
      == [True, True])
got = parts_of([BODY_PAGE, ["Reference", "Number of patients in the study.", "The themes agree well."]])
check("Reference over other text (a table column) does not",
      "references" not in got.values(), got)
got = parts_of([BODY_PAGE, ["Discussion", "The themes agree.", "References", ENTRY,
                            "STAR\u00b7METHODS", "Mice were kept in cages.", "Data availability",
                            "All data are in the paper.", "METHOD DETAILS", "Mice were weighed daily."]])
check("STAR METHODS after the reference list is the Methods, also after its data statement",
      got.get("Mice were kept in ca") == "methods" and got.get("Mice were weighed da") == "methods", got)

# Page notes in the margin: a small licence line under the running text
# is left out; a small reference entry there is kept
NOTES = [[("text", 72, 780, 10, "The review followed the three stages of a thematic synthesis study."),
          ("text", 72, 766, 10, "Two reviewers worked on each stage and met to compare their work."),
          ("text", 72, 752, 10, "The searches were run again before the analysis to find new studies."),
          ("text", 72, 738, 10, "Most of the included studies came from hospitals in three countries."),
          ("text", 72, 700, 7, "12. Smith J, Jones K, et al. Coding in reviews. J Rev. 2019;4:1-9. doi:10.1/x"),
          ("text", 72, 74, 7, "Data are available at https://osf.io/abcde and on request."),
          ("text", 72, 60, 7, "Published under a Creative Commons licence. https://example.org/notes")]]
with tempfile.TemporaryDirectory() as tmp:
    npdf = Path(tmp) / "notes.pdf"
    make_layout_pdf(npdf, NOTES)
    ntext = read_pages_and_floats(npdf)[0][0]
check("a small licence line under the running text is left out",
      "Creative Commons" not in ntext and "Smith J, Jones K" in ntext, ntext)
check("a small data statement with a link under the running text is kept",
      "osf.io/abcde" in ntext, ntext)
# a small funding statement with a link is kept too ("funding", "grants"
# are statement words)
NOTES2 = [[("text", 72, 780, 10, "The review followed the three stages of a thematic synthesis study."),
           ("text", 72, 766, 10, "Two reviewers worked on each stage and met to compare their work."),
           ("text", 72, 752, 10, "The searches were run again before the analysis to find new studies."),
           ("text", 72, 738, 10, "Most of the included studies came from hospitals in three countries."),
           ("text", 72, 74, 7, "Funding: grants from the Example Trust, https://example.org/award")]]
with tempfile.TemporaryDirectory() as tmp:
    npdf2 = Path(tmp) / "notes2.pdf"
    make_layout_pdf(npdf2, NOTES2)
    ntext2 = read_pages_and_floats(npdf2)[0][0]
check("a small funding statement with a link under the running text is kept",
      "Example Trust" in ntext2, ntext2)

# a back-matter word set in its own font without a space after it is part
# of a longer word ("Funding" bold, "Agency" plain): not a heading
RUN_IN4 = [[("text", 72, 780, 12, "Methods", "bold"),
            ("text", 72, 760, 10, "The review followed the three stages of a thematic synthesis study."),
            ("text", 72, 746, 10, "Two reviewers worked on each stage and met to compare their work.")],
           [("text", 72, 780, 12, "Conclusion", "bold"),
            ("text", 72, 760, 10, "Nurses need more time with patients, as the included studies show."),
            run_in(72, 738, "Funding", "Agency Reports were read by two reviewers in each country.")]]
with tempfile.TemporaryDirectory() as tmp:
    rpdf4 = Path(tmp) / "run_in4.pdf"
    make_layout_pdf(rpdf4, RUN_IN4)
    rrows4 = extract_sentences(rpdf4)
check("a font change inside a word does not split off a back-matter heading",
      not any(r["is_heading"] and r["sentence"] == "Funding" for r in rrows4),
      [(r["is_heading"], r["part"], r["sentence"]) for r in rrows4])

# Tagged PDFs: a line marked /Artifact outside the running text (a
# running head) is left out; a marked line inside it (a statement in the
# back matter, as some PDFs mark them) is kept; in an untagged PDF the
# marks are not read
def artifact_page(head_y, statement_y):
    mark = lambda y, s: ("raw", f"/Artifact BMC BT /F1 8 Tf 1 0 0 1 72 {y} Tm ({s}) Tj ET EMC")
    return [mark(head_y, "Author manuscript; available in PMC 2025 May 1."),
            ("text", 72, 780, 10, "The review followed the three stages of a thematic synthesis study."),
            ("text", 72, 766, 10, "Two reviewers worked on each stage and met to compare their work."),
            mark(statement_y, "Conflict of interest: none declared by the two reviewers."),
            ("text", 72, 738, 10, "The searches were run again before the analysis to find new studies."),
            ("text", 72, 724, 10, "Most of the included studies came from hospitals in three countries.")] + [
            ("text", 72, 710 - 14 * k, 10, f"Each of the {k + 2} themes was checked by a second reviewer in turn.")
            for k in range(6)]
with tempfile.TemporaryDirectory() as tmp:
    apdf = Path(tmp) / "tagged.pdf"
    make_layout_pdf(apdf, [artifact_page(820, 752)], tagged=True)
    atext = read_pages_and_floats(apdf)[0][0]
    upath = Path(tmp) / "untagged.pdf"
    make_layout_pdf(upath, [artifact_page(820, 752)])
    utext = read_pages_and_floats(upath)[0][0]
check("a running head marked /Artifact in a tagged PDF is left out",
      "Author manuscript" not in atext and "three stages" in atext, atext)
check("a marked line inside the running text is kept", "Conflict of interest" in atext, atext)
check("an untagged PDF's marks are not read", "Author manuscript" in utext, utext)

# only the mark with this very name
from pdf_doc import PdfDoc  # noqa: E402
def marked_lines(*names):
    """Line.artifact of a line for each name of a mark."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "marks.pdf"
        make_layout_pdf(path, [[("raw", f"/{name} BMC BT /F1 10 Tf 1 0 0 1 72 {780 - 14 * k} Tm (Line {k}) Tj ET EMC")
                                for k, name in enumerate(names)]], tagged=True)
        with PdfDoc(path) as doc:
            return [line.artifact for line in doc.lines(0)]
_got = marked_lines("Artifact", "Span", "Artefact", "Artifacts", "Artifact")
check("other marks than /Artifact, also as long or longer, are none", _got == [1, 0, 0, 0, 1], _got)

# lines are tidied before they are joined: a soft hyphen or a hyphen
# U+2010 at a line end joins the word, zero-width spaces go
from pdf_sections import page_lines as text_lines  # noqa: E402
tl = text_lines(["Studies of nurs\u00ad\nes in self\u2010\nreported care, see doi.org/10.1\u200b/x."])[0]
check("soft hyphen, U+2010 and zero-width space tidied",
      tl == ["Studies of nurs\ufffe", "es in self-", "reported care, see doi.org/10.1/x."], tl)

# the label of a Cochrane abstract, with either apostrophe
from pdf_front import ABSTRACT_LABEL  # noqa: E402
check("Authors' conclusions with a straight or curly apostrophe is an abstract label",
      all(ABSTRACT_LABEL.match(s) for s in ("Authors' conclusions: x", "Authors\u2019 conclusions: x")))

# A period inside square brackets does not end the sentence
check("no sentence end inside square brackets",
      [s for _, s in split_sentences("Smith J. [A review of 17 cases. Author's transl]. Next one here.")]
      == ["Smith J. [A review of 17 cases. Author's transl].", "Next one here."])

# Table numbers in Roman numerals and with an e ("Table e1", "eTable 2")
from pdf_captions import CAPTION_START  # noqa: E402
from pdf_text import TABLE_NUMBER_LABEL  # noqa: E402
check("captions with Roman numerals and e-numbers",
      all(CAPTION_START.match(s) for s in ("Table I. Baseline", "TABLE IV Characteristics",
                                            "Table e1. Search terms", "eTable 2 Terms"))
      and not CAPTION_START.match("Table I shows the results")
      and [TABLE_NUMBER_LABEL.match(s).group(1) for s in ("Table II.", "Table e1")] == ["II", "e1"])

# One capital letter after a word in lower case ends a sentence when the
# next word starts sentences; an initial does not
check("a label letter ends a sentence; initials do not",
      [s for _, s in split_sentences("They were in group A. The others were in group B.")]
      == ["They were in group A.", "The others were in group B."]
      and len(split_sentences("We thank J. A. Smith and J. Jones for help.")) == 1)

# A note inside the Methods, then the reference list: the statement after the
# list does not go back to the Methods on the next page
NOTE_REFS = [[("text", 72, 780, 12, "Introduction", "bold"),
              ("text", 72, 760, 10, "Care homes were studied in many countries before this review.")],
             [("text", 72, 780, 12, "Methods", "bold"),
              ("text", 72, 760, 10, "The review followed the three stages of a thematic synthesis study."),
              ("text", 72, 740, 12, "Ethics approval", "bold"),
              ("text", 72, 720, 10, "Not needed for a review of published studies."),
              ("text", 72, 700, 12, "References", "bold"),
              ("text", 72, 680, 10, "1. Smith J, Jones K. A study of nurses. Nurs Res. 2020;3:1-9."),
              ("text", 72, 666, 10, "Competing interests: The authors declare no competing interests.")],
             [("text", 72, 780, 10, "The journal stays neutral about claims in published maps.")]]
with tempfile.TemporaryDirectory() as tmp:
    npdf = Path(tmp) / "note_refs.pdf"
    make_layout_pdf(npdf, NOTE_REFS)
    nrows = extract_sentences(npdf)
neutral = [r for r in nrows if "stays neutral" in r["sentence"]]
check("after the reference list, a note in the Methods is not gone back to",
      bool(neutral) and neutral[0]["part"] == "back_matter",
      [(r["part"], r["sentence"]) for r in nrows])

# A caption's label alone on its line at the top of many pages is no running
# header; a real one is
from sentences import repeated_lines  # noqa: E402
_pages = [["Doe et al. Care homes", f"FIGURE {k}", "Some text of the page.", "More text."] for k in range(1, 6)]
check("FIGURE 1, FIGURE 2 ... are no running header",
      repeated_lines(_pages) == {"doe et al. care homes", "some text of the page.", "more text."},
      repeated_lines(_pages))
_pages = [[f"Table {k} (continued)", "a", "b", "c", "d", "e", "f"] for k in range(1, 6)]
check("Table 2 (continued) is no running header", not any("table" in x for x in repeated_lines(_pages)),
      repeated_lines(_pages))

# Page 1 with the introduction's column stored before the abstract, keywords,
# then the introduction going on without a heading
INTRO_FIRST = [[("text", 72, 780, 12, "Introduction", "bold"),
                ("text", 72, 760, 10, "Night work is common in the care homes of many countries today."),
                ("text", 72, 700, 12, "Abstract", "bold"),
                ("text", 72, 680, 10, "We asked nurses about their work at night in three care homes."),
                ("text", 72, 660, 12, "Keywords", "bold"),
                ("text", 72, 640, 10, "nurses, night work")],
               [("text", 72, 780, 10, "Few studies have asked the nurses themselves about their sleep."),
                ("text", 72, 740, 12, "Methods", "bold"),
                ("text", 72, 720, 10, "We held interviews with twenty nurses in three care homes.")]]


def layout_parts(pages):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "a.pdf"
        make_layout_pdf(path, pages)
        return [(r["sentence"], r["part"]) for r in extract_sentences(path) if not r["is_heading"]]


def part_with(rows, words):
    return next((p for s, p in rows if words in s), None)


_rows = layout_parts(INTRO_FIRST)
check("the abstract after the introduction's first column; then the introduction goes on",
      [part_with(_rows, w) for w in ("Night work is", "We asked nurses", "Few studies", "We held")]
      == ["introduction", "abstract", "introduction", "methods"], _rows)

check("a heading after the keywords ends them",
      section_part("Clinical practice message", "keywords", False) == "other"
      and section_part("Introduction and Background", "keywords", False) == "introduction"
      and section_part("Search strategy", "keywords", False) == "methods"
      and section_part("Correspondence:", "keywords", False) == "keywords"
      and section_part("Summary", "discussion", False) == "discussion")

from pdf_front import end_keywords, mark_structured_abstract, split_statements  # noqa: E402


def _row(sentence, part, heading=False, page=1, section=""):
    return dict(sentence=sentence, part=part, is_heading=heading, page=page, section=section)


_kw = [_row("Keywords", "keywords", True, section="Keywords"),
       _row("nurses, sleep, care homes", "keywords", section="Keywords"),
       _row("Received 3 May 2023 by the editors and accepted after one round of review.", "keywords",
            section="Keywords"),
       _row("Nurses who work at night often sleep badly on the days between their shifts.", "keywords",
            section="Keywords"),
       _row("This is known.", "keywords", section="Keywords")]
end_keywords(_kw)
check("running text after the keywords is not keywords",
      [(r["part"], r["section"]) for r in _kw] == [("keywords", "Keywords")] * 3 + [("unknown", "")] * 2, _kw)

_st = [_row("A study of sleep", "unknown"), _row("BACKGROUND:", "introduction", True),
       _row("Sleep is short.", "introduction"), _row("Purpose: To ask nurses.", "introduction"),
       _row("METHODS:", "introduction", True), _row("We asked them.", "introduction"),
       _row("RESULTS:", "introduction", True), _row("They slept badly.", "introduction"),
       _row("KEY WORDS:", "introduction", True), _row("Nurses are many.", "introduction")]
mark_structured_abstract(_st)
check("a structured abstract without a heading, read as the introduction",
      [r["part"] for r in _st] == ["unknown"] + ["abstract"] * 7 + ["introduction"] * 2, _st)
_st = [_row("Background: Sleep is short.", "introduction"), _row("Purpose: To ask.", "introduction"),
       _row("Nurses are many.", "introduction")]
mark_structured_abstract(_st)
check("two labels are not a structured abstract", {r["part"] for r in _st} == {"introduction"}, _st)

from pdf_front import end_abstract  # noqa: E402
_runs = ([_row("Abstract", "abstract", True), _row("We studied homes.", "abstract"),
          _row("Abbreviations:", "back_matter", True), _row("CH, care home", "back_matter")]
         + [_row(f"The text of page {k} goes on.", "abstract", False, k) for k in (1, 2, 3)])
end_abstract(_runs)
check("end_abstract: running text after a note that interrupted the abstract",
      [r["part"] for r in _runs] == ["abstract"] * 2 + ["back_matter"] * 2 + ["other"] * 3,
      [r["part"] for r in _runs])
_ab = [_row("Summary", "abstract", True), _row("Pain is long.", "abstract"),
       _row("Methods:", "abstract", True), _row("We read papers.", "abstract"),
       _row("Keywords.", "abstract", True), _row("pain, care", "abstract"),
       _row("Definition of pain", "abstract", True), _row("Pain is a feeling.", "abstract"),
       _row("Methods", "methods", True, 2), _row("Abstract", "abstract", True, 9)]
end_abstract(_ab)
check("an abstract ends at the first heading after its keywords; a later one is left alone",
      [r["part"] for r in _ab] == ["abstract"] * 6 + ["other"] * 2 + ["methods", "abstract"], _ab)
_ab = [_row("Abstract", "abstract", True), _row("Pain is long.", "abstract"),
       _row("Funding", "back_matter", True), _row("None.", "back_matter"),
       _row("It hurts.", "abstract", page=2), _row("Kinds of pain", "abstract", True, 2),
       _row("There are two.", "abstract", page=2), _row("The first is short.", "abstract", page=3)]
end_abstract(_ab)
check("an abstract that reaches a third page ends at the heading before it",
      [r["part"] for r in _ab] == ["abstract"] * 2 + ["back_matter"] * 2 + ["abstract"] + ["other"] * 3, _ab)
_ab = [_row("Abstract", "abstract", True), _row("Background:", "abstract", True),
       _row("Pain is long.", "abstract"), _row("Conclusions:", "abstract", True, 2),
       _row("It hurts.", "abstract", page=2)]
end_abstract(_ab)
check("an abstract of two pages stays whole", {r["part"] for r in _ab} == {"abstract"}, _ab)

from pdf_front import mark_plain_abstract  # noqa: E402
_long = ["We measured the pain of many people in three large towns.",
         "The pain was much longer in the old than in the young.",
         "Care for the old should start with a talk about their pain."]


def _plain(*rows):
    rows = [_row(t, "unknown", h) for t, h in rows]
    mark_plain_abstract(rows)
    return rows


_text = [(t, False) for t in _long]
_ab = _plain(("Pain in towns", False), *_text, ("Keywords: pain, town", False))
check("an abstract without heading or labels: from the first full sentence to the keywords",
      [r["part"] for r in _ab] == ["unknown"] + ["abstract"] * 3 + ["unknown"], _ab)
_ab = _plain(*_text, ("1. Kinds of pain", True))
check("... or to the first numbered heading", {r["part"] for r in _ab[:3]} == {"abstract"}, _ab)
_ab = _plain(*_text, ("Case report", True), ("2. Methods", True))
check("another heading does not end an abstract: nothing is marked",
      {r["part"] for r in _ab} == {"unknown"}, _ab)
_ab = _plain(*_text[:2], ("Introduction", True))
check("two sentences are too few without the word", {r["part"] for r in _ab} == {"unknown"}, _ab)
_ab = _plain(("Pain in towns A. Smith ABSTRACT: Pain is long in many towns.", False), ("Introduction", True))
check("the word Abstract inside a line starts the abstract",
      [(r["sentence"], r["part"]) for r in _ab[:2]]
      == [("Pain in towns A. Smith", "unknown"), ("Pain is long in many towns.", "abstract")], _ab)
_ab = _plain(("Graphical abstract Pain is long in many towns.", False), ("Introduction", True))
check("a graphical abstract does not", {r["part"] for r in _ab} == {"unknown"}, _ab)



def _sized(*rows):
    rows = [dict(_row(t, "unknown"), size=z, body=9.0) for t, z in rows]
    mark_plain_abstract(rows)
    return [r["part"] for r in rows]


_body = ("Many people live with pain in the towns of the north and south.", 9.0)
check("a block in its own size before the running text is an abstract",
      _sized(("Pain in towns", 16.0), *[(t, 10.0) for t in _long], _body)
      == ["unknown"] + ["abstract"] * 3 + ["unknown"])
check("... but not a block in the size of the running text, or one after it",
      set(_sized(*[(t, 9.0) for t in _long], *[(t, 7.0) for t in _long], _body)) == {"unknown"})

_ack = [_row("Acknowledgments", "back_matter", True, 9, "Acknowledgments"),
        _row("We thank the nurses.", "back_matter", page=9, section="Acknowledgments"),
        _row("Data, code, and materials availability: All code is on our site.", "back_matter", page=9,
             section="Acknowledgments"),
        _row("The site is open.", "back_matter", page=9, section="Acknowledgments"),
        _row("References", "references", True, 9, "References"),
        _row("Funding: a history.", "references", page=9, section="References")]
_out = split_statements(_ack)
_name = "Data, code, and materials availability"
check("a statement under another heading of the back matter gets its own section",
      [(r["section"], r["is_heading"]) for r in _out]
      == [("Acknowledgments", True), ("Acknowledgments", False), (_name, True), (_name, False),
          (_name, False), ("References", True), ("References", False)]
      and _out[3]["sentence"] == "All code is on our site.", _out)
check("names of data and code statements",
      all(common_part(t) == "back_matter" for t in (_name, "Data and Resource Availability",
                                                    "Grant information", "Footnotes and Disclosures"))
      and common_part("Materials availability") is None and common_part("Data analysis") is None)

from section_names import mend_spacing  # noqa: E402
check("a letter-spaced statement heading with broken words",
      mend_spacing("DATA AVA I L A B I L I T Y S TAT EM E N T") == "DATA AVAILABILITY STATEMENT"
      and mend_spacing("A B C TRIAL") == "A B C TRIAL")

from sentences import spell_ligatures  # noqa: E402
check("ligatures given as private characters",
      spell_ligatures("signi\ue103cant con\ue104icts, so\ue09dware, \ue103nancial")
      == "significant conflicts, software, financial"
      and spell_ligatures("12 \ue103 34") == "12 \ue103 34")

from sentences import _tidy  # noqa: E402
check("joined letters and mathematical letters are read as plain ones",
      [_tidy(x) for x in ("the \ufb01rst di\ufb00erent wards, a\ufb04icted", "\U0001d6d8\u00b2 (df)", "\U0001d45d < \U0001d7ce.05",
                          "\u210e and x\u00b2 at 5 \u00b5m")]
      == ["the first different wards, afflicted", "\u03c7\u00b2 (df)", "p < 0.05", "h and x\u00b2 at 5 \u03bcm"])
check("... and the increment sign as the Greek letter that it stands for", _tidy("\u2206T of 2") == "\u0394T of 2", _tidy("\u2206T of 2"))
check("a sharp s in place of a beta",
      [_tidy(x) for x in ("TGF-\u00df1 and IL-1\u00df", "A\u00df42/A\u00df40", "the \u00df-cells", "Amyloid-\u00df rose", "(\u00df = 0.2)")]
      == ["TGF-\u03b21 and IL-1\u03b2", "A\u03b242/A\u03b240", "the \u03b2-cells", "Amyloid-\u03b2 rose", "(\u03b2 = 0.2)"])
GERMAN = ["Hafenstra\u00dfe 7", "O. Wei\u00df", "Gro\u00df-Neudorf", "au-\u00dferdem", "GRO\u00dfE H\u00c4USER"]
check("... not in German words and names", [_tidy(x) for x in GERMAN] == GERMAN, [_tidy(x) for x in GERMAN])

# A page turned sideways given as one line, and a line-end hyphen after
# which the text goes on in a table's caption elsewhere on the page
from pdf_captions import caption_end, caption_label, is_caption  # noqa: E402
from pdf_lines import Line, split_jumps, upright  # noqa: E402


def boxes(text, x, y, size=10.0, angle=0):
    """The characters of a line as page_lines makes them, without an index."""
    out = []
    for k, ch in enumerate(text):
        a = x + 5 * k
        box = (a, y, a + 5, y + size) if angle == 0 else (-y - size, a, -y, a + 5)
        out.append((ch,) + box + (k,))
    return out


class TextPage:
    """Stands in for pdfium's text page: every character has one angle."""
    def __init__(self, angle):
        self.angle = angle


import pdf_lines  # noqa: E402
_angle = pdf_lines.char_angle
pdf_lines.char_angle = lambda textpage, k: textpage.angle
try:
    texts = lambda parts: ["".join(c[0] for c in p).strip() for p in parts]
    _side = boxes("Table 2 Studies ", 60, 500, angle=270) + boxes("Study one ", 60, 480, angle=270) \
        + boxes("Italy", 200, 480, angle=270)
    check("sideways text given as one line is cut where the next line starts",
          texts(split_jumps(TextPage(270), _side)) == ["Table 2 Studies", "Study one Italy"],
          texts(split_jumps(TextPage(270), _side)))
    _glued = boxes("searched for quali\ufffe", 60, 100) + boxes("Table 2 Studies", 60, 700)
    check("a line-end hyphen before text higher up the page ends the line",
          texts(split_jumps(TextPage(0), _glued)) == ["searched for quali\ufffe", "Table 2 Studies"])
    _next = boxes("searched for quali\ufffe", 60, 100) + boxes("tative studies", 60, 88)
    check("... but not before the next line", len(split_jumps(TextPage(0), _next)) == 1)
    for _below, _want in ((73, 2), (77, 1)):
        _far = boxes("searched for quali\ufffe", 60, 100) + boxes("Table 2 Studies", 60, _below)
        check(f"... text {100 - _below - 10} points below a line of 10 points: {_want} lines",
              len(split_jumps(TextPage(0), _far)) == _want, texts(split_jumps(TextPage(0), _far)))
finally:
    pdf_lines.char_angle = _angle
_ln = Line(boxes("Study one", 60, 480, size=8.0, angle=270))
_ln.angle = 270
check("the size of a sideways line is its height along the text", upright(_ln).size == 8.0, upright(_ln).size)


def at(text, y, size=10.0, x=60):
    return Line(boxes(text, x, y, size))


check("captions with a dash, quotes, a small letter; not a sentence",
      [bool(caption_label(at(t, 700, size), 10.0)) for t, size in (
          ("Table 1 - Characteristics of the nurses", 10.0),
          ("Table 2 \u2018Experience\u2019 items of the survey", 10.0),
          ("TABLE 1 siRNA sequences", 10.0), ("Table 1 siRNA sequences", 8.0),
          ("Table. Characteristics of the nurses", 10.0), ("Extended Data Table 2 Cases", 10.0),
          ("Table 1 siRNA sequences", 10.0), ("Table 1 shows the nurses", 8.0),
          ("TABLE 1 lists the nurses", 10.0), ("Table 1 and the text", 8.0))]
      == [True] * 6 + [False] * 4)
check("eTable and Extended Data Table are tables",
      [is_caption([at(t, 700)], 0, 10.0) for t in ("eTable 1", "Extended Data Table 2 Cases", "eFigure 2")]
      == ["table", "table", "figure"])
_desc = [at("Table 2:", 700, 9.8),
         at("Average results over fifty made-up runs for each size", 689, 10.0),
         at("The standard error is given in brackets", 678, 10.0),
         at("Size", 660, 7.0), at("100", 650, 7.0)]
check("a description under a table's caption belongs to it when the table follows",
      caption_end(_desc, 0, 10.0) == 3 and caption_end(_desc[:3], 0, 10.0) < 3,
      (caption_end(_desc, 0, 10.0), caption_end(_desc[:3], 0, 10.0)))

from pdf_tables import split_notes  # noqa: E402
from pdf_tags import cells_from_tags  # noqa: E402
_grid = [at(t, y, 9.0) for t, y in (("Town People", 700), ("North many", 688), ("South few", 676))]
_foot = [at("Many: more than half", 660, 9.0), at("Few: the others", 648, 9.0)]
_rules = [[60, 710, 260], [60, 697, 260], [60, 672, 260]]
check("lines under the rule that closes a table are its notes",
      [ln.text for ln in split_notes(_grid + _foot, _rules)[1]]
      == ["Many: more than half", "Few: the others"])
check("a rule under every row closes nothing",
      split_notes(_grid, [[60, y, 260] for y in (710, 697, 685)])[1] == [])
check("smaller last lines are notes without a rule",
      len(split_notes(_grid + [at("Few: the others", 660, 7.0)], [])[1]) == 1)
check("a last row of values is no note",
      split_notes(_grid + [at("All 12 (3.1) 14 (2.9)", 660, 7.0)], [])[1] == [])
check("lines side by side are cells, not notes",
      split_notes(_grid + [at("many people there", 660, 7.0), at("few people there", 660, 7.0, x=200)],
                  [])[1] == [])
# "North town" / "many" / a note: characters 0-14 tagged, the space not
_tagged = [Line([(ch, 60 + 5 * k, 700, 65 + 5 * k, 709, k) for k, ch in enumerate("Town of")]),
           Line([(ch, 60 + 5 * k, 688, 65 + 5 * k, 697, 7 + k) for k, ch in enumerate("North")]),
           Line([(ch, 60 + 5 * k, 670, 65 + 5 * k, 679, 12 + k)
                 for k, ch in enumerate("A note longer than the table itself")])]
_mcid = [1] * 4 + [-1] + [1] * 2 + [2] * 5 + [-1] * 35
_cell = dict(col=1, col_span=1, row_span=1, head=False, th=False)
_cells = cells_from_tags(_tagged, [[dict(_cell, row=1, mcids={1}), dict(_cell, row=2, mcids={2})]], _mcid)
check("a tagged table keeps its cells when untagged notes follow, and its spaces",
      [(c["role"], c["text"]) for c in _cells or []]
      == [("header", "Town of"), ("body", "North"), ("note", "A note longer than the table itself")], _cells)

SIDE_TABLE = [("text", 72, 800, 8, "Made-up et al. Journal (2026) 1:2 Page 5 of 9"),
              ("raw", "BT /F1 9 Tf 0 1 -1 0 80 60 Tm (Table 2 Summary of the made-up studies) Tj "
                      "0 1 -1 0 100 60 Tm (Study) Tj 0 1 -1 0 100 200 Tm (Country) Tj "
                      "0 1 -1 0 100 340 Tm (Method) Tj 0 1 -1 0 120 60 Tm (Doe 2011) Tj "
                      "0 1 -1 0 120 200 Tm (Italy) Tj 0 1 -1 0 120 340 Tm (Interviews) Tj "
                      "0 1 -1 0 140 60 Tm (Roe 2012) Tj 0 1 -1 0 140 200 Tm (Spain) Tj "
                      "0 1 -1 0 140 340 Tm (Diaries) Tj ET")]
SIDE_LIST = [("raw", f"BT /F2 9 Tf 0 1 -1 0 {x} 60 Tm ({t}) Tj ET") for x, t in
             ((100, "FUNDING"), (120, "Describe sources of funding for the review. Page 17"))]
with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "side.pdf"
    page1 = [("text", 72, 760 - 14 * i, 10, "This line gives the running text its size and its font here.")
             for i in range(8)]
    make_layout_pdf(pdf, [page1, SIDE_TABLE, SIDE_LIST])
    tables = []
    rows = extract_sentences(pdf, tables=tables)
    check("a table on a sideways page has its cells",
          tables and [c["text"] for c in tables[0]["cells"]]
          == ["Study", "Country", "Method", "Doe 2011", "Italy", "Interviews", "Roe 2012", "Spain", "Diaries"],
          tables)
    check("a word of a checklist on a sideways page is no heading",
          not any(r["is_heading"] for r in rows if r["page"] == 3), rows)

from pdf_text import table_rows  # noqa: E402
from sentences import Vocabulary  # noqa: E402
_cells = [dict(row=1, col=1, col_span=1, row_span=1, role="body", text="qual\u00adity\u200b of life",
               header="", row_label="")]
_got = table_rows([dict(kind="table", label="Table 1", caption="Table 1 Out\u00adcomes", page=1,
                        cells=_cells)], Vocabulary([""]))
check("soft hyphens and zero-width spaces are left out of cells and captions",
      _got[0]["cells"][0]["text"] == "quality of life" and _got[0]["caption"] == "Table 1 Outcomes", _got)

from pdf_layout import text_after  # noqa: E402
from pdf_tables import small_block  # noqa: E402
_rows = [at("Town", 700, 8.0), at("People", 700, 8.0, x=300), at("North", 688, 8.0),
         at("many", 688, 8.0, x=300)]
_text = at("The people of both towns were asked what they thought of it.", 600)


def _block(lines, top=float("inf")):
    return small_block(lines, top, set(), 10.0, lambda text: False, lambda text: False)


check("lines in small letters over the running text are a table's",
      _block(_rows + [_text]) == [0, 1, 2, 3], _block(_rows + [_text]))
check("... wherever the file gives them, and only below the height asked for",
      _block([_text] + _rows) == [1, 2, 3, 4] and _block(_rows, 695) == [])
check("lines in the size of the running text are not",
      _block([at(ln.text, ln.bottom, x=ln.left) for ln in _rows] + [_text]) == [])
check("a reference list in small letters is not",
      _block([at(f"{k}. Smith J, et al. A made-up title. 2019;{k}:1-9", 700 - 12 * k, 8.0)
              for k in range(1, 6)]) == [])
_table = {"low": 500.0, "reach": 290.0}
check("running text below a table or in the next column: it does not go on over the page",
      [text_after(_table, [at("The people of both towns were asked again.", y, x=x)], 10.0, lambda text: False)
       for y, x in ((400, 60), (700, 300), (700, 60))] == [True, True, False])
check("... nor when a heading follows it",
      text_after(_table, [at("References", 400, 8.0)], 10.0, lambda text: text == "References"))

# How headings are set tells sections, wrapped headings and headings that no text rule knows
BODY = ["People in the town were asked how they used the made-up library,",
        "and most of them said that they went there with their children."]


def page(*blocks, y=760):
    """A page: (text, size) lines or (heading, size, "bold"), 14 points apart."""
    out = []
    for block in blocks:
        for text in block[0] if isinstance(block[0], list) else [block[0]]:
            out.append(("text", 72, y, block[1], text) + tuple(block[2:]))
            y -= 14
    return out


def read(*pages):
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "p.pdf", list(pages))
        return extract_sentences(Path(tmp) / "p.pdf")


def parts(rows):
    return {r["sentence"]: r["part"] for r in rows if r["is_heading"]}


_text = (BODY * 3, 10)
_rows = read(page(("A made-up title", 16), _text, ("Introduction", 12, "bold"), _text),
             page(("Reading rooms of the past", 12, "bold"), _text,
                  ("The keepers of the old reading rooms and what they thought of the visitors who", 12, "bold"),
                  ("Came", 12, "bold"), _text, ("Discussion", 12, "bold"), _text))
_parts = parts(_rows)
check("a section in the look of the Introduction heading ends the introduction",
      _parts.get("Reading rooms of the past") == "other", _parts)
_rows = read(page(("A made-up title", 16), _text, ("1. Introduction", 12, "bold"), _text),
             page(("2. Methods", 12, "bold"), _text, ("6. Results", 12, "bold"), _text,
                  ("IV. Discussion", 12, "bold"), _text))
_parts = parts(_rows)
check("a part name after a number out of count or a Roman number starts the part",
      _parts.get("6. Results") == "results" and _parts.get("IV. Discussion") == "discussion", _parts)

_abstract = (["The people of a made-up town were asked about its library in two rounds.",
              "Most of them went there once a week, and many of them with their children.",
              "They asked for longer hours. We think that the town should keep its library",
              "open in the evening, and that it should ask the people again after a year."] * 2, 8)
_rows = read(page(("A made-up title", 16), ("Doe J, Roe R", 10), _text, _abstract, _text),
             page(("Methods", 12, "bold"), _text, ("Results", 12, "bold"), _text))
_found = {r["part"] for r in _rows if "asked about its library" in r["sentence"]}
check("an abstract without a heading is found by its letter size, wherever the page has it",
      _found == {"abstract"}, _rows)
_rows = read(page(("A made-up title", 16), ("Doe J, Roe R", 10), _text, ("Most of the people who were asked said that they", 10), _abstract,
                  ("came to read the news, and not for the books.", 10), _text),
             page(("Methods", 12, "bold"), _text, ("Results", 12, "bold"), _text))
check("... and the running text around it is joined",
      [r["sentence"] for r in _rows if "Most of the people" in r["sentence"] or "the news" in r["sentence"]]
      == ["Most of the people who were asked said that they came to read the news, and not for the books."], _rows)

_rows = read(page(("Introduction", 12, "bold"), _text,
                  (["Supported by the Made-up Library Fund.", "Disclosures: None declared."], 7), _text),
             page(("Methods", 12, "bold"), _text))
_found = [r["part"] for r in _rows if "Library Fund" in r["sentence"]]
check("a note in small print at the foot of the first page is back matter", _found == ["back_matter"], _rows)
check("... and the text after it goes on in its part",
      [r["part"] for r in _rows if r["page"] == 1][-1] == "introduction", _rows)

_refs = [f"{k}. Doe J, Roe R. A made-up title about towns. Made-up J. 2019;{k}:1-9." for k in range(1, 9)]
_rows = read(page(("Methods", 12, "bold"), _text), page(("References", 12, "bold"), (_refs, 10)),
             page(("Figure 1", 10, "bold"), (["The town in spring. (A) The library. (B) The school.",
                                              "People of the town stand at the door of the library."], 10)))
check("the legend on a page after the reference list is no reference",
      {r["part"] for r in _rows if r["page"] == 3} == {"tables_figures"}, _rows)

from section_names import common_part  # noqa: E402
check("statement names with a stop are names; a label of the abstract is not",
      [common_part(t) for t in ("Funding:", "Supplementary Information", "Results:")]
      == ["back_matter", "back_matter", None])

with tempfile.TemporaryDirectory() as tmp:
    _line = [("text", 72, 746, 10, "People came."),
             ("raw", "BT /F2 10 Tf 72 732 Td (2.1. Data analysis.) Tj /F1 10 Tf ( We counted the people who) Tj ET")]
    make_layout_pdf(Path(tmp) / "run.pdf", [page(("1. Introduction", 12, "bold"), _text),
                                            page(("2. Methods", 12, "bold")) + _line + page(_text, y=690)])
    _heads = [r["sentence"] for r in extract_sentences(Path(tmp) / "run.pdf") if r["is_heading"]]
check("a numbered heading at the start of a line is split from its text", "2.1. Data analysis." in _heads, _heads)

from pdf_captions import title_end  # noqa: E402
from pdf_tables import ruled_tables  # noqa: E402
_legend = [at("Figure 1 The town and its library in spring", 700, 8.0)] + [
    at("the people who went to the library on that day and", 700 - 10 * k, 8.0) for k in range(1, 20)]
check("a figure's legend in small letters may have more lines than a table's title",
      title_end(_legend, 0, 10.0) == 20, title_end(_legend, 0, 10.0))
_next = _legend[:5] + [at("and those who went to the school on the day after it", 750, 8.0, x=320)]
check("... and goes on at the top of the next column", title_end(_next, 0, 10.0) == 6, title_end(_next, 0, 10.0))


def _between_rules(sizes):
    lines = [ln for k, size in enumerate(sizes)
             for ln in (at("North" if k else "Town", 680 - 14 * k, size), at("12" if k else "People", 680 - 14 * k, size, x=300))]
    rules_ = [(60, 700, 500, 700.5), (60, 676, 500, 676.5), (60, 690 - 14 * len(sizes), 500, 690.5 - 14 * len(sizes))]
    return ruled_tables(None, lines, 10.0, set(), lambda text: False, page_rules=rules_)


check("rules around lines of one size are a table without a caption", len(_between_rules([8.0] * 6)) == 1)
check("rules around small print and running text are not", _between_rules([8.0, 8.0, 10.0, 10.0, 8.0, 8.0]) == [])

from sentences import repeated_test  # noqa: E402
# running heads with the page number on the left, then on the right
_split = [[f"{n} Journal of Small Homes" if n % 2 else f"Journal of Small Homes {n}", "Text.", "More text."]
          for n in range(1, 8)]
check("a running head is one, with the page number on either side",
      all(repeated_test(repeated_lines(_split))(p[0]) for p in _split))
check("rows of numbers are not", repeated_lines([[f"{n} > 0.{n} {n + 1} {n}", "a"] for n in range(8)])
      == {"# > #.# # #", "a"}, repeated_lines([[f"{n} > 0.{n} {n + 1} {n}", "a"] for n in range(8)]))

# December 2026: footers with the words in another order on even pages, and
# more footers than the last three lines of a page

def turned(left, right):
    """Which of nine pages have a running footer: the words of left and right,
    turned round on odd pages; the first page and the last two have none."""
    split = [[f"Text {'abcdefghi'[n]}{k}." for k in range(4)] + ([f"{n} | {left} | {right}" if n % 2 else f"{right} | {left} | {n}"] if 0 < n < 7 else [])
             for n in range(9)]
    found = repeated_test(repeated_lines(split))
    return [n for n, lines in enumerate(split) if found(lines[-1])]


_got = turned("Doe et al.", "Journal of Small Homes")
check("a footer with its words in another order on even pages is one", _got == [1, 2, 3, 4, 5, 6], _got)
_split = [["The halls are open.", f"{'abcdefg'[n]} text", *(["1 2 3 4"] if n < 4 else ["5 6 7 8 9"])] for n in range(7)]
_got = repeated_lines(_split)
check("... rows of four and of five numbers are not the same line", _got == {"the halls are open.", "# # # #", "# # # # #"}, _got)
_got = repeated_lines([[f"{'abcdefg'[n]} text", *(["1 2 3 4"] if n < 2 else ["5 6 7 8 9"] if n < 4 else [])] for n in range(7)])
check("... and do not add up to a footer", _got == set(), _got)
_got = turned("Doe", "Homes")
check("... not a line of few words", _got == [], _got)


def feet(row_height, last="All 12 14", n_pages=6):
    """The footers of pages with text, a last row of a table (row_height:
    how high it stands on page n) and five footers, the last three in EDGE_LINES."""
    split = [[f"The town of {'abcdefgh'[n]} is old.", f"Halls {'abcdefgh'[n]} are open.", f"Rooms {'abcdefgh'[n]} too.",
              last, "The homes of the north", "Home studies", "Doe et al.", str(n + 1), "Printed by hand"] for n in range(n_pages)]
    return repeated_lines(split, [[700, 688, 676, row_height(n), 50, 40, 30, 20, 10] for n in range(n_pages)])


_five = {"the homes of the north", "home studies", "doe et al.", "#", "printed by hand"}
_got = feet(lambda n: 600 - 40 * n)
check("five footers under each other are found, the rows of tables over them are not", _got == _five, _got)
_got = feet(lambda n: 64)
check("... a line at the same height on all pages is one of them", _got == _five | {"all # #"}, _got)
_got = feet(lambda n: 64, last="Table 2 (continued)")
check("... but no label of a table", _got == _five, _got)
_feet = ["The homes of the north", "Home studies", "Doe et al.", "Printed by hand", "All rights kept"]
_got = [r["sentence"] for r in read(*(
    page(*((f"The {what} of town {letter} is open to all who live there.", 10) for what in ("hall", "school", "garden", "library")))
    + page(*((text, 8) for text in _feet), y=100) for letter in "ABCDEF")) if any(text in r["sentence"] for text in _feet)]
check("... in a file too", _got == [], _got)

# A running header that the file has in the middle of the text, by its place on the page
from sentences import running_by_place  # noqa: E402


def places(head="Doe et al. Care homes {}", height=lambda n: 780, pages=6, body="line {} of page {}", first=None):
    """The lines of each page found to be headers: eight lines of text, and the header as the fifth in the file."""
    made = []
    for n in range(pages):
        lines = [(body.format("abcdefgh"[k], "abcdefgh"[n]), 710 - 14 * k, 700 - 14 * k) for k in range(8)]
        made.append(lines[:4] + [(head.format(n), height(n) + 10, height(n))] + lines[4:])
    return running_by_place(made if first is None else [first] + made[1:])


check("a header in the middle of the file is found by its place", places() == [{4}] * 6, places())
check("... also a footer", places(height=lambda n: 20) == [{4}] * 6)
check("... not one page's own line at that place", places(first=[("A title", 790, 780)] + [("text", 300, 290)] * 8)
      == [set()] + [{4}] * 5)
check("... when it stands on half of the pages", places(height=lambda n: 780 if n % 2 else 740 - 9 * n, pages=8)[1::2] == [{4}] * 4)
check("... not on fewer", places(height=lambda n: 780 - 20 * n) == [set()] * 6)
check("... the height may differ by two points", [places(height=lambda n: 780 + d * (n == 5))[5] for d in (1.5, 4)] == [{4}, set()])
check("... not among the lines within the text", places(height=lambda n: 640) == [set()] * 6)
check("... no page number, label of a table, or paper of two pages",
      places(head="{}") == places(head="Table {} (continued)") == [set()] * 6 and places(pages=2) == [set()] * 2)
check("... no lines, and turned ones, do not stop it", running_by_place([[], [None, (" ", 9, 1)], []]) == [set()] * 3)


def with_header(header, size, note=None):
    """The sentences of a paper whose pages have a header after the fourth line of the text, and a small note over the text."""
    pages = []
    for letter in "ABCDEF":
        text = [("text", 72, 700 - 14 * k, 10, f"The {what} of town {letter} is open to all who live there.")
                for k, what in enumerate(("hall", "school", "garden", "library", "market", "bridge", "river", "forest"))]
        pages.append(text[:4] + [("text", 72, 780, size, header)] + text[4:] + [("text", 72, 740, 7, f"{note} {letter}.")] * bool(note))
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "p.pdf", pages)
        return [r["sentence"] for r in extract_sentences(Path(tmp) / "p.pdf")]


_got = with_header("Doe et al. The homes of the north and south", 10)
check("... nor stands in the text of a file", len(_got) == 48 and not any("Doe" in s for s in _got), _got)
_got = with_header("Doe et al. The homes of the north and south", 10, "Published under the terms of a Creative Commons licence, part")
check("a small licence under such a header is dropped too", len(_got) == 48 and not any("terms" in s for s in _got), _got)
_got = with_header("Doe et al. The homes of the north and south", 10, "The corresponding words are in the list of town")
check("... a small line that only could be a note is not", sum("corresponding" in s for s in _got) == 6, _got)
from pdf_sections import page_lines  # noqa: E402
_page = ["The town is old.", "Rooms too.", "The homes of the north", "Home studies", "Doe et al.", "4", "Printed by hand"]
_got = page_lines(["\n".join(_page)], repeated=_five)
check("all footers under the text are dropped", _got == [["The town is old.", "Rooms too."]], _got)
_got = page_lines(["\n".join(["Halls.", "Rooms.", "Homes.", "Home studies"] + _page)], repeated=_five)
check("... a line like one within the text is not", _got == [["Halls.", "Rooms.", "Homes.", "Home studies", "The town is old.", "Rooms too."]], _got)
_got = page_lines(["\n".join(["The town is old.", "Rooms too.", "Halls."] + ["Home studies", "Doe et al."] * 3)], repeated=_five)
check("... nor lines that come again and again",
      _got == [["The town is old.", "Rooms too.", "Halls.", "Home studies", "Doe et al.", "Home studies"]], _got)

_got = [page_lines(["\n".join(["Halls.", "The value of I", "2", "was low here."])], repeated={"#"}, styles=[[{}, {}, dict(raised_number=n), {}]])[0]
        for n in (True, False)]
check("a raised number near the edge of a page is no page number, also when the pages have some",
      _got == [[["Halls.", "The value of I", "2", "was low here."]], [["Halls.", "The value of I", "was low here."]]], _got)
_got = page_lines(["\n".join(["The homes of the north", "2", "The town is old.", "Rooms too."])], repeated=_five | {"#"},
                  styles=[[{}, dict(raised_number=True), {}, {}]])[0]
check("... but one after a header that is dropped goes with it", _got == [["The town is old.", "Rooms too."]], _got)

from pdf_front import INTERESTS_NOTE, KEYWORDS_LINE  # noqa: E402
from sentences import repeated_lines  # noqa: E402
from pdf_tables import is_statement  # noqa: E402
check("a box with a statement is no table", [is_statement(t) for t in (
    "Conflict of Interest: The author has none.", "Conflict of Interest:", "Town: Alpha")] == [True, False, False])
check("one or more of the authors: a statement of interests", bool(INTERESTS_NOTE.match(
    "One or more of the authors has declared the following potential conflict of interest: A.B. sells beds."))
    and not INTERESTS_NOTE.match("One or more of the authors has visited the homes."))
check("the keywords line", KEYWORDS_LINE.match("Keywords: care | homes").group(2) == "care | homes"
      and not KEYWORDS_LINE.match("Keywords were chosen by us"))


# line numbers in the margin of a manuscript (preprints)
def numbered_pages(numbers, pages=3):
    """Pages of a manuscript with "Methods", "Results" and text; numbers(n):
    the number in the margin of the n-th line of the paper, or None."""
    heads = {0: "Introduction", 30: "Methods", 60: "Results"}
    out, n = [], 0
    for _ in range(pages):
        page_ = []
        for k in range(30):
            text = heads.get(n, BODY[n % 2])
            page_.append(("text", 72, 760 - 14 * k, 10, text) + (("bold",) if n in heads else ()))
            if numbers(n):
                # right-aligned, as word processors set them
                page_.append(("text", 60 - 5.56 * len(numbers(n)), 760 - 14 * k, 10, numbers(n)))
            n += 1
        out.append(page_)
    return out


_plain_rows = read(*numbered_pages(lambda n: None))
for _name, _numbers in (("every line", lambda n: str(n + 1)),
                        ("every line, from 1 on each page", lambda n: str(n % 30 + 1)),
                        ("every fifth line", lambda n: str(n + 1) if n % 5 == 4 else None)):
    _rows = read(*numbered_pages(_numbers))
    check(f"line numbers in the margin are left out ({_name})",
          [(r["part"], r["is_heading"], r["sentence"]) for r in _rows]
          == [(r["part"], r["is_heading"], r["sentence"]) for r in _plain_rows], _rows[:6])
_one = numbered_pages(lambda n: None, pages=4)
_one[3] = [("text", 72, 760 - 14 * k, 10, f"{k + 1} The people of town {k + 1} were asked.") for k in range(20)]
_rows = read(*_one)
check("a numbered list on one page keeps its numbers",
      "3 The people of town 3 were asked." in " ".join(r["sentence"] for r in _rows), _rows[-3:])

# a heading over two lines whose look no part name shows, and ones that end in other ways
def headings_of(*lines, first=("1. Introduction", 12, "bold")):
    """Headings on page 2 of a made-up paper: its text, then lines, then text."""
    return [r["sentence"] for r in read(page(("A made-up title", 16), first, _text),
                                        page(_text, *lines, _text)) if r["is_heading"] and r["page"] == 2]


_sub = ("Reading at Home and Reading in the Library of the Town", 10.5, "bold")
check("a subheading over two lines is one heading: the next word would not have fitted",
      headings_of(_sub, ("Hall", 10.5, "bold"), first=("INTRODUCTION", 14, "bold"))
      == ["Reading at Home and Reading in the Library of the Town Hall"],
      headings_of(_sub, ("Hall", 10.5, "bold"), first=("INTRODUCTION", 14, "bold")))
_short = ("Reading at Home", 10.5, "bold")
check("... two headings, when it would have fitted",
      headings_of(_short, ("Library Hall", 10.5, "bold"), first=("INTRODUCTION", 14, "bold"))
      == ["Reading at Home", "Library Hall"],
      headings_of(_short, ("Library Hall", 10.5, "bold"), first=("INTRODUCTION", 14, "bold")))
check("a question on a line of its own is a heading",
      headings_of(("Why do people read at home?", 10, "bold")) == ["Why do people read at home?"],
      headings_of(("Why do people read at home?", 10, "bold")))
check("... not in the letters of the text",
      headings_of(("Why do people read at home?", 10)) == [], headings_of(("Why do people read at home?", 10)))

with tempfile.TemporaryDirectory() as tmp:
    _heading = ("text", 72, 746, 10, "2.1. How the People of the Town and Their Children Spoke of", "bold")
    make_layout_pdf(Path(tmp) / "wrap.pdf", [
        page(("1. Introduction", 12, "bold"), _text),
        page(("2. Methods", 12, "bold")) + [_heading, run_in(72, 732, "Reading.", " We asked them twice and wrote it down.")]
        + page(_text, y=718)])
    _rows = extract_sentences(Path(tmp) / "wrap.pdf")
check("a heading whose last line starts a paragraph is one heading",
      [r["sentence"] for r in _rows if r["is_heading"]][-1]
      == "2.1. How the People of the Town and Their Children Spoke of Reading.",
      [r["sentence"] for r in _rows if r["is_heading"]])
_mid = [("text", 270, 760, 12, "II. FRAMEWORK", "bold"), ("text", 262, 744, 12, "A. Reading rooms", "bold")]
_rows = read(page(("INTRODUCTION", 12, "bold"), _text),
             _mid + page(_text, ("RESULTS", 12, "bold"), _text, y=728))
check("a section heading and the lettered heading under it, both in the middle, are two",
      [r["sentence"] for r in _rows if r["is_heading"]]
      == ["INTRODUCTION", "II. FRAMEWORK", "A. Reading rooms", "RESULTS"],
      [r["sentence"] for r in _rows if r["is_heading"]])
_mid[1] = ("text", 262, 744, 12, "Reading rooms", "bold")
_rows = read(page(("INTRODUCTION", 12, "bold"), _text),
             _mid + page(_text, ("RESULTS", 12, "bold"), _text, y=728))
check("... and so are one in capitals and one that is not",
      [r["sentence"] for r in _rows if r["is_heading"]]
      == ["INTRODUCTION", "II. FRAMEWORK", "Reading rooms", "RESULTS"],
      [r["sentence"] for r in _rows if r["is_heading"]])

_mid = [("text", 262, 760, 12, "The framework of the study", "bold"), ("text", 262, 744, 12, "A. Reading rooms", "bold")]
_rows = read(page(("Introduction", 12, "bold"), _text),
             _mid + page(_text, ("Results", 12, "bold"), _text, y=728))
check("... and so is a lettered heading under one in small letters",
      [r["sentence"] for r in _rows if r["is_heading"]]
      == ["Introduction", "The framework of the study", "A. Reading rooms", "Results"],
      [r["sentence"] for r in _rows if r["is_heading"]])
_mid = [("text", 250, 760, 10.5, "Reading in the Library", "bold"), ("text", 268, 746, 10.5, "Rooms of the Town", "bold")]
_rows = read(page(("INTRODUCTION", 14, "bold"), _text), _mid + page(_text, y=732))
check("short lines in the middle, in a look no heading showed, are not joined: no column edge",
      [r["sentence"] for r in _rows if r["is_heading"]]
      == ["INTRODUCTION", "Reading in the Library", "Rooms of the Town"],
      [r["sentence"] for r in _rows if r["is_heading"]])

with tempfile.TemporaryDirectory() as tmp:
    _dash = [run_in(72, y, head + "\\320", rest) for y, head, rest in (
        (600, "Acknowledgments", "We thank the people of the made-up town."),
        (572, "Author contributions", "L. M. wrote the paper and R. S. read it."))]
    make_layout_pdf(Path(tmp) / "dash.pdf", [page(("Introduction", 12, "bold"), _text),
                                             page(("Discussion", 12, "bold"), _text) + _dash])
    _rows = extract_sentences(Path(tmp) / "dash.pdf")
check("a dash ends a heading at the start of a line, before the stop of an initial",
      [(r["part"], r["sentence"]) for r in _rows if r["is_heading"]][-2:]
      == [("back_matter", "Acknowledgments\u2014"), ("back_matter", "Author contributions\u2014")],
      [(r["part"], r["sentence"]) for r in _rows if r["is_heading"]])

LONG_HEAD = "Reading of the letters that children sent home from the camps:"      # 62 characters, 11 words


def long_run_in(*others, start="Methods", head=LONG_HEAD, before=BODY):
    """The headings of a page with run-in headings: others, then a long one."""
    y, lines = 732, []
    for h in others + (head,):
        lines += [run_in(72, y, h, " The people read them to us.")] + [("text", 72, y - 14 * k, 10, t) for k, t in enumerate(before, 1)]
        y -= 14 * (len(before) + 1)
    rows = read(page(("Introduction", 12, "bold"), _text), page((start, 12, "bold"), (BODY[1], 10)) + lines)
    return [r["sentence"] for r in rows if r["is_heading"]][2:]


TWO = ("Reading rooms:", "Days and hours:")
check("a long heading at the start of a paragraph is a heading, set as two others of the paper",
      long_run_in(*TWO) == [*TWO, LONG_HEAD], long_run_in(*TWO))
check("... not with one other, or in the back matter",
      [long_run_in(TWO[0]), long_run_in("Funding:", "Data availability:", start="Acknowledgements")]
      == [[TWO[0]], ["Funding:", "Data availability:"]],
      [long_run_in(TWO[0]), long_run_in("Funding:", "Data availability:", start="Acknowledgements")])
check("... or where the line before did not end its sentence",
      long_run_in(*TWO, before=BODY[:1]) == [TWO[0]], long_run_in(*TWO, before=BODY[:1]))


def small_heads(*heads):
    """Which of these bold lines over a text are headings, in a paper
    whose part headings look the same."""
    blocks = [b for h in heads for b in ((h, 10.5, "bold"), (BODY, 10))]
    rows = read(page(("Introduction", 10.5, "bold"), _text), page(("Results", 10.5, "bold"), (BODY, 10), *blocks))
    return [r["sentence"] for r in rows if r["is_heading"]][2:]


check("a heading may start with a name such as mTOR",
      small_heads("mTOR use in the two towns", "dsDNA of the old letters") == ["mTOR use in the two towns", "dsDNA of the old letters"],
      small_heads("mTOR use in the two towns", "dsDNA of the old letters"))
check("... or a name with four small letters", small_heads("circRNA of the old letters") == ["circRNA of the old letters"],
      small_heads("circRNA of the old letters"))
check("... not with a formula, a unit or a small word",
      small_heads("yE x dE + uOAR", "mL/mg of water in the town", "of the people in the town") == [],
      small_heads("yE x dE + uOAR", "mL/mg of water in the town", "of the people in the town"))
_abstract = [run_in(72, 732, "Methods:", " We asked the people of the town."), ("text", 72, 718, 10, "They read at home."),
             run_in(72, 704, "Results:", " Most of them read at home.")]
_title = page(("Reading in a made-up town", 16), ("A. Reader and B. Writer", 10))
_rows = read(_title, page(("Abstract:", 12, "bold")) + _abstract, page(("Introduction", 12, "bold"), _text),
             page(("Methods", 12, "bold"), _text))
check("an abstract after a title page, with a colon in its heading",
      [r["part"] for r in _rows if r["page"] == 2] == ["abstract"] * sum(r["page"] == 2 for r in _rows)
      and parts(_rows)["Introduction"] == "introduction", [(r["page"], r["part"], r["sentence"][:30]) for r in _rows])
_rows = read(page(("Introduction", 12, "bold"), _text), page(("Abstract:", 12, "bold"), _text, ("Methods", 12, "bold"), _text))
check("... not inside the paper", "Abstract:" in parts(_rows) and not any(r["part"] == "abstract" for r in _rows),
      [(r["page"], r["part"], r["sentence"][:30]) for r in _rows])



def font_of(pieces):
    """line_font of a line made of (text, font name, letter height) pieces."""
    names, chars = [], []
    for text, font, size in pieces:
        for ch in text:
            chars.append((ch, 5.0 * len(chars), 0.0, 5.0 * len(chars) + 5, size, len(chars)))
            names.append(font)
    kept, pdf_lines.char_font = pdf_lines.char_font, lambda textpage, k: names[k]
    try:
        return pdf_lines.line_font(None, pdf_lines.Line(chars))
    finally:
        pdf_lines.char_font = kept


check("a line's font: a Greek or lowered last letter in another font does not count",
      [font_of([("Expression of TGF-", "Bold", 10), ("\u03b2", "Symbol", 10)]),
       font_of([("Uptake of TcO", "Bold", 10), ("x", "Small", 6)]),
       font_of([("Uptake of ", "Bold", 10), ("water", "Italic", 10)])] == ["Bold", "Bold", None])
check("... nor does the mark of a font's subset",
      font_of([("Data ", "ABCDEF+Lato-Bold", 10), ("library", "Lato-Bold", 10)]) == "Lato-Bold")


def size_of(*letters, font="Bold"):
    """line_size of a line made of (letter, height pdfium gives, height of its ink, size it is set in)."""
    chars = [(ch, 5.0 * k, 0.0, 5.0 * k + 5, height, k) for k, (ch, height, _, _) in enumerate(letters)]
    line = pdf_lines.Line(chars)
    line.font = font

    class Page:
        @staticmethod
        def get_charbox(k):
            return 5.0 * k, 0.0, 5.0 * k + 5, letters[k][2]

    kept, pdf_lines.char_size = pdf_lines.char_size, lambda textpage, k: letters[k][3]
    try:
        return pdf_lines.line_size(Page, line)
    finally:
        pdf_lines.char_size = kept


# "Discussion": the font is 12 high, and for i, s, c and o the height of the ink is given
_ink = {ch: (ch, 7.4, 7.4, 10) for ch in "isco"}
_word = [_ink.get(ch, (ch, 12.0, 7.0, 10)) for ch in "Discussion"]
check("the size of a line does not hang on letters whose height is that of their ink", size_of(*_word) == 12.0, size_of(*_word))
_other = [("D", 12.0, 7.0, 16)] + _word[1:]
check("... not where the larger letters are set larger", size_of(*_other) == 7.4, size_of(*_other))
_other = [("D", 14.0, 7.0, 10)] + _word[1:]
check("... nor where they have several heights", size_of(*_other) == 7.4, size_of(*_other))
_other = [_ink["s"]] * 4 + [("D", 12.0, 7.0, 10)]
check("... nor for one letter alone", size_of(*_other) == 7.4, size_of(*_other))
_other = [(ch, height, 5.0, size) for ch, height, _, size in _word]
check("... nor where no height is that of the ink", size_of(*_other) == 7.4, size_of(*_other))
check("... nor in a line of several fonts", size_of(*_word, font=None) == 7.4, size_of(*_word, font=None))
import pypdfium2 as pdfium  # noqa: E402
with tempfile.TemporaryDirectory() as _tmp:
    make_pdf(Path(_tmp) / "a.pdf", [["Discussion"]], font_size=12)
    with pdfium.PdfDocument(Path(_tmp) / "a.pdf") as _pdf:
        _page = _pdf[0].get_textpage()
        _chars = [(ch, *_page.get_charbox(k, loose=ch not in "isco"), k) for k, ch in enumerate("Discussion")]
        _high = round(_chars[0][4] - _chars[0][2], 1)
        _got = [(ln.text, ln.size) for ln in pdf_lines.run_in_lines(_page, _chars, None)]
        check("... a line of a page gets this size", _got == [("Discussion", _high)], (_got, _high))
        check("char_size: the size that the letters are set in", round(pdf_lines.char_size(_page, 0), 2) == 12.0, pdf_lines.char_size(_page, 0))

# "OPEN ACCESS" over the column beside the text of page 1
_side = ["OPEN ACCESS", "Edited by Jane Doe, University of Alpha"]
_rows = read(page(("A made-up title", 16), ("Introduction", 12, "bold"), _text, (_side[0], 8, "bold"), (_side[1], 8)),
             page((["The town has had a library since the flood of the year before."] + BODY * 3, 10),
                  ("Methods", 12, "bold"), _text))
_found = {r["sentence"][:12]: r["part"] for r in _rows}
check("the column beside the text of page 1 is back matter, and the introduction goes on after it",
      (_found.get("Edited by Ja"), _found.get("The town has")) == ("back_matter", "introduction"), _found)
_rows = read(page(("A made-up title", 16), ("Introduction", 12, "bold"), _text, (_side[0], 8, "bold"),
                  (["This article may be used by anyone who names its authors and the town, under", "and gives a link to the page where it was found"], 8)),
             page((["The town has had a library since the flood of the year before."] + BODY * 3, 10),
                  ("Methods", 12, "bold"), _text))
_found = {r["sentence"]: r["part"] for r in _rows}
check("... with no full stop at the end of the column either",
      (_found.get("This article may be used by anyone who names its authors and the town, "
                   "under and gives a link to the page where it was found"),
       _found.get("The town has had a library since the flood of the year before."))
      == ("back_matter", "introduction"), _found)
_side = [("text", 72, 660, 8, "OPEN ACCESS", "bold"),
         ("raw", "BT 1 0 0 1 72 646 Tm /F2 8 Tf (Citation.) Tj /F1 8 Tf ( Jane Doe, How a town reads, volume two.) Tj ET")]
_rows = read(page(("A made-up title", 16), ("Introduction", 12, "bold"), _text)[:6] + _side,
             page(_text, ("Methods", 12, "bold"), _text))
_found = {r["sentence"][:12]: r["part"] for r in _rows}
check("... and a heading at the start of a line of the column does not end it",
      _found.get("Jane Doe, Ho") == "back_matter", _found)
_side = ["OPEN ACCESS"]
_rows = read(page(("A made-up title", 16), ("Abstract", 12, "bold"), _text, (_side[0], 8, "bold"),
                  (["We think that the town should keep its library."], 10)),
             page(("Introduction", 12, "bold"), _text, ("Methods", 12, "bold"), _text))
_found = {r["sentence"][:12]: r["part"] for r in _rows}
check("... and an abstract goes on under it", _found.get("We think tha") == "abstract", _found)

with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "keys.pdf", [
        page(("A made-up title", 16), ("Abstract", 12, "bold"), _text)
        + [run_in(72, 640, "Keywords:", " Library; town; reading at home.")]
        + page(("OPEN ACCESS", 8, "bold"), (["The journal is kept by the people of the town."], 8), y=620),
        page(("Introduction", 12, "bold"), _text, ("Methods", 12, "bold"), _text)])
    _rows = extract_sentences(Path(tmp) / "keys.pdf")
_found = {r["sentence"][:12]: r["part"] for r in _rows}
check("... but after the keywords it is back matter", _found.get("The journal ") == "back_matter", _found)

# Names of the parts that are the whole heading, and how headings are set (December 2026)
check("further names of the parts, when they are the whole heading",
      [common_part(_name) for _name in (
          "Subjects and methods", "Experimental procedures", "Experimental", "Research design and methods",
          "Results and analysis", "General discussion", "Conclusions and future work", "Study limitations",
          "Glossary", "Background and aims")]
      == ["methods"] * 4 + ["results"] + ["discussion"] * 3 + ["back_matter", "introduction"],
      [common_part(_name) for _name in ("Experimental procedures", "General discussion", "Glossary")])
check("notes at the end and funding under other names are back matter",
      [common_part(_name) for _name in ("Endnotes", "End notes 1", "Funding support", "Funding support and author disclosures")]
      == ["back_matter"] * 4)
check("... not a program or the text of a paper",
      [common_part(_name) for _name in ("EndNote", "Funding support for halls")] == [None] * 2)
check("... not as the start of another heading",
      [common_part(_name) for _name in ("Experimental groups of mice", "Glossary terms used by nurses",
                                        "Study limitations of earlier work")] == [None] * 3)
from pdf_front import mark_unheaded_introduction  # noqa: E402
from pdf_headings import drop_colons  # noqa: E402
from pdf_sections import drop_heading_mark  # noqa: E402
_bold = {"styled": True}
check("a square before a part heading is dropped, before an item of a list it stays",
      [drop_heading_mark(_line, _bold) for _line in ("\u25a0 INTRODUCTION", "\u25a0 Longer hours")]
      == ["INTRODUCTION", "\u25a0 Longer hours"])
_rows = read(page(("A made-up title", 16), ("Introduction:", 12, "bold"), _text),
             page(("Materials and Methods:", 12, "bold"), _text, ("Results:", 12, "bold"), _text),
             page(("Discussion:", 12, "bold"), _text))
check("part headings set with a colon, on lines of their own, start their parts",
      {k: v for k, v in parts(_rows).items() if k != "A made-up title"}
      == {"Introduction": "introduction", "Materials and Methods": "methods",
                       "Results": "results", "Discussion": "discussion"}, parts(_rows))
_flat = [(1, "Background:"), (1, "Methods:"), (1, "Results:"), (1, "Conclusion:")]
check("... the labels of a structured abstract, on one page, keep theirs",
      drop_colons(_flat, [_bold] * 4) == _flat)
_long = "Do we ask who is in it or out of it by the end"
check("a heading of many words, alone on a line that it does not fill, is a heading",
      headings_of((_long, 10, "bold")) == [_long], headings_of((_long, 10, "bold")))
check("... not in the letters of the text", headings_of((_long, 10)) == [], headings_of((_long, 10)))
_rows = read(page(("A made-up title", 16), ("INTRODUCTION", 14, "bold"), _text),
             page(("METHODS", 14, "bold"), _text, ("Rooms and halls", 11, "bold"), _text,
                  ("Visits by day", 11, "bold"), _text, ("Books read there", 11, "bold"), _text),
             page(("RESULTS", 14, "bold"), _text, ("RELATED TOWNS", 14, "bold"), _text,
                  ("DISCUSSION", 14, "bold"), _text))
_parts = parts(_rows)
check("a heading with another name in the look of the part headings is a part of its own",
      (_parts.get("RELATED TOWNS"), _parts.get("Visits by day")) == ("other", "methods"), _parts)
_key = ("text", 72, 760, 14, "WHAT THE TOWN SAID OF THE HALLS", "bold")
_rows = read([_key] + page(("INTRODUCTION", 14, "bold"), _text, y=744),
             page(("METHODS", 14, "bold"), _text))
check("a part name under a heading that fills its line, in the same look, is a heading of its own",
      "INTRODUCTION" in parts(_rows) and parts(_rows)["INTRODUCTION"] == "introduction", parts(_rows))


def raised_six(y, before, after, font="F2", size=12, x=72, width=0):
    """One line: before, a small raised 6, and after straight behind it."""
    return ("raw", f"BT 1 0 0 1 {x} {y} Tm /{font} {size} Tf ({before}) Tj 1 0 0 1 {x + width} {y + 4} Tm "
                   f"/{font} 7 Tf (6) Tj 1 0 0 1 {x + width + 4} {y} Tm /{font} {size} Tf ({after}) Tj ET")


# "Marks of m" is 65 points wide in Helvetica-Bold 12, "They read of m" 64 in Helvetica 10 (Adobe's font metrics)
_rows = read(page(("INTRODUCTION", 14, "bold"), _text),
             [raised_six(760, "Marks of m", "ine in the town", width=65)] + page(_text, y=744))
check("a heading goes on behind a raised number, without a space",
      [r["sentence"] for r in _rows if r["is_heading"] and r["page"] == 2] == ["Marks of m6ine in the town"],
      [r["sentence"] for r in _rows if r["is_heading"]])
_rows = read(page(("INTRODUCTION", 14, "bold"), _text),
             page(_text, y=760) + [raised_six(676, "They read of m", "ine in the town.", "F1", 10, width=64)]
             + page(_text, y=662))
check("... and so does the running text, which is no heading",
      [r["is_heading"] for r in _rows if r["sentence"] == "They read of m6ine in the town."] == [False],
      [r["sentence"] for r in _rows if r["page"] == 2])
from pdf_sections import flat_lines, starts_section  # noqa: E402
from sentences import Vocabulary  # noqa: E402
check("the square before a heading is dropped when the lines are read",
      flat_lines(["\u25a0 INTRODUCTION"], set(), [[dict(_bold, key=("A-Bold", 12))]], Vocabulary([""]))[0]
      == [(1, "INTRODUCTION")])
_line = ("Different amounts of Na2", "O was studied in the town.", 2)
check("a plain line whose text goes on beside it is no heading",
      starts_section(*_line, {"styled": None}, None, "", None, 4, {}, goes_on=True)[0] is False)

# A line that goes on at the end of the line before (pdfium starts a new
# line after a raised or lowered character)
from pdf_lines import Line, beside  # noqa: E402


def _set(text, left, bottom=100.0, size=10.0):
    """A line of letters 5 points wide."""
    return Line([(c, left + 5 * k, bottom, left + 5 * k + 5, bottom + size, k) for k, c in enumerate(text)])


_first = _set("mRNA m6", 50)     # ends at 85
check("a line goes on with the one before: right after it, or after a space",
      [beside(_first, _set("A writer", 85)), beside(_first, _set("writer", 88))] == [0, 1])
check("... not across a wide gap, back on the left, on another baseline or in another size",
      [beside(_first, _set("writer", 95)), beside(_first, _set("writer", 50)),
       beside(_first, _set("writer", 88, bottom=88.0)), beside(_first, _set("writer", 88, size=14.0))] == [None] * 4)

_two = (["The people of a made-up town were asked about its library in two rounds.",
         "Most of them went there once a week, and many of them with their children.",
         "They asked for longer hours, and the town gave them longer hours that year.",
         "We think that the town should keep its library open for all who read there."], 8)
_rows = read(page(("A made-up title", 16), ("Abstract", 12, "bold"), _two, _text),
             page(("Methods", 12, "bold"), _text, ("Results", 12, "bold"), _text))
_found = {r["part"] for r in _rows if r["page"] == 1 and r["sentence"].startswith("People in the town were")}
check("the abstract ends where the letters of the running text start, without a heading",
      bool(_found) and "abstract" not in _found, [(r["part"], r["sentence"][:30]) for r in _rows])
_ack = ["Acknowledgements: We thank the people of the made-up town for their time and",
        "for the many letters that they sent to the library in the years after it."]
_rows = read(page(("Introduction", 12, "bold"), _text), page(("Methods", 12, "bold"), _text, _text),
             page(("Discussion", 12, "bold"), _text, ("The town kept its library.", 10), (_ack, 7)))
check("acknowledgements in small print and one font are back matter",
      {r["part"] for r in _rows if "thank the people" in r["sentence"]} == {"back_matter"},
      [(r["part"], r["sentence"]) for r in _rows if r["page"] == 3])
_abbr = [_ack[0].replace("Acknowledgements: We thank", "Abbreviations: CI, interval;"), _ack[1]]
_rows = read(page(("Introduction", 12, "bold"), _text), page(("Methods", 12, "bold"), _text, _text),
             page(("Discussion", 12, "bold"), _text, ("The town kept its library.", 10), (_abbr, 7)))
check("... abbreviations, which may be a note at the foot of the page, are not",
      "back_matter" not in {r["part"] for r in _rows if "CI, interval" in r["sentence"]},
      [(r["part"], r["sentence"][:40]) for r in _rows][-4:])
_rows = [_row("A made-up title", "title")] + [
    _row("People in the town were asked how they used the library.", "unknown") for _ in range(6)] + [
    _row("Methods", "methods", True, 2), _row("We asked them twice.", "methods", page=2),
    _row("Background", "introduction", True, 3), _row("Town A, town B.", "introduction", page=3)]
mark_unheaded_introduction(_rows)
check("a label \"Background\" in a figure after the Methods is not the introduction",
      {r["part"] for r in _rows[1:7]} == {"introduction"}, [r["part"] for r in _rows])
_wide = [("INTRODUCTION", 14, "bold")]
check("a heading in larger letters goes on in a second line in other letters",
      headings_of(("How people of the town spoke of reading the", 13, "bold"),
                  ("Iliad and other books at home", 13), first=_wide[0])
      == ["How people of the town spoke of reading the Iliad and other books at home"],
      headings_of(("How people of the town spoke of reading the", 13, "bold"),
                  ("Iliad and other books at home", 13), first=_wide[0]))
check("a heading goes on in a line that starts with a small letter, in the same letters",
      headings_of(("Reading at Home", 10.5, "bold"), ("in the winter", 10.5, "bold"), first=_wide[0])
      == ["Reading at Home in the winter"],
      headings_of(("Reading at Home", 10.5, "bold"), ("in the winter", 10.5, "bold"), first=_wide[0]))
_head = [("text", 72, 760, 10, "Reading rooms", "bold"),
         run_in(72, 746, "Days and hours of visits by the town.", " We asked"),
         ("text", 72, 732, 10, "them twice.")]
_rows = read(page(("Introduction", 12, "bold"), _text), _head + page(_text, y=718))
check("a longer heading at the start of a paragraph, right under another heading, is a heading",
      [r["sentence"] for r in _rows if r["is_heading"] and r["page"] == 2]
      == ["Reading rooms", "Days and hours of visits by the town."],
      [r["sentence"] for r in _rows if r["page"] == 2][:4])


def cut_of(pieces, starts=True, body=None):
    """The text of a run-in heading in a line made of (text, font name) pieces, or None.
    starts: a paragraph may start there. body: the font of the running text."""
    names = [font for text, font in pieces for _ in text]
    chars = [(ch, 5.0 * k, 0.0, 5.0 * k + 5, 10, k) for k, ch in enumerate("".join(text for text, _ in pieces))]
    kept, pdf_lines.char_font = pdf_lines.char_font, lambda textpage, k: names[k]
    try:
        out = pdf_lines.split_run_in(None, chars, starts, body)
    finally:
        pdf_lines.char_font = kept
    return "".join(c[0] for c in out[0]).strip() if len(out) > 1 else None


check("a run-in heading with a joined letter in another font is still one",
      cut_of([("Work", "Bold"), ("\ufb02", "Signs"), ("ow of the town library.", "Bold"), (" We asked them.", "Roman")])
      == "Work\ufb02ow of the town library.")
check("... not one with a word in another font",
      cut_of([("Work in ", "Bold"), ("the town", "Italic"), (" library.", "Bold"), (" We asked them.", "Roman")]) is None)
_heads = [run_in(72, 760, "Rooms and halls.", " We asked them twice and wrote it down."),
          run_in(72, 704, "Days and hours.", " We asked them twice and wrote it down.")]
_rows = read(page(("Introduction", 12, "bold"), _text),
             _heads[:1] + page(_text, y=746)[:2] + _heads[1:] + page(_text, y=690)[:2]
             + page(("The visits of the people of the town in the winter of that year.", 10, "bold"), _text, y=648))
check("a heading at the start of a paragraph that fills its line is a heading, like the others",
      [r["sentence"] for r in _rows if r["is_heading"] and r["page"] == 2]
      == ["Rooms and halls.", "Days and hours.", "The visits of the people of the town in the winter of that year."],
      [r["sentence"] for r in _rows if r["is_heading"]])

from pdf_headings import heading_size, stands_alone  # noqa: E402
check("bold letters may measure a little smaller than the running text, others not",
      [heading_size({"size": 9, "body": 10, "key": (font, 9)}) for font in ("Lato-Bold", "Lato-Italic")]
      == [True, False])
_alone = [dict(styled=True, firm=True, size=10, body=10, key=("Lato-Bold", 10), room=90, lead=30),
          dict(styled=None, firm=True, size=10, body=10, key=None, room=0, lead=30)]
check("a heading alone on its line, over a text that starts in another font",
      stands_alone([(2, "Reading at home"), (2, "Iliad readers were asked first.")], _alone, 0) is True)
_many = " ".join(["The people of the town were asked how they read at home."] * 55) + " "  # 11 words each: 605
_ab = _plain(("ABSTRACT: " + _many, False), ("Introduction", True))
check("after the word Abstract, an abstract may have more than 600 words",
      _ab[0]["part"] == "abstract", [(r["part"], r["sentence"][:40]) for r in _ab])
_ab = [_row("ABSTRACT: Pain is long in many towns.", "unknown"), _row("Funding", "back_matter", True),
       _row("None.", "back_matter")]
mark_plain_abstract(_ab)
check("... and may end at the back matter beside it", _ab[0]["part"] == "abstract", _ab)

# Lines set like headings that are none
_start = [("A made-up title", 16), ("Mary Smith and Ann Lee", 11, "bold"), ("Received 12 March 2021", 11, "bold")]
_rows = read(page(*_start, ("Abstract", 11, "bold"), _text, ("Introduction", 11, "bold"), _text), page(_text))
check("nothing on the title page before the abstract is a heading, but each line is a row",
      [r["sentence"] for r in _rows if r["is_heading"]] == ["Abstract", "Introduction"]
      and [r["sentence"] for r in _rows][:3] == [line[0] for line in _start], [r["sentence"] for r in _rows][:6])
_rows = read(page(("A made-up title", 16), ("Reading in the Hall", 11, "bold"), _text), page(_text))
check("... a paper without the two: its headings on page 1 stay",
      "Reading in the Hall" in [r["sentence"] for r in _rows if r["is_heading"]], [r["sentence"] for r in _rows][:4])
_rows = read(page(("A made-up title", 16), ("Funding", 11, "bold"), _text, ("Abstract", 11, "bold"), _text), page(_text))
check("... and a name we know stays a heading there",
      [r["sentence"] for r in _rows if r["is_heading"]] == ["Funding", "Abstract"], [r["sentence"] for r in _rows][:4])

_ids = [("ORCID", 11, "bold"), ("Mary Smith https://orcid.org/0000-0000-0000-0000", 10, "bold"),
        ("Ann Lee ann@example.org", 10, "bold")]
_rows = read(page(("A made-up title", 16), ("1. Introduction", 12, "bold"), _text), page(_text, ("Funding", 11, "bold"), _text, *_ids))
_end = [(r["sentence"], r["is_heading"], r["section"]) for r in _rows][-2:]
check("a line with an address is no heading",
      [r[1] for r in _end] == [False, False] and _end[1][0] == "Ann Lee ann@example.org", _end)
check("dates of the paper are no headings",
      [headings_of((line, 11, "bold")) for line in ("Received 12 March 2021", "Accepted: May 3, 2021", "Published online 2021-05-03")]
      == [[], [], []])
check("... a title that starts with such a word is",
      [headings_of((line, 11, "bold")) for line in ("Received Support at Home", "Accepted Papers of 12 Halls")]
      == [["Received Support at Home"], ["Accepted Papers of 12 Halls"]])

_short = [("Abbreviations", 11, "bold"), ("HSL homoserine lactone", 11, "bold"), ("QOL quality of life", 11, "bold")]
_rows = read(page(("A made-up title", 16), ("1. Introduction", 12, "bold"), _text), page(_text, *_short, ("Funding", 11, "bold"), _text))
check("an entry of a list of abbreviations is no heading",
      [r["sentence"] for r in _rows if r["is_heading"] and r["page"] == 2] == ["Abbreviations", "Funding"],
      [(r["sentence"], r["is_heading"]) for r in _rows][-7:])

_rows = read(page(("A made-up title", 16), ("1. Introduction", 12, "bold"), _text),
             page(_text, ("Funding", 11, "bold"), _text, ("DNA samples of the halls", 11, "bold"), _text))
check("... a heading like one elsewhere in the back matter is",
      [r["sentence"] for r in _rows if r["is_heading"] and r["page"] == 2] == ["Funding", "DNA samples of the halls"],
      [(r["sentence"], r["is_heading"]) for r in _rows][-6:])

# White letters that nobody sees: digits that line up the numbers of a
# table, notes of the publisher's software
from make_pdf import _write  # noqa: E402
from pdf_doc import PdfDoc  # noqa: E402
from pdf_lines import without_hidden  # noqa: E402

WHITE, BLACK = "1 1 1 rg", "0 g"


def coloured_page(path, *operators):
    """A page with the given operators; /Clear sets text without colour
    (alpha 0), /Panel draws a blue box of 100 x 10 at its own (0, 0)."""
    stream = "\n".join(operators)
    panel = "0.1 0.2 0.6 rg 0 0 100 10 re f"
    _write(path, [
        "<< /Type /Catalog /Pages 2 0 R >>", None,
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        f"<< /Type /XObject /Subtype /Form /BBox [0 0 100 10] /Length {len(panel)} >>\nstream\n{panel}\nendstream",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Contents 4 0 R /Resources << /Font << /F1 3 0 R >> "
        "/ExtGState << /Clear << /ca 0 >> >> /XObject << /Panel 5 0 R >> >> >>"], ["6 0 R"])


def shown(x, y, *parts):
    """One line of text at x, y: strings, and operators between them."""
    return " ".join([f"BT /F1 10 Tf 1 0 0 1 {x} {y} Tm"]
                    + [p if p in (WHITE, BLACK) or p.startswith("/") or p.endswith("Tr") else
                       "(" + p.replace("(", "\\(").replace(")", "\\)") + ") Tj" for p in parts] + ["ET", BLACK])


def lines_of(*operators):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "white.pdf"
        coloured_page(path, *operators)
        with PdfDoc(path) as doc:
            return [line.text.strip() for line in doc.lines(0)]


_got = lines_of(shown(72, 700, "Low intake 4 (", WHITE, "6", BLACK, "9.3)"), shown(72, 680, "High intake 11 (14.7)"))
check("a white digit that lines up the numbers is not read", _got == ["Low intake 4 (9.3)", "High intake 11 (14.7)"], _got)
_got = lines_of(shown(72, 700, "The first line"), shown(72, 680, WHITE, "Vol.:(0123456789)"), shown(72, 660, "The next line"))
check("... nor is a whole line of white letters", _got == ["The first line", "The next line"], _got)
_got = lines_of("0.1 0.2 0.6 rg 70 695 200 14 re f", shown(72, 700, WHITE, "Open access"), shown(72, 660, "The next line"))
check("white letters on a coloured box are read", _got == ["Open access", "The next line"], _got)
_got = lines_of("0.1 0.2 0.6 RG 14 w 70 702 m 270 702 l S", shown(72, 700, WHITE, "Open access"), shown(72, 660, "The next line"))
check("... and on a line as thick as the letters", _got == ["Open access", "The next line"], _got)
_got = lines_of("0.5 w 70 695 200 14 re S", shown(72, 700, WHITE, "0123456789"), shown(72, 660, "The next line"))
check("... but not in a box that is only an outline", _got == ["The next line"], _got)
_got = lines_of("1 1 1 rg 70 695 200 14 re f", shown(72, 700, WHITE, "0123456789"), shown(72, 660, "The next line"))
check("... or a white one", _got == ["The next line"], _got)
_got = lines_of("0.1 0.2 0.6 rg 70 395 200 14 re f", shown(72, 700, WHITE, "0123456789"), shown(72, 660, "The next line"))
check("... or with the coloured box elsewhere", _got == ["The next line"], _got)
_line = "0.1 0.2 0.6 RG 0.5 w "
_got = lines_of(_line + shown(72, 700, "2 Tr", WHITE, "Open access"), shown(72, 660, "0 Tr", "The next line"))
check("white letters with a coloured outline are read", _got == ["Open access", "The next line"], _got)
_got = lines_of("1 1 1 RG 0.5 w " + shown(72, 700, "2 Tr", WHITE, "0123456789"), shown(72, 660, "0 Tr", "The next line"))
check("... not with a white one", _got == ["The next line"], _got)
_got = lines_of(_line + shown(72, 700, WHITE, "0123456789"), shown(72, 660, "The next line"))
check("... nor when no outline is drawn", _got == ["The next line"], _got)
_got = lines_of("0.1 0.2 0.6 rg 90 695 20 14 re f", shown(72, 700, WHITE, "0123456789"), shown(72, 660, "The next line"))
check("... or when the box is under a part of them only", _got == ["The next line"], _got)
_got = lines_of("q 2 0 0 2 70 692 cm /Panel Do Q", shown(172, 700, WHITE, "Open access"), shown(72, 660, "The next line"))
check("a box drawn by a form counts at its place on the page", _got == ["Open access", "The next line"], _got)
_got = lines_of("q 2 0 0 2 70 392 cm /Panel Do Q", shown(72, 700, WHITE, "0123456789"), shown(72, 660, "The next line"))
check("... and only there", _got == ["The next line"], _got)

# the objects of a page and of the forms on it, in the order they are drawn
import pypdfium2.raw as pdfium_raw  # noqa: E402
from pdf_doc import page_objects  # noqa: E402


def kinds_of(depth, *operators):
    names = {pdfium_raw.FPDF_PAGEOBJ_TEXT: "text", pdfium_raw.FPDF_PAGEOBJ_PATH: "path", pdfium_raw.FPDF_PAGEOBJ_FORM: "form"}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "objects.pdf"
        coloured_page(path, *operators)
        with PdfDoc(path) as doc:
            return [names[kind] for _, kind in page_objects(doc.page(0), depth)]


_drawn = shown(72, 700, "One"), "/Panel Do", "70 395 200 14 re f"
_got = [kinds_of(depth, *_drawn) for depth in (1, 2)]
check("the objects of a page, without and with those of its forms",
      _got == [["text", "form", "path"], ["text", "form", "path", "path"]], _got)
_got = lines_of("q", shown(72, 700, "/Clear gs", "0123456789"), "Q", shown(72, 660, "The next line"))
check("letters without any colour are not read", _got == ["The next line"], _got)
_got = lines_of(shown(72, 700, "3 Tr", "A scanned page"), "0.9 g", shown(72, 660, "Light grey"), "0.9 g BT /F1 10 Tf 72 640 Td (Light grey too) Tj ET")
check("the text layer of a scan and light grey letters are", _got == ["A scanned page", "Light grey", "Light grey too"], _got)


def left_of(text, hidden):
    """The text of a line without the characters at the places hidden."""
    return "".join(c[0] for c in without_hidden(boxes(text, 0, 0), set(hidden)))


check("one space stays where hidden letters stood between two", left_of("one xy two", (4, 5)) == "one two", left_of("one xy two", (4, 5)))
check("... none at the ends of the line", left_of("xy one xy", (0, 1, 7, 8)) == "one", repr(left_of("xy one xy", (0, 1, 7, 8))))
check("... and the spaces of a line without any stay as they are", left_of(" one  two ", ()) == " one  two ", repr(left_of(" one  two ", ())))


# the PDF supplements as corpus/media_text.py reads them
from supplements import pdf_paragraphs  # noqa: E402


def paragraphs_of(*operators):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "supplement.pdf"
        coloured_page(path, *operators)
        return [[line.strip() for line in p.splitlines()] for p in pdf_paragraphs(path)]


_got = paragraphs_of(shown(72, 700, "Low intake 4 (", WHITE, "6", BLACK, "9.3)"), shown(72, 688, "High intake 11 (14.7)"))
check("a supplement is read without white digits", _got == [["Low intake 4 (9.3)", "High intake 11 (14.7)"]], _got)
_got = paragraphs_of(shown(72, 700, "The first line"), shown(72, 688, WHITE, "Vol.:(0123456789)"), shown(72, 676, "goes on here"))
check("... and a line of them does not end the paragraph", _got == [["The first line", "goes on here"]], _got)
_got = paragraphs_of(shown(72, 712, WHITE, "0123456789"),
                     "BT /F1 10 Tf 72 700 Td (The end. ) Tj 0 -12 Td (  ) Tj 0 -12 Td (A new one) Tj ET")
check("... but an empty line of the page does", _got == [["The end."], ["A new one"]], _got)
_got = paragraphs_of("0.1 0.2 0.6 rg 70 695 200 14 re f", shown(72, 700, WHITE, "Open access"), shown(72, 688, "The next line"))
check("... white letters on a coloured box stay", _got == [["Open access", "The next line"]], _got)

# Notes of the title page that the PDF has inside the text of page 1
_halves = ["The people of the town were asked how they used the library, and most of",
           "them said that they went there with their children in the evening."]
_whole = " ".join(_halves)
_title = [("A made-up title", 16), ("Mary Smith and Ann Lee", 11)]


def with_note(*note, head="Abstract", size=7, own=10, halves=_halves):
    """The rows of a paper whose text on page 1 is interrupted by a note."""
    return read(page(*_title, (head, 12, "bold"), (halves[0], own), (list(note), size), (halves[1:], own), (BODY, own)),
                page(("Methods", 12, "bold"), _text, ("Results", 12, "bold"), _text))


def place_of(rows, start):
    """(part, section) of the rows that start so."""
    return [(r["part"], r["section"]) for r in rows if r["sentence"].startswith(start)]


for _note in ("Department of Reading, University of Hilltown, Hilltown, Norway",
              "Correspondence to: Mary Smith, Hilltown", "Received 12 March 2021; accepted 3 May 2021",
              "This is an open access article under the CC BY license."):
    _rows = with_note(_note)
    check(f"a sentence goes on after a note of the title page ({_note[:14]})",
          _whole in [r["sentence"] for r in _rows], [r["sentence"][:80] for r in _rows][:7])
    _got = [r["part"] for r in _rows if r["sentence"].startswith(_note[:20])]
    check("... the note is not in the abstract", _got != [] and "abstract" not in _got, _got)
_rows = with_note("Department of Reading, University of Hilltown, Hilltown, Norway", size=10)
check("... only a note in small print", _whole not in [r["sentence"] for r in _rows], [r["sentence"][:80] for r in _rows][:7])
_rows = with_note("Department of Reading, University of Hilltown, Hilltown, Norway", size=10,
                  halves=["The people of the town were asked how they used the library.", "Most of them went there with their children."])
check("... also after a full stop", place_of(_rows, "Department of Reading") == [("abstract", "Abstract")], [(r["part"], r["sentence"][:60]) for r in _rows][:7])
_rows = read(page(*_title, ("Abstract", 12, "bold"), _text, ("Keywords", 12, "bold"), ("library; town; reading", 10),
                  ("Correspondence to: Mary Smith, Hilltown", 7), ("The town of Hilltown has one library.", 10), _text),
             page(("Methods", 12, "bold"), _text, ("Results", 12, "bold"), _text))
check("the text after a note under the keywords is none of them",
      [r["sentence"] for r in _rows if "library; town" in r["sentence"]] == ["library; town; reading"]
      and "The town of Hilltown has one library." in [r["sentence"] for r in _rows], [(r["part"], r["sentence"][:60]) for r in _rows][:9])
_rows = with_note("The town has a library and a hall for all readers.")
check("... that reads like one", _whole not in [r["sentence"] for r in _rows], [r["sentence"][:80] for r in _rows][:7])
_rows = with_note("Funding: The study was paid for by the University of Hilltown, Norway,", "and by the town of Hilltown.",
                  halves=["The people of the town were asked how they used the library.", "Most of them went there with their children."])
check("a statement in small print keeps its second line",
      "Funding: The study was paid for by the University of Hilltown, Norway, and by the town of Hilltown." in [r["sentence"] for r in _rows],
      [(r["part"], r["sentence"]) for r in _rows][:8])
_small = ["The people of the town were asked at home by the made-up",
          "Department of Reading, University of Hilltown, Norway, how they read."]
_rows = read(page(*_title, ("Abstract", 12, "bold"), (_small * 2, 7), ("Introduction", 12, "bold"), _text), page(_text))
check("an abstract in small print is not read as a note", " ".join(_small) in [r["sentence"] for r in _rows]
      and      {p for p, _ in place_of(_rows, "The people of the town were asked at")} == {"abstract"}, [(r["part"], r["sentence"][:60]) for r in _rows])

# A box with bullets, a heading of several lines, a numbered heading with a stop
_dot = "\\267 "         # a bullet in the test font


_box = [("raw", f"BT 1 0 0 1 72 {y} Tm /F1 9 Tf ({_dot}{t}) Tj ET") for y, t in
        ((690, "Reading at home was common"), (676, "Most of them read in the evening"))]


def box_rows(title, before=BODY, font="bold", box=_box):
    return read(page(("Introduction", 12, "bold"), _text),
                page(("Methods", 12, "bold"), (before, 10), y=760)
                + [("text", 72, 704, 9, title) + ((font,) if font else ())] + box + page(_text, y=648))


_open = [BODY[0], "and most of them said that they went there with"]       # the sentence goes on after the box
_rows = box_rows("Key points of the visits", _open)
check("the title of a box is a heading, also inside a sentence, and its part stays",
      [(r["part"], r["sentence"]) for r in _rows if r["is_heading"]][-1] == ("methods", "Key points of the visits")
      and place_of(_rows, "\u2022 Reading at home")[0] == ("methods", "Key points of the visits"),
      [(r["is_heading"], r["part"], r["section"], r["sentence"][:50]) for r in _rows])
for _what, _args in (("in the letters of the text", dict(title="Key points of the visits", font="")),
                     ("a line that ends in a colon", dict(title="The people of the town told us:")),
                     ("a line over a text without bullets", dict(title="Key points of the visits", box=page((BODY, 9), y=690)))):
    _rows = box_rows(before=_open, **_args)
    check(f"... not {_what}", _args["title"] not in [r["sentence"] for r in _rows if r["is_heading"]],
          [r["sentence"] for r in _rows if r["is_heading"]])

from pdf_headings import heading_block, numbered_with_stop  # noqa: E402
from pdf_sections import heads_bullets  # noqa: E402


def styled_lines(*lines, page_number=2, firm=True):
    """Lines and their styles: (text, font or None for several, room left in the line). firm: other lines show the edge of the column."""
    return ([(page_number, text) for text, *_ in lines],
            [dict(key=(font, 10.0) if font else None, styled=font != "Roman" if font else None, size=10.0, body=10.0, room=room, lead=20.0, firm=firm)
             for _, font, room in lines])


_points = [("Methods", "Lato-Bold", 90), ("Visits to the hall", "Lato-Italic", 90), ("\u2022 Reading at home", "Roman", 90)]
_got = heads_bullets(*styled_lines(*_points), 1)
check("the title of a list with bullets by its letters", _got is True, _got)
_got = heads_bullets(*styled_lines(_points[0], ("Visits to the hall", "Roman", 90), ("\u2022 Reading at home", "Symbols", 90)), 1)
check("... not in the letters of the running text", _got is False, _got)
_end_text = ("We asked them twice and wrote it down.", "Roman", 5)
_long = [("How the People of the Town Spoke of Reading at", "Lato-Bold", 4), ("Home and of Reading in the Library of the", "Lato-Bold", 9),
         ("Town Hall", "Lato-Bold", 200)]
check("a heading of several lines in one look is one block", heading_block(*styled_lines(*_long, _end_text), 0) == 3)
for _what, _lines in (
        ("a line that the next word would have fitted in", [_long[0], (_long[1][0], "Lato-Bold", 90), _long[2]]),
        ("lines in the letters of the text", [(text, "Roman", room) for text, _, room in _long]),
        ("a formula", [("Reading = (1234567890)/(Temperature)", "Lato-Bold", 4), ("Writing/(9876543210)", "Lato-Bold", 200)]),
        ("signs of one letter", [("X of Y at A or B in C and D", "Lato-Bold", 4), ("Hall", "Lato-Bold", 200)]),
        ("a line that ends in a colon", _long[:2] + [("Town Hall:", "Lato-Bold", 200)]),
        ("a finished sentence", _long[:2] + [("Town Hall.", "Lato-Bold", 200)]),
        ("one in capitals over one that is not", [("THE PEOPLE OF THE TOWN AND THEIR LIBRARY", "Lato-Bold", 4), _long[2]]),
        ("two numbered headings", [_long[0], ("2.1. Reading in the Hall", "Lato-Bold", 200)]),
        ("an address", [("Department of Reading and of Writing for", "Lato-Bold", 4), ("Children, University of Hilltown", "Lato-Bold", 200)])):
    check(f"... not {_what}", heading_block(*styled_lines(*_lines, _end_text), 0) == 0, heading_block(*styled_lines(*_lines, _end_text), 0))
_got = heading_block(*styled_lines(*[(text, "Roman", room) for text, _, room in _long], (_end_text[0], None, 5)), 0)
check("... nor of the running text before a drop capital", _got == 0, _got)
check("... nor in the middle of a page, where no column edge shows", heading_block(*styled_lines(*_long, _end_text, firm=False), 0) == 0)
check("... nor on page 1", heading_block(*styled_lines(*_long, _end_text, page_number=1), 0) == 0)
_got = headings_of(("How the People of the Town and Their Children Spoke of Reading in", 10.5, "bold"),
                   ("Winter Evenings at Home and in the Library of the Old Hall of", 10.5, "bold"),
                   ("Hilltown", 10.5, "bold"), first=("INTRODUCTION", 14, "bold"))
check("... in a paper", _got == ["How the People of the Town and Their Children Spoke of Reading in "
                                 "Winter Evenings at Home and in the Library of the Old Hall of Hilltown"], _got)

_before = ("The town has a library.", "Roman", 90)
for _head, _font, _want in (("2.3. Visits to the hall.", "Lato-Bold", True), ("3.2. How do people read?", "Lato-Italic", True),
                            ("2.3. Visits to the hall.", "Roman", False), ("2. We asked them twice.", "Lato-Bold", False),
                            ("2.3. visits to the hall.", "Lato-Bold", False)):
    _got = numbered_with_stop(*styled_lines(_before, (_head, _font, 90), _end_text), 1)
    check(f"a numbered subheading with a stop in letters of its own: {_head} {_font}", _got is _want, _got)
for _next, _want in (("2.3.1. Reading there", True), ("2.3.2. Reading there", False), ("2.4. Reading there", False), ("2.3.10. Reading there", False),
                     ("Reading there", False)):
    _got = numbered_with_stop(*styled_lines(_before, ("2.3. Visits to the hall.", "Lato-Bold", 90), (_next, "Lato-Italic", 90)), 1)
    check(f"... over its first subheading, not over another heading: {_next}", _got is _want, _got)
_flat, _styles = styled_lines(_before, ("2.3. Visits to the hall.", "Lato-Bold", 90), ("2.3.1. Reading there", "Lato-Italic", 90))
_got = numbered_with_stop([*_flat[:2], (3, _flat[2][1])], _styles, 1)
check("... nor on the page after it", _got is False, _got)
_got = headings_of(("2.3. Visits to the reading room of the hall.", 10, "bold"))
check("... in a paper", _got == ["2.3. Visits to the reading room of the hall."], _got)


# A bold heading without a stop, at the start of a paragraph
def bold_heading(head, rest, before=("They went there twice.", 10)):
    rows = read(page(("Introduction", 12, "bold"), _text),
                page(("Methods", 12, "bold"), _text, before) + [run_in(72, 676, head, rest)] + page(_text, y=662))
    return [r["sentence"] for r in rows if r["is_heading"] and r["page"] == 2][1:]


_got = bold_heading("Visits of the children", " We asked them twice and wrote it down.")
check("a bold heading without a stop is split off its paragraph", _got == ["Visits of the children"], _got)
_got = bold_heading("Theorem 2", " (The town reads.) We asked them twice.")
check("... also before a bracket", _got == ["Theorem 2"], _got)
for _what, _args in (
        ("inside a sentence", ("Visits of the children", " We asked them twice.", ("They went there with", 10))),
        ("before a small letter", ("Visits of the children", " were many in the winter of that year.")),
        ("a caption", ("Table 2", " Visits of the children by month and year.")),
        ("a label of the abstract", ("Systematic review registration", " Submitted to the made-up register in 2023.")),
        ("keywords", ("Keywords", " Library; town; reading at home.")),
        ("a part name", ("Results", " We asked them twice and wrote it down.")),
        ("a short form", ("HTLR", " Hilltown library of the made-up town.")),
        ("the foot of a page", ("8 \\267 Reading \\267", " Smith and Lee on the town of Hilltown.")),
        ("an address of the journal", ("Reading Today www.example.org", " Article on the town of Hilltown."))):
    _got = bold_heading(*_args)
    check(f"... not {_what}", _got == [], _got)

_line = [("Visits of the children", "Bold"), (" We asked them twice.", "Roman")]
check("... in the line itself", cut_of(_line) == "Visits of the children", cut_of(_line))
check("... only where a paragraph may start", cut_of(_line, starts=False) is None, cut_of(_line, starts=False))
for _what, _line in (("before a small letter", [("Visits of the children", "Bold"), (" were many.", "Roman")]),
                     ("with bold letters after it", [("Visits of", "Bold"), (" The", "Italic"), (" Children", "Bold"), (" We asked them.", "Roman")]),
                     ("at the foot of a page", [("8 \u2022 Reading \u2022", "Bold"), (" Smith and Lee", "Roman")]),
                     ("with the address of the journal", [("Reading Today www.example.org", "Bold"), (" Article", "Roman")])):
    check(f"... not {_what}", cut_of(_line) is None, cut_of(_line))

from pdf_lines import bolder  # noqa: E402
import pypdfium2.raw as _raw  # noqa: E402


def is_bolder(a, b):
    """bolder() of two letters: (font name, weight)."""
    letters = [a, b]
    kept = pdf_lines.char_font, _raw.FPDFText_GetFontWeight
    pdf_lines.char_font = lambda textpage, k: letters[k][0]
    _raw.FPDFText_GetFontWeight = lambda textpage, k: letters[k][1]
    try:
        return bolder(type("Page", (), {"raw": None}), 0, 1)
    finally:
        pdf_lines.char_font, _raw.FPDFText_GetFontWeight = kept


_got = [is_bolder(*x) for x in ((("Lato-Bold", 0), ("Lato", 0)), (("AdvX.B", 0), ("AdvY", 0)), (("AdvX", 700), ("AdvY", 400)))]
check("bold is known by the name of the font or by its weight", _got == [True] * 3, _got)
_got = [is_bolder(*x) for x in ((("Lato", 0), ("Lato-Italic", 0)), (("Lato-Bold", 700), ("Lato-Black", 400)),
                                (("AdvX", 450), ("AdvY", 400)), (("AdvX", 700), ("AdvY", 0)))]
check("... not between two others, two bold ones, or without a weight", _got == [False] * 4, _got)


# The text after an abstract with letters of the same size
def after_an_abstract(*between, abstract=(), text=None):
    """The parts of the first sentence after an abstract without a heading of its own."""
    first = "Reading at home is old. " if text is None else text
    top = page(*_title, ("Abstract", 12, "bold"), (_halves + BODY, 10, *abstract), *between)
    y = 760 - 14 * (len(top) + 1)
    start = [("raw", f"BT 1 0 0 1 72 {y} Tm /F2 24 Tf (R) Tj /F1 10 Tf ({first[1:]}) Tj ET")] if text is None else page((first, 10), y=y)
    rows = read(top + start + page(_text, y=y - 14), page(("Methods", 12, "bold"), _text, ("Results", 12, "bold"), _text))
    return {r["part"] for r in rows if "at home is old" in r["sentence"]}


_got = after_an_abstract(abstract=("bold",), text="Reading at home is old.")
check("the text starts where the letters of the abstract end, in the same size", _got == {"introduction"}, _got)
_licence = ("This is an open access article under the CC BY license.", 7)
_got = after_an_abstract(_licence)
check("... or at a drop capital after a note of the title page", _got == {"introduction"}, _got)
_got = after_an_abstract(_licence, text="Reading at home is old.")
check("... not after the note without the drop capital", _got == {"abstract"}, _got)
_got = after_an_abstract()
check("... or at a drop capital without the note", _got == {"abstract"}, _got)
from pdf_front import text_after_abstract  # noqa: E402
_after = [_end_text] * 4
check("the text has started when the lines after it are running text too",
      text_after_abstract(*styled_lines(*_after), 0, [True] * 3) is True)
for _what, _lines in (("a single line in its letters", [_end_text, *_long]), ("the last line", [_end_text])):
    _got = text_after_abstract(*styled_lines(*_lines), 0, [True] * 3)
    check(f"... not {_what}", _got is False, _got)
for _name in ("Peer review information", "Provenance and peer review"):
    check(f"back matter by its name: {_name}", common_part(_name) == "back_matter")


# Headings that the space on the page shows
from pdf_headings import spaced_heading, spaced_line  # noqa: E402
from pdf_sections import no_heading  # noqa: E402


def spaced(*lines, page_number=2, **more):
    """Lines and their styles: (text, font or None for several, room left in the line, points down from the line before, letter height)."""
    flat = [(page_number, line[0]) for line in lines]
    return flat, [dict(dict(key=(font, size) if font else None, styled=font != "Roman" if font else None, size=size, body=10.0,
                            room=room, lead=20.0, firm=True, above=above), **more)
                  for _, font, room, above, size in lines]


_roman = [("We asked them twice and wrote it down in a book.", "Roman", 5, 12, 10.0), ("They went there with their children.", "Roman", 5, 12, 10.0)]
_two = [("Visits to the hall", "Lato-Bold", 40, 24, 10.0), ("in winter", "Lato-Bold", 150, 12, 10.0)]
_got = spaced_heading(*spaced(*_two, *_roman), 0)
check("two lines close to each other with more space over them are one heading, filled or not", _got == 2, _got)
_got = spaced_heading(*spaced((*_two[0][:3], None, 10.0), _two[1], *_roman), 0)
check("... also at the top of a column", _got == 2, _got)
_got = spaced_heading(*spaced(("Visits of", "Lato-Bold", 90, 24, 10.0), *_two, *_roman), 1)
check("... also under a heading in the same look", _got == 3, _got)
_got = spaced_heading(*spaced(("Mites of Varroa destructor", None, 5, 26, 12.0), ("in the hives", "Lato", 90, 14, 12.0), *_roman), 0)
check("... also with a name in italics, in letters larger than the text", _got == 2, _got)
_got = spaced_heading(*spaced(("Mites of Varroa destructor", None, 5, 26, 10.0), ("in the hives", "Lato", 90, 14, 10.0), *_roman), 0)
check("... not in letters as large as the text", _got == 0, _got)
_got = spaced_heading(*spaced(("Reading at home and", "Lato-Bold", 5, 24, 10.0), ("methods", "Lato-Bold", 90, 12, 10.0), *_roman), 0)
check("... also with a last line that is a part name in small letters", _got == 2, _got)
_got = spaced_heading(*spaced(("WHAT DO PEOPLE READ", "Lato-Bold", 5, 24, 10.0), ("AT HOME IN Town?", "Lato-Bold", 90, 12, 10.0), *_roman), 0)
check("... also a question, and one in capitals but for a name", _got == 2, _got)
_small = [(text, "Sans", room, above, 9.0) for text, _, room, above, _ in _roman]
_got = spaced_heading(*spaced(*_two, *_small), 0)
check("... also over a text that is a little smaller, in another font", _got == 2, _got)
_got = [spaced_heading(*spaced((head, "Lato-Bold", 5, 24, 10.0), _two[1], *_roman, page_number=1), 0)
        for head in ("1.2. Visits to the hall", "Visits to the hall")]
check("... on page 1 only with a number", _got == [2, 0], _got)
for _what, _lines in (
        ("with no more space over them than between them", [(*_two[0][:3], 13, 10.0), _two[1], *_roman]),
        ("two lines far from each other", [_two[0], (*_two[1][:3], 17, 10.0), *_roman]),
        ("in the letters of the text", [(text, "Roman", *rest) for text, _, *rest in _two] + _roman),
        ("in small letters", [(*x[:3], above, 7.0) for x, above in zip(_two, (20, 9))] + _roman),
        ("over a text in its look", [*_two, *[(text, "Lato-Bold", 5, above, 10.0) for (text, *_), above in zip(_roman, (20, 12))]]),
        ("without a text after them", [*_two, ("Halls", "Lato-Italic", 90, 12, 10.0)]),
        ("over a single line of small text", [*_two, _small[0], _roman[0]]),
        ("over five lines", [_two[0], *[("in winter and", "Lato-Bold", 5, 12, 10.0)] * 4, *_roman]),
        ("a finished sentence", [_two[0], ("in winter.", *_two[1][1:]), *_roman]),
        ("a formula", [("Reading = (1234567890)/(Temperature)", *_two[0][1:]), _two[1], *_roman]),
        ("a part name over a heading", [("Results", *_two[0][1:]), _two[1], *_roman]),
        ("two numbered headings", [_two[0], ("2.1. Hall", *_two[1][1:]), *_roman]),
        ("one in capitals over one that is not", [("VISITS TO THE HALL", *_two[0][1:]), _two[1], *_roman]),
        ("an address", [("Department of Reading,", *_two[0][1:]), ("University of Hilltown", *_two[1][1:]), *_roman]),
        ("a heading and a new one with a capital", [_two[0], ("Winter evenings", *_two[1][1:]), *_roman]),
        ("a line in which the next one would have fitted", [(_two[0][0], "Lato-Bold", 200, 24, 10.0), _two[1], *_roman])):
    _got = spaced_heading(*spaced(*_lines), 0)
    check(f"... not {_what}", _got == 0, _got)
_got = spaced_heading(*spaced(("Visits to the Old Hall", *_two[0][1:]), ("Winter Evenings", *_two[1][1:]), *_roman), 0)
check("a capital starts no new heading where all words have one", _got == 2, _got)
_got = spaced_heading(*spaced(("Reading and writing in", "Lato-Bold", 5, 24, 10.0), ("Hilltown library", *_two[1][1:]), *_roman), 0)
check("... nor under a line without room for it", _got == 2, _got)
_got = spaced_heading(*spaced(*_two, *_roman, firm=False), 0)
check("two lines are no heading where the edge of a column does not show", _got == 0, _got)
_got = [spaced_heading(*spaced(*_two, *_roman, body=0.0), 0), spaced_heading(*spaced(*_two, *_small, body=0.0), 0)]
check("... nor in a paper without a line long enough to show the size of the text", _got == [0, 0], _got)

_line = ("Visits to the hall", "Lato-Italic", 90, 20, 10.0)
_last = ("The town has a library.", "Roman", 90, 12, 10.0)


def is_spaced(line=_line, before=_last, after=_roman, ended=True):
    return spaced_line(*spaced(before, line, *after), 1, ended)


check("a line in a look of its own with space over it is a heading", is_spaced() is True)
check("... at the top of a column", is_spaced((*_line[:3], None, 10.0)) is True)
check("... of one word, or one that fills its line", is_spaced(("Visits", *_line[1:])) is True and is_spaced((*_line[:2], 2, 20, 10.0)) is True)
check("... with a name that starts with a small letter", is_spaced(("mRNA reading", *_line[1:])) is True)
check("... over a text that is a little smaller", is_spaced(after=_small) is True)
for _what, _more in (
        ("without more space over it", dict(line=(*_line[:3], 15, 10.0))),
        ("in the letters of the text", dict(line=("Visits to the hall", "Roman", 90, 20, 10.0))),
        ("in small letters", dict(line=(*_line[:4], 8.0))),
        ("one that starts with a small letter", dict(line=("visits to the hall", *_line[1:]))),
        ("one that ends in a stop", dict(line=("Visits to the hall.", *_line[1:]))),
        ("one that ends in a word that asks for more", dict(line=("Visits to the", *_line[1:]))),
        ("a short form", dict(line=("HAL B", *_line[1:]))),
        ("a formula", dict(line=("Hall = 12345 / 678", *_line[1:]))),
        ("a study", dict(line=("Smith et al", *_line[1:]))),
        ("a value", dict(line=("Visits 20% more", *_line[1:]))),
        ("the issue of a journal", dict(line=("Journal of Reading 19(2)", *_line[1:]))),
        ("an address", dict(line=("Department of Reading, Hilltown", *_line[1:]))),
        ("a caption", dict(line=("Table 2. Visits to the hall", *_line[1:]))),
        ("over a line in its look", dict(after=[(*_line[:3], 12, 10.0), *_roman])),
        ("the first line of a text in its look", dict(after=[(text, "Lato-Italic", *rest) for text, _, *rest in _roman])),
        ("beside the next line", dict(after=[(*_roman[0][:3], None, 10.0), _roman[1]])),
        ("over a single line of small text", dict(after=[_small[0], _roman[0]]))):
    _got = is_spaced(**_more)
    check(f"... not {_what}", _got is False, _got)
_full = (*_last[:2], 3, 12, 10.0)
_got = [is_spaced(before=_last, ended=False), is_spaced((_line[0], "Lato-Bold", 90, 20, 10.0), _full, ended=False),
        is_spaced((*_line[:4], 11.0), _full, ended=False)]
check("inside a sentence, a line after one that is not filled, a bold one or a larger one is a heading", _got == [True] * 3, _got)
_got = [is_spaced(before=_full, ended=False), is_spaced((_line[0], "Lato-Bold", 90, 20, 9.0), _full, ended=False),
        is_spaced(after=_small, ended=False)]
check("... not another one after a filled line, nor one over the small text of a box", _got == [False] * 3, _got)
_got = is_spaced(before=(*_last[:2], None, 12, 10.0), ended=False)
check("... also after a line whose room is not known", _got is False, _got)
_got = []
for _over in (_full, _last):
    _flat, _styles = spaced(_over, (_line[0], None, *_line[2:]), *_roman)
    _styles[1]["styled"] = True
    _got.append(spaced_line(_flat, _styles, 1, False))
check("a line in several fonts counts as one that is not bold: a heading only after a line that is not filled", _got == [False, True], _got)
_flat, _styles = spaced(_last, (*_line[:4], 11.0), *_small, body=0.0)
check("a line over small text where the size of the text is not known is no heading", spaced_line(_flat, _styles, 1, True) is False)

_got = [no_heading(line, line, "methods", "Abbreviations and Acronyms", False, plain)
        for line, plain in (("HTL Hilltown library", False), ("reading room", True), ("Study design", False), ("Results", True))]
check("in a list of short forms on the first pages, a line in the letters of the text is no heading",
      _got == [True, True, False, False], _got)
_got = no_heading("Reading room", "Reading room", "back_matter", "Abbreviations", False, True)
check("... but one in the back matter may be", _got is False, _got)


def spaced_page(*lines, before=_text):
    """Headings on page 2 of a made-up paper: a text, then (points down, line) ..., then two lines of text 14 points below."""
    top = page(("Methods", 12, "bold"), before)
    y = 760 - 14 * (len(top) - 1)
    for down, line in lines:
        y -= down
        top += [line(y) if callable(line) else ("text", 72, y, 10, line, "bold")]
    rows = read(page(("Introduction", 14, "bold"), _text), top + page(_text, y=y - 14))
    return [r["sentence"] for r in rows if r["is_heading"] and r["page"] == 2][1:]


_got = spaced_page((26, "Reading in the hall of the town"), (12, "and in the rooms"))
check("a heading over two lines by the space over it, in a paper", _got == ["Reading in the hall of the town and in the rooms"], _got)
_got = spaced_page((26, "Visits of the People to the Old Town and Its Rooms"), (12, "Hall of Reading"))
check("... also where the next word would have fitted",
      _got == ["Visits of the People to the Old Town and Its Rooms Hall of Reading"], _got)
_got = spaced_page((26, "Reading"), before=(_open, 10))
check("a heading of one word inside a sentence by the space over it, in a paper", _got == ["Reading"], _got)


def one_word(y):
    """A text from y on that ends inside a sentence, a bold word with space over it, and another text."""
    top = page((_open, 10), y=y)
    y -= 14 * len(top) + 12
    return top + [("text", 72, y, 10, "Reading", "bold")] + page(_text, y=y - 14)


_rows = read(page(("Introduction", 14, "bold")) + one_word(740), page(("Methods", 14, "bold"), _text))
_got = [r["sentence"] for r in _rows if r["is_heading"]]
check("... not on page 1", _got == ["Introduction", "Methods"], _got)
_rows = read(page(("A made-up title", 16), _text), one_word(760), page(("Methods", 14, "bold"), _text))
_got = [r["sentence"] for r in _rows if r["is_heading"] and r["page"] > 1]
check("... nor before the first part", _got == ["Methods"], _got)
_rows = read(page(("Introduction", 14, "bold"), _text, ("Abbreviations and Acronyms", 14, "bold"), ("HTL", 10), ("Hilltown library", 10), ("Score", 10)),
             page(("Methods", 14, "bold"), _text))
_got = [r["sentence"] for r in _rows if r["is_heading"]]
check("a list of short forms on page 1 has no headings", _got == ["Introduction", "Abbreviations and Acronyms", "Methods"], _got)


# A run-in heading over two lines: its last words stand before the text
def two_line_head(first, last, rest, others=()):
    """The headings of a page: others, then a paragraph that starts with a heading over two lines."""
    return spaced_page(*others, (14, lambda y: ("text", 72, y, 10, first, "bold")), (12, lambda y: run_in(72, y, last, rest)))


_first = "Growth of the reading of the people of the town in the"
_others = [(14, lambda y, head=head: run_in(72, y, head, " They read there twice.")) for head in ("Rooms.", "Halls.")]
_got = two_line_head(_first, "second winter.", " We asked them twice.", _others)
check("the last words of a run-in heading over two lines belong to it, set as two others of the paper",
      _got == ["Rooms.", "Halls.", _first + " second winter."], _got)
_got = two_line_head("2.1. " + _first, "second winter.", " We asked them twice.")
check("... or with a number", _got == ["2.1. " + _first + " second winter."], _got)
_got = two_line_head(_first, "second winter", " We asked them twice.")
check("... also without a stop, in bold letters", _got == [_first + " second winter"], _got)
for _what, _args in (("before a small letter", (_first, "second winter.", " we asked them twice.")),
                     ("after a short line", ("Growth of reading", "Second winter.", " We asked them twice.")),
                     ("after a finished sentence", ("The people of the town went to read there twice.", "Second winter.", " We asked them twice.")),
                     ("in a caption", ("Figure 2. Growth of the reading of the people of the", "second winter.", " We asked them twice."))):
    _got = [h for h in two_line_head(*_args) if "econd winter" in h and h != "Second winter."]
    check(f"... not {_what}", _got == [], _got)




def last_line_cut(pieces, before, body="Roman", down=12.0):
    """The text of the last line of a run-in heading in a line of (text, font) pieces, or None. before: (text, font) of the
    line before, or [(text, font, points down)] of several."""
    def letters(text, start, bottom):
        return [(ch, 5.0 * k, bottom, 5.0 * k + 5, bottom + 10, start + k) for k, ch in enumerate(text)]
    above = before if isinstance(before, list) else [(*before, 0)]
    text = "".join(t for t, _ in pieces)
    names = [font for t, font in pieces for _ in t]
    kept = pdf_lines.char_font, pdf_lines.line_angle, pdf_lines.bolder
    pdf_lines.char_font, pdf_lines.line_angle = lambda textpage, k: names[k], lambda textpage, line: 0
    pdf_lines.bolder = lambda textpage, a, b: names[a] == "Bold" != names[b]
    try:
        y, over = 200.0, None
        for line, font, step in above:
            y, first = y - step, len(names)
            names += [font] * len(line)
            over = pdf_lines.run_in_lines(None, letters(line, first, y), over, (), body)[-1]
        out = pdf_lines.run_in_lines(None, letters(text, 0, y - down), over, (), body)
    finally:
        pdf_lines.char_font, pdf_lines.line_angle, pdf_lines.bolder = kept
    return out[0].text if len(out) > 1 else None


_head = [("second winter.", "Italic"), (" We asked them.", "Roman")]
check("the last line of a run-in heading in italics", last_line_cut(_head, (_first, "Italic")) == "second winter.", last_line_cut(_head, (_first, "Italic")))
_got = last_line_cut([("second winter ", "Bold"), ("(They asked.)", "Roman")], (_first, "Bold"))
check("... with a bracket after it", _got == "second winter", _got)
for _what, _args in (
        ("without a stop, if it is not bold", ([("second winter", "Italic"), (" We asked them.", "Roman")], (_first, "Italic"))),
        ("after a line in another font", (_head, (_first, "Bold"))),
        ("in the font of most lines of the page", (_head, (_first, "Italic"), "Italic")),
        ("far below the line before", (_head, (_first, "Italic"), "Roman", 30.0)),
        ("with its font again later in the line", ([*_head, (" Mites", "Italic"), (" too.", "Roman")], (_first, "Italic"))),
        ("a caption", ([("Figure 2.", "Italic"), (" We asked them.", "Roman")], (_first, "Italic"))),
        ("under a short line", (_head, ("Growth of the", "Italic"))),
        ("under a finished sentence", (_head, ("The people of the town went to read there twice.", "Italic"))),
        ("before a small letter", ([("second winter.", "Italic"), (" we asked them.", "Roman")], (_first, "Italic"))),
        ("under the first line of a caption", (_head, ("Figure 2. Growth of the reading of the people in the", "Italic"))),
        ("under its second line", (_head, [("Figure 2. Growth of the reading of the people in the", "Italic", 0), (_first, "Italic", 12)]))):
    _got = last_line_cut(*_args)
    check(f"... not {_what}", _got is None, _got)

_got = last_line_cut(_head, [("Figure 2. Growth of the reading of the people in the", "Italic", 0), (_first, "Italic", 40)])
check("... but one further below a caption", _got == "second winter.", _got)
_got = last_line_cut(_head, [("Figure 2. Growth of the reading of the people in the", "Italic", 0), (_first, "Italic", -400)])
check("... and one at the top of the next column", _got == "second winter.", _got)

_got = cut_of([("2.1. Mite sampling. Varroa", "Italic"), (" was seen twice.", "Roman")])
check("after a number, the text may start in the letters of the heading", _got == "2.1. Mite sampling.", _got)
for _what, _pieces in (("without a number", [("Mite sampling. Varroa", "Italic"), (" was seen twice.", "Roman")]),
                       ("before more of the heading", [("2.1. Growth, bees vs. Mites:", "Italic"), (" We saw them twice.", "Roman")])):
    _got = cut_of(_pieces, starts=False)
    check(f"... not {_what}", _got is None, _got)

# Parts of papers whose headings are set in other ways
from pdf_front import mark_first_heading  # noqa: E402
from pdf_headings import text_follows  # noqa: E402
from pdf_sections import DRAWN_RULE  # noqa: E402

_got = [text_follows(*spaced(_line, (text, "Roman", 5, 12, 10.0), _roman[1]), 0)
        for text in ("rBooks of the town were read twice by all of the people.", "hBNW rooms were seen twice by all of the people there.",
                     "books of the town were read twice by all of the people.")]
check("a text may start with a name that starts with small letters, not with a word in small letters", _got == [True, True, False], _got)

_large, _same = dict(styled=True, size=12.0, body=10.0), dict(styled=True, size=10.0, body=10.0)
_got = [drop_heading_mark(line, _large) for line in ("\u25a0 READING ROOMS", "\u25a0 Reading rooms", "(2) METHODS", "(2) Methods", "(2) READING ROOMS",
                                                      "(2) Reading rooms")]
check("before a larger line in capitals, a square and the brackets of a number are dropped",
      _got == ["READING ROOMS", "\u25a0 Reading rooms", "2 METHODS", "2 Methods", "2 READING ROOMS", "(2) Reading rooms"], _got)
_got = [drop_heading_mark(line, style) for line in ("\u25a0 READING ROOMS", "(2) METHODS") for style in (_same, dict(_large, styled=False))]
check("... not in letters as large as the text, nor in its font", _got == ["\u25a0 READING ROOMS"] * 2 + ["(2) METHODS"] * 2, _got)

_got = [DRAWN_RULE.sub("", line) for line in ("Methods " + "\u2014" * 12, "_" * 30, "Name: " + "_" * 8, "a " + "\u2014" * 12 + " b")]
check("a rule drawn with characters at the end of a line is no text", _got == ["Methods", "", "Name: " + "_" * 8, "a " + "\u2014" * 12 + " b"], _got)
_got = parts(read(page(("A made-up title", 16), ("Introduction", 12, "bold"), _text),
                  page(("Methods " + "_" * 14, 12, "bold"), _text)))
check("... after a heading", _got == {"Introduction": "introduction", "Methods": "methods"}, _got)

_key_lines = [("Keywords: reading, halls", "Roman", 90, 12, 10.0), ("The town by the hill", "Lato-Bold", 90, 24, 12.0), *_roman]


def first_marked(lines, **more):
    return [k for k, st in enumerate(mark_first_heading(*spaced(*lines, **dict(dict(page_number=1), **more)))) if st.get("first")]


_got = first_marked(_key_lines)
check("the first larger line with space over it after the keywords is the first heading of the text", _got == [1], _got)
_got = first_marked([*_key_lines, ("The halls of the town", "Lato-Bold", 90, 24, 12.0), *_roman])
check("... only the first one", _got == [1], _got)
_got = first_marked([_key_lines[0], *[("reading, halls and rooms", "Roman", 90, 12, 10.0)] * 6, *_key_lines[1:]])
check("... also after keywords of seven lines", _got == [7], _got)
_flat, _styles = spaced(_key_lines[0], ("We asked them twice.", "Roman", 90, None, 10.0), *_key_lines[1:], page_number=1)
_styles[1]["rest"] = True       # the text after a run-in heading on the same line
_got = [k for k, st in enumerate(mark_first_heading(_flat, _styles)) if st.get("first")]
check("... also after a line with a run-in heading, whose rest has no line over it", _got == [2], _got)
_got = first_marked([(*_key_lines[0][:3], None, 10.0), *_key_lines[1:]])
check("... also when the keywords are at the top of a column", _got == [1], _got)
for _what, _lines, _more in (
        ("in letters as large as the text", [_key_lines[0], (*_key_lines[1][:4], 10.0), *_roman], {}),
        ("without space over it", [_key_lines[0], (*_key_lines[1][:3], 13, 12.0), *_roman], {}),
        ("at the top of a column", [_key_lines[0], (*_key_lines[1][:3], None, 12.0), *_roman], {}),
        ("without keywords before it", [("Reading and halls", *_key_lines[0][1:]), *_key_lines[1:]], {}),
        ("after eight lines", [_key_lines[0], *[("reading, halls and rooms", "Roman", 90, 12, 10.0)] * 7, *_key_lines[1:]], {}),
        ("after a line in larger letters", [_key_lines[0], ("Reading in halls", "Lato-Bold", 90, 24, 16.0), *_key_lines[1:]], {}),
        ("after the start of a column", [_key_lines[0], ("reading and halls", "Roman", 90, None, 10.0), *_key_lines[1:]], {}),
        ("on page 2", _key_lines, dict(page_number=2))):
    _got = first_marked(_lines, **_more)
    check(f"... not {_what}", _got == [], _got)
_first_page = page(("A made-up title", 16), ("Abstract", 12, "bold"), _text, ("Keywords: reading, halls, towns and the people who live in them all the year", 10))
_low = 760 - 14 * (len(_first_page) - 1)
_got = parts(read(_first_page + page(("The town by the hill", 12, "bold"), _text, y=_low - 28), page(("Methods", 12, "bold"), _text)))
check("a heading with a name of its own after the keywords starts the text",
      _got == {"Abstract": "abstract", "The town by the hill": "other", "Methods": "methods"}, _got)

_labels = [(f"{name}: The people of the town were asked about reading.", 10) for name in ("Background", "Methods", "Results", "Conclusion")]
_first_page = page(("A made-up title", 16), *_labels, ("Keywords: reading, halls, towns and the people who live in them all the year", 10))
_low = 760 - 14 * (len(_first_page) - 1)
_got = parts(read(_first_page + page(("The town by the hill", 12, "bold"), _text, y=_low - 28), page(("The halls", 12, "bold"), _text)))
check("... also after an abstract that only its labels show", _got.get("The town by the hill") == "other", _got)

_sub_heads = [("Rooms and halls", 11, "bold"), _text, ("Visits by day", 11, "bold"), _text, ("Books read there", 11, "bold"), _text]
_got = parts(read(page(("A made-up title", 16), ("INTRODUCTION", 14, "bold"), _text),
                  page(("METHODS", 14, "bold"), _text, *_sub_heads),
                  page(("RELATED TOWNS", 14, "bold"), _text)))
check("the headings of two parts show the look of the upper level, over subheadings in another look",
      (_got.get("RELATED TOWNS"), _got.get("Visits by day")) == ("other", "methods"), _got)
_got = parts(read(page(("A made-up title", 16), _text), page(("RESULTS", 14, "bold"), _text, *_sub_heads),
                  page(("DISCUSSION", 14, "bold"), _text, ("RELATED TOWNS", 14, "bold"), _text)))
check("... in a paper without other part headings", (_got.get("RELATED TOWNS"), _got.get("Visits by day")) == ("other", "results"), _got)
_got = parts(read(page(("A made-up title", 16), _text), page(("RESULTS", 14, "bold"), _text, *_sub_heads),
                  page(("RESULTS", 14, "bold"), _text, ("RELATED TOWNS", 14, "bold"), _text)))
check("... the headings of one part do not", _got.get("RELATED TOWNS") == "results", _got)


_st = [_row("Background: Sleep is short.", "introduction"), _row("Methods: We asked them.", "introduction"),
       _row("Discussion/Conclusion: They slept badly.", "introduction"), _row("Nurses are many.", "introduction")]
mark_structured_abstract(_st)
check("a label of two names in a structured abstract", [r["part"] for r in _st[:3]] == ["abstract"] * 3, _st)

# The heading of the text right under a table is no row of the table
from pdf_lines import heading_over_text  # noqa: E402


def under_table(*lines, body=10.0):
    """heading_over_text for rows of a table and lines under them, the last one the text: (text, font, size, points down, left)."""
    made, y = [], 700.0
    for text, font, size, down, left in [("Hall 12 14", "Sans", 8.0, 12, 50)] * 3 + list(lines):
        y -= down
        made.append(at(text, y, size, x=left))
        made[-1].font = font
    return heading_over_text(made[:-1], made[-1], body)


_note, _head, _under = ("a They were asked twice", "Sans", 8.0, 12, 50), ("Reading at home", "Bold", 10.0, 24, 50), ("We asked them twice and wrote it down in a book.", "Roman", 10.0, 14, 60)
_got = [under_table(_head, _under), under_table(_note, _head, _under), under_table(_note, _head, ("and in winter", "Bold", 10.0, 12, 50), _under)]
check("the last lines of a table in a font of their own, with space over them and the text under them, are its heading", _got == [1, 1, 2], _got)
_got = [under_table(("3.2. Reading at home", *_head[1:]), _under), under_table((*_head[:3], -400, 300), (*_under[:4], 310)),
        under_table((_head[0], "Roman", 12.0, 24, 50), _under)]
check("... with a number, at the top of the next column, or in larger letters of the text's font", _got == [1, 1, 1], _got)
_got = under_table(("3.2.     Reading at home", *_head[1:]), _under)
check("... with its number set apart", _got == 1, _got)
for _what, _lines in (
        ("a row of two cells", [("Reading     At home", *_head[1:]), _under]),
        ("without space over it", [(*_head[:3], 14, 50), _under]),
        ("in the font of the text", [(_head[0], "Roman", *_head[2:]), _under]),
        ("in the font of the rows", [(_head[0], "Sans", *_head[2:]), _under]),
        ("in small letters", [(*_head[:2], 7.0, 24, 50), _under]),
        ("one that starts with a small letter", [("reading at home", *_head[1:]), _under]),
        ("a value", [("12 (4)", *_head[1:]), _under]),
        ("a finished sentence", [("Reading at home.", *_head[1:]), _under]),
        ("far over the text", [_head, (*_under[:3], 40, 60)]),
        ("beside the text", [_head, (*_under[:4], 200)]),
        ("four lines", [_head, *[("and in winter", "Bold", 10.0, 12, 50)] * 3, _under]),
        ("two lines in two fonts", [_head, ("And in winter", "Italic", 10.0, 12, 50), _under])):
    _got = under_table(*_lines)
    check(f"... not {_what}", _got == 0, _got)

_rows_of = [("Town", "Readers", "Books"), ("Hilltown", "12", "14"), ("Lakeside", "13", "15"), ("Oakfield", "16", "18"), ("Millbrook", "17", "19")]
_table_page = ([("text", 72, 760, 10, "Table 1. Readers of the towns")]
               + [("text", x, 744 - 12 * k, 8, text) for k, row in enumerate(_rows_of) for x, text in zip((72, 172, 272), row)]
               + [("text", 72, 660, 10, "Reading at home", "bold")]
               + page((["Most of the readers of Hilltown said that they read at home in the", "evening, and that they went to the hall only when it was cold."], 10), y=646))
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "p.pdf", [page(("Results", 12, "bold"), _text), _table_page, page(_text)])
    _found = read_pages_and_floats(Path(tmp) / "p.pdf", None)[1]
    _got = parts(extract_sentences(Path(tmp) / "p.pdf"))
check("... in a paper: a heading of the text, and no row of the table",
      _got.get("Reading at home") == "results" and [c["text"] for f in _found for c in f["cells"] if c["col"] == 1] == [row[0] for row in _rows_of], (_got, _found))

# the legend of a figure, line by line: text of 10 points, lines 1.2 text heights apart
from pdf_captions import is_legend, legend_open, legend_rest  # noqa: E402


def legend(*lines, title=8.0, step=1.2):
    """title_end of a figure's caption: (text, size) lines under each other; a line (text, size, x, y) stands elsewhere."""
    out, y = [at("Figure 1. The town and its library in spring.", 700, title)], 700
    for text, size, *place in lines:
        y = place[1] if place else y - step * size
        out.append(at(text, y, size, x=place[0] if place else 60))
    return title_end(out, 0, 10.0)


_after = ("The keepers of the library were asked about their work.", 10.0)
_got = legend(("The library of the town, seen from the river.", 8.8), ("The school stands beside it.", 8.8), _after)
check("a legend smaller than the text, in another size than its title, belongs to the caption", _got == 3, _got)
_got = legend(("The library of the town, seen from the river.", 10.0), _after)
check("... not lines in the size of the text", _got == 1, _got)
_got = legend(("(A) The library of the town, seen from the river.", 10.0), ("(B) The school beside it, on the same day.", 10.0))
check("... unless they start with the first panel and read like a legend", _got == 3, _got)
_got = legend(("(A) The library of the town, seen from the river.", 10.0), _after)
check("... all of them: one panel alone is no legend", _got == 1, _got)
_got = legend(("The library of the town, seen from the river.", 8.8, 90, 688), _after)
check("... nor a line in another size that starts further right", _got == 1, _got)
_got = legend(("The library of the town, seen from the river.", 8.8, 60, 680), _after)
check("... nor one with more than a text height between them", _got == 1, _got)
_cut = [("Guests of the library in the spring, in 10", 8.0), ("3", 5.0, 270, 694), (" of them, and what they read there", 8.0, 275, 690.4),
        ("on that day and on the day after it.", 8.0, 60, 680.8)]
_got = legend(*_cut, _after)
check("a raised number does not end a legend, nor the rest of its line", _got == 5, _got)
_got = legend(_cut[0], _cut[1], ("on that day and on the day after it.", 8.0, 60, 676), _after)
check("... the next line is as near to the whole line, not to the number", _got == 4, _got)
_got = legend(("The school stands beside it.", 8.0), ("Figure 2. The mill by the river.", 8.0), ("It was built later.", 8.0))
check("another caption right below ends a legend", _got == 2, _got)
_plain_legend = [("Mean number of guests in each month of the year.", 10.0), ("Error bars show the spread between the years.", 10.0)]
_got = legend(*_plain_legend, title=10.0)
check("a legend in the size of the text is one when it says what legends say", _got == 3, _got)
_got = legend(_plain_legend[0], _after, title=10.0)
check("... else the caption is its first line", _got == 1, _got)
check("what legends say: a scale bar, a mean with its spread, stars, two panels",
      [is_legend(t) for t in ("Scale bar, 2 m.", "Values are means \u00b1 SD.", "*p < 0.05.", "(A) Oaks. (B) Elms.",
                              "(A) Oaks.", "The bar was near the library.", "The mean age was 40 years.")]
      == [True] * 4 + [False] * 3)

_page = [at("Figure 1. The town and its library in spring.", 100, 10.0), at("(A) The library. (B) The school, on the day", 88, 10.0),
         at("Doe et al. Page 4", 30, 8.0)]
_words = at("The people of both towns were asked what they thought of it.", 600)
_heads = lambda text: text.startswith("Doe et al.")
_figure = {"at": 0, "end": 2}
check("a legend that is all its page has may go on", legend_open(_page, _figure, _heads))
check("... not with text over it", not legend_open([_words] + _page, {"at": 1, "end": 3}, _heads))
check("... or after it", not legend_open(_page[:2] + [_words], _figure, _heads))
_top = [at("Doe et al. Page 5", 800, 8.0), at("after the fair, when it was closed.", 760, 10.0), at("(C) The mill by the river.", 748, 10.0)]


def _rest(top, last="(A) The library. (B) The school, on the day", text="It was a warm spring."):
    return list(legend_rest("Figure 1. The town. (A) The library. (B) The school.", at(last, 88), text, top, 10.0, _heads))


check("its rest stands at the top of the next page", _rest(_top) == [1, 2], _rest(_top))
check("... not when its last sentence ended", _rest(_top, last="(B) The school on that day.") == [], _rest(_top, last="(B) The school on that day."))
_got = _rest(_top[:1] + [at("(C) The mill by the river.", 760)], last="(B) The school on that day.")
check("... unless the next panel follows", _got == [1], _got)
_got = list(legend_rest("Figure 1. The town in spring.", at("The town in spring.", 88), "It was a warm spring.",
                        [at("(C) The mill by the river.", 760)], 10.0, _heads))
check("... of a text that reads like a legend", _got == [], _got)
_got = _rest(_top, text="The keepers were asked about the visitors who came")
check("... nor when the running text stopped within a sentence", _got == [], _got)
_got = _rest([at("after the fair, when it was closed.", 760, 12.0)])
check("... nor in another size", _got == [], _got)
_got = _rest([at("Figure 2. The mill by the river.", 760)])
check("... nor when another caption starts there", _got == [], _got)
_rows = read(page(("Introduction", 12, "bold"), _text), page(("References", 12, "bold"), (_refs, 10)),
             page((["Figure 1. The town in spring.", "(A) The library. (B) The school, on the day"], 10), y=100),
             page((["after the fair, when it was closed for the", "summer."], 10)))
_got = [(r["part"], r["sentence"]) for r in _rows if "after the fair" in r["sentence"]]
check("... in a paper, after its references: one sentence of the figure",
      _got == [("tables_figures", "(B) The school, on the day after the fair, when it was closed for the summer.")], _got)
_legend_pages = [page((["Figure 1. The town in spring.", "(A) The library. (B) The school, on the day"], 10), y=100),
                 page((["after the fair, when it was closed, and the", "garden behind it with the"], 10), y=100),
                 page((["old oaks of the town."], 10))]
_rows = read(page(("Introduction", 12, "bold"), _text), page(("References", 12, "bold"), (_refs, 10)), *_legend_pages)
_got = [(r["part"], r["sentence"]) for r in _rows if "old oaks" in r["sentence"]]
check("... and over two pages more", _got == [("tables_figures", "(B) The school, on the day after the fair, when it was "
                                               "closed, and the garden behind it with the old oaks of the town.")], _got)
_rows = read(page(("Introduction", 12, "bold"), _text, (["The keepers were asked about the visitors who"], 10)), _legend_pages[0],
             page((["came to the library after the fair in the"], 10), _text))
_got = [r["part"] for r in _rows if "after the fair" in r["sentence"]]
check("... but not running text that goes on after the page of the figure", _got == ["introduction"], _got)

_columns = page(("Introduction", 12, "bold")) + [("text", x, 730 - 11 * i, 8, t) for x, column in (
    (312, RIGHT[:2] + ["The keepers were asked about the visitors who"]), (72, LEFT[:2] + ["Left three: then it ends."])) for i, t in enumerate(column)]
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "p.pdf", [_columns, _legend_pages[0], page((["came to the library after the fair in the"], 10), _text)])
    _rows = extract_sentences(Path(tmp) / "p.pdf", pdf_reading={"reading_order": True})
_got = [r["part"] for r in _rows if "after the fair" in r["sentence"]]
check("... where the end of the text is that of the reading order (the last column, not the last line of the file)",
      _got == ["introduction"], _got)

# small letters around a drawing of 200 x 100 points
_drawing = [("rect", 100, 560, 200, 100)] + page(("Figure 1. Guests of the library", 8), y=520) + page((BODY, 10), y=480)


def _around(*lines, inside=(("text", 180, 600, 7, "Guests"),)):
    """The parts of the lines around the drawing, which has the text `inside`."""
    rows = read(page(("Introduction", 12, "bold"), _text), page(("Results", 12, "bold"), (BODY, 10), y=790) + _drawing + list(inside) + list(lines))
    return [next((r["part"] for r in rows if line[4] in r["sentence"]), None) for line in lines]


_got = _around(("text", 170, 545, 7, "Month of visit"), ("text", 82, 610, 7, "B"))
check("names of axes and panels just outside a drawing are the figure's", _got == ["tables_figures"] * 2, _got)
_got = _around(("text", 170, 545, 10, "Month of visit"), ("text", 340, 610, 7, "Oaks"))
check("... not in the size of the text, or further away", "tables_figures" not in _got, _got)
_got = _around(("text", 170, 545, 7, "Month of visit"), inside=())
check("... nor when the drawing has no text", "tables_figures" not in _got, _got)
_got = _around(("text", 170, 545, 7, "Funding"))
check("... nor a common heading", _got != ["tables_figures"], _got)
_sheets = [page((BODY, 10), y=790) + (_drawing + [("text", 180, 600, 7, "Guests")] if k == 1 else []) + [("text", 170, 545, 7, "Town Reports")]
           for k in range(4)]
_got = [r["part"] for r in read(*_sheets) if "Town Reports" in r["sentence"]]
check("... nor a line that all pages have", _got == [], _got)
_got = _around(("text", 105, 545, 7, "Guests came from the town and from the villages near it."))
check("... nor a line as long as running text", _got != ["tables_figures"], _got)
check("headings of the back matter: names of two publishers",
      [common_part(t) for t in ("Associated Content", "Additional file", "Additional files", "Supplementary files", "Additional analyses")]
      == ["back_matter"] * 4 + [None])

# Lines that are set like headings and are none
from pdf_sections import is_role  # noqa: E402


def none(line, page_number=5, part="results", section="Visits"):
    return no_heading(line, line, part, section, False, page=page_number)


for _line in ("Contents lists available at BookDirect", "Access this article online", "Check for updates", "MORE ONLINE", "E-ISSN: 1234-5678", "PLOS ONE", "Hindawi",
              "Figure 2 continued on next page", "J Town Read. 2024;12(3):45-52", "Hall et al. Town Reading (2021) 10:199", "Town Reading 2023; 36: e102"):
    check(f"a line that journals print is no heading: {_line}", none(_line) is True)
for _line in ("Check for updates of the lists", "More online visits", "Figure 2", "Visits in 2024: 12 halls", "Visits of 2024, 12: early ones", "Code 12024; 5: 3 halls", "Visits from 2019 to 2024", "Hall et al. (2021)"):
    check(f"... but this may be one: {_line}", none(_line) is False)
_types = ("Research Article", "ORIGINAL ARTICLE", "TYPE Original Research", "Brief Report", "Review")
check("the type of an article is no heading on page 1", [none(x, 1) for x in _types] == [True] * 5)
check("... but may be one later", [none(x) for x in _types] == [False] * 5)
check("... and other titles on page 1 too", [none(x, 1) for x in ("Research questions", "Original reading", "Report on visits")] == [False] * 3)

for _line in ("R = a + b", "Rate of reading = N / T", "X \u2264 Y", "\u2211 x (12)", "N (7)", "R visit (3)",
              "Ab C(t)", "C(t) +", "Visits (t) \u2212", "2 + b"):
    check(f"a formula is no heading: {_line}", none(_line) is True)
for _line in ("Adults (n = 40)", "Halls in towns (N = 1,250)", "Reading time = visits", "Visit halls (3)", "Visits (3) in winter",
              "Halls (UK)", "Aim (b)", "Visits + halls", "Ab C"):
    check(f"... but this may be one: {_line}", none(_line) is False)

for _line in ("The visits to the hall (both early", "Visits to the hall,", "Visits to the hall and/", "Oaks, elms \u00b7", "Satisfied 12 40.5", "Stage 2 1.40 (1.10\u20131.80)",
              "Visits 12 (40%)", "Visits (12) 40", "We counted the visits. Most people came in winter"):
    check(f"a part of a sentence or of a table is no heading: {_line}", none(_line) is True)
for _line in ("Visits (winter)", "b) Visits", "Study 2", "Visits in 2024", "Visits to St. Mary Hall", "Visits with Prof. Reader", "3.2. Visits to the hall"):
    check(f"... but this may be one: {_line}", none(_line) is False)
check("a common heading stays one", [none("Results"), none("Funding", 1)] == [False] * 2)

_roles = ("Conceptualization:", "Data curation: A. Reader", "Writing \u2013 review & editing:", "Supervision", "Study concept and design:",
          "Acquisition of data:", "Obtained funding:", "Critical revision of the manuscript:")
_got = [is_role(x, "back_matter", "Author contributions") for x in _roles]
check("the roles in the statement of contributions", _got == [True] * len(_roles), _got)
_got = [is_role("Software:", "back_matter", x) for x in ("CRediT authorship statement", "Contributorship", "Funding")]
check("... under each name of it, not in another statement", _got == [True, True, False], _got)
check("... nor in the body", is_role("Software:", "methods", "Contributions of the towns") is False)
_got = [is_role(x, "back_matter", "Author contributions") for x in ("Funding", "Software availability", "Additional contributions:", "Supervision of visits")]
check("... nor another heading", _got == [False] * 4, _got)


def of_page(*lines, first=_text):
    """The rows of page 2: its lines are (text, size, font), under "Discussion"."""
    rows = read(page(("Introduction", 14, "bold"), first), page(("Discussion", 14, "bold"), (BODY, 10), *lines))
    return [(r["sentence"], r["section"], r["is_heading"]) for r in rows if r["page"] == 2 and r["sentence"] not in BODY]


_got = of_page(("Author contributions", 12, "bold"), ("Data curation: A. Reader", 10, "bold"), ("Supervision: B. Reader", 10, "bold"))
check("a role is a row of the statement of contributions, in a paper",
      _got[-3:] == [("Author contributions", "Author contributions", True), ("Data curation: A. Reader", "Author contributions", False),
                    ("Supervision: B. Reader", "Author contributions", False)], _got)
_rows = read(page(("Introduction", 14, "bold"), _text), page(("Author contributions", 14, "bold")) + [run_in(72, 730, "Data curation:", " A. Reader and")]
             + [("text", 72, 716, 10, "B. Reader of the town."), run_in(72, 702, "Supervision:", " B. Reader.")])
_got = [(r["sentence"], r["section"], r["is_heading"]) for r in _rows if r["page"] == 2]
check("... with the names after it", _got == [(x, "Author contributions", x == "Author contributions") for x in (
    "Author contributions", "Data curation: A. Reader and B. Reader of the town.", "Supervision: B. Reader.")], _got)


def last_parts(head):
    """The parts of the rows of a heading on page 2 of 2, after the Discussion."""
    rows = read(page(("Discussion", 14, "bold"), _text), page(("They read at home and in the hall.", 10), (head, 14, "bold"), ("The town has a list of them.", 10)))
    return [r["part"] for r in rows if r["page"] == 2 and r["sentence"].replace("\u2019", "'") == head and r["is_heading"]]


for _head in ("Affiliations", "Author affiliations", "Authors' affiliations", "ARTICLE INFORMATION", "ORCID iDs", "Twitter", "Contributors",
              "Author's note", "Financial support and sponsorship", "Ethics Committee Approval", "Peer-review"):
    _got = last_parts(_head)
    check(f"a name of the back matter near the end: {_head}", _got == ["back_matter"], _got)
_got = [last_parts(x) for x in ("Contributors to reading", "Twitter in towns")]
check("... not as a part of another heading", _got == [["discussion"]] * 2, _got)
_rows = read(page(("Reading in Hilltown", 16, "bold"), ("Article information", 12, "bold"), ("Methods", 14, "bold"), _text),
             page(("Contributors", 14, "bold"), ("Most of them came from the town.", 10)), page(("They read at home and in the hall.", 10)),
             page(("The hall is open in winter.", 10)))
_got = [(r["sentence"], r["part"]) for r in _rows if r["sentence"] in ("Article information", "Contributors")]
check("... nor in the first half of the paper", "back_matter" not in [x for _, x in _got] and len(_got) == 2, _got)
_got = [r["part"] for r in read(page(("Discussion", 14, "bold"), _text, ("Contributors", 14, "bold"), (BODY, 10))) if r["sentence"] == "Contributors"]
check("... nor in a paper of one page", _got == ["discussion"], _got)
_rows = read(page(("Introduction", 14, "bold"), _text), page(("Results", 14, "bold"), ("They read at home and in the hall.", 10), ("Peer-review", 12, "bold"),
             ("The town read it.", 10), ("Visits in winter", 12, "bold"), ("Most of them came.", 10), ("Discussion", 14, "bold"), (BODY, 10)))
_got = [(r["sentence"], r["part"]) for r in _rows if r["page"] == 2][2:6]
check("... inside the Results it is a note, and they go on at the next heading",
      _got == [("Peer-review", "back_matter"), ("The town read it.", "back_matter"), ("Visits in winter", "results"), ("Most of them came.", "results")], _got)
_rows = read(page(("Discussion", 14, "bold"), _text), page(_text) + [run_in(72, 640, "Contributors:", " A. Reader read the reports of the town.")])
_got = [r["part"] for r in _rows if "A. Reader" in r["sentence"]]
check("a run-in name of the back matter near the end", _got == ["back_matter"], _got)

_got = of_page(("Visits to the hall", 12, "bold"), ("R = a + b", 12, "bold"), ("Most of them went there in the evening.", 10))
check("a formula does not change the section, in a paper",
      _got[-3:] == [("Visits to the hall", "Visits to the hall", True), ("R = a + b", "Visits to the hall", False),
                    ("Most of them went there in the evening.", "Visits to the hall", False)], _got)
_rows = [r for r in read(page(("OPEN ACCESS", 12, "bold"), ("Reading in Hilltown", 16, "bold"), ("Introduction", 14, "bold"), _text),
                         page(("Funding", 14, "bold"), ("The town paid.", 10), ("Open access", 14, "bold"), (BODY, 10)))
         if r["sentence"].lower() == "open access"]
check("the label of page 1 is no heading, one over a text at the end is", [(r["page"], r["is_heading"]) for r in _rows] == [(1, False), (2, True)], _rows)

_sans = [("Visits to the hall", "Sans", 40, 24, 9.0), ("in winter", "Sans", 150, 12, 9.0)]
_got = spaced_heading(*spaced(*_sans, *_roman), 0)
check("a heading over two lines may measure a little smaller in another font", _got == 2, _got)
for _what, _lines in (("in the font of the text", [(text, "Roman-Italic", *rest) for text, _, *rest in _sans]),
                      ("a quotation with a sentence that ends inside", [("Did you go? We never", *_sans[0][1:]), _sans[1]]),
                      ("a quotation with a sentence that ends in it", [("They said no. We", *_sans[0][1:]), _sans[1]]),
                      ("a quotation with a word put in", [("Visits to it [the hall]", *_sans[0][1:]), _sans[1]]),
                      ("much smaller", [(*x[:3], above, 7.9) for x, above in zip(_sans, (22, 10))])):
    _got = spaced_heading(*spaced(*_lines, *_roman), 0)
    check(f"... not {_what}", _got == 0, _got)
_got = spaced_heading(*spaced(*_sans, (_roman[0][0], None, *_roman[0][2:]), _roman[1]), 0)
check("... also over a line in several fonts", _got == 2, _got)
_got = spaced_heading(*spaced(("a. visits to the hall", *_two[0][1:]), _two[1], *_roman), 0)
check("a heading over two lines may start with a small letter", _got == 2, _got)

# Run-in headings ("Sample. We asked ...") show that the large headings are the parts
from pdf_headings import part_heading_lines, top_level_look  # noqa: E402

_LARGE, _SMALL, _PLAIN = ("Bold", 14.0), ("Bold", 10.0), ("Roman", 10.0)


def _levels(*lines):
    """top_level_look of lines: (text, "large" / "small" / "run-in" / ""), three to a page."""
    flat, styles = [], []
    for text, kind in lines:
        flat.append((1 + len(flat) // 3, text))
        key = {"large": _LARGE, "small": _SMALL}.get(kind, _PLAIN)
        styles.append(dict(key=key, size=key[1], body=10.0, styled=kind in ("large", "small"), firm=True, room=200, lead=None,
                           run_in=kind == "run-in"))
    return top_level_look(flat, styles, part_heading_lines(flat, styles))


_line = ("People were asked about the library.", "")
_runs = [("Guests. We asked all of them.", "run-in"), ("Halls. We saw four.", "run-in"), ("Trees. We counted them.", "run-in")]
_paper = lambda runs, *more: [("Introduction", "large"), _line, _line, ("Methods", "large"), *runs, *more, ("Results", "large"), _line, _line,  # noqa: E731
                              ("Discussion", "large"), _line, _line]
check("three run-in headings are a lower level", _levels(*_paper(_runs)) == (_LARGE, False), _levels(*_paper(_runs)))
check("... two are not enough", _levels(*_paper(_runs[:2] + [_line])) is None)
check("... and smaller headings count with them",
      _levels(*_paper(_runs[:2] + [("Trees of the town", "small"), _line])) == (_LARGE, False))
check("... but not one with the name of a part", _levels(*_paper(_runs[:2] + [("Results.", "run-in")])) is None)
_got = _levels(*_paper([_line] * 3)[:-2], *_runs)
check("... also under Discussion", _got == (_LARGE, False), _got)
_got = _levels(*_paper([_line] * 3)[:-2], *[("Funding", "large"), *_runs])
check("... nor what is under another heading than those of the body", _got is None, _got)
_got = _levels(*_paper(_runs + [("Paths of the guests", "large"), _line]))
check("... nor when a heading in the look of the parts stands under Methods", _got is None, _got)
_got = _levels(("Introduction", "large"), _line, ("Halls of the past", "large"), _line, *_paper(_runs)[3:])
check("... under Introduction it may be a part", _got == (_LARGE, False), _got)
_got = _levels(("Introduction", "large"), _line, _line, ("Halls of the past", "large"), _line, _line, *_paper(_runs)[3:])
check("... also in the middle of a page", _got == (_LARGE, False), _got)
_got = _levels(*_paper(_runs + [("Halls", "large"), _line]))
check("... under Methods, one word may be a label", _got == (_LARGE, False), _got)
# ... a paper with chapters by topic between its Methods and its Conclusion
_topics = [(f"{x} of the town", "large") for x in ("Halls", "Trees", "Books", "Paths")]
_essay = lambda topics, end="Conclusion", first="Methods", more=(): _levels(  # noqa: E731
    ("Introduction", "large"), _line, _line, (first, "large"), _line, _line,
    *[x for t in topics for x in (t, _line, _line)], *more, (end, "large"), _line, _line)
_got = [_essay(_topics[:3]), _essay(_topics[:2])]
check("three headings we do not know between Methods and Conclusion are chapters", _got == [(_LARGE, False), None], _got)
_got = [_essay(_topics, more=[("Our findings", "")]), _essay(_topics[:3] + [("Results", "large")]), _essay(_topics, end="Discussion")]
check("... not in a paper with a heading for its results or its discussion", _got == [None] * 3, _got)
_got = [_essay(_topics, end="Ethics and reading"), _essay(_topics, first="Background")]
check("... nor without a conclusion (a protocol) or without methods", _got == [None] * 2, _got)
_got = _essay(_topics, first="Sources and methods")
check("... the methods may have another name", _got == (_LARGE, False), _got)
_got = _essay([*_topics[:2], ("and of the villages", "large")])
check("... the second line of a heading is not one more", _got is None, _got)


def _run_ins(*names):
    """Paragraphs with a run-in heading in bold letters on their first line."""
    out = []
    for k, name in enumerate(names):
        out += [("text", 72, 740 - 42 * k, 10, name, "bold"), ("text", 120, 740 - 42 * k, 10, "We asked the people of the town and wrote it down in")]
        out += [("text", 72, 726 - 42 * k, 10, "a book, and later we counted the pages of the book again.")]
    return out


_starts = [page(("A made-up title", 16), _text, ("Introduction", 12, "bold"), _text),
           page(_text, ("Halls of the past", 14, "bold"), _text), page(("Methods", 14, "bold"), y=770)]
_ends = page(("Results", 14, "bold"), _text, ("Discussion", 14, "bold"), _text)
for _names, _want in ((("Guests.", "Halls.", "Trees."), "other"), (("Guests.", "Halls."), "introduction")):
    _rows = read(*_starts[:2], _starts[2] + _run_ins(*_names), _ends)
    _got = parts(_rows).get("Halls of the past")
    check(f"a heading we do not know, in a paper with {len(_names)} run-in headings", _got == _want, parts(_rows))

# A reference list before the Methods (Nature), or after the first of two texts
from pdf_sections import early_references, legend_pages, reference_entries, small_print_between  # noqa: E402


def _entry(k):
    return f"{k}. Doe, A. & Roe, B. Made-up J. {k}, 12 ({1980 + k})."


_lines = lambda *lines: [(1, text) for text in lines]  # noqa: E731
_list = [_entry(k) for k in range(1, 13)]
_flat = _lines("Introduction", "Text.", *_list, "Methods", "Text.")
check("a list without a heading before a part of the body", early_references(_flat) == {2: (14, 12)}, early_references(_flat))
_flat = _lines("Introduction", "Text.", *_list, *["A line of the publisher."] * 35, _entry(13), "Methods", "Text.")
check("... to its last entry, also after a note of the publisher", early_references(_flat) == {2: (50, 13)}, early_references(_flat))
_flat = _lines("Introduction", "Text.", "References", *_list[:5], "Methods", "Text.")
check("... with its heading, five entries are enough", early_references(_flat) == {2: (8, 5)}, early_references(_flat))
_flat = _lines("Introduction", "Text.", *_list[:9], "Methods", "Text.")
check("... without one, nine are not (statements with citations)", early_references(_flat) == {}, early_references(_flat))
_flat = _lines("Methods", "Text.", "Introduction", "Text.", *_list, "Methods", "Text.")
check("... nor a list before a part that the paper has had", early_references(_flat) == {}, early_references(_flat))
_flat = _lines("Methods", "Text.", *_list, "introduction", _entry(13))
check("... nor one with the end of a cited title in it, in small letters", early_references(_flat) == {}, early_references(_flat))
_flat = _lines("Introduction", "Text.", *_list, "Funding", "Text.")
check("... nor one before the back matter", early_references(_flat) == {}, early_references(_flat))
_flat = _lines(*_list, *["A line of the publisher."] * 35, *[_entry(k) for k in range(13, 16)])
check("entries of a list may be further apart when asked for",
      [len(reference_entries(_flat, -1, apart=n)) for n in (15, 40)] == [12, 15],
      [len(reference_entries(_flat, -1, apart=n)) for n in (15, 40)])
_flat = _lines(*_list[:2], *["A line of the publisher."] * 35, *_list[2:])
check("... once three of them stand together", reference_entries(_flat, -1, apart=40) == [], reference_entries(_flat, -1, apart=40))
_flat = _lines(*[_entry(k) for k in range(13, 20)])
check("a list that goes on counting", (reference_entries(_flat, -1), len(reference_entries(_flat, -1, numbered_from=13))) == ([], 7),
      reference_entries(_flat, -1, numbered_from=13))
check("... only up to the line asked for", reference_entries(_flat, -1, before=4, numbered_from=13) == [], reference_entries(_flat, -1, 4, 13))

_guests = (["The keepers were asked in the spring about the visitors, and the", "answers were written down."], 10)
_early = [page(("Introduction", 12, "bold"), _text), page((_list, 8), y=760), page(("Methods", 12, "bold"), _guests),
          page(("Discussion", 12, "bold"), _text), page(([_entry(k) for k in range(13, 20)], 8))]
_part_of = lambda rows, words: [r["part"] for r in rows if words in r["sentence"]]  # noqa: E731
_rows = read(*_early)
check("such a list is references, and the Methods after it are methods",
      set(_part_of(_rows, "Made-up J. 5,") + _part_of(_rows, "Made-up J. 15,")) == {"references"}
      and _part_of(_rows, "The keepers") == ["methods"], [(r["part"], r["sentence"][:40]) for r in _rows])
_rows = read(_early[0], page(("References", 12, "bold"), (_list[:6], 8)), *_early[2:4])
check("... also with a heading", _part_of(_rows, "Made-up J. 5,") == ["references"] and _part_of(_rows, "The keepers") == ["methods"]
      and [r["is_heading"] for r in _rows if r["sentence"] == "References"] == [True], [(r["part"], r["sentence"][:40]) for r in _rows])

# Small print inside a sentence
_FULL, _LITTLE = dict(size=10.0, body=10.0, styled=False), dict(size=8.0, body=10.0, styled=False)
_top = dict(_FULL, above=None)
_before, _after = "The keepers were asked about the visitors who", "came to the library after the fair in the town."


def _between(first=(1, _before, _FULL), pieces=((1, "1 The library of the old town.", _LITTLE),), last=(1, _after, _top)):
    rows = [first, *pieces, last]
    return small_print_between([(p, t) for p, t, _ in rows], [st for _, _, st in rows])


check("a footnote inside a sentence", _between() == {1: 2}, _between())
_got = _between(pieces=((1, "1 The library of", _LITTLE), (1, "the old town.", _LITTLE)), last=(2, _after, _top))
check("... of two lines, before the next page", _got == {1: 3}, _got)
_got = _between(last=(2, _after, dict(_FULL, above=3.0)))
check("... which may have a running head", _got == {1: 2}, _got)
for _name, _changed in (
        ("that goes on over the page", dict(pieces=((1, "1 The library of the old town", _LITTLE), (2, "and of the new one, closed on Sundays.", _LITTLE)),
                                            last=(2, _after, _top))),
        ("on the next page only", dict(pieces=((2, "1 The library of the old town.", _LITTLE),), last=(2, _after, _top))),
        ("after a heading", dict(first=(1, _before, dict(_FULL, styled=True)))),
        ("after a short line", dict(first=(1, "asked about", _FULL))),
        ("before a short line", dict(last=(1, "came to the fair.", _top))),
        ("after a sentence that ended", dict(first=(1, "The keepers were asked about the visitors.", _FULL))),
        ("before a capital letter", dict(last=(1, "They came to the library after the fair.", _top))),
        ("in the middle of a column", dict(last=(1, _after, dict(_FULL, above=3.0)))),
        ("of a few letters (a formula)", dict(pieces=((1, "i = 1", _LITTLE),)))):
    check(f"... not {_name}", _between(**_changed) == {}, _between(**_changed))
_got = small_print_between([(1, _before), (1, "1 The library of the old town.")], [_FULL, _LITTLE])
check("... nor at the end of the paper", _got == {}, _got)

_foot = [("text", 72, 60, 7, "1 The library of the old town, closed on Sundays.")]
_rows = read(page(("Introduction", 12, "bold"), _text), page(("Methods", 12, "bold"), _guests, ([_before], 10)) + _foot,
             page(([_after], 10), _text))
_got = [r["sentence"] for r in _rows if "asked about" in r["sentence"] or "closed on" in r["sentence"]]
check("in a paper the sentence is whole, and the footnote is after or before it",
      sorted(_got) == ["1 The library of the old town, closed on Sundays.", _before + " " + _after], _got)
_rows = read(page(("Introduction", 12, "bold"), _text), page(("Methods", 12, "bold"), _guests, ([_before], 10))
             + [("text", 72, 60, 7, "Funding: The study was paid for by the town.")], page(([_after], 10), _text))
_got = [(r["part"], r["sentence"]) for r in _rows if "asked about" in r["sentence"] or "paid for" in r["sentence"]]
check("... a statement there keeps its part, and the sentence its own",
      sorted(p for p, _ in _got) == ["back_matter", "methods"] and ("methods", _before + " " + _after) in _got, _got)

# ... the authors' addresses are not text of the part around them
from pdf_sections import address_pieces  # noqa: E402
_homes = ["1 Department of Reading, University of Oldtown, Oldtown.", "2 Institute for Halls, Newtown.", "Mary Smith, mary@example.org"]
_flats = lambda *rows: ([(p, t) for p, t, _ in rows], [st for _, _, st in rows])  # noqa: E731
_got = address_pieces(*_flats((1, _before, _FULL), *((1, t, _LITTLE) for t in _homes), (1, _after, _top)))
check("the authors' addresses in small print on page 1", _got == {1: 4}, _got)
for _name, _lines in (("in the size of the running text", [(1, t, _FULL) for t in _homes]), ("on page 2", [(2, t, _LITTLE) for t in _homes]),
                      ("with one institution", [(1, t, _LITTLE) for t in _homes[1:]])):
    _got = address_pieces(*_flats((1, _before, _FULL), *_lines))
    check(f"... not lines {_name}", _got == {}, _got)
_got = [address_pieces(*_flats(*((1, t, _LITTLE) for t in (*_homes, name, "The library was closed.")))) for name in ("Abstract", "Funding: The town paid.", "The town")]
check("... up to the name of a part or a statement", _got == [{0: 3}, {0: 3}, {0: 5}], _got)

_rows = read(page(("Introduction", 12, "bold"), ([_before], 10)) + [("text", 72, 90 - 10 * k, 7, t) for k, t in enumerate(_homes)])
check("... the sentence above them is kept when the paper ends with them",
      _part_of(_rows, _before) == ["introduction"] and _part_of(_rows, "Oldtown") == ["unknown"], _rows)
# on a page of two columns: the addresses stand at the foot of the first (under "Introduction" without a
# number, notes_to_title_page moves such lines)
_side = ["Most people of the town went there with", "their children, and the keepers of the", "library knew them all by their names."] * 5
_small = [("text", 60, 120 - 10 * k, 7, t) for k, t in enumerate(_homes[:2])]


def _columns(goes_on, small=_small, heading="1. Introduction"):
    left = [("text", 60, 700, 12, heading, "bold")] + [("text", 60, 684 - 13 * k, 10, t) for k, t in enumerate(_side + [_before])]
    right = [("text", 320, 700 - 13 * k, 10, t) for k, t in enumerate([goes_on, *_side])]
    return read([("text", 60, 740, 16, "A made-up title")] + left + small + right, page(("Methods", 12, "bold"), _guests))


_short = "came to the library after the fair."
_rows = _columns(_short)
_places = [[k for k, r in enumerate(_rows) if words in r["sentence"]] for words in ("Oldtown", _before)]
check("addresses at the foot of a column of the introduction have no part",
      _part_of(_rows, "Newtown") == ["unknown"] and _part_of(_rows, "University") == ["unknown"], _rows)
check("... and the sentence that they interrupt is whole, after them",
      _part_of(_rows, _before + " " + _short) == ["introduction"] and _places[0][0] < _places[1][0], _rows)
check("... no mark of them is left in the rows", not [r for r in _rows if "address" in r], _rows[:1])
_rows = _columns("Reading rooms and their keepers")
check("... it does not go on with a line that starts with a capital letter, such as a title",
      [r["sentence"] for r in _rows if _before in r["sentence"]] == [_before] and _part_of(_rows, "Reading rooms") == ["introduction"], _rows)
_rows = _columns(_short, _small + [("text", 60, 100, 7, "Funding: The study was paid for by the town.")])
check("... and a statement below them is back matter",
      _part_of(_rows, "paid for") == ["back_matter"] and _part_of(_rows, "University") == ["unknown"]
      and _part_of(_rows, _before + " " + _short) == ["introduction"], _rows)
_sums = ["Abstract: We asked the people of the town about", "the library. Most of them went there often. They", "liked the books. The keepers liked them all."]
_rows = read([("text", 60, 740, 16, "A made-up title")] + [("text", 60, 710 - 12 * k, 9, t, "bold") for k, t in enumerate(_sums)]
             + [("text", 60, 660, 9, "Keywords: library, town", "bold")]
             + [("text", 60, 610 - 13 * k, 10, t) for k, t in enumerate(_side + [_before])] + _small
             + [("text", 320, 610 - 13 * k, 10, t) for k, t in enumerate([_short, *_side])], page(("Methods", 12, "bold"), _guests))
check("... nor have they one in an introduction without a heading",
      [_part_of(_rows, words) for words in ("University", _before, _short)] == [["unknown"], ["introduction"], ["introduction"]], [(r["part"], r["sentence"][:50]) for r in _rows])
from pdf_front import mark_unheaded_introduction  # noqa: E402
_marked = [dict(part=part, page=1, is_heading=False, sentence=text, **more) for part, text, more in (
    ("abstract", "We counted halls.", {}), ("unknown", _homes[0], dict(address=True)), ("unknown", _before + " " + _after, {}), ("methods", "We asked.", {}))]
mark_unheaded_introduction(_marked)
check("... also when their mark is all that shows it", [r["part"] for r in _marked] == ["abstract", "unknown", "introduction", "methods"], _marked)

# Names of the back matter in the second half of the paper
_halves = lambda name: (page(("Introduction", 12, "bold"), _text, (name, 12, "bold"), _guests), page(("Methods", 12, "bold"), _text),  # noqa: E731
                        page(("Discussion", 12, "bold"), _text), page((name, 12, "bold"), (["They live in the old town."], 10)))
for _name in ("Author Information", "Authors' information", "Corresponding Author", "Corresponding authors", "Notes"):
    _rows = read(*_halves(_name))
    _got = _part_of(_rows, "The keepers") + _part_of(_rows, "They live")
    check(f"the heading '{_name}' starts the back matter after the discussion, in the first half a section", _got == ["other", "back_matter"], _got)
_got = _part_of(read(*_halves("NOTES")), "They live")
check("... also in capital letters", _got == ["back_matter"], _got)
for _name in ("Note", "Notes:"):
    _got = _part_of(read(*_halves(_name)), "They live")
    check(f"... not '{_name}', a remark in the text", _got == ["discussion"], _got)

# An entry of a reference list is no numbered heading
from pdf_headings import chain_candidate, is_entry, numbered_heading  # noqa: E402
_entries = ("Smith J, et al. Halls of the town", "Y. Smith, Y. Brown, and M. Green", "Smith, Y., Brown, M., and Green, T. Halls", "Smith Y, Brown MA. Halls")
_got = [(is_entry(t), numbered_heading("1. " + t, None), chain_candidate("1. " + t)) for t in _entries]
check("entries of a reference list are no headings", _got == [(True, None, None)] * 4, _got)
_got = [is_entry(t) for t in ("Phase I, Phase II, and Phase III visits", "Group A, Group B", "Smith J, Smith K, Brown M. Halls")]
check("... the same word with two letters is no two authors", _got == [False, False, True], _got)
_titles = ("Methods", "Halls, gardens, and the town", "The \u201cold town\u201d, and what came after", "Letters of J. Smith, a keeper", "Tea AB, a drink")
_got = [(is_entry(t), numbered_heading("1. " + t, None) is not None, chain_candidate("1. " + t) is not None) for t in _titles]
check("... a heading with quotation marks, commas or one name is", _got == [(False, True, True)] * 5, _got)

# An accent of its own and its letter are one character
from sentences import _tidy, plain_letters  # noqa: E402
_got = [_tidy("Jose\u0301 Garci\u0301a in Go\u0308ttingen"), plain_letters("Zu\u0308rich"), _tidy("x\u0304 = 2")]
check("letters and accents are joined", _got == ["Jos\u00e9 Garc\u00eda in G\u00f6ttingen", "Z\u00fcrich", "x\u0304 = 2"], _got)

# Pages after a figure whose legend goes on
_floats = [dict(kind="figure", page=3, label="Figure 1"), dict(kind="table", page=5, label="Table 1"), dict(kind="figure", page=6, label=None)]
_flat = [(1, "Text."), (2, "Text."), (3, "Text."), (4, "Text."), (5, "Text."), (6, "Text.")]
_got = legend_pages(_flat, _floats)
check("the pages of a figure and after it", _got == {k: ("Figure 1", 3) for k in (3, 4, 5, 6)}, _got)
_got = legend_pages(_flat + [(4, _entry(k)) for k in (1, 2, 3)], _floats)
check("... but not one with entries of a reference list", _got == {k: ("Figure 1", 3) for k in (3, 5, 6)}, _got)
_got = legend_pages(_flat, _floats + [dict(kind="figure", page=5, label="Figure 2")])
check("... each of the last figure", _got == {3: ("Figure 1", 3), 4: ("Figure 1", 3), 5: ("Figure 2", 5), 6: ("Figure 2", 5)}, _got)
_flat = [(1, "Text."), *((2, _entry(k)) for k in range(1, 9)), (3, _entry(9)), (3, _entry(10))]
_got = legend_pages(_flat, [dict(kind="figure", page=2, label="Figure 1")])
check("... nor the last page of a list that goes on after the figure", _got == {}, _got)
_got = legend_pages(_flat[:-2] + [(3, "The lamps were lit (Doe et al.)."), (4, _entry(9))], [dict(kind="figure", page=2, label="Figure 1")])
check("... but a page without an entry", _got == {3: ("Figure 1", 2)}, _got)
_got = legend_pages([(1, "Text."), (2, "1. The hall."), (2, "Text.")], [dict(kind="figure", page=2, label="Figure 1")])
check("... and one that only looks like one, when there is no list", _got == {2: ("Figure 1", 2)}, _got)

# The legend of a figure that has its page to itself
from pdf_captions import lone_legend  # noqa: E402

_page = [at("Figure 1. The town in spring.", 700, 10.0), at("The oaks were counted by two of us.", 688, 12.0),
         at("Elms were not.", 674, 12.0), at("Doe et al. Page 4", 30, 8.0)]


def _lone(lines, k=0, end=1):
    return lone_legend(lines, k, end, _heads)


check("all lines under the caption are its legend, in other letters too", _lone(_page) == 3, _lone(_page))
_got = _lone([_words] + _page, 1, 2)
check("... not when there is text over it", _got == 2, _got)
check("... with a running head over it", _lone([_page[3]] + _page, 1, 2) == 4, _lone([_page[3]] + _page, 1, 2))
_got = _lone(_page[:2] + [at("Elms were not.", 640, 12.0)])
check("... nor when a line stands further below", _got == 1, _got)
_got = _lone(_page[:2] + [at("Figure 2. The town in autumn.", 674, 12.0)])
check("... nor with another caption", _got == 1, _got)
_got = _lone(_page[:2] + [at("Elms were not.", 740, 12.0)])
check("... nor when the next line stands above", _got == 1, _got)
_got = _lone(_page[:1] + [at("The oaks were counted", 688, 12.0), at("by two", 688, 12.0, x=190), at("of us.", 674, 12.0)])
check("... with a line in two pieces", _got == 4, _got)
check("a page of running heads only", lone_legend(_page[3:], 0, 1, _heads) == 1)

# Letters of panels and scale bars beside a photograph (no text inside)
for _mark, _size in (("B", 7), ("(b)", 10), ("C D", 12), ("A.", 10), ("50 nm", 10), ("0.5 mm", 7)):
    _got = _around(("text", 82, 610, _size, _mark), inside=())
    check(f"the letter of a panel or a scale bar beside a photograph: {_mark}", _got == ["tables_figures"], _got)
for _other in ("Oak", "b", "50", "50 mmol", "A and B"):
    _got = _around(("text", 82, 610, 7, _other), inside=())
    check(f"... but not {_other}", _got != ["tables_figures"], _got)
_got = _around(("text", 82, 700, 10, "B"), inside=())
check("... nor far from it", _got != ["tables_figures"], _got)
_got = _around(("text", 82, 610, 10, "B"))
check("... and in the size of the text beside a drawing with text", _got == ["tables_figures"], _got)

# ... more cases of the rules above, in whole papers
_start = page(("Introduction", 12, "bold"), _text)
_said = lambda rows, *words: [(r["part"], r["sentence"]) for r in rows if any(w in r["sentence"] for w in words)]  # noqa: E731
_small_foot = lambda *lines: [("text", 72, 60 - 10 * k, 7, *line) for k, line in enumerate(lines)]  # noqa: E731
_whole = _before + " " + _after

_rows = read(_start, page(("Methods", 12, "bold"), _guests, ([_before], 10)) + _small_foot(("Halls and trees", "bold"), ("The library of the old town.",)),
             page(([_after], 10), _text))
_got = [(r["part"], r["sentence"]) for r in _rows if r["is_heading"]]
check("a bold line in small print inside a sentence is no heading", _got == [("introduction", "Introduction"), ("methods", "Methods")], _got)
check("... and the sentence is whole", ("methods", _whole) in _said(_rows, "asked about"), _said(_rows, "asked about"))
_rows = read(_start, page(("Methods", 12, "bold"), _guests, ([_before], 10)) + _small_foot(("Funding", "bold"), ("The study was paid for by the town.",)),
             page(([_after], 10), _text))
_got = _said(_rows, "asked about", "paid for")
check("... but Funding is one there", sorted(_got) == [("back_matter", "The study was paid for by the town."), ("methods", _whole)], _got)
_rows = read(_start, page(_text), page(("Methods", 12, "bold"), _guests, ([_before], 10)) + _small_foot(("Discussion",), ("Limitations",), ("Conflicts of interest",), ("Funding",), ("reports with this item",)),
             page(([_after], 10), _text), page(("Results", 12, "bold"), _text))
_got = [p for p, _ in _said(_rows, "Funding", "reports with", "asked about")]
check("... not among the names of parts in a chart", set(_got) == {"methods"}, _said(_rows, "Funding", "reports with", "asked about"))
_note = "Correspondence to: J. Doe, The Library, Old Town (doe@example.org)."
_rows = read(page(("Introduction", 12, "bold"), _guests, ([_before], 10)) + _small_foot((_note,)),
             page(([_after[:-1] + ", and", "they asked for longer hours in the evening."], 10), _text), page(_text, _text))
_got = _said(_rows, "asked about", "longer hours")
check("a note of the first page ends where the sentence goes on",
      _got == [("introduction", _whole[:-1] + ", and they asked for longer hours in the evening.")], _got)
_rows = read(page(("A made-up title", 16), _guests, (["Most of them were happy to answer, and some asked for more."], 10), ([_before], 10))
             + _small_foot(("1 The library of the old town, closed on Sundays.",)),
             page(([_after, "All of this took place in one year, before the new hall was opened."], 10)), page(("Methods", 12, "bold"), _text))
_got = [p for p, _ in _said(_rows, "in the spring", "happy to answer", "took place")]
check("on the title page, text before any part does not become an abstract by it", _got == ["introduction"] * 3, _said(_rows, "e"))
_cut = ["6. Doe, A. & Roe, B. The people of the town and the", "library of the old town. Made-up J. 6, 12 (1986)."]
_rows = read(_start, page((["12 The Library of the Old Town, printed in 2024"], 6), y=60) + page(("References", 12, "bold"), (_list[:5], 10), ([_cut[0]], 10)),
             page(([_cut[1]], 10), (_list[6:], 10)))
_got = _said(_rows, "The people of the town and")
check("... and a reference is whole too", _got == [("references", "Doe, A. & Roe, B. The people of the town and the library of the old town.")], _got)

_late = [_entry(13), _entry(14)]
_rows = read(_early[0], page((_list, 8), y=760) + page(("Publisher's note", 8, "bold"), (["The library is neutral on maps of the town."], 8), y=500),
             _early[2], page(("Funding", 12, "bold"), (["The study was paid for by the town."], 10), (_late, 8)))
_got = _said(_rows, "Made-up J. 13,", "Made-up J. 14,", "paid for")
check("two entries after the statements belong to the early list", [p for p, _ in _got] == ["back_matter", "references", "references"], _got)
_photo = [("rect", 100, 400, 200, 100)] + page((["Figure 1. The town in spring."], 10), y=380)
_rows = read(*_early[:2], page(("Methods", 12, "bold"), _guests) + _photo, _early[3], page(("References", 12, "bold"), (_late, 8)))
_got = _said(_rows, "Made-up J. 13,", "Made-up J. 14,")
check("a figure between two reference lists does not end the second", [p for p, _ in _got] == ["references"] * 2, _got)

_plates = [page((["The oaks were counted by two of us, in the spring and in the", "summer of the same year."], 10)) + [("rect", 72, 400, 300, 200)]
           + page((["Figure 1. The town in spring."], 10), y=380),
           page((["The elms were counted later."], 10)) + [("rect", 72, 400, 300, 200)] + page((["Figure 2. The town in autumn."], 10), y=380)]
_rows = read(_start, page(("References", 12, "bold"), (_list, 8)), *_plates)
_got = [(r["part"], r["section"], r["sentence"]) for r in _rows if "counted" in r["sentence"]]
check("text over the figures after the reference list: whole, each with its figure",
      _got == [("tables_figures", "Figure 1. The town in spring.", "The oaks were counted by two of us, in the spring and in the summer of the same year."),
               ("tables_figures", "Figure 2. The town in autumn.", "The elms were counted later.")], _got)

_first = at("The oaks were counted, with 10", 688, 10.0)
_got = _lone(_page[:1] + [_first, at("2", 696, 6.0, x=_first.right + 1), at("trees in each of the streets.", 688, 10.0, x=_first.right + 7),
             at("Elms were not.", 676, 10.0)])
check("a raised number does not end the legend of a figure alone on its page", _got == 5, _got)
_got = _lone(_page[:3] + [at("Doe et al. Page 4", 662, 12.0)])
check("... and a running head close under it is not in it", _got == 3, _got)

# Powers of ten: raised digits after a 10 are written with "^"
from sentences import plain_letters  # noqa: E402


def set_as(x, y, pieces):
    """One line of pieces (text, rise, size); "~" is a minus sign."""
    ops = [f"BT 1 0 0 1 {x} {y} Tm"]
    for text, rise, size in pieces:
        ops.append(f"/F1 {size} Tf {rise} Ts ({text}) Tj")
    return ("raw", " ".join(ops) + " 0 Ts ET")


def power(before, exponent, after):
    return [(before, 0, 10), (exponent, 4, 6), (after, 0, 10)]


_lines = [("a power of ten", power("We sowed 5 x 10", "5", " seeds here."), "We sowed 5 x 10^5 seeds here."),
          ("... with a minus", power("The mass was 1.2 x 10", "-12", " g each."), "The mass was 1.2 x 10^-12 g each."),
          ("... the minus raised alone", power("The mass was 1.2 x 10", "-", "4 g each."), "The mass was 1.2 x 10^-4 g each."),
          ("... in square brackets that are not raised", power("The leaves [10", "9", "] were wet."), "The leaves [10^9] were wet."),
          ("... twice in a line", power("From 10", "3", " g") + power(" to 10", "4", " g of it."), "From 10^3 g to 10^4 g of it."),
          ("a number on the line is no exponent", [("We counted 10", 0, 10), ("5", 0, 10), (" old trees.", 0, 10)], "We counted 105 old trees."),
          ("nor is a small one on the line", [("We counted 10", 0, 10), ("5", 0, 6), (" new trees.", 0, 10)], "We counted 105 new trees."),
          ("nor a large one over it", [("We counted 10", 0, 10), ("5", 4, 10), (" big trees.", 0, 10)], "We counted 105 big trees."),
          ("nor a lowered one", [("We counted 10", 0, 10), ("5", -3, 6), (" low trees.", 0, 10)], "We counted 105 low trees."),
          ("a citation of several numbers is no exponent", power("They grow in 10", "12,13", " towns."), "They grow in 1012,13 towns."),
          ("... nor with a space", power("They grew in 10", "12 13", " towns."), "They grew in 1012 13 towns."),
          ("... nor before a raised bracket", power("They live in 10", "12\\)", " towns."), "They live in 1012) towns."),
          ("a longer number has none", power("They live in 110", "2", " towns."), "They live in 1102 towns."),
          ("nor has a name", power("The road CD10", "2", " is long."), "The road CD102 is long."),
          ("a raised number of four digits is none", power("They live in 10", "1234", " towns."), "They live in 101234 towns."),
          ("a raised sign is none without a times sign", power("We have met 10", "-", "4 old men."), "We have met 10-4 old men."),
          ("a raised sign alone is none", power("The mark CD 10", "+", " is seen."), "The mark CD 10+ is seen.")]
with tempfile.TemporaryDirectory() as tmp:
    _pdf = Path(tmp) / "powers.pdf"
    # one on a page: pdfium may start a new line after a raised letter
    make_layout_pdf(_pdf, [[set_as(72, 700, pieces)] for _, pieces, _ in _lines])
    _got = read_pages_and_floats(_pdf)[0]
    check("PDF: each of these lines has its page", len(_got) == len(_lines), len(_got))
    for (_name, _, _want), _page_text in zip(_lines, _got):
        check(f"PDF: {_name}", "".join(_page_text.split()) == _want.replace(" ", ""), _page_text)
    _sup = read_pages_and_floats(_pdf, {"superscripts": True})[0][0]
    check("... also with superscripts on", [t for _, t in split_sentences(" ".join(plain_letters(_sup).split()))][:1]
          == ["We sowed 5 x 10^5 seeds here."], _sup)
    _side = Path(tmp) / "side.pdf"
    make_layout_pdf(_side, [[("raw", "BT /F1 10 Tf 0 1 -1 0 200 60 Tm (We sowed 5 x 10) Tj /F1 6 Tf 4 Ts (5) Tj "
                                     "/F1 10 Tf 0 Ts ( seeds here.) Tj ET")]])
    with PdfDoc(_side) as doc:
        _got = [ln.text for ln in doc.lines(0)]
    check("... and in text that runs up the page, where pdfium starts a line at the 5",
          _got == ["We sowed 5 x 10^5", "seeds here."], _got)
    make_layout_pdf(_side, [[("raw", "BT /F1 10 Tf 0 1 -1 0 200 60 Tm (We sowed 5 x 10) Tj /F1 6 Tf 4 Ts (5) Tj ET")]])
    with PdfDoc(_side) as doc:
        _got = [ln.text for ln in doc.lines(0)]
    check("... also with nothing after it", _got == ["We sowed 5 x 10^5"], _got)
    # the next line, or the next column, starts with a small number
    make_layout_pdf(_side, [[set_as(72, 700, [("They live in 10", 0, 10)]), set_as(72, 709, [("5", 0, 6)]),
                             set_as(72, 600, [("They sit in 10", 0, 10)]), set_as(139, 640, [("7", 0, 6)]),
                             set_as(72, 500, [("They lie in 10", 0, 10)]), set_as(131.5, 517, [("8", 0, 6)])]])
    with PdfDoc(_side) as doc:
        _got = [ln.text for ln in doc.lines(0)]
    check("a small number at the start of another line is no exponent",
          _got == ["They live in 10", "5", "They sit in 10", "7", "They lie in 10", "8"], _got)

# Raised numbers in the cells of tables: a "^" between a number and the footnote or citation after it
_cells = [("a number with a footnote", power("4", "1", ""), "4^1"),
          ("... with a decimal", power("0.47", "2", ""), "0.47^2"),
          ("... with two footnotes", power("n = 36", "1,2", ""), "n = 36^1,2"),
          ("... that start a line for pdfium", power("5", "1,2,3", ""), "5^1,2,3"),
          ("... with a percent sign", power("12%", "3", ""), "12%^3"),
          ("... with more after it", power("25", "3", " \\(7\\)"), "25^3 (7)"),
          ("... twice in a cell", power("5.1", "1,2", " to 7.2") + power("", "3,4", " in all"), "5.1^1,2 to 7.2^3,4 in all"),
          ("a year with a citation", power("Oakley 2011", "134", ""), "Oakley 2011^134"),
          ("a power of ten", power("6 x 10", "5", ""), "6 x 10^5"),
          ("a list of citations after a 10 is no exponent", power("two of 10", "12,13", ""), "two of 1012,13"),
          ("a raised number after a word", power("Elm", "2", ""), "Elm2"),
          ("a raised letter", power("7.1", "a", ""), "7.1a"),
          ("a small number on the line", [("4", 0, 10), ("1", 0, 6)], "41"),
          ("a large one over it", [("4", 0, 10), ("1", 4, 10)], "41"),
          ("a lowered one", [("4", 0, 10), ("1", -3, 6)], "41")]     # at most 15: "Ward Z" stands below them
with tempfile.TemporaryDirectory() as tmp:
    _pdf = Path(tmp) / "raised.pdf"
    make_layout_pdf(_pdf, [[("text", 72, 760, 10, "We counted them all. Table 1 lists the halls of the town and their seeds."),
                            ("text", 72, 720, 10, "Table 1. Seeds of each hall"), ("rect", 72, 710, 400, 0),
                            ("text", 72, 694, 10, "Hall"), ("text", 250, 694, 10, "Seeds"), ("text", 400, 694, 10, "Trees"),
                            ("rect", 72, 688, 400, 0), ("rect", 72, 396, 400, 0), ("text", 72, 404, 10, "Ward Z"), ("text", 250, 404, 10, "3"), set_as(400, 404, [("7", 4, 6)])]
                           + [piece for k, (_, pieces, _) in enumerate(_cells)
                              for piece in (("text", 72, 668 - 16 * k, 10, f"Ward {'ABCDEFGHIJKLMNOP'[k]}"),
                                            set_as(250, 668 - 16 * k, pieces), ("text", 400, 668 - 16 * k, 10, f"{k + 20}.5"))],
                           [set_as(72, 700, power("The hall had 45", "1", " lamps in all.")),
                            ("text", 72, 688, 10, "We report each of them in turn in the sections below here.")]])
    _tables = []
    _pages = [u["sentence"] for u in extract_sentences(_pdf, tables=_tables) if u["part"] != "tables_figures"]
    _got = {c["row_label"]: c["text"] for t in _tables for c in t["cells"] if c["col"] == 2}
    for k, (_name, _, _want) in enumerate(_cells):
        check(f"PDF cell: {_name}", _got.get(f"Ward {'ABCDEFGHIJKLMNOP'[k]}") == _want, _got)
    check("... not when it stands in the next column", [c["text"] for t in _tables for c in t["cells"] if c["row_label"] == "Ward Z" and c["col"] > 1]
          == ["3", "7"], _tables)
    # a table set sideways, and a small number in the next column that stands higher
    _turned = [("raw", f"BT 0 1 -1 0 {x} {y} Tm " + " ".join(f"/F1 {size} Tf {rise} Ts ({text}) Tj" for text, rise, size in pieces) + " 0 Ts ET")
               for k, row in enumerate([("Hall", [("Seeds", 0, 10)], [("Trees", 0, 10)]), ("Elm", power("4", "1", ""), [("20", 0, 10)]),
                                        ("Oak", power("5.1", "1,2,3,4,5,6,7,8", ": tall"), [("21", 0, 10)]), ("Ash", [("31", 0, 10)], [("7", 4, 6)]),
                                        ("Fir", power("6 x 10", "5", ""), [("22", 0, 10)])])
               for x, y, pieces in ((140 + 16 * k, 60, [(row[0], 0, 10)]), (140 + 16 * k, 200, row[1]), (140 + 16 * k, 340, row[2]))]
    make_layout_pdf(_pdf, [page1, [("raw", "BT /F1 10 Tf 0 1 -1 0 110 60 Tm (Table 1. Seeds of each hall) Tj ET"),
                            ("rect", 120, 60, 0, 400), ("rect", 146, 60, 0, 400), ("rect", 212, 60, 0, 400)] + _turned])
    _tables = []
    extract_sentences(_pdf, tables=_tables)
    _got = [c["text"] for t in _tables for c in t["cells"] if c["role"] == "body"]
    check("... also in a table that is set sideways", _got == ["Elm", "4^1", "20", "Oak", "5.1^1,2,3,4,5,6,7,8: tall", "21", "Ash", "31", "7", "Fir", "6 x 10^5", "22"],
          _tables)
    check("... and in the running text it is a plain number", "The hall had 451 lamps in all." in _pages, _pages)

# Numbered subheadings in a font of their own, without a stop, and the text on their line
def level_cut(pieces, body="Roman", starts=True):
    """cut_of with the font of the running text; the names of bold fonts start with "Bold"."""
    names = [font for text, font in pieces for _ in text]
    kept, pdf_lines.bolder = pdf_lines.bolder, lambda textpage, a, b: names[a].startswith("Bold") and not names[b].startswith("Bold")
    try:
        return cut_of(pieces, starts, body)
    finally:
        pdf_lines.bolder = kept


_asked = (" We asked the people who came there", "Roman")
check("a numbered subheading that is not bold ends where the running text starts",
      level_cut([("2.1.3 ", "Roman"), ("Choice of the halls", "Slanted"), _asked]) == "2.1.3 Choice of the halls",
      level_cut([("2.1.3 ", "Roman"), ("Choice of the halls", "Slanted"), _asked]))
check("... only where a paragraph may start",
      level_cut([("2.1.3 ", "Roman"), ("Choice of the halls", "Slanted"), _asked], starts=False) is None)
check("... and only with the number of a subheading",
      [level_cut([(number, "Roman"), ("Choice of the halls", "Slanted"), _asked]) for number in ("", "3 ", "3. ")] == [None] * 3)
check("... not before a name in italics that is a part of the heading",
      level_cut([("2.2 Care of the young ", "Bold"), ("Malus sylvestris trees", "BoldSlanted")]) is None)
check("... nor after one that the heading starts with",
      level_cut([("2.6 ", "Roman"), ("In vitro", "Slanted"), (" Growth of Seeds and Loss of Leaves", "Roman")]) is None)
check("... nor when its font comes back",
      level_cut([("2.6 ", "Roman"), ("Choice", "Slanted"), (" We as", "Roman"), ("ked the people", "Slanted"), _asked]) is None)
check("... a few words after a heading that ends in a stop are its text",
      level_cut([("3.4. ", "Roman"), ("Money for Books: The Halls", "Slanted"), (". Town Halls: one", "Roman")])
      == "3.4. Money for Books: The Halls.",
      level_cut([("3.4. ", "Roman"), ("Money for Books: The Halls", "Slanted"), (". Town Halls: one", "Roman")]))

_labels = [[(ch, 0, 0, 1, 1, k) for ch in "Hall"] for k in range(5)]
_wide_line = [[(ch, 0, 0, 1, 1, 9) for ch in "The people of the town were asked about it"]]
_kept, pdf_lines.char_font = pdf_lines.char_font, lambda textpage, k: "ABCDEF+Roman" if k == 9 else "Labels"
try:
    _got = pdf_lines.first_font(None, _labels + _wide_line)
finally:
    pdf_lines.char_font = _kept
check("the font of a page is that of its text, not of many short labels in a figure", _got == "Roman", _got)

# Appendices after the reference list
_sources = [f"{n}. {name} A. A made-up book about town {n}. Town Press. {1990 + n}." for n, name in
            enumerate(("Ash", "Birch", "Cedar", "Elm", "Fir", "Hazel"), 1)]


def after_list(*blocks, size=10):
    """The parts of the headings of a paper whose reference list is followed by blocks."""
    rows = read(page(("A made-up title", 16), ("1 Introduction", 12, "bold"), _text),
                page(("2 Methods", 12, "bold"), _text, ("References", 12, "bold"), (_sources, size), *blocks))
    return parts(rows), rows


_parts, _rows = after_list(("A Questions of the Survey", 12, "bold"), _text, ("Results", 12, "bold"), _text)
check("an appendix with a letter for a number ends the reference list",
      _parts.get("A Questions of the Survey") == "back_matter", _parts)
check("... and the headings after it stay in the appendices, whatever they are called",
      _parts.get("Results") == "back_matter", _parts)
check("... with their text", {r["part"] for r in _rows if r["page"] == 2 and "People" in r["sentence"] and not r["is_heading"]}
      == {"methods", "back_matter"}, _rows[-3:])
_parts, _ = after_list(("Appendix C: Plan of the Rooms", 12, "bold"), _text)
check("... so does one that is called an appendix", _parts.get("Appendix C: Plan of the Rooms") == "back_matter", _parts)
for _name in ("Appendix A.", "Appendix. Plan of the rooms."):
    _parts, _ = after_list((_name, 12, "bold"), _text)
    check(f"... also with a full stop at its end: {_name}", _parts.get(_name) == "back_matter", _parts)
_parts, _ = after_list(("Appendix A shows the rooms.", 12, "bold"), _text)
check("... but not a sentence", _parts.get("Appendix A shows the rooms.") != "back_matter", _parts)
_parts, _ = after_list(("3 Supplementary Material", 12, "bold"), _text)
check("... and a back-matter heading with the next number", _parts.get("3 Supplementary Material") == "back_matter", _parts)
_parts, _ = after_list(("A Questions of the Survey", 10), _text)
check("... not a line in the letters of the running text", "A Questions of the Survey" not in _parts, _parts)
_parts, _ = after_list(("A. Ash, The halls of a made-up town", 12, "bold"), _text)
check("... nor the names of an entry", "back_matter" not in _parts.values(), _parts)

# Subheadings with a letter for a number
_lettered = [("2 Methods", 12, "bold"), _text, ("a Halls", 10.5, "bold"), _text, ("b Visits to them", 10.5, "bold"), _text]
_got = [r["sentence"] for r in read(page(("A made-up title", 16), ("1 Introduction", 12, "bold"), _text), page(*_lettered)) if r["is_heading"]]
check("subheadings with the letters a and b for numbers are headings", _got[-2:] == ["a Halls", "b Visits to them"], _got)
_got = [r["sentence"] for r in read(page(("A made-up title", 16), ("1 Introduction", 12, "bold"), _text),
                                    page(*_lettered[:4], ("d Visits to them", 10.5, "bold"), _text)) if r["is_heading"]]
check("... not when the letters do not follow each other", _got[-1:] == ["2 Methods"], _got)

# A paper whose numbered headings have no common name
_named = ["1 Rooms", "2 Doors and Gates", "3 Lamps", "4 Chairs of Wood"]
_got = read(page(("A made-up title", 16), _text, (_named[0], 14, "bold"), _text, (_named[1], 14, "bold"), _text),
            page((_named[2], 14, "bold"), _text, (_named[3], 14, "bold"), _text))
check("numbered headings in one large look are headings, though none has a common name",
      [r["sentence"] for r in _got if r["is_heading"] and r["sentence"][0].isdigit()] == _named, [r["sentence"] for r in _got if r["is_heading"]])
_flat = [(1, "1 Rooms"), (1, "People came."), (2, "2 Doors 2"), (2, "2 Doors"), (2, "People came."), (3, "3 Results"), (3, "People came.")]
_styles = [dict(key=("Bold", 14), size=14, body=10, styled=True) if ln[0].isdigit() else dict(key=("Roman", 10), size=10, body=10, styled=False)
           for _, ln in _flat]
_got = numbered_chain(_flat, _styles, True, len(_flat))
check("a section's running header with the page number after it is not its heading", _got == {0, 3, 5}, _got)

# the vocabulary has the words as the lines are tidied
_got = [Vocabulary([t]).hyphenated for t in ("the follow-up of towns", "the follow\u2010up of towns", "the follow\u2011up of towns", "the fol\u00adlow-up of towns")]
check("words with other hyphens, or a soft one, are in the vocabulary", _got == [{"follow-up"}] * 4, _got)

# the right column starts with a heading a little higher than the left one
_right2 = [text_line("Results", 320, 709)] + [text_line(f"Right line {k} of the text", 320, 692 - 14 * k) for k in range(9)]
_left2 = [text_line(f"Left line {k} of the text", 72, 693 - 14 * k) for k in range(10)]
_got = [ln.text for ln in xy_order(_right2 + _left2)]
check("xy_order: the first line of the right column, a little higher, stays in its column",
      _got.index("Results") == 10 and _got[0].startswith("Left line 0"), _got)
_over2 = [text_line("A running head that stands over both of the columns of the page, as they do", 72, 709)]
_got = [ln.text for ln in xy_order(_right2[1:] + _left2 + _over2)]
check("... a line over both columns goes first", _got[0].startswith("A running head"), _got)
_got = [ln.text for ln in xy_order([text_line("Page 7", 500, 726)] + _right2 + _left2)]
check("... and a page number in one corner, with a space under it", _got[0] == "Page 7", _got)

# two captions side by side, then a table over the whole page
from pdf_lines import CaptionsBeside  # noqa: E402


def split_lines(*lines):
    """The texts that CaptionsBeside makes of lines: (bottom, (x, text), ...)."""
    beside_, out = CaptionsBeside(), []
    for y, *parts_ in lines:
        chars = [(ch, x + 5 * k, y, x + 5 * k + 5, y + 10, k) for x, text in parts_ for k, ch in enumerate(text + " ")]
        out.append(["".join(c[0] for c in piece).strip() for piece in beside_.split(chars)])
    return out


_caps = [(700, (72, "Table 1 Trees of towns"), (300, "Table 2 Lamps of towns")), (686, (72, "Elm"), (300, "Gas lamp"))]
_last = ((72, "Variable"), (300, "Mean (SD)"))
check("the lines under two captions side by side are cut there", split_lines(*_caps, (672, *_last))[-1] == ["Variable", "Mean (SD)"], split_lines(*_caps, (672, *_last)))
check("... not one far below them", len(split_lines(*_caps, (500, *_last))[-1]) == 1, split_lines(*_caps, (500, *_last)))
_one_side = [(672 - 14 * k, (72, f"Line {k} of the left")) for k in range(8)]
_both = [(686 - 14 * n, (72, "Elm"), (300, "Gas lamp")) for n in range(20)]
check("... a long pair of tables is cut to its last line", split_lines(_caps[0], *_both)[1:] == [["Elm", "Gas lamp"]] * 20, split_lines(_caps[0], *_both))
check("... nor one after many lines on one side", len(split_lines(*_caps, *_one_side, (560, *_last))[-1]) == 1, split_lines(*_caps, *_one_side, (560, *_last)))
check("... after a few it is", len(split_lines(*_caps, *_one_side[:5], (602, *_last))[-1]) == 2, split_lines(*_caps, *_one_side[:5], (602, *_last)))

# the bookmarks of the PDF: a heading that the file has between two lines of a sentence
def with_outline(*outline):
    """Whether the made-up heading of a section is one, and the sentence around it."""
    heading, lines = "The halls in the past", [text for text in BODY * 7]
    first = [("A made-up title", 16), ("Methods", 12, "bold"), (lines[:7], 10), (heading, 10, "bold"), (lines[7:], 10)]
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "p.pdf", [page(*first), page(("Results", 12, "bold"), _text)], outline=outline)
        rows = extract_sentences(Path(tmp) / "p.pdf")
    return [(r["is_heading"], r["sentence"] == heading) for r in rows if heading in r["sentence"]]


_got = [with_outline(*marks) for marks in ([], [("The halls in the past", 0)], [("The halls in the past", 1)], [("The halls in the past", None)])]
check("a heading between two lines of a sentence is found by the bookmarks of the PDF, on the page they name",
      _got == [[(False, False)], [(True, True)], [(False, False)], [(True, True)]], _got)

# a paper whose sections have names of their own: its numbers, or the bookmarks, show that its headings have a look of their own,
# so a line in the look of the text that ends without a stop is none
def own_names(titles, outline=()):
    """The headings of a paper of two pages with these headings in bold, and a plain line after the first text."""
    plain = ("Anna Reader of the Town Library of Oslo", 10)
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "p.pdf", [page(("A made-up title", 16), (titles[0], 10, "bold"), _text, plain, _text),
                                              page((titles[1], 10, "bold"), _text)], outline=outline)
        return [r["sentence"] for r in extract_sentences(Path(tmp) / "p.pdf") if r["is_heading"] and r["sentence"] != "A made-up title"]


_got = own_names(["1 Introduction", "2 Lamps of the town"])
check("headings known by their numbers show the look of headings: a plain line is none", _got == ["1 Introduction", "2 Lamps of the town"], _got)
_got = own_names(["Rooms of the town", "Lamps of the town"], [("Rooms of the town", 0), ("Lamps of the town", 1)])
check("... and those known by the bookmarks", _got == ["Rooms of the town", "Lamps of the town"], _got)
from pdf_headings import heading_style  # noqa: E402


def known_headings(lines, outline=None):
    """heading_style of lines [(page, text, set in bold)]."""
    return heading_style([(pg, text) for pg, text, _ in lines],
                         [dict(key=("Bold" if bold else "Roman", 10), size=10, body=10, styled=bold) for _, _, bold in lines], outline)


_marks = {outline_key("Rooms"): {1}, outline_key("Lamps"): {2}, outline_key("Doors"): {2}}
_got = [known_headings([(1, "Rooms", True), (2, "Lamps", True)], _marks), known_headings([(1, "Rooms", True), (2, "Lamps", False)], _marks),
        known_headings([(1, "Rooms", True), (1, "Lamps", True)], _marks), known_headings([(1, "Rooms", True), (2, "Lamps", True)])]
check("heading_style: two titles of the bookmarks in letters of their own, each on its page", _got == [True, False, False, False], _got)
_got = [known_headings([(1, "1 Introduction", False), (1, "2 Lamps", True), (2, "3 Doors", True)]), known_headings([(1, "1 Introduction", False), (1, "2 Lamps", False), (2, "3 Doors", True)]),
        known_headings([(1, "1 Introduction", False), (1, "1.1 Lamps", True), (2, "1.2 Doors", True)])]
check("... or two numbered sections; not subsections", _got == [True, False, False], _got)

# the words before a formula on a line of its own
def before_formula(words, formula, size=10):
    rows = read(page(("A made-up title", 16), ("Methods", 12, "bold"), _text, (words, size, "bold"), (formula, 10), _text), page(("Results", 12, "bold"), _text))
    return any(r["is_heading"] and r["sentence"] == words for r in rows)


_rows = read(page(("A made-up title", 16), ("1 Methods", 12, "bold"), _text, ("2 We now write", 10, "bold"), ("V(t) = 2a + b", 10), _text),
             page(("3 Results", 12, "bold"), _text))
check("... a numbered one is", any(r["is_heading"] and r["sentence"].endswith("We now write") for r in _rows), _rows)
_line = "The rooms of the town were open to all of the people who live there."
_rows = read([("text", 72, 780, 16, "A made-up title"), ("text", 72, 750, 12, "Methods", "bold"), ("text", 72, 730, 10, _line),
              ("text", 72, 716, 10, _line), run_in(72, 690, "Lamps and doors.", " V(t) = 2a + b"), ("text", 72, 676, 10, _line)],
             page(("Results", 12, "bold"), _text))
check("... and one at the start of a line of text", any(r["is_heading"] and r["sentence"].startswith("Lamps and doors") for r in _rows), _rows)
_got = [before_formula(*x) for x in (("We now write", "V(t) = 2a + b"), ("We now write", "The value of a room is V(t) = 2a + b"), ("Discussion", "V(t) = 2a + b"), ("We now write", "V(t) = 2a + b", 12))]
check("the words before a formula are no heading; before text, with a known name or in larger letters they are", _got == [False, True, True, True], _got)

# letters set one by one with the space between them (TJ): a small move is none, a large one is a space
_rows = read([("raw", "BT /F1 10 Tf 1 0 0 1 72 700 Tm [(The) -278 (to) 20 (wn) -278 (rea) 15 (ds)] TJ ET"),
              ("raw", "BT /F1 10 Tf 1 0 0 1 72 660 Tm [(W) 80 (a) 20 (ter) -2000 (Books)] TJ ET")])
check("words of pieces that are moved a little", [r["sentence"] for r in _rows] == ["The town reads", "Water Books"], _rows)

# the first line of a paper (its first page is a picture) has no line before it: not the last one of the paper
_ask = ("Why do people read at home?", 11, "bold")
_rows = read([], page(_ask, _text, ("Introduction", 12, "bold"), _text), page(("Methods", 12, "bold"), _text, ("Town Library Press of the Whole County", 11, "bold")))
check("a question in the first line is a heading, also when the last line of the paper has its look",
      [r["is_heading"] for r in _rows if r["sentence"] == _ask[0]] == [True], [(r["sentence"], r["is_heading"]) for r in _rows][:4])

# a text after the word Abstract that is too long to be one: nothing is changed
_long = " ".join(["The people of the town were asked how they read at home."] * 70)      # 11 words each: 770
_ab = [_row("A. Smith Abstract: " + _long, "unknown"), _row("Introduction", "introduction", True)]
_was = [dict(r) for r in _ab]
mark_plain_abstract(_ab)
check("a text after the word Abstract that is too long for one leaves the rows as they are", _ab == _was, [r["sentence"][:30] for r in _ab])
check("a caption says it goes on: the whole number, with its letter", [CONTINUED_FROM.match(t)[1] for t in ("Table 1a (continued)", "Table 1.2 continued", "Table 12")] == ["Table 1a", "Table 1.2", "Table 12"])

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
