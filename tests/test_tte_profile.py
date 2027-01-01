"""The target trial emulation profile (draft): made-up Methods sentences,
each with the (dimension, item) rows it should give."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from matcher import keep_parts, load_profile, search  # noqa: E402

profile = load_profile(ROOT / "config/profiles/target_trial_emulation.yaml")

CASES = [
    ("The protocol of the target trial and its emulation are summarised in Table 1.",
     {("protocol_table", "Protocol table cited")}),
    ("Protocol component | Target trial | Emulation using observational data",
     {("protocol_table", "Protocol table headings")}),
    ("Table 1 shows the baseline characteristics of the cohort.", set()),
    ("Eligible individuals were adults with type 2 diabetes and no prior use of the drug.",
     {("protocol", "Eligibility criteria")}),
    ("Two treatment strategies were compared: initiation of drug A or no initiation.",
     {("protocol", "Treatment strategies")}),
    ("Individuals were assigned to the strategy consistent with their data at baseline.",
     {("protocol", "Assignment procedure")}),
    ("Nurses were assigned to a primary care team.", set()),
    ("Follow-up started at time zero, the date of the first prescription.",
     {("protocol", "Start of follow-up (time zero)")}),
    ("Individuals were followed until the earliest of death, the outcome or 31 December 2022.",
     {("protocol", "End of follow-up")}),
    ("The primary outcome was hospital admission for heart failure.",
     {("protocol", "Outcomes")}),
    ("We estimated the observational analogue of the intention-to-treat effect.",
     {("protocol", "Causal contrast")}),
    ("Hazard ratios were estimated with Cox regression.",
     {("protocol", "Statistical analysis")}),
    ("Eligibility, treatment assignment and time zero were aligned to avoid bias.",
     {("time_zero_alignment", "Time zero aligned"), ("protocol", "Assignment procedure"),
      ("protocol", "Eligibility criteria"), ("protocol", "Start of follow-up (time zero)")}),
    ("We used stabilised inverse probability of treatment weights.",
     {("confounding", "Inverse probability weighting")}),
    ("An E-value was computed for the main estimate.",
     {("sensitivity", "E-value")}),
    ("The study protocol was registered on ClinicalTrials.gov before data were analysed.",
     {("registration", "Registered or published protocol")}),
    ("Eligibility criteria were taken from the pivotal trial (NCT01234567).",
     {("protocol", "Eligibility criteria")}),
    ("The analysis code is available on GitHub.",
     {("availability", "Code available")}),
    ("Data were available from 2007 to 2018.", set()),
    # a statement that data or code are not shared counts (the item is
    # whether availability is stated), so the negation is not checked
    ("Individual-level data are not publicly available because of privacy rules.",
     {("availability", "Data available")}),
    ("Analysis code is not available.", {("availability", "Code available")}),
    ("The study is reported following the TARGET Statement.", {("guidelines", "TARGET")}),
    ("Table 1 summarizes the emulated target trial.", {("protocol_table", "Protocol table cited")}),
    ("Table 1 shows baseline characteristics of patients in the emulated target trial.", set()),
    ("Eligible individuals were assigned at baseline to the treatment strategy that matched "
     "their data.", {("protocol", "Treatment strategies"), ("protocol", "Eligibility criteria")}),
    ("Missing covariates were imputed by predictive mean matching.", set()),
    ("We used inverse probability of treatment and censoring weights.",
     {("confounding", "Inverse probability weighting")}),
    ("All analyses were performed using R, version 4.4.0.", {("software", "R")}),
    ("Analyses were done in R (4.3.1).", {("software", "R")}),
    ("The study is reported following the STROBE guidelines.",
     {("guidelines", "STROBE")}),
    ("Analyses were done in R version 4.3.1 and SAS 9.4.",
     {("software", "R"), ("software", "SAS")}),
    # where the data come from
    ("Data were obtained from the national prescription registry.", {("data_source", "Data source")}),
    ("The data source was a claims database of one region.", {("data_source", "Data source")}),
    ("We used electronic health records of twelve clinics.", {("data_source", "Data source")}),
    ("Data on diet were not in the registry.", set()),
    ("We did not collect new data.", set()),
    # a negation reaches into the brackets (bracket_isolates_negation: false)
    ("We did not adjust for the differences (inverse probability weighting).", set()),
    ("We adjusted for the differences (inverse probability weighting).",
     {("confounding", "Inverse probability weighting")}),
]
# the parts that are read: the Methods, and a section on availability for that alone
PLACED = [
    ("Hazard ratios were estimated with Cox regression.", "Results", "results", set()),
    ("The data are available on request.", "Acknowledgements", "back_matter", set()),
    ("The data are available on request.", "Data availability", "back_matter", {("availability", "Data available")}),
    ("An E-value was computed for the main estimate.", "Data availability", "back_matter", set()),
]

failed = 0
CASES = [(sentence, "Methods", "methods", want) for sentence, want in CASES] + PLACED
for sentence, section, part, want in CASES:
    rows = keep_parts(search([sentence], profile, sections=[section], parts=[part]), profile)
    # rows marked as a possible negation do not count (as in judge.py)
    got = {(r["dimension"], r["item"]) for r in rows if not r.get("negation_suspected")}
    if got != want:
        failed += 1
        print(f"NG {sentence} -> {sorted(got)} (want {sorted(want)})")
print(f"{len(CASES) - failed}/{len(CASES)} passed")
sys.exit(1 if failed else 0)
