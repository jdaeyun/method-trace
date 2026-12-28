"""Make an Excel workbook for recording the reference standard.

Usage:
    python annotation/make_workbook.py OUT.xlsx PAPER [PAPER ...] [--items ITEMS.yaml]
    python annotation/make_workbook.py OUT.xlsx --from-batch RESULTS --sample N
        [--strata COLUMN [--papers PAPERS.csv [--id-column COLUMN]]] [--seed N]

Each PAPER is a paper id or a file name (.pdf, .xml or .nxml; the id is the
file name without the ending, the same as paper_id in the tool's output). The workbook has one row
for each paper and item in the items file given (default:
annotation/items_transparency.yaml).

With --from-batch the papers are drawn at random from those a batch run
could read (src/sampling.py), for the PPI++ rates of map --reference:
--sample N papers, or N from each value of the column --strata. The
papers are in random order. The list goes to OUT_sample.csv, with each
paper's file and its probability of being drawn (sample_prob), and the
design is written in the workbook. OUT.xlsx must not exist yet. The
items file is the one the batch used unless --items is given.

The guidance that belongs to one method (what the scope is, extra notes,
the example row) comes from the items file's annotation_guide; the
columns for tools and for checked analysis steps are added only when the
items file has such items.

Keep filled-in workbooks out of the repository: they hold your judgements
and notes about papers. The folder annotation_data/ is ignored by Git.
"""
import argparse
import csv
import sys
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

HERE = Path(__file__).resolve().parent
if __package__:                 # installed: methodtrace.annotation.make_workbook
    from ..errors import reported
    from ..paths import bundled_items, items_for_output, resolve_items
else:                           # python annotation/make_workbook.py
    sys.path.insert(0, str(HERE.parent / "src"))
    from errors import reported  # noqa: E402
    from paths import bundled_items, items_for_output, resolve_items  # noqa: E402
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
    ("analysis_step", 18, True),
    # yes when the item is reported only outside the Methods heading
    ("outside_methods", 16, True),
]
# columns that belong to some items only: {column: test on the items}
ITEM_COLUMNS = {
    "tool_names": lambda items: any(i.get("group") == "tools" for i in items),
    "use_basis": lambda items: any(i.get("group") == "tools" for i in items),
    "analysis_step": lambda items: any(i["id"].startswith("check_analysis") for i in items),
}
DEFAULT_SCOPE = ("Only the Methods section, and figures and tables that it cites. Ignore "
                 "the abstract, introduction, results, discussion and references.")
DEFAULT_NA = "e.g. an item about a step that the study design does not have"
ANALYSIS_STEPS = ["coding", "descriptive_themes", "analytical_themes", "confidence",
                  "several", "not_stated"]


DEFAULT_NAME = "items_transparency.yaml"
PAPER_SUFFIXES = (".pdf", ".xml", ".nxml")


def items_file(name):
    """An items file: the path given, or a bundled one by name ("items_tte"
    or "items_tte.yaml"; paths.resolve_items). Stops with the bundled
    names when there is neither."""
    path = resolve_items(name)
    if path is None:
        sys.exit(f"Items file not found: {name}. Give a YAML file or one of: "
                 f"{', '.join(bundled_items()) or 'none'}.")
    return path


def paper_id(name):
    """"paper.pdf" or "folder/paper.nxml" -> "paper" (as run.py names it)."""
    return Path(name).stem if name.lower().endswith(PAPER_SUFFIXES) else name


def record_columns(items):
    """The Records columns for these items (RECORD_COLUMNS without the
    columns that no item needs)."""
    return [c for c in RECORD_COLUMNS
            if c[0] not in ITEM_COLUMNS or ITEM_COLUMNS[c[0]](items)]


def header(ws, names, widths):
    for col, (name, width) in enumerate(zip(names, widths), 1):
        cell = ws.cell(row=1, column=col, value=name)
        cell.font, cell.fill = BOLD, FILL_HEAD
        ws.column_dimensions[cell.column_letter].width = width
    ws.freeze_panes = "A2"


def make_workbook(out_path, papers, items_path=HERE / "items_transparency.yaml", notes=None,
                  include_retired=False, sample=None):
    """papers: list of paper ids. notes: optional {paper id: note} for the
    Papers sheet. Retired items are left out unless include_retired: True
    for all of them, or a set of ids (used when an old workbook is
    upgraded, so its filled rows are kept). sample: how the papers were
    drawn, in words, for the "How to use" sheet."""
    notes = notes or {}
    seen = {}
    for p in papers:
        if p.lower() in seen:
            raise ValueError(f"Two papers with the same id: {seen[p.lower()]!r} and {p!r} "
                             "(e.g. a.pdf and a.xml). Give each paper once.")
        seen[p.lower()] = p
    spec = yaml.safe_load(Path(items_path).read_text(encoding="utf-8"))
    # retired items stay in the items file for old workbooks but are not asked again
    def keep(i):
        if i.get("status") != "retired" or include_retired is True:
            return True
        return bool(include_retired) and i["id"] in include_retired
    items = [i for i in spec["items"] if keep(i)]
    columns = record_columns(items)
    names = [c[0] for c in columns]
    guide = spec.get("annotation_guide") or {}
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
        ("Scope", guide.get("scope") or DEFAULT_SCOPE),
        ("Do not", "Do not run the tool or look at its output before you finish a paper."),
        ("Cells to fill", "Yellow cells in the Records and Papers sheets. Other cells are "
                          "filled in for you."),
        ("reported", "yes = reported; no = not reported; unclear = you cannot decide "
                     "(write why in comment); n/a = the item cannot apply to this paper "
                     f"({guide.get('na_example') or DEFAULT_NA}). n/a rows are "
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
                            "heading (e.g. described only under Results, or "
                            "only in the abstract). Then reported = no: the scope is the "
                            "section headed Methods. This lets us "
                            "count what the scope leaves out."),
        ("page, section", "Where you found it: PDF page number (if you read a PDF) and "
                          "the nearest heading."),
        ("evidence_note", "A few words on why. This file may hold text from papers: "
                          "keep it out of the public repository (folder annotation_data/)."),
        ("Items", "Definitions are in the Items sheet. Items with status draft are not "
                  "in the tool yet; record them anyway."),
        ("", None),
        ("Example row", "(made up; not a real paper)"),
    ]
    if sample:
        lines.insert(3, ("Sample", sample + " Judge the papers in the order given (it is random): "
                                   "if you stop early, those done are still a random sample. Do "
                                   "not leave out or swap papers."))
    at = 6 if sample else 5  # after Scope
    for note in reversed(guide.get("notes") or []):
        lines.insert(at, (note["label"], note["text"]))
    lines = [(a, b) for a, b in lines if a not in ITEM_COLUMNS or a in names]
    for r, (a, b) in enumerate(lines, 1):
        ws.cell(row=r, column=1, value=a).font = TITLE if r == 1 else BOLD
        cell = ws.cell(row=r, column=2, value=b)
        cell.font, cell.alignment = FONT, WRAP
    first = items[0] if items else {"id": "", "label": "", "status": ""}
    example = {"paper_id": "example-paper", "item_id": first["id"], "label": first["label"],
               "status": first.get("status", ""), "reported": "yes", "page": 4,
               "section": "2 Methods"}
    example.update(guide.get("example") or {})
    r0 = len(lines) + 1
    for col, name in enumerate(names, 1):
        ws.cell(row=r0, column=col + 1, value=name).font = BOLD
        ws.cell(row=r0 + 1, column=col + 1, value=example.get(name, "")).font = FONT
    for col in range(3, len(columns) + 2):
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
    header(wr, names, [c[1] for c in columns])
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
            for col, (_, _, to_fill) in enumerate(columns, 1):
                cell = wr.cell(row=row, column=col)
                cell.font = FONT
                if to_fill:
                    cell.fill = FILL_INPUT
            row += 1
    last_record = row - 1
    def letter(name):
        return wr.cell(row=1, column=names.index(name) + 1).column_letter

    def dropdown(name, values):
        if name in names:
            dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"',
                                allow_blank=True)
            wr.add_data_validation(dv)
            dv.add(f"{letter(name)}2:{letter(name)}{max(last_record, 2)}")

    dropdown("reported", ["yes", "no", "unclear", "n/a"])
    dropdown("use_basis", ["stated", "context"])
    dropdown("analysis_step", ANALYSIS_STEPS)
    dropdown("outside_methods", ["yes"])
    wr.auto_filter.ref = f"A1:{letter(names[-1])}{last_record}"

    # --- Summary ---
    wsum = wb.create_sheet("Summary")
    strict = "use_basis" in names
    header(wsum, ["item_id", "label", "yes", "no", "unclear", "not filled", "share yes",
                  "yes, stated" if strict else "", "share yes, stated" if strict else "",
                  "n/a"],
           [26, 44, 7, 7, 9, 11, 11, 12, 16, 7])
    if not strict:
        # no tool items: the two strict-count columns stay empty and narrow
        for col in ("H", "I"):
            wsum[f"{col}1"].fill = PatternFill(fill_type=None)
            wsum.column_dimensions[col].width = 2
    rng = f"Records!$B$2:$B${last_record}"
    rep = f"Records!${letter('reported')}$2:${letter('reported')}${last_record}"
    bas = (f"Records!${letter('use_basis')}$2:${letter('use_basis')}${last_record}"
           if "use_basis" in names else None)
    for r, item in enumerate(items, 2):
        wsum.cell(row=r, column=1, value=item["id"])
        wsum.cell(row=r, column=2, value=item["label"])
        for c, v in ((3, "yes"), (4, "no"), (5, "unclear")):
            wsum.cell(row=r, column=c, value=f'=COUNTIFS({rng},$A{r},{rep},"{v}")')
        wsum.cell(row=r, column=10, value=f'=COUNTIFS({rng},$A{r},{rep},"n/a")')
        wsum.cell(row=r, column=6, value=f'=COUNTIFS({rng},$A{r})-SUM(C{r}:E{r})-J{r}')
        wsum.cell(row=r, column=7, value=f'=IF(C{r}+D{r}=0,"",C{r}/(C{r}+D{r}))')
        wsum.cell(row=r, column=7).number_format = "0%"
        if bas and item.get("group") == "tools" and item["id"] != "tool_use_unspecified":
            # strict count: the use is stated in the sentence itself
            wsum.cell(row=r, column=8, value=f'=COUNTIFS({rng},$A{r},{rep},"yes",{bas},"stated")')
            wsum.cell(row=r, column=9, value=f'=IF(C{r}+D{r}=0,"",H{r}/(C{r}+D{r}))')
            wsum.cell(row=r, column=9).number_format = "0%"
        for c in range(1, 11):
            wsum.cell(row=r, column=c).font = FONT
    note = len(items) + 3
    wsum.cell(row=note, column=1,
              value="share yes = yes / (yes + no). Unclear and empty rows are left out.").font = FONT
    if bas:
        wsum.cell(row=note + 1, column=1,
                  value="Tool items: 'yes, stated' counts only rows with use_basis stated "
                        "(strict); 'yes' also counts context (lenient).").font = FONT

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return last_record - 1


def write_sample(path, rows):
    """The list of a drawn sample (sampling.SAMPLE_COLUMNS)."""
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def sampled_workbook(args):
    """workbook --from-batch: draw the papers, write the workbook and the
    list of the sample, and say how to go on."""
    if __package__:
        from ..sampling import draw_sample
    else:
        from sampling import draw_sample
    out = Path(args.out)
    listing = out.with_name(out.stem + "_sample.csv")
    for path in (out, listing):
        if path.exists():
            sys.exit(f"{path} exists already and may hold judgements: give another name.")
    results = Path(args.from_batch)
    rows, design, warnings = draw_sample(results, args.sample, args.seed, args.strata,
                                         args.papers_file, args.id_column)
    items = items_for_output(args.items, results / "papers.csv", HERE / DEFAULT_NAME)[0]
    n = make_workbook(out, [r["paper_id"] for r in rows], items_path=items, sample=design)
    write_sample(listing, rows)
    for line in warnings:
        print("Warning: " + line, file=sys.stderr)
    reference = out.with_name(out.stem + "_reference.csv")
    same_items = f" --items {args.items}" if args.items else ""
    strata = ""
    if args.strata:
        strata = f" --papers {args.papers_file or results / 'papers.csv'} --strata {args.strata}"
        if args.id_column != "paper_id":
            strata += f" --id-column {args.id_column}"
    print(f"{design}\nWrote {out}: {len(rows)} papers, {n} rows to fill; {listing}: the list "
          "of the papers and their files.\nWhen it is filled in:\n"
          f"  methodtrace compare {out} {results / 'hits'}/*.csv --papers "
          f"{results / 'papers.csv'}{same_items} --reference-table {reference}\n"
          f"  methodtrace map {results / 'paper_item_table.csv'} --out map/ --reference "
          f"{reference}{strata}{same_items}")


@reported
def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="methodtrace workbook",
        description="Make an Excel workbook for recording the reference standard: one row "
                    "for each paper and item.")
    ap.add_argument("out", help="the workbook to write (.xlsx)")
    ap.add_argument("papers", nargs="*",
                    help="paper ids or file names (.pdf, .xml, .nxml; the id is the name "
                         "without the ending); or --from-batch and --sample")
    ap.add_argument("--items",
                    help="items file: a YAML file or a bundled name, e.g. items_ts "
                         "(default: items_transparency; with --from-batch the one the batch "
                         "used)")
    ap.add_argument("--from-batch", metavar="RESULTS",
                    help="draw the papers at random from this output folder of a batch run "
                         "(the papers it could read), for map --reference")
    ap.add_argument("--sample", type=int, metavar="N",
                    help="with --from-batch: how many papers; with --strata, how many from "
                         "each stratum")
    ap.add_argument("--strata", metavar="COLUMN",
                    help="with --from-batch: draw N papers from each value of this column, "
                         "e.g. year (then give map the same --strata)")
    ap.add_argument("--papers", dest="papers_file", metavar="PAPERS.csv",
                    help="with --strata: the CSV with that column (default: the run's "
                         "papers.csv)")
    ap.add_argument("--id-column", default="paper_id",
                    help="the column of --papers with the paper id (default: %(default)s)")
    ap.add_argument("--seed", type=int, default=2010,
                    help="with --from-batch: seed of the draw; the same seed gives the same "
                         "papers (default: %(default)s)")
    args = ap.parse_args(argv)
    if not args.out.lower().endswith(".xlsx"):
        ap.error(f"OUT must be an .xlsx file, not {args.out!r}")
    if args.from_batch:
        if args.papers:
            ap.error("give papers or --from-batch, not both")
        if args.sample is None:
            ap.error("--from-batch needs --sample N")
        if args.papers_file and not args.strata:
            ap.error("--papers goes with --strata")
        sampled_workbook(args)
        return
    if args.sample is not None or args.strata or args.papers_file:
        ap.error("--sample, --strata and --papers need --from-batch")
    if not args.papers:
        ap.error("give the papers, or --from-batch RESULTS --sample N")
    args.items = items_file(args.items or HERE / DEFAULT_NAME)
    papers = [paper_id(p) for p in args.papers]
    try:
        n = make_workbook(args.out, papers, items_path=args.items)
    except ValueError as e:
        ap.error(str(e))
    print(f"Wrote {args.out}: {len(papers)} papers, {n} rows to fill.")


if __name__ == "__main__":
    main()
