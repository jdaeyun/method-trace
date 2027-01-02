"""Find hits in the main text of one paper and write them to a CSV file.
The paper can be a PDF or a JATS XML file (.xml or .nxml, as from PubMed
Central).

Usage:
    python src/run.py PROFILE.yaml PAPER.pdf HITS.csv [--sentences SENTENCES.csv] [--all-parts]
    python src/run.py PROFILE.yaml PAPER.nxml HITS.csv

--sentences also writes every extracted sentence, so you can check how
well the text was read.
"""
import argparse
import csv
import sys
from pathlib import Path

import xml.etree.ElementTree as ET

import yaml

if __package__:                 # installed (pipx / pip): methodtrace.run
    from .errors import MethodTraceError, reported
    from .citations import PLAIN_DIGITS, citation_rows
    from .matcher import cited_floats, keep_parts, kept_indices, load_profile, search, write_csv
    from .paper import Paper
    from .profile_options import PDF_READING, TABLE_TEXT  # noqa: F401 (run.PDF_READING)
    from .paths import DEFAULT_ITEMS, PROFILE_FOLDERS, bundled_items, bundled_profiles, resolve_items
    from .judge import match_problems
    from .pdf_text import file_sha256
    from .profile_options import reads_only_methods
    from .values import extract_values, write_values
    from .version import __version__
    from .xml_text import extract_sentences_xml
else:                           # run as a script: python src/run.py
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from errors import MethodTraceError, reported  # noqa: E402
    from citations import PLAIN_DIGITS, citation_rows  # noqa: E402
    from paper import Paper  # noqa: E402
    from profile_options import PDF_READING, TABLE_TEXT  # noqa: E402,F401 (run.PDF_READING)
    from matcher import (cited_floats, keep_parts, kept_indices, load_profile,  # noqa: E402
                         search, write_csv)
    from paths import (DEFAULT_ITEMS, PROFILE_FOLDERS, bundled_items, bundled_profiles,  # noqa: E402
                       resolve_items)
    from judge import match_problems  # noqa: E402
    from pdf_text import file_sha256  # noqa: E402
    from profile_options import reads_only_methods  # noqa: E402
    from values import extract_values, write_values  # noqa: E402
    from version import __version__  # noqa: E402
    from xml_text import extract_sentences_xml  # noqa: E402



def resolve_profile(name):
    """A profile file: the path given, or the name of a bundled profile
    ("transparency")."""
    path = Path(name)
    if path.is_file():
        return path
    for folder in PROFILE_FOLDERS:
        candidate = folder / f"{name}.yaml"
        if candidate.is_file():
            return candidate
    raise MethodTraceError(f"Profile not found: {name}. Give a YAML file or one of: "
                           f"{', '.join(bundled_profiles()) or 'none'}.")

def read_items(path):
    """The items of an items file. MethodTraceError if it has none, or is not
    YAML."""
    try:
        with open(path, encoding="utf-8") as f:
            items = (yaml.safe_load(f) or {}).get("items")
    except (yaml.YAMLError, UnicodeDecodeError, AttributeError) as e:
        raise MethodTraceError(f"{path}: not a readable items file: {e}") from None
    if not isinstance(items, list) or not all(isinstance(i, dict) and i.get("id") for i in items):
        raise MethodTraceError(f"{path}: an items file needs `items`, a list of items with an id each")
    return items


def choose_items(given, profile, profile_name="the profile", folder=None):
    """The items file for a run: the one given (a path or a bundled name,
    e.g. "items_transparency"), else the one the profile names (key `items`; looked
    for in the profile's own folder first, when given), else
    annotation/items_transparency.yaml (the default profile's). Refused (MethodTraceError) when it is missing
    or when an active item's match is not in the profile, so that a
    profile is not run with another method's items by mistake."""
    name = given or profile.get("items")
    # beside the profile: "my_items.yaml", or "my_items" alone as for a bundled name
    beside = [Path(folder) / f"{name}{ending}" for ending in ("", ".yaml", ".yml")] if folder and name and not given else []
    path = next((p for p in beside if p.is_file()), None) or (resolve_items(name) if name else DEFAULT_ITEMS)
    if path is None or not Path(path).is_file():
        raise MethodTraceError(f"Items file not found: {name or path}. Give a YAML file or "
                               f"one of: {', '.join(bundled_items()) or 'none'}.")
    items = read_items(path)
    active = [i for i in items if i.get("status") == "active"]
    problems = match_problems(profile, active)
    if problems:
        shown = "; ".join(f"{i}: {p}" for i, p in problems[:5])
        more = f" (and {len(problems) - 5} more)" if len(problems) > 5 else ""
        raise MethodTraceError(f"The items file {Path(path).name} does not fit {profile_name}: "
                               f"{shown}{more}. Give the items file made for this profile "
                               "with --items.")
    return Path(path)


XML_SUFFIXES = {".xml", ".nxml"}



def read_paper(path, tables=None, table_text="rows", pdf_reading=None, quality=None,
               boxes=None):
    """Sentences of a paper: JATS XML by file name ending, PDF otherwise.
    If tables is a list, the paper's tables (with their cells) are added
    to it. table_text: how tables become sentences, "rows" or "cells"
    (profile key `table_text`; see table_grid.cell_units). pdf_reading:
    the profile's PDF reading options (PDF_READING; ignored for XML).
    quality: a dict that gets a PDF's text checks and the errors in
    reading tables (pdf_text.extract_sentences; for XML only the latter).
    boxes: a dict that gets where a PDF's tables, figures and formulas stand on their
    pages, and its raised and lowered letters (extract_sentences); for XML the
    article (extract_sentences_xml)."""
    if table_text not in TABLE_TEXT:
        raise ValueError(f"table_text must be one of {', '.join(TABLE_TEXT)}, not {table_text!r}")
    if Path(path).suffix.lower() in XML_SUFFIXES:
        return extract_sentences_xml(path, tables=tables, table_text=table_text, quality=quality, boxes=boxes)
    # pypdfium2 is needed only for PDFs: XML runs work without it
    if __package__:
        from .pdf_text import extract_sentences
    else:
        from pdf_text import extract_sentences
    return extract_sentences(path, tables=tables, table_text=table_text,
                             pdf_reading=pdf_reading, quality=quality, boxes=boxes)


TABLE_COLUMNS = ["paper_id", "table", "page", "row", "col", "row_span", "col_span",
                 "role", "header", "row_group", "row_label", "text", "caption", "file_sha256",
                 "tool_version", "table_check", "table_level", "left", "top", "right", "bottom"]


def table_csv_rows(tables, paper_id, sha256=""):
    """One row per cell (TABLE_COLUMNS), for tables.csv. left, top, right and
    bottom are the box of the whole table (part) on its page, in points from
    the top left corner; empty for XML."""
    return [dict(paper_id=paper_id, table=t["table"], page=t["page"], caption=t["caption"],
                 file_sha256=sha256, tool_version=__version__, table_check=t.get("check", ""),
                 table_level=t.get("level", ""),
                 **dict(zip(("left", "top", "right", "bottom"), t.get("bbox") or [""] * 4)),
                 **{k: c[k] for k in ("row", "col", "row_span", "col_span", "role",
                                      "header", "row_group", "row_label", "text")})
            for t in tables for c in t["cells"]]


def run(profile_path, pdf_path, all_parts=False, tables=None, values=None, quality=None):
    """Return (all sentences, hits). Hits are only from the parts of the paper
    listed in the profile (include_parts), unless all_parts is True.
    profile_path may also be a profile already loaded (batch runs). If
    tables is a list, the paper's tables are added to it (read_paper).
    If values is a list and the profile has `values`, the paper's value
    rows are added to it (values.extract_values; all parts, whatever
    all_parts says, as each value entry names its own parts). quality:
    see read_paper."""
    profile = (profile_path if isinstance(profile_path, dict)
               else load_profile(resolve_profile(profile_path)))
    want_values = values is not None and bool(profile.get("values"))
    if want_values and tables is None:
        tables = []
    items = read_paper(pdf_path, tables=tables, table_text=profile.get("table_text") or "rows",
                       pdf_reading=profile.get("pdf_reading"), quality=quality)
    pdf_path = Path(pdf_path)
    meta = dict(paper_id=pdf_path.stem, file=pdf_path.name,
                file_sha256=file_sha256(pdf_path))
    if want_values:
        values.extend(extract_values(items, tables, profile, meta))
    texts = None
    if (profile.get("pdf_reading") or {}).get("superscripts"):
        # matching sees superscript digits as plain digits, as without the
        # option ("studies18" for a citation); values see them raised
        texts = [x["sentence"].translate(PLAIN_DIGITS) for x in items]
    paper = Paper.from_records(items, texts=texts, meta=meta)
    # Search only the sentences whose rows would be kept (for speed; all
    # sentences are still context). The output is the same.
    cited = cited_floats(paper.texts, paper.parts, profile)
    keep = None if all_parts else kept_indices(paper.parts, paper.sections, profile, cited)
    rows = search(paper, profile, keep=keep)
    # citations by number, in papers with a numbered reference list
    by_number, _ = citation_rows(paper, profile, existing=rows, keep=keep)
    rows += by_number
    if all_parts:
        return items, rows
    return items, keep_parts(rows, profile, cited)


@reported
def main(argv=None):
    ap = argparse.ArgumentParser(description="Find hits in one paper (PDF or JATS XML).")
    ap.add_argument("--version", action="version", version=f"MethodTrace {__version__}")
    ap.add_argument("profile", help="profile YAML file, or the name of a bundled profile "
                    "(e.g. transparency)")
    ap.add_argument("pdf")
    ap.add_argument("hits_csv")
    ap.add_argument("--sentences", help="also write all extracted sentences to this CSV")
    ap.add_argument("--all-parts", action="store_true",
                    help="keep hits from every part of the paper, not only include_parts")
    ap.add_argument("--tables", help="also write the cells of the paper's tables to this "
                    "CSV (one row per cell, with column heading and row label)")
    ap.add_argument("--values", help="also write the values the profile takes out "
                    "(its `values` entries, e.g. I2) to this CSV, one row per value")
    args = ap.parse_args(argv)

    tables = [] if args.tables else None
    values = [] if args.values else None
    try:
        items, rows = run(args.profile, args.pdf, args.all_parts, tables=tables,
                          values=values)
    except ET.ParseError as e:
        sys.exit(f"Could not read {args.pdf} as XML ({e}).")
    except Exception as e:
        if type(e).__name__ != "PdfiumError":
            raise
        sys.exit(f"Could not open {args.pdf} as a PDF ({e}). "
                 "It may be damaged or password-protected.")
    # output folders are made if they do not exist
    for path in (args.hits_csv, args.sentences, args.tables, args.values):
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
    # utf-8-sig: Excel opens the CSV without broken characters
    with open(args.hits_csv, "w", encoding="utf-8-sig", newline="") as out:
        write_csv(rows, out)
    if args.sentences:
        with open(args.sentences, "w", encoding="utf-8-sig", newline="") as out:
            w = csv.DictWriter(out, fieldnames=["page", "part", "section", "is_heading", "sentence"],
                               extrasaction="ignore")
            w.writeheader()
            w.writerows(items)
    if args.tables:
        with open(args.tables, "w", encoding="utf-8-sig", newline="") as out:
            w = csv.DictWriter(out, fieldnames=TABLE_COLUMNS)
            w.writeheader()
            w.writerows(table_csv_rows(tables, Path(args.pdf).stem,
                                       file_sha256(Path(args.pdf))))
    if args.values:
        with open(args.values, "w", encoding="utf-8-sig", newline="") as out:
            write_values(values, out)
        if not values:
            print("No values: the profile has no `values` entries, or none was found.")
    pages = max((x["page"] for x in items if x["page"] != ""), default=0)
    if pages:
        print(f"{len(items)} sentences, {len(rows)} hits. Last page with text: {pages}.")
    else:
        print(f"{len(items)} sentences, {len(rows)} hits.")
    if not items:
        print("No text found. A PDF may be a scan (OCR is not supported yet); "
              "an XML file may have no body text.")
    elif not args.all_parts and not any(x["part"] == "methods" for x in items):
        # In a PDF the title page is always "unknown", so test for methods
        if reads_only_methods(load_profile(resolve_profile(args.profile))):
            print("Warning: no Methods part found (check the part column with "
                  "--sentences, or use --all-parts). Only hits before the first "
                  "heading (part unknown) were kept.")
        else:
            print("Note: no Methods part found. The other parts the profile reads were searched.")


if __name__ == "__main__":
    main()
