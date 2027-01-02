# Tables and values

Table cells (both readers), matching in tables, and numbers taken out
of the text and tables.

- An error of the tool in making the cells of a table does not lose the
  paper. The table then has no cells (or those from its positions, when only
  the tags fail), its `table_check` is "an error of the tool while reading it
  (TypeError)", and its lines stay text of the table. When the tables of a
  PDF page cannot be looked for at all, the page's text is read as running
  text. The paper has a note in papers.csv in any case
  ([outputs.md](outputs.md)); `--stop-on-error` stops at the error
  (`pdf_tables.Sheet.attempt`, `pdf_layout.read_layout`,
  `pdf_text.table_rows`, `xml_text.XmlReader`).
- Table cells (`src/table_grid.py`, `src/table_columns.py`,
  `src/table_rows.py` and `src/table_heads.py`, standard library only):
  - XML (`xml_text.table_cells_xml`): the cells of each `<table>` in a
    `<table-wrap>`, colspan / rowspan expanded (colspan at most 1000,
    as in HTML; rowspan at most the rows left; a cell given once, at
    its first row and column; a row-spanning first-column cell is the
    label of every row it spans); header = rows in `<thead>`, or rows
    of `<th>` only when there is no `<thead>`. A table that marks no
    header at all: the first row (or the one under a title over all
    columns) is the header when it has texts in more than half of the
    columns, none of them a value, and most columns after the first hold
    mostly values under it (`first_rows_as_header`); under a heading over
    several columns the next row too, by the same signs. So a list of
    texts keeps its first row as body. `join_indent` (XML and PDF, also tagged): many
    XML tables write the indent of a label as an empty first column, with
    "Sex" over both columns and "Male" in the second. The two become one,
    unless a row has a text in each (also in the second row of a label
    over two), a label stands beside several rows,
    the second column has a heading of its own or mostly values, or no
    column follows. Ages ("18-44") look like values: with two names or
    more among them and cells right of nearly all of them they are labels
    (`labels_with_ages`). `label_cells` adds the
    column heading (header cells over the column, top to bottom,
    " / ") and the row label (first column), for XML and PDF alike. A
    row with cells in two or more other columns but none in the first
    takes the label of the row above, unless that row is a label alone
    (a group row): the first cell of a group stands for its rows, with
    a rowspan or without (many XML tables leave the cells empty). Under a
    group row, a text in the second column that is no value is the label
    of the cells after it. In a PDF, the name of a group can stand in the
    middle of the table, over another column than the first; it is put into
    the first (`_name_in_the_middle`): a text alone in its row, no value,
    within `MIDDLE` (one text height) of the middle of the table, and not
    set at the left edge or the middle of its column as the other cells are.
    The names that a row stands under are in
    `row_group` (`row_groups`; "Sex" for "Male"; joined with " / "), apart from
    the row label, so that nothing that reads the label changes. They are the
    labels above it that start further left (`GROUP_INDENT`; from the
    positions in a PDF, from fixed spaces, the style of the cell or an empty
    first columns in XML: one step for each), and the last title: a row with a label alone and no
    indented row below it. The level that others are compared with
    ("Never (ref)", "<40": `REFERENCE_LEVEL`) often has no values and is no
    title. Nor is a label over rows that have no label but a level in the second
    column and values ("Sex", under it and further right "Male"): it is the name of
    these rows only, which stand under it and its own title. All rows
    beside a label over several rows have its names. A title holds until the next one: a table that indents nothing does
    not show where a block ends. Taking the label above for PDFs only was tried
    and left out: as many tables better as worse, because the XML left
    the label empty.
  - PDF (`pdf_tables.table_cells` -> `table_grid.build`): pdfium gives a
    table's text in its own order (often cell by cell down a row), so
    the grid is rebuilt from positions. Pieces = blocks of each table
    line (`Line.fragments(TABLE_GAP, table=True)`: a gap > 0.6 height
    splits, without the justified-text test, and a jump back to the left
    starts a new piece, but the gap right after a bullet does not split;
    characters over `TALL` (1.3) x its usual height
    do not count for its bottom and top, since the box of a symbol from
    another font can be almost twice as tall as the letters'; medians
    over all characters were tried and changed the row gaps of tables
    of long cells). A table whose lines are turned (landscape page;
    `Line.angle` from pdfium, clockwise) is turned first, with its
    rules; lines turned another way (a page footer) are dropped. Rules =
    thin long paths, segments at one height joined. Many journals draw a
    rule in short strokes, one for each cell: strokes of `STROKE` (4) to
    `MIN_DRAWING` (30) points that touch each other or a longer line
    (`STROKE_GAP`) at one height (`SAME_LEVEL`) are one line (`joined_strokes`), kept from `SIDE` (8)
    points on, the side of a cell. A stroke in the colour of the coloured
    box that it touches is the edge of this box and no line. Notes = last lines
    across >= 60% of the table and >= 2 columns; a short last line of
    one piece that starts where such a line above it starts ends that
    note ("deviation."). Before that, `split_notes` takes away the last
    lines of one block under the rule that closes the table (a rule over
    `FULL_RULE` of the width, more than one row below the next rule; a
    table with a rule under every row has no such rule; nor is it the
    rule under the header, when another lies under the last line and
    fewer lines lie above than below), and last lines
    in letters <= 94% of the table's (`NOTE_SIZE`); not a line whose
    words are mostly values, and not lines side by side (cells). A line
    that starts as a note does (`NOTE_START`: "Note.", "Abbreviations",
    "Values are mean", "* P <", "CI, confidence interval") and stands
    alone at the left edge of the table is the first note also without a
    rule or smaller letters. So is one that starts with the mark of a note: a
    sign or a letter from a to h before a capitalised word (`MARKED_NOTE`: "a Data were",
    "a, b These", "*1 Asked"; not "o", a bullet), or a small letter or a
    number set higher than the capital after it (`raised_mark`). The table's own DOI alone on its line
    (`OWN_DOI`: "https://doi.org/....t002", as PLOS prints it under each table)
    ends the rows: it and all under it are notes, and the notes over it are
    looked for without it (with it in a table with a rule under each row,
    whose last row would look like notes). A line that is only "(Continued)" is no row
    (`CONTINUES`). In a
    tagged PDF the last lines with < 20% of their letters in the tagged
    table (`TAG_OUT`) are notes and do not count for `TAG_COVER`.
    Columns = x runs covered by at most max(1, 2%)
    of the pieces, >= 0.5 height wide (the cover counted from the
    pieces' exact edges, not whole points),
    found without the lines of one piece >= 40% of the table's width
    (`SPAN_SHARE`: a few group rows or headings over two columns would
    otherwise join them; 0.3 was tried and lost more tables). A gap that
    no piece covers also ends a column of two or three pieces, or of one
    piece in a table of at most `FEW_LINES` (3) lines.
    The table is then looked at as a whole (`whole_lines`): the largest
    number of pieces that enough lines have (`FULL_LINES`, 5%, at least
    three) is the number of columns, when the pieces of each place in
    these lines share a core (left end, right end or middle within
    `CORE`, 0.5 heights) and hardly any text lies over the gaps between
    them. Even distances between the columns were tried as a sign and
    left out: columns are not even.
    Columns set closer than 0.6 height come as one piece ("0.050 0.567").
    So each piece knows its words, and is cut at its wide spaces
    (`cut_at_wide_spaces`): at least `WIDE_SPACE` (0.35) heights and
    `WIDER_SPACE` (1.5) x the table's usual space between words (at most
    `WORD_SPACE`, 0.3 heights), but not after a bullet or the number of a
    list, nor inside a value ("41 ( 8.2%)", "= 0.05"). A part with no
    column under it stays with the words before it ("North wood" and
    "n (%)", wider than its column). Notes under the
    table are not cut. Whatever the
    space, a piece is also cut where the form of the numbers says that a
    cell ends (`number_ends`): after a whole value (a number with its
    interval, share or deviation: "0.41** [0.22, 0.60]", "48.2 ± 11.5")
    when a number follows, and between two decimals ("3.46 0.52"). A
    number before a whole value was tried as a sign too and added nothing
    ("21 350 (44%)" is one number with its share). The columns are
    looked for again in these parts, with gaps from `NARROW_RIVER` (0.4)
    heights. More columns count when each two of them that stand beside
    each other have cells in the same lines (`all_beside`): three lines
    or more, and `TWO_CELLS` (15%) of the lines with a cell in either.
    Parts in one column are one cell again when the rows are built.
    Then the rows below the header are looked at by themselves, with the
    lowest line of headings, which names single columns
    (`columns_of_body`), since a heading over two columns can close the
    gap between them: when they show exactly one column more, all of them
    `all_beside`, the grid is built again with these columns. With two or
    more columns more it was mostly worse: rows of text have chance gaps.
    To tell whether lines without a caption are a table at all
    (`ruled_tables`, `block_grid`), the pieces come without their words
    (`close`): a list in a box and a reference list have close "columns",
    too.
    Vertical lines (`sides`): a piece is cut where one runs between two of
    its words (`cut_at_sides`). Those that run over `BOXED` (60%) of the
    table's height, in parts or whole, with text on both sides, make the
    columns when there are two or more (`boxed_columns`): the texts between
    two of them are one column, unless a line of the table has pieces in two
    of the columns found there from the gaps.
    Tried and left out: the left and right edges of
    coloured boxes as column edges (one table changed for the better);
    cells drawn on all sides, taken from the rules alone and joined where
    no rule lies between them (two tables better, many worse: few papers
    draw them, and then often not around each row); all columns from the
    rows and the lowest headings, whatever their number;
    more gaps allowed to be crossed in long tables (5% of the lines), and
    cutting only where a space lies at the edge of a column.
    Rows: vertical extents joined where they overlap by > 0.3 height;
    a gap is a row break if gaps are of two kinds (> 2 x the usual and
    > usual + 0.25 height), if a rule lies in it, or always when all
    gaps are alike; then a row is split per line when its columns have
    the same lines or >= 70% of its lines have a first-column piece and
    another piece, else at its lines of values (`value_rows`), else at
    each block of first-column lines when there are two or more.
    Last, the rows are looked at over the whole height of the table
    (`whole_rows`): a column with a whole value in 90% of its lines
    (`ONE_COLUMN`) gives the rows alone when most lines have one and they
    lie at even distances from top to bottom (`even_lines`); at uneven
    distances two such columns must have a value in the line. A value cut
    at the end of its line ("0.72–", "73.58" over "± 5.28") is not
    whole (`whole_values`).
    `value_rows` (three or more columns): a line starts a row when it
    has values (`is_value`: digits with few letters, "ref", a dash) in
    two or more columns after the first, at least half as many as the
    line with the most and in half of its own pieces (in a table with
    one column of values: a value and another piece after the first
    column, "Women | 20"); not when it goes
    on the cells above it (an open bracket, "±" or "to" at their end)
    or has no label and only values in brackets (an interval under its
    estimate). A label alone on a line starts a row (a group row) or
    goes on the label above it: by the wider gap, else the indent, else
    a capital letter. Not used when more lines have a label and cells
    without being such a row (a table of words or lists). Without this, a header set wider apart made the
    gaps of two kinds and joined the rows of the body. Using it before
    the 70% rule was tried and left out (more tables worse than better),
    as were taking the usual gap from the body only (more cells that the
    XML does not have). Header = rows above the first rule across >= 70%
    of the table with pieces in >= 2 columns above it, unless more
    lines lie above it than below it and more than `HEADER_LINES` (3):
    then it is the rule under the table, and the header has none. Pieces in
    one column are enough when a label with nothing but values beside it, or
    alone, follows the rule (`only_values`: "Middle height" / "% (n)" over
    "Trees"); not a title over several columns with a full rule under the
    next row too. A rule
    over all columns but the first is under a heading over them, not
    under the header, when a full rule lies one or two lines
    (`HEADER_STEP`) further down, or up to four when a shorter rule lies
    between the two. A short rule gives the columns of the heading over it
    (`ruled_span`: "Grade", centred, over the columns 1 to 4) when the
    heading is the only one of its line over the rule and two or more
    headings stand under it; without these two conditions as many
    tables were worse as better. (Adding up short rules at one height
    was tried and left out.) When a line of other headings lies between,
    the first two lines under the rule count (`_under_rule`: "p value"
    alone, over three names of its own). A heading over several columns also stands
    over the columns right of it without a heading of their own
    (`spans_to_next`). "95%" over "CI", "No (n = 41)" and, while most
    columns have no heading yet, "Dose 3" are headings and not values
    (`is_header_row`); "Case 1" over the rule with "Case 2" under it is a
    row (`first_values`). A row under the header whose cells are all bold
    is headings too, also over words, when it names three columns or more
    and no later row has two bold cells (`bold_names`). Without such
    a rule, the leading rows whose pieces are all bold (`bold_header`:
    the second and later with pieces in >= 2 columns, and a row that is
    not all bold after them; one such row is kept whole, so a heading
    of two lines is not split into a header and a body row; a piece is
    bold when >= 80% of its letters are, from pdfium's font weight or
    the font name, `pdf_tables.char_bold`); else the first row.
    A heading alone in a box takes all the columns of the box
    (`boxed_spans`: between the vertical lines left and right of it), when a
    line between these columns starts lower down.
    Coloured boxes behind the table (`pdf_tables.rules_and_fills`; not
    white, not black) are used twice. `banded_header`: when the first
    line lies on a colour and later lines do not, the header ends where
    the colour ends, also when a group row further down has the same
    colour; a last line of one piece in the first column under a rule is
    a group row, not a heading. `band_edges`: the edges of bands over
    `BAND_SHARE` (70%) of the width (row stripes; boxes side by side
    count together) are row breaks like rules.
    Rules between the rows: with more than `RULED_ROWS` (4) full rules or
    band edges, what lies between two of them is one row (`ruled_rows`),
    unless many of these spaces hold several lines of values, or the
    lines in them are as far apart as across a rule (then each line is a
    row). Rules that leave out the first column lie inside a group of
    rows: the text of a column that none of them crosses is one cell over
    the group (`tall_cells`, row_span: "Sex" halfway between "Male" and
    "Female").
    When many spaces between rules hold several lines of values, they are
    looked at again by column (`several_values`): a value in brackets
    under a value, or one after "±", is no second row.
    Rows of several lines without such rules: the lines of a cell are often
    a fixed distance apart (at most `CELL_PITCH`, 1.6 heights) and the
    rows a little more (`pitched_rows`, at least `PITCH_STEP` of the letter
    height; two distances of each kind are enough). Nearly all such rows
    start at the top: every cell has its first line in the first line of
    the row. So near lines are one row only (`_one_row`) when a later line
    has no column that the first one leaves empty, and does not have a
    label together with most of the other cells (in a table of texts both
    are common: where more texts go on from line to line than start, by
    `_continues`, only a number that is not in brackets may not stand in
    such a new column); when no column leaves a
    line out; when no values stand under values; and when a label with a
    capital had no room for its first word in the line above. A label
    alone, further from the next line than rows usually are, is the
    heading of the rows after it. When more than `RULED_MULTI` (10%) of
    the joined rows fail, nothing is joined: then it is the group headings
    that stand nearer to one side.
    When that joins nothing, how the cells are set can still tell the rows
    of a table of texts (`aligned_rows`; three columns or more, at most
    `VALUE_CELLS`, 20%, values), also where all lines are the same distance
    apart. The cells of a row all start at its first line, or all stand
    around its middle, and no cell has an empty line. So the rows are the
    fewest blocks of lines in which every column is one run of lines, set
    like the others (`_fewest_blocks`, by dynamic programming; each cell that
    does not fit costs as much as two blocks). A text that comes back in a column after an
    empty line thus starts a row. In a block of several of the rows found so
    far, more texts must go on from line to line than start. The kind of
    setting that costs less counts, and only when `SHORT_CELLS` (8) cells are shorter than
    their rows, at most `UNFIT` (5%) of the cells do not fit, and
    `FULL_ROWS` (75%) of the blocks have a label and half of the columns or a
    cell over several columns. Two rows whose cells all have the same number
    of lines cannot be told apart this way.
    Tried and left out: cells that all end at the last line of their row
    (one table of the development papers), and not cutting a row after an
    empty line when its other texts go on (as many tables were worse as better), and
    not running `off_line_cells` on the rows of `aligned_rows` (no table of
    the development papers gained cells).
    Cells set in the middle of their row (`centred_rows`): the core of a
    row is the line of its cells of one line, and the lines of the other
    cells lie around it, with their middle on the core (a label of two
    lines, half a line above and half a line below its values). The lines
    of each column are shared out to the cores (`_centred_blocks`). Used
    when `EVEN` (2) labels or more have an even number of lines, which
    cells that start at the top never show, and when at most `LEFT_OVER`
    (10%) of the lines do not fit.
    Labels in the middle of several rows, without rules (`centred_labels`,
    row_span): here the label is the core and the rows lie around it
    ("Sex" halfway between "Male | 21" and "Female | 22"). Used when
    `tall_cells` finds nothing and at most `LEFT_LABELS` (30%) of the rows
    do not fit, and a label lies between two rows, or every label has
    three rows or five; the label moves to the first of its rows.
    Labels of several lines in the middle of the rows between two rules over
    the whole table (`ruled_labels`: "Scene" over "1" beside three rows of
    values, `MIDDLE_OFF`, 0.35 of the distance of the rows): one cell, which
    goes to the first of these rows. Used when `centred_labels` finds nothing
    and two groups or more are like this, and not when two lines of the first
    column stand on the lines of rows: they are the labels of two rows. (Tried
    and left out: allowing it between four rows or more, where a label of two
    lines may stand beside two of them; more tables became wrong than right.)
    Where neither finds a table of such labels, single ones are looked at
    (`off_line_cells`): the lines of a tall label beside rows of values
    ("Nutritional qual-" / "ity" / "indicators") come into the rows they
    are nearest to. They go back to the row the label begins in when the
    text above ends in a hyphen at a line break, or when the text goes on
    (an open bracket, `OPEN_LABEL`, `NEXT_WORDS`, a bracket alone) and
    stands `OFF_LINE` (0.25) heights or more off the line of the other
    cells in its row. Both rows must have other cells. Not in a column
    where a fifth of the texts start with a small letter.
    After all these steps, the further lines of a cell that stands for
    several rows are taken out of the rows beside them (`labels_over_rows`:
    "Age of respondents" beside "18-24", "(years)" beside "25-34"). This
    is done in a table of three columns or more, in each column but the
    last in which at least `GROUP_ROWS` (30%) of the rows have no cell
    while later columns do, and few cells are values. A cell goes to the one above it when it is at most
    `CELL_PITCH` (1.6) heights below and goes on with it (`_goes_on`: an
    open bracket, `OPEN_LABEL`, `NEXT_WORDS`, or a bracket alone).
    A number that a line break cuts in two goes back to the row it begins
    in (`open_numbers`: "61.50 (52.10," / "70.90)", "12.3 ±" / "4.5*"), in
    each column by itself: only its form is needed, and a distance of at
    most `CELL_PITCH` from baseline to baseline.
    An estimate and its interval in the next line or the next cell are not
    joined because the one lies within the other: the XML has them in two
    cells about as often as in one, and side by side nearly always. Nor is
    an estimate outside its interval taken as a sign of a reading error:
    in the development papers it was printed so nearly every time.
    Two steps then cut rows that hold two or more. `full_lines`, with three
    columns or more: each line with a text in every column starts a row, but
    not when two or more of its texts go on from the line above, nor when no
    first word had room on the line above. In a table of up to four
    columns (`FEW_COLUMNS`) the cells of one row often hold several lines, so
    two thirds of the lines must be full, or two full lines have a value. `short_labels`: in the first
    column, a line that starts with a capital (not with an abbreviation) and
    whose first word had room on the line above is a label of its own
    ("Kind" over "Oak | 12"); the other cells go to the label at their
    height. Not after an open word ("Kinds of"), nor when it would cut a
    text of another column or a value from its bracket.
    Then the distances decide (the usual one is the median of those between the
    rows, from the lowest line of one to the first of the next; at least three
    rows). `lines_as_rows`: a line within a row that is as far below the line
    above as rows are from each other (`AS_FAR`, 0.97) is a row of its own when
    a text starts in it under another text, with a capital, a digit, one of
    `<>≤≥+`, a minus sign or dash before a number or alone, or a number like
    ".05" (`STARTS`), and none of its texts goes on from the line above.
    In the column of one that starts, no text of the table may go on in a line
    this far down: there, the lines of one text are nearer to each other. Not
    with cells over several rows, nor in a list with running numbers.
    `rows_that_go_on`: a row nearer to the row above than that is joined to it
    when more of its texts go on from it than start (`_continues`: after an
    open word, with the end of a bracket, with a bracket under a text
    without one, or with a small letter under a text that is no value, no mark
    of one or two letters, and not at its end).
    Last, a cell that closes a bracket goes to the row in which the bracket
    opens, up to `BRACKET_LINES` (3) rows above (`open_brackets`: "leaves
    (dried" over "in spring)"). The whole rows become one, unless both have
    a label or values in the same column: then only the cell goes up.
    A row with two values or more that all stand in brackets ("(3.9%)",
    "(1.2-3.4)") is joined to the row right above, if that has numbers without
    brackets in these columns (`bracket_rows`), when its label goes on
    from the one above ("Death" over "before 30 days, n (%)"), or when it has
    no label and another column above has both on one line. Without such a
    sign it stays a row: standard errors under estimates are often rows of
    their own.
    A cell that stands over rows still ends at the row it ended at
    (`rows_left`).
    Tried and left out for rows: cutting at every label that starts with a
    capital when the labels of the table have no clear second lines (labels
    of several lines were cut); looking for texts that go on in all columns
    together, not column by column; joining rows as far apart as the others.
    Also that a column of authors,
    years or running numbers, one in each row, shows where rows start (more
    tables got worse). Tried and left out as signs for `table_check`: rows with an
    empty first column and less than half of the columns filled (right tables
    with labels over several rows have them), the share of
    brackets that do not match, several values in one cell, a row like the
    header or "(n = ...)" in the body, a "P" column with other values, and
    a first column that ends at 1: right tables have them about as often,
    or more; a cell that starts with a small letter alone (what counts is that the
    text above has no end, `texts_going_on`). A header repeated within the body stays: it heads a further
    part of the table.
    Tried and left out: the same for labels that start with a digit or a
    sign, only on one baseline, or after a colon; joining a label that the
    width of the column cut in two (14 forms: no gain, or more tables
    worse); and joining a first column that is nearly empty with the second.
    Tried and left out: the distance alone as the sign (lines nearer than
    the rows are to each other): as many tables worse as better.
    The text of a cell has no empty line. So a row is cut where a column
    goes on after an empty stretch of `HOLE` (0.8) heights
    (`rows_with_holes`).
    Last, a rule over `PART_RULE` (30%) of the width or more ends a row
    where the lines on both sides of it have cells in two or more columns
    (`rows_between_rules`; a rule under one column alone does not). And
    three or more rows that lie at most `HALF_LINE` (0.6) heights apart,
    none with a cell in a column of the one before, are one row
    (`half_lines`): cells of two lines beside cells of one line, all
    centred. Not when values stand under values in them, nor for two
    rows: a label halfway between two rows of values looks the same.
    A name in a later column with nothing but values beside it starts a
    row in a table of values, when `NAMED` (80%) of the names in that
    column have them.
    Tried and left out: a new row at every label with a capital, and at
    every cell of any column whose first word had room in the line above;
    joining a line to the row above when the text of all its columns was
    full there (the values of short cells are "full" too), when its cells
    lie in the columns that are filled in each row, or by a sum of all
    these signs.
    A line without a
    label whose values are all in brackets, or that ends values cut at
    "±", belongs to the row above (`value_under_value`).
    The same holds for a row whose values all stand under an open "±",
    also when it has the rest of a label. A label that is a bracket only
    ("(IQR)") goes on with the label above it, if that row has other
    cells and its label does not end with a bracket (`wrapped_labels`).
    A label with values that are too few to start a row starts one when
    the line above has a label and starts a row itself ("HF, n (%)" with
    its P value under "Male | 774 | 544"). A first column that holds
    nothing but running numbers (three or more, each on a line of its
    own) gives one row for each number (`numbered_lines`).
    A row that only goes on with the cells above it is joined to them
    (`wrapped_cells`), at most `WRAP_GAP` (0.8) heights below: a bracket
    under a number, in a column that has both in one cell elsewhere
    ("16" / "(29.6)"), also beside the rest of a label; or, in a row
    without a label, the rest of a text: the text above is open
    (`OPEN_LABEL`), the lower one starts with a small letter or a
    bracket, or it is nearer than the rows with a label are to each
    other. Not a row such as "n (%)" (`SMALL_ROW`). Tried and left out:
    joining rows with a label by the distance as well (it also joined
    rows that are two).
    The title of a group of rows can stand as near to the row under it as
    the lines of a cell. It is a row of its own (`group_titles_off`) when it
    is alone on its line and bold, and the next line, not bold, has a cell
    beside its label. Inside a row that next line needs two: in a table of
    texts a bold label stands beside a long text.
    A row that still holds values under values is cut once more at its
    own lines of values (`rows_of_values`): beside a line with seven
    values, one with two did not count as a row. In a table of two
    columns with a label on every line and a value on 90% of the others,
    each line is a row.
    A header row that only goes on with the headings above it is joined
    to them (`joined_headings`: "Control" / "(n = 45)"): no heading over
    several columns in either row, at least half of the lower cells start
    like the rest of a heading (`HEADING_GOES_ON`: a bracket, "n =", a
    small letter; not "p"), at most `HEADING_GAP` heights apart, and no
    rule between them.
    A heading without a short rule under it stands over several columns
    when the headings under it repeat (`repeated_span`): "n | %" under
    "Men" and under "Women". There must be one heading over each repeat,
    in its middle or at its left edge, and no heading of these columns
    may stand beside it (`beside`: "95% CI", set halfway between the two
    lines "Low" and "dose", is not under "Low"). With a rule between the two lines
    (`RULED_SHARE`, 60% of the table's width) it is enough that each heading
    stands as far from the left end of its columns as the others
    (`one_in_each`); without a rule the next line may go on with them.
    Without a repeat, the cores of the columns decide (`column_cores`:
    the median left and right edge of a column's cells in the body;
    `centred_spans`). A heading takes several columns when it stands in
    the middle between the outer edges of their cores (at most `CORE_OFF`,
    0.6 heights off), each of these columns has a heading under it, and
    the next line that names any of them names its own column too. Not
    when it stands over the core of its own column (in its middle or at
    one of its edges): a heading over an odd number of columns stands
    exactly there and looks the same as the name of the middle one.
    Where two headings could take the same column, as many as possible
    get their columns, those nearest to the middle first.
    A line of headings also shares out the columns under it
    (`shared_spans`): when some of the named columns under it have no
    heading over them yet, each heading takes two or more of them so that
    none is left, either in the middle of its columns (`SHARE_OFF`, 20% of
    their width off, but not over its own column alone), or all at the
    left edge of the same number of columns. The columns must all be named
    in one line, and not when that line leaves out only the columns the
    headings stand over: these are then names themselves.
    A rule between a line of headings and the next says more: a heading
    that goes on in the next line has none there. So the headings over
    one rule stand over all columns under it that have a heading
    (`headings_on_rule`): all in the middle of their columns (`SHARE_OFF`),
    or all with their left edge at that of the first one (`LEFT_OFF`, 1.5
    heights); a heading alone over the rule takes them all. A rule that
    reaches the first column also lies over columns whose heading fills
    both lines, so there only a heading alone over it counts, in the
    middle of the other columns. In the middle of the whole table it
    stands over all columns (`over_table`: the only heading of its line,
    at most `CORE` heights off the middle), also when a second line alone in
    the middle lies between it and the rule. So does the only heading of the
    table's first line at the left edge, when a full rule separates it
    from the headings of the columns.
    A piece at most a space (`WORD_SPACE`) right of a heading over several
    columns, and within them, is the rest of that heading
    (`rest_of_heading`: "servings", a raised letter, "/week)").
    Where a line of the header names only columns that the line after it
    does not ("Variable" and "p", set in the middle of the header, between
    "Age group" and "0-5 | 6-11 | 12-17"), a heading of the line before
    stands over all the columns of the line after, up to these, when it is
    in their middle (`over_the_rest`), also over an odd number of them. Not
    a heading over the first column, that of the labels.
    A heading with a rule under it that reaches the first column, and other
    headings under the rule, stands over the most columns that it is in the
    middle of (`widest_on_rule`: "Soil depth" over "0-10 | 10-20 | 20-30"),
    when these have a heading under the rule and none of its own line over
    them. The rule tells it from the first line of a heading in two lines. Not
    one at the left edge of its own column.
    When the first row of the body has two or more names and no value, and
    names columns that the header does not ("N | M (SD) | N | M (SD)" under
    "Men | Women"), the headings share out these columns, though the row stays
    in the body (`names_in_body`).
    A heading without another one under it also stands over the columns beside
    it that no header row names, when it is in the middle of the cells of them
    all and not of its own column (`over_unnamed`). One at the left edge of its
    column, and not in the middle of it, stands over those right of it up to
    the next one with a name: "Adjusted p" over two columns of values. One in
    the middle of its own column says nothing about the next: that can be
    another column of labels.
    A heading that goes on in the next line of the same header row stands
    over the columns of its last line (`goes_on_below`: "Label claim" over
    "(mg) per day"): one text under it and none beside it over that text, the
    same middle (`ONE_MIDDLE`, 0.2 heights), close (`HEADING_GAP`) and no rule
    between.
    The next line may also be the next header row, and what goes on may be a
    bracket or a small letter under the same left edge (`wrapped_headings`:
    "Crude OR" over "(95% CI)"). Both then stand over the columns under their
    own text: without this the upper line, alone in its row, looks like a
    heading over all columns up to the next one. Not when they name a group
    ("Halls" over "(n = 12)"): a heading further down, over another of its
    columns, has no other one over it. The lines of a heading of three get one place.
    A heading "95% CI" or "confidence interval" also stands over the next
    column when both hold values, no heading of its row or below names the
    next one, and the headings above stand over both or neither
    (`interval_columns`).
    Last, a header row in which a heading lies over another one, because no
    rule lies between their lines, is cut into rows (`stacked_headings`): each
    heading goes to the row under those it stands below, and its `row_span`
    reaches down to the next heading under it or to the last of these rows
    ("Name" beside "Tea" over "Low | High"). A line alone under one heading
    that only goes on with it (`HEADING_GOES_ON`) is joined to it.
    Tried and left out: a first row of the body with numbers in names ("Guests
    (120)", "p1") as a second header row (no table better, one worse);
    a heading over the middle one of three or five
    columns as the heading of all without a rule under it (as often it
    belongs to that column alone); a heading over two columns with no
    headings under it, by the middle of their values (one table better, one
    worse); a heading over the names of its own column in the middle of
    others without any; every heading over the next column of values without
    one; a heading alone in the first column over a full rule in any line
    but the first (the XML has it over one column as often as over all); two
    headings or more over a rule that reaches the first column, also when
    each starts at the left edge of a name and every column has one; and leaving
    out lines of the header less than 0.8 heights below a heading.
    Tried and left out: a single heading at the left edge of all columns
    (more tables worse than better); widening a heading over the core of its own
    column, or one at the left edge of its columns, without a repeat (as
    many tables worse as better, or more); the only heading of the first line
    over all columns but the first, by the edges of the table; one that
    repeats the names of the line above it; one heading over all columns;
    all header rows down to a second full rule; more bold rows as header.
    The headings of a column are read from top to bottom, whatever number
    of columns each stands over.
    The end of the header is then put right (`header_rows`), each rule
    tried on its own against the XML:
    - `caption_lines`: the header's first lines are the rest of the
      caption when each is one piece from the table's left edge over two
      or more columns, or the table's number and one piece, or
      "(continued)" ("Fortsetzung"), and also a short last line of it
      over a full rule. They become notes. A line under a full rule is not
      the caption's: the rule ends it. This rule may lie up to a letter's
      height above the line; it is used for nothing else (as the rule over
      the first row it would join rows of a table). The headings must follow, not a numbered row
      ("i. | Find the unit", "15 | Women valued ...").
    - `bold_lines`: the header's first lines are bold and the next one
      has no bold piece and a piece in the first column: the header ends
      there (the rule was that of the first row of data).
    - `name_row` (tagged tables too): when the header found is one cell
      alone (a heading over the columns, or a line of the caption), the
      row that names the columns is a header row as well: one of the
      next two rows, with three cells or more in more than half of the
      columns, at most a third of them values, and values under most of
      its columns. "No." is no value ("No. (%)").
    - `first_values`: a line with a label of its own and values in half
      or more of its other cells, under lines that name all its columns
      already, is the first row of data ("Sex, female | 91 (80%)" over
      the rule under the header). When one heading over the labels is all
      there is above it, a line with a label and values such as "4 (6.6%)"
      ends the header after that heading; years or classes do not.
    - `is_header_row`: the row under the header is a header row too when
      it has no values but values under it in more than half of its
      columns ("n | %" under "Men | Women", with a full rule between). A
      row without a label that names the same things twice may be one also
      when they look like values ("χ2 | df | χ2 | df"), but not "ref | ns |
      ref | ns" or "yes | no | yes | no". "Yes (n (%))" is
      no value. Asked again when the rows of the body are complete
      (`more_header_rows`): only then is "Control group" over "(n = 24)"
      one row with the headings beside it. Then a row without values over
      a row that has a name in every column is in the header, when that
      row is a header row too (`stands_over`: "Item | Age" over "No. |
      Answer | North | South | p | Median").
      Classes ("0–10", `CLASS`) are names, not values, when the header has
      nothing over the first column and the row has a text in it and in
      all other columns, or all but one.
    - `rest_of_headings`: the first row under the header is the last line
      of its headings when it has no label, the next row has one, and each
      of its cells starts with a small letter or is a bracket alone ("the
      visit" under "Reason for").
      Sizes of groups ("(n = 45)") are no values here, nor, in a table of
      three columns or more and while half of the columns have no heading yet,
      texts that start with a letter ("L1", "χ2").
      Not when it holds the start of a value ("1 (ref)", "n=15/45",
      "yes") or a number alone in its first column, when the header names every column already, or when a row
      of other words in the same columns stands under rows of values
      ("Continuous | N | M (SD)" ... "Categorical | N | n (%)"): these
      head a group of rows each. Publishers often tag such a second
      header row as body in the XML, so a cell can count against the
      PDF here although the PDF is right.
    `ruled_span` also takes the headings directly under the short rule
    when a line of other headings lies between (`_under_rule`).
    Tried and left out: ending the header at its first line with values,
    and a single heading over all the columns up to the next heading.
    `open_columns`: a few group headings, or headings over some of the
    columns, can close a gap. The gaps are looked for again without the
    lines of one piece, and a gap found so divides its column when 10% of
    the lines in the column (`BOTH_SIDES`), and at least two, have a
    piece on each side of it (a chance gap in wrapped text has not; a
    bullet or a list number, `LIST_MARK`, does not count).
    `split_columns`: a few long labels can close the gap between the
    labels and the first values ("Acute care | 113" read as one cell).
    A column in which most lines with two pieces have the same gap, with
    values after it (or texts that start with a number: "0 (ref.)"), is
    cut there (`TWO_COLUMNS`, `TWO_LINES`), again and again until no
    column is cut; a long
    label then lies over both. Not when the second piece starts with a
    bracket or "±" (the rest of a value).
    `value_columns`: a long text or a group heading over two columns can
    close the gap between their values. A column is divided where its
    values alone leave a gap: at least three lines, and 30% of those with
    a value in it, have values on both sides, and no more pieces lie over
    the gap. Not when most values after it start with a bracket or "±".
    `beside_values`: two numbers side by side are never one cell, unless
    the second is the rest of the first (it starts with a bracket or "±",
    or the first ends in an open bracket). So a column is divided where
    `VALUE_LINES` (4) lines or more have two numbers with the same gap of
    `VALUE_GAP` (0.2) heights or more between them, when no line with
    several pieces has one over the gap. A piece alone in its line may lie
    over it: a heading, or ".210 / .450" in the middle of two columns.
    With three lines, the small second part of a table was divided wrongly.
    One line is enough where two headings above all numbers of the column
    leave the same gap: a last column with a number in a line or two.
    `join_raised`: before all this, a raised or lowered sign of at most
    `RAISED_LETTERS` (3) letters, or one of any length that starts with a "^" (pdf_lines `with_raised_numbers`),
    that pdfium gives as a piece of its own
    is joined to the word it touches ("R" and "2": "R2"); its baseline
    is 0.2 to 0.7 heights off the word's. As a line of its own it was
    read before the word ("2 R").
    `wrapped_labels`: a label over several lines whose lines became rows
    is joined, when one of the two rows has nothing but the label: an
    open bracket, an end such as "of", "and" or a comma (`OPEN_LABEL`; not
    the "+" of "100+"),
    or a next line in small letters (not in a table whose labels begin
    so; not "n (%)", "mean", "yes" and the like, `SMALL_ROW`; not a footnote, "a Studies are ..."); or an
    indented line nearer to the one above than the rows are to each
    other, with no indented row after it. Two rows with cells beside both
    labels are joined when the second label is the number of a reference
    ("[12]" under "Smith et al.") and its row has fewer cells. A bracket
    alone also goes on with a label half a line above the values that it
    stands beside. Joining by the distance alone
    was tried and left out (it joined group rows to their first row).
    `wrapped_cells`: a row with a label goes on with the row above when it
    has fewer cells and all its texts but the label go on with those above
    them ("alba | maceration" under "Salix | Decoction or").
    The pieces of
    a cell are joined line by line, each line left to right (a capital
    or a superscript raises a piece's top a little). Also tried and
    left out: joining the cells of a header row whose columns overlap
    (the XML keeps a heading over two columns and the line under it
    as separate cells), columns from the rows under the header rule
    only, and all parts of a table over several pages read with the columns of the
    first (more tables worse than better). The parts are read with the
    columns of the part that has the most instead (`common_columns`): a page
    with an empty column, or with long texts in two, shows fewer. Only where
    they fit: no text of the part may lie across the gap between two of them
    (`fitted_columns`). A later part ("Table 2 (continued)") without its own header
    gets the first part's header if the column count matches
    (`continue_table`). Its first rows also take what stands on the page before
    (`under_last_names`, when the column count matches): the last row label, up to the first
    row with a label of its own, and the row group of the last row with values (or the first
    names of it), for the rows that no other name stands over. A name of the page itself comes after the first
    names of that row when it takes the place of a later one ("A / B" before, then C as far right as B: "A / C"). One that stands further right than all
    of them gets none: two pages do not start equally far left, and in the development PDFs this joined names that do not belong together. A name that stands alone at the end of a page is not taken, as it is often
    the first line of a longer label. Parts of one table have the same number, with its letter, its part and the "e"
    before it (`table_number`: "Table 1a", "Table 1.2" and "eTable 1" are tables of their own), and no
    two different titles (`other_title`: a second Table 1, of a supplement in the same file, is another table). Measured on the 44 PDF / XML pairs
    (evaluation/tables_vs_xml.py): 131 of 131 tables; XML body cells
    with the same text 85%, also same heading and row label 72%,
    inside a larger PDF cell 7%. The development PDFs (2023 sample)
    and their XML are measured the same way for each change.
  - Tagged tables (`pdf_tags.tagged_tables`, `cells_from_tags`): in
    a tagged PDF (PdfDoc.tagged), the structure tree's Table > TR >
    TH / TD elements (ColSpan / RowSpan when pdfium reads them) give a
    table's cells (captioned, or found by its rules) when the tagged table holds
    `TAG_COVER` (80%) of the letters of the table's lines (by
    marked-content id, `PageChars.mcids`; of several, the one with the
    most letters: some files tag the heading row as a table of its own);
    else the grid from positions is used. The cells come in the order of their rows and columns,
    whatever the order of the tags. The last rows of one cell each,
    from one that starts as a note does (`starts_note`), are notes. A cell's text = its letters in the order of the lines.
    Rows without text are left out. Header rows = those in THead; else
    the leading rows of TH cells only; else the leading rows whose
    texts are header cells of the grid from positions; else the first
    row. Columns are placed again by x position: the column ranges come
    from the rows with the most cells (all of one column), turned first
    for a landscape table; a cell takes the columns it overlaps (the
    nearest when it lies between two), unless the ranges overlap each
    other (then the tags' order is kept). This mends rows tagged
    without their empty cells or without the span of a heading over
    several columns, which would shift cells to the left. A text left of
    all these columns is a label: the rows with the most cells have none.
    The grid from positions helps where the tags fall short. It is used
    in place of the tags when all its headings (two or more) stand above
    the first tagged line (`untagged_head`), when the tags put two cells of a
    row in the first column (`two_labels`), or when they leave cells out
    (`_leaves_out`: `LEFT_OUT_CELLS` (2) cells or more whose text no tagged
    cell has, and less than `TAGGED_TEXT` (98%) of the letters). A
    table that may go on from the page before often has its headings
    printed again without a tag. There, only the headings come from the grid,
    when it has as many columns, and the first tagged row is no header row
    (`_with_head_of`); else the grid is used. A higher `TAG_COVER` (92%)
    was tried in place of this: it also gave up tags that were right. And a heading that has one column in
    the tags and more in the grid takes those of the grid, when the tags
    have nothing else there (`spans_from_grid`; not over the labels and
    only a part of the columns, and only when both have as many columns). A
    span in the tags is kept, unless the headings of the row lie over each
    other, or a heading over several columns starts over the labels: such a
    row takes the columns of the grid (`places_from_grid`), when each heading
    has one place there and none lies over another. Then
    `table_grid.tagged_header`: headings of one row that lie over each
    other are set side by side, and the row under a heading over several
    columns is a header row too when it holds no values. While the first
    column has no heading, so is a row that has no label either, or one with a
    text in every column under a heading over several. Development
    PDFs: cells and their headings much closer to the XML for tagged
    PDFs; untagged PDFs unchanged. The tags also keep in a captioned
    table the lines that look like running text (pdf.md).
    Known limits: tables as pictures; narrow column gaps that pieces
    cross; long wrapped cells with no spacing and a first column that
    also wraps; a header of several lines without a rule (only the
    first row, unless bold); tables with neither a caption on
    their page nor rules (pdf.md).
  - Matching in tables: the
    profile key `table_text` (run.TABLE_TEXT; matcher.load_profile
    refuses other values) is `rows` (default: XML one sentence per
    `<tr>`, cells joined with " | "; PDF the table's lines as pdfium
    gives them) or `cells` (`table_grid.cell_units`, used by
    xml_text and pdf_text float_rows: each header row as one text,
    each body cell as "row label | column heading: text", a
    first-column cell only when the rest of its row is empty, each
    note; a PDF table without cells keeps its lines). For profiles
    that read an item and its value from different cells (I² in a
    results table, the protocol table of a target trial emulation).
    The bundled profiles keep `rows` (with cells, every hits file of
    the thematic synthesis profile, which does not count tables, was
    identical on the check sets). With cells, the
    (paper, table, item) sets of PDF and XML agree better on pdf_e26
    / e26 (`--all-parts`). Hits have the columns
    `table`, `row`, `col` (matcher.COLUMNS): table label, and row / column of a cell (cells), the
    row of an XML table (rows), the table only (PDF lines); empty for
    text. The readers put them on the sentence dicts; matcher.hit_row
    takes them from the Paper (paper.CELL_FIELDS). An XML table
    without a label is named "Table (no label: SECTION)", from the
    second in a paper "Table (no label 2: SECTION)" (xml_text
    `table_name`), in hits,
    tables.csv and values.csv; the section column stays the section.
- Values (`src/values.py`): the tool takes numbers out and does no
  statistics. Profile key `values`: entries with name, pattern (or
  phrases, expanded by phrases.expand_phrases), parts (default all but
  references) and not_parts, window (4 words), decimal_comma (false; without it,
  "1,234" is 1234); a power too large for a number ("10^500") is no value; a power of ten belongs to the number before it
  (`POWER`: "1.2 × 10^-5", "10^3"; "10^3-4" is a range, 10^3 to 10^4,
  but "10^3-1" is the value 10^3 alone); a footnote number after a
  number (`NOTE_MARK`: "0.47^2 (0.30-0.61)") is no part of it, and what
  follows (a "%", an interval, a range) is read as without it. Footnotes
  before the number ("I2^1,2 = 47%") and ranges of them ("12^1-2") are
  masked (`mask_notes`); "12^1-47" stays a range of values, 12 to 47, as
  the last number is larger and both are whole;
  matcher.load_profile checks them (`check_values`). batch writes
  values.csv (VALUE_COLUMNS) when the profile has values; run.run
  takes `values=[]` (and then reads tables too); run.py --values.
  Rules: the first number after the name in the
  same clause (clause_delimiters), at most `window` words between;
  numbers before the name are not taken; other name matches and
  numbered citations "[27]" are masked (but not two whole numbers in
  square brackets right after a value that lies between them: "75%
  [60-85]" is an interval, "0.8 [3, 4]" a citation); an interval level
  ("95% CI", "95 % Confidence"; any case) is skipped; an interval right
  after the number (brackets, or after "," / ";" + a level such as "95%
  CI", "95.0% PI", which may cross a clause delimiter; labels in any
  case) gives lower / upper; "0% to 85%", "0%–85%", "0%-85%" (a
  hyphen with no space on either side) and "between 0% and 85%" are ranges (value
  empty). A number written as a P value after the name (`is_p_value`: "I2 (p = 0.02)",
  "P value of 0.04", never one in percent) is not taken, unless the entry has
  p_values: true; the next number is not taken in its place. `relation` = a
  comparison sign right before the number, or words before it given as
  the sign (`RELATION_WORDS`: "greater than" >, "at least" >=, "no more
  than" <=, "approximately" ~);
  the relation's words do not count in `window`. Between the sign (or
  words) and the number may stand any spaces and numbered citations
  ("I2 >=   50%", "I2 < [12] 50%"). An "=" is not read as the sign when it is the second half of
  "<=" or ">=" and the search window starts between the two
  characters. Tables: from the cells (whatever
  table_text says), a body cell whose heading, row label (not for the
  first column) or own text has the name (a numbered citation in the
  cell, "[12] 75", is not its value, as in the text); sentence rows from table
  cells are marked `in_table` (xml_text, pdf_text float_rows; notes and
  captions are not) and skipped in the text. Which analysis a value
  belongs to is not guessed. Values are in the export JSON (schema 2)
  and the viewer. The rule book
  has a "Values taken out" section. Known limits: superscript citations
  without brackets ("statistic 32.") are taken as values (PDF: not with `pdf_reading.superscripts`); values only
  in figures (forest plots as pictures) are out of reach.
- One number per paper (`src/paper_values.py`): per_paper of a values entry
  (take, order, within, shares_as_percent; `check_per_paper`, called by
  check_values). `paper_line` gives the paper's row of paper_values.csv and marks
  the value rows it is from (`used`); batch writes both. Which value stands for
  the paper is a decision of the study, so there is no default for `take`.
