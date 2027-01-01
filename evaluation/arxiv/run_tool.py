"""Run one of the other PDF readers on a folder of PDFs, as for docs/pdf_tools_arxiv.md.

    python evaluation/arxiv/run_tool.py docling|pymupdf4llm|grobid PDF_FOLDER OUT [--threads 4] [--url http://localhost:8070]

Default settings, no OCR, no GPU. Each tool is installed in an environment of
its own (docling 2.159.2; pymupdf4llm 2.3), where this file needs nothing
else; GROBID 0.9.1 is a server that runs already. OUT gets PAPER.json or
PAPER.xml, as evaluation/other_tools.py reads them; a PDF that has one is not
read again. Prints PAPER,status,seconds.
"""
import argparse
import json
import os
import time
import urllib.request
import uuid
from pathlib import Path


def docling(a):
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    options = PdfPipelineOptions()
    options.do_ocr = False
    options.accelerator_options = AcceleratorOptions(num_threads=a.threads, device=AcceleratorDevice.CPU)
    converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})
    converter.initialize_pipeline(InputFormat.PDF)

    def read(pdf):
        result = converter.convert(pdf, raises_on_error=False)
        return result.document and json.dumps(result.document.export_to_dict()), result.status.name
    return read


def pymupdf4llm(a):
    os.environ["OMP_NUM_THREADS"] = str(a.threads)
    import pymupdf4llm as tool

    def read(pdf):
        return tool.to_json(str(pdf), use_ocr=False), "ok"
    return read


def grobid(a):
    def read(pdf):
        edge = uuid.uuid4().hex
        fields = {"consolidateHeader": "0", "consolidateCitations": "0", "teiCoordinates": "figure"}
        body = b"".join(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                        for k, v in fields.items())
        body += (f'--{edge}\r\nContent-Disposition: form-data; name="input"; filename="paper.pdf"\r\n'
                 "Content-Type: application/pdf\r\n\r\n").encode() + pdf.read_bytes() + f"\r\n--{edge}--\r\n".encode()
        asked = urllib.request.Request(a.url.rstrip("/") + "/api/processFulltextDocument", body,
                                       {"Content-Type": f"multipart/form-data; boundary={edge}"})
        with urllib.request.urlopen(asked, timeout=300) as r:
            return r.read().decode("utf-8"), str(r.status)
    return read


TOOLS = {"docling": docling, "pymupdf4llm": pymupdf4llm, "grobid": grobid}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tool", choices=TOOLS)
    ap.add_argument("pdfs", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--url", default="http://localhost:8070", help="where GROBID runs")
    a = ap.parse_args(argv)
    read = TOOLS[a.tool](a)
    a.out.mkdir(parents=True, exist_ok=True)
    for pdf in sorted(a.pdfs.glob("*.pdf")):
        to = a.out / (pdf.stem + (".xml" if a.tool == "grobid" else ".json"))
        if to.exists():
            continue
        start = time.perf_counter()
        try:
            found, status = read(pdf)
        except Exception as e:          # one PDF that fails does not end the run; compare counts it as not read
            found, status = None, f"{type(e).__name__}: {e}"
        if found:
            to.write_text(found, encoding="utf-8")
        print(f"{pdf.stem},{status},{time.perf_counter() - start:.2f}", flush=True)


if __name__ == "__main__":
    main()
