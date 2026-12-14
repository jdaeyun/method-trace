"""Make an Excel workbook for recording the reference standard.

Usage:
    python annotation/make_workbook.py OUT.xlsx PAPER [PAPER ...] [--items ITEMS.yaml]

Each PAPER is a paper id or a file name (.pdf, .xml or .nxml; the id is the
file name without the ending, the same as paper_id in the tool's output). The workbook has one row
for each paper and item in annotation/items.yaml.

Keep filled-in workbooks out of the repository: they hold your judgements
and notes about papers. The folder annotation_data/ is ignored by Git.
"""
import argparse
import sys
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

HERE = Path(__file__).resolve().parent
FONT = Font(name="Arial", size=10)
BOLD = Font(name="Arial", size=10, bold=True)
TITLE = Font(name="Arial", size=12, bold=True)
FILL_INPUT = PatternFill("solid", fgColor="FFF2CC")   # cells to fill in
FILL_HEAD = PatternFill("solid", fgColor="D9E1F2")
WRAP = Alignment(wrap_text=True, vertical="top")

RECORD_COLUMNS = [
    # (header, width, filled by the annotator)
    ("paper_id", 24, False),
    ("item_id", 26, False),
    ("label", 44, False),
    ("status", 9, False),
    ("reported", 11, True),
    ("tool_names", 20, True),
    ("use_basis", 11, True),
    ("page", 7, True),
    ("section", 22, True),
    ("evidence_note", 40, True),
    ("comment", 30, True),
    # checking items at the analysis stage only: which step was checked
    # (decision by the user: record it first, decide later whether to split
    # the analysis items)
    ("analysis_step", 18, True),
    # yes when the item is reported only outside the Methods heading
    # (decision by the user, evaluation round 1)
    ("outside_methods", 16, True),
]
ANALYSIS_STEPS = ["coding", "descriptive_themes", "analytical_themes", "confidence",
                  "several", "not_stated"]


PAPER_SUFFIXES = (".pdf", ".xml", ".nxml")


def paper_id(name):
    """"paper.pdf" or "folder/paper.nxml" -> "paper" (as run.py names it)."""
    return Path(name).stem if name.lower().endswith(PAPER_SUFFIXES) else name


def header(ws, names, widths):
    for col, (name, width) in enumerate(zip(names, widths), 1):
        cell = ws.cell(row=1, column=col, value=name)
        cell.font, cell.fill = BOLD, FILL_HEAD
        ws.column_dimensions[cell.column_letter].width = width
    ws.freeze_panes = "A2"


def make_workbook(out_path, papers, items_path=HERE / "items.yaml", notes=None,
                  include_retired=False):
    """papers: list of paper ids. notes: optional {paper id: note} for the
    Papers sheet. Retired items are left out unless include_retired: True
    for all of them, or a set of ids (used when an old workbook is
    upgraded, so its filled rows are kept)."""
    notes = notes or {}
    seen = {}
    for p in papers:
        if p.lower() in seen:
            raise ValueError(f"Two papers with the same id: {seen[p.lower()]!r} and {p!r} "
                             "(e.g. a.pdf and a.xml). Give each paper once.")
        seen[p.lower()] = p
    spec = yaml.safe_load(Path(items_path).read_text(encoding="utf-8"))
    # retired items stay in items.yaml for old workbooks but are not asked again
    def keep(i):
        if i.get("status") != "retired" or include_retired is True:
            return True
        return bool(include_retired) and i["id"] in include_retired
    items = [i for i in spec["items"] if keep(i)]
    wb = Workbook()

    # --- How to use ---
    ws = wb.active
    ws.title = "How to use"
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 100
    lines = [
        ("MethodTrace reference standard", None),
        ("", None),
        ("Items version", spec["version"]),
        ("Goal", "Record, for each paper and item, whether the item is reported. "
                 "We compare this with the tool's output to measure recall and precision."),
        ("Scope", "Only the part that says how the review was done (usually Methods), "
                  "and figures and tables that this part cites. Ignore the abstract, "
                  "introduction, results, discussion, references and tables of included "
                  "studies."),
        ("Authors' contributions", "Checking items (check_*) only: the Authors' "
                                   "contributions section (or similar, e.g. 'Author "
                                   "roles') also counts when it says who did a step "
                                   "(e.g. 'AB and CD screened the records "
                                   "independently'). Write in the comment that the "
                                   "evidence is from there. For all other items it does "
                                   "not count."),
        ("Do not", "Do not run the tool or look at its output before you finish a paper."),
        ("Cells to fill", "Yellow cells in the Records and Papers sheets. Other cells are "
                          "filled in for you."),
        ("reported", "yes = reported; no = not reported; unclear = you cannot decide "
                     "(write why in comment); n/a = the item cannot apply to this paper "
                     "(e.g. 'cites Thomas & Harden' in Thomas & Harden 2008). n/a rows are "
                     "left out of all counts."),
        ("annotator", "In the Papers sheet: the person who made the judgements in this file. "
                      "Keep judgements by an LLM (or another person) in a separate file, "
                      "made blind, so that the files can be compared."),
        ("tool_names", "For tool items: the software named, e.g. NVivo 12. "
                       "Several: separate with ; (semicolon)."),
        ("use_basis", "Tool items only (except tool_use_unspecified): stated = the "
                      "sentence that names the tool also names the step; context = only "
                      "the heading or the sentences around it show the step. Do not "
                      "guess: if you would have to guess, use tool_use_unspecified."),
        ("analysis_step", "check_analysis_* items with yes only: which step was "
                          "checked. coding (stage 1), descriptive_themes (stage 2), "
                          "analytical_themes (stage 3), confidence (CERQual or similar), "
                          "several (say which in the comment), not_stated (the paper "
                          "does not say which step)."),
        ("outside_methods", "yes when the item is reported only outside the Methods "
                            "heading (e.g. the synthesis described under Results, or "
                            "only in the abstract). Then reported = no: the scope is the "
                            "section headed Methods (decision by the user). This lets us "
                            "count what the scope leaves out."),
        ("page, section", "Where you found it: PDF page number and the nearest heading."),
        ("evidence_note", "A few words on why. This file may hold text from papers: "
                          "keep it out of the public repository (folder annotation_data/)."),
        ("Items", "Definitions are in the Items sheet. Items with status draft are not "
                  "in the tool yet; record them anyway."),
        ("", None),
        ("Example row", "(made up; not a real paper)"),
    ]
    for r, (a, b) in enumerate(lines, 1):
        ws.cell(row=r, column=1, value=a).font = TITLE if r == 1 else BOLD
        cell = ws.cell(row=r, column=2, value=b)
        cell.font, cell.alignment = FONT, WRAP
    example = ["example-paper", "tool_analysis", "Tool for coding or analysis", "active",
               "yes", "NVivo 12", "stated", 4, "2.6 Data analysis",
               "Says NVivo 12 was used to code the findings", "",
               "(check_analysis_* rows only)", ""]
    r0 = len(lines) + 1
    for col, ((name, width, _), value) in enumerate(zip(RECORD_COLUMNS, example), 1):
        ws.cell(row=r0, column=col + 1, value=name).font = BOLD
        ws.cell(row=r0 + 1, column=col + 1, value=value).font = FONT
    for col in range(3, len(RECORD_COLUMNS) + 2):
        ws.column_dimensions[ws.cell(row=r0, column=col).column_letter].width = 16

    # --- Items ---
    wi = wb.create_sheet("Items")
    fields = ["id", "group", "label", "reported_if", "not_if", "tool_output", "status",
              "orientation", "stage"]
    header(wi, fields, [26, 11, 40, 60, 50, 36, 8, 12, 10])
    for r, item in enumerate(items, 2):
        for c, f in enumerate(fields, 1):
            cell = wi.cell(row=r, column=c, value=item.get(f, ""))
            cell.font, cell.alignment = FONT, WRAP
    last_item = len(items) + 1

    # --- Papers ---
    wp = wb.create_sheet("Papers")
    header(wp, ["paper_id", "annotator", "date_done", "notes"], [28, 16, 14, 50])
    for r, paper in enumerate(papers, 2):
        wp.cell(row=r, column=1, value=paper).font = FONT
        if paper in notes:
            wp.cell(row=r, column=4, value=notes[paper])
        for c in range(2, 5):
            cell = wp.cell(row=r, column=c)
            cell.font, cell.fill = FONT, FILL_INPUT

    # --- Records ---
    wr = wb.create_sheet("Records")
    header(wr, [c[0] for c in RECORD_COLUMNS], [c[1] for c in RECORD_COLUMNS])
    choice = DataValidation(type="list", formula1='"yes,no,unclear,n/a"', allow_blank=True)
    wr.add_data_validation(choice)
    row = 2
    for paper in papers:
        for item in items:
            wr.cell(row=row, column=1, value=paper)
            wr.cell(row=row, column=2, value=item["id"])
            # label and status come from the Items sheet
            wr.cell(row=row, column=3,
                    value=f"=INDEX(Items!$C$2:$C${last_item},MATCH(B{row},Items!$A$2:$A${last_item},0))")
            wr.cell(row=row, column=4,
                    value=f"=INDEX(Items!$G$2:$G${last_item},MATCH(B{row},Items!$A$2:$A${last_item},0))")
            for col, (_, _, to_fill) in enumerate(RECORD_COLUMNS, 1):
                cell = wr.cell(row=row, column=col)
                cell.font = FONT
                if to_fill:
                    cell.fill = FILL_INPUT
            row += 1
    last_record = row - 1
    choice.add(f"E2:E{max(last_record, 2)}")
    basis = DataValidation(type="list", formula1='"stated,context"', allow_blank=True)
    wr.add_data_validation(basis)
    basis.add(f"G2:G{max(last_record, 2)}")
    steps = DataValidation(type="list", formula1='"' + ",".join(ANALYSIS_STEPS) + '"',
                           allow_blank=True)
    wr.add_data_validation(steps)
    step_col = next(wr.cell(row=1, column=i).column_letter
                    for i, c in enumerate(RECORD_COLUMNS, 1) if c[0] == "analysis_step")
    steps.add(f"{step_col}2:{step_col}{max(last_record, 2)}")
    outside = DataValidation(type="list", formula1='"yes"', allow_blank=True)
    wr.add_data_validation(outside)
    out_col = next(wr.cell(row=1, column=i).column_letter
                   for i, c in enumerate(RECORD_COLUMNS, 1) if c[0] == "outside_methods")
    outside.add(f"{out_col}2:{out_col}{max(last_record, 2)}")
    wr.auto_filter.ref = f"A1:{wr.cell(row=1, column=len(RECORD_COLUMNS)).column_letter}{last_record}"

    # --- Summary ---
    wsum = wb.create_sheet("Summary")
    header(wsum, ["item_id", "label", "yes", "no", "unclear", "not filled", "share yes",
                  "yes, stated", "share yes, stated", "n/a"],
           [26, 44, 7, 7, 9, 11, 11, 12, 16, 7])
    rng = f"Records!$B$2:$B${last_record}"
    rep = f"Records!$E$2:$E${last_record}"
    bas = f"Records!$G$2:$G${last_record}"
    for r, item in enumerate(items, 2):
        wsum.cell(row=r, column=1, value=item["id"])
        wsum.cell(row=r, column=2, value=item["label"])
        for c, v in ((3, "yes"), (4, "no"), (5, "unclear")):
            wsum.cell(row=r, column=c, value=f'=COUNTIFS({rng},$A{r},{rep},"{v}")')
        wsum.cell(row=r, column=10, value=f'=COUNTIFS({rng},$A{r},{rep},"n/a")')
        wsum.cell(row=r, column=6, value=f'=COUNTIFS({rng},$A{r})-SUM(C{r}:E{r})-J{r}')
        wsum.cell(row=r, column=7, value=f'=IF(C{r}+D{r}=0,"",C{r}/(C{r}+D{r}))')
        wsum.cell(row=r, column=7).number_format = "0%"
        if item["group"] == "tools" and item["id"] != "tool_use_unspecified":
            # strict count: the use is stated in the sentence itself
            wsum.cell(row=r, column=8, value=f'=COUNTIFS({rng},$A{r},{rep},"yes",{bas},"stated")')
            wsum.cell(row=r, column=9, value=f'=IF(C{r}+D{r}=0,"",H{r}/(C{r}+D{r}))')
            wsum.cell(row=r, column=9).number_format = "0%"
        for c in range(1, 11):
            wsum.cell(row=r, column=c).font = FONT
    note = len(items) + 3
    wsum.cell(row=note, column=1,
              value="share yes = yes / (yes + no). Unclear and empty rows are left out.").font = FONT
    wsum.cell(row=note + 1, column=1,
              value="Tool items: 'yes, stated' counts only rows with use_basis stated "
                    "(strict); 'yes' also counts context (lenient).").font = FONT

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return last_record - 1


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="methodtrace workbook",
        description="Make an Excel workbook for recording the reference standard: one row "
                    "for each paper and item.")
    ap.add_argument("out", help="the workbook to write (.xlsx)")
    ap.add_argument("papers", nargs="+",
                    help="paper ids or file names (.pdf, .xml, .nxml; the id is the name "
                         "without the ending)")
    ap.add_argument("--items", default=HERE / "items.yaml",
                    help="items file (default: %(default)s)")
    args = ap.parse_args(argv)
    if not args.out.lower().endswith(".xlsx"):
        ap.error(f"OUT must be an .xlsx file, not {args.out!r}")
    papers = [paper_id(p) for p in args.papers]
    try:
        n = make_workbook(args.out, papers, items_path=args.items)
    except ValueError as e:
        ap.error(str(e))
    print(f"Wrote {args.out}: {len(papers)} papers, {n} rows to fill.")


if __name__ == "__main__":
    main()
