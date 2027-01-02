# Reading PDFs

`src/pdf_text.py`, `src/pdf_layout.py` and the modules they use (listed
in [README.md](README.md#modules)). Options in the profile key
`pdf_reading` are listed in [matching.md](matching.md)
(`src/profile_options.py`). Known limits: [known-limits.md](known-limits.md).

## One open PDF (`src/pdf_doc.py`)

`src/pdf_doc.py`: one open PDF for the readers of a paper. The layout
(`pdf_layout.read_layout`), the outline (`pdf_headings.outline_titles`),
the links (`pdf_links.read_links`) and the text checks
(`pdf_quality.text_quality`) each take a path or a `PdfDoc`.
`extract_sentences` opens one `PdfDoc` for the paper, so each page's
text page, characters (`PageChars`: pdfium's text, the code of each
character, which have no Unicode value, and the text object of each) and
lines (`pdf_lines.page_lines`) are read once and shared: a call to
pdfium for each character is what reading a PDF spends most time on
(the text object of a character is asked for only where it is needed,
in an untagged PDF: `object_at`). These calls go to pdfium with plain
numbers as addresses (`direct`), a third faster than with the pointers of
ctypes; on Windows with 32 bits they go through pypdfium2's own functions,
with the same result. The boxes of a page are asked for in one go (`boxes`),
and its text objects once (`texts`: far fewer than the characters). Asked with `quality={}`, it also returns the text checks,
which batch puts in papers.csv instead of opening the PDF again. The
shared Line objects are not changed after `page_lines`, so sharing
them does not change the output. The readers open the PDF with
`with opened(path) as doc:` (a `PdfDoc` given is left open).

`src/pdf_signs.py`: signs that pdfium cannot read. Some publishers set
the minus, plus-minus and "at least" signs in a symbol font
(AdvP4C4E74, AdvMacMthSyN) whose codes are given anew in each PDF and have no Unicode
value. The font's `/Differences` still names the glyph of each code
(C0, C6, C21: the positions of TeX's symbol font), and `SIGNS` gives
the sign of each name. pdfium does not give `/Differences`, so pypdf
reads them, only for a page with such a character (`PdfDoc.signs`).
`page_lines` puts the sign in place of pdfium's control character;
the codes 2 and 3 are missing from pdfium's page text, and their signs
are put back at their place in its character list. Nothing is guessed:
another font, an unknown name, or two fonts of one name that disagree
leave the text as it was. A file pypdf cannot read is read without
these signs. In these and other fonts of signs, some signs
have the glyph names of other characters, which pdfium takes at their
word: "=" is onequarter ("¼"), "+" thorn, brackets eth and Thorn, the
prime zero ("the 50 end" for "the 5′ end"). Other fonts have other
orders: that of Mathematical Pi One ("2" is a minus, `_PI`), or one of
their own ("0.8e1.2" for "0.8–1.2"; "=" given as unknown, U+FFFD).
`MISREAD` gives the printed sign for each, by font and character, for
characters whose sign is the same in the XML of the same papers. A
character that stands for several signs is left as it is (U+FFFD in
TeX_CM_Maths_Symbols: a degree sign, a star, a circle). TeX's own symbol
fonts (CMSY10 and the bold CMBSY10) mostly name their signs; where they do
not, the prime is given as a zero ("600" for "60′"). They have no digits.
Fonts of Greek letters have the same fault: "5 μm" is read as "5 mm" and
"χ²" as "c²". `GREEK` gives the Greek letter by font and letter. There are
two orders and some exceptions ("m" is a mu in most of these fonts, "l" in
others; "c" a chi or a gamma), so each font has its table, made from
papers whose XML has the letter; a letter not in it stays. In a font
without a table only the mu is found, by its shape: 20% or more of the
"m" is below the line (`MU_BELOW`; of the 2023 sample's fonts, the mus
have 29% or more and every other m 10% or less). The same test for "l" was
left out: the l of an italic "fl" goes below the line too. The fonts are
looked up once for a page, from its text objects (`page_fonts`), which
takes little time beside asking for the font of each character; the
glyph names are looked at only on a page with a font of `SIGNS` or
`MISREAD`, also where only a form of the page (a page within the page) names it
(`font_resources`).
Some fonts have no Unicode values at all: pdfium then gives the number
of each glyph instead of a letter ("WKH" and other characters for a
word). In many fonts these numbers follow one standard order
(`glyph_char`: 3 to 97 are the ASCII characters, 98 to 223 the upper half
of Mac Roman). Whether a font does is seen from its running text
(`glyph_text`): read in this order, at least 40 characters are words with
spaces between them. A page of tables or references never shows it, so a
font is also read when a font of its family (the first letters of the
name: Times-Roman, Times-Bold2) has shown the order on any page
(`glyph_families`, `PdfDoc.signs`) and at least half of its codes are in
it (`GLYPH_KNOWN`). The other pages are looked at for this only when a
page has such a font. A space that pdfium has already put between two
words is not put in again.

Letters joined in one glyph (fi, fl, ff, ffi, Th) can also lose their
text. Some programs that make PDFs smaller give only the first letter as
the Unicode value ("signifcant", "Tese"), and some fonts give none. A PDF
is searched for this only when a page has 20 or more f (`JOINED_F`) but
hardly any ff, fi or fl (`lost_joined`; under 5% of the f, where English
has about 25%), or an unread character beside a small letter
(`PdfDoc._has_joined`). The names of the glyphs (`f_i`, `T_h`) and their
widths come from the fonts of the page (`joined_tables`). A character
without a value is told by its code; one given as its first letter by the
right edge of its box, which is the width of a glyph that ends in i or l;
an f at the end hangs over, so there the widest glyph that fits is taken
(`joined_letters`). In text turned by a right angle, as in tables printed
sideways, the edge that the text runs to counts. The letters then share the box (`one_by_one`).

`src/pdf_shapes.py`: signs by their shape, for what the tables of
`pdf_signs.py` do not say (`SignShapes`, after them in `PdfDoc.signs`). A
character is drawn by pdfium, 48 pixels to the letter size, and the runs of
ink in its rows are compared with those of − = + ± × < > ≤ ≥ (`shape`): a
row filled from side to side is a bar; "<" is one run in each row that goes
straight to the left edge and back. A shape that is not clearly one of them
gives nothing, and the character stays as it was. A line shorter than 0.4
letter sizes is a hyphen, and one longer than 0.8 an em dash (`DASHES`).
Two kinds of characters are judged so:
- those without a Unicode value, in any font: two of their places in the
  paper are drawn, and both must show the same sign;
- those of a font of signs, one with eight different letters or fewer in the
  paper (`FEW_LETTERS`), given as another character ("9" for "×", "]" for
  "="). When one place shows a sign, each place is drawn, since a font can
  give several signs as one character ("+" for "+" and "±"; U+FFFD for all
  that it has no value for).
A character that looks like the sign stays what it is (`ALIKE`: a letter x, a
bullet "▸", an en dash, a raised "⁺"). To save time, a character with a value
is only drawn where a sign can stand (`PLACE`), and not in a font whose
letters have shown that it is one of text (`note_letters`: some letters
of each page, and the `NEAR`, 60, characters on each side of one that would
be drawn). Turned
characters are not judged.

"=" has the glyph number 32 in the fonts that give glyph numbers. After a
space that pdfium has put in itself, it takes the 32 for a second space and
drops it ("n = 45" was read as "n  45"). Where the font's spaces before and
after pdfium's own are 0.7 letter sizes or more apart (`ROOM`), the place
between them is drawn, and an "=" there is put back (`dropped_equals`).

`src/section_names.py`: the common heading names and the part each
starts (`PARTS`, `common_part`), methods-like headings
(`METHODS_LIKE`, `top_level_part`) and letter-spaced headings
(`unspace_heading`). Standard library only, shared by the PDF modules and
xml_text.

## Text and sentences (`src/pdf_text.py`)

`src/pdf_text.py` reads the text layer of a PDF with pypdfium2 and splits it
into sentences with page numbers. Which lines are headings is in
`src/pdf_headings.py`, the title page and abstract in `src/pdf_front.py`,
parts and sections in `src/pdf_sections.py`, and words and sentence ends in
`src/sentences.py`.

- Removes page numbers and lines that repeat on many pages (headers,
  footers), also when pdfium glues a footer to a word broken at a line end.
  "Many" is a little under half the pages (at least 3), so odd/even page
  headers are caught. A caption's label alone on its line ("FIGURE 1",
  "Table 2 (continued)"; `BARE_LABEL`) is not such a line. The lines are
  compared without a page number at either end (`_norm`), which stands
  on the left on even pages and on the right on odd ones, and, with
  `SHUFFLED` (4) words or more that are not all numbers, also without their order (`words_of`): "Doe
  et al. | Journal 2020" and "Journal 2020 | Doe et al." are one footer.
  Such lines are looked for among the first and last `EDGE_LINES` (3) lines
  of each page. A page with more footers has them all found from its end:
  the last line above the footers known so far is one too when it repeats in
  the same way and stands at the same height (`SAME_PLACE`: 2 points) on
  those pages, as the last row of a table does not (`repeated_lines`,
  `footers`).
  The file can also have such a line in the middle of the text. So lines are looked at by their
  place too (`running_by_place`): among the three highest or lowest lines of the page, with the same words at the
  same height on as many pages. They are taken out of the running text in pdf_layout, after the notes in
  the margin. A header as large as the text made the notes inside it look like a part of the text, so these are
  looked for once more, now only those that say so themselves (`SURE_NOTE`: a copyright, a licence, the dates of the
  paper), since a small line of the text with a word like "corresponding" can stand there.
- `BREAK` is written as the escape "\ufffe" in the source, so an editor
  cannot silently change the character.
- Each line is tidied before lines are joined (sentences `_tidy`, also
  in `_norm`, so repeated running heads still match): zero-width spaces
  (U+200B) and soft hyphens (U+00AD) are left out, a soft hyphen at the
  end of a line is a line-end break, and the hyphens U+2010, U+2011 and
  the minus U+2212 become "-", so a word broken at U+2010 is joined like
  one broken at "-". Development PDFs (2023 sample): no cell changed;
  broken words joined as they should be. A heading whose first
  line now ends with "-" is no longer joined with its second line
  (join_heading_lines never joins after a line-end hyphen). Captions,
  cells and figure text are tidied the same way (`tidy_float`).
- Ligatures (`LIGATURES`): the fonts of Royal Society of Chemistry PDFs
  give fi, fl, ft and fh as private characters ("signi\ue103cant");
  beside a letter they are spelled out.
- Letters of a font style (`plain_letters`, XML text too): the joined
  letters U+FB00 to U+FB06 ("ﬁ") and the mathematical letters and digits
  U+1D400 to U+1D7FF ("𝛘", "𝟏") become plain ones (NFKC). A sharp s in
  place of a beta ("TGF-ß1", "Aß42", "ß-cells", "(ß)") becomes "β"; not
  inside a word, after its small letters or after a line-end hyphen
  ("Straße", "Weiß", "au-ßerdem"). A letter and its accent as two
  characters ("e" + U+0301) become one ("é", NFC). The increment sign (U+2206)
  and the micro sign (U+00B5) become the Greek letters Δ and μ (`GREEK`): the names
  "Delta" and "mu" that fonts give their letters stand for these signs, so the
  same letter came out as one or the other, in PDF and XML files alike.
- Letter-spaced statement headings with spaces inside the words ("DATA
  AVA I L A B I L I T Y", Wiley) get their name back
  (section_names `mend_spacing`, a closed list of names).
- Line-end hyphens: pdfium marks them with U+FFFE. Keep or drop the hyphen
  using the paper's own words (see `Vocabulary`), plus a few general English
  rules (capital or all-caps parts, prefixes like self-, suffixes like -based,
  an "-ly" adverb the paper uses + a word of 4+ letters: previously-validated;
  re-, co-, pre-, de- before the same vowel: re-engagement, co-occurrence;
  intra-: intra-aortic). "anti-" was tried and left out: on the stress
  test it was right in half the cases (anticoagulant, antivirals are
  one word); other prefixes (inter-, sub-, de- before another letter)
  are common breaks inside one word (inter-views, de-scriptive).
- A small number right after a period is a superscript citation and ends
  the sentence ("Dedoose.35 Synthesis of findings").
- Sentence ends (`sentences.split_sentences`, also used by the XML
  reader): not inside a parenthesis or a square bracket opened at most
  120 characters before ("(QSR International Pty Ltd. Version 12)",
  "[A review of 17 cases. Author's transl]"), not after an
  abbreviation, and not after one letter (an initial: "J. A. Smith",
  "Smith J. A trial"), unless that letter is a capital after a word in
  lower case and the next word is one that starts sentences
  (`OPENING_WORDS`: "in group A. The others", "hepatitis B. Most").

## Parts and sections

Each sentence has a `part` and a `section` (the latest heading, which may
be a subsection). Parts: abstract, keywords, introduction, methods,
results, discussion, back_matter, references, tables_figures, other, or
unknown before the first heading that sets a part (see `section_part`):

- Common heading names (`PARTS`) start their part, numbered or not. "Results and
  findings" is one of them (the
  XML reader uses the same names).
- Numbered headings ("2 | METHOD", "2.4 | Screening", "1. Method") count
  only if the numbers go up in order, so numbered lists are not headings.
  A new numbered top-level section with another name is "methods" if its
  title is methods-like (`METHODS_LIKE`), else "other". A numbered
  line ending with "?" is a list item. A numbered common heading
  ("3 | RESULTS") is taken even if a list before it pushed the count
  too far, and the count starts again from it.
- Subheadings with a letter for a number ("a Sampling", "b Counts";
  `lettered_headings`): lines of one look of their own after page 1, each over
  running text, whose letters follow each other, two or more from "a" on.
- In the introduction, keywords, a numbered section with another name
  ("other": "3 | THE
  REVIEW" then "3.1 | Design"; the XML reader does the same) or
  before any part, a methods-like subheading starts the methods
  part. This covers Methods headings with other names.
- Keywords end at the next heading: one with another name starts
  "other" (not "Correspondence:" or an e-mail address), and running text
  without a heading (SAGE, Wiley) is "unknown" from the first full
  sentence after the list on (`end_keywords`), so it becomes the
  introduction if the paper has Methods.
- The first heading of the text after the keywords (`mark_first_heading`):
  the first line of page 1 larger than the running text and than all lines
  from "Keywords" on (at most `KEYWORDS_LINES`), with space over it
  (`spaced_line`) and not at the top of a column. It is a heading and ends
  the keywords, also when the lines before it were not read as keywords
  (a journal of videos sets "VIDEO TRANSCRIPT" there). It is found before
  the parts, because the second reading (no abstract) has no line
  "Keywords" any more.
- "Abstract" on page 1 always starts the abstract, also when pdfium
  gives the column with the introduction before it. The part it
  interrupted goes on after page 1, unless a heading comes first.
  "Summary" inside the body stays a subsection.
- A back-matter heading ("Ethics approval", "Abbreviations") inside
  the introduction, methods or results is a note, not the end of the
  paper, if a later common heading starts a later body part or if it
  comes within `NOTE_LINES` (15) lines of the part's own heading
  ("Methods" then "Ethics approval" in papers with the Methods after
  the Discussion): its own text is back_matter, and the next
  subheading that is not a common name goes back to the part before
  (`INTERRUPTED_PARTS`, `later_body_heading`). Such a note also ends with its page (a box of
  abbreviations beside the running text, in papers whose
  subheadings are run in and so never end it): a finished sentence
  at the page end stays in the note (also with a quote, bracket or
  citation after the full stop: `FINISHED`), a sentence running on
  to the next page goes back to the part before, and so does the
  section the note interrupted. `later_body_heading` counts only
  lines that start with a capital or a number, and stops at the
  reference list.
- "References" (also "References and notes", or with a colon or the
  first entry's number after it) starts the reference list in the second
  half of the PDF. In the first half (author manuscripts print the
  figures and tables after the list) it does so from page 2 on if no
  common heading of a body part comes later, and the Discussion or the
  back matter has started or no other such heading follows
  (`last_headings`, `ENDED_PARTS`): a table column may be called
  "References" too. "Reference" alone counts only if the next line
  starts an entry ("1.", "Li YT, Chang WH.").
- A reference list without a heading the reader knows (Wiley prints
  none; "Referencias"; a sign before the word) starts at its first entry
  (`reference_entries`): after the last common heading of a body
  part, at least `LIST_ENTRIES` (5) entries numbered 1, 2, 3, ... ("[1]",
  "(1)", "1."; one number at a time may be missing), at most
  `ENTRY_LINES` (15) lines each, of which `YEARS_SHARE` (70%) name a
  year. Not if a heading of the list comes later, nor on page 1 of a
  longer PDF (a letter may print its references there and go on).
- A reference list may stand before a part of the body (`early_references`):
  journals of the Nature family print the Methods after it, and a paper in
  two languages has a list after each text. Such a list, with its heading or
  with at least `EARLY_ENTRIES` (10) numbered entries (five may be statements
  with citations), ends at the heading of a part that the paper has not had.
  The part before it goes on after that heading, and a second list, which
  goes on counting (the references of the Methods), is a reference list too.
  A note of the publisher may stand between its entries (`AFTER_LIST`). A name of
  a part in small letters ("introduction") is the end of a cited title.
- Small print inside a sentence (`small_print_between`): a footnote, the
  licence, a table's note or a running head at the foot of a column, when the
  line above it does not end a sentence and the one that starts the next
  column goes on with a small letter. The sentence is held and goes on after
  the small print, which gets rows of its own. In it only the names of the back
  matter are headings (`statement_in_small_print`), and not
  those that follow "Limitations" or another name of a part of the body: these
  are the words of a chart or a checklist. Not a piece of less than `SMALL_PIECE` letters (part of
  a formula), nor before the first part on page 1. Footnotes with a mark
  ("1", "*") need no rule of their own: they are such small print.
- The authors' addresses (`address_pieces`): small print on page 1 with
  `ADDRESS_LINES` (2) lines or more that name an institution
  (`INSTITUTION`: "Department", "University", "Hospital" ...), up to the name
  of a part or a statement. They get the part "unknown", also when the
  introduction has no heading, and a sentence that they interrupt goes on
  after them when the line there starts with a small letter (a title or
  "Original Article" may stand there too), or ends there when nothing follows. Tried and left out: moving them to the front of the page
  (title, abstract and statements were read wrongly in some papers), and
  leaving out small notes beside the running text as those above and below
  it are (`drop_margin_notes`): statements on funding and data stand there.
- "Open access" on page 1 (`OPEN_ACCESS`) is a label. Before any part, or
  in the abstract before its keywords, it changes nothing. In a body part it stands over the
  column beside the text (editors, citation, licence; Frontiers): that
  column is back matter to the end of the page, and the part it
  interrupted goes on with page 2. The row of the label is no heading
  (`is_heading`). On a later page "Open access" is one: a statement at
  the end of the paper.
- Some names are the back matter's by their place only (`LATE_NAMES`,
  `late_name`): "Author affiliations", "Article information", "ORCID",
  "Twitter", "Contributors", "Author's note", "Author information",
  "Corresponding author", "Financial support and
  sponsorship", "Ethics committee approval", "Peer-review". They count in
  the second half of the paper. Before it they stand over addresses and
  dates on page 1, or name a subject of the text. "Notes" counts there too,
  but not "Note" or "Notes:" (`LATE_NOTES`): these stand over a remark in
  the text or under a table.
- A back-matter statement with a run-in heading ("Funding: ...") in the
  first half of the paper starts the back matter only when it is set in
  letters smaller than the running text (`in_small_print`: the margin of
  PLOS, notes at the foot of page 1). It ends at the first line of 15
  letters or more in another size, or at the next heading; the part it
  interrupted then goes on. Colour and rules are no help here: at the
  border of a statement the letter size or the font changes, seldom the
  background or a rule.
- "STAR Methods" and "Method details" (Cell Press) are common names of
  the Methods; "STAR Methods" also ends the reference list it is
  printed after (`LATE_METHODS`).
- An appendix after the reference list ends the list (`starts_appendix`): a
  heading that starts with the letter A for a number ("A Proofs",
  "A.1 Lemmas"), with "Appendix", or has a back-matter name ("7
  Supplementary Material"), set in the look of the paper's headings or of
  the heading of the list itself. Not the names of an entry ("A. Ash, The
  ..."). From there to the end everything is back_matter, as in the XML
  reader, also under a heading such as "Results".
- After the reference list, "Table N" / "Figure N" start their own section.

## Tables, figures and layout (`src/pdf_layout.py`)

- Tables, figures and captions by layout (`src/pdf_lines.py`,
  `src/pdf_captions.py` and `src/pdf_tables.py`; `src/pdf_layout.py`
  goes through the pages): characters with their
  boxes from pdfium, matched to pdfium's own page text (so the text
  is the same as before when nothing is found). Running-text size =
  the largest size with >= 15% of characters in long lines.
  Captions ("Table N", "Figure N", "Fig. N" + ".", ":", "|", capital,
  "continued" or line end, at the start of a block; "Table 1 shows"
  is not one; N may be a Roman numeral, "Table I", or carry a letter,
  "Table e1", "eTable 2"). Also captions (`caption_label`): a title
  after a dash or in quotes ("Table 1 - Characteristics"); one starting
  with a small letter or a number ("TABLE 1 siRNA sequences") when the
  label is in capitals or in another size than the running text, and
  not before a word that goes on a sentence ("shows", "and";
  `LOOSE_CAPTION`); "Table. Characteristics" without a number;
  "Extended Data Table 2". Under a table's caption, lines in the size of
  the running text are its description when smaller type, the table,
  follows close below (PMC author manuscripts, `caption_end`). A caption goes on over the next close lines
  of its size: their boxes may overlap by up to 30% of the size
  (`OVERLAP`; before, such a caption ended after its label and its
  title became the table's first header row), and a line with a gap
  between two words wider than 1.5 character heights (`CAPTION_GAP`,
  `wide_gap`: the first header row of the table, in the caption's
  size) ends it. A caption in the size of the running text (Scientific
  Reports, PMC author manuscripts, also with its label alone on the
  first line) goes on over the next close lines in one piece that are
  as long as running text or end its sentence, while the first word of
  each had no room left on the line before, up to
  `MAX_CAPTION_LINES` (`wrapped_caption`). Before, its second line
  counted as running text and ended the table. The rules of the page
  then put the end of a table's caption right (`caption_to_rule`), since
  column headings are often set in the caption's size and lie right
  under it: a line under a rule over half of the caption's width
  (`CAPTION_RULE`) is the table's first line (not the title under a bare
  "Table 2", nor the rest of the text, `goes_on`: a line after a full one that
  starts with a small letter, or one in one piece at the same left edge
  that is full too or ends like a sentence, since some journals draw a rule
  under every line of a caption); and when a rule lies further down, the lines
  above it are the caption's if each is in one piece, at most a line's
  height below the one before, and at the caption's left edge or in its
  middle (or if it is the rest of the line before, cut at a raised
  letter). Checked line by line against the captions and cells of the
  XML, another size or font of the line was wrong about as often as
  right in telling a heading from the caption's next line, and another
  left edge found fewer headings than the rule: these were left out.
  The legend of a figure (`legend_end`) goes on over the lines at most
  one text height (`LEGEND_GAP`) below, up to `MAX_LEGEND_LINES` (60),
  over the pieces that a raised or lowered letter cuts a printed line
  into (`rest_of_line`), and at the top of the next column
  (`next_column`). Its text may have another size than its title when it
  is smaller than the running text or starts with the first panel
  ("(A) ..."), at the title's left edge. Lines in the size of the running
  text are the legend's only when all of them, up to the next gap, read
  like one (`is_legend`): two panels "(A)" and "(B)", or words that
  legends have and running text hardly (`LEGEND_SIGNS`: a scale bar, error
  bars, means ± SD, "*p < 0.05", what bars, lines or dots show). A page
  that has nothing but a figure's legend may end within it
  (`legend_open`): the top of the next page is its rest (`legend_rest`)
  when the legend stopped within a sentence and the running text before
  did not, or when the next panel starts there. Tried and left out: set
  phrases of legends that are left in the running text (few, and running
  text has those with stars too), and the mark "(continued)". A figure that has its
  page to itself (`lone_legend`, manuscripts with their figures at the end):
  all lines under the caption are its legend, in whatever letters, when they
  follow closely (`LONE_GAP`) down to the last line but for running heads.
  Table = lines after a table caption in reading order
  until the running text resumes (two prose lines, a prose line that
  ends a sentence, "...:" + prose), a common heading of running-text
  size ("Results", "3 RESULTS"), a back-matter heading of any size over
  a line of text or run into it ("Funding:", `statement_starts`; not
  names that also stand in table notes, `TABLE_NOTE_NAMES`), a numbered
  heading with a dot or
  "|", a "Box N" line (boxes stay running text, as in XML) or the
  next caption. Lines that look like running text are still the table's
  (its rows of text, its notes) when they are in the letters of most of
  its lines and these are of another size than the running text
  (`table_letters`), until a line stands more than `LETTERS_GAP` (1.5)
  text heights further down (`apart`). The last one to three lines before
  the text that starts under the table are its heading and go back to the
  text (`heading_over_text`): in a font of their own or larger, starting
  with a capital letter or a number, with space over the first one (or it
  is the first of its column) and the text right under the last one. A
  label right after a line cut
  into cells starts a caption, too: a table can end with a row right over
  the caption of the next (`is_caption`). The same caption twice on a page
  is another part of the table ("Table 1 (Continued)" in both columns),
  unless the second stands over or under the first one and is printed over it
  or has the same words after it (`is_copy`: more than half of the words in
  the next `COPY_LINES`, 10, lines): some PDFs hold the page of the
  manuscript, unseen, under the printed one. When these lines are no grid of two rows and two
  columns, the table may stand above its caption (Scientific Reports):
  the lines from the caption up to running text, a heading, another
  caption or a gap of more than `ABOVE_GAP` (3) text heights are tried,
  in the columns of the caption (`lines_above`, `is_grid`). In a paper
  that sets its captions below the tables (`captions_below`: most
  captions with small lines on one side only have them above), a caption
  whose lines lie below it takes the table above it instead, up to
  `SIDE_GAP` (4) text heights away and with the lines between the outer
  rules of the table (`within_rules`). Taking the lines above in all such
  papers was tried: it broke more tables than it mended, because many
  files give the rows after the caption. It is done as well when another
  caption stands between the caption and its lines (`caption_between`:
  several tables on a page, their captions first in the file); the search
  ends at the lines of the next caption up the page (`caption_lines`),
  and what it finds must be cells (`are_cells`). A file may
  give the caption of Table 2 before the rows of Table 1: rows above
  the caption that took them, nearer to the caption of another table
  without rows below it, go to that one (`release_lines`). The place on
  the page then puts right what the order of the file gave to a table
  that lies under its caption (`lines_by_place`): a line right beside a
  line of the caption is its end; a line above the caption goes to the
  table above when it lies in it or right under it (its notes), is left
  out when it is a running head (small, with nothing above it), and else
  goes back to the running text. When neither way gives a grid and the
  caption stands right under a rule, the lines between that rule and the
  highest one with the same two ends (`SAME_END`, 2 points) are tried
  (`ruled_above`): here the rules are the evidence, so the letters may have
  the size of the running text, and on a page turned sideways the rules are
  turned with the text. Only lines over the width of the rules count, as the
  running text of the other column may stand beside them. A caption, a line
  of another table, one that goes on over the ends of the rules, one in
  letters over `LARGER_LETTERS` (1.2) times those of the caption (a heading:
  such rules part the sections of a page) or an empty gap between two rules
  ends it. Before that, a table whose caption stands
  beside another one, in the next column of the page, gets the lines under
  it when the other one has them all (`lines_beside`: "Table 2" and "Table
  2. Continued"), unless a line lies in both columns. (When pdfium gives both
  captions as one line, page_lines cuts it before the second, and the lines
  after it at the same place: `CaptionsBeside`; up to a line that runs over it, `ONE_SIDED`, 8, lines on one
  side only, or an empty space of `FAR_BELOW`, 10, heights.) Then the rules of the page show rows
  that were left out (`lines_between_rules`): in many papers the letters
  of a table are about as large as the running text, and a row of text
  looks like the text that goes on. The rules of one table have the same
  left and right ends (`FRAME_EDGE`, 3 points). From the caption down,
  the lines above each next rule with the ends of the first one are the
  table's when they are cells: at least half of their letters are in
  lines that are cut into cells or stand beside such a line or a short
  text, and never `TEXT_LINES` (6) lines in a row are not (`in_cells`,
  `are_cells`); or when `UNDER_SHARE` (80%) of them start where a cell of
  the first row with several cells does, at more than one of these places
  (`under_columns`: long texts beside each other, in letters no larger than
  the table's, `SAME_LETTERS`). Fewer than
  `TEXT_LINES` whole lines between two rules are taken when cells follow
  them, or when they are the last ones and in small letters (notes). A
  line that stands on several pages, as running heads do, is a row when
  other lines stand between the same rules ("Total 120 100.0" in one table after
  another). A
  caption, a line of another table or an empty space of more than
  `FRAME_GAP` (4) text heights ends the table. A page that holds the same
  table twice, one printed over the other, stays as it is
  (`printed_over`). Rules that differ at one end only were tried: the
  lines at the head and foot of a page often have the left end of a
  table, and running text came into tables. Tables are
  read before the text inside drawings, which would take their rows. In a tagged PDF a line that looks like running text
  (a long cell of quotes) stays in the table when TAG_COVER of its
  letters, and of the lines taken so far, are in the same tagged
  table (`same_tagged_table`; a tagged table holding more than 60% of
  the page's letters is not trusted, `TAGGED_PAGE_SHARE`). Figure =
  text inside drawings / pictures on a page with a figure caption
  (not text boxes: >= 3 prose lines or a "Box N" line; a prose line has 3
  words in small letters, and half of its signs are small letters
  (`is_box_text`), which labels and numbers of a flow chart are not; not page
  backgrounds), and the short lines in small letters at most
  `AROUND_DRAWING` (3) of their heights outside it, the names of axes and
  panels (`letters_around`; not a common heading; only for a drawing with
  text inside: with the others, such as pictures and logos, headings
  were lost). The letters of panels ("A", "(b)", "C D") and the length of a
  scale bar ("50 μm") are taken in any size and around any drawing, also a
  photograph (`PICTURE_MARK`). Blocks (cells): a gap > 1 height and > 2.5 x the
  line's smallest space, or > 3 heights (justified text is one
  block). Running headers are never taken, nor is a whole number alone on
  one of the first or last 3 lines of the page (the page number); inside
  the page such a number is a cell (`PAGE_EDGE`, `number_cell`), in tables
  above, below and beside their caption (`outside_text`). A repeated
  line of several pieces right after a caption, with another line close
  below, is no running head either: the same column headings stand in
  table after table (`headings_again`). A line that starts to the right of
  all lines of a table's caption, and lower, is a heading of the table and
  not the caption's next line (`title_end`). Rows: part
  tables_figures, section = caption's first line, so cited figures
  are kept as in XML.
- Lines that turn (pdf_lines `split_turns`): on a
  page turned sideways (a landscape table) pdfium can join the
  running header, set across the page, and the first line of the
  table caption, set up the page, in one line. The caption then
  does not start its line, is not found, and the table is read as
  running text (often in the Methods). A line whose first and last
  characters turn differently is split where the turn of the
  characters changes. Found by comparing PDF with XML reading on
  papers from other fields (stress test); on the check sets no
  cell changed (the context of two unannotated papers lost a
  header or a side note).
- Lines pdfium does not end (`split_jumps`). After a line-end hyphen
  (U+FFFE) pdfium goes on in the same line wherever the next text is:
  the last line of a column can run on into a table's caption at the
  top of the page. Such a line is cut after the hyphen when the text
  goes on higher up, or more than `JUMP` (1.5) heights further down. On a
  page turned sideways pdfium can give a whole table as one line: it is
  cut wherever the next character is on another line, without a margin:
  a margin of 0.1 to 0.5 heights was tried and joined lines of tables.
- Sideways text (`Line.angle` 90 or 270, `upright`): the size of a line
  is its height along the text, and the rules for captions and running
  text look at the lines in that frame. A sideways table is not ended by
  a line that looks like running text or a numbered heading, and no
  sideways line is a heading or starts the back matter (a PRISMA
  checklist has a row "Funding"). The lines of a table run the way most of
  them do, or as its caption when two or more do: a footer turned the other
  way can be one line for each letter. Headings set up or down over the
  columns (`upended_headings`: `UPENDED`, 3, or more side by side, over two
  rows or more) are read as one line at the foot of the headings, each with its
  lines at most `SAME_HEADING` (1.25) letter sizes apart joined. The same text
  twice in one place (drawn twice to look bold) counts once. On a page
  with most lines turned (`turned_page`), no turned line is a running header:
  the headings of a long table stand on each of its pages. Tried and left
  out for sideways tables: taking the lines between their rules
  (`lines_between_rules`) and tables without a caption (`ruled_tables`):
  neither put a cell more in its place.
- Run-in headings (pdf_lines `split_run_in`): a line
  that starts with a capital, has "." or ":" within 60 characters
  and after at most 6 words, with the letters before it in one font
  and the text after it in another ("**Data sources.** We
  searched", "**Methods:** We searched") is split there, and so is one
  that ends in a dash ("**Author contributions**—L. M. wrote ...";
  the dash is looked for first, as initials have stops); lines
  starting "Table", "Figure", "Fig", "Box" or "Panel", also after
  "Supplementary", are not (their captions must stay whole; a statement
  "Supplementary Materials: ..." is split). The
  first piece may be a heading without its end punctuation
  (`run_in` style), only when its style differs from the running
  text ("We searched MEDLINE." in the running text's
  font before an italic sentence is a sentence), and the text after
  it may start with a number or a bracket ("**Funding:** (1) ...",
  as split_run_in allows); the second piece is never a heading
  (`rest`). After a back-matter box inside a body part, a run-in
  heading of the paper's own goes back to that part, as other
  headings do.
  A run-in heading sets the section only, never the part, so a
  structured abstract's "Methods:" stays in the abstract
  (mark_unheaded_abstract counts run-in abstract labels as labels;
  these include the labels of BMJ, JAMA, Lancet and Cochrane
  abstracts, "Setting:", "Participants:", "Funding:", "Trial
  registration:" ..., which as run-in headings ended the abstract).
  Letting it set the part was tried: abstracts became Methods.
  Stress test: more headings found, no part measure worse; check
  sets: no cell changed (PLOS "Validation: name" author lines no
  longer give Checked rows).
  A back-matter heading without a stop (Springer:
  "**Funding** This study was funded ...", "**Acknowledgements** We
  thank ...") is split where the font changes, if the font changes
  at a space (not inside a word: "**Funding**Agency"), the letters
  before it are a back-matter title (PARTS) and the text after it
  starts with a capital. A run-in back-matter heading in the second
  half of the paper, in a body part (or before any part, or in
  "other"), starts the back matter (the
  exception to "never the part"; as for a heading on its own line,
  one soon after a body part's heading or before a later body
  heading is a note, and the paper's next own heading goes back).
  Otherwise these statements would stay in the Conclusion section,
  where the transparency profile's back-matter rules do not see them.
  Any other bold heading without a stop ("**Growth of the seedlings** The
  first leaves ...", "**Theorem 2** Let ...") is split where bold letters
  end (`_bold_cut`), if a paragraph may start on the line and the text
  after it starts with a capital or a number. Bold is known by the name of
  the font (`pdf_signs.BOLD`) or by its weight (`bolder`; at least 100
  more). Not split (`NO_RUN_IN` and others): labels of tables, figures and
  files, labels of an abstract ("**Results** We ...", "**Trial
  registration** ..."), keywords, dates, a single short form in capitals,
  and lines at the edge of a page ("8 | Journal | Smith et al"). Italic
  headings without a stop are not split: the first words of a sentence may
  be in italics (names of species). One exception is a line that starts with
  the number of a subheading ("2.1.3 *Choice of the halls* We visited ...";
  `_level_cut`), where a paragraph may start: it is split where the font of
  the running text starts, if the text after it reads like a sentence (4
  words or more, half of them in small letters; not "2.6 *In vitro* Growth
  Rate") or the heading ends in a stop.
  After a number, the text may start in the heading's font ("*2.1. Mite
  sampling. Varroa destructor* was ...", a species in italics too); not if
  the letters in that font end in a stop or a colon themselves.
  A run-in heading over two lines (`_last_line_cut`: "**Growth of the
  seedlings in the**" / "**second year.** We saw ..."): its last line is
  split where the font of the line before ends. The line before has 30
  characters or more, stands right above, is no caption or one of its lines
  (`Line.of_caption`: right below the one before, so not the first line of
  the next column), does not end a sentence, and is not in the font in
  which most of the page's text starts its lines (`first_font`, by the length
  of the lines: a figure may have more labels than the text has lines; without this, the titles
  in a reference list were split from their journals in italics). The heading
  ends in a stop, a colon, a question mark or a dash, or is bold.
  The back-matter titles include "data availability", "code
  availability", "data sharing" (with "statement") and "open
  access" (the BMJ licence note, which otherwise ran on in the
  data statement), and other names of the statements:
  "Declaration of competing interest(s)", "(Potential) conflicting
  interests", "Conflict of interest disclosures", "Disclosure
  (statement)", "Financial support", "Funding/Support", "Sources of
  funding".
- A statement after the reference list (pdf_sections
  `back_matter_after_references`): a line in the references that
  starts with a back-matter title, alone or before a colon
  ("Competing interests: none", "Acknowledgments Funding: This work
  ..."), starts the back matter; a numbered reference entry after it
  ("13.Denov M, ...", `REFERENCE_ENTRY`) goes back to the reference
  list (a list in two columns beside the statements). Before, these
  statements stayed in the references, which the transparency
  profile does not read. Development PDFs (2023 sample): more funding
  statements found; TS check sets: one cell changed (a Covidence
  seat in an author-contributions note, now back matter).
- Page notes in the margin (pdf_layout `drop_margin_notes`): a line smaller than the running text, wholly
  above or below the page's running text (its lines of
  running-text size and 25+ characters, at least 3), that names a
  licence, copyright, DOI, link, received / accepted / published
  date, correspondence, e-mail or a page number (MARGIN_NOTE) is
  left out, unless it looks like a reference entry (REFERENCE_LIKE:
  a number first, "et al.", a year before ";", ":" or "("). A line
  whose only note word is a link, DOI, e-mail or "corresponding" is
  kept when it has words of a statement ("available", "request",
  "repository", "data", "code", "funded", "funding", "grants" ...: "Data are available
  at https://osf.io/..."); a licence, copyright, date or
  page number always makes it a note. Without the REFERENCE_LIKE
  test, reference entries under the last line of running text on a
  page were taken, and hits that came through citations were lost.
  Stress test: running text added by the PDF and Methods precision
  better on both halves; check sets: no cell changed, licence and
  DOI fragments gone from sentences.
- Artifacts in tagged PDFs (pdf_layout `drop_artifacts`): a PDF whose
  catalog says it is tagged (PdfDoc.tagged, FPDFCatalog_IsTagged) may
  mark running heads, footers and side banners ("Author manuscript;
  available in PMC ...") as /Artifact. page_lines records each line's
  share of letters in text objects so marked (Line.artifact). A line
  with ARTIFACT_LINE (90%) of its letters marked that lies wholly
  outside the page's running text (above, below, left or right of its
  lines of running-text size and 25+ characters) is left out. A marked
  line inside the running text is kept: some PDFs mark the statements
  of the back matter (competing interests, funding) as artifacts. A PDF
  with more than ARTIFACT_DOC (25%) of its letters marked is read
  without the marks (some mark most of their text). The structure tree
  of a tagged PDF is not used otherwise: its heading tags found fewer
  of the XML headings than the reader's own rules. Development PDFs
  (2023 sample): no cell changed; running text added by the PDF lower
  in some papers and higher in none.
- Letters that nobody sees (pdf_lines `hidden_chars`): white ones
  (`FILL_WHITE`), or ones with no colour (alpha 0), with nothing drawn
  under them. Some publishers line up the numbers of a table with white
  digits, and the text layer then has "4 (69.3)" for "4 (9.3)": a wrong
  number that looks right. Others leave notes of their software
  ("Vol.:(0123456789)"), or details of the article on the first page. The
  letters are left out of the lines (`without_hidden`). Something is
  drawn under a letter when its middle lies in the box of a filled path
  that is not white, a line of `HIDDEN_STROKE` (5) points or more, a
  picture or a shading, also inside a form (with the form's place on the
  page). A box counts whatever its shape or order, so white letters are
  kept when in doubt; but a text set in one go is left out when any of
  its letters stands on nothing. White letters with an outline in a colour
  (`OUTLINED`) are kept. The invisible text layer of a scanned
  page is kept. The letters of a page without white text are not looked
  at, which keeps this fast.

### Where they stand (`src/pdf_boxes.py`)

After everything else on the page has been read, so they change no text, no
table and no judgement. The box of a table with cells is always found
(`FloatFinder.find_table_boxes`: it goes into tables.csv). The rest, figures,
tables without lines and captions, only with `boxes` (`methodtrace parse`;
`FloatFinder.find_boxes`), since looking through the drawings takes time.
An error in either is one of the page's table errors, and its boxes are None.

- A table with cells: the lines that `find_grid` used, and the rules in them and
  up to one line above and under them (`with_rules`; in a table whose text runs up
  or down the page, those beside it on the page).
- A figure, and a table without lines (a picture): `drawings_of`. Drawings here
  are what can be seen on the page (`shapes`): forms, the pages within the page
  that many publishers use for a figure or for the whole page, are looked into, and
  paths without a colour or in white are left out. (`drawings`, which gives
  a figure its text, uses the objects of the page as they are.) They are joined when
  they touch; the frame or the ground of running text is none
  (`is_text_box`: long lines cover more than a quarter of it).
- The nearest drawing over the caption with nothing but empty space between
  them, or under it when more captions of the page have theirs there. Then, for
  the captions left: the other side, beside, and the first side with the drawing
  shifted sideways. A drawing around the caption is over it. Of two captions
  with the same drawing the nearer one has it, and a caption that has one takes
  no other. "Over" is seen from the caption: upright captions and those that run up or
  down the page are done one after the other.
- What stands between: running text, tables, other captions. `running_text`
  tells it from the words of a figure: lines nearly as wide as the page's others,
  and the shorter lines that go on above or under them.
- Then the other panels, each within three times the size of the text, or ten
  times when it has at least a tenth of the area of the largest one (`panel`), as
  long as the box around them holds nothing else.
- Then the names of axes and panels around it (`with_labels`), in the same way: not
  across a caption, its own included.
- `on_page` turns pdfium's points (from the bottom left corner of the
  sheet) into points from the top left corner of the page as shown, with
  `FPDF_PageToDevice`, so `/Rotate` and `/CropBox` are right.

### Where formulas stand (`src/pdf_equations.py`)

Only with `boxes`, like the figures, and after the pages have been read: no text, table or
judgement changes. An error is told in the notes on the reading. A PDF has no
formulas, only characters with their places, so they are found from what they are not:
running text. `find_equations` gets the lines of running text of each page (without
tables, figures and notes in the margin) and leaves running headers out.

- The columns are where the long lines of running text start and end
  (`columns`), looked for in the whole paper: a page full of formulas shows them badly.
- Lines are cut into pieces at wide spaces and jumps (`pieces`). Pieces with words
  that stand side by side are rows; those with three words or more, or that begin like
  a sentence at the left edge, are running text, with what stands in or beside them (`text_rows`).
  Rows are compared by the baselines of their characters (`char_origin`), not by their boxes, which are
  taller for some fonts.
- The other pieces that stand close together, without a row of text between them, are one
  block (`blocks`), cut between two numbers (`by_number`). A block is a formula
  (`equation`) when it has a number at the right end of its column, or a sign of a relation
  or a sum, and no words of a sentence; and when it has a number or an indent, or stands apart
  from the text above. No such signs: those of a P value, a limit or another value ("HR = 0.94").
- Pages without such a sign or number are left out at once (`may_have_one`).
- The box goes around the pieces, but not into the rows of text above and below.

`link` finds the sentences. The one before the formula has the last 30 letters (or
20, or 12) that stand before it, on its page or one beside it: those of the text above it in its
column; else, at the top of a column, those of the lines before it, first without other formulas, then
with them. `cited_numbers` reads "Eq. (3)", "Equations 1 and 2", "Eqs. (3)-(5)" and "(2.1)-(2.4)" in the
sentences; the letters of a number are capitals ("Eq. A1", not "equations in 2 models").

### Raised and lowered letters (`src/letter_marks.py`)

Also only with `boxes`. The text of the sentences does not change, since the rules look for "CO2". The
letters of the paper are collected a second time, each with how it stands, and the sentences are looked for
among them.

- `page_letters`: a letter of a PDF is raised or lowered when it is smaller than its line's
  letters (`SMALL`) and its baseline (`char_origin`) is higher or lower than that of the five letters of the line before it
  (`UP`, `DOWN`). Not of the whole line: one of pdfium's lines can hold two lines of the page. Letters hardly smaller,
  and signs, whose boxes may have any height, need a larger distance (`MORE_UP`, `MORE_DOWN`). A letter that touches
  a raised one and stands as high as it is raised too. A short line in smaller letters is compared with the line beside
  it, since pdfium starts a new line at some of them.
- `xml_letters` (`xml_text.py`): `<sup>`, `<sub>`, the scripts of MathML, and `^` and `_` in TeX, outside tables, figures
  and the reference list. Citations are not marked.
- `mark`: a sentence is looked for by its letters and digits, on its page and the next, after the sentence before; when a note or
  the end of a page stands in it, in pieces of 12 letters or more. Signs between the letters are compared one by one.

An error is told in the notes on the reading.

`raised_number` (pdf_lines) is not only for `parse`: pdfium gives a raised number after a lowered letter as a line of its own, which
looks like a page number. When it stands right at the end of the line before, in smaller digits, it is joined to it,
also near the edge of a page, unless that line is left out as a header or footer.

## Headings by font and the outline

- Headings by font (pdf_lines `line_style`): each line's font
  (first and last letter, pdfium font name, read at its full length;
  unknown if pdfium has none) and size; character boxes are put in
  order (left <= right, bottom <= top), and a character without a
  box takes the one before it. The size is the middle height of the
  letters. For some letters of a font pdfium gives the height of their ink, not
  that of the font (i, s, c and o in a heading font of BMJ journals): "Discussion",
  with many of them, was 7.4 high and "Results" 11.9. In a line of one
  font and one size they are left out if all its other letters, two or more, have
  one larger height (`line_size`). Without these conditions lines with
  formulas changed too. Running-text
  style = most characters in long lines of running-text size.
  Used only if >= 2 headings known for another reason (`STYLED_HEADINGS`) are in another
  style (`heading_style`): lines named like a body part, or titles of the outline, or
  top-level headings of the numbering (`numbered_chain`), for papers whose sections have names
  of their own. Then a running-text-style line is not
  a heading if it is a top-level numbered line that is not a part
  name (a list item) or a guessed heading of >= 6 words
  (`PLAIN_HEADING_WORDS`); shorter lines keep the old rules (some
  papers set subheadings in the running-text font). Two or three
  heading lines in the same style are joined (`join_heading_lines`:
  capitals, a first line ending with "of" etc., or a second line
  starting small; < 100 characters, so numbered_heading still
  accepts it; a part name as second line only after a first line
  that runs on: "... AND" / "SUMMARY"). "Summary" inside the body
  keeps the part. Part-heading style checked per paper
  (`part_heading_lines`): the style shared by headings of >= 3
  different parts on >= 2 pages (only styles used on >= 2 pages
  compete: the labels of a structured abstract on one page, naming
  four parts, no longer win over the part headings and leave the
  paper without a part style); a
  part name in another style is a
  subsection (part unchanged) if a part-style heading comes before
  it and the same part's part-style heading after it. Fonts differ
  a lot between papers: a looser form lost Methods hits. In the
  abstract, or on page 1 before any part, a part name with the same
  part's part-style heading after it is a label of a structured
  abstract: part abstract (on
  the check sets no cell changed, 17 abstract rows left out of
  Methods).
- The look of a heading (`heading_look`: font, size, all capitals or
  not). `heading_looks` collects the looks in which the paper sets part
  names and numbered headings after page 1, when lines in that look
  seldom end a sentence (`TEXT_SHARE`). They are used to join a heading
  that fills its line with its next line (`join_wrapped_headings`, see
  below), and to tell a top-level heading from a subheading: a heading in the look of
  the one that started the part ends it, unless headings with other names
  stand in this look inside the Methods or Results (`nested_looks`: then
  the look says nothing about the levels).
- A heading over several lines (`heading_goes_on`): both lines have the
  same style, and the first word of the second line would not have fitted
  in the first one (`line_room`). The first line is in a look of the
  paper's headings; or, for a subheading in a look that no part name
  shows, it is a title after page 1, not smaller than the running text,
  that reaches the edge of its column, with running text right after the
  second line. The second line may start a paragraph ("3.5. Work and" /
  "**Engagement.** Nurses said ..."), if the first one reaches the edge of
  the column. A numbered or lettered line ("A. Reading rooms"), a caption,
  and a line in small letters after one in capitals start anew. Without
  the condition on the running text, affiliations and words of figures
  became headings.
- A heading of two to four lines in one look (`heading_block`), also in a
  look that no other heading of the paper has: after page 1, every line
  but the last one filled up to the edge of the column, no line with a
  finished sentence, a number or a part name of its own, no address, and
  the running text right after it. At least 85% of its signs are letters
  and its words have 3.5 letters or more on average (not a formula).
- A heading of two to four lines by the space on the page
  (`spaced_heading`). The distance of a line from the one before it
  (pdf_lines `space_above`, from baseline to baseline) shows which lines
  belong together: the lines of a heading stand as close as those of a
  paragraph (at most `LINES_APART` = 1.5 letter heights), with at least
  `SPACE_OVER` = 0.25 letter heights more over the first one, or it is the
  first of its column. So, unlike in `heading_block`, a line need not be
  filled and another heading may stand right above. The lines are in one
  look that is not the running text's, or larger than it with a name in
  italics. They may be a little smaller than the running text, down to
  `SMALL_HEADING` = 0.8 of it (fonts without serifs often are), in another
  font family than the text after them and without the end of a sentence or
  a "[" inside: indented quotations look like that. The text after them may be a little smaller and in another font
  (`prose_follows`). They are two headings when the first word of the next
  line would have fitted and starts like a heading of its own, or when the
  whole line would have fitted (`starts_anew`). On page 1 only with a
  number. Not where the edge of the column does not show: lines set in the
  middle of the page may be two headings. Nor in a paper without a line of
  30 characters, where the size of the running text is not known.
- A heading of one line by the space over it (`spaced_line`): at least
  `HEADING_SPACE` = 1.6 letter heights below the line before, or the first of
  its column, in a look of its own and not smaller than the running text,
  with running text after it. It may be one word, fill its line, or stand
  inside a sentence that goes on after a figure or a box; there it must be
  larger than the text or bold, or the line before is not filled. After page
  1 and after the first part has started. Not names with "et al", values
  with "%", the issue of a journal ("19(2)"), addresses, or lines without a
  word of four letters.
- A heading alone on its line (`stands_alone`), also one of many words
  or with a name we do not know: after page 1 and before the reference
  list, in another style than the running text and not smaller, on a line
  that it does not fill, with running text that starts with a capital
  letter, or a name such as "mTOR", after it. Bold letters may measure a little smaller
  (`heading_size`: the height is that of the font's box).
- Two more joins of a heading's lines, both only with running text after
  the last line: larger letters than the running text in both lines, one
  of them partly in another font (`larger_goes_on`), and a second line in
  the same letters that starts with a small one (`small_letter_goes_on`).
  A line that is a part name is never joined to the line before.
- A line that goes on beside the line before it (pdf_lines `beside`:
  pdfium starts a new line after a raised or lowered character, "m6" /
  "A") is joined to it, with a space only if there is one on the page; a
  plain line with such a rest is no heading.
- Headings in the look of the paper's part headings
  (`top_level_look`): when subheadings are set in another look (at least
  `LOWER_HEADINGS`), a heading in it with a name we do not know ("Related
  towns") starts a part of its own ("other") and does not stay in the
  part before. A paper with fewer than three part headings in one style
  shows its look with two (`LEVEL_PARTS`). Run-in headings in the body
  ("Sample. We asked ...") count as subheadings too, unless a heading we do
  not know stands under Methods, Results or Discussion in the look of the
  parts: then that look does not tell the levels apart. A paper without
  subheadings can still have chapters named by their topic
  (`chapters_by_topic`: "Sources and methods", "Halls of the north",
  "Halls of the south", ..., "Conclusion"): at least `TOPIC_HEADINGS` (3)
  headings we do not know between its Methods and its Conclusion, all in
  one look, and no heading for Results or Discussion anywhere. Without
  the Conclusion the headings stay in the Methods: in a study protocol
  they are the parts of the Methods. Tried and left out: the same for
  every paper without subheadings (protocols lost their Methods).
- Part headings with a colon on lines of their own ("Results:",
  `drop_colons`), only if no part heading of the paper goes without and
  they stand on more than one page (else they are the labels of an
  abstract). A square before a part heading, or before a larger line in
  capitals ("■ THEORETICAL FRAMEWORK"), is left out, and so are the
  brackets around the number of such a heading, "(2) METHODS"
  (`drop_heading_mark`).
- A rule drawn with characters (ten or more dashes or low lines in a row)
  at the end of a line is no text (`DRAWN_RULE`).
- A run-in heading that fills its line, so that the text starts on the
  next one, is a heading when the paper has others like it. Longer run-in
  headings are split also right under a heading, and up to 15% of the
  letters may be in another font (`HEAD_SHARE`: joined letters, raised
  numbers). One that is too long for `is_heading` (over 60 characters or
  8 words) is a heading in the body of the paper when two other run-in
  headings are set like it.
- A heading may start with a small letter in a name such as "mTOR" or
  "circRNA" (up to four small letters; `small_start`), if the line has three words of three letters
  or more (not a formula or a unit).
- "Abstract:" after page 1 is the abstract's heading when no part has
  started (a title page stands before it).
- Acknowledgements and other back matter in small print and one font
  after the discussion ("Acknowledgements: We thank ...") start the back
  matter; "Abbreviations: ..." does not, it may be a note on the page.
- The style of a line comes from its first and last letters
  (`line_font`). If their fonts differ, Greek letters and small, raised or
  lowered ones are left out ("Expression of TGF-β" ends in a symbol
  font). A font's subset mark ("ABCDEF+") is left out as well.
- A line of its own that ends in "?", in another style than the text
  around it, is a heading, after page 1 and before the reference list
  (after it stand the questions a reviewer answers). A line in a
  heading's look that ends in a full stop is not: tried, and it changed
  nothing.
- Part names after a number that does not fit the count ("7.
  Discussion") or a Roman number ("IV. Discussion") are headings too
  (`COUNTED`).
- The words before a formula ("We can write", then "V(t) = 2a + b" alone on the next line:
  `before_formula`) are no heading, unless they have a number, a name that headings have, or letters
  larger than the running text. They stay in the sentence.
- Lines set like headings that are none (`no_heading`); each becomes a
  row of its own, without a section. By what they say: an ORCID, web or
  e-mail address (`ADDRESS`), and the dates of the paper (`DATE_LINE`:
  "Received 12 December 2022"; the word needs a digit and a year or a
  month after it). What journals print (`JOURNAL_LINE`: "Contents lists
  available at ...", "Check for updates", an ISSN, year, volume and pages,
  "Figure 2 continued on next page"), and on page 1 the type of the
  article (`ARTICLE_TYPE`: "Research Article"). A formula (`is_formula`: a
  sign such as "=" and at most two words of four letters, or a number such
  as "(3)" at the end and at most one; or a "+", minus or "<" after a
  space at the end, or a bracket or "+" and no word of three letters,
  "C(t)"; "(n = 40)" is taken out first). A
  part of a sentence or of a table (`cut_from_text`): more brackets open
  than close, a comma or a slash at the end, two sentences, or two numbers
  at the end. In a section named abbreviations, nomenclature or
  glossary: a short form with its meaning ("HSL homoserine lactone"), and,
  if the section is not in the back matter, a line in the look of the
  running text. On page 1 before any part: everything above the
  heading of the abstract or the introduction (`title_page_end`: title,
  authors, article kind), except names of parts and numbered headings.
  When page 1 has neither heading, nothing is taken away. Limit: in a
  paper whose text starts in front of its abstract, the headings in
  between are lost (rare in the development papers).
- The roles in the statement of contributions (`is_role`: "Data
  curation:", "Acquisition of data:") are no headings: the statement goes
  on in them, and a role stays in one row with its names. Only in the back
  matter, in a section named contributions, contributors or CRediT; other
  headings there ("Funding") start a section as elsewhere.
- Notes of the title page inside the text of page 1
  (`title_page_notes`, `notes_to_title_page`): addresses, correspondence,
  dates and the licence stand at the foot of the page or beside the text,
  so the PDF may have them in the middle of a sentence of the abstract or
  the introduction. Lines in small print that read like such a note
  (`ADDRESS_NOTE`, `TITLE_PAGE_NOTE`), up to three lines before them and
  the lines after them in the same size are moved to the end of the title
  page, and the sentence goes on. A statement in small print ("Funding:
  ...") stays where it is with all its lines. Where the abstract itself is
  in the same small print, a line must come after a full stop, stand before
  another such line, or start with the word that makes it a note.
- The title of a box or of another list with bullets (`heads_bullets`:
  "Key messages"): a line in letters of its own right before a line with a
  bullet, also inside a sentence, since a box may stand there. It sets the
  section and never the part: a box is text of the part around it.
- A numbered subheading that ends in a full stop or a question mark
  (`numbered_with_stop`: "2.3. Sample collection."), in letters of its own
  and with running text or its own first subheading ("2.3.1. Water.") after
  it.
- The PDF's outline (bookmarks, `outline_titles`), when it has
  one: a line equal to an outline title (letters and digits), on
  that title's page if known, and not in the running-text style, is
  a heading even if the line before did
  not end a sentence (a heading stored between the lines of a
  paragraph: "Methods/design"). Its part follows the usual rules.
  On the check sets 2 cells
  (pdf_e26 38 -> 39: a heading now found as in the XML, which
  gives the same use error; one unannotated paper now has its
  Methods), 34 rows, mostly headings no longer glued to
  sentences. About two thirds of the check-set PDFs have an
  outline. A numbered title or line ("2.1 Study design") is matched
  with its number and without it.

## Reading options (`pdf_reading`)

The profile key `pdf_reading` (profile_options.PDF_READING, checked by
matcher.load_profile) turns ways of reading on or off.
`captionless_tables` and `heading_numbers` are on unless the profile
sets them to false (`PDF_READING_ON`, `reading_option`): both moved
the text closer to the XML of the same papers. XY-cut reading order,
superscripts and citations from internal links are off by default: they
fixed nothing on the check sets (reading order was tried again later:
about as many papers better as worse).

- Tables without a caption (`pdf_reading.captionless_tables`,
  pdf_tables `ruled_tables`): from page 2, two or more horizontal
  rules, each at least 30% of the width of the page's text
  (`RULED_WIDTH`; the span of the lines not taken by captioned
  floats), with >= 3 such lines between the top and the bottom
  rule, at most 30% of them prose, < 30% reference-like
  (`REFERENCE_LINE`) and no "Box N" line. Rules belong together when they lie over
  each other, and a line is between them when more than half of its width is: a table in
  one column of the page is read without the other column. The table runs down from
  rule to rule and ends at a band of prose or at an empty band
  between rules more than 4 points apart (`RULED_DOUBLE`: rules
  closer than that are one double rule). Its grid needs >= 2
  columns and >= 2 body rows and must not be two text columns (2
  columns, median cell >= 40 characters). A table is set in one letter
  size: not when the share of its lines in small print lies between the
  bounds of `RULED_MIXED` (rules around a figure or a list and the
  running text next to it). Not a box with "Abstract" on a line
  (`ABSTRACT_LINE`) or with a back-matter statement (`is_statement`).
  Not text in small print, such as the funding and the interests of the authors on the
  last page (`is_text_between_rules`): when 55% of the lines (`RULED_TEXT`) are in one piece,
  start at the left end, cover two thirds of the width (`RULED_ACROSS`) and have four words of
  letters (`ACROSS_WORDS`). The lines of a table are in pieces or stand in one of its columns.
  If the page also has one caption without a table, the two are one
  table ("(Continued)" printed as the last line of the file). Label: a first line that
  starts with "Table N" (a caption the caption rules missed, such as
  "Table 2 (continued)") is the label; else "Table N (continued)" at
  the top of a page after a table that was the last float of the
  page before (the header is carried over by continue_table); else
  "Table (no caption, page N)". Other tables may stand under the
  continued part, but not a figure: what stands over the caption of a
  figure may be the figure. A table with its caption under it ends there
  and is not continued. "(Table 1 continues on next page)" (`GOES_ON`; also "eTable 1") ends a
  table as a rule does, and names a part without a caption: it gets the label
  and the caption of that table from a later page (`name_parts`; the Lancet
  journals print the caption under the last part). In such a
  part a row of headings right over the top rule belongs to the table
  (`headings_over`) when it is in letters of the same size and has two pieces or
  more; for all tables this took references and labels over the rules of other
  things. A number alone inside the page that repeats from page to page
  (`number_cell`) is a cell of a table found without it, but does not make one:
  the numbers at the axes of a figure repeat too.
- A table over several pages with its caption under the last part
  (Cureus, Scientific Reports): the parts before have no caption. When a
  page ends with such a part and the next page starts with rows and their
  caption, or with the caption alone, the part gets that caption, and so
  do the parts on the pages before that go from the top to the end of
  their page (read_layout `begun`, `caption_of`).
  With the option off, `ruled_tables` still runs on a page whose page
  before ended with a table labelled "Table N" (read_layout
  `continuation`), and keeps only a table at the top of the page
  (no running text above it): the continued part of a long table,
  labelled "Table N (continued)", leaves the running text.
  Known false tables: a flow diagram drawn with rules, a BMC
  "Additional file" block.
- Table parts found by letter size (always on; `small_block`): nine in
  ten lines of a table are set smaller than the running text. A block
  runs from a height on the page down to the first line of running
  text, caption, heading or statement, by position and not by the order
  of the file. It counts when 90% of its letters are smaller than the
  running text (`SMALL_SHARE`), it has at least 3 lines, less than 30%
  of them reference-like, and its cells make a grid (`block_grid`,
  `is_grid`; not by close columns alone, since the numbers of a reference
  list stand close before its text). Used twice:
  - at the top of the page after a table "Table N" that is the last
    thing on its page (`text_after`: no running text or heading below it
    or in a column to its right): the block is "Table N (continued)", with or
    without rules. Without the `text_after` condition, reference lists
    in small print after the back matter were taken as tables. It
    also misses a table set at the top of its page over running text
    that goes on at the top of the next page (Scientific Reports);
  - under a caption without rows, when the file gives the rows
    elsewhere (before the caption): the block below the caption is the
    table. Tried before the rows above the caption (`lines_above`).
- Tables on a page turned sideways (`sideways_block`): the caption can
  be the last line of the page in the file. When a sideways caption has
  no table, all lines that run the same way and lie below it, seen along
  the text, are its table, up to the next caption; also when it has rows
  that make a grid but fewer lines than these (then small print below the
  caption and rows above it are not tried first). A page with most lines turned
  and no caption among them is the next part of the table before it
  (`sideways_page`). "(Continued)" and
  "(Continued on the next page)" (`CONTINUES`) are no cells.
- Numbered headings for the whole paper
  (`pdf_reading.heading_numbers`, `numbered_chain`): candidates = numbered lines (`chain_candidate`: the
  numbered_heading tests without the order; a top-level number
  with only a space and a title that is not a common or
  methods-like name is weak: <= 8 words, no comma, cannot start a
  chain, unless it is set in a font of its own and larger than the running
  text: `larger_letters`) before the reference list; an entry of a reference list, with
  "et al." or two authors with initials (`is_entry`; two names, not "Phase I, Phase II"), is none (quotation
  marks are no sign: headings have them too); a line whose number is its
  page and whose title comes back with other numbers is a running
  footer, and so is a numbered heading with the page's number after it that
  also stands without it; a top-level running-text-style line is left out as
  before. Score: 1 per heading, +0.5 for a common or methods-like
  name, minus 0.4 per skipped heading (`chain_step`: 2.2 after
  2.1.4 skips none, 3.4.1 after 3.3 skips one; at most 2 per
  step), a chain not starting at 1 pays for the numbers before
  it. The chain needs >= 2 headings and one named heading, or
  `UNNAMED_CHAIN` (4) top-level ones in one look and larger than the running
  text (`one_look`), else
  the paper keeps the line-by-line rule (and its numbered lists
  of subsections). A line repeating a chosen heading on the same
  page is a heading too; a numbered common name off the chain is
  still taken.
  Tuning numbers.
- Reading order by XY-cut (`pdf_reading.reading_order`,
  pdf_layout `xy_order`): applied to the kept lines
  of each page (after floats are taken out). Top and bottom bands
  of <= 3 lines set apart by a gap of 0.5 x the median line size
  are not cut: the top band goes first and the bottom band last,
  each in pdfium's order, wherever pdfium put them (a heading at
  the top of a page is not a header; nor are the first lines of the right column when they
  stand less than 1.5 x the size higher, `XY_TOP_GAP`, and start where its next line does, `starts_column`). A region is cut down at its
  widest gap between columns (>= 0.5 x size, no line crossing;
  always preferred), else across at its widest row gap (>= 0.2 x
  size) next to a wide line (>= 60% of the region), else the
  widest; turned lines go last. With it on, against off: annotated
  PDF sets disagreements 39 / 27 -> 39 / 28 (one new FP from a
  page-1 licence block moving), unannotated 4 cells (2 lost: a
  reference list under both columns read before the end of the
  right column; page-1 BMJ sidebar), 2 gained. Known limits: a
  full-width block under two columns with the gutter running
  through it; sidebars. Tuning numbers. A gutter-first order was
  tried and not kept: find the page's widest gap
  between columns that only wide lines cross, read each band
  between lines across it left column then right. It lost the
  Methods heading of an annotated paper (a page with a box) and
  changed more cells than XY-cut; neither beats pdfium's order on
  the check sets, so both stay off.
  One kind of page is read by XY-cut without the option: one whose right
  column comes before the left one in the file (`right_first`; some tagged
  PDFs have single pages like this). Of each line of the left column with
  each one of the right column, weighted by their letters, `RIGHT_FIRST`
  (90%) are the wrong way round, both columns have `COLUMN_LINES` (8)
  lines or more, and at most `ACROSS` (10%) of the lines of the page
  stand across the middle: title pages, pages of three columns and
  pages with formulas between the columns keep their order.
  On other pages one block may be moved (`late_block_first`): many first pages have the abstract, over
  both columns, after the text of the columns in the file. A run of lines that all stand above those
  before it, `STORED_LATE` (3) or more of them over the middle of the page, goes before the lines under it, when these
  are in both columns (`OVER_LINES`, 4, in each) and fewer than 3 of them over the middle; if the right column
  is first there, the two are put in order too. To read all pages with jumps in the order of the file by
  XY-cut was tried and dropped: it mixed side notes ("Received ...") into the abstract.
- Powers of ten (pdf_lines `with_powers`, always on; text and tables): pdfium gives
  "5 × 10⁵" as "5 × 105". After a 10 (sentences `TEN`: not "110", "0.10",
  "CD10" or "IL-10") one to three digits, with or without a sign, are an
  exponent when each stands >= `POWER_RAISE` (0.12) x the height of the 10
  above it, but not more than that height (by the characters' origins), the digits are <= `SUP_HEIGHT`
  (0.85) x as tall, and each follows close on the one before. A "^" with no
  index and no width is put before it, so the text, the cells and the
  sentences all have "10^5", and a minus or dash becomes "-". A sign raised
  alone counts after a "×". Raised digits before a raised comma, semicolon, bracket
  or further number are citations. Where pdfium starts a new line at the
  exponent, it goes back to the line of its 10 (`join_powers`). The
  cells of a tagged table take the "^", which has no tag, from the character before (at the start of a line: from the one after).
  Raised characters of their own ("10⁻⁵", up to three digits, not "10¹,²") get the same form in
  sentences `plain_letters`, for PDF and XML.
- Raised numbers in table cells (pdf_lines `with_raised_numbers`, called by `table_cells` and for tagged tables): the same
  distances (`POWER_RAISE`, `SUP_HEIGHT`) after any digit or "%": "4^1", "12%^3", "2011^134", also where pdfium starts a
  line at the raised number (not when the line before runs in another direction). Not after a 10, which `with_powers` has judged. The lines of the running text do not change.
  The "^" has no size and does not count for the bottom and top of a piece (`Line.fragments`), so columns and rows are
  found as without it. (Setting the raised characters down to the line of the number was tried: tables whose cells are set in the
  middle of their rows came out worse.)
- Superscripts (`pdf_reading.superscripts`, pdf_lines
  `superscript_text`): a digit whose loose box
  starts >= 0.25 x the line's median letter height above the
  letters' median bottom and is <= 0.85 x that height tall is
  written as a superscript digit (one character for one). Running
  text only (not floats). run.run gives the matcher the sentences
  with superscripts as plain digits (citations.PLAIN_DIGITS), so
  item patterns ("studies18" in Other cited criteria) and hits are
  as without it; values see the superscripts (Python's \d does not
  match them). So the `sentence` of hits.csv has plain digits,
  while that of --sentences and values.csv keeps the superscripts
  ("I2" against "I²"); offsets are the same in both (one
  character for one). sentences SUPERSCRIPT also takes superscript groups
  with a space between ("1).²⁴ ²⁵ The"). With it on: no cell
  changed on the PDF check sets; rows in 25 papers, mostly
  sentences split right after spaced superscript citations. Greek
  letters checked: κ, μ, χ right; TeX maths fonts without a
  Unicode map (TeX-matha, TeX_CM_Maths_Symbols, about 70
  characters in the check-set PDFs) give wrong characters.
- Citations from internal links (`pdf_reading.link_citations`,
  `src/pdf_links.py`). read_links: every link with
  a destination (direct, by name or a GoTo action), the characters
  whose centre is in its box (boxes stored upside down are turned
  round) with 30 characters around them, the destination's name
  (an address shared by two names gives no name), page and point
  (x, y; often missing: a destination may be a whole page).
  resolve_targets uses only links to pages of the reference list
  (part references) and never a link with no page (dest_page 0). Numbered list (citations.numbered_entries and
  most link texts are numbers): each name gives its number, the
  last number after cite / ref / bib / CR / CIT / R / B ("link_CR12",
  "...indd:R7:1961"; a single R or B only with no letter before
  it: "chapter3" has no number); when fewer than LINK_AGREEMENT of
  those numbers agree with the link texts (ids one or two off the
  entries' numbers), the entries at the points are tried as below.
  Otherwise a destination with a point gives
  the entry starting at the nearest line at or just below it in
  its column (x - 15 to x + 40), up to the next entry that is a
  destination or 8 lines. Check (LINK_AGREEMENT 0.8): the share
  of checkable links that agree with their text (the name's number
  in the link's numbers; or a capitalised word of the link in the
  entry's first 40 characters, case left out ("THOMAS J"), and its
  year in the entry); below
  it, the paper's links are not used. place_links finds each link
  in the running text of its page and the page before by its text
  with 12 (else 6) letters and digits on each side; found twice or
  not at all: left out. The sentence gets link_cites (name, the
  citation as the sentence has it, offset: brackets around the
  link's letters and digits included where the sentence has them,
  so offset + length is the citation's end) and link_targets; citations.py adds a row (rule
  `pdf_link:N` or `pdf_link:NAME`) when the number patterns and
  XML ids found none. On the PDF check sets (194): 157 papers
  have links, 143 pass the check (141 numbered, 2 author-year), 93%
  of their links found in the text; sentences unchanged, 2 new
  rows, no cell changed. Rejected by the check: destinations
  pointing one entry too high (PMC4873062), link years without a
  point. The links are read from the paper's shared `PdfDoc`, so the
  pages are not opened again. Tried and not kept: naming a
  destination that has no name by its point, so links written
  straight to a place could be used (a few check PDFs have such
  links): no row changed, and the links of one more paper failed
  the check.

## Other rules

- Lists without full stops (`list_break`): a list item ("2.", a
  bullet) or a capitalised line after an item starts a new
  sentence if its first word would have fitted at the end of the
  line before (pdf_lines `line_room`: room = the right edge of
  lines starting near the same left edge, upper quartile, minus
  the line's end and one line height; lead = first word's width).
- Characters are matched to pdfium's page text as UTF-16 units (a
  character outside the BMP is two), with a bounded look-ahead, so
  one odd character cannot shift the boxes of the rest of a page.
- A table of contents line ("Figure 1 ......", "……") does not
  cite a figure (matcher `cited_floats`). A caption's own label
  ("Figure 2", "Figure A1") decides whether it is kept.
- A paper without an "Introduction" heading
  (`mark_unheaded_introduction`): if it has a methods part somewhere
  and no introduction part, the "unknown" sentences before the first
  body part (title, authors, an abstract without a heading, the
  introduction) become "introduction", so they are not searched as
  if they could be the Methods. Without a Methods heading the text
  stays "unknown" (it may be a Methods section with another name),
  except the text between the abstract and the first heading after it
  (`after_abstract`). The XML reader does the same.
- An abstract without an "Abstract" heading (`mark_unheaded_abstract`):
  on page 1, before any part, two or more different labels at the
  start of sentences ("Background.", "Methods:") make part abstract
  from the first label to at most 3 sentences after the last one
  (an introduction without a heading may follow), stopping at a
  heading, "Keywords" or the end of the page.
- The same for an abstract that was read as another part
  (`mark_structured_abstract`; "BACKGROUND:" as the introduction): three
  or more different labels with a colon on page 1, a methods or results
  label among them.
- Letter size on page 1 (`SIZED_LINE`, `close_size`): before any part,
  a line of 15 letters or more in another size than the line before
  (more than 6%) starts a new sentence, so the title, the authors and the
  abstract are not read as one. The size stays on the row until the
  abstract is marked. The space between lines is no such sign (it also
  changes inside abstracts), nor the font (italic words).
- An abstract with no heading and no labels (`mark_plain_abstract`), only
  in a paper where no abstract was found, on page 1. Either the text
  after the word "Abstract" inside a line, up to the keywords, the
  introduction or a heading numbered 1 (`abstract_from_word`). Or the
  first block of one letter size with at least 3 full sentences
  (`abstract_from_block`) that is followed by one of these, or that has
  another size than the running text and stands before it. Another
  heading ("Case report") is no sign of an abstract: letters and
  editorials start with text and such a heading. Never more than 600
  words, or 700 after the word "Abstract", where the back matter in the
  column beside it may end it too.
- An abstract with a heading but nothing that ends it: it ends where the
  letters change to the size of the running text, on page 1 or 2. In the
  same size (`text_after_abstract`) it ends where the font of all its lines
  changes to that of the running text, or at a drop capital right after a
  note of the title page; the next three lines must be running text too.
- A short introduction (`INTRODUCTION_WORDS`) after the Methods, Results
  or Discussion is a label in a figure ("Background"): the text before
  the Methods is still the introduction.
- An abstract set as a block of its own on page 1 (`abstract_block`): the
  longest run of lines in one letter size, in another size or font than
  the running text, that reads as text (60 to 600 words, most of them
  starting with a small letter: no names, affiliations or keywords). The
  paper is read without the block, and the block is put before it
  (`mark_parts`), so an abstract beside or between the lines of the
  introduction is not mixed with it.
- Notes at the foot of the first two pages (`FOOT_NOTE`,
  `INTERESTS_NOTE`): a line in small print that starts like a statement
  ("Supported by ...", "The authors ...", "One or more of the authors has
  declared ... conflict of interest") is back matter, and the running
  text goes on after it. "Keywords: ..." among them starts the keywords
  (`KEYWORDS_LINE`), and a list of abbreviations on page 1 ends where the
  running text goes on.
- Pages with a figure and no reference after the reference list, and such
  pages after one (`legend_pages`): their text is the figure's legend. Up to
  two lines may look like references. When the list goes on after the
  figure, a page with a numbered entry is the end of the list.
- The end of the abstract (`end_abstract`): when no heading after it has
  a known name, the abstract would go on into the paper. It ends at the
  first heading after its keywords, or, when it reaches a third page
  (`ABSTRACT_PAGES`), at the last heading before that page; the text
  after it is part other. Back matter, keywords and tables between its
  lines do not end it, and a second abstract further on is left alone.
  Tried and not used: labels with a period, or alone on their line, in
  `mark_structured_abstract` (no paper read differently), and up to 8
  sentences after a "Conclusions" label (more text of the introduction
  than of the abstract came in).
- Statements set as running text under another heading of the back
  matter (`split_statements`; Science journals: "Acknowledgments ...
  Data, code, and materials availability: All data ..."): a sentence
  that starts with a back-matter name and a colon starts a section with
  that name.
- Table text inside the running text (`mark_table_text`): a sentence
  that starts like a table row (two numbers or "-" cells and a
  capital abbreviation in the first six words, no small-letter word
  in the first four; a dash right after the first word is a
  separator) or "Table N (continued)" + column headings goes to
  tables_figures, section "Table text (PDF)". Numbered headings are
  never moved; after a row read as a heading, the next sentences
  get back the section before it. Narrow on purpose; many table
  rows are still read as text.
