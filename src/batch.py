"""Run the tool on many papers and write a paper x item table.

Usage:
    python src/batch.py PROFILE.yaml INPUT [INPUT ...] --out OUT_FOLDER
        [--items ITEMS] [--accuracy RESULTS.csv] [--recursive] [--sentences] [--tables] [--all-parts]
        [--supplements FOLDER] [--jobs N]

INPUT is a paper (.pdf, .xml, .nxml) or a folder of papers (with
--recursive, also its subfolders). --items is a YAML file or a bundled
name (items_transparency); without it, the items file the profile names
(key `items`) is used. An items file whose matches are not in the profile
is refused. The output folder gets:

- hits/PAPER_ID.csv: the hits of each paper (as src/run.py writes them).
- papers.csv: one row per paper: file, input type, number of sentences,
  whether a Methods part was found, the number of words in the Methods
  part, the number of hits, the versions, and the error if the paper
  could not be read. For PDFs also the quality checks of
  src/pdf_quality.py: reading (ok / note), the notes, and the numbers
  behind them (odd and unmapped characters, scanned pages, characters
  a page, tables and tables without a grid). With --supplements: the
  supplement files read, their sentences, and the files not read with
  the reason. Last, the title, DOI, year and journal (src/about.py), and
  same_as: the first paper that is the same one (same file or DOI).
- reading_notes.csv: a record of what went wrong in reading: papers that
  could not be read (no results), and PDFs whose quality checks found a
  reason (read and counted as usual). It is no list of papers to correct
  by hand: that would break the correction with a random judged sample.
- paper_items.csv: one row per paper, item and mode, with found (yes / no),
  the number of hit rows and the evidence (each hit sentence with its
  part and section), so a person can check every judgement. With
  --supplements also in_supplement (yes / no; empty if the paper has no
  supplement folder) and the supplement evidence (with the file name).
  in_supplement is a flag for a person, not part of found or of the
  table, except for items with
  `supplements: true` in the items file (PRISMA): their supplement hits
  whose sentence matches the entry's supplement_pattern (a checklist
  title or flow diagram caption; supplement_cue yes) count as found,
  and are in the evidence.
- supplement_hits/PAPER_ID.csv (with --supplements): the hits in the
  paper's supplement files (src/supplements.py), part "supplement",
  and supplement_cue (see src/supplements.py).
- paper_item_table.csv: one row per paper, one column per item: 1 (found),
  0 (not found), empty (the paper could not be read). Tool items have a
  second column ITEM_strict (use stated in the same sentence).
- item_accuracy.csv: one row per table column: Se, Sp and PPV with 95%
  intervals and the reference counts from --accuracy (empty without it),
  and whether the items file marks the item person_decides.
- tables.csv (with --tables): one row per table cell of every paper:
  table label, page, row, column, spans, role (header / body / note),
  the column heading, the row label (first column), the cell text and
  the caption. Nothing in it is judged or counted.
- values.csv (when the profile has `values`): one row per value taken
  out (src/values.py): item, value, lower, upper, unit, the text as
  written, source (text / table), page, part, section, the sentence
  (or the cell as "row label | heading: text") with the value's
  offsets, and for tables the table, caption, row, column and row
  label. No statistics are done.
- paper_values.csv (when an entry of `values` has `per_paper`): one row
  per paper, one column per such entry: its one number, `none`, or empty
  (the paper could not be read); src/paper_values.py. The rows of
  values.csv the number is from have used = 1.

--jobs N reads N papers at a time, each in its own process (default 1).
The output is the same, in the same order: the processes read and judge,
and this one writes.

The judgement rule is in src/judge.py: it is the rule the tool was
measured with against the reference standard. "found" is what the tool
found, not a final "reported": use each item's measured error (and a
person's check for items below the target) before counting it as
reported.

The output holds sentences from the papers: keep it out of public
repositories unless the licences of the papers allow it.
"""
import argparse
import collections
import contextlib
import csv
import multiprocessing
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

import xml.etree.ElementTree as ET
import yaml

HERE = Path(__file__).resolve().parent
if __package__:                 # installed (pipx / pip): methodtrace.batch
    from .about import ABOUT, mark_same, same_note
    from .errors import MethodTraceError, reported
    from .judge import (column_name, counts_supplements, judge, judged_items, modes,
                        supplement_item, supplement_rows)
    from .accuracy import ACCURACY_COLUMNS, item_accuracy, load_accuracy
    from .matcher import load_profile, write_csv
    from .pdf_quality import READING_COLUMNS, reading_row, table_error_note
    from .paths import items_label
    from .pdf_text import file_sha256
    from .profile_options import reads_only_methods
    from .run import (TABLE_COLUMNS, XML_SUFFIXES, choose_items, resolve_profile, run,
                      table_csv_rows)
    from .run_record import write_record
    from .supplements import search_supplements, supplement_folder, write_supplement_hits
    from .paper_values import numbers_too, paper_line
    from .values import VALUE_COLUMNS
    from .version import __version__
else:                           # run as a script: python src/batch.py
    sys.path.insert(0, str(HERE))
    from about import ABOUT, mark_same, same_note  # noqa: E402
    from errors import MethodTraceError, reported  # noqa: E402
    from judge import (column_name, counts_supplements, judge, judged_items,  # noqa: E402
                       modes, supplement_item, supplement_rows)
    from accuracy import ACCURACY_COLUMNS, item_accuracy, load_accuracy  # noqa: E402
    from matcher import load_profile, write_csv  # noqa: E402
    from pdf_quality import READING_COLUMNS, reading_row, table_error_note  # noqa: E402
    from paths import items_label  # noqa: E402
    from pdf_text import file_sha256  # noqa: E402
    from profile_options import reads_only_methods  # noqa: E402
    from run import (TABLE_COLUMNS, XML_SUFFIXES, choose_items, resolve_profile, run,  # noqa: E402
                     table_csv_rows)
    from run_record import write_record  # noqa: E402
    from supplements import (search_supplements, supplement_folder,  # noqa: E402
                             write_supplement_hits)
    from paper_values import numbers_too, paper_line  # noqa: E402
    from values import VALUE_COLUMNS  # noqa: E402
    from version import __version__  # noqa: E402

SUFFIXES = XML_SUFFIXES | {".pdf"}

PAPER_COLUMNS = ["paper_id", "file", "input_type", "sentences", "methods_found",
                 "methods_words", "hits", "error", "all_parts", "tool_version",
                 "profile_version", "items_version", "items_file", "file_sha256",
                 "supplement_files", "supplement_sentences", "supplement_not_read"] + READING_COLUMNS + [
                 *ABOUT, "same_as"]
NOTES_COLUMNS = ["paper_id", "file", "input_type", "error"] + READING_COLUMNS
ITEM_COLUMNS = ["paper_id", "item_id", "mode", "found", "hit_rows", "evidence",
                "in_supplement", "supplement_evidence",
                "tool_version", "profile_version", "items_version"]
WORD = re.compile(r"\w+(?:[-'’]\w+)*")


def find_papers(inputs, recursive=False):
    """Paper files from files and folders, in a fixed (sorted) order. A
    file named twice (on its own and in its folder) is read once."""
    papers = []
    for name in inputs:
        path = Path(name)
        if path.is_dir():
            found = path.rglob("*") if recursive else path.iterdir()
            papers += sorted(p for p in found if p.is_file() and p.suffix.lower() in SUFFIXES)
        elif path.is_file():
            papers.append(path)
        else:
            raise MethodTraceError(f"Not found: {name}")
    unique, seen = [], set()
    for p in papers:
        key = p.resolve()
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def paper_ids(papers):
    """{path: paper id}. The id is the file name without its ending (as in
    run.py). Raises if two files would get the same id (e.g. a.pdf and
    a.xml), since their rows could not be told apart. Ids that differ
    only in case (a.pdf, A.pdf) count as the same: their hits files
    would be one file on Windows and macOS."""
    ids, seen = {}, {}
    for p in papers:
        pid = p.stem
        if pid.lower() in seen:
            raise MethodTraceError(f"Two papers with the same id {pid!r}: {seen[pid.lower()]} "
                                   f"and {p}. Run PDF and XML files in separate batches, "
                                   "or rename one.")
        seen[pid.lower()] = p
        ids[p] = pid
    return ids


def methods_words(sentences):
    """Words in the Methods part, headings left out."""
    return sum(len(WORD.findall(x["sentence"])) for x in sentences
               if x["part"] == "methods" and not x.get("is_heading"))


def evidence(rows):
    """Hit sentences of one judgement, one per line, with where they are
    (one line per hit row: the same sentence twice only for another item,
    use or section)."""
    seen, out = set(), []
    for r in rows:
        key = (r.get("page"), r.get("section"), r["item"], r.get("use"), r["sentence"])
        if key in seen:
            continue
        seen.add(key)
        where = r.get("part") or ""
        if where == "supplement" and r.get("file"):
            where += f" | {r['file']}"
        if r.get("section"):
            where += f" | {r['section']}"
        if r.get("page") not in (None, ""):
            where += f" | p{r['page']}"
        use = f" ({r['use']})" if r.get("use") else ""
        out.append(f"[{where}] {r['item']}{use}: {r['sentence']}")
    return "\n".join(out)


def read_one(profile, path, all_parts, stop_on_error=False, tables=None, values=None,
             checks=None):
    """(sentences, rows, error). Errors are returned, so the batch goes on
    and the tables are still written: a file that is not XML or a damaged
    PDF, and also any other error (its type and message; it may be a bug,
    so it is kept apart from unreadable files). stop_on_error raises any
    error other than an unreadable file (for debugging). checks: a dict
    for a PDF's text checks (run.read_paper's quality)."""
    if checks is None and stop_on_error:
        checks = {}         # to be told of errors in reading a table
    try:
        sentences, rows = run(profile, path, all_parts, tables=tables, values=values,
                              quality=checks)
    except Exception as e:                       # noqa: BLE001
        text, unreadable = reading_error(e)
        if stop_on_error and not unreadable:
            raise
        return [], [], text
    if stop_on_error and checks.get("table_errors"):
        # (not in the try: a PdfiumError here is not an unreadable file)
        raise checks["table_errors"][0][1]
    return sentences, rows, ""


def reading_error(e):
    """(what to write about an error while reading a paper, True if the
    file is not readable: not XML, or a damaged PDF)."""
    if isinstance(e, ET.ParseError):
        text, unreadable = f"not readable as XML: {e}", True
    elif type(e).__name__ == "PdfiumError":
        text, unreadable = f"not readable as PDF: {e}", True
    else:
        text, unreadable = f"error while reading: {type(e).__name__}: {e}", False
    return text.replace("\n", " "), unreadable


class _Reader:
    """Reads and judges one paper at a time: everything batch does for a
    paper but writing. With --jobs each process has its own (_start)."""

    def __init__(self, profile, items_file, items_name, all_parts=False, sentences_too=False,
                 stop_on_error=False, tables_too=False, supplements=None):
        self.profile, self.items_name = profile, items_name
        self.all_parts, self.sentences_too = all_parts, sentences_too
        self.stop_on_error, self.tables_too = stop_on_error, tables_too
        self.supplements = supplements
        self.items = judged_items(items_file["items"])
        # supplements have no parts: an item's match parts do not apply there
        self.supplement_items = [supplement_item(i) for i in self.items]
        self.columns = [column_name(i, m) for i in self.items for m in modes(i)]
        self.values_too = bool(profile.get("values"))
        # the profile reads table cells: tables without a grid are noted
        self.use_tables = self.values_too or profile.get("table_text") == "cells"
        self.versions = dict(tool_version=__version__,
                             profile_version=str(profile.get("version", "")),
                             items_version=str(items_file.get("version", "")))

    def read(self, path, pid):
        """What batch writes for the paper: dict(rows, sentences, cells,
        values, supp_rows: the rows of its files, None where there is
        nothing to write; paper, line, judged, numbers: its rows of
        papers.csv, the paper x item table, paper_items.csv and
        paper_values.csv)."""
        is_pdf = path.suffix.lower() not in XML_SUFFIXES
        # the tables of a PDF are always taken (the checks count those without
        # a grid); it does not change the sentences
        tables = [] if self.tables_too or is_pdf else None
        values = [] if self.values_too else None
        checks = {}     # text checks, read with the sentences (one opening of the PDF)
        sentences, rows, error = read_one(self.profile, path, self.all_parts,
                                          self.stop_on_error, tables, values, checks)
        try:
            sha = file_sha256(path)
        except OSError as e:                 # gone or locked since it was listed
            sha = ""
            error = error or f"not readable: {e}".replace("\n", " ")
        cells = table_csv_rows(tables, pid, sha) if self.tables_too and not error else None
        value_rows = ([dict(v, paper_id=pid) for v in values]
                      if self.values_too and not error else None)
        if not error and not sentences:
            error = "no text found (a scanned PDF, or XML without body text)"
        numbers = dict(paper_id=pid, **paper_line(value_rows, self.profile, not error))
        methods = any(x["part"] == "methods" for x in sentences)
        supp_rows, supp_cols = None, {}
        if self.supplements is not None:
            supp_rows, supp_cols = read_supplements(self.profile, self.supplements, pid, path,
                                                    self.stop_on_error)
        paper = dict(
            paper_id=pid, file=str(path),
            input_type="pdf" if is_pdf else "xml",
            sentences=len(sentences), methods_found="yes" if methods else "no",
            methods_words=methods_words(sentences), hits=len(rows), error=error,
            all_parts="yes" if self.all_parts else "no", file_sha256=sha, **supp_cols,
            **quality(path, is_pdf, error, tables, self.use_tables, checks), **self.versions,
            items_file=self.items_name, **checks.get("about", {}))
        line, judged = _judge_paper(pid, rows, supp_rows, error, self.items,
                                    self.supplement_items, len(self.columns), self.versions)
        return dict(rows=rows, sentences=sentences if self.sentences_too else None,
                    cells=cells, values=value_rows, numbers=numbers, supp_rows=supp_rows,
                    paper=paper, line=line, judged=judged)


_reader = None      # the _Reader of a worker process


def _start(profile_file, *settings):
    """Starts a worker process: the profile is read again there (its
    compiled patterns stay in the process)."""
    global _reader
    _reader = _Reader(load_profile(profile_file), *settings)


def _work(path, pid):
    return _reader.read(path, pid)


def in_parallel(jobs, work, papers, ids, start=None, start_args=()):
    """work(path, paper id) of each paper, in the order of papers, by up
    to jobs processes (each calls start(*start_args) first). Only a few
    papers more than the processes can read are handed out at a time, so
    finished ones do not pile up behind a long one."""
    if sys.platform == "win32":
        jobs = min(jobs, 61)        # the most Windows can wait for
    # spawn on every system: a fresh process, no copy of open files
    pool = ProcessPoolExecutor(min(jobs, len(papers)), multiprocessing.get_context("spawn"),
                               start, start_args)
    waiting, left = collections.deque(), iter(papers)
    try:
        while True:
            while len(waiting) < 4 * jobs:
                path = next(left, None)
                if path is None:
                    break
                waiting.append(pool.submit(work, path, ids[path]))
            if not waiting:
                return
            yield waiting.popleft().result()
    except BrokenProcessPool:
        raise MethodTraceError("a process of --jobs stopped before its paper was read (too "
                               "little memory, or a file that crashes the PDF reader): try a "
                               "smaller --jobs, or run without it") from None
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def check_jobs(jobs):
    if jobs < 1:
        raise MethodTraceError(f"--jobs {jobs}: give 1 or more")


def batch(profile_path, papers, out, items_path=None, all_parts=False,
          sentences_too=False, log=print, accuracy_path=None, stop_on_error=False,
          tables_too=False, supplements=None, jobs=1):
    """Run the tool on papers and write the output folder (see the top of
    this file). Returns the rows of papers.csv, paper_items.csv and
    paper_item_table.csv. A script that calls it with jobs above 1 needs
    `if __name__ == "__main__":` around the call (multiprocessing)."""
    check_jobs(jobs)
    if all_parts and accuracy_path:
        # the accuracy was measured on hits from include_parts only
        raise MethodTraceError("--accuracy cannot be used with --all-parts: the measured error "
                               "is for hits from the parts the profile reads "
                               "(include_parts) only")
    profile_file = resolve_profile(profile_path)
    profile = load_profile(profile_file)
    # the items file given, or the one the profile names (key items)
    items_path = choose_items(items_path, profile, f"the profile {Path(str(profile_path)).stem}", Path(profile_file).parent)
    with open(items_path, encoding="utf-8") as f:
        items_file = yaml.safe_load(f)
    settings = (items_file, items_label(items_path), all_parts, sentences_too, stop_on_error,
                tables_too, supplements)
    reader = _Reader(profile, *settings)
    columns = reader.columns
    ids = paper_ids(papers)
    out = Path(out)
    _prepare_output(out, ids, supplements, sentences_too)

    paper_rows, item_rows, table, numbers = [], [], [], []
    accuracy = load_accuracy(accuracy_path) if accuracy_path else None
    person = {i["id"] for i in items_file["items"] if i.get("person_decides")}
    start = time.time()
    # tables.csv and values.csv are written paper by paper (they can be
    # large): rows of the papers read so far stay if the run stops
    with contextlib.ExitStack() as streams:
        cell_out = (streams.enter_context(_Stream(out / "tables.csv", TABLE_COLUMNS))
                    if tables_too else None)
        value_out = (streams.enter_context(_Stream(out / "values.csv", VALUE_COLUMNS))
                     if reader.values_too else None)
        if jobs > 1 and len(papers) > 1:
            results = in_parallel(jobs, _work, papers, ids, _start, (profile_file,) + settings)
        else:
            results = (reader.read(path, ids[path]) for path in papers)
        # closed at once when the run stops, so that no process goes on
        streams.enter_context(contextlib.closing(results))
        for n, done in enumerate(results, 1):
            pid = done["paper"]["paper_id"]
            if done["cells"] is not None:
                cell_out.write(done["cells"])
            if done["values"] is not None:
                value_out.write(done["values"])
            _write_paper_files(out, pid, done["rows"], done["sentences"])
            if done["supp_rows"] is not None:
                with open(out / "supplement_hits" / f"{pid}.csv", "w", encoding="utf-8-sig",
                          newline="") as f:
                    write_supplement_hits(done["supp_rows"], f)
            paper_rows.append(done["paper"])
            item_rows += done["judged"]
            table.append(done["line"])
            numbers.append(done["numbers"])
            if log and (n % 25 == 0 or n == len(papers)):
                log(f"{n}/{len(papers)} papers ({time.time() - start:.0f} s)")
    mark_same(paper_rows)
    _write(out / "papers.csv", PAPER_COLUMNS, paper_rows)
    _write(out / "reading_notes.csv", NOTES_COLUMNS,
           [{k: r[k] for k in NOTES_COLUMNS} for r in paper_rows if r["reading"] == "note"])
    _write(out / "paper_items.csv", ITEM_COLUMNS, item_rows)
    _write(out / "paper_item_table.csv", ["paper_id"] + columns, table)
    if numbers_too(profile):
        _write(out / "paper_values.csv", ["paper_id"] + numbers_too(profile), numbers)
    _write(out / "item_accuracy.csv", ACCURACY_COLUMNS,
           item_accuracy(columns, accuracy, person))
    return paper_rows, item_rows, table


def _prepare_output(out, ids, supplements, sentences_too):
    """Check the output folder and make its subfolders. Hits files of
    papers not in this run (an output folder used again) would be read
    by compare.py as papers of this run, so they stop the run."""
    this_run = set(ids.values())
    for folder in ("hits", "supplement_hits"):
        old = sorted(p.stem for p in (out / folder).glob("*.csv")
                     if p.stem not in this_run) if (out / folder).is_dir() else []
        if old:
            raise MethodTraceError(f"{out / folder} has hits files of papers not in this run "
                                   f"({', '.join(old[:5])}{' ...' if len(old) > 5 else ''}). "
                                   f"Use an empty output folder.")
    if supplements is not None and not Path(supplements).is_dir():
        raise MethodTraceError(f"Supplements folder not found: {supplements}")
    (out / "hits").mkdir(parents=True, exist_ok=True)
    if supplements is not None:
        (out / "supplement_hits").mkdir(parents=True, exist_ok=True)
    if sentences_too:
        (out / "sentences").mkdir(parents=True, exist_ok=True)


def _write_paper_files(out, pid, rows, sentences=None):
    """OUT/hits/PAPER.csv, and OUT/sentences/PAPER.csv if sentences is a
    list (--sentences)."""
    with open(out / "hits" / f"{pid}.csv", "w", encoding="utf-8-sig", newline="") as f:
        write_csv(rows, f)
    if sentences is not None:
        with open(out / "sentences" / f"{pid}.csv", "w", encoding="utf-8-sig",
                  newline="") as f:
            w = csv.DictWriter(f, fieldnames=["page", "part", "section", "is_heading",
                                              "sentence"], extrasaction="ignore")
            w.writeheader()
            w.writerows(sentences)


def _judge_paper(pid, rows, supp_rows, error, items, supplement_items, n_columns, versions):
    """(row of the paper x item table, rows of paper_items.csv) for one
    paper. A paper that could not be read has empty cells and no item
    rows. supp_rows: the supplements' hit rows, or None (no folder)."""
    line = dict(paper_id=pid)
    item_rows = []
    in_supp = (judge(supp_rows, supplement_items) if supp_rows is not None
               else [(None, None, None)] * n_columns)
    for (item, mode, found), (_, _, supp) in zip(judge(rows, items), in_supp):
        col = column_name(item, mode)
        if error:
            line[col] = ""
            continue
        if supp and counts_supplements(item):
            # a PRISMA checklist or flow diagram given as a file
            found = found + supplement_rows(supp)
        line[col] = 1 if found else 0
        item_rows.append(dict(paper_id=pid, item_id=item["id"], mode=mode,
                              found="yes" if found else "no",
                              hit_rows=len(found),
                              evidence=evidence(found),
                              in_supplement="" if supp is None else ("yes" if supp else "no"),
                              supplement_evidence=evidence(supp or []), **versions))
    return line, item_rows


def read_supplements(profile, root, pid, path, stop_on_error=False):
    """(hit rows, papers.csv columns) for the supplements of one paper,
    from ROOT/PAPER_ID (supplements.py). No folder: rows None and the
    columns say so. An error is noted in the columns (rows None), unless
    stop_on_error."""
    folder = supplement_folder(root, pid)
    if folder is None:
        return None, dict(supplement_files=0, supplement_sentences=0,
                          supplement_not_read="no supplement folder")
    try:
        rows, files = search_supplements(profile, folder, pid, path)
    except Exception as e:                       # noqa: BLE001
        if stop_on_error:
            raise
        return None, dict(supplement_files=0, supplement_sentences=0,
                          supplement_not_read=f"error: {type(e).__name__}: {e}"[:300])
    return rows, dict(
        supplement_files=sum(1 for f in files if not f["reason"]),
        supplement_sentences=sum(f["sentences"] for f in files),
        supplement_not_read="; ".join(f"{f['file']} ({f['reason']})"
                                      for f in files if f["reason"]))


def quality(path, is_pdf, error, tables, use_tables, checks=None):
    """The columns on the reading of papers.csv (pdf_quality.reading_row): for a PDF that
    was read, its checks; a paper that could not be read, and one with an error
    of the tool in reading its tables, always has reading = note; else
    XML has no checks (reading empty). checks: the text checks made while
    reading ({"text": ...} or {"error": ...}) and "table_errors", if any."""
    checks = checks or {}
    empty = {k: "" for k in READING_COLUMNS}
    if error:
        return dict(empty, reading="note", reading_notes=f"not read: {error}")
    faults = table_error_note(checks.get("table_errors") or [])
    if not is_pdf:
        return dict(empty, reading="note", reading_notes=faults) if faults else empty
    try:
        if "error" in checks:
            raise checks["error"]
        row = reading_row(path, tables or [], use_tables, text=checks.get("text"))
    except Exception as e:                       # noqa: BLE001
        row = dict(empty, reading="note", reading_notes=f"quality check failed: {type(e).__name__}")
    if faults:
        row.update(reading="note", reading_notes="; ".join(x for x in (faults, row["reading_notes"]) if x))
    return row


class _Stream:
    """A CSV written row by row (utf-8-sig, header first)."""

    def __init__(self, path, columns):
        self.file = open(path, "w", encoding="utf-8-sig", newline="")
        self.writer = csv.DictWriter(self.file, fieldnames=columns)
        self.writer.writeheader()

    def write(self, rows):
        self.writer.writerows(rows)
        self.file.flush()

    def close(self):
        self.file.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _write(path, columns, rows):
    # utf-8-sig: Excel opens the CSV without broken characters
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)


@reported
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Run the tool on many papers and write a paper x item table.")
    ap.add_argument("--version", action="version", version=f"MethodTrace {__version__}")
    ap.add_argument("profile", help="profile YAML file, or the name of a bundled profile "
                    "(e.g. transparency)")
    ap.add_argument("inputs", nargs="+", help="paper files (.pdf, .xml, .nxml) or folders")
    ap.add_argument("--out", required=True, help="output folder")
    ap.add_argument("--items",
                    help="items file with the match of each item: a YAML file or a bundled "
                         "name (e.g. items_transparency); default: the one the profile names, else "
                         "items_transparency.yaml")
    ap.add_argument("--accuracy",
                    help="annotation/compare.py results on an evaluation sample: each "
                         "item's Se, Sp and PPV go into item_accuracy.csv")
    ap.add_argument("--recursive", action="store_true", help="also read subfolders")
    ap.add_argument("--sentences", action="store_true",
                    help="also write every extracted sentence (OUT/sentences/)")
    ap.add_argument("--tables", action="store_true",
                    help="also write the cells of every table (OUT/tables.csv)")
    ap.add_argument("--all-parts", action="store_true",
                    help="keep hits from every part of the paper, not only include_parts")
    ap.add_argument("--supplements", metavar="FOLDER",
                    help="folder with one subfolder per paper (named by the paper id) holding "
                         "its supplementary files: their hits go to supplement_hits/ and "
                         "paper_items.csv flags items also found there (not counted as found)")
    ap.add_argument("--stop-on-error", action="store_true",
                    help="stop at the first error that is not an unreadable file "
                         "(default: write it in papers.csv and go on)")
    ap.add_argument("--jobs", type=int, default=1, metavar="N",
                    help="read N papers at a time, each in its own process (default 1; at "
                         "most the number of processor cores is useful). The output is the "
                         "same; memory use grows with N")
    args = ap.parse_args(argv)
    papers = find_papers(args.inputs, args.recursive)
    if not papers:
        raise SystemExit("No .pdf, .xml or .nxml files found.")
    paper_rows, _, _ = batch(args.profile, papers, args.out, args.items, args.all_parts,
                             args.sentences, accuracy_path=args.accuracy,
                             stop_on_error=args.stop_on_error, tables_too=args.tables,
                             supplements=args.supplements, jobs=args.jobs)
    errors = sum(bool(r["error"]) for r in paper_rows)
    no_methods = sum(r["methods_found"] == "no" and not r["error"] for r in paper_rows)
    noted = sum(r["reading"] == "note" and not r["error"] for r in paper_rows)
    # (for a profile that reads the whole paper the count is for information only)
    methods_only = reads_only_methods(load_profile(resolve_profile(args.profile)))
    print(f"{len(paper_rows)} papers, {errors} not read, {no_methods} without a Methods "
          + ("part (check these: their hits come only from the part before the first "
             "heading), " if methods_only else "heading, ")
          + f"{noted} papers with a note on their reading (reading_notes.csv). "
          + (f"{sum(r['supplement_not_read'] != 'no supplement folder' for r in paper_rows)} "
             f"papers with a supplement folder. " if args.supplements else "")
          + f"Output in {args.out}.")
    note = same_note(paper_rows)
    if note:
        print(note, file=sys.stderr)
    profile = resolve_profile(args.profile)
    options = dict(vars(args), profile=profile, items=choose_items(args.items, load_profile(profile), folder=Path(profile).parent), inputs=None,
                   supplements=args.supplements and Path(args.supplements))
    write_record(args.out, "batch", options, files=("profile", "items", "accuracy"), messages=[note] if note else [],
                 more=dict(papers=len(paper_rows), papers_not_read=errors,
                           **{k: paper_rows[0][k] for k in ("profile_version", "items_version") if paper_rows}))


if __name__ == "__main__":
    main()
