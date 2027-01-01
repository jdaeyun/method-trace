"""Test citations by number (Vancouver style) with made-up sentences."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from citations import cited_numbers, numbered_entries  # noqa: E402
from citations import citation_rows as paper_citation_rows  # noqa: E402
from paper import Paper  # noqa: E402


def citation_rows(sentences, parts, profile, **kw):
    """citation_rows on a Paper made from sentences and their parts."""
    return paper_citation_rows(Paper(sentences, parts=parts), profile, **kw)
from matcher import load_profile, rx  # noqa: E402

profile = load_profile(ROOT / "config/profiles/thematic_synthesis.yaml")
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


# Numbers in the text
for text, expected in [
        ("thematic synthesis [3].", {3}), ("synthesis,3 an inductive method", {3}),
        ("a pro forma.2 Then", {2}), ("clinicians.1–3 Then", {1, 2, 3}),
        ("[[4], p326]", {4}), ("[1, 3-5]", {1, 3, 4, 5}),
        ("kappa = 0.82.", set()), ("SEIPS 2.0 model", set()), ("see p75", set()),
        ("We used NVivo 12.", set()), ("(Thomas & Harden, 2008)", set()),
        ("based on refs. 2–4): first", {2, 3, 4}), ("as one nurse said (ref. 5, p.12)", {5}),
        ("funded by the trust (ref. 10/145/01)", set()),
        ("in two reviews (refs. 3; 6)", {3, 6}), ("project ref. 12-13/2 was", set())]:
    check(f"cited numbers in {text!r}", cited_numbers(text) == expected, cited_numbers(text))

# A numbered list, with one number glued to the entry before it
REFS = ["References", "1.", "Doe J. A study of reviews.", "Med J 2019;1:1-2. 2.",
        "Roe R. Another study.", "3.",
        "Thomas J, Harden A. Methods for the thematic synthesis of qualitative research in systematic reviews.",
        "BMC Med Res Methodol 2008;8:45.", "4 Poe P. Screening.", "5 Moe M. Coding.", "6 Zoe Z. Themes."]
entries = numbered_entries(REFS)
check("numbered list rebuilt", sorted(entries) == [1, 2, 3, 4, 5, 6], sorted(entries))
check("number glued to the entry before", entries[2].startswith("Roe R."), entries.get(2))
lost = ["1. Doe J. A.", "2. Roe R. B.", "3. Poe P. C.", "Moe M. D.", "5. Zoe Z. E.",
        "6. Thomas J, Harden A. Methods.", "7. Loe L. G."]
e = numbered_entries(lost)
check("one lost label: the entries after it are kept",
      sorted(e) == [1, 2, 3, 5, 6, 7] and e[6].startswith("Thomas J") and "Moe M." in e[3], e)
check("two labels lost in a row: the list stops there",
      sorted(numbered_entries(["1. Doe J. A.", "2. Roe R. B.", "3. Poe P. C.", "4. Koe K. D.",
                               "5. Hoe H. F.", "Moe M. D.", "Noe N. E.", "8. Zoe Z. E."]))
      == [1, 2, 3, 4, 5])
check("author-year list is not numbered",
      numbered_entries(["Doe J (2019). A study.", "Roe R (2020). Another."]) == {})

# Rows: a methods sentence that cites [3] counts as citing Thomas & Harden
sentences = ["We used thematic synthesis [3].", "We screened records [4]."] + REFS
parts = ["methods", "methods"] + ["references"] * len(REFS)
rows, numbers = citation_rows(sentences, parts, profile)
check("Thomas & Harden is number 3", numbers == {"Thomas & Harden": [3]}, numbers)
check("one row, for the sentence that cites 3",
      [(r["sentence"], r["item"], r["rule"]) for r in rows]
      == [("We used thematic synthesis [3].", "Thomas & Harden", "numbered_reference:3")], rows)
rows, _ = citation_rows(sentences, parts, profile,
                        existing=[{"sentence": "We used thematic synthesis [3].",
                                   "context_before": "",
                                   "context_after": "We screened records [4]. References",
                                   "item": "Thomas & Harden"}])
check("no second row if the name was already found", rows == [], rows)
# the same sentence written twice (abstract and Methods): a name found in
# one does not stop the citation row of the other
twice_text = ["We used thematic synthesis [3].", "Then we wrote.",
              "We used thematic synthesis [3].", "We screened records [4]."] + REFS
rows, _ = citation_rows(twice_text, ["abstract", "abstract", "methods", "methods"]
                        + ["references"] * len(REFS), profile,
                        existing=[{"sentence": "We used thematic synthesis [3].",
                                   "context_before": "",
                                   "context_after": "Then we wrote. We used thematic synthesis [3].",
                                   "item": "Thomas & Harden"}])
check("a sentence written twice: told apart by the sentences around it",
      [r["context_before"] for r in rows] == ["We used thematic synthesis [3]. Then we wrote."], rows)
both = {**profile, "dimensions": {**profile["dimensions"], "citations": [
    {"name": "Thomas & Harden", "pattern": "zzz", "reference_pattern": "Thomas J"},
    {"name": "Thomas & Harden", "pattern": "zzz", "reference_pattern": "Poe P"}]}}
_, numbers = citation_rows(sentences, parts, both)
check("an item listed twice: the numbers of both entries",
      numbers == {"Thomas & Harden": [3, 4]}, numbers)
rows, _ = citation_rows(["Thematic synthesis,1,2,3,4,5 was not used."] + REFS,
                        ["methods"] + ["references"] * len(REFS), profile)
check("negation after a long citation: the numbers are not words between",
      [r["negation_suspected"] for r in rows] == [True], rows)
# A citation in square brackets is a bracket of its own: a negation
# outside does not reach it, as for "(Braun & Clarke, 2006)" (decision by
# the user, December 2026). A citation glued to the text is not in
# brackets, so the clause around it counts.
for text, negated in [("No new codes were found [3].", False), ("We did not use [3].", False),
                      ("We did not use thematic synthesis,3 as planned.", True)]:
    rows, _ = citation_rows([text] + REFS, ["methods"] + ["references"] * len(REFS), profile)
    check(f"negation of the citation in {text!r}: {negated}",
          [r["negation_suspected"] for r in rows] == [negated], rows)
# An item listed twice (the second entry without pattern_if_listed):
# no KeyError, and one citation row per sentence
import copy  # noqa: E402
twice = copy.deepcopy(profile)
for items in twice["dimensions"].values():
    for item in list(items):
        if item["name"] == "Thomas & Harden":
            items.append({k: v for k, v in item.items() if k != "pattern_if_listed"})
from matcher import search as search_twice  # noqa: E402
try:
    search_twice(["We followed Thomas (2008)."] + REFS, twice,
                 parts=["methods"] + ["references"] * len(REFS))
    ok = True
except KeyError as e:
    ok = e
check("item listed twice, one entry with pattern_if_listed: no error", ok is True, ok)
rows, _ = citation_rows(sentences, parts, twice)
check("item listed twice: one citation row", len(rows) == 1, rows)
# "Thomas 2008" without Harden: only when the reference list has the work
from matcher import search  # noqa: E402
listed = ["We followed Thomas (2008).", "Thomas J, Harden A. Methods for the thematic synthesis of "
          "qualitative research in systematic reviews. 2008."]
rows = [r for r in search(listed, profile, parts=["methods", "references"])
        if r["dimension"] == "citations" and r["part"] == "methods"]
check("'Thomas 2008' counts when the work is in the reference list", len(rows) == 1, rows)
rows = [r for r in search(["We followed Thomas (2008).", "Thomas G. Another book. 2008."], profile,
                          parts=["methods", "references"]) if r["dimension"] == "citations"]
check("'Thomas 2008' does not count when the work is not listed", rows == [], rows)
author_year = ["We used thematic synthesis (Thomas & Harden, 2008).", "Thomas J, & Harden A (2008)."]
rows, _ = citation_rows(author_year, ["methods", "references"], profile)
check("author-year papers get no number rows", rows == [], rows)

# External review (0.1.0): the JBI guidance cited for the appraisal
# checklist is not Meta-aggregation; cited for the synthesis it is
JBI_REFS = ["References", "1.", "Lockwood C, Munn Z, Porritt K. Qualitative research synthesis: "
            "methodological guidance for systematic reviewers utilizing meta-aggregation.",
            "Int J Evid Based Healthc 2015;13:179-87.", "2.", "Doe J. A study of reviews.",
            "3.", "Roe R. Another study.", "4 Poe P. Screening.", "5 Moe M. Coding.",
            "6 Zoe Z. Themes."]
rows, _ = citation_rows(["Quality was appraised with the JBI checklist [1].", "Findings were pooled [1]."]
                        + JBI_REFS, ["methods", "methods"] + ["references"] * len(JBI_REFS), profile)
check("JBI guidance cited for appraisal is not meta-aggregation; cited for pooling it is",
      [(r["sentence"], r["item"]) for r in rows if r["item"] == "Meta-aggregation"]
      == [("Findings were pooled [1].", "Meta-aggregation")], rows)

# Code review, v0.15
# A number inside a title is not the label of the next entry
SHIFT = ["1. Doe J. Stages 2 and 3 of coding. 2019.",
         "2. Thomas J, Harden A. Methods for the thematic synthesis of qualitative "
         "research in systematic reviews. 2008.", "3. Roe R. X.", "4. Poe P. Y.", "5. Moe M. Z."]
e = numbered_entries(SHIFT)
check("one entry per sentence: numbers in titles do not shift entries",
      e.get(2, "").startswith("Thomas J") and e.get(1, "").endswith("coding. 2019."), e)
e = numbered_entries([" ".join(SHIFT)])
check("joined text: numbers in titles do not shift entries",
      e.get(2, "").startswith("Thomas J"), e)
check("entry starting with a number",
      numbered_entries(["1. Doe J. A.", "2. 111th Congress. B.", "3. Roe R. C.", "4. Poe P. D.",
                        "5. Moe M. E."]).get(2, "").startswith("111th"))
check("lowercase name particle starts an entry",
      numbered_entries(["1. Doe J. A.", "2. van Manen M. B.", "3. Roe R. C.", "4. Poe P. D.",
                        "5. Moe M. E."]).get(2, "").startswith("van Manen"))
mask = [rx(i["pattern"], i.get("case_sensitive", False)) for i in profile["dimensions"]["tools"]]
for text in ["Codes were made in NVivo12.", "as in Fig.1, the", "BMC Med Res Methodol 2008;8:45."]:
    check(f"not a citation: {text!r}", cited_numbers(text, mask) == set(), cited_numbers(text, mask))
rows, _ = citation_rows(["Stage 3 of the synthesis followed [3].",
                         "We did not use thematic synthesis,3 here."] + REFS,
                        ["methods", "methods"] + ["references"] * len(REFS), profile)
check("citation rows have a stage and a negation flag",
      [(r["stage"], r["negation_suspected"]) for r in rows]
      == [("stage_3_analytical", False), ("stage_3_analytical", True)], rows)

rows, _ = citation_rows(["Methods were adapted [1-5]."] + REFS,
                        ["methods"] + ["references"] * len(REFS), profile)
check("a range that includes the number", [r["match"] for r in rows] == ["[3]"], rows)

# a checking sentence (long checking patterns) does not hide its citation;
# tool names with a version are still masked
rows, _ = citation_rows(["Both authors coded [3] the studies separately.",
                         "Two reviewers independently coded the data in NVivo12 [3]."] + REFS,
                        ["methods", "methods"] + ["references"] * len(REFS), profile)
check("citation in a checking sentence is found", len(rows) == 2, rows)

# v0.38: "Stage2", "Table1", "ICD10", "SF36" are not glued citations
for text in ["as shown in Table1, the", "In Stage2, codes were grouped.", "coded with ICD10.", "the SF36 score",
             "as shown in TABLE1, the", "see table2 for", "in FIGS3 and", "STEP2 was"]:
    check(f"not a citation (v0.38): {text!r}", cited_numbers(text) == set(), cited_numbers(text))

# an entry's parts and sections hold for citations too, as for rows by
# name (review 15)
import copy  # noqa: E402


def _with(**cond):
    prof = copy.deepcopy(profile)
    for items in prof["dimensions"].values():
        for item in items:
            if item.get("name") == "Thomas & Harden" and item.get("reference_pattern"):
                item.update(cond)
    return prof


_cite = ["We used thematic synthesis [3]."] + REFS
_parts = ["methods"] + ["references"] * len(REFS)
for _cond, _want in ((dict(parts=["results"]), 0), (dict(not_parts=["methods"]), 0),
                     (dict(sections="^Funding"), 0), (dict(parts=["methods"]), 1)):
    _rows, _ = citation_rows(_cite, _parts, _with(**_cond))
    check(f"citation rows follow the entry's {_cond}",
          len([r for r in _rows if r["item"] == "Thomas & Harden"]) == _want, _rows)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
