"""Where the tables and figures of a PDF stand: for programs that look at
the page itself (docs/parsed_papers.md, "Where tables and
figures stand").

FloatFinder (pdf_tables) finds the captions and the lines of the tables.
Here a figure, and a table without lines (a picture), gets the drawings
that stand right above or below its caption, with nothing but empty
space or text of the figure between them. A figure for which this finds
none has no box: it is not guessed.

Boxes inside are (left, bottom, right, top) as pdfium gives them; those
that leave (on_page) are [left, top, right, bottom] in points from the top
left corner of the page as it is shown.
"""
import ctypes

if __package__:
    from .pdf_doc import ALL_FORMS
    from .pdf_lines import FILL_WHITE, SIDEWAYS, turn_box
else:
    from pdf_doc import ALL_FORMS
    from pdf_lines import FILL_WHITE, SIDEWAYS, turn_box

NEAR = 3.0          # x the size of the running text: panels no further apart are one figure,
FAR = 10.0          # ... and those no further apart than this
PANEL_AREA = 0.1    # when they have at least this share of the largest one's area
SHARED = 0.3        # a drawing over or under a caption shares this much of the narrower one's width
CAPTION_EDGE = 2.0  # x the size of the running text: a drawing may reach this far into the caption
AROUND = 3.0        # x its size: a text of the figure this near to its drawing is in the box
FINE = 100          # parts of a point in on_page


def union(boxes):
    """The box around boxes, or None without any."""
    boxes = list(boxes)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)) if boxes else None


def line_box(line):
    return line.left, line.bottom, line.right, line.top


def centre_in(box, around):
    return (around[0] < (box[0] + box[2]) / 2 < around[2]
            and around[1] < (box[1] + box[3]) / 2 < around[3])


def distance(a, b):
    """The gap between two boxes, the larger one of its two directions."""
    return max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3], 0)


def between(caption, drawing, side, shift=0):
    """The space between a caption and a drawing on this side of it ("over",
    "under", "beside"), or None when it is not there. A drawing with the
    caption in it (a frame around both) is over it. shift: how far beside it
    a drawing over or under it may start or end (a short caption at the left
    margin, the drawing in the middle)."""
    if centre_in(caption, drawing):
        return caption if side == "over" else None
    across = side == "beside"
    a, b = (1, 0) if across else (0, 1)     # the direction they share, and the one they follow each other in
    shared = min(caption[a + 2], drawing[a + 2]) - max(caption[a], drawing[a])
    if shared < (-shift or SHARED * min(caption[a + 2] - caption[a], drawing[a + 2] - drawing[a])):
        return None
    after = drawing[b] + drawing[b + 2] > caption[b] + caption[b + 2]
    if not across and after != (side == "over"):
        return None
    low, high = (caption, drawing) if after else (drawing, caption)
    gap = [min(caption[0], drawing[0]), min(caption[1], drawing[1]), max(caption[2], drawing[2]), max(caption[3], drawing[3])]
    gap[b], gap[b + 2] = low[b + 2], high[b]
    return gap


def drawings_of(captions, drawings, others, size, below_first=False):
    """The drawings of each caption, as lists of indices. captions, drawings:
    boxes; others: the boxes of what is no figure (running text, tables).
    The side of the captions on which more of them have a drawing comes
    first, over them or (below_first) under them when it is the same; a
    caption without one there gets one that is left on the other side, or
    beside it. size: that of the running text."""
    def free(box, k):
        """Whether nothing but caption k is in the box."""
        return not any(centre_in(o, box) for o in others + [
            c for c in captions if c is not captions[k] and not centre_in(c, captions[k])])

    def own(d, k):
        return free(d, k) and not any(centre_in(d, o) for o in others)

    def found(side, of, shift=0):
        """{drawing: caption}, the nearest one on this side of each caption,
        for those that of does not have yet. Two with the same drawing: the
        nearer one has it."""
        out = {}
        for k, caption in enumerate(captions):
            if k in of.values():
                continue
            gaps = [(gap, n) for n, d in enumerate(drawings) if n not in of
                    for gap in [between(caption, d, side, shift)] if gap and free(gap, k) and own(d, k)]
            b = 0 if side == "beside" else 1
            gaps = [(gap[b + 2] - gap[b], n) for gap, n in gaps if gap[b + 2] - gap[b] >= -CAPTION_EDGE * size]
            if gaps:
                gap, n = min(gaps)
                out[n] = min(out.get(n, (gap, k)), (gap, k))
        return {n: k for n, (_, k) in out.items()}
    over, under = found("over", {}), found("under", {})
    first, second = ("under", "over") if len(under) + below_first > len(over) else ("over", "under")
    of = over if first == "over" else under
    for side, shift in ((second, 0), ("beside", 0), (first, NEAR * size)):
        of.update(found(side, of, shift))
    groups = [[n for n in of if of[n] == k] for k in range(len(captions))]
    grown = True
    while grown:            # the other panels
        grown = False
        for k, group in enumerate(groups):
            box = union(drawings[n] for n in group)
            for n, d in enumerate(drawings):
                if group and not any(n in g for g in groups) and distance(box, d) <= size * (
                        FAR if panel(box, d, [drawings[m] for m in group]) else NEAR):
                    whole = union([box, d])
                    if free(whole, k) and (not centre_in(captions[k], whole) or centre_in(captions[k], box)):
                        group.append(n)
                        box, grown = whole, True
    # a caption that the file has twice in one place
    return [group or next((g for c, g in zip(captions, groups) if g and (centre_in(c, caption) or centre_in(caption, c))), [])
            for caption, group in zip(captions, groups)]


def panel(box, d, drawings):
    """Whether d, over, under or beside the box around drawings, is large
    enough to be a panel like them, and no logo."""
    return (any(min(box[k + 2], d[k + 2]) > max(box[k], d[k]) for k in (0, 1))
            and area(d) >= PANEL_AREA * max(area(b) for b in drawings))


def area(box):
    return (box[2] - box[0]) * (box[3] - box[1])


def with_labels(box, labels, others):
    """The box of a figure with the names of axes and panels around it
    (labels: lines), as far as it takes in no more of the others (boxes)."""
    def held(around):
        return sum(min(o[2], around[2]) - max(o[0], around[0]) > 1 and around[1] < (o[1] + o[3]) / 2 < around[3]
                   for o in others)
    first = [ln for ln in labels if distance(box, line_box(ln)) <= AROUND * ln.size]
    before = held(box)
    for ln in sorted(first, key=lambda ln: distance(box, line_box(ln))):
        whole = union([box, line_box(ln)])
        if held(whole) <= before:
            box = whole
    return box


def turned(boxes, angle):
    return [turn_box(b, angle) for b in boxes] if angle in SIDEWAYS else list(boxes)


def unseen(obj, colour, mode, stroke):
    """Whether a path leaves no mark on white paper: neither filled nor
    drawn, or in white or without any colour. colour, mode, stroke: ctypes
    numbers to use."""
    import pypdfium2.raw as raw
    if not raw.FPDFPath_GetDrawMode(obj, mode, stroke):
        return False
    for used, get in ((mode.value, raw.FPDFPageObj_GetFillColor), (stroke.value, raw.FPDFPageObj_GetStrokeColor)):
        if used and (not get(obj, *colour) or colour[3].value and min(c.value for c in colour[:3]) < FILL_WHITE):
            return False
    return True


def placed_objects(page):
    """(object, kind, matrix) of what a page draws, with that of its forms
    (pages within the page) in place of them; matrix: what moves the
    object's own box to the page (moved)."""
    import pypdfium2.raw as raw

    def walk(count, get, holder, place, level):
        for k in range(count(holder)):
            obj = get(holder, k)
            kind = raw.FPDFPageObj_GetType(obj)
            if kind == raw.FPDF_PAGEOBJ_FORM:
                m = raw.FS_MATRIX()
                if level < ALL_FORMS and raw.FPDFPageObj_GetMatrix(obj, m):
                    yield from walk(raw.FPDFFormObj_CountObjects, raw.FPDFFormObj_GetObject, obj,
                                    times((m.a, m.b, m.c, m.d, m.e, m.f), place), level + 1)
            else:
                yield obj, kind, place
    return walk(raw.FPDFPage_CountObjects, raw.FPDFPage_GetObject, page.raw, (1, 0, 0, 1, 0, 0), 1)


def shapes(page, share):
    """The boxes of the paths and pictures that can be seen on a page. A
    form, a page within the page, is looked into: a file may hold the whole
    page, or the figure with all its words, in one. Not a background that
    covers this share of the page."""
    import pypdfium2.raw as raw
    width, height = page.get_size()
    found = []
    box = [ctypes.c_float() for _ in range(4)]
    colour, mode, stroke = [ctypes.c_uint() for _ in range(4)], ctypes.c_int(), ctypes.c_int()
    for obj, kind, place in placed_objects(page):
        if kind in (raw.FPDF_PAGEOBJ_PATH, raw.FPDF_PAGEOBJ_IMAGE) and raw.FPDFPageObj_GetBounds(obj, *box):
            left, bottom, right, top = moved([v.value for v in box], place)
            if ((right - left >= 1 or top - bottom >= 1) and (right - left) * (top - bottom) < share * width * height
                    and not (kind == raw.FPDF_PAGEOBJ_PATH and unseen(obj, colour, mode, stroke))):
                found.append([left, bottom, right, top])
    return found


def times(m, n):
    """The matrix that does m, then n (a, b, c, d, e, f as in a PDF)."""
    return (m[0] * n[0] + m[1] * n[2], m[0] * n[1] + m[1] * n[3], m[2] * n[0] + m[3] * n[2], m[2] * n[1] + m[3] * n[3],
            m[4] * n[0] + m[5] * n[2] + n[4], m[4] * n[1] + m[5] * n[3] + n[5])


def moved(box, m):
    """The box around a box that the matrix m moves."""
    if m == (1, 0, 0, 1, 0, 0):
        return box
    xs = [x * m[0] + y * m[2] + m[4] for x in (box[0], box[2]) for y in (box[1], box[3])]
    ys = [x * m[1] + y * m[3] + m[5] for x in (box[0], box[2]) for y in (box[1], box[3])]
    return [min(xs), min(ys), max(xs), max(ys)]


def page_size(number, page):
    """The size of a page as it is shown, in points."""
    width, height = page.get_size()
    return dict(page=number, width=round(width, 1), height=round(height, 1))


def on_page(page, box):
    """A box as [left, top, right, bottom] in points from the top left corner
    of the page as it is shown (turned and cut as the PDF says)."""
    import pypdfium2.raw as raw
    width, height = page.get_size()
    x, y, corners = ctypes.c_int(), ctypes.c_int(), []
    for a, b in ((box[0], box[1]), (box[2], box[3])):
        raw.FPDF_PageToDevice(page.raw, 0, 0, round(width * FINE), round(height * FINE), 0, a, b, x, y)
        corners.append((min(max(x.value / FINE, 0), width), min(max(y.value / FINE, 0), height)))
    (a, b), (c, d) = corners
    return [round(v, 1) for v in (min(a, c), min(b, d), max(a, c), max(b, d))]
