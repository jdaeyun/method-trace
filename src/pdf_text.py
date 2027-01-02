"""Turn the text layer of a PDF into a list of sentences with page numbers.

The rules are simple and deterministic. They do not use OCR, so pages
without a text layer give no sentences. Section names are a guess based
on short lines that look like headings.
"""
import hashlib
import re

if __package__:
    from .about import about_pdf
    from .citations import numbered_entries
    from .pdf_captions import TABLE_NUMBER
    from .pdf_doc import PdfDoc
    from .pdf_front import (
        abstract_block, abstract_words, block_rows, mark_first_heading, mark_parts, notes_to_title_page)
    from .pdf_headings import (
        BODY_PARTS, drop_colons, heading_looks, heading_style, join_heading_blocks, join_heading_lines,
        join_wrapped_headings, outline_titles)
    from .pdf_layout import read_layout
    from .pdf_links import place_links, read_links, resolve_targets
    from .pdf_quality import report_table_errors, text_quality
    from .pdf_sections import flat_lines, legend_pages, line_rows
    from .profile_options import reading_option
    from .section_names import common_part, REFERENCE_TITLES, unspace_heading
    from .sentences import (
        _tidy, BREAK, normalise_hyphens, NUMBERED, repeated_lines, repeated_test, resolve_breaks,
        split_sentences, Vocabulary)
    from .table_grid import (
        TABLE_FAULT, cell_units, common_columns, continue_table, rows_after, table_doubts, table_level, under_last_names)
else:
    from about import about_pdf
    from citations import numbered_entries
    from pdf_captions import TABLE_NUMBER
    from pdf_doc import PdfDoc
    from pdf_front import (
        abstract_block, abstract_words, block_rows, mark_first_heading, mark_parts, notes_to_title_page)
    from pdf_headings import (
        BODY_PARTS, drop_colons, heading_looks, heading_style, join_heading_blocks, join_heading_lines,
        join_wrapped_headings, outline_titles)
    from pdf_layout import read_layout
    from pdf_links import place_links, read_links, resolve_targets
    from pdf_quality import report_table_errors, text_quality
    from pdf_sections import flat_lines, legend_pages, line_rows
    from profile_options import reading_option
    from section_names import common_part, REFERENCE_TITLES, unspace_heading
    from sentences import (
        _tidy, BREAK, normalise_hyphens, NUMBERED, repeated_lines, repeated_test, resolve_breaks,
        split_sentences, Vocabulary)
    from table_grid import (
        TABLE_FAULT, cell_units, common_columns, continue_table, rows_after, table_doubts, table_level, under_last_names)


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_sentences(path, tables=None, table_text="rows", pdf_reading=None,
                      quality=None, boxes=None):
    """Return a list of dicts: page, part, section, sentence, is_heading.
    part is the top-level part of the paper (introduction, methods, ...),
    "other" for a numbered section that is not one of these, or "unknown"
    before the first heading that sets a part. If tables is a list, the
    cells of each table found by layout are added to it (see
    table_rows). table_text: "rows" (the lines of a table, as pdfium
    gives them) or "cells" (table_grid.cell_units of the rebuilt grid:
    "row label | column heading: cell"; a table without cells keeps
    its lines). pdf_reading: the profile's PDF reading options
    (profile_options.PDF_READING), e.g. captionless_tables, reading_order (XY-cut;
    pdf_layout.xy_order) or heading_numbers
    (numbered headings chosen for the whole paper by numbered_chain
    instead of line by line). quality: if a dict, it gets the paper's
    text checks (pdf_quality.text_quality) under "text", or the error
    of that check under "error"; its DOI under "about"
    (about.about_pdf); and under "table_errors" the errors in
    finding tables or making their cells (pdf_layout.read_layout), if any.
    Without quality these give a warning. boxes: if a dict, it gets the
    size of each page under "pages" (pdf_boxes.page_size) and under "floats"
    where each table and figure stands: {its number among them ("float" of
    its rows and its table): (its box, that of its caption)}, None for one
    that was not found; and the formulas on lines of their own under
    "equations" (pdf_layout.equations), or the error in finding them under
    "equation_error"; and the letters of each page under "letters"
    (letter_marks.page_letters), or the error under "letter_error".

    The PDF is opened once (pdf_doc.PdfDoc): the layout, outline, links
    and text checks share its pages and lines."""
    with PdfDoc(path) as doc:
        errors = []
        out = _extract_sentences(doc, tables, table_text, pdf_reading, errors, boxes)
        if errors:
            report_table_errors(errors, path, quality)
        if quality is not None:
            try:
                quality["about"] = about_pdf(doc)
            except Exception:                    # noqa: BLE001
                pass            # its DOI stays empty
            try:
                quality["text"] = text_quality(doc)
            except Exception as e:               # noqa: BLE001
                quality["error"] = e
    return out


def _extract_sentences(path, tables, table_text, pdf_reading, errors, boxes=None):
    """extract_sentences for path, a file or an open pdf_doc.PdfDoc."""
    pages, floats, repeated, styles = read_pages_and_floats(path, pdf_reading, errors, boxes)
    if boxes is not None:
        boxes["floats"] = {number: (fl.get("bbox"), fl.get("caption_bbox")) for number, fl in enumerate(floats, 1)}
    outline = outline_titles(path)
    vocab = Vocabulary(pages)
    flat, flat_styles = flat_lines(pages, repeated, styles, vocab)
    styled = heading_style(flat, flat_styles, outline)
    if styled:
        flat, flat_styles = join_heading_lines(flat, flat_styles)
    flat = drop_colons(flat, flat_styles)
    styled = heading_style(flat, flat_styles, outline)
    looks = heading_looks(flat, flat_styles)
    flat, flat_styles = join_wrapped_headings(*join_heading_blocks(flat, flat_styles), looks)
    flat, flat_styles = notes_to_title_page(flat, mark_first_heading(flat, flat_styles))
    paper = dict(vocab=vocab, legends=legend_pages(flat, floats), styled=styled, looks=looks,
                 n_pages=len(pages), outline=outline,
                 heading_numbers=reading_option(pdf_reading, "heading_numbers"))
    out = mark_parts(line_rows(flat, flat_styles, **paper))
    if abstract_words(out) < ABSTRACT_LEAST:
        found = abstract_block(flat, flat_styles)
        if found:
            # read the paper without the block, then put the block before it
            start, end = found
            rows = line_rows(flat[:start] + flat[end:], flat_styles[:start] + flat_styles[end:], **paper)
            at = next((k for k, r in enumerate(rows) if r["part"] != "unknown" or r["page"] > 1), len(rows))
            rows[at:at] = block_rows(flat[start:end], vocab)
            out = mark_parts(rows)
    mark_table_text(out)
    if reading_option(pdf_reading, "link_citations"):
        add_link_citations(path, out)
    found = table_rows(floats, vocab, errors) if tables is not None or table_text == "cells" else []
    out.extend(float_rows(floats, vocab,
                          [t["cells"] for t in found] if table_text == "cells" else None))
    if tables is not None:
        tables.extend(found)
    return out


ABSTRACT_LEAST = 40         # words: with fewer, no abstract was found


def add_link_citations(path, out):
    """pdf_reading.link_citations: mark the citations that the PDF links
    to its reference list (pdf_links). A sentence with such a link gets
    link_cites (destination name, link text, offset) and link_targets
    ({name: ("number", N) or ("entry", text)}), for citations.py."""
    links, lines = read_links(path)
    if not links:
        return
    refs = [s for s in out if s["part"] == "references"]
    numbered = bool(numbered_entries([s["sentence"] for s in refs]))
    targets = resolve_targets(links, lines, numbered, {s["page"] for s in refs})
    if not targets:
        return
    place_links(out, links, targets)
    for s in out:
        if s.get("link_cites"):
            s["link_targets"] = {c[0]: targets[c[0]] for c in s["link_cites"]}


TABLE_NUMBER_LABEL = re.compile(rf"^(?:e?Table|TABLE)\s*({TABLE_NUMBER})")
CONTINUED = re.compile(r"\bcont(?:inued|inues|inuation|'?d)?\b", re.I)
SAME_TITLE = 20     # letters and digits at the start of two captions that show whether they are one title


def table_number(label):
    """The number of a table from its caption ("e1" for "eTable 1"), or None."""
    m = TABLE_NUMBER_LABEL.match(label)
    return ("e" * label.startswith("e") + m.group(1).upper()) if m else None


def other_title(caption, later):
    """Whether two captions with the same number have titles of their own, and
    none of them says that it goes on: two tables, not one."""
    if CONTINUED.search(caption) or CONTINUED.search(later):
        return False
    first, second = (re.sub(r"[\W_]+", "", TABLE_NUMBER_LABEL.sub("", text)).lower()[:SAME_TITLE]
                     for text in (caption, later))
    n = min(len(first), len(second))
    return n > 0 and first[:n] != second[:n]


def tidy_float(text, vocab):
    """The text of a caption, a cell or a figure's line as the running
    text: _tidy, and line-end hyphens resolved."""
    return normalise_hyphens(resolve_breaks(_tidy(text), vocab).replace(BREAK, "-"))


def table_rows(floats, vocab, errors=None):
    """The tables found by layout with their cells (pdf_layout,
    table_grid): dicts with table (the caption's first line), page,
    caption, cells, check (table_grid.table_doubts: why to look at the
    table by hand, or ""), level (table_grid.table_level) and float (its number among the floats, also in
    its rows of float_rows); line-end hyphens resolved as in the text. A later
    part of a table ("Table 2 (continued)") without its own header gets
    the header of the first part (table_grid.continue_table). errors: a
    list that gets (page, error) for each error here; the table is given
    as it is then, and its check names the error."""
    def tidy(text):
        return tidy_float(text, vocab)

    def attempt(page, default, make, *args):
        try:
            return make(*args), ""
        except Exception as e:                       # noqa: BLE001
            if errors is not None:
                errors.append((page, e))
            return default, type(e).__name__

    grids = {}        # first part of a table -> the places of its parts among the floats
    latest = {}       # table number -> the first part of the last table with it
    first_of = {}     # place among the floats -> that of the first part of its table
    for number, fl in enumerate(floats, 1):
        key = table_number(fl["label"]) if fl["kind"] == "table" else None
        if key:
            if key not in latest or other_title(floats[latest[key] - 1]["caption"], fl["caption"]):
                latest[key] = number
            first_of[number] = latest[key]
            grids.setdefault(latest[key], []).append(number)
    same = {}         # place among the floats -> cells, for tables in parts
    for places in grids.values():
        if len(places) > 1:
            parts = [floats[n - 1].get("cells", []) for n in places]
            same.update(zip(places, attempt(floats[places[0] - 1]["page"], parts, common_columns, parts)[0]))
    out = []
    first_parts = {}  # place among the floats -> cells, of the first parts
    so_far = {}       # the same -> the body cells of the parts read so far
    for number, fl in enumerate(floats, 1):
        if fl["kind"] != "table":
            continue
        cells = []
        for c in same.get(number, fl.get("cells", [])):
            cells.append(dict(c, text=tidy(c["text"]), header=tidy(c["header"]),
                              row_label=tidy(c["row_label"]), row_group=tidy(c.get("row_group", ""))))
        key, fault = first_of.get(number), ""
        if key in first_parts:
            cells, fault = attempt(fl["page"], cells, continue_table, first_parts[key], cells)
            cells, unnamed = attempt(fl["page"], cells, under_last_names, so_far[key], cells)
            fault = fault or unnamed
        elif key:
            first_parts[key] = cells
        if key:
            so_far[key] = rows_after(so_far.get(key, []), cells)
        doubts, unchecked = attempt(fl["page"], [], table_doubts, cells)
        if cells and fl.get("cut"):
            doubts = doubts + ["one row, but the rules of the table go on below (rows missing?)"]
        fault = fl.get("error") or fault or unchecked
        if fault and not cells:
            doubts = []                  # "no grid" says nothing more
        check = "; ".join(([TABLE_FAULT.format(fault)] if fault else []) + doubts)
        out.append(dict(table=tidy(fl["label"]), page=fl["page"],
                        caption=tidy(fl["caption"]), cells=cells, bbox=fl.get("bbox"),
                        check=check, level=table_level(cells, check), float=number))
    return out


def read_pages_and_floats(path, pdf_reading=None, errors=None, boxes=None):
    """The text of each page without its tables and figures (pdf_layout),
    the tables and figures, and the running headers and footers.
    pdf_reading: the profile's PDF reading options (see profile_options.PDF_READING).
    errors, boxes: see pdf_layout.read_layout."""
    found = {}

    def repeated_of(split, heights):
        found["set"] = repeated_lines(split, heights)
        return repeated_test(found["set"])

    def heading_text(text):
        m = NUMBERED.match(text)
        title = m.group("title").strip() if m else text  # "3 | RESULTS", "3 RESULTS"
        return bool(common_part(text) or common_part(title)
                    or REFERENCE_TITLES.match(unspace_heading(text)))

    texts, floats, styles = read_layout(path, repeated_of, heading_text,
                                        captionless=reading_option(pdf_reading, "captionless_tables"),
                                        reading_order=reading_option(pdf_reading, "reading_order"),
                                        superscripts=reading_option(pdf_reading, "superscripts"),
                                        errors=errors, boxes=boxes)
    return texts, floats, found["set"], styles


def float_rows(floats, vocab, table_cells=None):
    """Rows for the tables and figures found in the running text: the
    caption (split into sentences), then one row per line of the table
    or figure. Part tables_figures; the section is the caption's first
    line, so a figure cited from the Methods is found by its label.
    table_cells: if given, the cells of each table (from table_rows, in
    the order of the tables); a table with cells then gives its
    table_grid.cell_units instead of its lines (notes split into
    sentences)."""
    rows = []
    tables = iter(table_cells) if table_cells is not None else None
    for number, fl in enumerate(floats, 1):
        section = tidy_float(fl["label"], vocab)
        caption = tidy_float(fl["caption"], vocab)
        texts = [(s, False, {}) for _, s in split_sentences(caption)]
        cells = next(tables) if tables is not None and fl["kind"] == "table" else None
        table = section if fl["kind"] == "table" else ""
        # rows from a table with cells are marked in_table (values.py reads
        # the cells); notes and captions stay text. The table, row and
        # column go to the hits (a table's lines: the table only)
        if cells:
            for u in cell_units(cells):
                where = {"table": table, "row": u["row"], "col": u["col"] or ""}
                texts += ([(s, False, where) for _, s in split_sentences(u["text"])]
                          if u["role"] == "note" else [(u["text"], True, where)])
        else:
            in_table = fl["kind"] == "table" and bool(fl.get("cells"))
            texts += [(tidy_float(t, vocab), in_table,
                       {"table": table})
                      for t in fl["lines"]]
        rows += [{"page": fl["page"], "part": "tables_figures", "section": section,
                  "sentence": t, "is_heading": False, "in_table": flag, "float": number, **where}
                 for t, flag, where in texts if t.strip()]
    return rows


# Table text in the running text (PDF only). pdfium reads a table that
# sits in a column of text as lines of the body, so table rows end up
# in the Methods. Two simple signs, kept narrow: a sentence that starts
# like a table row (two or more numbers or empty cells "-" and a short
# capital abbreviation among its first six words, and no word starting
# with a small letter among the first four), or a "Table N
# continued" line followed by column headings. A dash right after the
# first word is a separator ("CASP - 2 reviewers", "2.1 - DATA
# SYNTHESIS"), not an empty cell; a numbered heading is not a row.
TABLE_NUMBER = re.compile(r"^(<|>|\u2264|\u2265)?\d+([.,]\d+)?([\u2013-]\d+)?%?$")
TABLE_YEAR = re.compile(r"^(19|20)\d\d$")
TABLE_ABBR = re.compile(r"^[A-Z]{2,5}$")
TABLE_EMPTY = {"-", "\u2013", "\u2014"}
TABLE_NOT_ABBR = {"AND", "OR", "NOT", "FOR", "OF", "THE", "IN"}
TABLE_CONTINUED = re.compile(r"\bTable\s+[A-Z]?\d+\s*\(?continued\b\)?|"
                             r"\(continued\)\s*Table\s+[A-Z]?\d+\b", re.I)
TABLE_TEXT_SECTION = "Table text (PDF)"


def table_row_like(sentence):
    words = [w.strip(",;()") for w in sentence.split()[:6]]
    if any(w[:1].islower() for w in words[:4]):
        return False
    numbers = sum((bool(TABLE_NUMBER.match(w)) and not TABLE_YEAR.match(w))
                  or (w in TABLE_EMPTY and i != 1) for i, w in enumerate(words))
    return numbers >= 2 and any(TABLE_ABBR.match(w) and w not in TABLE_NOT_ABBR
                                for w in words)


def table_continued_like(sentence):
    m = TABLE_CONTINUED.search(sentence)
    if not m:
        return False
    after = sentence[m.end():].split()[:6]
    return not after or sum(w[:1].isupper() for w in after) >= 4


def mark_table_text(rows):
    """Move sentences that look like table text out of the body parts
    (and out of "unknown") into tables_figures. A short row can be read
    as a heading; it is moved too, and the sentences after it get back
    the section before it (so a stage or use is still read from the
    real heading)."""
    section = None  # the section before a heading that was a table row
    wrong = None  # that heading
    before, prev = "", None  # the section of the last row that is not table text
    for r in rows:
        if prev is not None and prev["section"] != TABLE_TEXT_SECTION:
            before = prev["section"]
        prev = r
        if wrong is not None and r["section"] == wrong:
            r["section"] = section
        elif r["is_heading"]:
            wrong = None
        if r["part"] not in BODY_PARTS | {"unknown", "other"}:
            continue
        text = r["sentence"]
        if r["is_heading"] and NUMBERED.match(text):
            continue
        if table_row_like(text) or table_continued_like(text):
            if r["is_heading"]:
                if wrong is None:
                    section = before
                wrong = r["section"]
            r["part"] = "tables_figures"
            r["section"] = TABLE_TEXT_SECTION
            r["is_heading"] = False
