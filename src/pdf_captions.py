"""Captions of tables and figures among the lines of a page.

Captions: a line that starts with "Table N", "Figure N" or "Fig. N"
followed by ".", ":", "|", a capital letter, "continued" or the end
of the line,
at the start of a block (the line before ends a sentence, is far
above, or has another size). "Table 1 shows ..." is not a caption.
A caption goes on over the next lines of the same size that are close
below it (their boxes may overlap a little: OVERLAP) and are one
block of words, without a gap between two words wider than
CAPTION_GAP character heights (a line with cells is a table row,
such as a first header row set in the caption's size). When the
caption has the size of the running text: only its first line, or
two lines if the first is a bare label "Table 2", and the lines after
a full one (wrapped_caption).
The legend of a figure goes on by rules of its own (legend_end), also
on the next page (legend_rest).
"""
import re

if __package__:
    from .pdf_lines import first_word, OVERLAP, PROSE_LENGTH, PROSE_SIZE, same_size, SENTENCE_END
else:
    from pdf_lines import first_word, OVERLAP, PROSE_LENGTH, PROSE_SIZE, same_size, SENTENCE_END


# "2", "S1", "IV", "1a", "1.2", "1-1": the number of a table as its caption has it
TABLE_NUMBER = r"[A-Za-z]?\d+(?:[.\u2010-\u2013-]\d+)*(?:[A-Za-z](?![A-Za-z]))?|[IVX]{1,5}(?![A-Za-z])"
CAPTION_START = re.compile(
    r"^(e?Table|TABLE|e?Figure|FIGURE|Fig\.?)\s*((?:[A-Za-z]?\d+|[IVX]{1,5}(?![A-Za-z])))"
    r"(\s*[.:|]|\s+\(?[A-Z]|\s+\(?cont(inued)?\b|\s*$)")
MAX_CAPTION_LINES = 12
MAX_LEGEND_LINES = 60     # of a figure, in letters smaller than the running text
LEGEND_GAP = 1.0          # its lines stand at most this many text heights apart
LONE_GAP = 0.6            # ... and those of a figure alone on its page

# Captions CAPTION_START leaves out: a title after a dash or in quotes
# ("Table 1 - Characteristics", "Table 2 \u2018Experience\u2019 items"), or one
# that starts with a small letter or a number ("TABLE 1 siRNA sequences").
# The last kind is also how a sentence goes on ("Table 1 shows"): not
# with one of these words, and only with the label in capitals or in
# another size than the running text (is_caption).
LOOSE_CAPTION = re.compile(
    r"^(Table|TABLE|Figure|FIGURE|Fig\.?)\s*(?:[A-Za-z]?\d+|[IVX]{1,5}(?![A-Za-z]))\s+"
    r"(?:(?P<marked>[-\u2013\u2014]\s+\S|[\"'\u2018\u201c]\w)|(?=[a-z0-9])"
    r"(?!(?:shows?|showed|presents?|lists?|gives?|summari[sz]es?|provides?|reports?|describes?|"
    r"displays?|depicts?|demonstrates?|illustrates?|compares?|details?|contains?|outlines?|"
    r"includes?|indicates?|reveals?|suggests?|represents?|highlights?|offers?|reflects?|"
    r"and|or|to|for|in|of|the|with|is|are|was|were|as|by|from|on|at|that|which|also|below|above)"
    r"\b)\S)")

# "Table. Characteristics" (the only table, without a number) and the
# "Extended Data Table 2" of the Nature journals
UNNUMBERED_CAPTION = re.compile(r"(Table|TABLE)[.:]\s+[A-Z]")
EXTENDED_CAPTION = re.compile(r"Extended Data (Table|Figure|Fig\.?)\s*\d+\b")


def caption_label(line, body):
    """The word of a caption's label ("Table", "Fig.") that starts a
    line, or None."""
    text = line.text
    m = (CAPTION_START.match(text) or UNNUMBERED_CAPTION.match(text)
         or EXTENDED_CAPTION.match(text))
    if m:
        return m.group(1)
    m = LOOSE_CAPTION.match(text)
    if m and (m.group("marked") or m.group(1).isupper() or not same_size(line.size, body)):
        return m.group(1)
    return None


def is_caption(lines, k, body):
    label = caption_label(lines[k], body)
    if not label:
        return None
    if k > 0:
        before = lines[k - 1]
        far = before.bottom - lines[k].top > 0.6 * max(lines[k].size, 1.0) or before.top < lines[k].bottom
        # ... or beside it, in the next column of the page (pdf_lines.split_captions)
        far = far or lines[k].left - before.right > CAPTION_GAP * max(lines[k].size, 1.0)
        if not (SENTENCE_END.search(before.text) or before.text.endswith(":") or far
                or not same_size(before.size, lines[k].size) or wide_gap(before, CAPTION_GAP)):
            return None     # the words go on from the line before (not from the cells of a table)
    return "table" if label.lower().lstrip("e").startswith("tab") else "figure"


CAPTION_GAP = 1.5  # a gap between words this many heights wide: not a caption line
CAPTION_RULE = 0.5  # a rule over this share of the caption's width ends it
BARE_LABEL = re.compile(r"\W*e?Table\s*[A-Za-z]?\w+\W*", re.IGNORECASE)     # "Table 2." without a title


def wide_gap(line, gap):
    """Whether two words of the line, side by side, are more than gap x
    its size apart (the gutter between two cells; a wrapped line, back to
    the left, does not count)."""
    last = None
    for c in line.chars:
        if c[0].isspace():
            continue
        if last is not None and c[1] - last > gap * max(line.size, 1.0):
            return True
        last = c[3]
    return False


def wrapped_caption(lines, k, j):
    """Index after the last line of a caption in the size of the running
    text, whose lines up to j are known: the next lines are its own when
    they follow closely, in one piece, and go on the line before (a line
    as long as running text, or the short end of a sentence). A block of
    more than MAX_CAPTION_LINES lines is not a caption: j."""
    end = j
    while end < len(lines):
        ln, prev = lines[end], lines[end - 1]
        close = -OVERLAP * ln.size <= prev.bottom - ln.top <= 0.8 * max(ln.size, 1.0)
        if (not close or not same_size(ln.size, lines[j - 1].size) or ln.blocks > 1
                or wide_gap(ln, CAPTION_GAP) or CAPTION_START.match(ln.text)
                or (len(ln.text) < PROSE_LENGTH and not (
                    not SENTENCE_END.search(prev.text)
                    and (ln.text[:1].islower() or SENTENCE_END.search(ln.text))))):
            break
        end += 1
        if end - k > MAX_CAPTION_LINES:
            return j
    # a line is wrapped when the first word of the next one had no room
    # left on it; else the next line is not the caption's (a table row, text)
    edge = max(ln.right for ln in lines[j - 1:end])
    for i in range(j, end):
        if lines[i - 1].right + first_word(lines[i]) + lines[i].size < edge:
            return i
    return end


def caption_end(lines, k, body):
    """Index after the last line of the caption that starts at line k.
    For a table, a description under the caption in the size of the
    running text (PMC author manuscripts) belongs to it when it ends at
    smaller type close below, the table."""
    end = j = title_end(lines, k, body)
    if not caption_label(lines[k], body).lower().lstrip("e").startswith("tab"):
        return end
    angle = lines[k].angle
    while j < len(lines) and j - k < MAX_CAPTION_LINES:
        ln = lines[j]
        if (ln.size < PROSE_SIZE * body or ln.blocks > 1 or ln.angle != angle
                or wide_gap(ln, CAPTION_GAP) or CAPTION_START.match(ln.text)
                or not -OVERLAP * ln.size <= lines[j - 1].bottom - ln.top <= 0.8 * ln.size):
            break
        j += 1
    if (end < j < len(lines) and lines[j].size < PROSE_SIZE * body and lines[j].angle == angle
            and -OVERLAP * body <= lines[j - 1].bottom - lines[j].top <= 2 * body):
        return j
    return end


def rule_between(lines, k, i, rules):
    """The rule between line i - 1 and line i, over CAPTION_RULE of the
    width of the lines from k on, or None. rules: (left, y, right) of
    each (joined_rules)."""
    before, ln = lines[i - 1], lines[i]
    left = min(x.left for x in lines[k:i + 1])
    right = max(x.right for x in lines[k:i + 1])
    slack = OVERLAP * ln.size
    return next(((a, y, b) for a, y, b in rules
                 if ln.top - slack <= y <= before.bottom + slack
                 and min(b, right) - max(a, left) >= CAPTION_RULE * (right - left)), None)


def goes_on(before, ln, right):
    """Whether line ln goes on with the text of the line before: its first
    word had no room left before the point right, and it starts with a
    small letter or, at the same left edge and in one piece, is itself
    full or ends like a sentence."""
    first = re.match(r"\S+", ln.text)
    if not first or before.right + (ln.right - ln.left) * (len(first[0]) + 1) / len(ln.text) <= right:
        return False
    return ln.text[0].islower() or (
        abs(ln.left - before.left) <= 0.5 * ln.size and ln.blocks == 1 and not wide_gap(ln, 1.0)
        and (ln.right >= right - 3 * ln.size or ln.text.rstrip()[-1:] in ".;"))


def caption_to_rule(lines, k, end, rules):
    """The end of a table's caption (caption_end) put right by the rules
    of the page: many tables have one between the caption and the column
    headings, which are often set in the caption's size. A line of the
    caption under a rule is the table's first line (not the title under a
    bare label, "Table 2", nor the rest of a sentence, goes_on: some
    journals draw a rule under every line). Without such a line, the next
    lines are the caption's when a rule lies under them: each in one
    piece, close to the line above, at the caption's left edge or in its
    middle."""
    for i in range(k + 1, end):
        rule = rule_between(lines, k, i, rules)
        if rule and not (i == k + 1 and BARE_LABEL.fullmatch(lines[k].text)
                         or goes_on(lines[i - 1], lines[i], rule[2])):
            return i
    i = end
    while i + 1 < len(lines) and i - end < MAX_CAPTION_LINES and not rule_between(lines, k, i, rules):
        ln, before = lines[i], lines[i - 1]
        aside = (ln.left > min(x.left for x in lines[k:end]) + ln.size
                 and abs(ln.left + ln.right - before.left - before.right) > 2 * ln.size)
        # the rest of the line, cut by a raised or lowered letter ("R2")
        rest = (abs(ln.bottom - before.bottom) <= 0.5 * ln.size
                and before.left < ln.left <= before.right + 0.5 * ln.size)
        if (ln.angle != before.angle or wide_gap(ln, 1.0) or CAPTION_START.match(ln.text)
                or not rest and (aside or not -0.5 * ln.size <= before.bottom - ln.top <= ln.size)):
            return end
        i += 1
        if rule_between(lines, k, i, rules):
            return i
    return end


def title_end(lines, k, body):
    """Index after the last line of the caption's own type (caption_end).
    A figure's legend in small letters may have MAX_LEGEND_LINES lines and
    go on at the top of the next column."""
    first = lines[k]
    figure = caption_label(first, body).lower().lstrip("e").startswith("fig")
    plain = same_size(first.size, body)
    bare = re.fullmatch(r"(e?Table|TABLE|e?Figure|FIGURE|Fig\.?)\s*([A-Za-z]?\d+|[IVX]+)\.?", first.text)
    title = lines[k + 1] if bare and k + 1 < len(lines) else None
    # a bare label over a title in the size of the running text
    titled = (title and same_size(title.size, body) and title.blocks == 1
              and -OVERLAP * title.size <= first.bottom - title.top <= 0.8 * title.size)
    if plain or titled:
        # A caption in the size of the running text cannot be told from
        # it by size: only its first line, or the line after a bare
        # label ("Table 2" / "Table 2.")
        j = wrapped_caption(lines, k, k + 2 if title and title.blocks == 1 and not wide_gap(title, CAPTION_GAP) else k + 1)
        return legend_end(lines, k, j, body) if figure else j
    j = k + 1
    if figure:
        return legend_end(lines, k, j, body)
    while j < len(lines) and j - k < MAX_CAPTION_LINES:
        ln, prev = lines[j], lines[j - 1]
        # the boxes of tight lines may overlap a little (tall letters)
        close = -OVERLAP * first.size <= prev.bottom - ln.top <= 0.8 * max(first.size, 1.0)
        aside = (ln.left > max(x.right for x in lines[k:j]) + ln.size
                 and ln.top < prev.bottom + OVERLAP * ln.size)
        if (not (close and same_size(ln.size, first.size)) or ln.blocks > 1 or aside
                # a gap of a table between words: a header row of the
                # table, set in the caption's size
                or wide_gap(ln, CAPTION_GAP)
                or CAPTION_START.match(ln.text)):
            break
        j += 1
    return j


# What legends say and running text hardly does
LEGEND_SIGNS = [re.compile(rx) for rx in (
    r"[Ss]cale\s+bars?\b",
    r"[Ee]rror\s+bars?\b|\b[Ww]hiskers\b",
    r"\b(?:[Mm]eans?|[Mm]edians?)\s*(?:\u00b1|\+/-)",
    r"\*\s?[Pp]\s?[<=\u2264]",
    r"\b[Nn]\.?[Ss]\.?\s*[,=:]\s*(?:not|no)\b",
    r"\b(?:lines?|dots?|bars?|boxes|arrows?|arrowheads?|colou?rs?|circles?|triangles?|squares?)\s+"
    r"(?:\w+\s+){0,3}(?:represents?|denotes?|indicates?|shows?|marks?|depicts?)\b")]
PANEL = re.compile(r"\(([A-Za-z])(?:\s?[-\u2013,&]\s?[A-Za-z])*\)")     # "(A)", "(B, C)"
FIRST_PANEL = re.compile(r"\(?[Aa](?:\s?[-\u2013,&]\s?[A-Za-z])*\)|[Aa][,.:]?\s+[A-Z]")
PANEL_START = re.compile(r"\(?[A-Za-z][),.:]")      # "(D) Cells", "d. Cells"
TEXT_OPEN = re.compile(r"(?:[^\W\d]|[,\ufffe-])$")         # a line that ends within a sentence


def rest_of_line(before, ln):
    """Whether line ln is the rest of the printed line that `before` is a
    piece of: pdfium cuts a line at a raised or lowered letter
    ("... of CD8" / "+" / "T cells ...")."""
    size = max(before.size, ln.size, 1.0)
    shared = min(before.top, ln.top) - max(before.bottom, ln.bottom)
    return (ln.angle == before.angle and before.left < ln.left
            and shared >= OVERLAP * min(before.top - before.bottom, ln.top - ln.bottom)
            and -0.5 * size <= ln.left - before.right <= 0.8 * size)


def is_legend(text):
    """Whether a text reads like the legend of a figure: it has one of the
    LEGEND_SIGNS or the marks of two panels ("(A)", "(B)")."""
    return len(set(PANEL.findall(text))) > 1 or any(rx.search(text) for rx in LEGEND_SIGNS)


def legend_end(lines, k, j, body, text=""):
    """Index after the last line of a figure's legend whose lines are known
    up to j. The next lines are its own when they are the rest of a printed
    line (rest_of_line), follow closely below, or go on at the top of the
    next column (next_column). The legend under a title may have a size of
    its own: smaller than the running text, or it starts with the first
    panel. Lines in the size of the running text count only when the whole
    reads like a legend (is_legend), with the text of the page before."""
    size, low = lines[j - 1].size, lines[j - 1].bottom
    left = min(ln.left for ln in lines[k:j])
    end = j
    while end < len(lines) and end - k < MAX_LEGEND_LINES:
        before, ln = lines[end - 1], lines[end]
        if ln.angle != before.angle or ln.blocks > 1 or CAPTION_START.match(ln.text):
            break
        if rest_of_line(before, ln):
            low = min(low, ln.bottom)
            j = end + 1 if j == end else j
            end += 1
            continue
        if next_column(lines, k, end, size, body):
            left = ln.left
        elif not (low - ln.top <= LEGEND_GAP * max(size, ln.size, 1.0)
                  and low - ln.bottom >= 0.3 * ln.size):
            break
        if not same_size(ln.size, size):
            if abs(ln.left - left) > 1.5 * ln.size or not (
                    ln.size < PROSE_SIZE * body or FIRST_PANEL.match(ln.text)):
                break
            size = ln.size
        low = ln.bottom
        end += 1
        if not same_size(size, body):
            j = end
    return end if j < end and is_legend(" ".join([text] + [ln.text for ln in lines[k:end]])) else j


def lone_legend(lines, k, end, repeated):
    """Index after the last line of the legend of a figure that has its page
    to itself, as in a manuscript with its figures at the end: all lines
    under the caption (lines[k:end]), in whatever letters, when they follow
    closely, down to the last one of the page but for running heads
    (repeated). `end` when the page holds anything else."""
    own = [i for i, ln in enumerate(lines) if not repeated(ln.text)]
    if not own or own[0] < k:
        return end
    last = end
    while last < len(lines) and last in own:
        before, ln = lines[last - 1], lines[last]
        if not rest_of_line(before, ln) and (
                CAPTION_START.match(ln.text) or not -ln.size <= before.bottom - ln.top <= LONE_GAP * ln.size):
            break
        last += 1
    return last if last > own[-1] else end


def next_column(lines, k, end, size, body):
    """Whether a legend in small letters goes on in line `end` at the top of
    the next column: beside its first line, or with the rest of a sentence."""
    first, before, ln = lines[k], lines[end - 1], lines[end]
    return (size < PROSE_SIZE * body and same_size(ln.size, size)
            and ln.bottom > before.top and ln.left > before.left
            and len(ln.text) >= PROSE_LENGTH
            and (abs(ln.top - first.top) <= 0.5 * size or ln.text[:1] in "(["
                 or ln.text[:1].islower() and not SENTENCE_END.search(before.text)))


def legend_open(lines, fl, repeated):
    """Whether the legend of the figure fl may go on on the next page: it is
    all that its page has, but for running heads (repeated)."""
    own = [k for k, ln in enumerate(lines) if not repeated(ln.text)]
    return bool(own) and fl["at"] <= own[0] and fl["end"] > own[-1]


def legend_rest(before, last, text, lines, body, repeated):
    """The lines at the top of a page that go on with the legend `before`
    (text) whose last line, `last`, ends the page before (legend_open): in
    its size, after a sentence that is not at its end, or with the next
    panel of a text that reads like a legend. text: the last line of the
    running text so far; when it stops within a sentence, that is what may
    go on here."""
    k = next((k for k, ln in enumerate(lines) if not repeated(ln.text)), None)
    if k is None or CAPTION_START.match(lines[k].text) or not same_size(lines[k].size, last.size):
        return range(0)
    if PANEL_START.match(lines[k].text):
        goes_on = is_legend(before) or not SENTENCE_END.search(last.text)
    else:
        goes_on = not SENTENCE_END.search(last.text) and not TEXT_OPEN.search(text)
    return range(k, legend_end(lines, k, k + 1, body, before) if goes_on else k)
