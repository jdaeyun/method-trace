# How PDFs are read, and the options

A PDF stores characters and their places on the page; most do not say what
is a heading, running text or a table. MethodTrace works this out in steps,
by rules only (no machine learning):

1. **Characters.** pdfium gives each character with its position, size and
   font. Signs that some fonts store wrongly (minus, ±, ≥, μ) are found by
   the name or the shape of the glyph.
2. **The paper's own look.** The size and font of most of the text are
   those of the running text of this paper. Other text is judged against
   them, not against a template of the journal.
3. **Headings and parts.** Lines that stand out by font, size, space or
   number are headings. Common names ("Methods", "Patients and methods")
   and the order of the sections give the part of each sentence.
4. **Tables and figures.** A caption, lines drawn on the page, and gaps
   mark off the area, which is taken out of the running text. Gaps shared
   by many lines give the columns, and distances and drawn lines the rows.
   What the cells hold (words, values, "95% CI") helps to tell headings
   and row labels.
5. **Checks.** Notes say when little text was found, letters are garbled, or
   a table could not be rebuilt.

The rules were written by comparing the PDF and the XML of the same
papers, and measured on others. All of them, with what was tried and left
out: [architecture/pdf.md](architecture/pdf.md).
How the result compares with GROBID, Docling and PyMuPDF4LLM, and when to use
those:
[pdf_tools.md](pdf_tools.md).

## Known limits

Running headers and page numbers are removed
only when they repeat; two-column pages are read in the order stored in
the PDF (unless `reading_order` is set, [below](#options)); a hyphen at the end of a
line is kept or dropped by simple rules, which are sometimes wrong;
section names are a guess; a table with neither a caption nor rules
stays in the running text, unless it continues a table of the page
before in smaller letters (a few simple rules move rows that look like
table rows). Use
`--sentences` to see what was read.

## Options

The profile key `pdf_reading` changes how PDFs are read.
`captionless_tables`
([tables.md](tables.md#tables-without-a-caption)) and `heading_numbers`
are on by default; the others are off by default and in every bundled
profile, because they did not make the results better on the PDF check
sets.

For numbered PDF headings ("2.1 Search strategy") the tool chooses, for
the whole paper at once, the longest chain of numbered lines whose
numbers follow each other (a skipped number costs a little), so a
numbered list in the text does not throw the count off. In a paper
without such a chain, and in every paper with
`pdf_reading: {heading_numbers: false}`, the headings are taken line by
line: a number must follow the one before.

The running text of a PDF page is read in the order pdfium gives,
which is usually right. Two things are put in order without an option: a right column
stored before the left one, and an abstract over both columns stored after them. With `pdf_reading: {reading_order: true}`, the
tool orders it by recursive XY-cut instead: a page is cut down at the
gap between columns (left column first) and, where no such gap runs
through, across at a gap between rows of lines (preferring one next
to a line across the page, such as a title over two columns); the
header and footer bands stay where pdfium put them. This helps PDFs
whose text is stored out of order. On the PDF check sets it did not
make the results better: pdfium's order was already right, and pages
whose layout is ambiguous (a reference list set under both columns,
sidebars on page 1) can come out worse.

Powers of ten are written with "^" ("5 × 10^5", "1.2 × 10^-7"): the tool
finds the exponent by its place, higher than the 10 and smaller. The same
holds for XML. An exponent that the PDF itself has on the line in full
size ("10-7") stays as it is.

In the cells of tables, a raised number after any other number has the mark too: a 4 with footnote 1 is "4^1"
([tables.md](tables.md)).

Other raised digits in a PDF (superscripts) are plain digits in pdfium's
text, so "I²" reads "I2" and a citation "statistic ³²" reads
"statistic 32". With `pdf_reading: {superscripts: true}` the tool
finds them by their character boxes (raised and smaller than the
letters of the line) and writes them as superscript digits: a value
pattern can then name "I²", a superscript citation is not taken as a
value, and a superscript citation after a full stop ends the sentence.
Item patterns and numbered citations still see plain digits, and the
sentence column of hits.csv has plain digits (the sentence file and
values.csv keep the superscripts). Greek letters (κ, μ, χ) come out
right in the check-set PDFs; a few TeX maths fonts without a Unicode
map give wrong characters, which cannot be mended from the text layer.

Many publisher PDFs link each citation in the text ("[12]", "Smith et
al., 2010") to its entry in the reference list. With
`pdf_reading: {link_citations: true}` the tool reads these links: in a
numbered list, a linked number counts as a citation of that entry even
where the number patterns cannot see it ("guideline 3 and", spaced
superscripts "14 16"); in an author-year list, a link whose
destination points at an entry gives that entry, so a citation
written in any form is found through the item's `reference_pattern`
(rule `pdf_link:...`). A paper's links are used only if at least 80%
of them agree with their own text (the number in the destination's
name, or the first author and year of the entry); otherwise the paper
is read as without links. On the PDF check sets it changed no paper x item cell.
