"""Test the JATS XML reader with a made-up paper (no real paper is stored)."""
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from run import run  # noqa: E402
from xml_text import extract_sentences_xml  # noqa: E402

PAPER = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE article PUBLIC "-//NLM//DTD JATS (Z39.96) Journal Archiving and Interchange DTD v1.2 20190208//EN" "JATS-archivearticle1.dtd">
<article xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:mml="http://www.w3.org/1998/Math/MathML" article-type="review-article">
<front><article-meta>
  <title-group><article-title>A made-up review of NVivo use</article-title></title-group>
  <abstract>
    <sec><title>Background</title><p>Reviews rarely report tools.</p></sec>
    <sec><title>Methods</title><p>We used NVivo for a thematic synthesis.</p></sec>
  </abstract>
  <kwd-group><kwd>Thematic synthesis</kwd><kwd>NVivo</kwd></kwd-group>
</article-meta></front>
<body>
  <sec sec-type="intro"><title>Background</title>
    <p>NVivo is common in primary studies <xref ref-type="bibr" rid="r1">[1]</xref>. We followed Thomas and Harden <xref ref-type="bibr" rid="r2">[2]</xref>.</p>
  </sec>
  <sec><title>Review approach</title>
    <sec><title>Searching</title>
      <p>Records were screened in Rayyan.<xref ref-type="bibr" rid="r3">3</xref> Two reviewers took part.</p>
    </sec>
    <sec><title>Stage 1: line-by-line coding</title>
      <p>We used NVivo 12 for line-by-line coding of the findings.
        <table-wrap id="t1"><label>Table 1</label><caption><p>Codes kept in Excel.</p></caption>
          <table><tr><th>Code</th><th>Tool</th></tr><tr><td>Hope</td><td>NVivo</td></tr></table>
        </table-wrap>
      Codes were then <italic>discussed</italic> by the team.</p>
      <list><list-item><p>Some findings were coded by hand.</p></list-item></list>
    </sec>
  </sec>
  <sec sec-type="results"><title>Findings</title>
    <p>The codebook had 40 codes.</p>
  </sec>
</body>
<back>
  <ack><p>We thank the NVivo user group.</p></ack>
  <sec><title>Availability of data and materials</title><p>Data were analysed in NVivo.</p></sec>
  <ref-list><title>References</title>
    <ref id="r1"><mixed-citation>Doe J. Using NVivo. 2019.</mixed-citation></ref>
  </ref-list>
</back>
</article>
"""

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "made-up.nxml"
    path.write_text(PAPER, encoding="utf-8")
    items = extract_sentences_xml(path)
    by_sentence = {x["sentence"]: x for x in items}

    def part_of(text):
        return by_sentence.get(text, {}).get("part")

    check("title", part_of("A made-up review of NVivo use") == "title")
    check("structured abstract stays abstract",
          part_of("We used NVivo for a thematic synthesis.") == "abstract"
          and part_of("Methods") == "abstract")
    check("keywords", part_of("Thematic synthesis; NVivo") == "keywords")
    check("sec-type intro", part_of("We followed Thomas and Harden [2].") == "introduction",
          [x for x in items if "Harden" in x["sentence"]])
    check("top-level section with another name is other", part_of("Review approach") == "other")
    check("methods-like subsection starts methods",
          part_of("Records were screened in Rayyan.[3]") == "methods", items)
    check("superscript citation ends the sentence",
          "Two reviewers took part." in by_sentence)
    check("table text is not in the paragraph",
          "Codes were then discussed by the team." in by_sentence
          and not any("Codes kept in Excel" in x["sentence"] and x["part"] != "tables_figures"
                      for x in items), [x["sentence"] for x in items])
    check("table caption and rows", part_of("Codes kept in Excel.") == "tables_figures"
          and part_of("Hope | NVivo") == "tables_figures")
    check("list items are read", part_of("Some findings were coded by hand.") == "methods")
    check("section is the latest heading",
          by_sentence["We used NVivo 12 for line-by-line coding of the findings."]["section"]
          == "Stage 1: line-by-line coding")
    check("results", part_of("The codebook had 40 codes.") == "results")
    check("back matter does not become methods",
          part_of("Data were analysed in NVivo.") == "back_matter"
          and part_of("We thank the NVivo user group.") == "back_matter")
    check("references", part_of("1. Doe J. Using NVivo. 2019.") == "references")
    check("no page numbers", all(x["page"] == "" for x in items))

    # The whole run: only hits in the methods (and unknown) parts are kept
    profile = ROOT / "config/profiles/thematic_synthesis.yaml"
    _, rows = run(profile, path)
    tools = sorted((r["item"], r["use"], r["use_basis"]) for r in rows if r["dimension"] == "tools")
    check("tool hits from methods only", tools == [
        ("Manual", "analysis", "stated"),
        ("NVivo", "analysis", "stated"),
        ("Rayyan", "screening", "stated")], tools)
    stages = sorted(r["item"] for r in rows if r["dimension"] == "stages")
    check("stage 1 found", "Stage 1: line-by-line coding" in stages, stages)
    _, all_rows = run(profile, path, all_parts=True)
    check("all_parts keeps the others", {r["part"] for r in all_rows if r not in rows}
          == {"title", "abstract", "keywords", "introduction", "tables_figures", "results",
              "back_matter", "references"} and all(r in all_rows for r in rows))
    # searching only the kept sentences (v0.37, for speed) gives the same
    # rows as searching all and filtering afterwards
    from matcher import cited_floats, keep_parts, load_profile as lp  # noqa: E402
    prof = lp(profile)
    sents = [x["sentence"] for x in items]
    prts = [x["part"] for x in items]
    filtered = keep_parts(all_rows, prof, cited_floats(sents, prts, prof))
    check("kept-sentence search = search all, then filter", filtered == rows,
          (len(filtered), len(rows)))
    # a table of contents line does not cite a figure (dots or ellipses)
    toc = cited_floats(["Figure 1 PRISMA flow diagram ........ 17",
                        "Figure 2 Themes …… 18", "Figure 3 shows the themes."],
                       ["methods"] * 3, prof)
    from matcher import float_labels  # noqa: E402
    for text, want in [("See Figures A1–A3.", {"A1", "A2", "A3"}),
                       ("See Figures A1–3.", {"A1", "A2", "A3"}),
                       ("Figures S2–4 and Table 1", {"S2", "S3", "S4"}),
                       ("Figures 1 to 3", {"1", "2", "3"})]:
        got = {x for k, x in float_labels(text) if k == "figure"}
        check(f"figure labels in {text!r}", got == want, got)
    check("table of contents lines are not citations", {lab[1] for lab in toc} == {"3"}, toc)

# Europe PMC style: back matter inside the body, marked with sec-type
EUROPE_PMC = """<article><front><article-meta><title-group><article-title>T</article-title></title-group></article-meta></front>
<body>
  <sec><title>Methods</title><p>Codes were stored in NVivo.</p></sec>
  <sec><title>Competing interests</title><p>None with NVivo.</p></sec>
  <sec sec-type="ack"><title>Thanks</title><p>We thank the Rayyan team.</p></sec>
  <sec sec-type="ref-list"><title>References</title>
    <ref-list><ref id="r1"><mixed-citation>Roe R. Rayyan in reviews. 2020.</mixed-citation></ref></ref-list>
  </sec>
</body></article>
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "europe-pmc.xml"
    path.write_text(EUROPE_PMC, encoding="utf-8")
    parts = {x["sentence"]: x["part"] for x in extract_sentences_xml(path)}
    check("Europe PMC: competing interests is back matter",
          parts.get("None with NVivo.") == "back_matter", parts)
    check("Europe PMC: sec-type ack is back matter",
          parts.get("We thank the Rayyan team.") == "back_matter", parts)
    check("Europe PMC: references inside the body",
          parts.get("Roe R. Rayyan in reviews. 2020.") == "references", parts)

# A publisher file with a default namespace, and a caption with two
# paragraphs and no space between them
NAMESPACED = """<article xmlns="http://jats.nlm.nih.gov/ns/archiving/1.3/"><front><article-meta>
<title-group><article-title>Namespaced</article-title></title-group></article-meta></front>
<body><sec><title>Methods</title><p>We used NVivo for coding.</p>
<table-wrap><label>Table 2</label><caption><p>First line.</p><p>Second line.</p></caption></table-wrap>
</sec></body></article>
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "namespaced.xml"
    path.write_text(NAMESPACED, encoding="utf-8")
    parts = {x["sentence"]: x["part"] for x in extract_sentences_xml(path)}
    check("default namespace: body is read",
          parts.get("We used NVivo for coding.") == "methods", parts)
    check("default namespace: title is read", parts.get("Namespaced") == "title", parts)
    check("paragraphs in a caption are separate sentences",
          parts.get("First line.") == "tables_figures"
          and parts.get("Second line.") == "tables_figures", parts)

# Numbered citations in XML: references without labels, cited as "[3]"
NUMBERED = """<article><body>
<sec><title>Methods</title><p>We used thematic synthesis <xref ref-type="bibr" rid="B3">[3]</xref>. Records were screened <xref ref-type="bibr" rid="B1">[1]</xref>.</p></sec>
<sec><title>Discussion</title><p>Others <xref ref-type="bibr" rid="B2">[2]</xref> agree.</p></sec>
</body><back><ref-list>
<ref id="B1"><mixed-citation>Doe J. Screening. 2019.</mixed-citation></ref>
<ref id="B2"><mixed-citation>Roe R. Agreement. 2020.</mixed-citation></ref>
<ref id="B3"><mixed-citation>Thomas J, Harden A. Methods for the thematic synthesis of qualitative research in systematic reviews. 2008.</mixed-citation></ref>
<ref id="B4"><mixed-citation>Poe P. Four. 2018.</mixed-citation></ref>
<ref id="B5"><mixed-citation>Moe M. Five. 2017.</mixed-citation></ref>
</ref-list></back></article>
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "numbered.xml"
    path.write_text(NUMBERED, encoding="utf-8")
    refs = [x["sentence"] for x in extract_sentences_xml(path) if x["part"] == "references"]
    check("XML references get their number", "3. Thomas J, Harden A. Methods for the thematic "
          "synthesis of qualitative research in systematic reviews. 2008." in refs, refs)
    _, rows = run(ROOT / "config/profiles/thematic_synthesis.yaml", path)
    cites = [(r["sentence"], r["rule"]) for r in rows if r["dimension"] == "citations"]
    check("XML: citation by number found in Methods",
          cites == [("We used thematic synthesis [3].", "numbered_reference:3")], cites)

# NCBI efetch wrapper, a "Summary" subsection inside Methods, a superscript
# citation after a space, references without ids (code review, v0.15)
WRAPPED = """<pmc-articleset><article><front><article-meta><title-group>
<article-title>Wrapped</article-title></title-group></article-meta></front><body>
<sec><title>Methods</title>
<sec><title>Searching</title><p>We searched three databases.</p></sec>
<sec><title>Summary</title><p>The search was broad.</p></sec>
<sec><title>Synthesis</title><p>We used thematic synthesis <sup><xref ref-type="bibr" rid="R3">3</xref></sup>. Codes were made in NVivo12.</p></sec>
</sec>
<sec><title>Results</title><p>Ten studies.</p></sec>
</body><back><ref-list>
<ref><mixed-citation>Doe J. One. 2019.</mixed-citation></ref>
<ref><mixed-citation>Roe R. Two. 2020.</mixed-citation></ref>
<ref id="R3"><mixed-citation>Thomas J, Harden A. Methods for the thematic synthesis of qualitative research in systematic reviews. 2008.</mixed-citation></ref>
<ref><mixed-citation>Poe P. Four. 2018.</mixed-citation></ref>
<ref><mixed-citation>Moe M. Five. 2017.</mixed-citation></ref>
</ref-list></back></article></pmc-articleset>
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "wrapped.xml"
    path.write_text(WRAPPED, encoding="utf-8")
    items = extract_sentences_xml(path)
    parts = {x["sentence"]: x["part"] for x in items}
    check("pmc-articleset wrapper: body read", parts.get("We searched three databases.") == "methods",
          items)
    check("a Summary subsection stays in Methods",
          parts.get("The search was broad.") == "methods"
          and parts.get("Codes were made in NVivo12.") == "methods", parts)
    check("Results still found", parts.get("Ten studies.") == "results", parts)
    refs = [x["sentence"] for x in items if x["part"] == "references" and not x["is_heading"]]
    check("references without id numbered by position",
          [r[:3] for r in refs] == ["1. ", "2. ", "3. ", "4. ", "5. "], refs)
    _, rows = run(ROOT / "config/profiles/thematic_synthesis.yaml", path)
    cites = [(r["sentence"], r["rule"], r["stage"] != "", r["negation_suspected"])
             for r in rows if r["dimension"] == "citations"]
    check("superscript after a space found as [3]",
          [c[:2] for c in cites] == [("We used thematic synthesis [3].", "numbered_reference:3")],
          cites)

# Review of v0.25: ranges written as two <xref>s; a back-matter subsection
# inside the Methods; "(e.g." is not a sentence end
RANGES = """<?xml version="1.0" encoding="UTF-8"?>
<article><front><article-meta><title-group><article-title>T</article-title></title-group>
</article-meta></front><body>
<sec sec-type="methods"><title>Methods</title>
  <p>We used thematic synthesis [<xref ref-type="bibr" rid="b1">1</xref>&#x2013;<xref ref-type="bibr" rid="b5">5</xref>].
     Records were screened in Rayyan.<xref ref-type="bibr" rid="b1">1</xref>,<xref ref-type="bibr" rid="b2">2</xref> Two reviewers took part.<xref ref-type="bibr" rid="b1">1</xref> <xref ref-type="bibr" rid="b2">2</xref> They met weekly.</p>
  <sec sec-type="supplementary-material"><title>Additional file</title><p>A checklist.</p></sec>
  <sec><title>Data synthesis</title><p>Coding was done in software (e.g. NVivo).</p></sec>
</sec>
<sec sec-type="results"><title>Results</title><p>Ten studies.</p></sec>
</body><back><ref-list><title>References</title>
<ref id="b1"><label>1</label><mixed-citation>Doe J. One. 2019.</mixed-citation></ref>
<ref id="b2"><label>2</label><mixed-citation>Roe R. Two. 2019.</mixed-citation></ref>
<ref id="b3"><label>3</label><mixed-citation>Thomas J, Harden A. Methods for the thematic synthesis of qualitative research in systematic reviews. 2008.</mixed-citation></ref>
<ref id="b4"><label>4</label><mixed-citation>Poe P. Four. 2018.</mixed-citation></ref>
<ref id="b5"><label>5</label><mixed-citation>Moe M. Five. 2017.</mixed-citation></ref>
</ref-list></back></article>
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "ranges.xml"
    path.write_text(RANGES, encoding="utf-8")
    items = extract_sentences_xml(path)
    parts = {x["sentence"]: x["part"] for x in items}
    check("range in two xrefs joined", "We used thematic synthesis [1–5]." in parts, list(parts))
    check("list of xrefs after a period ends the sentence",
          "Records were screened in Rayyan.[1,2]" in parts, list(parts))
    check("citations with only a space between joined, sentence ends after them",
          "Two reviewers took part.[1,2]" in parts and "They met weekly." in parts, list(parts))
    check("back-matter subsection does not end the Methods",
          parts.get("Coding was done in software (e.g. NVivo).") == "methods"
          and parts.get("A checklist.") == "back_matter", parts)
    _, rows = run(ROOT / "config/profiles/thematic_synthesis.yaml", path)
    cites = [r["sentence"] for r in rows if r["dimension"] == "citations"]
    check("Thomas & Harden found inside a range [1–5]",
          cites == ["We used thematic synthesis [1–5]."], cites)

# v0.38: a "methods" subsection inside the Results stays Results;
# citation numbers with only a space between ("102 103")
RESULTS_SUB = """<article><front><article-meta><title-group><article-title>T</article-title></title-group></article-meta></front>
<body>
  <sec sec-type="methods"><title>Methods</title><p>Codes were stored in NVivo.</p></sec>
  <sec sec-type="results"><title>Results</title>
    <sec sec-type="methods"><title>Data synthesis</title><p>Five themes were found.</p></sec>
  </sec>
  <sec><title>Discussion</title><p>We used thematic synthesis.<xref ref-type="bibr" rid="r1">1 2</xref> It worked.</p></sec>
</body>
<back><ref-list><ref id="r1"><label>1</label><mixed-citation>Doe J. A.</mixed-citation></ref>
<ref id="r2"><label>2</label><mixed-citation>Roe R. B.</mixed-citation></ref></ref-list></back></article>"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "results_sub.xml"
    path.write_text(RESULTS_SUB, encoding="utf-8")
    items = extract_sentences_xml(path)
    parts = {x["sentence"]: x["part"] for x in items}
    check("methods subsection of the Results stays results",
          parts.get("Five themes were found.") == "results", parts)
    check("'1 2' in one xref becomes [1,2]",
          "We used thematic synthesis.[1,2]" in parts, list(parts))

# v0.39: author-year citation resolved through <xref rid> -> <ref id>
AUTHOR_YEAR = """<article><front><article-meta><title-group><article-title>T</article-title></title-group></article-meta></front>
<body>
  <sec sec-type="methods"><title>Methods</title>
  <p>We followed the approach of <xref ref-type="bibr" rid="b1">the EPPI team (2008)</xref>. Two authors coded.</p>
  <p>We read widely <xref ref-type="bibr" rid="b2">(Roe, 2010)</xref>.</p></sec>
</body>
<back><ref-list>
<ref id="b1"><mixed-citation>Thomas J, Harden A. Methods for the thematic synthesis of qualitative research in systematic reviews. BMC Med Res Methodol 2008.</mixed-citation></ref>
<ref id="b2"><mixed-citation>Roe R. Something else. 2010.</mixed-citation></ref>
</ref-list></back></article>"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "author_year.xml"
    path.write_text(AUTHOR_YEAR, encoding="utf-8")
    _, rows = run(ROOT / "config/profiles/thematic_synthesis.yaml", path)
    th = [(r["sentence"], r["rule"]) for r in rows if r["item"] == "Thomas & Harden"]
    check("author-year citation found by xref id",
          th == [("We followed the approach of the EPPI team (2008).", "xml_reference:b1")], th)
    check("other author-year citations give no row",
          not [r for r in rows if r["dimension"] == "citations" and "Roe" in r["sentence"]], rows)

# An author-year citation that is only a year ("<xref>2008</xref>") goes
# to the sentence it stands in, not to an earlier sentence of the same
# paragraph with the same year in its text (a search date)
YEAR_ONLY = AUTHOR_YEAR.replace(
    '<p>We followed the approach of <xref ref-type="bibr" rid="b1">the EPPI team (2008)</xref>. Two authors coded.</p>',
    '<p>We did not search before 2008. We followed the EPPI team (<xref ref-type="bibr" rid="b1">2008</xref>). '
    'Two authors coded (<xref ref-type="bibr" rid="b1">2008</xref>).</p>')
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "year_only.xml"
    path.write_text(YEAR_ONLY, encoding="utf-8")
    _, rows = run(ROOT / "config/profiles/thematic_synthesis.yaml", path)
    th = sorted((r["sentence"], r["negation_suspected"]) for r in rows if r["item"] == "Thomas & Harden")
    check("year-only xref: the citing sentences, not the search date",
          th == [("Two authors coded (2008).", False), ("We followed the EPPI team (2008).", False)], th)

# 0.1.0: checking hits are kept in the authors' contributions (decision by
# the user); other dimensions are not, nor other back matter
CONTRIB = """<article><front><article-meta><title-group><article-title>T</article-title></title-group></article-meta></front>
<body><sec sec-type="methods"><title>Methods</title><p>We searched three databases.</p></sec></body>
<back><sec><title>Authors' contributions</title><p>AB and CD independently screened the studies in Rayyan. All authors read and approved the final manuscript.</p></sec>
<ack><title>Acknowledgements</title><p>We thank EF, who independently checked the data.</p></ack></back></article>"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "contrib.xml"
    path.write_text(CONTRIB, encoding="utf-8")
    _, rows = run(ROOT / "config/profiles/thematic_synthesis.yaml", path)
    got = sorted((r["dimension"], r["item"], r["use"]) for r in rows)
    check("contributions: checking hit kept, tool hit and acknowledgements left out",
          got == [("checking", "Independent", "selection")], got)

# Contributions in Declarations notes, in a nested fn-group, and in a
# footnote without paragraphs (review, December 2026)
for name, back, front in [
        ("Declarations notes",
         '<back><sec><title>Declarations</title><notes notes-type="author-contribution">'
         "<title>Authors' contributions</title><p>AB and CD independently screened the studies."
         "</p></notes></sec></back>", ""),
        ("nested fn-group",
         '<back><notes><fn-group><fn fn-type="con"><p>AB and CD independently screened the studies.'
         "</p></fn></fn-group></notes></back>", ""),
        ("footnote text without p", "",
         '<author-notes><fn fn-type="con">AB and CD independently screened the studies.</fn>'
         "</author-notes>")]:
    doc = CONTRIB.replace("<article-meta>", "<article-meta>" + front, 1)
    doc = doc[:doc.index("<back>")] + back + "</article>"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "contrib2.xml"
        path.write_text(doc, encoding="utf-8")
        _, rows = run(ROOT / "config/profiles/thematic_synthesis.yaml", path)
        got = sorted((r["item"], r["use"]) for r in rows if r["dimension"] == "checking")
        check(f"contributions read: {name}", got == [("Independent", "selection")], got)

# entity declarations are refused; a huge colspan is cut to 1000
import xml.etree.ElementTree as _ET  # noqa: E402
from xml_text import MAX_SPAN, parse_xml, table_cells_xml  # noqa: E402
laughs = (b'<?xml version="1.0"?><!DOCTYPE article [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;">]>'
          b'<article>&b;</article>')
try:
    parse_xml(laughs)
    refused = False
except _ET.ParseError as e:
    refused = "entity" in str(e)
check("entity declarations are refused", refused)
# a comment holding "]>" in the DOCTYPE, or UTF-16, does not hide one
hidden = (b'<?xml version="1.0"?><!DOCTYPE article [<!-- ]> --><!ENTITY a "aaaa">]>'
          b'<article>&a;</article>')
utf16 = ('<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE article [<!ENTITY a "aaaa">]>'
         '<article>&a;</article>').encode("utf-16")
for name, data in (("after a comment with ]>", hidden), ("in UTF-16", utf16)):
    try:
        parse_xml(data)
        refused = False
    except _ET.ParseError as e:
        refused = "entity" in str(e)
    check(f"entity declarations are refused {name}", refused)
check("a UTF-16 file without entities is read",
      parse_xml('<?xml version="1.0" encoding="UTF-16"?><article><p>x</p></article>'
                .encode("utf-16")).tag == "article")
check("an ordinary DOCTYPE is read",
      parse_xml(b'<!DOCTYPE article PUBLIC "-//NLM//DTD JATS//EN" "JATS.dtd"><article/>').tag
      == "article")
wide = _ET.fromstring('<table-wrap><table><tr><td colspan="99999999">x</td><td>y</td></tr>'
                      '</table></table-wrap>')
cells = [c for t in [wide] for c in table_cells_xml(t)]
check("colspan is at most MAX_SPAN", any(c["col"] == MAX_SPAN + 1 and c["text"] == "y"
                                         for c in cells), cells)

# a table nested in a cell is read once (as the cell's text); keywords
# and table rows get the same hyphens as the text
from xml_text import extract_sentences_xml  # noqa: E402
import tempfile as _tf  # noqa: E402
nested = ('<article><front><article-meta><kwd-group><kwd>self\u2010report</kwd></kwd-group>'
          '</article-meta></front><body><sec><title>Methods</title><p>Text.</p>'
          '<table-wrap><label>Table 1</label><table><tr><td>outer\u2010cell</td><td>'
          '<table><tr><td>inner</td></tr></table></td></tr></table></table-wrap></sec></body></article>')
with _tf.TemporaryDirectory() as d:
    p = Path(d) / "n.xml"
    p.write_text(nested, encoding="utf-8")
    tables = []
    rows = extract_sentences_xml(p, tables=tables)
    table_rows = [r["sentence"] for r in rows if r.get("in_table")]
    check("nested table: one row, inner text in the outer cell",
          table_rows == ["outer-cell | inner"], table_rows)
    check("nested table: cells of the outer table only",
          [c["text"] for c in tables[0]["cells"]] == ["outer-cell", "inner"],
          [c["text"] for c in tables[0]["cells"]])
    check("keywords: hyphens normalised",
          [r["sentence"] for r in rows if r["part"] == "keywords"] == ["self-report"])

# front-matter statements (December 2026): author-notes footnotes, the
# funding group, a custom-meta statement, front notes (read once even
# when PLOS repeats them in custom-meta); a funder's institution-id DOI
# is not text
front = ('<article><front><article-meta><title-group><article-title>T</article-title>'
         '</title-group><author-notes><fn fn-type="COI-statement"><p>The authors declare no '
         'competing interests.</p></fn></author-notes><funding-group><award-group>'
         '<funding-source><institution-wrap><institution-id>10.13039/501100000001'
         '</institution-id><institution>Example Research Council</institution>'
         '</institution-wrap></funding-source><award-id>AB-123</award-id></award-group>'
         '<funding-statement>This work was supported by the Example Research Council.'
         '</funding-statement></funding-group><custom-meta-group><custom-meta>'
         '<meta-name>Data Availability</meta-name><meta-value>All relevant data are within '
         'the paper.</meta-value></custom-meta><custom-meta><meta-name>OPEN-ACCESS</meta-name>'
         '<meta-value>TRUE</meta-value></custom-meta><custom-meta><meta-name>Note</meta-name>'
         '<meta-value>A statement given only here, in four words.</meta-value></custom-meta>'
         '</custom-meta-group></article-meta><notes><title>Data Availability</title><p>All '
         'relevant data are within the paper.</p></notes></front><body><sec><title>Methods'
         '</title><p>Text.</p></sec></body></article>')
with _tf.TemporaryDirectory() as d:
    p = Path(d) / "front.xml"
    p.write_text(front, encoding="utf-8")
    rows = [(r["part"], r["section"], r["sentence"]) for r in extract_sentences_xml(p)
            if not r.get("is_heading") and r["part"] == "back_matter"]
    check("front statements: COI footnote, funding, custom-meta, front notes",
          rows == [("back_matter", "Competing interests", "The authors declare no competing interests."),
                   ("back_matter", "Funding", "Example Research Council AB-123"),
                   ("back_matter", "Funding",
                    "This work was supported by the Example Research Council."),
                   ("back_matter", "Data Availability", "All relevant data are within the paper."),
                   ("back_matter", "Note", "A statement given only here, in four words.")], rows)

# JATS 1.3: the funding group inside <support-group>
support = ('<article><front><article-meta><title-group><article-title>T</article-title>'
           '</title-group><support-group><funding-group><funding-statement>Funded by the '
           'Example Trust.</funding-statement></funding-group></support-group></article-meta>'
           '</front><body><sec><title>Methods</title><p>Text.</p></sec></body></article>')
with _tf.TemporaryDirectory() as d:
    p = Path(d) / "support.xml"
    p.write_text(support, encoding="utf-8")
    rows = [(r["section"], r["sentence"]) for r in extract_sentences_xml(p)
            if r["part"] == "back_matter"]
    check("funding group inside support-group", rows == [("Funding", "Funded by the Example Trust.")],
          rows)

# the metadata name who pays the open-access fee as a funder without a number,
# beside the statement on the fee: not under "Funding"; a funder with a
# number is, and so is one without where there is no statement on the fee
payer = "<award-group><funding-source>Example University</funding-source></award-group>"
funder = ("<award-group><funding-source>Example Trust</funding-source><award-id>AB-12</award-id>"
          "</award-group>")
fee = "<open-access><p>Open access funding provided by Example University.</p></open-access>"
stated = "<funding-statement>Funded by Example University.</funding-statement>"
for name, group, want in [
        ("payer of the open-access fee", payer + funder + fee,
         [("Open access", "Example University"), ("Funding", "Example Trust AB-12")]),
        ("funder without a number", payer, [("Funding", "Example University")]),
        ("funder named in a statement too", payer + stated + fee,
         [("Funding", "Example University"), ("Funding", "Funded by Example University.")])]:
    with _tf.TemporaryDirectory() as d:
        p = Path(d) / "fee.xml"
        p.write_text("<article><front><article-meta><title-group><article-title>T</article-title>"
                     f"</title-group><funding-group>{group}</funding-group></article-meta></front>"
                     "<body><sec><title>Methods</title><p>Text.</p></sec></body></article>",
                     encoding="utf-8")
        fee_rows = [(r["section"], r["sentence"]) for r in extract_sentences_xml(p)
                    if r["part"] == "back_matter"]
        check(f"funding group: {name}", fee_rows == want, fee_rows)

# review 10: back footnotes and notes without a title get the section
# of their statement type; a two-word custom-meta statement is read
types = ('<article><front><article-meta><title-group><article-title>T</article-title>'
         '</title-group><custom-meta-group><custom-meta><meta-name>Competing Interests'
         '</meta-name><meta-value>None declared.</meta-value></custom-meta></custom-meta-group>'
         '</article-meta></front><body><sec><title>Methods</title><p>Text.</p></sec></body>'
         '<back><fn-group><fn fn-type="conflict"><p>The authors declare none.</p></fn>'
         '<fn fn-type="supported-by"><p>Example Trust grant 12.</p></fn></fn-group>'
         '<notes notes-type="data-availability"><p>Data are on Zenodo.</p></notes></back></article>')
with _tf.TemporaryDirectory() as d:
    p = Path(d) / "types.xml"
    p.write_text(types, encoding="utf-8")
    rows = [(r["section"], r["sentence"]) for r in extract_sentences_xml(p)
            if r["part"] == "back_matter" and not r.get("is_heading")]
    check("statement types name the section of untitled footnotes and notes",
          ("Competing interests", "The authors declare none.") in rows
          and ("Funding", "Example Trust grant 12.") in rows
          and ("Data availability", "Data are on Zenodo.") in rows
          and ("Competing Interests", "None declared.") in rows, rows)
# an empty <title/> does not hide the statement type
empty_title = types.replace('<notes notes-type="data-availability">',
                            '<notes notes-type="data-availability"><title/>')
with _tf.TemporaryDirectory() as d:
    p = Path(d) / "empty.xml"
    p.write_text(empty_title, encoding="utf-8")
    rows = [(r["section"], r["sentence"], bool(r.get("is_heading"))) for r in extract_sentences_xml(p)
            if r["part"] == "back_matter"]
    check("an empty title falls back to the statement type, with no empty heading row",
          ("Data availability", "Data are on Zenodo.", False) in rows
          and not any(h and not s.strip() for _, s, h in rows), rows)

# a number or a stop written into the title is not part of the name
_NUMBERED = b"""<article><front><article-meta><title-group><article-title>T</article-title>
</title-group></article-meta></front><body>
<sec><title>1. Introduction</title><p>Care homes were visited.</p></sec>
<sec><title>2. Results</title><p>Seven homes took part.</p></sec>
<sec><title>III. Discussion</title><p>Visits were short.</p></sec>
<sec><title>4. Materials and Methods</title><p>We visited homes.</p>
<sec><title>4.1. Setting</title><p>Homes in one town.</p></sec></sec>
<sec><title>CONCLUSIONS:</title><p>Visits help.</p></sec></body></article>"""
with tempfile.TemporaryDirectory() as _tmp:
    _path = Path(_tmp) / "n.xml"
    _path.write_bytes(_NUMBERED)
    _nr = {r["sentence"]: r["part"] for r in extract_sentences_xml(_path)}
check("numbered titles without sec-type", (_nr["Care homes were visited."], _nr["Seven homes took part."],
      _nr["Visits were short."], _nr["We visited homes."], _nr["Homes in one town."], _nr["Visits help."])
      == ("introduction", "results", "discussion", "methods", "methods", "discussion"), _nr)

# letters of a font style read as from a PDF
import xml.etree.ElementTree as _ET  # noqa: E402
from xml_text import text_of  # noqa: E402
check("XML: joined and mathematical letters, and a sharp s for a beta, as plain text",
      text_of(_ET.fromstring("<p>The \ufb01rst <i>\U0001d6d8</i> of TGF-\u00df1 in Hafenstra\u00dfe</p>"))
      == "The first \u03c7 of TGF-\u03b21 in Hafenstra\u00dfe")

# a formula in TeX is read as plain text; text before the first section is the introduction
from xml_text import tex_text  # noqa: E402
check("TeX: spaces after a sign are kept, not those that only end a command's name",
      [tex_text(x) for x in (r"$10 \pm 2$", r"$\alpha = 0.7$", r"$37^\circ C$", r"$5 \mu g$")]
      == ["10 \u00b1 2", "\u03b1 = 0.7", "37\u00b0C", "5 \u03bcg"])
check("TeX becomes plain text", tex_text(r"\documentclass[12pt]{minimal} \begin{document}$$I^2 \ge 50\%$$\end{document}")
      == "I2 \u2265 50%", tex_text(r"\documentclass[12pt]{minimal} \begin{document}$$I^2 \ge 50\%$$\end{document}"))



def xml_table(*rows, head=0):
    """The cells of an XML table: rows of texts, None for an empty cell,
    (text, colspan) or (text, colspan, rowspan); the first `head` rows
    stand in <thead>."""
    def tr(row):
        cells = [c if isinstance(c, tuple) else (c or "", 1) for c in row]
        return "<tr>" + "".join(f'<td colspan="{c[1]}" rowspan="{(c + (1,))[2]}">{c[0]}</td>' for c in cells) + "</tr>"
    top = "<thead>" + "".join(map(tr, rows[:head])) + "</thead>" if head else ""
    return table_cells_xml(_ET.fromstring(
        f"<table-wrap><table>{top}<tbody>{''.join(map(tr, rows[head:]))}</tbody></table></table-wrap>"))


def heads(cells):
    return [c["text"] for c in cells if c["role"] == "header"]


def read_as(cells, text):
    """(column, heading, row label) of the cell with this text."""
    return next((c["col"], c["header"], c["row_label"]) for c in cells if c["text"] == text)


# an empty first column is the indent of the labels in the second
_head = [("Item", 2), "Group A", "Group B"]
_body = [[("Sex", 2), None, None], [None, "Male", "31", "42"], [None, "Female", "33", "44"], [("Age", 2), "51", "62"]]
_got = xml_table(_head, *_body, head=1)
check("labels under an empty first column are the labels of their rows",
      read_as(_got, "44") == (3, "Group B", "Female"), read_as(_got, "44"))
check("... and stand in the first column", read_as(_got, "Female")[0] == 1, read_as(_got, "Female"))
check("... as the label over both columns does", read_as(_got, "62") == (3, "Group B", "Age"), read_as(_got, "62"))
_got = xml_table([("Item", 3), "Group A", "Group B"], [("Sex", 3), None, None], [None, ("Adults", 2), "21", "22"],
                 [None, None, "Male", "31", "42"], head=1)
check("... also for an indent of two columns", read_as(_got, "42") == (3, "Group B", "Male"), read_as(_got, "42"))
_got = xml_table(_head, *_body, ["Height", "cm", "71", "82"], head=1)
check("... but not when a row has a text in both columns", read_as(_got, "44")[0] == 4, read_as(_got, "44"))
_got = xml_table(_head, [("Sex", 1, 2), None, "31", "42"], ["Female", "33", "44"], head=1)
check("... or a label stands beside several rows", read_as(_got, "44") == (4, "Group B", "Sex"), read_as(_got, "44"))
_got = xml_table([None, "Name", "Group A", "Group B"], *_body, head=1)
check("... or the second column has a heading of its own", read_as(_got, "44")[0] == 4, read_as(_got, "44"))
_got = xml_table([("Item", 2), "Group A"], [("Sex", 2), None], [None, "31", "low"], [None, "33", "high"], head=1)
check("... or it holds values", read_as(_got, "33")[0] == 2, read_as(_got, "33"))
_got = xml_table([("Sex", 2)], [None, "Male"], [None, "Female"])
check("... or it is the last column", read_as(_got, "Male")[0] == 2, read_as(_got, "Male"))
_got = xml_table([None, "Group A", "Group B"], ["Sex", None, None], [None, "31", "42"], ["Age", "51", "62"], head=1)
check("... or the first column has labels of its own", read_as(_got, "42")[0] == 3, read_as(_got, "42"))

# a table that marks no header: the row that names the columns
_rows = [["Male", "31", "42"], ["Female", "33", "44"]]
_got = xml_table(["Item", "Group A", "Group B"], *_rows)
check("a first row of names over values is the header", (heads(_got), read_as(_got, "44")[1])
      == (["Item", "Group A", "Group B"], "Group B"), heads(_got))
_got = xml_table([("Guests", 3)], ["Item", "Group A", "Group B"], *_rows)
check("... also under a title over all columns", heads(_got) == ["Guests", "Item", "Group A", "Group B"], heads(_got))
_got = xml_table(["Item", ("Guests", 2)], [None, "Group A", "Group B"], *_rows)
check("... and the row under a heading over several columns", read_as(_got, "44")[1] == "Guests / Group B", read_as(_got, "44"))
_got = xml_table(["Item", ("Guests", 2)], ["Age", "51", "62"], *_rows)
check("... unless that row has values", heads(_got) == ["Item", "Guests"], heads(_got))
_got = xml_table(["Item", "Group A", "Group B"], ["Other", "none", "all"], *_rows)
check("... or no heading over several columns is above it", heads(_got) == ["Item", "Group A", "Group B"], heads(_got))
for _value in ("35", "Yes"):
    _got = xml_table(["Item", "Group A", _value], *_rows)
    check(f"a first row with a value is no header ({_value})", heads(_got) == [], heads(_got))
_got = xml_table(["Sex", "Group A", None, None], *[r + ["5"] for r in _rows])
check("... nor one with texts in half of the columns or fewer", heads(_got) == [], heads(_got))
_got = xml_table(["Step", "Search", "Hits"], ["1", "guest", "35"], ["2", "visitor", "46"])
check("... nor one over as many columns of words as of values", heads(_got) == [], heads(_got))
_got = xml_table(["Item", "Group A", "Group B"])
check("... nor the only row", heads(_got) == [], heads(_got))
_got = xml_table([("Guests", 3)])
check("... or the only title", heads(_got) == [], heads(_got))
_got = xml_table(["Male", "31", "42"], ["Item", "Group A", "Group B"], ["Female", "33", "44"], head=1)
check("a marked header stays as it is", heads(_got) == ["Male", "31", "42"], heads(_got))

# Boxes: running text of the part that they stand in, with their title as the section
BOXED = """<article><front><article-meta><title-group><article-title>A made-up title</article-title></title-group></article-meta></front>
<body><sec><title>Methods</title><p>We asked the people twice.</p>
<boxed-text><label>Box 1</label><caption><title>What the readers said</title></caption><p>"I read at home."</p>
<sec><title>Second talk</title><p>"I read in the hall."</p></sec></boxed-text><p>They were asked again in May.</p>
<boxed-text><p>A box without a title.</p></boxed-text>
<boxed-text><title>Key points</title><p>The hall was full.</p></boxed-text></sec></body>
<floats-group><boxed-text><caption><title>Highlights</title></caption><p>Most people read at home.</p></boxed-text>
<fig><label>Figure 1</label><caption><p>The hall of the town.</p></caption></fig></floats-group></article>"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "boxed.nxml"
    path.write_text(BOXED, encoding="utf-8")
    _rows = [(r["part"], r["section"], r["sentence"], r["is_heading"]) for r in extract_sentences_xml(path)][1:]
check("a box is text of the part it stands in, and its title is the section until it ends",
      _rows[1:10] == [("methods", "Methods", "We asked the people twice.", False),
                      ("methods", "Box 1 What the readers said", "Box 1 What the readers said", True),
                      ("methods", "Box 1 What the readers said", '"I read at home."', False),
                      ("methods", "Second talk", "Second talk", True),
                      ("methods", "Second talk", '"I read in the hall."', False),
                      ("methods", "Methods", "They were asked again in May.", False),
                      ("methods", "Methods", "A box without a title.", False),
                      ("methods", "Key points", "Key points", True),
                      ("methods", "Key points", "The hall was full.", False)], _rows)
check("a box among the floats at the end of the article is text of an unknown place",
      _rows[10:12] == [("other", "Highlights", "Highlights", True), ("other", "Highlights", "Most people read at home.", False)], _rows[10:])
check("... and the figures there stay figures", [r[0] for r in _rows[12:]] == ["tables_figures"] * 2, _rows[12:])
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "boxed.nxml"
    path.write_text(BOXED.replace("<title>What the readers said</title>", "<title>What the readers said</title><p>They were asked in May.</p>"), encoding="utf-8")
    _rows = [(r["part"], r["section"], r["sentence"], r["is_heading"]) for r in extract_sentences_xml(path)][1:]
check("a paragraph in the caption of a box is text of the box",
      _rows[2:5] == [("methods", "Box 1 What the readers said", "Box 1 What the readers said", True),
                     ("methods", "Box 1 What the readers said", "They were asked in May.", False),
                     ("methods", "Box 1 What the readers said", '"I read at home."', False)], _rows[:6])

# Powers of ten: the exponent, raised in the XML, keeps its place after "^"
from sentences import normalise_hyphens  # noqa: E402
from xml_text import tex_text, text_of  # noqa: E402


def said(inner):
    return text_of(ET.fromstring(f"<p>{inner}</p>"))


for _name, _inner, _want in [
        ("a power of ten", "5 \u00d7 10<sup>5</sup> seeds", "5 \u00d7 10^5 seeds"),
        ("... with a minus sign", "p = 1.2 \u00d7 10<sup>\u22125</sup>.", "p = 1.2 \u00d7 10^-5."),
        ("... with an en dash and a space", "10<sup>\u2013 7</sup> g", "10^-7 g"),
        ("... with a plus sign", "10<sup>+2</sup> g", "10^+2 g"),
        ("... in italics", "10<sup><italic>6</italic></sup> seeds", "10^6 seeds"),
        ("... after a letter x", "5x10<sup>6</sup>, x10<sup>3</sup>", "5x10^6, x10^3"),
        ("... after a letter x that starts the text", "x10<sup>3</sup>", "x10^3"),
        ("... with a point in it", "10<sup>4.5</sup> seeds", "10^4.5 seeds"),
        ("... a range of exponents", "10<sup>3\u20134</sup> seeds", "10^3\u20134 seeds"),
        ("... an exponent with its error", "10<sup>5.7 \u00b1 0.1</sup> seeds", "10^5.7 \u00b1 0.1 seeds"),
        ("... a range", "10<sup>\u22126</sup>\u201310<sup>\u22128</sup> g", "10^-6\u201310^-8 g"),
        ("... the sign raised alone", "1.2 \u00d7 10<sup>\u2212</sup>4 g", "1.2 \u00d7 10^-4 g"),
        ("... sign and digit raised one by one", "about 10<sup>\u2212</sup><sup>4</sup> g", "about 10^-4 g"),
        ("... in raised characters", "5 \u00d7 10\u2075 and 10\u207b\u00b9\u00b2 and 10-\u2076", "5 \u00d7 10^5 and 10^-12 and 10^-6"),
        ("... but not raised numbers with a comma or a dash", "in 10\u00b9,\u00b2 and 10\u00b9\u207b\u00b3 towns", "in 10\u00b9,\u00b2 and 10\u00b9\u207b\u00b3 towns"),
        ("... nor more than three", "in 10\u00b9\u00b2\u00b3\u2074 towns", "in 10\u00b9\u00b2\u00b3\u2074 towns"),
        ("... in MathML", "<math><mn>3</mn><mo>\u00d7</mo><msup><mn>10</mn>\n<mrow><mo>\u2212</mo><mn>4</mn></mrow></msup></math>",
         "3\u00d710^-4"),
        ("... in MathML with a prefix", '<m:math xmlns:m="urn:m"><m:msup><m:mn>10</m:mn><m:mn>4</m:mn></m:msup></m:math>', "10^4"),
        ("a square is no power of ten", "110<sup>2</sup> and 5 m<sup>2</sup> and 0.10<sup>3</sup>", "1102 and 5 m2 and 0.103"),
        ("nor is the end of a name", "CD10<sup>+</sup> and IL-10<sup>3</sup> and CD10<sup>5</sup>", "CD10+ and IL-103 and CD105"),
        ("nor a sign alone", "10<sup>+</sup> and 10<sup>\u2212</sup>/<sup>\u2212</sup> mice", "10+ and 10-/- mice"),
        ("nor a sign before a digit of the line, without a times sign", "met 10<sup>\u2212</sup>4 men", "met 10-4 men"),
        ("nor a ten that is raised or stands under an exponent of its own", "<math><mn>10</mn><msup><mn>2</mn><mn>3</mn></msup></math>", "1023"),
        ("nor letters", "the 10<sup>th</sup> street", "the 10th street"),
        ("nor a digit with letters", "the 10<sup>1st</sup> street", "the 101st street"),
        ("nor a citation", 'in 10<sup><xref ref-type="bibr" rid="R3">3</xref></sup> towns', "in 10[3] towns"),
        ("nor several numbers", "in 10<sup>3,4</sup> towns", "in 103,4 towns"),
        ("nor a lowered number", "log10<sub>2</sub> and 10<sub>2</sub>", "log102 and 102")]:
    _got = normalise_hyphens(said(_inner))
    check(_name, _got == _want, (_got, _want))
for _tex, _want in [(r"$$1.2 \times 10^{-5}$$", "1.2 \u00d7 10^-5"), ("10^6", "10^6"), (r"{10^{ - 3}}", "10^-3"), (r"{10}^{4}", "10^4"),
                    ("I^2 = 10", "I2 = 10"), (r"x_{10}^2 + 110^{3}", "x102 + 1103"), (r"10^{\circ}C", "10\u00b0C")]:
    _got = normalise_hyphens(tex_text(_tex))
    check(f"TeX: {_tex}", _got == _want, _got)

# a back-matter section in the Introduction, or under a heading that says nothing
def parts_of(body):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "parts.xml"
        path.write_text(f"<article><body>{body}</body></article>", encoding="utf-8")
        return {x["sentence"]: x["part"] for x in extract_sentences_xml(path) if not x["is_heading"]}


_file = '<sec sec-type="supplementary-material"><title>Additional file</title><p>A map.</p></sec>'
_got = parts_of(f'<sec sec-type="intro"><title>Introduction</title><p>Tea is old.</p>{_file}<p>Towns have halls.</p><sec><title>Our aim</title><p>We count cups.</p></sec></sec>'
                '<sec><title>The halls</title><p>Halls are warm.</p></sec>')
check("back matter in the Introduction does not go on after it", _got == {
    "Tea is old.": "introduction", "A map.": "back_matter", "Towns have halls.": "introduction", "We count cups.": "introduction", "Halls are warm.": "other"}, _got)
_got = parts_of('<sec sec-type="intro"><title>Introduction</title><p>Tea is old.</p><sec><title>Methods</title><p>We asked.</p></sec><sec><title>The halls</title><p>Halls are warm.</p></sec></sec>')
check("... Methods that start in it do", _got == {"Tea is old.": "introduction", "We asked.": "methods", "Halls are warm.": "methods"}, _got)
_got = parts_of('<sec><title>Funding</title><p>None.</p></sec><sec><title>The halls</title><p>Halls are warm.</p></sec>')
check("... and back matter at the top level does", _got == {"None.": "back_matter", "Halls are warm.": "back_matter"}, _got)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
