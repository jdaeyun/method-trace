"""The text of papers by section, as JSON or Markdown (`methodtrace parse`),
for other programs, for example an LLM that judges items for which rules
work badly.

Usage:
    python src/parse.py PAPER.pdf --out PAPER.json        (or PAPER.md)
    python src/parse.py INPUT [INPUT ...] --out FOLDER [--format md]
        [--parts methods,tables] [--marked] [--recursive] [--jobs N]
    python src/parse.py INPUT [INPUT ...] --out PAPERS.jsonl [--parts ...]   (one paper on each line)
    python src/parse.py PAPER.pdf --out - [--format md]     (to standard output)

Input: PDF or JATS XML files, or folders with them. The papers are read
as `methodtrace batch` reads them. No profile is needed, nothing is
judged, and no text leaves the computer.

JSON, one file per paper (docs/parsed_papers.md describes each field):

    {"format": "methodtrace-paper", "schema_version": 1,
     "paper_id": "smith2024", "file_sha256": "...", "tool_version": "...",
     "input_type": "pdf",
     "about": {"title": null, "doi": "10.1234/abc.5678", "year": null, "journal": null},
     "methods_found": true, "parts": "all",
     "reading": {"status": "ok", "notes": []},
     "pages": [{"page": 1, "width": 595.3, "height": 841.9}],
     "sections": [{"part": "methods", "heading": "2.1 Interviews", "run_in": false,
                   "sentences": [{"id": "s41", "page": 3,
                                  "text": "We used R2.", "marked": "We used R^2."}]}],
     "tables": [{"id": "t1", "label": "Table 1", "page": 4,
                 "bbox": [56.7, 98.2, 290.4, 310.0],
                 "caption_bbox": [56.7, 80.1, 201.5, 90.3], "caption": "...",
                 "notes": "...", "check": "", "level": "clear", "cells": [{"row": 1, ...}]}],
     "figures": [{"id": "f1", "label": "Figure 1", "page": 5, "bbox": null,
                  "caption_bbox": [306.1, 402.7, 540.2, 433.0], "caption": "..."}],
     "equations": [{"id": "e1", "number": "3", "page": 4,
                    "bbox": [120.0, 301.5, 540.1, 330.2],
                    "after": "s52", "cited_by": ["s52", "s60"]}],
     "references": ["..."]}

Markdown has the same content to read (with --marked, "marked" in place of
"text"): a heading per section, each sentence after its id in square brackets, the tables as Markdown tables.
The ids let a program check that a sentence given as evidence is in the
paper; they are the same in both formats and with any --parts.

A folder also gets papers.csv (one row per paper: was a Methods part
found, notes on the reading, errors). A paper without a Methods part, and
one that could not be read, is named on the screen as well.

The output is the paper's text: whether it may be shared, or sent to a
service outside, depends on the licence of each paper.
"""
import argparse
import contextlib
import csv
import json
import re
import sys
import tempfile
from functools import partial
from pathlib import Path

if __package__:                 # installed (pipx / pip): methodtrace.parse
    from .about import ABOUT, mark_same, same_note
    from .batch import check_jobs, find_papers, in_parallel, paper_ids, quality, reading_error
    from .errors import MethodTraceError, reported
    from .letter_marks import mark
    from .pdf_equations import link
    from .run import XML_SUFFIXES, read_paper, table_csv_rows
    from .version import __version__
    from .xml_text import xml_letters
else:                           # run as a script: python src/parse.py
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from about import ABOUT, mark_same, same_note  # noqa: E402
    from batch import (check_jobs, find_papers, in_parallel, paper_ids,  # noqa: E402
                       quality, reading_error)
    from errors import MethodTraceError, reported  # noqa: E402
    from letter_marks import mark  # noqa: E402
    from pdf_equations import link  # noqa: E402
    from run import XML_SUFFIXES, read_paper, table_csv_rows  # noqa: E402
    from version import __version__  # noqa: E402
    from xml_text import xml_letters  # noqa: E402

# the parts of the running text, as the readers name them
TEXT_PARTS = ["title", "abstract", "keywords", "introduction", "methods", "results", "discussion",
              "back_matter", "other", "unknown"]
PARTS = TEXT_PARTS + ["tables", "figures", "equations", "references"]
STDOUT = "-"        # --out: standard output, for the next program
FORMATS = {".json": "json", ".md": "md", ".markdown": "md"}
LINES = ".jsonl"    # --out: all papers in one file, one on each line
CELL_KEYS = ["row", "col", "row_span", "col_span", "role", "header", "row_group", "row_label", "text"]
PAPER_COLUMNS = ["paper_id", "file", "output", "input_type", "methods_found", "sentences",
                 "tables", "reading", "reading_notes", "error", "file_sha256", "tool_version", *ABOUT, "same_as"]
TABLE_LABEL = re.compile(r"\W*((supplement\w*|extended data|additional|appendix|s\d+)\s+)*e?-?tab",
                         re.I)


def _words(text):
    return " ".join(text.split())


def _page(x):
    return x["page"] if x["page"] != "" else None       # XML has no pages


def _sections(records):
    """The running text: a section starts at each heading, and where the
    part or the section of a sentence changes."""
    out, n, last = [], 0, None
    for x in records:
        place = (x["part"], x["section"])
        if x["is_heading"] or place != last:
            out.append(dict(part=x["part"], heading=x["sentence"] if x["is_heading"]
                            else x["section"] or "", run_in=bool(x.get("run_in")), sentences=[]))
            last = place
        if not x["is_heading"]:
            n += 1
            out[-1]["sentences"].append(dict(id=f"s{n}", page=_page(x), text=x["sentence"]))
    return out


def _floats(records, tables, boxes=None):
    """(tables, figures) from the reader's tables and the records of the
    part tables_figures: captions, notes, and the text of the others.
    They belong together by the readers' number (float), not by the label:
    the parts of a continued table share one, and a table may have none.
    boxes: {that number: (box, box of the caption)} (run.read_paper)."""
    def place(number):
        bbox, caption_bbox = (boxes or {}).get(number, (None, None))
        return dict(bbox=bbox, caption_bbox=caption_bbox)

    def no_cells(page):
        return "doubtful" if page else ""       # as table_grid.table_level: none for XML
    texts, labels, pages, rows = {}, {}, {}, {}
    for x in records:
        label = x["table"] if x.get("in_table") else x["section"]
        key = x.get("float", label)
        texts.setdefault(key, [])
        labels.setdefault(key, label)
        pages.setdefault(key, _page(x))
        if x.get("in_table"):
            rows.setdefault(key, []).append(x["sentence"])
        elif _words(x["sentence"]) != _words(label):
            texts[key].append(x["sentence"])
    out, figures = [], []
    for t in tables:
        # the sentences next to the cells are the caption and the notes
        known = _words(t["table"] + " " + t["caption"])
        notes = [s for s in texts.pop(t.get("float", t["table"]), []) if _words(s) not in known]
        # a PDF's notes under the table come with the cells
        notes += [c["text"] for c in t["cells"] if c["role"] == "note"
                  and _words(c["text"]) not in _words(" ".join(notes))]
        cells = [c for c in table_csv_rows([t], "") if c["role"] != "note"]
        out.append(dict(label=t["table"], page=t["page"] or None, **place(t.get("float")),
                        caption=t["caption"],
                        notes=" ".join(notes),
                        check=t.get("check") or ("" if cells else "no cells"),
                        level=t.get("level", "") if cells else no_cells(t["page"]),
                        cells=[{k: c[k] for k in CELL_KEYS} for c in cells]))
    for key, sentences in texts.items():
        label = labels[key]
        if key in rows or TABLE_LABEL.match(label):
            # a table without cells (a picture): its text, if any, as notes
            out.append(dict(label=label, page=pages[key], **place(key), caption=" ".join(sentences),
                            notes=" ".join(rows.get(key, [])), check="no cells", level=no_cells(pages[key]), cells=[]))
        else:
            figures.append(dict(label=label, page=pages[key], **place(key),
                                caption=" ".join(sentences)))
    return ([dict(id=f"t{k}", **t) for k, t in enumerate(out, 1)],
            [dict(id=f"f{k}", **f) for k, f in enumerate(figures, 1)])


def mark_letters(sections, boxes):
    """Give each sentence with raised or lowered letters its text with marks,
    "marked" (letter_marks). boxes: what the reader has noted
    (run.read_paper); an error in marking them goes there too (letter_error)."""
    if "letter_error" in boxes:
        return
    sentences = [x for s in sections for x in s["sentences"]]
    try:
        pages = [xml_letters(boxes["article"])] if "article" in boxes else boxes.get("letters", [])
        marks = mark([(x["page"], x["text"]) for x in sentences], pages) if pages else []
    except Exception as e:                       # noqa: BLE001
        boxes["letter_error"] = e
        return
    for x, marked in zip(sentences, marks):
        if marked:
            x["marked"] = marked


def _equations(boxes, sections):
    """The formulas of a PDF (pdf_layout.equations, in boxes) with the ids of
    the sentences that they belong to; an error in finding these goes into
    boxes (equation_error)."""
    found = boxes.get("equations", [])
    try:
        links = link(found, [x for s in sections for x in s["sentences"]])
    except Exception as e:                       # noqa: BLE001
        boxes["equation_error"] = e
        return []
    return [dict(id=f"e{k}", number=e["number"], page=e["page"], bbox=e["bbox"], after=after, cited_by=cited)
            for k, (e, (after, cited)) in enumerate(zip(found, links), 1)]


def parse_paper(path, parts=None, paper_id=None, places=True):
    """The paper as a dict (the JSON at the top of this file). parts: the
    names of PARTS to keep, None for all; the ids do not depend on it.
    places: look for where the tables, figures and formulas of a PDF stand,
    and mark raised and lowered letters. A file that cannot be read raises the reader's error, one without any
    text a MethodTraceError."""
    path = Path(path)
    keep = set(parts or PARTS)
    is_pdf = path.suffix.lower() not in XML_SUFFIXES
    if __package__:
        from .pdf_text import file_sha256
    else:
        from pdf_text import file_sha256
    tables, checks, boxes = [], {}, {}
    records = read_paper(path, tables=tables, quality=checks, boxes=boxes if places else None)
    if not records:
        raise MethodTraceError("no text found (a scanned PDF, or XML without body text)")
    reading = quality(path, is_pdf, "", tables, True, checks)
    text, floats, references = [], [], []
    for x in records:
        (floats if x["part"] == "tables_figures" else
         references if x["part"] == "references" else text).append(x)
    all_tables, figures = _floats(floats, tables, boxes.get("floats"))
    sections = _sections(text)
    # an error in what was not asked for is no fault of this output
    if keep & set(TEXT_PARTS):
        mark_letters(sections, boxes)
    else:
        boxes.pop("letter_error", None)
    equations = _equations(boxes, sections) if "equations" in keep else []
    if "equations" not in keep:
        boxes.pop("equation_error", None)
    notes = [x for x in reading["reading_notes"].split("; ") if x]
    if "equation_error" in boxes:
        notes.append(f"the formulas could not be looked for ({type(boxes['equation_error']).__name__})")
    if "letter_error" in boxes:
        notes.append(f"raised and lowered letters could not be marked ({type(boxes['letter_error']).__name__})")
    return dict(
        format="methodtrace-paper", schema_version=1, paper_id=paper_id or path.stem,
        file_sha256=file_sha256(path), tool_version=__version__,
        input_type="pdf" if is_pdf else "xml",
        about={k: v or None for k, v in checks.get("about", dict.fromkeys(ABOUT, "")).items()},
        methods_found=any(x["part"] == "methods" for x in records),
        parts=[p for p in PARTS if p in keep] if parts else "all",
        reading=dict(status="note" if {"equation_error", "letter_error"} & boxes.keys() else reading["reading"] or "not checked", notes=notes),
        pages=boxes.get("pages", []),
        sections=[s for s in sections if s["part"] in keep],
        tables=all_tables if "tables" in keep else [],
        figures=figures if "figures" in keep else [],
        equations=equations,
        references=([x["sentence"] for x in references if not x["is_heading"]]
                    if "references" in keep else []))


def _grid(cells):
    """Rows of the table's cells as text, a merged cell repeated in its
    rows (a row label holds for all of them) but written once across its
    columns; the header rows are joined into one line, their merged cells
    repeated across the columns. Returns (header, rows)."""
    width = max(c["col"] + (c["col_span"] or 1) for c in cells)
    first = min(c["col"] for c in cells)
    header, rows = [[] for _ in range(width - first)], {}
    for c in cells:
        text = _words(c["text"]).replace("|", "\\|")
        cols = range(c["col"] - first, c["col"] - first + (c["col_span"] or 1))
        for r in range(c["row"], c["row"] + (c["row_span"] or 1)):
            if c["role"] == "header":
                for k in cols:
                    if text and text not in header[k]:
                        header[k].append(text)
            else:
                rows.setdefault(r, [""] * (width - first))[cols[0]] = text
    return [" / ".join(h) for h in header], [rows[r] for r in sorted(rows)]


def markdown(paper, marked=False):
    """The dict of parse_paper as Markdown. marked: raised and lowered letters
    of the sentences with marks, "CO_2" (their "marked" in the dict)."""
    notes = "; ".join(paper["reading"]["notes"])
    out = [f"# {paper['paper_id']}", "",
           f"MethodTrace {paper['tool_version']}, sha256 of the file: {paper['file_sha256']}."
           + ("" if paper["parts"] == "all" else f" Only: {', '.join(paper['parts'])}.")
           + (" Raised and lowered letters are marked: R^2, CO_2, w_{ij}." if marked else "")
           + ("" if paper["methods_found"] else " **No Methods part was found in this paper.**")
           + (f" Note on the reading: {notes}." if notes else "")]
    for s in paper["sections"]:
        out += ["", f"{'###' if s['run_in'] else '##'} {s['heading'] or '(no heading)'} ({s['part']})"]
        if s["sentences"]:
            out += [""] + [f"[{x['id']}] {_words(marked and x.get('marked') or x['text'])}"
                           for x in s["sentences"]]
    for t in paper["tables"]:
        caption = (t["caption"] if _words(t["caption"]).startswith(_words(t["label"]))
                   else f"{t['label']} {t['caption']}")
        out += ["", f"## [{t['id']}] {_words(caption)}", ""]
        if t["cells"]:
            header, rows = _grid(t["cells"])
            out += ["| " + " | ".join(row) + " |"
                    for row in [header, ["---"] * len(header)] + rows]
        else:
            out.append("(The cells of this table could not be read.)")
        if t["notes"]:
            out += ["", _words(t["notes"])]
    for f in paper["figures"]:
        out += ["", f"## [{f['id']}] {_words(f['label'])}", "", _words(f["caption"])]
    if paper["references"]:
        out += ["", "## References", ""] + [f"- {_words(x)}" for x in paper["references"]]
    return "\n".join(out).rstrip() + "\n"


def write_paper(paper, out, form, marked=False):
    text = markdown(paper, marked) if form == "md" else json.dumps(paper, ensure_ascii=False,
                                                                   indent=1) + "\n"
    if str(out) == STDOUT:
        if hasattr(sys.stdout, "reconfigure"):      # UTF-8 on every computer
            sys.stdout.reconfigure(encoding="utf-8", newline="\n")
        sys.stdout.write(text)
        return
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def parse_to(path, pid, target, form, parts=None, marked=False):
    """Read one paper and write it. target: the file, a folder (the
    file is then PAPER_ID.json or .md) or "-", standard output. marked: see markdown. Returns its row of papers.csv; a
    paper that cannot be read gets no file, and its error in the row."""
    target = Path(target)
    out = target / f"{pid}.{form}" if target.is_dir() else target
    row = dict({c: "" for c in PAPER_COLUMNS}, paper_id=pid, file=str(path),
               input_type="xml" if path.suffix.lower() in XML_SUFFIXES else "pdf",
               tool_version=__version__)
    try:
        paper = parse_paper(path, parts, pid, places=form != "md" or marked)
    except Exception as e:                       # noqa: BLE001
        text = str(e) if isinstance(e, MethodTraceError) else reading_error(e)[0]
        return dict(row, error=text, reading="note", reading_notes=f"not read: {text}")
    write_paper(paper, out, form, marked)
    return dict(row, output=out.name, methods_found="yes" if paper["methods_found"] else "no",
                sentences=sum(len(s["sentences"]) for s in paper["sections"]),
                tables=len(paper["tables"]), reading=paper["reading"]["status"],
                reading_notes="; ".join(paper["reading"]["notes"]),
                file_sha256=paper["file_sha256"], **{k: v or "" for k, v in paper["about"].items()})


def parse_lines(papers, out, parts=None, jobs=1, log=print):
    """The papers as JSON Lines: the file out with one paper on each line, in
    the order of papers (one that cannot be read has none), and its papers.csv
    next to it, OUT_papers.csv. Returns the rows of this."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".parse_") as folder:
        rows = parse_papers(papers, folder, "json", parts, jobs, log)
        new = Path(folder) / "all"
        with open(new, "w", encoding="utf-8", newline="\n") as f:
            for r in rows:
                if r["output"]:
                    paper = json.loads((Path(folder) / r["output"]).read_text(encoding="utf-8"))
                    f.write(json.dumps(paper, ensure_ascii=False, separators=(",", ":")) + "\n")
                    r["output"] = out.name
        new.replace(out)
    _write_rows(out.with_name(out.stem + "_papers.csv"), rows)
    return rows


def _write_rows(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=PAPER_COLUMNS)
        w.writeheader()
        w.writerows(rows)


def parse_papers(papers, out, form="json", parts=None, jobs=1, log=print, marked=False):
    """parse_to for each paper, into the folder out, with papers.csv.
    Returns the rows of papers.csv."""
    check_jobs(jobs)
    ids = paper_ids(papers)
    out = Path(out)
    if out.exists() and not out.is_dir():
        raise MethodTraceError(f"--out {out} is a file: give a folder for several papers")
    out.mkdir(parents=True, exist_ok=True)
    work = partial(parse_to, target=out, form=form, parts=parts, marked=marked)
    results = (in_parallel(jobs, work, papers, ids) if jobs > 1 and len(papers) > 1
               else (work(p, ids[p]) for p in papers))
    rows = []
    # closed at once when the run stops, so that no process goes on
    with contextlib.closing(results):
        for n, row in enumerate(results, 1):
            rows.append(row)
            if log and (n % 25 == 0 or n == len(papers)):
                log(f"{n}/{len(papers)} papers")
    mark_same(rows)
    _write_rows(out / "papers.csv", rows)
    return rows


def _parts(text):
    """--parts: names of PARTS, with commas between them."""
    names = [p.strip().lower() for p in text.split(",") if p.strip()]
    wrong = [p for p in names if p not in PARTS]
    if wrong or not names:
        raise MethodTraceError(f"--parts {text}: {', '.join(wrong) or 'nothing given'}. Use one "
                               f"or more of: {', '.join(PARTS)}")
    return names


def _tell(rows, parts):
    """What the person has to know about single papers, on stderr."""
    for r in rows:
        if r["error"]:
            print(f"{r['file']}: {r['error']}", file=sys.stderr)
        elif r["methods_found"] == "no":
            print(f"{r['file']}: no Methods part found"
                  + (", so its file has no Methods text" if parts and "methods" in parts else "")
                  + " (methods_found is false)", file=sys.stderr)


def _end(rows, parts, out):
    """What is said after a run over several papers."""
    _tell(rows, parts)
    note = same_note(rows)
    if note:
        print(note, file=sys.stderr)
    _count(rows, out)


def _count(rows, out):
    print(f"{len(rows)} papers, {sum(bool(r['error']) for r in rows)} not read, "
          f"{sum(r['methods_found'] == 'no' for r in rows)} without a Methods part. Output in {out}.")


@reported
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Write the text of papers (PDF or JATS XML) by section, with tables, as JSON "
                    "or Markdown, for other programs such as an LLM. Nothing is judged and no "
                    "text is sent anywhere. The output is the papers' text: sharing it, or "
                    "sending it to a service, depends on their licences.")
    ap.add_argument("--version", action="version", version=f"MethodTrace {__version__}")
    ap.add_argument("inputs", nargs="+", help="paper files (.pdf, .xml, .nxml) or folders")
    ap.add_argument("--out", required=True,
                    help="for one paper: the file to write (.json or .md), or - for standard "
                         "output; for any number of papers: a .jsonl file (JSON Lines, one paper on each "
                         "line), or the output folder, with one file per paper and papers.csv")
    ap.add_argument("--format", choices=["json", "md"],
                    help="with a folder or -: json (default) or md (Markdown)")
    ap.add_argument("--marked", action="store_true",
                    help="Markdown with marks for raised and lowered letters: R^2, CO_2 (the JSON "
                         "always has them, beside the plain text)")
    ap.add_argument("--parts", metavar="PART[,PART]",
                    help=f"keep only these parts, e.g. methods or methods,tables. One or more "
                         f"of: {', '.join(PARTS)} (default: all)")
    ap.add_argument("--recursive", action="store_true", help="also read subfolders")
    ap.add_argument("--jobs", type=int, default=1, metavar="N",
                    help="read N papers at a time, each in its own process (default 1)")
    args = ap.parse_args(argv)
    parts = _parts(args.parts) if args.parts is not None else None
    form = args.format or FORMATS.get(Path(args.out).suffix.lower(), "json")
    if parts and "equations" in parts and form == "md":
        raise MethodTraceError("--parts equations: the formulas are in the JSON only, not in Markdown")
    if args.marked and form != "md":
        raise MethodTraceError("--marked is for Markdown (--format md); the JSON has \"marked\" beside \"text\"")
    papers = find_papers(args.inputs, args.recursive)
    if not papers:
        raise MethodTraceError("No .pdf, .xml or .nxml files found.")
    if args.out == STDOUT:
        if len(papers) > 1 or Path(args.inputs[0]).is_dir():
            raise MethodTraceError("--out -: standard output is for one paper; give a folder")
        rows = [parse_to(papers[0], papers[0].stem, STDOUT, form, parts, args.marked)]
        _tell(rows, parts)
        if rows[0]["error"]:
            sys.exit(1)
        return
    out = Path(args.out)
    if out.suffix.lower() == LINES and not out.is_dir():
        if args.format == "md":
            raise MethodTraceError(f"--out {out} and --format md do not agree")
        rows = parse_lines(papers, out, parts, args.jobs)
        _end(rows, parts, args.out)
        return
    ending = FORMATS.get(out.suffix.lower())
    if ending and not out.is_dir():
        if len(papers) > 1 or Path(args.inputs[0]).is_dir():
            raise MethodTraceError(f"--out {out}: one file is for one paper; give a folder")
        if args.format and args.format != ending:
            raise MethodTraceError(f"--out {out} and --format {args.format} do not agree")
        out.parent.mkdir(parents=True, exist_ok=True)
        rows = [parse_to(papers[0], papers[0].stem, out, ending, parts, args.marked)]
        _tell(rows, parts)
        if rows[0]["error"]:
            sys.exit(1)
        _count(rows, args.out)
    else:
        if len(args.inputs) == 1 and Path(args.inputs[0]).is_file() and out.suffix \
                and not out.is_dir():
            raise MethodTraceError(f"--out {out}: end the name of the file in .json or .md (or .jsonl), or "
                                   "give a folder")
        rows = parse_papers(papers, out, form, parts, args.jobs, marked=args.marked)
        _end(rows, parts, args.out)


if __name__ == "__main__":
    main()
