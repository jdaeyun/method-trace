"""Make an Excel workbook for screening a sample against the eligibility criteria.

Usage:
    python corpus/make_screening.py corpus_data/sample.csv corpus_data/xml/ \
        corpus_data/screening.xlsx

Reads a sample CSV (from sample_openalex.py) and, where there is one, the
paper's XML (from fetch_xml.py). Adds hints from corpus/screening.yaml:
does the title or abstract say "thematic synthesis", how many Methods
sentences say it (with the first one), and whether the title or abstract
says scoping review, mixed methods or protocol. The hints are word
searches only: the person screening decides. The column auto_exclude
shows the rules of screening.yaml `auto_exclude` that exclude a paper
(rules that only exclude; see auto_exclude below).

The workbook holds titles, abstracts and sentences from papers: keep it in
corpus_data/, which Git ignores.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from xml_text import extract_sentences_xml  # noqa: E402
sys.path.insert(0, str(ROOT / "corpus"))
from fetch_aws import PMCID  # noqa: E402

FONT = Font(name="Arial", size=10)
BOLD = Font(name="Arial", size=10, bold=True)
TITLE = Font(name="Arial", size=12, bold=True)
FILL_INPUT = PatternFill("solid", fgColor="FFF2CC")
FILL_HEAD = PatternFill("solid", fgColor="D9E1F2")
WRAP = Alignment(wrap_text=True, vertical="top")
TOP = Alignment(vertical="top")

COLUMNS = [  # (header, width, filled by the screener)
    ("rank", 6, False), ("pmcid", 13, False), ("year", 6, False),
    ("type", 9, False), ("journal", 22, False), ("title", 50, False),
    ("full_text", 10, False),
    ("hint_ts_title_abstract", 11, False), ("hint_ts_methods", 10, False),
    ("hint_ts_anywhere", 10, False), ("hint_scoping", 9, False),
    ("hint_mixed_methods", 9, False), ("hint_protocol", 9, False),
    ("first_methods_sentence_ts", 60, False), ("abstract", 70, False),
    ("auto_exclude", 14, False), ("include", 10, True), ("exclude_reason", 26, True), ("notes", 40, True),
    ("pmc_url", 30, False), ("openalex_id", 13, False), ("doi", 22, False),
]


def list_formula(values, wb=None):
    """Dropdown list for Excel. Excel refuses a list written in the formula
    if it is longer than 255 characters (the file then needs repair). A
    longer list goes to a hidden sheet "Lists" of the workbook wb, one value
    per cell, and the dropdown points to those cells. Without wb, a list
    that is too long stops with a clear message."""
    formula = '"' + ",".join(values) + '"'
    if len(formula) <= 255:
        return formula
    if wb is None:
        raise ValueError(f"dropdown list is {len(formula)} characters; Excel allows 255. "
                         "Use shorter names or fewer values.")
    lists = wb["Lists"] if "Lists" in wb.sheetnames else wb.create_sheet("Lists")
    lists.sheet_state = "hidden"
    col = lists.max_column + 1 if lists.max_row > 1 or lists["A1"].value else 1
    letter = lists.cell(row=1, column=col).column_letter
    for r, value in enumerate(values, 1):
        lists.cell(row=r, column=col, value=value)
    return f"Lists!${letter}$1:${letter}${len(values)}"


def load_config(path=ROOT / "corpus/screening.yaml"):
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def hints_for(row, sentences, patterns):
    """Hint values for one paper. `sentences` is the XML reader's output, or
    None if there is no full text."""
    rx = {k: re.compile(v, re.IGNORECASE) for k, v in patterns.items()}
    head = f"{row.get('title', '')} {row.get('abstract', '')}"
    if sentences:
        head += " " + " ".join(s["sentence"] for s in sentences
                               if s["part"] in ("title", "abstract"))
    ts = rx["thematic_synthesis"]
    out = {
        "full_text": "yes" if sentences else "no",
        "hint_ts_title_abstract": "yes" if ts.search(head) else "no",
        "hint_scoping": "yes" if rx["scoping"].search(head) else "no",
        "hint_mixed_methods": "yes" if rx["mixed_methods"].search(head) else "no",
        "hint_protocol": "yes" if rx["protocol"].search(row.get("title", "")) else "no",
        "hint_ts_methods": "", "hint_ts_anywhere": "", "first_methods_sentence_ts": "",
    }
    if sentences:
        methods = [s["sentence"] for s in sentences
                   if s["part"] in ("methods", "unknown") and ts.search(s["sentence"])]
        anywhere = [s for s in sentences
                    if s["part"] != "references" and ts.search(s["sentence"])]
        out.update(hint_ts_methods=len(methods), hint_ts_anywhere=len(anywhere),
                   first_methods_sentence_ts=(methods[0][:400] if methods else ""))
    return out


def auto_exclude(row, sentences, config):
    """Reasons ("; "-joined) why the rules in screening.yaml `auto_exclude`
    exclude this paper, or "" (a person screens it). Rules only exclude."""
    rules = config.get("auto_exclude") or {}
    reasons = [name for name, pattern in (rules.get("title_rules") or {}).items()
               if re.search(pattern, row.get("title", "") or "", re.IGNORECASE)]
    body = [s for s in sentences or []
            if s["part"] not in ("title", "abstract", "references")]
    if len(body) >= rules.get("min_body_sentences", 30):
        for name, hint in (rules.get("full_text_rules") or {}).items():
            rx = re.compile(config["hints"][hint], re.IGNORECASE)
            text = [s["sentence"] for s in sentences if s["part"] != "references"]
            text.append(f"{row.get('title', '')} {row.get('abstract', '')}")
            if not any(rx.search(t or "") for t in text):
                reasons.append(name)
    return "; ".join(reasons)


def read_xml(path):
    try:
        return extract_sentences_xml(path)
    except Exception as error:   # a broken file should not stop the batch
        print(f"Cannot read {path.name}: {error}", file=sys.stderr)
        return None


def build(rows, xml_folder, config, out):
    wb = Workbook()
    guide = wb.active
    guide.title = "How to screen"
    criteria = config["criteria"]
    lines = [
        ("Screening for the MethodTrace corpus", TITLE),
        ("Fill in the yellow columns on the Screening sheet: include (yes / no / "
         "unclear), exclude_reason (when include is no) and notes.", FONT),
        ("Include", BOLD), (criteria["include"], FONT), ("Exclude", BOLD),
        *[("- " + e, FONT) for e in criteria["exclude"]],
        ("Sample frame", BOLD), (criteria["sample_frame"], FONT),
        ("Hints", BOLD),
        ("Columns starting with hint_ are word searches, not decisions. "
         "hint_ts_methods counts Methods sentences that say \"thematic "
         "synthesis\"; first_methods_sentence_ts shows the first one. "
         "A paper with no hits can still be eligible (check the full text), "
         "and a paper with hits can still be a primary study.", FONT),
        ("auto_exclude", BOLD),
        ("Filled by the rules in screening.yaml (auto_exclude): the paper is "
         "excluded automatically, with the reason shown (protocol, "
         "scoping_review or no_thematic_synthesis). The rules only exclude. "
         "Screen the papers with an empty auto_exclude; for the miss-rate "
         "check, a random sample of excluded papers is screened too.", FONT),
        ("Example row: include = no, exclude_reason = not_evidence_synthesis, "
         "notes = \"interview study; cites Thomas & Harden in the Discussion\".", FONT),
        (f"Criteria version {config['version']} (corpus/screening.yaml).", FONT),
    ]
    for i, (text, font) in enumerate(lines, 1):
        cell = guide.cell(row=i, column=1, value=text)
        cell.font, cell.alignment = font, WRAP
    guide.column_dimensions["A"].width = 110

    ws = wb.create_sheet("Screening")
    for col, (header, width, filled) in enumerate(COLUMNS, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font, cell.fill, cell.alignment = BOLD, FILL_HEAD, WRAP
        ws.column_dimensions[cell.column_letter].width = width
    for r, row in enumerate(rows, 2):
        for col, (header, _, filled) in enumerate(COLUMNS, 1):
            value = row.get(header, "")
            if header in ("rank", "year", "hint_ts_methods", "hint_ts_anywhere") \
                    and str(value).isdigit():
                value = int(value)
            cell = ws.cell(row=r, column=col, value=value)
            if cell.data_type == "f":   # a title starting with "=" is text, not a formula
                cell.data_type = "s"
            cell.font = FONT
            cell.alignment = WRAP if header in ("title", "abstract",
                                                "first_methods_sentence_ts", "notes") else TOP
            if filled:
                cell.fill = FILL_INPUT
    last = max(len(rows) + 1, 2)   # an empty sample still gets valid ranges
    col_of = {h: ws.cell(row=1, column=i).column_letter for i, (h, _, _) in enumerate(COLUMNS, 1)}
    include = DataValidation(type="list", formula1=list_formula(["yes", "no", "unclear"]),
                             allow_blank=True)
    reasons = DataValidation(type="list", allow_blank=True,
                             formula1=list_formula(config["exclude_reasons"], wb))
    ws.add_data_validation(include)
    ws.add_data_validation(reasons)
    include.add(f"{col_of['include']}2:{col_of['include']}{last}")
    reasons.add(f"{col_of['exclude_reason']}2:{col_of['exclude_reason']}{last}")
    ws.freeze_panes = "G2"
    ws.auto_filter.ref = f"A1:{ws.cell(row=1, column=len(COLUMNS)).column_letter}{last}"

    summary = wb.create_sheet("Summary")
    inc = f"Screening!{col_of['include']}2:{col_of['include']}{last}"
    rea = f"Screening!{col_of['exclude_reason']}2:{col_of['exclude_reason']}{last}"
    table = [("Papers", f"=COUNTA(Screening!A2:A{last})"),
             ("Included (yes)", f'=COUNTIF({inc},"yes")'),
             ("Excluded (no)", f'=COUNTIF({inc},"no")'),
             ("Unclear", f'=COUNTIF({inc},"unclear")'),
             ("Not screened yet", f'=COUNTBLANK({inc})')]
    table += [(f"  reason: {r}", f'=COUNTIF({rea},"{r}")') for r in config["exclude_reasons"]]
    years = sorted({str(r.get("year", "")) for r in rows if str(r.get("year", "")).isdigit()})
    if len(years) > 1:   # stratified frames: included and screened per year
        yr = f"Screening!{col_of['year']}2:{col_of['year']}{last}"
        for y in years:
            table.append((f"Year {y}: included (yes)", f'=COUNTIFS({yr},{y},{inc},"yes")'))
            table.append((f"Year {y}: screened", f'=COUNTIFS({yr},{y},{inc},"<>")'))
    for i, (label, formula) in enumerate(table, 1):
        summary.cell(row=i, column=1, value=label).font = FONT
        summary.cell(row=i, column=2, value=formula).font = FONT
    summary.column_dimensions["A"].width = 40
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("sample", type=Path)
    parser.add_argument("xml_folder", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args(argv)
    config = load_config()
    with open(args.sample, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        # only a PMC id names a file: anything else could leave the folder
        pmcid = (row.get("pmcid") or "").strip().upper()
        path = args.xml_folder / f"{pmcid}.xml"
        sentences = read_xml(path) if PMCID.fullmatch(pmcid) and path.exists() else None
        row.update(hints_for(row, sentences, config["hints"]))
        row["auto_exclude"] = auto_exclude(row, sentences, config)
    build(rows, args.xml_folder, config, args.out)
    with_text = sum(r["full_text"] == "yes" for r in rows)
    print(f"Wrote {len(rows)} papers ({with_text} with full text) to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
