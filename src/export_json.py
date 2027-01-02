"""Write the output of a batch run as one JSON file, for reading in the
browser viewer (viewer/index.html) or in other programs.

Usage:
    python src/export_json.py BATCH_FOLDER --out review.json [--items ITEMS]
    python src/export_json.py BATCH_FOLDER --html review.html [--pdfs FOLDER] [--tables]

--html writes the viewer with the data inside it: one file that opens in
a browser by itself (no server, nothing uploaded). When papers are PDFs, PDF.js
(viewer/pdfjs/) is in it too: a person chooses the folder with the PDFs, and
the viewer shows the page with the evidence sentence marked. The PDFs
are not in the file. Someone else sees the same with their own copies of the
PDFs, found by their SHA-256.

BATCH_FOLDER is the output folder of src/batch.py (papers.csv,
item_accuracy.csv, hits/, and values.csv when the profile takes values
out). The judgement is made again from the hits with
the rule of src/judge.py, so it is the same as in paper_item_table.csv,
and each judgement points to the hit rows behind it. Items with
`supplements: true` (e.g. PRISMA, ENTREQ) also count supplement_hits/ (batch
--supplements) rows with supplement_cue "yes", as the batch does; those rows are added to the
evidence with part "supplement" and the file name in section.

The JSON (format "methodtrace-review", schema_version 5):

    {"format": "methodtrace-review", "schema_version": 5,
     "versions": {"tool": ..., "profile": ..., "items": ...},
     "items": [{"id", "label", "group", "reported_if", "not_if",
                "person_decides", "modes": [{"mode", "column", "se", "sp",
                                          "ppv"}]}],
     "papers": [{"id", "file", "file_sha256", "file_size", "input_type", "methods_found",
                 "methods_words", "error",
                 "evidence": [{"id", "dimension", "item", "match",
                               "spans": [[start, end], ...], "use",
                               "use_basis", "use_rule", "rule",
                               "negation_suspected", "part", "section",
                               "page", "places": [{"page", "boxes":
                               [[left, top, right, bottom], ...]}],
                               "table", "row", "col",
                               "context_before", "sentence",
                               "context_after"}],
                 "values": [{"name", "relation", "value", "lower",
                             "upper", "unit", "raw", "source", "page",
                             "part", "section", "sentence", "start",
                             "end", "table", "table_caption", "row",
                             "col", "row_group", "row_label"}],
                 "tables": [{"id", "label", "page", "box": [left, top,
                             right, bottom], "caption", "check",
                             "level", "cells": [{"row", "col", "row_span", "col_span",
                                        "role", "header", "row_group",
                                        "row_label", "text"}]}],
                 "results": [{"item_id", "mode", "column", "found",
                              "evidence": [ids],
                              "negated_evidence": [ids]}]}]}

spans are character offsets of the matched words in "sentence" (end not
included). negated_evidence lists rows that match the item but were not
counted because a negation was suspected; a person may want to read them.
table, row and col say where a hit from a table is (empty for text).
file is the name of the paper's file, without its folder. places say where the
sentence stands in the PDF, a box for each line, as shares (0 to 1) of the
width and height of the page (src/pdf_places.py); [] when it was not found or the
paper is no PDF. They are looked for in the file that the batch read (its path in
papers.csv, or the file of this name in --pdfs FOLDER); without that file, or when it has
changed, there are none, and file_size (bytes) is null.
values are the rows of values.csv for the paper (empty without it);
numbers stay as the text values.csv has, and start / end are offsets
in "sentence". tables ([] without --tables) are those of tables.csv (batch
--tables); a table that goes on on another page has an entry for each part.
box is the place on the page in points from the top left corner, null for XML;
check and level are the columns table_check and table_level. se, sp and ppv are the text of item_accuracy.csv (empty
without --accuracy). Schema 1 had no values and no table, row, col;
schemas 1 and 2 had a "tier" in place of se, sp and ppv, and in each
result; 1 to 3 had no file_sha256, file_size, places and tables, and the whole
path in file; 4 had no level.

The JSON holds sentences from the papers: keep it out of public
repositories unless the licences of the papers allow it.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
if __package__:                 # installed (pipx / pip): methodtrace.export_json
    from .errors import MethodTraceError, reported
    from .paths import items_for_output
    from .judge import (column_name, counts_supplements, found_rows, found_with_supplements,
                        judged_items, modes, supplement_item, supplement_rows)
    from .pdf_places import add_places
    from .version import __version__
else:                           # run as a script: python src/export_json.py
    sys.path.insert(0, str(HERE))
    from errors import MethodTraceError, reported  # noqa: E402
    from paths import items_for_output  # noqa: E402
    from judge import (column_name, counts_supplements, found_rows,  # noqa: E402
                       found_with_supplements, judged_items, modes, supplement_item,
                       supplement_rows)
    from pdf_places import add_places  # noqa: E402
    from version import __version__  # noqa: E402

# PDF.js in viewer/pdfjs/, for pages of one file
VIEWER_LIBRARY = ("pdf.min.js", "pdf.worker.min.js")
FORMAT, SCHEMA_VERSION = "methodtrace-review", 5
VALUE_FIELDS = ("relation", "value", "lower", "upper", "unit", "raw", "source", "page",
                "part", "section", "sentence", "start", "end", "table", "table_caption",
                "row", "col", "row_group", "row_label")
# the browser viewer: viewer/ next to src/ (repository), or
# methodtrace/viewer/ (installed with pipx / pip)
# the installed folder first (methodtrace/viewer/), as in paths.py:
# installed, HERE.parent is site-packages, where another package could
# have a viewer/ of its own
VIEWER = next((p for p in (HERE / "viewer" / "index.html",
                           HERE.parent / "viewer" / "index.html") if p.exists()),
              HERE.parent / "viewer" / "index.html")


CELL_FIELDS = ("row", "col", "row_span", "col_span", "role", "header", "row_group", "row_label", "text")
BOX = ("left", "top", "right", "bottom")


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def spans(sentence, match):
    """Character offsets of each matched text in the sentence (case
    ignored); overlapping spans are merged. A text that starts (ends) with
    a letter or digit is not marked inside a longer word ("NOS" in
    "diagnoses")."""
    found = []
    for text in {m.strip() for m in (match or "").split(";") if m.strip()}:
        lead = r"(?<!\w)" if re.match(r"\w", text) else ""
        tail = r"(?!\w)" if re.search(r"\w$", text) else ""
        for m in re.finditer(lead + re.escape(text) + tail, sentence, re.IGNORECASE):
            found.append([m.start(), m.end()])
    merged = []
    for s, e in sorted(found):
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return merged


def is_true(value):
    return str(value).strip().lower() in ("true", "1", "yes")


def export(folder, items_path=None, pdfs=None, tables=False):
    """The review JSON of a batch output folder. items_path: the items
    file; None: the one the batch recorded in papers.csv, else the
    default profile's. pdfs: a folder to look for the PDFs in. tables:
    also the tables of tables.csv."""
    folder = Path(folder)
    if items_path is None:
        items_path = items_for_output(None, folder / "papers.csv")[0]
    with open(items_path, encoding="utf-8") as f:
        items_file = yaml.safe_load(f)
    items = judged_items(items_file["items"])
    accuracy = {}
    if (folder / "item_accuracy.csv").exists():
        accuracy = {r["column"]: r for r in read_csv(folder / "item_accuracy.csv")}
    papers_csv = read_csv(folder / "papers.csv")
    values = _values_by_paper(folder)
    tables_of = _tables_by_paper(folder) if tables else {}
    there = {}          # the PDFs in the folder pdfs, by name
    for path in sorted(Path(pdfs).rglob("*")) if pdfs else ():
        there.setdefault(path.name, []).append(path)
    versions = {"tool": papers_csv[0]["tool_version"] if papers_csv else __version__,
                "profile": papers_csv[0].get("profile_version", "") if papers_csv else "",
                "items": str(items_file.get("version", ""))}
    out_items = [{
        "id": i["id"], "label": i.get("label", i["id"]), "group": i.get("group", ""),
        "reported_if": i.get("reported_if", ""), "not_if": i.get("not_if", ""),
        "person_decides": bool(i.get("person_decides")),
        "modes": [dict({"mode": m, "column": column_name(i, m)},
                       **{k: accuracy.get(column_name(i, m), {}).get(k, "")
                          for k in ("se", "sp", "ppv")}) for m in modes(i)],
    } for i in items]

    out_papers = []
    for p in papers_csv:
        pid = p["paper_id"]
        text_rows, supp_rows = _paper_rows(folder, pid, items)
        evidence = _evidence(text_rows + supp_rows)
        name = re.split(r"[/\\]", p.get("file", ""))[-1]
        sha256, size = p.get("file_sha256", ""), None
        if p.get("input_type") == "pdf":
            pdf = add_places([p["file"], *there.get(name, [])], sha256, [] if p.get("error") else evidence[:len(text_rows)])
            size = pdf.stat().st_size if pdf else None
        results = [] if p.get("error") else _results(text_rows, supp_rows, items)
        out_papers.append({
            "id": pid, "file": name, "file_sha256": sha256,
            "file_size": size, "input_type": p.get("input_type", ""),
            "methods_found": p.get("methods_found", "") == "yes",
            "methods_words": int(p["methods_words"]) if str(p.get("methods_words", "")).isdigit()
            else None,
            "error": p.get("error", ""), "evidence": evidence, "results": results,
            "values": values.get(pid, []), "tables": tables_of.get(pid, []),
        })
    return {"format": FORMAT, "schema_version": SCHEMA_VERSION, "versions": versions,
            "items": out_items, "papers": out_papers}


def _values_by_paper(folder):
    """{paper id: [value]} from values.csv, if the run wrote one."""
    values = {}
    if (folder / "values.csv").exists():
        for v in read_csv(folder / "values.csv"):
            values.setdefault(v["paper_id"], []).append(
                dict({"name": v.get("item", "")}, **{k: v.get(k, "") for k in VALUE_FIELDS}))
    return values


def _tables_by_paper(folder):
    """{paper id: [table]} from tables.csv, a table for each part of one."""
    if not (folder / "tables.csv").exists():
        raise MethodTraceError(f"{folder} has no tables.csv: run batch with --tables.")
    out, last, at = {}, None, (0, 0)
    with open(folder / "tables.csv", encoding="utf-8-sig", newline="") as f:
        for c in csv.DictReader(f):
            cell = {k: int(c[k]) if k in CELL_FIELDS[:4] else c[k] for k in CELL_FIELDS}
            box = [float(c[k]) for k in BOX] if c.get(BOX[0]) else None
            key = (c["paper_id"], c["table"], c["page"], box, c["caption"])
            # the cells of a table count up (two of one place are parts of one cell): two tables
            # without a label may be alike in all else
            if key != last or (cell["row"], cell["col"]) < at:
                found = out.setdefault(c["paper_id"], [])
                found.append(dict(id=len(found), label=c["table"], page=c["page"], box=box,
                                  caption=c["caption"], check=c.get("table_check", ""), level=c.get("table_level", ""), cells=[]))
            found[-1]["cells"].append(cell)
            last, at = key, (cell["row"], cell["col"])
    return out


def _paper_rows(folder, pid, items):
    """(hit rows of the paper's text, rows of its supplements). Only
    supplement rows that can count are kept (items with supplements:
    true); a supplement has no parts, so match parts do not apply."""
    hits_path = folder / "hits" / f"{pid}.csv"
    rows = read_csv(hits_path) if hits_path.exists() else []
    supp_path = folder / "supplement_hits" / f"{pid}.csv"
    supp_rows = []
    if supp_path.exists():
        supp_rows = [dict(r, section=" | ".join(x for x in (r.get("file", ""),
                                                           r.get("section", "")) if x))
                     for r in supplement_rows(read_csv(supp_path))
                     if any(found_rows([r], supplement_item(i), "all", keep_negated=True)
                            for i in items if counts_supplements(i))]
    return rows, supp_rows


def _evidence(rows):
    """The evidence list of a paper, one entry per row. Each row gets its
    entry's id as `_id`, for the results."""
    evidence = []
    for n, r in enumerate(rows):
        r["_id"] = n
        evidence.append({
            "id": n, "dimension": r.get("dimension", ""), "item": r.get("item", ""),
            "match": r.get("match", ""), "spans": spans(r.get("sentence", ""), r.get("match")),
            "use": r.get("use", ""), "use_basis": r.get("use_basis", ""),
            "use_rule": r.get("use_rule", ""), "rule": r.get("rule", ""),
            "negation_suspected": is_true(r.get("negation_suspected")),
            "part": r.get("part", ""), "section": r.get("section", ""),
            "page": r.get("page", ""), "places": [], "table": r.get("table", ""),
            "row": r.get("row", ""), "col": r.get("col", ""),
            "context_before": r.get("context_before", ""),
            "sentence": r.get("sentence", ""), "context_after": r.get("context_after", ""),
        })
    return evidence


def _results(text_rows, supp_rows, items):
    """The paper's result for each item and mode, with the ids of its
    evidence (rows that count, and negated rows)."""
    results = []
    for item in items:
        for mode in modes(item):
            counted = found_with_supplements(text_rows, supp_rows, item, mode)
            every = found_with_supplements(text_rows, supp_rows, item, mode,
                                           keep_negated=True)
            counted_ids = {r["_id"] for r in counted}
            results.append({
                "item_id": item["id"], "mode": mode, "column": column_name(item, mode),
                "found": bool(counted),
                "evidence": sorted(counted_ids),
                "negated_evidence": sorted(r["_id"] for r in every
                                           if r["_id"] not in counted_ids),
            })
    return results


def json_script(name, data):
    # every "<" escaped, so neither "</script>" nor "<!--" in a paper's
    # text can end or change the script element (JSON reads \u003c as "<")
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return f'<script id="{name}" type="application/json">{text}</script>\n'


def html_page(data):
    """The viewer page with the data in a <script type="application/json">,
    and PDF.js in others when there are PDFs to show. data None: with PDF.js
    only (the web site). PDF.js runs from inside the page, since only then its
    worker is under the page's Content-Security-Policy."""
    page = VIEWER.read_text(encoding="utf-8")
    if "<script>" not in page:
        raise MethodTraceError(f"{VIEWER}: no <script> tag to put the data before")
    block = json_script("embedded-data", data) if data else ""
    if not data or any(p.get("input_type") == "pdf" for p in data.get("papers", [])):
        for name in VIEWER_LIBRARY:
            block += json_script(name, (VIEWER.parent / "pdfjs" / name).read_text(encoding="utf-8"))
    return page.replace("<script>", block + "<script>", 1)


@reported
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("folder", type=Path, help="output folder of a batch run")
    parser.add_argument("--out", type=Path, help="JSON file to write")
    parser.add_argument("--html", type=Path,
                        help="also (or instead) write the viewer with the data inside, as one HTML file")
    parser.add_argument("--items",
                        help="items file of the batch run: a YAML file or a bundled name "
                             "(e.g. items_transparency; default: the one the batch recorded in "
                             "papers.csv, else items_transparency)")
    parser.add_argument("--pdfs", type=Path, metavar="FOLDER",
                        help="where the PDFs are now, if they are not where the batch read them (subfolders too)")
    parser.add_argument("--tables", action="store_true",
                        help="also the tables (tables.csv, written by batch --tables), to compare them with the PDF; "
                             "for many papers the file gets large")
    args = parser.parse_args(argv)
    if args.pdfs and not args.pdfs.is_dir():
        parser.error(f"--pdfs: no folder {args.pdfs}")
    if not (args.folder / "papers.csv").exists():
        sys.exit(f"{args.folder} has no papers.csv: give the output folder of a batch run.")
    if not args.out and not args.html:
        parser.error("give --out (JSON), --html (viewer with the data), or both")
    data = export(args.folder, items_for_output(args.items, args.folder / "papers.csv")[0], args.pdfs,
                  args.tables)
    for path in (args.out, args.html):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    if args.html:
        args.html.write_text(html_page(data), encoding="utf-8")
    written = " and ".join(str(p) for p in (args.out, args.html) if p)
    print(f"{len(data['papers'])} papers, {len(data['items'])} items -> {written}")
    lost = [p["id"] for p in data["papers"] if p["input_type"] == "pdf" and p["file_size"] is None]
    if lost:
        print(f"Warning: {len(lost)} PDFs are not where the batch read them, or have changed ({', '.join(lost[:5])}"
              f"{', ...' if len(lost) > 5 else ''}): their evidence has no marks in the viewer. Say where they are with --pdfs FOLDER.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
