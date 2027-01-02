"""What a record of the reference standard holds, for the workbook
(make_workbook.py) and for the annotation page (annotate.py), and the CSV
file of the page. Needs no openpyxl.

The CSV has one row per paper and item, with the columns of the workbook's
Records sheet and, for each row, who judged it and when, the file that was
read (seen from the folder of the CSV, with its SHA-256), the items file and
which definition of the item was used.
"""
import csv
import hashlib
import io
import os
import re
import sys
from pathlib import Path

if __package__:                 # installed: methodtrace.annotation.records
    from ..errors import MethodTraceError
    from ..judge import NUMBER, number_items
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    from errors import MethodTraceError  # noqa: E402
    from judge import NUMBER, number_items  # noqa: E402

RECORD_COLUMNS = [
    # (header, width, filled by the annotator)
    ("paper_id", 24, False),
    ("item_id", 26, False),
    ("label", 44, False),
    ("status", 9, False),
    ("reported", 11, True),
    ("value", 10, True),        # the number, for items with kind: number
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
    "value": lambda items: any(i.get("kind") == NUMBER for i in items),
    "tool_names": lambda items: any(i.get("group") == "tools" for i in items),
    "use_basis": lambda items: any(i.get("group") == "tools" for i in items),
    "analysis_step": lambda items: any(i["id"].startswith("check_analysis") for i in items),
}
DEFAULT_SCOPE = ("Only the Methods section, and figures and tables that it cites. Ignore "
                 "the abstract, introduction, results, discussion and references.")
DEFAULT_NA = "e.g. an item about a step that the study design does not have"
ANALYSIS_STEPS = ["coding", "descriptive_themes", "analytical_themes", "confidence",
                  "several", "not_stated"]
# the values a column can have, besides empty; the other columns are free text
CHOICES = {"reported": ["yes", "no", "unclear", "n/a"], "use_basis": ["stated", "context"],
           "analysis_step": ANALYSIS_STEPS, "outside_methods": ["yes"]}
CSV_ONLY = ["annotator", "saved_at", "file", "file_sha256", "items_file", "items_version", "definition"]
CSV_COLUMNS = [c[0] for c in RECORD_COLUMNS] + CSV_ONLY
LATER = {"value"}       # columns that files of older releases do not have
FILLED = [c for c, _, fill in RECORD_COLUMNS if fill]
# what to write in a column, for the workbook and the page
HELP = {
    "value": "Items that ask for a number, with yes only: the number as the paper gives it, such as 48.5 or -0.2, "
        "without a unit or % sign and with a point for the decimals. For a paper that gives none: no.",
    "tool_names": "For tool items: the software named, e.g. NVivo 12. Several: separate with ; "
        "(semicolon).",
    "use_basis": "Tool items only (except tool_use_unspecified): stated = the sentence that "
        "names the tool also names the step; context = only the heading or the "
        "sentences around it show the step. Do not guess: if you would have to guess, "
        "use tool_use_unspecified.",
    "analysis_step": "check_analysis_* items with yes only: which step was checked. coding (stage "
        "1), descriptive_themes (stage 2), analytical_themes (stage 3), confidence "
        "(CERQual or similar), several (say which in the comment), not_stated (the "
        "paper does not say which step).",
    "outside_methods": "yes when the item is reported only outside the Methods heading (e.g. described"
        " only under Results, or only in the abstract). Then reported = no: the scope "
        "is the section headed Methods. This lets us count what the scope leaves out.",
}
DEFINITION = ("label", "reported_if", "not_if")
LONGEST = 20000     # characters of one free text: a slip, not a note, is longer


def decision_columns(people):
    """The further columns in the file of the final answers of so many
    people (agree.py): how an answer became final ("agreement", "one
    person" or "discussion"), and what each of them had said."""
    return ["settled_by"] + [f"person{n}_{c}" for n in range(1, people + 1) for c in ["annotator"] + FILLED]


def record_columns(items):
    """The Records columns for these items (RECORD_COLUMNS without the
    columns that no item needs)."""
    return [c for c in RECORD_COLUMNS
            if c[0] not in ITEM_COLUMNS or ITEM_COLUMNS[c[0]](items)]


def definition(item):
    """A short name for what an item asks (its label, reported_if and
    not_if): another one when a word of them changes."""
    text = "\0".join(" ".join(str(item.get(k) or "").split()) for k in DEFINITION)
    text += "\0" + item["kind"] if item.get("kind") else ""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def tidy_number(text):
    """A number as it is saved ("48.50" -> "48.5"), or None for a text that is
    not only a number: "48%", "48,5", "about 48"."""
    text = str(text).strip().replace("\u2212", "-")
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,2})?", text):
        return None
    return f"{float(text) + 0.0:.15g}"


def tidy_numbers(records, items):
    """Bring the records ({(paper id, item id): record}) of number items to
    yes with a value, no, unclear or n/a, in place. A value without an answer
    is a yes. Returns warnings for what does not go together: a yes without
    a number counts as not answered, a number beside another answer is left out."""
    numbers, out = {i["id"] for i in number_items(items)}, []
    for (paper, item), rec in records.items():
        given = "" if rec.get("value") is None else str(rec["value"]).strip()
        value = tidy_number(given) if given else ""
        if item not in numbers:
            if given:
                out.append(f"{paper} {item}: value = {given!r}, but the item does not ask for a number (left out)")
            rec["value"] = ""
            continue
        if value is None:
            out.append(f"{paper} {item}: value = {given!r} is not a number such as 48.5, without a unit or % sign (left out)")
            value = ""
        if value and not rec.get("reported"):
            rec["reported"] = "yes"
        elif value and rec["reported"] != "yes":
            out.append(f"{paper} {item}: a number, but reported = {rec['reported']} (the number is left out)")
            value = ""
        elif rec.get("reported") == "yes" and not value:
            out.append(f"{paper} {item}: reported yes but no number (left out)")
            rec["reported"] = ""
        rec["value"] = value
    return out


def eligibility_item(items):
    """The id of the item that says whether a paper is eligible at all
    (eligibility: true), or None. When it is "no", the other items need no
    answer."""
    marked = [i["id"] for i in items if i.get("eligibility")]
    if len(marked) > 1:
        raise MethodTraceError(f"more than one item with eligibility: true ({', '.join(marked)})")
    return marked[0] if marked else None


def seen_from(folder, path):
    """path as it is reached from folder (absolute on another drive)."""
    try:
        return Path(os.path.relpath(Path(path).resolve(), Path(folder).resolve())).as_posix()
    except ValueError:
        return Path(path).resolve().as_posix()


def write_sample(path, rows):
    """The list of a drawn sample (sampling.SAMPLE_COLUMNS)."""
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def next_commands(out, args, items):
    """The compare and map commands for a sample drawn with --from-batch,
    for the options of `workbook` and `annotate`."""
    eligible, numbers = eligibility_item(items), number_items(items)
    yes_no = len(numbers) + bool(eligible) < len(items)
    out, results = Path(out), Path(args.from_batch)
    reference = out.with_name(out.stem + "_reference.csv")
    same_items = f" --items {args.items}" if args.items else ""
    strata = ""
    if args.strata:
        strata = f" --papers {args.papers_file or results / 'papers.csv'} --strata {args.strata}"
        if args.id_column != "paper_id":
            strata += f" --id-column {args.id_column}"
    compare = f"  methodtrace compare {out}"
    if yes_no:
        compare += f" {results / 'hits'}/*.csv"
    compare += f" --papers {results / 'papers.csv'}{same_items}"
    lines = []
    if yes_no:
        compare += f" --reference-table {reference}"
        lines.append(f"  methodtrace map {results / 'paper_item_table.csv'} --out map/ --reference "
                     f"{reference}{strata}{f' --eligible {eligible}' if eligible else ''}{same_items}")
    if numbers:
        values, mine = results / "paper_values.csv", out.with_name(out.stem + "_numbers.csv")
        compare += f" --values {values} --reference-numbers {mine}"
        lines.append(f"  methodtrace map {values} --numbers --out map_numbers/ --reference {mine}{strata}")
    return "\n".join([compare] + lines)


def sampling_options(ap):
    """The options that draw the papers from a batch run, for `workbook`
    and `annotate`."""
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


def check_sampling_options(ap, args):
    """Stops when these options do not go together."""
    if args.from_batch:
        if args.papers:
            ap.error("give papers or --from-batch, not both")
        if args.sample is None:
            ap.error("--from-batch needs --sample N")
        if args.papers_file and not args.strata:
            ap.error("--papers goes with --strata")
    elif args.sample is not None or args.strata or args.papers_file:
        ap.error("--sample, --strata and --papers need --from-batch")


class NotSaved(MethodTraceError):
    """A judgement that could not be written, with the reason."""


class RecordsFile:
    """The CSV of the annotation page. Every change is written at once: to
    a file beside it that then takes its place, so that a crash leaves the
    old or the new file, never half of one."""

    def __init__(self, path, rows=None, columns=CSV_COLUMNS):
        """rows: those of a new file, which must not exist, with these
        columns; None: read it."""
        self.path = Path(path)
        self.seen = None        # SHA-256 of the file as it was last read or written
        self.columns = columns
        if rows is None:
            self.rows = self._read()
        else:
            self.rows = [{c: r.get(c, "") for c in columns} for r in rows]
            if self.path.exists():
                raise MethodTraceError(f"{self.path} exists already and may hold judgements.")
        if not self.rows:
            raise MethodTraceError(f"{self.path} has no rows.")
        self.at = {(r["paper_id"], r["item_id"]): r for r in self.rows}
        if len(self.at) != len(self.rows):
            raise MethodTraceError(f"{self.path}: two rows for the same paper and item")
        if rows is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._write()

    def _read(self):
        data = self.path.read_bytes()
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise MethodTraceError(f"{self.path} is not a UTF-8 file (saved from Excel? use "
                                   "\"CSV UTF-8\")") from None
        rows = csv.DictReader(io.StringIO(text, newline=""))
        missing = [c for c in CSV_COLUMNS if c not in (rows.fieldnames or []) and c not in LATER]
        if missing:
            raise MethodTraceError(f"{self.path} is not a file of methodtrace annotate (no column "
                                   f"{', '.join(missing)})")
        self.seen = hashlib.sha256(data).hexdigest()
        if "settled_by" in rows.fieldnames:
            people = sum(c.startswith("person") and c.endswith("_annotator") for c in rows.fieldnames)
            self.columns = CSV_COLUMNS + decision_columns(people)
        found = [{c: r.get(c) or "" for c in self.columns} for r in rows]
        for r in found:
            if "settled_by" in r:       # as compare.py reads it, when a spreadsheet changed it
                r["settled_by"] = r["settled_by"].strip().lower()
        return found

    def _write(self):
        out = io.StringIO(newline="")
        w = csv.DictWriter(out, fieldnames=self.columns)
        w.writeheader()
        w.writerows(self.rows)
        data = out.getvalue().encode("utf-8-sig")
        beside = self.path.with_name(self.path.name + ".part")
        with open(beside, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(beside, self.path)
        self.seen = hashlib.sha256(data).hexdigest()

    def save(self, paper_id, item_id, values, annotator, when):
        """Put values ({column: text}) into the row of this paper and item
        and write the file. NotSaved, with the row as before, if a value is
        not allowed or the file cannot be written or was changed by
        another program."""
        row = self.at.get((paper_id, item_id))
        if row is None:
            raise NotSaved(f"no such paper and item: {paper_id}, {item_id}")
        new = {c: tidy_value(c, v) for c, v in values.items()}
        try:
            if hashlib.sha256(self.path.read_bytes()).hexdigest() != self.seen:
                raise NotSaved(f"{self.path.name} was changed by another program. Stop methodtrace "
                               "annotate and start it again to go on from the changed file.")
            before = dict(row)
            row.update(new, annotator=annotator or row["annotator"], saved_at=when)
            try:
                self._write()
            except OSError:
                row.update(before)
                raise
        except OSError as e:
            raise NotSaved(f"{self.path.name} cannot be written ({e.strerror or type(e).__name__}). "
                           "Is it open in another program, such as Excel?") from None


def tidy_value(column, value):
    """A value as it is saved; NotSaved when the column cannot have it."""
    if column not in FILLED:
        raise NotSaved(f"{column} is not a column to fill in")
    if not isinstance(value, str) or len(value) > LONGEST:
        raise NotSaved(f"{column}: not a text of at most {LONGEST} characters")
    # one line, without control characters: it is one cell of a table
    value = " ".join("".join(ch if ch.isprintable() else " " for ch in value).split())
    if column in CHOICES and value and value not in CHOICES[column]:
        raise NotSaved(f"{column} is {value!r}, not one of {', '.join(CHOICES[column])}")
    if column == "value" and value:
        number = tidy_number(value)
        if number is None:
            raise NotSaved(f"value is {value!r}, not a number such as 48.5, without a unit or % sign")
        return number
    return value
