# Repeat the comparison on arXiv papers

These scripts made the numbers of [docs/pdf_tools_arxiv.md](../../docs/pdf_tools_arxiv.md).
No PDFs, texts or outputs are in this repository: `fetch` gets the papers from
Hugging Face at a fixed revision (about 260 MB for the 100 papers). Which
papers, and where they are in the archives, is in
[papers.csv](../../docs/pdf_tools_arxiv/papers.csv); "development" marks those that were read
to improve MethodTrace, "final" those the numbers come from.

All tools run with their default settings, without OCR and without a GPU.
Docling and PyMuPDF4LLM each need an environment of their own (`docling==2.159.2`,
`pymupdf4llm==2.3`), and GROBID 0.9.1 runs as a server:

```bash
docker run --rm -p 8070:8070 grobid/grobid:0.9.1-crf
```

`run_tool.py` is then called with the Python of that environment.

## Whole papers (GroundTeX)

```bash
python evaluation/arxiv/groundtex.py fetch GT
python src/batch.py transparency --tables --sentences --jobs 4 --out GT/out/methodtrace GT/pdf/*.pdf
python evaluation/arxiv/run_tool.py grobid GT/pdf GT/out/grobid
python evaluation/arxiv/run_tool.py docling GT/pdf GT/out/docling
python evaluation/arxiv/run_tool.py pymupdf4llm GT/pdf GT/out/pymupdf4llm
python evaluation/arxiv/groundtex.py compare GT --jobs 4
```

## Single tables (pdf-parse-bench)

```bash
python evaluation/arxiv/single_tables.py fetch SINGLE
python evaluation/arxiv/single_tables.py pages SINGLE
```

Then, for each FORM of `as_is`, `caption` and `no_caption`:

```bash
python src/batch.py transparency --tables --jobs 4 --out SINGLE/out/FORM/methodtrace SINGLE/FORM/*.pdf
python evaluation/arxiv/run_tool.py grobid SINGLE/FORM SINGLE/out/FORM/grobid
python evaluation/arxiv/run_tool.py docling SINGLE/FORM SINGLE/out/FORM/docling
python evaluation/arxiv/run_tool.py pymupdf4llm SINGLE/FORM SINGLE/out/FORM/pymupdf4llm
```

And at the end:

```bash
python evaluation/arxiv/single_tables.py compare SINGLE
```

`compare` writes `summary.csv` into the folder;
[the published one](../../docs/pdf_tools_arxiv/summary.csv) is both together. A PDF that a tool
could not read counts as one in which it found nothing.

For the numbers of the page, MethodTrace was at commit d524b89 for the whole papers
and at 2902ec1 for the single tables. Newer versions may give other numbers. If you change
MethodTrace, please use the development papers for it and leave the final ones for measuring.
