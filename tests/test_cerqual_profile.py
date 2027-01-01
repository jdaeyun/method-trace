"""The GRADE-CERQual profile (draft): made-up sentences, each with the
(dimension, item) rows it should give, and the section it stands in.
Each sentence is searched alone, so `near` sees only it and its heading
(the heading itself gives no row: a table caption is a sentence of its
own in a paper)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from matcher import keep_parts, load_profile, search  # noqa: E402
from supplements import mark_cues  # noqa: E402

profile = load_profile(ROOT / "config/profiles/cerqual.yaml")

CERQ = {("naming", "CERQual named")}
FULL = CERQ | {("naming", "GRADE-CERQual named")}

# (sentence, section, part, rows wanted)
CASES = [
    # names
    ("We assessed confidence in each review finding using GRADE-CERQual.", "Methods", "methods",
     FULL | {("words", "Confidence used")}),
    ("We used the GRADE CERQual approach.", "Methods", "methods", FULL),
    ("The CERQual approach was applied.", "Methods", "methods", CERQ),
    ("The GRADECERQual approach was applied.", "Methods", "methods", FULL),
    ("A CERQual-based assessment was made.", "Methods", "methods", CERQ),
    # "confidence": not the words of the name written out
    ("CERQual (Confidence in the Evidence from Reviews of Qualitative research) was used.",
     "Methods", "methods", CERQ),
    ("We have moderate confidence in the review findings.", "Results", "results",
     {("words", "Confidence used"), ("confidence_levels", "Moderate confidence")}),
    ("Confidence intervals were not computed.", "Methods", "methods", set()),
    # other words with CERQual (for a person)
    ("The quality of the evidence was assessed with CERQual.", "Methods", "methods",
     CERQ | {("words", "Other word with CERQual")}),
    ("The quality of the evidence was high.", "Results", "results", set()),
    # components: near the approach only
    ("The four components were methodological limitations, coherence, adequacy of data and "
     "relevance.", "Methods", "methods",
     {("components", "Methodological limitations"), ("components", "Coherence"),
      ("components", "Adequacy"), ("components", "Relevance")}),
    ("The relevance of each study to the question was discussed.", "Discussion", "discussion",
     set()),
    ("The relevance of each study to the finding was judged.", "Confidence in the findings",
     "methods", {("components", "Relevance")}),
    ("Coherence of the themes was checked by a second author.", "Analysis", "methods", set()),
    ("Cohesion and methodological quality were assessed for each finding with CERQual.",
     "Methods", "methods", CERQ | {("components", "Component under another name")}),
    # levels of concern: the words of the guidance, in a list too
    ("Each component was rated no or very minor, minor, moderate or serious concerns.",
     "Methods", "methods",
     {("concern_levels", "No or very minor concerns"), ("concern_levels", "Minor concerns"),
      ("concern_levels", "Moderate concerns"), ("concern_levels", "Serious concerns")}),
    ("There were very minor concerns about adequacy.", "Results", "results", set()),
    ("No or very minor concerns", "Table 3. Evidence Profile", "tables_figures",
     {("concern_levels", "No or very minor concerns")}),
    ("Minor concerns about coherence", "Table 3. Evidence Profile", "tables_figures",
     {("concern_levels", "Minor concerns"), ("components", "Coherence")}),
    ("There were major concerns about relevance.", "Results", "results", set()),
    ("Serious adverse events were rare.", "Results", "results", set()),
    # levels of confidence
    ("Findings were graded high, moderate, low or very low confidence.", "Methods", "methods",
     {("confidence_levels", "High confidence"), ("confidence_levels", "Moderate confidence"),
      ("confidence_levels", "Low confidence"), ("confidence_levels", "Very low confidence")}),
    ("Very low confidence", "Table 2. Summary of qualitative findings", "tables_figures",
     {("confidence_levels", "Very low confidence")}),
    ("We had low certainty in this estimate.", "Results", "results", set()),
    # tables
    ("The Summary of Qualitative Findings table is given below.", "Results", "results",
     {("tables", "Summary of Qualitative Findings")}),
    ("See the SoQF table and the evidence profiles in Additional file 4.", "Results", "results",
     {("tables", "Summary of Qualitative Findings"), ("tables", "Evidence Profile")}),
    ("A summary of findings table is given.", "Results", "results",
     {("tables", "Summary of findings table (other name)")}),
    # guidance cited by name and year: only with the work in the references
    # (tests/test_citations.py checks reference lists), so nothing here
    ("Lewin et al. 2018 describe the approach.", "Methods", "methods", set()),
    # signals for a person
    ("Studies were appraised with CASP and CERQual.", "Quality appraisal", "methods",
     CERQ | {("fidelity_signals", "CERQual in a quality appraisal section")}),
    ("CERQual was then applied to each finding.", "Quality appraisal and confidence in the "
     "findings", "methods", CERQ),
    ("Coherence was judged as consistency within and across studies.", "Methods", "methods",
     {("fidelity_signals", "Coherence as consistency across studies")}),
    ("Results were consistent across studies.", "Results", "results", set()),
    # all parts are read but the references
    ("The CERQual approach was applied.", "References", "references", set()),
    ("The CERQual approach was applied.", "Table 2", "tables_figures", CERQ),
]

failed = 0
# the 2018 series cited by first author and year, with the work in the
# reference list; so is the paper of 2015
REF = ("Lewin S, Booth A, Glenton C, et al. Applying GRADE-CERQual to qualitative evidence "
       "synthesis findings: introduction to the series. Implement Sci. 2018;13:2.")
CITED = (("We followed the guidance (Lewin et al., 2018).", True),
         ("We followed the guidance (Lewin 2018).", True),
         ("We followed the guidance (Lewin, Bohren, et al., 2018).", True),
         ("We followed the guidance (Lewin, Booth, Glenton et al. 2018).", True),
         ("As Munthe-Kaas, Glenton, et al. (2018) describe.", True),
         ("We followed Lewin, Smith, Jones and Brown (2018).", False),
         ("We followed the guidance (Lewin et al., 2015).", False))
REF_2015 = ("Lewin S, Glenton C, Munthe-Kaas H, et al. Using qualitative evidence in decision making for "
            "health and social interventions: an approach to assess confidence. PLoS Med. 2015;12:e1.")
CITED_2015 = (("We followed the guidance (Lewin et al., 2015).", True),
              ("As Lewin (2015) writes, each finding is judged.", True),
              ("We followed the guidance (Lewin et al., 2018).", False),
              ("We followed the guidance (Booth et al., 2015).", False))
for cited, ref, item in ((CITED, REF, "Implementation Science series (2018)"),
                         (CITED_2015, REF_2015, "Lewin et al. 2015"),
                         ([(text, False) for text, _ in CITED_2015], "Booth A. Another book. 2015.", "Lewin et al. 2015")):
    for text, want in cited:
        rows = search([text, ref], profile, sections=["Methods", "References"],
                      parts=["methods", "references"])
        got = any(r["item"] == item and r["sentence"] == text for r in keep_parts(rows, profile))
        if got != want:
            failed += 1
            print(f"NG cited, {item}: {text} -> {got} (want {want})")
# a supplementary file: the levels and the two tables count with every match, a name or a component does not
IN_A_FILE = (("No or very minor concerns about coherence and relevance",
              {"No or very minor concerns": "yes", "Coherence": "", "Relevance": ""}),
             ("Minor, moderate and serious concerns", {"Minor concerns": "yes", "Moderate concerns": "yes", "Serious concerns": "yes"}),
             ("High, moderate, low or very low confidence",
              {"High confidence": "yes", "Moderate confidence": "yes", "Low confidence": "yes", "Very low confidence": "yes"}),
             ("CERQual Evidence Profile", {"Evidence Profile": "yes", "CERQual named": ""}),
             ("Summary of Qualitative Findings table", {"Summary of Qualitative Findings": "yes"}),
             ("Summary of findings table", {"Summary of findings table (other name)": ""}))
for text, want in IN_A_FILE:
    rows = mark_cues(search([text], profile, sections=["S2_Profile"], parts=["supplement"]), profile)
    got = {r["item"]: r["supplement_cue"] for r in rows if r["dimension"] != "words"}
    if got != want:
        failed += 1
        print(f"NG in a file: {text} -> {got} (want {want})")
for sentence, section, part, want in CASES:
    rows = search([sentence], profile, sections=[section], parts=[part])
    got = {(r["dimension"], r["item"]) for r in keep_parts(rows, profile) if not r.get("negation_suspected")}
    if got != want:
        failed += 1
        print(f"NG {sentence} -> {sorted(got)} (want {sorted(want)})")
total = len(CASES) + len(CITED) + 2 * len(CITED_2015) + len(IN_A_FILE)
print(f"{total - failed}/{total} passed")
sys.exit(1 if failed else 0)
