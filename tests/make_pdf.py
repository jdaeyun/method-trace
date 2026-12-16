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


def make_layout_pdf(path, pages):
    """A PDF with text placed at given points and rectangles drawn, in
    the given order (pdfium reads text in this order). Each page is a
    list of ("text", x, y, size, string) and ("rect", x, y, width,
    height); ("text", x, y, size, string, "bold") sets the text in
    Helvetica-Bold; ("raw", operators) adds content stream operators as
    they are (e.g. text rise for superscripts)."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None,
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>"]
    kids = []
    for ops in pages:
        body = []
        for op in ops:
            if op[0] == "raw":
                body.append(op[1])  # content stream operators as given
            elif op[0] == "text":
                _, x, y, size, text = op[:5]
                font = "F2" if op[5:] == ("bold",) else "F1"
                body.append(f"BT /{font} {size} Tf 1 0 0 1 {x} {y} Tm ({_escape(text)}) Tj ET")
            else:
                _, x, y, w, h = op
                body.append(f"0.5 w {x} {y} {w} {h} re S")
        stream = "\n".join(body)
        objects.append(f"<< /Length {len(stream.encode('latin-1'))} >>\n"
                       f"stream\n{stream}\nendstream")
        content_id = len(objects)
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
                       f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_id} 0 R >>")
        kids.append(f"{len(objects)} 0 R")
    _write(path, objects, kids)
