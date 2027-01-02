"""The transparency profile (draft): made-up sentences, each with the
(dimension, item) rows it should give, and the section it stands in.
And the examples in the comments of the profile."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from check_rules import comment_examples  # noqa: E402
from matcher import keep_parts, load_profile, search  # noqa: E402

PROFILE = ROOT / "config/profiles/transparency.yaml"
profile = load_profile(PROFILE)

# (sentence, section, part, rows wanted)
CASES = [
    ("The authors declare no competing financial interests.", "Notes", "back_matter",
     {("coi", "Competing interests statement")}),
    ("None.", "Conflicts of interest", "back_matter",
     {("coi", "Competing interests section")}),
    ("Financial disclosures: the authors had nothing to disclose.", "Notes", "back_matter",
     {("coi", "Competing interests statement")}),
    ("This work was supported by the National Science Foundation (grant no. 1234567).",
     "Acknowledgements", "back_matter", {("funding", "Funded by"), ("funding", "Study funded by")}),
    ("Grant Agency of Somewhere 98765", "Funding", "back_matter",
     {("funding", "Funding section")}),
    ("The authors received no specific funding for this work.", "Funding", "back_matter", set()),
    ("This finding is supported by earlier studies.", "Discussion", "discussion", set()),
    ("AB has received grants from a device company.", "Competing interests", "back_matter",
     {("coi", "Competing interests section")}),
    ("Open access funding provided by the university library.", "Funding", "back_matter",
     set()),
    ("The trial was registered at ClinicalTrials.gov (NCT01234567).", "Methods", "methods",
     {("registration", "Registry identifier"), ("registration", "Registered")}),
    ("A trial of a similar drug is under way (NCT07654321).", "Discussion", "discussion",
     set()),
    ("Images were registered to the anatomical scan.", "Methods", "methods", set()),
    ("The review protocol was registered in PROSPERO.", "Methods", "methods",
     {("registration", "Registered")}),
    ("The sequencing data have been deposited in the Gene Expression Omnibus under accession "
     "number GSE123456.", "Data availability", "back_matter",
     {("data_sharing", "Data in a repository or accession"), ("data_sharing", "Accession number"),
      ("data_sharing", "Data availability section")}),
    ("Expression data were downloaded from GEO (GSE654321).", "Methods", "methods", set()),
    ("All relevant data are within the paper and its supporting information files.",
     "Data availability", "back_matter",
     {("data_sharing", "Data in the article or its supplements")}),
    ("The data are available from the corresponding author on reasonable request.",
     "Data availability", "back_matter", set()),
    ("The analysis code is available on GitHub (https://github.com/example/analysis).",
     "Methods", "methods", {("code_sharing", "Code available")}),
    ("Reads were trimmed with a published tool (https://github.com/example/trimmer).",
     "Methods", "methods", set()),
    ("This paper does not report original code.", "Data and code availability", "back_matter",
     set()),
    ("The study is reported according to the STROBE guidelines.", "Methods", "methods",
     {("reporting_guideline", "Reporting guideline followed")}),
    ("Two reviewers assessed the quality of reporting with the CONSORT checklist.",
     "Methods", "methods", set()),
    # December 2026: flow diagrams, full names, more funding and sharing wording
    ("Figure 1. CONSORT flow diagram of the participants.", "Figure 1.", "tables_figures",
     {("reporting_guideline", "Reporting guideline followed")}),
    ("The trial is reported following the Consolidated Standards of Reporting Trials.",
     "Methods", "methods", {("reporting_guideline", "Reporting guideline named in full")}),
    ("JD acknowledges funding from the Example Research Council.", "Acknowledgements",
     "back_matter", {("funding", "Funding acknowledged")}),
    ("We thank the Example Trust for funding this project.", "Acknowledgements",
     "back_matter", {("funding", "Funding acknowledged")}),
    ("This work was supported in part by the U.S. Department of Energy.", "Acknowledgements",
     "back_matter", {("funding", "Funded by"), ("funding", "Study funded by")}),
    ("One or more authors declared a potential conflict of interest or source of funding: "
     "AB received speaking fees.", "Notes", "back_matter",
     {("coi", "Competing interests statement")}),
    ("Data and analysis scripts can be found at https://osf.io/abcde/.", "Methods", "methods",
     {("data_sharing", "Data in a repository or accession"),
      ("code_sharing", "Code available")}),
    ("Simulation codes are available on Zenodo (https://zenodo.org/records/1234567) "
     "or on request.", "Methods", "methods", {("code_sharing", "Code available")}),
    ("Financial support", "Funding", "back_matter", set()),
    # review 10
    ("The R code that was used for this analysis is available on GitHub "
     "(https://github.com/example/analysis).", "Methods", "methods",
     {("code_sharing", "Code available")}),
    ("Source data are provided with this paper.", "Data availability", "back_matter",
     {("data_sharing", "Data in the article or its supplements"),
      ("data_sharing", "Data availability section")}),
    ("We deposited the raw data in Zenodo.", "Methods", "methods",
     {("data_sharing", "Data in a repository or accession")}),
    ("The raw data supporting the conclusions of this article will be made available by the "
     "authors, without undue reservation.", "Data availability statement", "back_matter", set()),
    ("The data can be downloaded from Zenodo (https://zenodo.org/records/1).", "Methods",
     "methods", {("data_sharing", "Data in a repository or accession")}),
    ("AB received a grant from the Example Trust.", "Acknowledgements", "back_matter",
     {("funding", "Funded by")}),
    ("This work was supported by the Example Trust.", "Conclusion", "discussion",
     {("funding", "Study funded by")}),
    ("Earlier trials were funded by the manufacturer.", "Introduction", "introduction", set()),
    ("Disclosure statement: the authors hold no relevant affiliations.", "Notes",
     "back_matter", {("coi", "Competing interests statement")}),
    # review 13: a data-repository DOI with no data words counts as data,
    # but not when the sentence names code only, or in a code-only section
    ("The supporting files are at https://doi.org/10.5281/zenodo.1234567.", "Methods",
     "methods", {("data_sharing", "Data in a repository or accession")}),
    ("Scripts are available at https://doi.org/10.5281/zenodo.1234567.", "Methods",
     "methods", {("code_sharing", "Code available")}),
    # Science journals: one statement for data and code
    ("All data and code needed to evaluate the conclusions are in the paper.",
     "Data, code, and materials availability", "back_matter",
     {("code_sharing", "Code availability section"),
      ("data_sharing", "Data in the article or its supplements")}),
    ("https://doi.org/10.5281/zenodo.1234567", "Code availability", "back_matter", set()),
    ("The data and scripts are at https://doi.org/10.5281/zenodo.1234567.", "Methods",
     "methods", {("data_sharing", "Data in a repository or accession")}),
    # funding: more wordings of a funder thanked or named
    ("AB acknowledges funding support from the Example Science Foundation (52000).",
     "Acknowledgements", "back_matter", {("funding", "Funding acknowledged")}),
    ("The authors acknowledge support from the Example Research Council (1234).",
     "Acknowledgements", "back_matter", {("funding", "Funding acknowledged")}),
    ("We acknowledge the support of our colleagues in the clinic.", "Acknowledgements",
     "back_matter", set()),
    ("AB wishes to acknowledge the support of the APC central fund of the university.",
     "Acknowledgements", "back_matter", set()),
    ("CD thanks the Example Council for a Discovery Grant.", "Acknowledgements",
     "back_matter", {("funding", "Funding acknowledged")}),
    ("CD thanks EF for help with the grant.", "Acknowledgements", "back_matter", set()),
    ("We acknowledge the Example Council, the Heart Trust of the northern region, the "
     "Lung Trust and the Ministry of Health for funding the cohort.", "Acknowledgements",
     "back_matter", {("funding", "Funding acknowledged")}),
    ("GH would like to thank the Example Trust for partial financial support.",
     "Acknowledgements", "back_matter", {("funding", "Funding acknowledged")}),
    ("Financial support for the development of this work was supplied by the Example Council.",
     "Acknowledgements", "back_matter", {("funding", "Study funded by")}),
    ("A.B. was funded by the Example Science Foundation (grant 12).", "Conclusions",
     "discussion", {("funding", "Study funded by")}),
    ("The study was funded by the manufacturer.", "Conclusions", "discussion", set()),
    # the study itself as the subject counts also under "Disclosures"
    ("This study was funded by Example Pharmaceuticals.", "Disclosures", "back_matter",
     {("funding", "Study funded by"), ("coi", "Competing interests section")}),
    ("AB was funded by Example Pharmaceuticals.", "Disclosures", "back_matter",
     {("coi", "Competing interests section")}),
    # the study's own funding beside the open-access fee; the fee alone is none
    ("This work, as well as its open access publication fee, was funded by the Example Trust.",
     "Funding", "back_matter", {("funding", "Funded by"), ("funding", "Funding section")}),
    ("This study was supported by the Example Foundation and open access funding by the "
     "university.", "Acknowledgements", "back_matter",
     {("funding", "Funded by"), ("funding", "Study funded by")}),
    ("This work was supported by open access funding of the Example Foundation.",
     "Acknowledgements", "back_matter", set()),
    # no funding
    ("Research funding: None declared.", "Funding", "back_matter", set()),
    ("Study funding.", "Funding", "back_matter", set()),
    ("This research was done without the receipt of any grant.", "Financial support",
     "back_matter", set()),
    # money to an author's institution, or an author's employer: a competing interest
    ("The institution of one or more of the authors (AB) has received, during the study "
     "period, funding from Example Devices.", "Funding", "back_matter",
     {("coi", "Competing interests statement")}),
    ("One author (AB) is an employee of Example Devices.", "Funding", "back_matter", set()),
    # not a statement on funding
    ("Catherine Grant: c.grant@example.org", "Contact", "back_matter", set()),
    ("The analysis was supported by using a software program of the university.",
     "Methods", "methods", set()),
    ("This is an open access article under the Creative Commons Attribution License.",
     "Grant information", "back_matter", set()),
    ("Example Council 98765", "Financing information", "back_matter",
     {("funding", "Funding section")}),
    ("Independent budgets were not planned in the region.", "Financing", "methods", set()),
    # the parts that are read (include_parts): not the references or the tables and figures,
    # but for a guideline in the caption of a figure
    ("This work was supported by the Example Foundation.", "References", "references", set()),
    ("This work was supported by the Example Foundation.", "Table 1", "tables_figures", set()),
    ("CONSORT flow diagram of the trial.", "Table 1", "tables_figures", set()),
    ("CONSORT flow diagram of the trial.", "Figure 1", "tables_figures",
     {("reporting_guideline", "Reporting guideline followed")}),
    ("This work was supported by the Example Foundation.", "Figure 1", "tables_figures", set()),
    # data that will not be public
    ("The interview data will not be made publicly available in a repository.", "Data availability",
     "back_matter", set()),
    ("For privacy reasons the survey data cannot be openly shared in a public repository.", "Methods",
     "methods", set()),
    ("This work does not include any data that must be deposited in a repository.", "Data availability",
     "back_matter", set()),
    # a request in other words; not when the data are also in the paper or at an address
    ("The data are available through the corresponding author.", "Data availability", "back_matter", set()),
    ("The data can be made available after a formal request to the study group.", "Data availability",
     "back_matter", set()),
    ("The data are available by e-mailing the authors.", "Data availability", "back_matter", set()),
    ("The data are available in the main text, or through the corresponding author.", "Data availability",
     "back_matter", {("data_sharing", "Data availability section")}),
    ("The data are available at https://example.org/data; send a request for the codebook.",
     "Data availability", "back_matter", {("data_sharing", "Data availability section")}),
    # access after an approval; a deposit counts also when access is controlled
    ("The data are available to researchers after approval by the steering group.", "Data availability",
     "back_matter", set()),
    ("The records are available to qualified researchers.", "Data availability", "back_matter", set()),
    ("The data are available for hospital staff.", "Data availability", "back_matter", set()),
    ("The data were deposited in the archive of the institute, with access subject to approval.",
     "Data availability", "back_matter", {("data_sharing", "Data availability section")}),
    ("The data collected with the approval of the board are available in the supplement.",
     "Data availability", "back_matter", {("data_sharing", "Data availability section")}),
    # the data of others
    ("The data are available in the cited publications.", "Data availability", "back_matter", set()),
    ("The sources of the data can be found in the references section.", "Data availability",
     "back_matter", set()),
    ("Publicly accessible datasets can be found on the pages of the agency.", "Data availability",
     "back_matter", set()),
    ("These data can be found in the UK Biobank.", "Data availability", "back_matter", set()),
    ("The NHANES data are available in a public repository.", "Methods", "methods", set()),
    ("Our codes for the UK Biobank data are available at the address below.", "Data availability",
     "back_matter", {("data_sharing", "Data availability section")}),
    ("The data taken from the included studies are available as an additional file.",
     "Data availability", "back_matter", {("data_sharing", "Data availability section")}),
    # a sentence on code alone, in a section on data
    ("All scripts are available on a public server.", "Data availability", "back_matter", set()),
    ("All scripts and data are available on a public server.", "Data availability", "back_matter",
     {("data_sharing", "Data availability section")}),
    # a registration, a protocol or a checklist is not the data
    ("The review was registered (https://doi.org/10.17605/OSF.IO/ABCDE).", "Methods", "methods",
     {("registration", "Registered")}),
    ("The protocol is available on a public server.", "Data availability", "back_matter", set()),
    ("The completed checklist is available on a public server.", "Data availability", "back_matter", set()),
    ("The protocol and the data are available on a public server.", "Data availability", "back_matter",
     {("data_sharing", "Data availability section")}),
    # funding in the results is other studies' or the participants'; the
    # wording some funders ask for
    ("Most of the included trials were funded by public agencies.", "Results", "results", set()),
    ("This project was funded in whole, or in part, by the Example Trust.", "Notes", "back_matter",
     {("funding", "Funded by"), ("funding", "Study funded by")}),
    ("The workshops were funded in whole or in part by the Example Trust.", "Notes", "back_matter",
     {("funding", "Funded by")}),
    # "with the support of" needs a word of funding: not a program or a helper
    ("The plots were drawn with the support of a spreadsheet.", "Methods", "methods", set()),
    ("The plots were drawn with the financial support of a colleague.", "Notes", "back_matter",
     {("funding", "Funded by")}),
    ("The survey was carried out with the support of the Example Foundation.", "Notes",
     "back_matter", {("funding", "Funded by")}),
    # registered by the authors, to a register, and a number beside PROSPERO
    ("We registered this scoping review in PROSPERO.", "Methods", "methods",
     {("registration", "Registered")}),
    ("Registered to PROSPERO, the search covered two databases.", "Abstract", "abstract",
     {("registration", "Registered")}),
    ("The methods were published beforehand (PROSPERO CRD42000000001).", "Methods", "methods",
     {("registration", "Registry identifier")}),
    # the number of another trial in the discussion; education before
    # registration; people and images registered
    ("The results of a trial with the identifier NCT07654321 are awaited.", "Discussion",
     "discussion", set()),
    ("The results of a trial with the identifier NCT07654321 are given here.", "Methods",
     "methods", {("registration", "Registry identifier")}),
    ("Nine students of a pre-registration midwifery programme took part.", "Methods", "methods",
     set()),
    ("The analysis of the scans, which were registered to a template, used two models.", "Methods",
     "methods", set()),
    ("For this study the scans were registered to a template.", "Methods", "methods", set()),
    ("The study included adults who were registered with a practice.", "Methods", "methods", set()),
    ("The analysis and the data were registered at OSF.", "Methods", "methods",
     {("registration", "Registered")}),
    # a diagram; names of guidelines that mean something else
    ("PRISMA diagram of the search.", "Figure 1.", "tables_figures",
     {("reporting_guideline", "Reporting guideline followed")}),
    ("Mediation was tested based on PROCESS model 4.", "Methods", "methods", set()),
    ("Fees were paid according to the CRUI-CARE agreement.", "Notes", "back_matter", set()),
    ("The CARE model was the one followed.", "Methods", "methods", set()),
    ("GUIDED HOME CARE was offered twice a week.", "Methods", "methods", set()),
    ("SKILLS IN CARE AND RECOMMENDATIONS FOR PRACTICE", "Conclusion", "back_matter", set()),
    ("The case is described according to the CARE checklist.", "Methods", "methods",
     {("reporting_guideline", "Reporting guideline followed")}),
    # codes of diagnoses and of interviews are not program code
    ("The ICD-10 codes are provided in the supplement.", "Methods", "methods", set()),
    ("The International Classification of Diseases codes are provided in the supplement.", "Methods",
     "methods", set()),
    ("The diagnosis codes are provided in the supplement.", "Methods", "methods", set()),
    ("The code tree is provided in the supplement.", "Methods", "methods", set()),
    ("The R code is provided in the supplement.", "Methods", "methods",
     {("code_sharing", "Code available")}),
    # data at GitHub; a model there is not data
    ("The simulated data are on GitHub (https://github.com/example/sim).", "Methods", "methods",
     {("data_sharing", "Data in a repository or accession")}),
    ("The model is available on GitHub.", "Methods", "methods", set()),
    # the authors paid: somebody paid for the study; also beside "no external funding"
    ("This survey was self-funded.", "Funding", "back_matter",
     {("funding", "Self-funded"), ("funding", "Funding section")}),
    ("Self-funded by the two authors.", "Notes", "back_matter", {("funding", "Self-funded")}),
    ("No external funding was received; the study was self-funded.", "Funding", "back_matter",
     {("funding", "Self-funded")}),
    ("The authors paid for the postage with their own money.", "Notes", "back_matter",
     {("funding", "Self-funded")}),
    ("We used our own savings for the postage.", "Notes", "back_matter", {("funding", "Self-funded")}),
    ("No external funding was received.", "Funding", "back_matter", set()),
    ("The study was not self-funded.", "Notes", "back_matter", set()),
    ("This study was self-funded insurance research.", "Notes", "back_matter", set()),
    ("The study was self-funded in most of the included reports.", "Results", "results", set()),
    ("The survey participants were self-funded.", "Methods", "methods", set()),
    ("The patients paid for the drug with their own money.", "Methods", "methods", set()),
    ("Self-funded insurance plans were included.", "Methods", "methods", set()),
    # data promised for later: only with a deposit named
    ("The data will be made available after publication.", "Data availability", "back_matter", set()),
    ("The data can be made publicly available once the trial has ended.", "Data availability",
     "back_matter", set()),
    ("The data will be shared in a public repository once all analyses are complete.",
     "Data availability", "back_matter", set()),
    ("The data can be made publicly available in a repository after the last visit.", "Methods",
     "methods", set()),
    ("After the last visit the data will be deposited in a repository.", "Methods", "methods", set()),
    ("The data will be deposited in Dryad upon publication.", "Data availability", "back_matter",
     {("data_sharing", "Data in a repository or accession"),
      ("data_sharing", "Data availability section")}),
    ("The data will be made available at https://example.org/data after publication.",
     "Data availability", "back_matter", {("data_sharing", "Data availability section")}),
    # available, and no place named
    ("The data are publicly available.", "Data availability", "back_matter", set()),
    ("All data are available online.", "Data availability", "back_matter", set()),
    ("The data are freely available to everyone without restriction.", "Data availability",
     "back_matter", set()),
    ("The data are available on the website of our institute.", "Data availability", "back_matter",
     {("data_sharing", "Data availability section")}),
    ("The data are available in the supplement.", "Data availability", "back_matter",
     {("data_sharing", "Data availability section")}),
    ("Anonymised data of the COVID-19 survey are publicly available.", "Data availability",
     "back_matter", set()),
    ("The data will be made available in June.", "Data availability", "back_matter", set()),
    ("The staff had no special access to any available data.", "Data availability", "back_matter",
     set()),
    # a deposit without its name: the name is often in the next sentence
    ("The data of this survey can be found in online repositories.", "Data availability",
     "back_matter", {("data_sharing", "Data availability section")}),
    # cut at the end of a column: the place may follow
    ("The data of this survey are available", "Data availability", "back_matter",
     {("data_sharing", "Data availability section")}),
    # the words "paper", "article" and "supporting" name a place only as "in this paper", "supporting information"
    ("The data supporting the findings of this study are publicly available.", "Data availability", "back_matter", set()),
    ("The data of this article will be made available after publication.", "Data availability", "back_matter", set()),
    ("The data supporting this study are available by contacting the corresponding author.", "Data availability", "back_matter", set()),
    ("The data are available in the original article.", "Data availability", "back_matter", set()),
    ("The data can be deposited in a public repository once the trial ends.", "Data availability", "back_matter", set()),
    ("The data are found in the main text.", "Data availability", "back_matter", {("data_sharing", "Data availability section")}),
    ("The data are made publicly available (main text, and the web).", "Data availability", "back_matter",
     {("data_sharing", "Data availability section")}),
    ("Data included in article.", "Data availability", "back_matter", {("data_sharing", "Data availability section")}),
    ("The data supporting this article have been included as part of the ESI.", "Data availability", "back_matter",
     {("data_sharing", "Data availability section")}),
    ("The counts can be found in the supporting information files.", "Data availability", "back_matter",
     {("data_sharing", "Data availability section")}),
    ("The data from the included studies are available at https://example.org/halls.", "Data availability", "back_matter",
     {("data_sharing", "Data availability section")}),
    # an address of the office that decides is no place for the data
    ("Data are available after approval by the lamp office; see https://example.org/halls for the form.", "Data availability", "back_matter", set()),
    # "which was registered" with the name of a registry
    ("The trial, which was registered prospectively at ClinicalTrials.gov, took a year.", "Trial", "methods", {("registration", "Registered")}),
    ("The trial, which was registered via ClinicalTrials.gov, took a year.", "Trial", "methods", {("registration", "Registered")}),
    ("This review, which was registered in INPLASY, took a year.", "Trial", "methods", {("registration", "Registered")}),
    ("The adults who were registered by the nurses came twice.", "Trial", "methods", set()),
    # self-funded beside "no external funding" in one clause, and denied
    ("This study received no external funding and was self-funded.", "Notes", "back_matter", {("funding", "Self-funded")}),
    ("The authors confirm that this study was not self-funded.", "Funding", "back_matter", set()),
    ("The authors confirm that this study was not self-funded.", "Notes", "back_matter", set()),
]

# words of a place, each on its own after "the data are available": the
# data availability section counts
PLACES = [
    "at https://example.org/data", "at www.example.org", "(doi: 11.2222/x)", "(10.5555/12345678)", "[17]",
    "in this article", "in the paper", "in the manuscript", "in the main text", "in the tables", "in the figures",
    "in the appendix", "in the supplement", "as supporting information", "in the additional file",
    "as additional material", "by accession", "as PRJNA000000", "as GSE000000", "on github", "on gitlab", "on osf",
    "on zenodo", "on figshare", "on dryad", "on dataverse", "on mendeley", "on the website of the group",
    "on our web pages", "at the address given", "see below", "at this url", "in the portal of the group",
    "on the homepage of the group", "in the national archives", "under this link", "here", "as in the review", "as in this review",
    "within the publication", "in the published report",
    "in our data repository", "in the university repository", "in the institutional repository", "in the journal repository",
    "in Example Bank", "at Example Bank", "from the Example Bank", "via Example Bank", "through Example Bank",
    "under the Example Licence", "on Example Bank", "by Example Bank", "with Example Bank", "using Example Bank",
    "to Example Bank", "(EXDB)",
]
# the same for data promised for later: whose repository it is names it
LATER = ["in our repository", "in the university repository", "in the institutional repository", "in the journal data repository"]
# not a place
NO_PLACES = [
    "", "online", "in January", "in February", "in March", "in April", "in May", "in June", "in July", "in August",
    "in September", "in October", "in November", "in December", "to COVID-19 researchers", "to Covid researchers",
    "for (re)use", "now [sic]",
]

failed = 0
for start, places, want in (("are available", PLACES, True), ("will be made available", LATER, True),
                            ("can be found", ["here"], True), ("are available", NO_PLACES, False),
                            ("will be made available", ["in a public repository"], False)):
    for place in places:
        sentence = f"The data {start} {place}".strip() + "."
        rows = search([sentence], profile, sections=["Data availability"], parts=["back_matter"])
        got = "Data availability section" in {r["item"] for r in keep_parts(rows, profile)
                                              if not r.get("negation_suspected")}
        if got != want:
            failed += 1
            print(f"NG {sentence} -> {got} (want {want})")
for sentence, section, part, want in CASES:
    rows = search([sentence], profile, sections=[section], parts=[part])
    got = {(r["dimension"], r["item"]) for r in keep_parts(rows, profile) if not r.get("negation_suspected")}
    if got != want:
        failed += 1
        print(f"NG {sentence} -> {sorted(got)} (want {sorted(want)})")

# the quoted examples in the comments of the profile: the pattern below the comment finds them, and not those after "(not"
tried = comment_examples(PROFILE.read_text(encoding="utf-8"))
for place, example, want, found in tried:
    if found != want:
        failed += 1
        print(f"NG example in the comment of {place}: {example!r} (want {want})")
if len(tried) < 50:      # the comments or their examples are not found
    failed += 1
    print(f"NG only {len(tried)} examples in the comments of the profile")
total = 1 + len(CASES) + len(PLACES) + len(LATER) + len(NO_PLACES) + 2 + len(tried)
print(f"{total - failed}/{total} passed")
sys.exit(1 if failed else 0)
