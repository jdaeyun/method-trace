"""Read the pages of a PDF without their tables and figures (read_layout):
the tables and figures of each page (pdf_tables), tables that go on over
several pages, notes in the margins, and the order of the running text
(xy_order).

Running headers and footers are never taken into a table or figure (the
caller removes them). The size of the running text is the largest size
that has at least 15% of the characters in long lines (tables,
references and footnotes are smaller).
"""
import re

if __package__:
    from .letter_marks import page_letters
    from .pdf_boxes import on_page, page_size
    from .pdf_captions import legend_open, legend_rest, TABLE_NUMBER
    from .pdf_doc import opened
    from .pdf_equations import find_equations
    from .pdf_lines import (
        beside, body_font, body_size, char_origin, drop_line_numbers, is_prose, join_lines, line_room,
        line_style, PROSE_LENGTH, PROSE_SIZE, raised_number, SIDEWAYS, space_above, superscript_text, upright)
    from .pdf_tables import captions_below, find_floats, GOES_ON, is_grid
    from .sentences import running_by_place
else:
    from letter_marks import page_letters
    from pdf_boxes import on_page, page_size
    from pdf_captions import legend_open, legend_rest, TABLE_NUMBER
    from pdf_doc import opened
    from pdf_equations import find_equations
    from pdf_lines import (
        beside, body_font, body_size, char_origin, drop_line_numbers, is_prose, join_lines, line_room,
        line_style, PROSE_LENGTH, PROSE_SIZE, raised_number, SIDEWAYS, space_above, superscript_text, upright)
    from pdf_tables import captions_below, find_floats, GOES_ON, is_grid
    from sentences import running_by_place


# "Table 2", "TABLE A1" at the start of a table's label (for continuations)
CONTINUED_FROM = re.compile(rf"^((?:e?Table|TABLE)\s*(?:{TABLE_NUMBER}))")
RULED_CONTINUED = "(continued)"

# Reading order by recursive XY-cut (pdf_reading.reading_order): a gap
# between columns must be at least XY_COLUMN_GAP x the text size wide to
# be cut; a gap between rows of lines at least XY_ROW_GAP x the size. A
# line across XY_WIDE of its region's width is a wide line.
XY_COLUMN_GAP = 0.5
XY_ROW_GAP = 0.2
XY_WIDE = 0.6
XY_MARGIN = 0.5
XY_TOP_GAP = 1.5        # ... by less than this it may be the heading of the right column
XY_MARGIN_LINES = 3

# A small line above or below the running text of its page that names a
# licence, copyright, DOI, link or dates is a page note, not text
MARGIN_NOTE = re.compile(
    r"\u00a9|\bcopyright\b|\bcreative\s+commons\b|\blicen[cs]\w*|\bdoi\b|https?://|www\.|"
    r"\b(received|accepted|published|revised)\b\s*:?\s*\d|\bcorrespond\w*|\be-?mail\b|\bpage\s+\d+",
    re.IGNORECASE)

# ... unless it is a statement set in small type below the text ("Data are
# available at https://osf.io/...", "from the corresponding author upon
# request"): only a link, DOI, e-mail or "corresponding" in it is not
# enough to drop it (review 10, December 2026)
SURE_NOTE = re.compile(
    r"\u00a9|\bcopyright\b|\bcreative\s+commons\b|\blicen[cs]es?\b|"
    r"\b(received|accepted|published|revised)\b\s*:?\s*\d", re.IGNORECASE)
STRONG_NOTE = re.compile(SURE_NOTE.pattern + r"|\blicen[cs]\w*|\bpage\s+\d+", re.IGNORECASE)
STATEMENT_WORDS = re.compile(
    r"\b(available|availability|request|deposited|repository|archived|code|scripts?|data(set)?s?|"
    r"fund(ed|ing)|supported|grants?|registered|registration)\b", re.IGNORECASE)


def is_page_note(text):
    """Whether a small line outside the running text is a page note
    (MARGIN_NOTE): a licence, copyright or dates always; a link, DOI
    or e-mail only in a line without STATEMENT_WORDS."""
    if not MARGIN_NOTE.search(text) or REFERENCE_LIKE.search(text):
        return False
    return bool(STRONG_NOTE.search(text)) or not STATEMENT_WORDS.search(text)


# ... but not an entry of a reference list ("12. Smith J, et al. ... 2019;")
REFERENCE_LIKE = re.compile(r"^\s*(\[\d{1,3}\]|\d{1,3}[.)]?\s)|\bet\s+al\b|\b(19|20)\d{2}\s*[;:(]")
ARTIFACT_LINE = 0.9    # a line is page furniture when this share of its letters is marked
ARTIFACT_DOC = 0.25    # marks not used in a PDF with more of its letters marked


def artifact_share(all_lines):
    """The share of a PDF's letters marked /Artifact."""
    if not any(ln.artifact for lines in all_lines for ln in lines):
        return 0.0
    marked = total = 0
    for lines in all_lines:
        for ln in lines:
            n = sum(1 for c in ln.chars if c[0].strip())
            total += n
            marked += ln.artifact * n
    return marked / total if total else 0.0


def drop_artifacts(lines, body):
    """lines without those marked /Artifact (ARTIFACT_LINE) that lie wholly
    outside the running text of the page (above, below, left or right of
    its lines of running-text size and PROSE_LENGTH characters): running
    heads, footers, side banners. A marked line inside the running text
    is kept (some PDFs mark statements in the back matter so)."""
    prose = [ln for ln in lines if ln.size >= PROSE_SIZE * body and len(ln.text) >= PROSE_LENGTH
             and ln.artifact < ARTIFACT_LINE]
    if len(prose) < 3:
        return lines
    top, bottom = max(ln.top for ln in prose), min(ln.bottom for ln in prose)
    left, right = min(ln.left for ln in prose), max(ln.right for ln in prose)
    return [ln for ln in lines
            if not (ln.artifact >= ARTIFACT_LINE
                    and (ln.bottom >= top or ln.top <= bottom or ln.right <= left or ln.left >= right))]


def drop_margin_notes(lines, body, sure=False):
    """lines without the page notes: lines smaller than the running text,
    wholly above or below the running text of the page (its lines of
    running-text size and PROSE_LENGTH characters), that are page notes
    (is_page_note). sure: only those that can hardly be anything else
    (SURE_NOTE)."""
    prose = [ln for ln in lines if ln.size >= PROSE_SIZE * body and len(ln.text) >= PROSE_LENGTH]
    if len(prose) < 3:
        return lines
    top = max(ln.top for ln in prose)
    bottom = min(ln.bottom for ln in prose)
    return [ln for ln in lines
            if not (ln.size < PROSE_SIZE * body and (ln.bottom >= top or ln.top <= bottom)
                    and is_page_note(ln.text) and (not sure or SURE_NOTE.search(ln.text)))]


def starts_column(order, n, size):
    """Whether the n highest lines of a page (order: from the top) are the
    start of its right column, not a running head over it: they start where
    the next line in their half of the page does."""
    middle = (min(ln.left for ln in order) + max(ln.right for ln in order)) / 2
    column = next((ln.left for ln in order[n:] if ln.left > middle), None)
    return column is not None and all(ln.left > middle and abs(ln.left - column) < 0.3 * size for ln in order[:n])


def xy_order(lines):
    """The lines of a page in reading order by recursive XY-cut. A region
    is cut down at its widest gap between columns that no line crosses
    (left part first); a region without one is cut across (top part
    first) at its widest gap between rows of lines that has a wide line
    right above or below it (a title over two columns), or else at its
    widest gap. Each part is cut again; a region without a gap keeps
    pdfium's order. Turned lines (angle not 0) keep their order and go
    last. The top and bottom bands of at most XY_MARGIN_LINES lines set
    apart by a gap of XY_MARGIN x the size (headers, footers, page
    numbers; not the first lines of a right column that starts a little
    higher than the left one: starts_column) are not cut: the top band goes first and the bottom band
    last, each in pdfium's order."""
    flat = [ln for ln in lines if not ln.angle]
    turned = [ln for ln in lines if ln.angle]
    sizes = sorted(ln.size for ln in flat if ln.size)
    size = sizes[len(sizes) // 2] if sizes else 10.0
    bands = {1: set(), -1: set()}
    for sign in (1, -1):  # the top band, then the bottom band
        order = sorted(range(len(flat)), key=lambda k: -sign * (flat[k].top if sign > 0 else flat[k].bottom))
        edge = None
        for n, k in enumerate(order[:XY_MARGIN_LINES + 1]):
            ln = flat[k]
            gap = 0 if edge is None else edge - ln.top if sign > 0 else ln.bottom - edge
            if gap >= XY_MARGIN * size:
                if sign > 0 and gap < XY_TOP_GAP * size and starts_column([flat[j] for j in order], n, size):
                    break
                bands[sign].update(order[:n])
                break
            near = ln.bottom if sign > 0 else ln.top
            edge = near if edge is None else (min(edge, near) if sign > 0 else max(edge, near))
    # by where they are on the page, not by where pdfium put them (a
    # footer stored first stays at the end)
    margin = bands[1] | bands[-1]
    head = [ln for k, ln in enumerate(flat) if k in bands[1]]
    foot = [ln for k, ln in enumerate(flat) if k in bands[-1] and k not in bands[1]]
    flat = [ln for k, ln in enumerate(flat) if k not in margin]

    def gaps(spans, least):
        """(width, middle) of each gap of at least least between the
        merged spans."""
        out, end = [], None
        for lo, hi in sorted(spans):
            if end is not None and lo - end >= least:
                out.append((lo - end, (lo + end) / 2))
            end = hi if end is None else max(end, hi)
        return out

    def cut(items):
        if len(items) < 2:
            return items
        down = gaps([(ln.left, ln.right) for ln in items], XY_COLUMN_GAP * size)
        if down:
            at = max(down)[1]
            first = [ln for ln in items if ln.right <= at]
            rest = [ln for ln in items if ln.right > at]
            if first and rest:      # (a cut that leaves a part empty would never end)
                return cut(first) + cut(rest)
        across = gaps([(-ln.top, -ln.bottom) for ln in items], XY_ROW_GAP * size)
        if not across:
            return items
        width = max(ln.right for ln in items) - min(ln.left for ln in items)

        def by_wide(gap):
            above = min((ln for ln in items if -ln.bottom <= gap[1]), key=lambda ln: ln.bottom)
            below = max((ln for ln in items if -ln.top >= gap[1]), key=lambda ln: ln.top)
            wide = any(ln.right - ln.left >= XY_WIDE * width for ln in (above, below))
            return (wide, gap[0])

        at = max(across, key=by_wide)[1]
        first = [ln for ln in items if -ln.bottom <= at]
        rest = [ln for ln in items if -ln.bottom > at]
        return cut(first) + cut(rest) if first and rest else items

    return head + cut(flat) + foot + turned


RIGHT_FIRST = 0.9       # share of the text pairs of two columns in which the right one comes first
COLUMN_LINES = 8        # so many lines in each column
OVER_MIDDLE = 3.0       # points: a line of one column reaches at most this far over the middle
ACROSS = 0.1            # ... and at most this share of the page's lines across both
HIGHER_UP = 2.0         # points: a line stands wholly above another one by more than this


def page_columns(lines):
    """(level lines, [(whether in the left column, line), ...]) of the lines
    of a page that do not reach over its middle."""
    flat = [ln for ln in lines if not ln.angle]
    if not flat:
        return [], []
    middle = (min(ln.left for ln in flat) + max(ln.right for ln in flat)) / 2
    return flat, [(ln.right <= middle + OVER_MIDDLE, ln) for ln in flat
                  if ln.right <= middle + OVER_MIDDLE or ln.left >= middle - OVER_MIDDLE]


def right_first(lines):
    """Whether the file has the right column of the page before the left one
    (some tagged PDFs do on single pages): of each line of the left column
    with each one of the right column, weighted by their letters,
    RIGHT_FIRST are the wrong way round. Only on a page that has two columns
    and little else: a title page or one with formulas has its own order."""
    flat, sides = page_columns(lines)
    if not flat:
        return False
    sides = [(at_left, len(ln.text)) for at_left, ln in sides]
    of_left = [n for at_left, n in sides if at_left]
    of_right = [n for at_left, n in sides if not at_left]
    if min(len(of_left), len(of_right)) < COLUMN_LINES or len(flat) - len(sides) > ACROSS * len(flat):
        return False
    right_so_far = turned = 0
    for at_left, n in sides:
        if at_left:
            turned += right_so_far * n
        else:
            right_so_far += n
    return turned >= RIGHT_FIRST * sum(of_left) * sum(of_right)


STORED_LATE = 3         # so many lines over both columns make a block of their own
OVER_LINES = 4          # ... over so many lines in each column


def late_block_first(lines):
    """The lines of a page with a block over both columns put before the
    text of the columns under it, where the file has it after them (many
    first pages store the abstract after the text). The block is a run of
    lines that all stand above those before it in the file, STORED_LATE of
    them over the middle of the page; the lines under it are in both
    columns, and fewer than STORED_LATE over the middle. Once on a page,
    and not when more of the columns comes even before them (the block
    then does not stand over all of their text). If the file has the right
    column first, these two are put in order too (right_first)."""
    sides = dict((id(ln), at_left) for at_left, ln in page_columns(lines)[1])

    def count(part):
        """(lines of the left column, of the right one, over the middle)"""
        found = [sides.get(id(ln)) for ln in part]
        return found.count(True), found.count(False), found.count(None)
    for start in range(1, len(lines)):
        if lines[start].angle or lines[start].bottom <= lines[start - 1].top + HIGHER_UP:
            continue

        def under(ln, start=start):
            return not ln.angle and ln.top <= lines[start].bottom + HIGHER_UP
        first = start
        while first and under(lines[first - 1]):
            first -= 1
        below = lines[first:start]
        left, right, over = count(below)
        if min(left, right) < OVER_LINES or over >= STORED_LATE:
            continue
        top, end = max(ln.top for ln in below), start
        while end < len(lines) and not lines[end].angle and lines[end].bottom >= top - HIGHER_UP:
            end += 1
        if count(lines[start:end])[2] < STORED_LATE or sum(count(ln for ln in lines[:first] if under(ln))[:2]) >= OVER_LINES:
            continue
        return lines[:first] + lines[start:end] + (xy_order(below) if right_first(below) else below) + lines[end:]
    return lines


def text_after(fl, kept, body, is_heading_text):
    """Whether running text or a heading ("References") comes after the
    table fl on its page: below it, or in a column to its right. kept:
    the page's lines that are not in a table or figure."""
    return any((is_prose(ln, body) or is_heading_text(ln.text)) and (ln.top <= fl["low"] + ln.size or ln.left >= fl["reach"])
               for ln in kept)


def turned_page(lines):
    """Whether most lines of a page run up or down it."""
    return 2 * sum(ln.angle in SIDEWAYS for ln in lines) > len(lines)


NO_CAPTION = "Table (no caption, page {})"


def caption_of(found, taken, lines, repeated):
    """The table of a page whose caption belongs to a table that the page
    before ends with: its caption stands under its last rows (own_side),
    or no table was found for it, and nothing stands over it on the page.
    found, taken: from find_floats."""
    if not found:
        return None
    fl = max(found, key=lambda f: f["top"])
    if fl["kind"] != "table" or not fl["label"] or not (fl.get("own_side") or not is_grid(fl["cells"])):
        return None
    over = [ln for k, ln in enumerate(lines) if k not in taken and ln.bottom > fl["top"] and not repeated(ln.text)]
    return None if over else fl


def name_parts(floats):
    """Give a table without a caption that ends with "(Table 1 continues on
    next page)" the label and caption of that table, which follow on a later page."""
    for k, fl in enumerate(floats):
        ends = [m for m in map(GOES_ON.fullmatch, map(str.strip, fl["lines"][-3:])) if m]
        if ends and fl["label"] == NO_CAPTION.format(fl["page"]):
            name = "".join(ends[-1].group(1).lower().split())
            for later in floats[k + 1:]:
                m = CONTINUED_FROM.match(later["label"])
                if later["kind"] == "table" and m and "".join(m.group(1).lower().split()) == name:
                    fl["label"], fl["caption"] = later["label"], later["caption"]
                    break


def page_legend(legend, text, lines, taken, found, body, repeated):
    """(figure, last line) of a legend that may go on on the next page, or
    None (legend_open). legend: the same of the page before; the lines that
    go on with it (legend_rest) join its caption and are added to taken.
    text: the last line of the running text of the pages before."""
    up = [upright(ln) for ln in lines]
    if legend:
        fl, last = legend
        rest = legend_rest(fl["caption"], last, text, up, body, repeated)
        if rest and taken.isdisjoint(rest):
            fl["caption"] = join_lines([fl["caption"]] + [lines[k].text for k in rest])
            taken.update(rest)
            if all(k in rest or repeated(ln.text) for k, ln in enumerate(lines)):
                return fl, up[rest[-1]]
    fl = next((fl for fl in found if fl["kind"] == "figure" and legend_open(lines, fl, repeated)), None)
    return (fl, up[fl["end"] - 1]) if fl else None


def read_layout(path, repeated_of, is_heading_text, captionless=False, reading_order=False,
                superscripts=False, errors=None, boxes=None):
    """Pages of a PDF without their tables and figures.

    repeated_of(pages_lines, heights) gives a function text -> True for running
    headers and footers, from the raw lines of all pages and their bottoms.
    Returns (texts, floats, styles): the text of each page (lines joined
    with newlines, tables and figures left out), the floats with their
    page number (from 1), and for each page the style of each of its
    lines (line_style). captionless: also find tables without a caption
    on their page (ruled_tables); without it, only a ruled table at the
    top of a page after a page whose last float is a table "Table N" is
    found. Such a table at the top of a page, after
    a page whose last float is a table, is labelled "Table N (continued)"
    (so it gets the first part's header); one whose first line starts
    with "Table N" takes that line as its label; otherwise "Table (no
    caption, page P)". reading_order: put the running text of each page
    in order by XY-cut (xy_order) instead of pdfium's order.
    superscripts: raised digits of the running text become superscript
    digits (superscript_text). path: a file or an open pdf_doc.PdfDoc.
    errors: a list that gets (page number, error) for each error in finding
    the tables of a page or making their cells. The paper is read all the
    same: a page whose tables cannot be looked for keeps their text in the
    running text. boxes: a dict that gets the size of each page (page_size)
    under "pages" and the formulas (equations) under "equations", or the error
    in finding them under "equation_error"; the letters of the running text of
    each page (letter_marks.page_letters) under "letters", or the error in
    reading how they stand under "letter_error"; the floats then have the place of
    each (pdf_tables.FloatFinder.find_boxes) under bbox and caption_bbox."""
    with opened(path) as doc:
        pages = [doc.page(n) for n in range(len(doc))]
        all_lines = drop_line_numbers(doc, [doc.lines(n) for n in range(len(doc))])
        body = body_size(all_lines)
        # the headings of a table over many pages turned sideways are no running header
        repeated = repeated_of([["" if turned and ln.angle in SIDEWAYS else ln.text for ln in lines]
                                for lines, turned in zip(all_lines, map(turned_page, all_lines))],
                               [[ln.bottom for ln in lines] for lines in all_lines])
        at_edge = running_by_place([[(ln.text, ln.top, ln.bottom) if not ln.angle else None for ln in lines]
                                    for lines in all_lines])
        font = body_font(all_lines, body) if body else None
        use_artifacts = 0 < artifact_share(all_lines) <= ARTIFACT_DOC
        texts, floats, styles = [], [], []
        begun = []      # the parts of a table without a caption that the page before ends with
        last = None     # the last table or figure of the page before
        legend = None   # (figure, last line) of a legend that may go on on the next page
        if boxes is not None:
            boxes["pages"] = [page_size(n, page) for n, page in enumerate(pages, 1)]
        running = []    # the lines of running text of each page, for the formulas
        text_end = ""   # the last line of the running text so far
        kept = []       # the lines of the page before that are running text
        below_table = bool(body and captions_below(all_lines, body, repeated, is_heading_text))
        for n, (page, lines) in enumerate(zip(pages, all_lines), 1):
            # the last float of the page before is a table "Table N": a
            # ruled table at the top of this page may continue it (not
            # when its caption stands under it: that is where it ends)
            continuation = (last is not None and last["kind"] == "table" and not last.get("own_side")
                            and bool(CONTINUED_FROM.match(last["label"] or "")))
            to_page_end = continuation and not text_after(last, kept, body, is_heading_text)
            taken, found, faults = set(), [], []
            try:
                if body:
                    taken, found = find_floats(page, lines, body, repeated, is_heading_text, captionless,
                                               n, doc.chars(n - 1), doc.tagged, continuation, to_page_end,
                                               below_table, faults, boxes is not None)
            except Exception as e:                       # noqa: BLE001
                faults = [e]
            if errors is not None:
                errors += [(n, e) for e in faults]
            legend = page_legend(legend, text_end, lines, taken, found, body, repeated) if body else None
            kept = [ln for k, ln in enumerate(lines) if k not in taken]
            if body and use_artifacts:
                kept = drop_artifacts(kept, body)
            kept = drop_margin_notes(kept, body) if body else kept
            if at_edge[n - 1]:
                headers = {id(lines[k]) for k in at_edge[n - 1]}
                kept = [ln for ln in kept if id(ln) not in headers]
                # a header as large as the text hid the notes inside it
                kept = drop_margin_notes(kept, body, sure=True) if body else kept
            kept = xy_order(kept) if reading_order or right_first(kept) else late_block_first(kept)
            running.append(kept)
            if boxes is not None and "letter_error" not in boxes:
                try:
                    boxes.setdefault("letters", []).append(page_letters(doc.textpage(n - 1), kept))
                except Exception as e:                   # noqa: BLE001
                    boxes["letter_error"] = e
            text_end = next((ln.text for ln in reversed(kept) if not repeated(ln.text)), text_end)
            texts.append("\n".join(superscript_text(ln) if superscripts else ln.text for ln in kept))
            page_styles = [dict(line_style(ln, body, font), run_in=ln.run_in_head,
                                rest=ln.run_in_rest, sideways=ln.angle in SIDEWAYS,
                                size=ln.size, body=body)
                           for ln in kept]
            for st, (room, lead, firm) in zip(page_styles, line_room(kept)):
                st["room"], st["lead"], st["firm"] = room, lead, firm
            for before, ln, st in zip(kept, kept[1:], page_styles[1:]):
                st["beside"], st["above"] = beside(before, ln), space_above(before, ln)
                if raised_number(before, ln):
                    st["beside"], st["raised_number"] = 0, True
            styles.append(page_styles)
            named = caption_of(found, taken, lines, repeated) if begun else None
            if named:   # the caption stands under the last part
                for fl in begun:
                    fl["label"], fl["caption"] = named["label"], named["caption"]
            tops = [fl for fl in found if fl.get("page_top")]
            for fl in found:
                fl["page"] = n
                own = (CONTINUED_FROM.match(fl["lines"][0]) if fl["label"] is None
                       and fl["lines"] else None)
                if own:
                    # its first line is a caption the caption rules missed
                    fl.pop("page_top", None)
                    fl["label"] = fl["lines"][0]
                elif fl["label"] is None:
                    m = CONTINUED_FROM.match(last["label"]) if continuation else None
                    # the first of the page; above the caption of a figure it may be the figure
                    if (fl.pop("page_top") and m and fl is max(found, key=lambda o: o["top"])
                            and all(o["kind"] == "table" for o in found)):
                        fl["label"] = f"{m.group(1)} {RULED_CONTINUED}"
                    else:
                        fl.pop("page_top", None)
                        fl["label"] = NO_CAPTION.format(n)
                floats.append(fl)
            foot = found[-1] if found else None
            if (foot and foot["label"] == NO_CAPTION.format(n)
                    and not text_after(foot, kept, body, is_heading_text)):
                begun = (begun if any(fl is foot for fl in tops) else []) + [foot]
            else:
                begun = []
            # the last of the page; one that continues a table stands at the top
            last = next((fl for fl in found[::-1] if not (fl["label"] or "").endswith(RULED_CONTINUED)),
                        found[-1] if found else None)
        name_parts(floats)
        if boxes is not None:
            try:
                boxes["equations"] = equations(doc, pages, running, body, repeated)
            except Exception as e:                       # noqa: BLE001
                boxes["equation_error"] = e
        return texts, floats, styles


def equations(doc, pages, running, body, repeated):
    """The formulas in the lines of running text of each page
    (pdf_equations.find_equations), with bbox, their place on the page as it is
    shown."""
    def baseline(n, char):
        return char_origin(doc.textpage(n), char[5]) if char[5] >= 0 else char[2]
    return [dict(e, bbox=on_page(pages[e["page"] - 1], e["box"]))
            for e in find_equations(running, body, baseline, repeated)]
