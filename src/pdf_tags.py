"""Tables from the structure tree of a tagged PDF (Table > TR > TH / TD):
their cells, and when they are better than the grid rebuilt from
positions (table_grid).
"""
import ctypes
import re
from collections import Counter
from itertools import takewhile
from statistics import median

if __package__:
    from .pdf_lines import join_lines, turn_box
    from .table_grid import tagged_header
else:
    from pdf_lines import join_lines, turn_box
    from table_grid import tagged_header


# The start of a note under a table: "Note.", "Abbreviations:", "Values are
# mean", "* P < 0.05 against", "CI, confidence interval;", "BMI: body mass index"
NOTE_START = re.compile(
    r"(?:notes?\s*[.:\u2014-]|abbreviations?\b|sources?\s*:|level of significance|significance (?:codes?|levels?)\b"
    r"|statistical(?:ly)? significan\w+|adjusted for\b|models?\s(?:\S\s)?(?:was|were|is|are)?\s?adjusted\b"
    r"|(?:values?|data|results|numbers)\s+(?:in\s\w+\s)?(?:are|is|were|was|represent|presented|expressed|shown)\b"
    r"|p[\s-]*values?\s+(?:are|is|were|was|from|calculated|obtained)\b"
    r"|[*\u2020\u2021\u00a7\u00b6#]+\s*[^\W\d_].{12,}"
    r"|(?-i:(?=[\w-]*[A-Z][\w-]*[A-Z])[A-Za-z][\w%/&+-]{1,9})\s*(?:[,:=]|indicates?\b|denotes?\b)\s*[a-z][\w' -]{5,})", re.I)
# ... or by its mark: a sign (also one the font does not name) or a small letter
# before a sentence ("a Data are ...", "a, b These ...", "*1 Asked ...")
MARKED_NOTE = re.compile(
    "(?:[*\u2020\u2021\u00a7\u00b6#\ufffd]+\\s?\\d?\\s?|[a-h](?:,?\\s[a-h])*\\s)(?=[A-Z][a-z])")


def starts_note(text):
    """True if a line of a table starts as a note under it does."""
    return bool(NOTE_START.match(text) or MARKED_NOTE.match(text))


# Tables from the structure tree of a tagged PDF (Table > TR > TH / TD):
# used for a captioned table when the tagged table holds TAG_COVER of its
# letters, else the grid is rebuilt from positions (table_grid)
TAG_COVER = 0.8
TAGGED_TEXT = 0.98    # tags with less of the letters of the grid from positions leave cells out ...
LEFT_OUT_CELLS = 2    # ... when the text of so many of its cells is in none of theirs
TAG_OUT = 0.2    # a last line with less of its letters in the tagged table is a note


def _wide(fn, *args):
    """A UTF-16 string from a pdfium getter that takes (..., buffer, length)."""
    n = fn(*args, None, 0)
    if n <= 2:
        return ""
    buf = ctypes.create_string_buffer(n)
    fn(*args, ctypes.cast(buf, ctypes.c_void_p), n)
    return buf.raw[:n - 2].decode("utf-16-le", "replace")


# Spans of more rows or columns are cut to this, as in HTML and for XML
MAX_SPAN = 1000


def _span_attr(el, name):
    """The ColSpan / RowSpan of a structure element (1 if not given or not
    readable with this pdfium), at most MAX_SPAN."""
    import pypdfium2.raw as raw
    if not hasattr(raw, "FPDF_StructElement_Attr_GetValue"):
        return 1
    for i in range(raw.FPDF_StructElement_GetAttributeCount(el)):
        attr = raw.FPDF_StructElement_GetAttributeAtIndex(el, i)
        if not attr:
            continue
        value = raw.FPDF_StructElement_Attr_GetValue(attr, name.encode())
        if value:
            out = ctypes.c_float()
            if raw.FPDF_StructElement_Attr_GetNumberValue(value, ctypes.byref(out)):
                # an endless span (or not a number) is not a span
                return int(min(MAX_SPAN, max(1, out.value))) if out.value == out.value else 1
    return 1


def _mcids(el, out):
    import pypdfium2.raw as raw
    k = raw.FPDF_StructElement_GetMarkedContentID(el)
    if k >= 0:
        out.add(k)
    for i in range(raw.FPDF_StructElement_CountChildren(el)):
        child = raw.FPDF_StructElement_GetChildAtIndex(el, i)
        if child:
            _mcids(child, out)
        else:
            m = raw.FPDF_StructElement_GetChildMarkedContentID(el, i)
            if m >= 0:
                out.add(m)
    return out


def tagged_tables(page):
    """The tables of a page's structure tree: for each, a list of cells
    (row, col, col_span, row_span, header, marked-content ids), rows and
    columns from 1 (row spans shift the cells of the rows below)."""
    import pypdfium2.raw as raw
    tree = raw.FPDF_StructTree_GetForPage(page.raw)
    if not tree:
        return []
    tables = []

    def rows_of(el, in_head, out):
        kind = _wide(raw.FPDF_StructElement_GetType, el)
        if kind == "TR":
            out.append((el, in_head))
            return
        for i in range(raw.FPDF_StructElement_CountChildren(el)):
            child = raw.FPDF_StructElement_GetChildAtIndex(el, i)
            if child and _wide(raw.FPDF_StructElement_GetType, child) != "Table":
                rows_of(child, in_head or kind == "THead", out)

    def walk(el):
        kind = _wide(raw.FPDF_StructElement_GetType, el)
        if kind == "Table":
            rows = []
            for i in range(raw.FPDF_StructElement_CountChildren(el)):
                child = raw.FPDF_StructElement_GetChildAtIndex(el, i)
                if child:
                    rows_of(child, False, rows)
            cells, taken = [], set()
            for r, (tr, in_head) in enumerate(rows, 1):
                col = 1
                for i in range(raw.FPDF_StructElement_CountChildren(tr)):
                    td = raw.FPDF_StructElement_GetChildAtIndex(tr, i)
                    if not td:
                        continue
                    ck = _wide(raw.FPDF_StructElement_GetType, td)
                    if ck not in ("TD", "TH"):
                        continue
                    while (r, col) in taken:
                        col += 1
                    cs, rs = _span_attr(td, "ColSpan"), min(_span_attr(td, "RowSpan"), len(rows) - r + 1)
                    for dr in range(rs):
                        for dc in range(cs):
                            taken.add((r + dr, col + dc))
                    cells.append(dict(row=r, col=col, col_span=cs, row_span=rs, th=ck == "TH",
                                      head=in_head, mcids=_mcids(td, set())))
                    col += cs
            if cells:
                tables.append(cells)
            return
        for i in range(raw.FPDF_StructElement_CountChildren(el)):
            child = raw.FPDF_StructElement_GetChildAtIndex(el, i)
            if child:
                walk(child)

    for i in range(raw.FPDF_StructTree_CountChildren(tree)):
        el = raw.FPDF_StructTree_GetChildAtIndex(tree, i)
        if el:
            walk(el)
    raw.FPDF_StructTree_Close(tree)
    return tables


TAGGED_PAGE_SHARE = 0.6   # a tagged table with more of the page's letters is not trusted


def tagged_ids(tables, mcid_of, lines):
    """(mcid of each character index, [set of marked-content ids of each
    tagged table of the page]), leaving out a table that holds more than
    TAGGED_PAGE_SHARE of the page's letters (a broken tree that tags the
    running text as a table)."""
    if not tables:
        return [], []
    letters = [mcid_of[c[5]] for ln in lines for c in ln.chars
               if c[0].strip() and 0 <= c[5] < len(mcid_of)]
    out = []
    for cells in tables:
        ids = set().union(*(c["mcids"] for c in cells))
        if letters and sum(m in ids for m in letters) <= TAGGED_PAGE_SHARE * len(letters):
            out.append(ids)
    return mcid_of, out


def same_tagged_table(taken, line, tag_ids):
    """Whether line is in the tagged table that holds most of the table
    lines taken so far (TAG_COVER of the letters of each): it is a cell,
    though it looks like running text."""
    if not tag_ids or not tag_ids[1] or not taken:
        return False
    mcid_of, tables = tag_ids

    def share(lines, ids):
        ms = [mcid_of[c[5]] for ln in lines for c in ln.chars
              if c[0].strip() and 0 <= c[5] < len(mcid_of)]
        return sum(m in ids for m in ms) / len(ms) if ms else 0.0

    best = max(tables, key=lambda ids: share(taken, ids))
    return share(taken, best) >= TAG_COVER and share([line], best) >= TAG_COVER


def cells_from_tags(lines, tables, mcid_of, grid=None, later=False):
    """Cells of a table from a tagged table (tagged_tables) that holds
    TAG_COVER of the letters of its lines, or None. Each cell's text: its
    characters in the order of the lines, lines joined with a space. A
    row is a header row when it is in THead, or (no THead) when it is
    the first row and all its cells are TH. grid: the cells rebuilt from
    positions. They are the better ones (None is returned) when the tags
    put two cells of a row in the first column, leave out cells
    (_leaves_out) or leave out the headings (untagged_head). When the table
    may be a later part of one (later), whose repeated headings are often
    not tagged, only the headings come from the grid, if it has as many
    columns (_with_head_of). They also show which headings stand over
    several columns when the tags do not (spans_from_grid)."""
    table, end, inside_of = _tagged_table_of(lines, tables, mcid_of)
    if table is None or len({c["row"] for c in table}) < 2:
        return None
    texts, extent = _tagged_texts(lines, table, mcid_of)
    # rows with no text (empty tagged rows) are left out; n: the number of a
    # cell in the tagged table, the key of texts, extent and place
    filled = sorted({c["row"] for n, c in enumerate(table) if texts.get(n)})
    renum = {r: k for k, r in enumerate(filled, 1)}
    spans = {n: max(1, sum(r in renum for r in range(c["row"], c["row"] + c["row_span"]))) for n, c in enumerate(table)}
    rows = {k: [] for k in renum.values()}
    for n, c in enumerate(table):
        if c["row"] in renum:
            rows[renum[c["row"]]].append((n, c))
    head = _tagged_head(rows, texts, grid)
    place = _tagged_columns(rows, extent)
    left, size = min((a for a, _ in extent.values()), default=0), median(ln.size for ln in lines) or 1
    out, single = [], set()     # single: the cells over one column, by the tags or on the page
    for r in rows:
        for n, c in rows[r]:
            col, span = place.get(n, (c["col"], c["col_span"]))
            out.append(dict(row=r, col=col, col_span=span, row_span=spans[n],
                            role="header" if r in head else "body",
                            indent=round((extent[n][0] - left) / size, 1) if n in extent else 0,
                            text=join_lines(texts.get(n, []))))
            if 1 in (c["col_span"], span):
                single.add(id(out[-1]))
    out = _tagged_notes(out, len(rows), [ln.text for ln in lines[end:]])
    bare = bool(grid) and untagged_head(lines, inside_of, grid)
    if grid and (two_labels(out) or bare and (not later or _width(out) != _width(grid))
                 or not bare and _leaves_out(out, grid)):
        return None     # the grid from the positions is the better one
    if bare:
        out, single = _with_head_of(out, grid), set()
    if grid:
        spans_from_grid(out, grid, single)
        places_from_grid(out, grid)
    return tagged_header(out)


def _tagged_table_of(lines, tables, mcid_of):
    """(cells, end, inside): the tagged table that covers the lines (up to
    line end: the notes under a table have no tag of it) and how many
    letters of each line are in it; (None, ...) when there is none. Of
    several the one with the most letters: a heading row tagged as a table
    of its own covers all lines up to its end."""
    letters = [(c[5], k) for k, ln in enumerate(lines) for c in ln.chars if c[0].strip() and c[5] >= 0]
    count = [0] * len(lines)
    for _, k in letters:
        count[k] += 1
    best, most = (None, len(lines), []), 0
    for cells in tables if letters else ():
        ids = set().union(*(c["mcids"] for c in cells))
        inside_of = [0] * len(lines)
        for c, k in letters:
            inside_of[k] += c < len(mcid_of) and mcid_of[c] in ids
        end = len(lines)
        while end > 0 and inside_of[end - 1] < TAG_OUT * max(count[end - 1], 1):
            end -= 1
        if end and sum(inside_of) > most and sum(inside_of[:end]) >= TAG_COVER * sum(count[:end]):
            best, most = (cells, end, inside_of), sum(inside_of)
    return best


def _tagged_texts(lines, table, mcid_of):
    """(texts, extent) of the cells of a tagged table, by their number in
    it: the pieces of text, line by line, and the left and right end."""
    owner = {m: n for n, c in enumerate(table) for m in c["mcids"]}
    texts, extent = {}, {}
    angles = Counter(ln.angle for ln in lines)
    angle = angles.most_common(1)[0][0] if angles else 0
    for ln in lines:
        parts, last = {}, None
        cells = [owner.get(mcid_of[ch[5]]) if 0 <= ch[5] < len(mcid_of) else None for ch in ln.chars]
        for k, (ch, n) in enumerate(zip(ln.chars, cells)):
            if n is None and (ch[0].isspace() or ch[0] == "^"):
                # a space without a tag, between two words of a cell, or the mark of a raised number (at the
                # start of a line with the number)
                n = last if k or ch[0] != "^" else next(iter(cells[1:]), None)
            last = n if n is not None else last
            if n is not None:
                parts.setdefault(n, []).append(ch[0])
                if ch[0].strip():
                    x0, _, x1, _ = turn_box(ch[1:5], angle)
                    a, b = extent.get(n, (x0, x1))
                    extent[n] = (min(a, x0), max(b, x1))
        for n, chars in parts.items():
            piece = "".join(chars).strip()
            if piece[:1] == "^" and texts.get(n):
                texts[n][-1] += piece
            elif piece:
                texts.setdefault(n, []).append(piece)
    return texts, extent


def _tagged_head(rows, texts, grid):
    """The header rows of a tagged table (rows: {row: [(number, cell)]}):
    those in THead; else the leading rows of TH cells only; else the
    leading rows whose texts are header cells of the grid rebuilt from
    positions; else the first row."""
    def leading(is_head):
        return {r for r, _ in takewhile(lambda x: is_head([(n, c) for n, c in x[1] if texts.get(n)]), rows.items())}

    def norm(text):
        return re.sub(r"\W+", "", text).lower()
    head = {r for r, cells in rows.items() if any(c["head"] for _, c in cells)}
    head = head or leading(lambda cells: all(c["th"] for _, c in cells))
    if not head and grid:
        known = {norm(c["text"]) for c in grid if c["role"] == "header"}
        head = leading(lambda cells: all(norm(" ".join(texts[n])) in known for n, _ in cells))
    if not head or len(head) == len(rows):
        head = {min(rows)} if len(rows) > 1 else set()
    return head


def _tagged_columns(rows, extent):
    """{cell number: (column, columns it spans)} from the x positions of the
    rows with the most cells: a row tagged without its empty cells, or
    without the span of a cell over several columns, would shift its cells
    to the left. Empty when those columns do not lie side by side, in
    order."""
    most = max(len(cells) for cells in rows.values())
    ranges = {}
    for cells in rows.values():
        if len(cells) == most and all(c["col_span"] == 1 for _, c in cells):
            for n, c in cells:
                if n in extent:
                    a, b = ranges.get(c["col"], extent[n])
                    ranges[c["col"]] = (min(a, extent[n][0]), max(b, extent[n][1]))
    columns = sorted(ranges.items())
    if len(columns) < 2 or any(left[1][1] > right[1][0] + 1 for left, right in zip(columns, columns[1:])):
        return {}
    return {n: _tagged_place(extent[n], c["col_span"], columns)
            for cells in rows.values() for n, c in cells if n in extent}


def _tagged_place(extent, col_span, columns):
    """(column, columns it spans) of a cell from its left and right end.
    columns: [(column, (left, right))]."""
    a, b = extent
    keys = [k for k, _ in columns]
    hit = [k for k, (x, y) in columns if min(b, y) - max(a, x) > 0]
    if len(hit) < col_span <= len(columns):
        # a short heading centred over the columns of its span:
        # the columns around it whose middle is nearest to its own
        if hit:
            first, last = keys.index(hit[0]), keys.index(hit[-1])
            starts = range(max(0, last - col_span + 1), min(first, len(keys) - col_span) + 1)
        else:       # in the space between two of them
            starts = [s for s in range(len(keys) - col_span + 1)
                      if columns[s][1][1] <= a and b <= columns[s + col_span - 1][1][0]
                      or columns[s][1][0] <= a and b <= columns[s + col_span - 1][1][1]]
        # a column without a text in these rows has no place here, but its number
        starts = [s for s in starts if keys[s + col_span - 1] - keys[s] < col_span] or starts
        if starts:
            s = min(starts, key=lambda s: abs(columns[s][1][0] + columns[s + col_span - 1][1][1] - a - b))
            hit = keys[s:s + col_span]
    if hit:
        return hit[0], hit[-1] - hit[0] + 1
    if b < columns[0][1][0] and keys[0] > 1:
        return keys[0] - 1, 1       # left of all: a label, when the rows with the most cells have none
    return min(columns, key=lambda s: max(s[1][0] - b, a - s[1][1]))[0], 1      # between columns: the nearest


def _tagged_notes(cells, n_rows, below):
    """The cells with the notes under the table: its last rows, one cell
    each, from one that starts as a note does (tagged as rows), and the
    lines below that have no tag of the table."""
    width = max((c["col"] + c["col_span"] - 1 for c in cells), default=1)
    alone = {}
    for c in cells:
        if c["text"].strip():
            alone.setdefault(c["row"], []).append(c)
    first = n_rows + 1
    while first - 1 > 2 and len(alone.get(first - 1, [])) == 1 and alone[first - 1][0]["role"] == "body":
        first -= 1
    first = next((r for r in range(first, n_rows + 1) if starts_note(alone[r][0]["text"])), None)
    if first:
        cells = [c for c in cells if c["row"] < first] + [
            dict(alone[r][0], col=1, col_span=width, row_span=1, role="note") for r in range(first, n_rows + 1)]
    return cells + [dict(row=n_rows + k, col=1, col_span=width, row_span=1, role="note", text=text)
                    for k, text in enumerate((text for text in below if text), 1)]


def two_labels(cells):
    """Whether a body row has two cells in the first column."""
    at = Counter(c["row"] for c in cells if c["col"] == 1 and c["role"] == "body" and c["text"].strip())
    return any(n > 1 for n in at.values())


def _width(cells):
    return max(c["col"] + c["col_span"] - 1 for c in cells)


def _with_head_of(cells, grid):
    """The tagged cells of a later part of a table under the headings of the
    grid rebuilt from positions, which have no tag. The first tagged row,
    taken for the headings then, is a row of the body."""
    head = [dict(c, indent=0) for c in grid if c["role"] == "header"]
    n = max(c["row"] + c["row_span"] - 1 for c in head)
    return head + [dict(c, row=c["row"] + n, role="body" if c["role"] == "header" else c["role"]) for c in cells]


def _leaves_out(cells, grid):
    """Whether the tags leave out cells of the grid rebuilt from positions:
    LEFT_OUT_CELLS of them or more whose text is in no tagged cell, and more
    than 1 - TAGGED_TEXT of its letters and digits."""
    def norm(text):
        return re.sub(r"\W+", "", text).lower()
    tagged, texts = ([norm(c["text"]) for c in some] for some in (cells, grid))
    have = " ".join(tagged)
    return (sum(map(len, tagged)) < TAGGED_TEXT * sum(map(len, texts))
            and sum(text not in have for text in texts) >= LEFT_OUT_CELLS)


def untagged_head(lines, inside, grid):
    """Whether the tags leave out the headings: the first lines of the
    table have no letter in them, and all headings of the grid rebuilt
    from positions (two or more) are in these lines. inside: the number
    of tagged letters of each line."""
    def norm(text):
        return re.sub(r"\W+", "", text).lower()
    first = next((k for k, n in enumerate(inside) if n), len(lines))
    above = norm("".join(ln.text for ln in lines[:first]))
    heads = [norm(c["text"]) for c in grid if c["role"] == "header" and norm(c["text"])]
    return len(heads) >= 2 and all(head in above for head in heads)


def spans_from_grid(cells, grid, single):
    """Headings over several columns that the tags give one column
    (single: the id of each such cell). A heading that stands over
    several columns of values, its own among them, in the grid rebuilt
    from positions does here too, when the tags have nothing else there
    in its row. So does a heading over the whole grid. Only when both
    have as many columns: else a column of one is another in the other.
    Changes the cells."""
    def norm(text):
        return re.sub(r"\W+", "", text).lower()

    def columns(c):
        return set(range(c["col"], c["col"] + c["col_span"]))
    width = max(g["col"] + g["col_span"] - 1 for g in grid)
    if max(c["col"] + c["col_span"] - 1 for c in cells) != width:
        return
    heads = [g for g in grid if g["role"] == "header" and (g["col"] > 1 or g["col_span"] == width)]
    for c in [c for c in cells if id(c) in single and c["role"] == "header" and c["text"].strip()]:
        wide = [g for g in heads if g["col_span"] > c["col_span"] and c["col"] in columns(g)
                and norm(g["text"]) == norm(c["text"])]
        beside = [o for o in cells if o is not c and o["row"] == c["row"]]
        if len(wide) == 1 and not any(o["text"].strip() and columns(o) & columns(wide[0]) for o in beside):
            c["col"], c["col_span"] = wide[0]["col"], wide[0]["col_span"]
            cells[:] = [o for o in cells if o["text"].strip() or o["row"] != c["row"] or not columns(o) & columns(c)]


def places_from_grid(cells, grid):
    """Rows of headings that the tags put in the wrong columns: a heading
    lies over another one of its row, or one over several columns starts
    at the first column, where the grid rebuilt from positions has it
    further right. The headings of such a row take their columns from the
    grid, where each has one place, when they do not lie over each other
    there. Not when a heading over several columns has only one in the
    grid (it was not seen there), but for one that starts at the first
    column (tags often draw a heading over the labels as well); and only
    when both have as many columns. Changes the cells."""
    def norm(text):
        return re.sub(r"\W+", "", text).lower()

    def columns(place):
        return set(range(place[0], place[0] + place[1]))
    if max(c["col"] + c["col_span"] for c in cells) != max(g["col"] + g["col_span"] for g in grid):
        return
    known, rows = {}, {}
    for g in grid:
        if g["role"] == "header":
            known.setdefault(norm(g["text"]), set()).add((g["col"], g["col_span"]))
    for c in cells:
        if c["role"] == "header" and norm(c["text"]):
            rows.setdefault(c["row"], []).append(c)
    for row in rows.values():
        old = [(c["col"], c["col_span"]) for c in row]
        new = [min(at) if len(at) == 1 else None for at in (known.get(norm(c["text"]), ()) for c in row)]
        wrong = [k for k, (a, b) in enumerate(zip(old, new))
                 if any(columns(a) & columns(o) for j, o in enumerate(old) if j != k)
                 or a[0] == 1 < a[1] and b and b[0] > 1]
        # another heading over several columns that has only one in the grid keeps its own
        places = [a if b and k not in wrong and b[1] < a[1] else b or a for k, (a, b) in enumerate(zip(old, new))]
        if (wrong and all(new[k] and (new[k][1] > 1 or 1 in (old[k][0], old[k][1])) for k in wrong)
                and sum(p[1] for p in places) == len(set().union(*map(columns, places)))):
            for c, (col, span) in zip(row, places):
                c["col"], c["col_span"] = col, span
