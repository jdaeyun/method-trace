"""Write a very simple PDF for tests. It needs no extra library.
Each page is a list of text lines. An empty string makes a blank line."""


def _escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(path, pages, font_size=10, leading=14):
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None,
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for lines in pages:
        body = [f"BT /F1 {font_size} Tf {leading} TL 72 770 Td"]
        body += [f"({_escape(line)}) Tj T*" for line in lines]
        body.append("ET")
        stream = "\n".join(body)
        objects.append(f"<< /Length {len(stream.encode('latin-1'))} >>\n"
                       f"stream\n{stream}\nendstream")
        content_id = len(objects)
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
                       f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_id} 0 R >>")
        kids.append(f"{len(objects)} 0 R")
    _write(path, objects, kids)


def _write(path, objects, kids):
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for n, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n{obj}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1")
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode("latin-1")
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode("latin-1")
    with open(path, "wb") as f:
        f.write(out)


def make_layout_pdf(path, pages, dests=None, tagged=False, tables=None, page_keys="", form=None):
    """A PDF with text placed at given points and rectangles drawn, in
    the given order (pdfium reads text in this order). Each page is a
    list of ("text", x, y, size, string) and ("rect", x, y, width,
    height); ("text", x, y, size, string, "bold") sets the text in
    Helvetica-Bold; ("raw", operators) adds content stream operators as
    they are (e.g. text rise for superscripts); ("link", left, bottom,
    right, top, name) adds a link box going to the named destination.
    dests: {name: (page index, x, y)} (x and y may be None: the
    destination is the page). tagged: the catalog says the PDF is tagged
    (/MarkInfo), so its /Artifact marks are read. tables: {page index:
    [table, ...]}, each table a list of rows, each row a list of (tag,
    mcid), tag "TH" or "TD": a structure tree of those tables (the text
    of a cell is marked in the page with "/TD <</MCID n>> BDC ... EMC",
    given as "raw"; mcids of a page count from 0); implies tagged.
    page_keys: entries added to each page ("/Rotate 90"). form: the
    content stream of a form, a page within the page, that a page shows
    with ("raw", "q 1 0 0 1 x y cm /Fm Do Q")."""
    tagged = tagged or bool(tables)
    mark_info = " /MarkInfo << /Marked true >>" if tagged else ""
    objects = [f"<< /Type /Catalog /Pages 2 0 R{mark_info} >>", None,
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>"]
    page_ids = [6 + 2 * k for k in range(len(pages))]   # content, page, content, page ...
    annots_later = []
    kids = []
    inner = ""
    if form is not None:        # after the pages and their links
        inner = f" /XObject << /Fm {5 + 2 * len(pages) + sum(op[0] == 'link' for ops in pages for op in ops)} 0 R >>"
    for n, ops in enumerate(pages):
        body, links = [], []
        for op in ops:
            if op[0] == "raw":
                body.append(op[1])  # content stream operators as given
            elif op[0] == "text":
                _, x, y, size, text = op[:5]
                font = "F2" if op[5:] == ("bold",) else "F1"
                body.append(f"BT /{font} {size} Tf 1 0 0 1 {x} {y} Tm ({_escape(text)}) Tj ET")
            elif op[0] == "link":
                links.append(op[1:])
            else:
                _, x, y, w, h = op
                body.append(f"0.5 w {x} {y} {w} {h} re S")
        stream = "\n".join(body)
        objects.append(f"<< /Length {len(stream.encode('latin-1'))} >>\n"
                       f"stream\n{stream}\nendstream")
        content_id = len(objects)
        annots = ""
        if links:
            first = 4 + 2 * len(pages) + 1 + len(annots_later)
            annots = " /Annots [" + " ".join(f"{first + k} 0 R" for k in range(len(links))) + "]"
            annots_later += links
        parents = f" /StructParents {n}" if tables and n in tables else ""
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] {page_keys} "
                       f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >>{inner} >> /Contents {content_id} 0 R"
                       f"{annots}{parents} >>")
        kids.append(f"{len(objects)} 0 R")
    for left, bottom, right, top, name in annots_later:
        objects.append(f"<< /Type /Annot /Subtype /Link /Rect [{left} {bottom} {right} {top}] "
                       f"/Border [0 0 0] /Dest ({_escape(name)}) >>")
    if form is not None:
        objects.append(f"<< /Type /XObject /Subtype /Form /BBox [0 0 612 842] /Length {len(form.encode('latin-1'))} "
                       f">>\nstream\n{form}\nendstream")
    if dests:
        names = []
        for name in sorted(dests):
            page, x, y = dests[name]
            where = (f"/XYZ {x} {y} 0" if y is not None else "/Fit")
            names.append(f"({_escape(name)}) [{page_ids[page]} 0 R {where}]")
        objects.append("<< /Names [" + " ".join(names) + "] >>")
        objects[0] = f"<< /Type /Catalog /Pages 2 0 R{mark_info} /Names << /Dests {len(objects)} 0 R >> >>"
    if tables:
        _structure(objects, kids, tables)
    _write(path, objects, kids)


def _structure(objects, kids, tables):
    """Add a structure tree of tables (make_layout_pdf) to the objects."""
    objects.append(None)
    root = len(objects)
    nums, top = [], []
    for n in sorted(tables):
        by_mcid = {}
        for rows in tables[n]:
            objects.append(None)
            table_id = len(objects)
            row_ids = []
            for row in rows:
                objects.append(None)
                row_id = len(objects)
                cell_ids = []
                for tag, mcid in row:
                    objects.append(f"<< /Type /StructElem /S /{tag} /P {row_id} 0 R "
                                   f"/Pg {kids[n]} /K {mcid} >>")
                    by_mcid[mcid] = len(objects)
                    cell_ids.append(len(objects))
                objects[row_id - 1] = (f"<< /Type /StructElem /S /TR /P {table_id} 0 R /K ["
                                       + " ".join(f"{k} 0 R" for k in cell_ids) + "] >>")
                row_ids.append(row_id)
            objects[table_id - 1] = (f"<< /Type /StructElem /S /Table /P {root} 0 R /K ["
                                     + " ".join(f"{k} 0 R" for k in row_ids) + "] >>")
            top.append(table_id)
        nums.append(f"{n} [" + " ".join(f"{by_mcid[m]} 0 R" for m in sorted(by_mcid)) + "]")
    objects[root - 1] = ("<< /Type /StructTreeRoot /K [" + " ".join(f"{k} 0 R" for k in top)
                         + "] /ParentTree << /Nums [" + " ".join(nums) + "] >> >>")
    objects[0] = objects[0][:-2] + f"/StructTreeRoot {root} 0 R >>"
