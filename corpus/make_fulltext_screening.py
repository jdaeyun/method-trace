"""Make the full-text (second stage) screening workbook, and one HTML file
with the full text of each paper.

Usage:
    python corpus/make_fulltext_screening.py STAGE1.xlsx XML_FOLDER OUT_FOLDER [--light]

STAGE1.xlsx is the title and abstract screening workbook (from
make_screening.py), filled in. Papers marked yes or unclear there go to
the second stage. For each of them OUT_FOLDER gets:
- fulltext/PMCxxxx.html: the paper's text read from its XML, by section,
  with "thematic synthesis" marked (only papers with full-text XML);
- one row in fulltext_screening.xlsx, with a link to that file, a link to
  the paper on PubMed Central (also for papers without open access XML:
  PMC shows them on its website), the Methods text, and every sentence
  that names thematic synthesis (with its part of the paper), and the
  Methods sentences with a material hint (words that suggest material
  other than qualitative research: hint "material" in screening.yaml).

With --light the workbook is light_screening.xlsx, for the light
full-text check of a whole frame (decision by the user, December 2026):
two questions only (does the Methods call the review's own method
thematic synthesis; what was synthesised). Papers marked unclear there
get the full screening.

The person screening fills in the yellow columns. Keep OUT_FOLDER in
corpus_data/ (Git ignores it): it holds text of papers.
"""
import argparse
import html
import re
import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "corpus"))
from fetch_aws import PMCID  # noqa: E402
from make_screening import list_formula, load_config, read_xml  # noqa: E402

FONT = Font(name="Arial", size=10)
LINK = Font(name="Arial", size=10, color="0563C1", underline="single")
BOLD = Font(name="Arial", size=10, bold=True)
TITLE = Font(name="Arial", size=12, bold=True)
FILL_INPUT = PatternFill("solid", fgColor="FFF2CC")
FILL_HEAD = PatternFill("solid", fgColor="D9E1F2")
WRAP = Alignment(wrap_text=True, vertical="top")
TOP = Alignment(vertical="top")
CELL_MAX = 32000                      # Excel holds at most 32,767 characters

NAME_FORMS = ["thematic synthesis", "framework thematic synthesis",
              "thematic framework synthesis", "thematic analysis only",
              "other name", "no name given"]
NAME_WHERE = ["methods", "abstract only", "methods and abstract", "elsewhere only",
              "nowhere"]

COLUMNS = [  # (header, width, filled by the screener)
    ("rank", 6, False), ("pmcid", 13, False), ("year", 6, False),
    ("title", 45, False), ("stage1_include", 9, False), ("stage1_notes", 35, False),
    ("full_text_file", 16, False), ("pmc_link", 14, False),
    ("ts_sentences", 60, False), ("material_sentences", 60, False),
    ("methods_text", 80, False),
    ("include", 10, True), ("exclude_reason", 24, True),
    ("method_name_as_written", 22, True), ("name_where", 18, True),
    ("notes", 40, True),
    # what the thematic synthesis was applied to, and how plainly it is
    # named (decision by the user): main_analysis is computed from them
    ("synthesised_data", 24, True), ("name_strength", 14, True),
    ("main_analysis", 13, False),
    # what the body text shows when the method is named only outside the
    # Methods (decision by the user: the full text decides)
    ("body_check", 40, True),
    # why an included paper counts as thematic synthesis (criteria 0.4.0)
    ("inclusion_basis", 24, True),
]
SYNTHESISED_DATA = ["qualitative_only", "qualitative_part_of_mixed", "non_qualitative_included"]
NAME_STRENGTH = ["stated", "hedged"]
# The light check (decision by the user, December 2026): two questions.
LIGHT_COLUMNS = [c for c in COLUMNS if c[0] in (
    "rank", "pmcid", "year", "title", "stage1_include", "stage1_notes", "full_text_file",
    "pmc_link", "ts_sentences", "material_sentences", "methods_text", "include",
    "exclude_reason", "name_where", "synthesised_data", "main_analysis", "notes")]
LIGHT_COLUMNS.sort(key=lambda c: c[0] == "notes")   # notes last
WRAPPED = ("title", "stage1_notes", "ts_sentences", "material_sentences", "methods_text",
           "notes", "body_check")


def norm(value):
    return str(value).strip().lower() if value not in (None, "") else ""


def read_stage1(path):
    ws = load_workbook(path, data_only=True)["Screening"]
    header = [c.value for c in ws[1]]
    rows = [dict(zip(header, r)) for r in ws.iter_rows(min_row=2, values_only=True)]
    rows = [r for r in rows if r.get("pmcid") and norm(r.get("include")) in ("yes", "unclear")]
    for r in rows:
        r["pmcid"] = str(r["pmcid"]).strip().upper()
        if not PMCID.fullmatch(r["pmcid"]):     # it names files: "../x" would leave the folder
            sys.exit(f"{path}: not a PMC id: {r['pmcid']!r}")
    return rows


def mark(text, pattern):
    """HTML-escaped text with matches of pattern in <mark>."""
    out, last = [], 0
    for m in pattern.finditer(text):
        out += [html.escape(text[last:m.start()]), "<mark>", html.escape(m.group(0)), "</mark>"]
        last = m.end()
    out.append(html.escape(text[last:]))
    return "".join(out)


def to_html(row, sentences, pattern):
    """A readable page: headings, then the sentences of each section as
    one paragraph. Table rows are shown one per line."""
    title = row.get("title") or row["pmcid"]
    link = f"https://pmc.ncbi.nlm.nih.gov/articles/{row['pmcid']}/"
    parts = [
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>",
        f"<title>{html.escape(row['pmcid'])}: {html.escape(title)}</title>",
        "<style>body{font-family:Georgia,serif;max-width:46em;margin:2em auto;"
        "padding:0 1em;line-height:1.55;color:#222}h1{font-size:1.4em}"
        "h2{margin-top:2em;border-bottom:1px solid #ccc;font-size:1.15em;"
        "text-transform:capitalize}h3{font-size:1em;margin-bottom:.2em}"
        ".meta{color:#555;font-size:.9em}.table{font-family:Arial,sans-serif;"
        "font-size:.85em;white-space:pre-wrap;background:#f6f6f6;padding:.1em .4em}"
        "mark{background:#ffe066}</style></head><body>",
        f"<h1>{html.escape(title)}</h1>",
        f"<p class='meta'>{html.escape(row['pmcid'])} · {html.escape(str(row.get('year') or ''))} · "
        f"<a href='{html.escape(link)}'>PubMed Central</a> · Read from the open access XML by "
        "MethodTrace for screening; check the original if something looks wrong.</p>",
    ]
    part, section, paragraph = None, None, []

    def flush():
        if paragraph:
            parts.append("<p>" + " ".join(paragraph) + "</p>")
            paragraph.clear()

    for s in sentences:
        if s["part"] in ("title",):
            continue
        # tables and figures stay inside the part they appear in, but not
        # inside the reference list or back matter (<floats-group> at the end)
        if s["part"] != part and not (s["part"] == "tables_figures" and part
                                      and part not in ("references", "back_matter")):
            flush()
            part = s["part"]
            parts.append(f"<h2>{html.escape(part.replace('_', ' '))}</h2>")
            section = None
        if s["is_heading"]:
            flush()
            section = s["sentence"]
            parts.append(f"<h3>{mark(section, pattern)}</h3>")
            continue
        if s["section"] != section and s["section"]:
            flush()
            section = s["section"]
        if s["part"] == "tables_figures" and " | " in s["sentence"]:
            flush()
            parts.append(f"<div class='table'>{mark(s['sentence'], pattern)}</div>")
        else:
            paragraph.append(mark(s["sentence"], pattern))
    flush()
    parts.append("</body></html>")
    return "\n".join(parts)


def methods_text(sentences):
    """The Methods part as text, with headings in brackets."""
    out = []
    for s in sentences:
        if s["part"] != "methods":
            continue
        out.append(f"\n[{s['sentence']}]" if s["is_heading"] else s["sentence"])
    text = " ".join(out).strip()
    if len(text) > CELL_MAX:
        text = text[:CELL_MAX] + " ... (cut here: see the full text file)"
    return text


def ts_sentences(sentences, pattern):
    lines = [f"({s['part']}) {s['sentence']}" for s in sentences
             if s["part"] != "references" and pattern.search(s["sentence"])]
    return "\n".join(lines)[:CELL_MAX]


def material_sentences(sentences, pattern):
    """Methods sentences with a material hint."""
    lines = [s["sentence"] for s in sentences
             if s["part"] == "methods" and not s["is_heading"] and pattern.search(s["sentence"])]
    return "\n".join(lines)[:CELL_MAX]


def guide_lines(config, light):
    criteria = config["criteria"]
    if light:
        intro = [
            ("Light full-text check for the MethodTrace corpus", TITLE),
            ("For screening a whole frame quickly (about 3 minutes a paper). Read "
             "methods_text and the two hint columns; open the full text (full_text_file "
             "or pmc_link) only when they do not settle it. Answer two questions.", FONT),
            ("1. Do the Methods call the review's own synthesis method thematic synthesis "
             "(not framework thematic synthesis)? include = yes / no / unclear; "
             "exclude_reason when no; name_where = where the method is named. Mark "
             "unclear when the method is named only outside the Methods (rules (a) and "
             "(b) of the criteria need the full screening), or when you cannot decide in "
             "a few minutes. Unclear papers get the full screening.", FONT),
            ("2. For included papers, synthesised_data = what the thematic synthesis was "
             "applied to (qualitative_only; qualitative_part_of_mixed = only the "
             "qualitative part of a mixed-methods review; non_qualitative_included = "
             "quantitative or mixed-methods studies synthesised together with the "
             "qualitative ones). main_analysis is computed.", FONT),
            ("ts_sentences lists every sentence that names thematic synthesis, with its "
             "part of the paper. material_sentences lists Methods sentences with words "
             "such as quantitative, mixed methods, grey literature, eligibility, study "
             "designs: they point to where the included material is described. They are "
             "hints only; decide from the paper.", FONT),
            ("This check is compared with the full screening of the random sample.", FONT),
        ]
        example = ("Example row: include = yes, name_where = methods and abstract, "
                   "synthesised_data = qualitative_only.")
    else:
        intro = [
            ("Full-text screening (stage 2) for the MethodTrace corpus", TITLE),
            ("Papers marked yes or unclear at the title and abstract stage. Read the "
             "full text: the full_text_file link opens the paper's text (from the open "
             "access XML, \"thematic synthesis\" marked in yellow); pmc_link opens it on "
             "PubMed Central (also for papers without a full_text_file). Keep the "
             "fulltext folder next to this workbook so the links work.", FONT),
            ("ts_sentences lists every sentence that names thematic synthesis, with its "
             "part of the paper. material_sentences lists Methods sentences with words "
             "that suggest material other than qualitative research. methods_text is "
             "the Methods part (headings in brackets). These help; decide from the "
             "paper.", FONT),
            ("Fill in the yellow columns: include (yes / no / unclear), exclude_reason "
             "(when no), method_name_as_written (how the paper names its synthesis "
             "method), name_where (where it says so), notes.", FONT),
            ("method_name_as_written and name_where are recorded for every paper, also "
             "excluded ones, so that two open questions can be decided afterwards: do "
             "\"framework thematic synthesis\" reviews count, and does naming the method "
             "only in the abstract count?", FONT),
            ("For included papers: synthesised_data = what the thematic synthesis was "
             "applied to (qualitative_only; qualitative_part_of_mixed = only the "
             "qualitative part of a mixed-methods review; non_qualitative_included = "
             "quantitative or mixed-methods studies synthesised together with the "
             "qualitative ones). "
             "name_strength = stated, or hedged (\"similar to\", \"a form of\", \"tools "
             "of\", \"aligned with\"; \"adapted\" counts as stated). main_analysis is "
             "computed: include = yes and not non_qualitative_included.", FONT),
            ("Excluded (criteria 0.3.0): thematic synthesis applied to material that is "
             "not qualitative research (trial process data, policy documents, "
             "guidelines, opinion, grey literature); a review combined with the "
             "authors' own primary data; framework thematic synthesis (for now); not "
             "in English. If the method is named only outside the Methods, read the "
             "full text and write in body_check what it shows.", FONT),
            ("inclusion_basis (criteria 0.4.0): methods_name if the Methods call the "
             "method thematic synthesis. If it is named only elsewhere, include only if "
             "the Methods (a) cite Thomas & Harden (2008) as the source of the analysis "
             "(outside_methods_citation) or (b) describe descriptive themes developed "
             "into analytical themes (outside_methods_procedure; line-by-line coding "
             "alone is not enough), or both (outside_methods_both). Otherwise exclude.",
             FONT),
        ]
        example = ("Example row: include = yes, method_name_as_written = thematic synthesis, "
                   "name_where = methods and abstract, notes = \"Thomas & Harden cited in "
                   "Data synthesis\".")
    return intro + [
        ("Include", BOLD), (criteria["include"], FONT), ("Exclude", BOLD),
        *[("- " + e, FONT) for e in criteria["exclude"]],
        (example, FONT),
        (f"Criteria version {config['version']} (corpus/screening.yaml).", FONT),
    ]


def build(stage1_rows, xml_folder, out_folder, config, light=False):
    pattern = re.compile(config["hints"]["thematic_synthesis"], re.IGNORECASE)
    material = re.compile(config["hints"]["material"], re.IGNORECASE)
    columns = LIGHT_COLUMNS if light else COLUMNS
    texts = out_folder / "fulltext"
    texts.mkdir(parents=True, exist_ok=True)
    rows = []
    for r in stage1_rows:
        pmcid = r["pmcid"]
        path = xml_folder / f"{pmcid}.xml"
        row = dict(rank=r.get("rank"), pmcid=pmcid, year=r.get("year"), title=r.get("title"),
                   stage1_include=norm(r.get("include")), stage1_notes=r.get("notes") or "",
                   full_text_file="", ts_sentences="", material_sentences="",
                   methods_text="")
        # None: a file that cannot be read (a message says so)
        sentences = read_xml(path) if path.exists() else None
        if sentences is not None:
            (texts / f"{pmcid}.html").write_text(to_html(r, sentences, pattern),
                                                 encoding="utf-8")
            row.update(full_text_file=f"fulltext/{pmcid}.html",
                       ts_sentences=ts_sentences(sentences, pattern),
                       material_sentences=material_sentences(sentences, material),
                       methods_text=methods_text(sentences))
        rows.append(row)

    wb = Workbook()
    guide = wb.active
    guide.title = "How to screen"
    lines = guide_lines(config, light)
    for i, (text, font) in enumerate(lines, 1):
        cell = guide.cell(row=i, column=1, value=text)
        cell.font, cell.alignment = font, WRAP
    guide.column_dimensions["A"].width = 110

    ws = wb.create_sheet("Full text")
    col_letter = {h: ws.cell(row=1, column=i).column_letter
                  for i, (h, _, _) in enumerate(columns, 1)}
    for col, (header, width, _) in enumerate(columns, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font, cell.fill, cell.alignment = BOLD, FILL_HEAD, WRAP
        ws.column_dimensions[cell.column_letter].width = width
    for r, row in enumerate(rows, 2):
        for col, (header, _, filled) in enumerate(columns, 1):
            cell = ws.cell(row=r, column=col)
            cell.font, cell.alignment = FONT, (WRAP if header in WRAPPED else TOP)
            if header == "full_text_file" and row["full_text_file"]:
                cell.value = "open full text"
                cell.hyperlink = row["full_text_file"]
                cell.font = LINK
            elif header == "full_text_file":
                cell.value = "no open access XML"
            elif header == "pmc_link":
                cell.value = "open on PMC"
                cell.hyperlink = f"https://pmc.ncbi.nlm.nih.gov/articles/{row['pmcid']}/"
                cell.font = LINK
            elif header == "main_analysis":
                inc, data = col_letter["include"], col_letter["synthesised_data"]
                cell.value = (f'=IF(AND({inc}{r}="yes",{data}{r}<>"non_qualitative_included",'
                              f'{data}{r}<>""),"yes","no")')
            elif not filled:
                value = row.get(header, "")
                cell.value = int(value) if header in ("rank", "year") and \
                    str(value).isdigit() else value
                if cell.data_type == "f":   # text from a paper, not a formula
                    cell.data_type = "s"
            if filled:
                cell.fill = FILL_INPUT
        ws.row_dimensions[r].height = 120
    last = max(len(rows) + 1, 2)   # an empty list still gets valid ranges
    col_of = {h: ws.cell(row=1, column=i).column_letter for i, (h, _, _) in enumerate(columns, 1)}
    for header, values in [("include", ["yes", "no", "unclear"]),
                           ("exclude_reason", config["exclude_reasons"]),
                           ("method_name_as_written", NAME_FORMS),
                           ("name_where", NAME_WHERE),
                           ("synthesised_data", SYNTHESISED_DATA),
                           ("name_strength", NAME_STRENGTH),
                           ("inclusion_basis", config["inclusion_basis"])]:
        if header not in col_of:
            continue
        dv = DataValidation(type="list", formula1=list_formula(values, wb),
                            allow_blank=True, showErrorMessage=header != "method_name_as_written")
        ws.add_data_validation(dv)
        dv.add(f"{col_of[header]}2:{col_of[header]}{last}")
    ws.freeze_panes = "E2"
    ws.auto_filter.ref = f"A1:{ws.cell(row=1, column=len(columns)).column_letter}{last}"

    summary = wb.create_sheet("Summary")
    inc = f"'Full text'!{col_of['include']}2:{col_of['include']}{last}"
    rea = f"'Full text'!{col_of['exclude_reason']}2:{col_of['exclude_reason']}{last}"
    table = [("Papers", f"=COUNTA('Full text'!A2:A{last})"),
             ("Included (yes)", f'=COUNTIF({inc},"yes")'),
             ("Excluded (no)", f'=COUNTIF({inc},"no")'),
             ("Unclear", f'=COUNTIF({inc},"unclear")'),
             ("Not screened yet", f"=COUNTBLANK({inc})")]
    table += [(f"  reason: {x}", f'=COUNTIF({rea},"{x}")') for x in config["exclude_reasons"]]
    for i, (label, formula) in enumerate(table, 1):
        summary.cell(row=i, column=1, value=label).font = FONT
        summary.cell(row=i, column=2, value=formula).font = FONT
    summary.column_dimensions["A"].width = 40
    wb.save(out_folder / ("light_screening.xlsx" if light else "fulltext_screening.xlsx"))
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("stage1", type=Path)
    parser.add_argument("xml_folder", type=Path)
    parser.add_argument("out_folder", type=Path)
    parser.add_argument("--light", action="store_true",
                        help="light full-text check: two questions (light_screening.xlsx)")
    args = parser.parse_args(argv)
    rows = build(read_stage1(args.stage1), args.xml_folder, args.out_folder, load_config(),
                 light=args.light)
    with_text = sum(bool(r["full_text_file"]) for r in rows)
    kind = "the light full-text check" if args.light else "full-text screening"
    print(f"{len(rows)} papers for {kind} ({with_text} with a full text file) "
          f"in {args.out_folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
