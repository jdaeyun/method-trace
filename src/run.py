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

if __package__:                 # installed (pipx / pip): methodtrace.run
    from .citations import PLAIN_DIGITS, citation_rows
    from .matcher import cited_floats, keep_parts, kept_indices, load_profile, search, write_csv
    from .paths import PROFILE_FOLDERS
    from .pdf_text import file_sha256
    from .values import extract_values, write_values
    from .version import __version__
    from .xml_text import extract_sentences_xml
else:                           # run as a script: python src/run.py
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from citations import PLAIN_DIGITS, citation_rows  # noqa: E402
    from matcher import (cited_floats, keep_parts, kept_indices, load_profile,  # noqa: E402
                         search, write_csv)
    from paths import PROFILE_FOLDERS  # noqa: E402
    from pdf_text import file_sha256  # noqa: E402
    from values import extract_values, write_values  # noqa: E402
    from version import __version__  # noqa: E402
    from xml_text import extract_sentences_xml  # noqa: E402



def bundled_profiles():
    return sorted({p.stem for folder in PROFILE_FOLDERS if folder.is_dir()
                   for p in folder.glob("*.yaml")})


def resolve_profile(name):
    """A profile file: the path given, or the name of a bundled profile
    ("thematic_synthesis")."""
    path = Path(name)
    if path.is_file():
        return path
    for folder in PROFILE_FOLDERS:
        candidate = folder / f"{name}.yaml"
        if candidate.is_file():
            return candidate
    raise SystemExit(f"Profile not found: {name}. Give a YAML file or one of: "
                     f"{', '.join(bundled_profiles()) or 'none'}.")

XML_SUFFIXES = {".xml", ".nxml"}


TABLE_TEXT = ("rows", "cells")
# PDF reading options a profile can switch on (`pdf_reading`), all off by
# default: captionless_tables (tables without a caption on their page,
# found by their rules; pdf_layout.ruled_tables), heading_numbers
# (numbered headings chosen for the whole paper; pdf_text.numbered_chain),
# reading_order (running text in XY-cut order; pdf_layout.xy_order),
# superscripts (raised digits as superscript digits; pdf_layout.superscript_text)
PDF_READING = ("captionless_tables", "heading_numbers", "reading_order", "superscripts")


def read_paper(path, tables=None, table_text="rows", pdf_reading=None):
    """Sentences of a paper: JATS XML by file name ending, PDF otherwise.
    If tables is a list, the paper's tables (with their cells) are added
    to it. table_text: how tables become sentences, "rows" or "cells"
    (profile key `table_text`; see table_grid.cell_units). pdf_reading:
    the profile's PDF reading options (PDF_READING; ignored for XML)."""
    if table_text not in TABLE_TEXT:
        raise ValueError(f"table_text must be one of {', '.join(TABLE_TEXT)}, not {table_text!r}")
    if Path(path).suffix.lower() in XML_SUFFIXES:
        return extract_sentences_xml(path, tables=tables, table_text=table_text)
    # pypdfium2 is needed only for PDFs: XML runs work without it
    if __package__:
        from .pdf_text import extract_sentences
    else:
        from pdf_text import extract_sentences
    return extract_sentences(path, tables=tables, table_text=table_text,
                             pdf_reading=pdf_reading)


TABLE_COLUMNS = ["paper_id", "table", "page", "row", "col", "row_span", "col_span",
                 "role", "header", "row_label", "text", "caption", "file_sha256",
                 "tool_version"]


def table_csv_rows(tables, paper_id, sha256=""):
    """One row per cell (TABLE_COLUMNS), for tables.csv."""
    return [dict(paper_id=paper_id, table=t["table"], page=t["page"], caption=t["caption"],
                 file_sha256=sha256, tool_version=__version__,
                 **{k: c[k] for k in ("row", "col", "row_span", "col_span", "role",
                                      "header", "row_label", "text")})
            for t in tables for c in t["cells"]]


def run(profile_path, pdf_path, all_parts=False, tables=None, values=None):
    """Return (all sentences, hits). Hits are only from the parts of the paper
    listed in the profile (include_parts), unless all_parts is True.
    profile_path may also be a profile already loaded (batch runs). If
    tables is a list, the paper's tables are added to it (read_paper).
    If values is a list and the profile has `values`, the paper's value
    rows are added to it (values.extract_values; all parts, whatever
    all_parts says, as each value entry names its own parts)."""
    profile = (profile_path if isinstance(profile_path, dict)
               else load_profile(resolve_profile(profile_path)))
    want_values = values is not None and bool(profile.get("values"))
    if want_values and tables is None:
        tables = []
    items = read_paper(pdf_path, tables=tables, table_text=profile.get("table_text") or "rows",
                       pdf_reading=profile.get("pdf_reading"))
    pdf_path = Path(pdf_path)
    sentences = [x["sentence"] for x in items]
    if (profile.get("pdf_reading") or {}).get("superscripts"):
        # matching sees superscript digits as plain digits, as without the
        # option ("studies18" for a citation); values see them raised
        sentences = [x.translate(PLAIN_DIGITS) for x in sentences]
    parts = [x["part"] for x in items]
    columns = dict(pages=[x["page"] for x in items],
                   sections=[x["section"] for x in items])
    headings = [bool(x.get("is_heading")) for x in items]
    meta = dict(paper_id=pdf_path.stem, file=pdf_path.name,
                file_sha256=file_sha256(pdf_path))
    if want_values:
        values.extend(extract_values(items, tables, profile, meta))
    # the table cell each sentence comes from (hits columns table, row, col)
    cells = [{k: x.get(k, "") for k in ("table", "row", "col")} for x in items]
    meta["cells"] = cells if any(c["table"] for c in cells) else None
    # Search only the sentences whose rows would be kept (for speed; all
    # sentences are still context). The output is the same.
    cited = cited_floats(sentences, parts, profile)
    keep = None if all_parts else kept_indices(parts, columns["sections"], profile, cited)
    rows = search(sentences, profile, parts=parts, headings=headings, keep=keep,
                  **columns, **meta)
    # citations by number, in papers with a numbered reference list
    by_number, _ = citation_rows(sentences, parts, profile, existing=rows,
                                 headings=headings, keep=keep,
                                 ref_ids=[x.get("ref_id", "") for x in items],
                                 xml_cites=[x.get("cited_rids", []) for x in items],
                                 **columns, **meta)
    rows += by_number
    if all_parts:
        return items, rows
    return items, keep_parts(rows, profile, cited)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Find hits in one paper (PDF or JATS XML).")
    ap.add_argument("--version", action="version", version=f"MethodTrace {__version__}")
    ap.add_argument("profile", help="profile YAML file, or the name of a bundled profile "
                    "(e.g. thematic_synthesis)")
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
    elif not any(x["part"] == "methods" for x in items):
        # In a PDF the title page is always "unknown", so test for methods
        print("Warning: no Methods part found (check the part column with "
              "--sentences, or use --all-parts). Only hits before the first "
              "heading (part unknown) were kept.")


if __name__ == "__main__":
    main()
