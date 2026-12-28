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
such as a first header row set in the caption's size) (when the
caption has the size of the running text, only its first line, or
two lines if the first is a bare label "Table 2").
"""
import re

if __package__:
    from .pdf_lines import first_word, OVERLAP, PROSE_LENGTH, PROSE_SIZE, same_size, SENTENCE_END
else:
    from pdf_lines import first_word, OVERLAP, PROSE_LENGTH, PROSE_SIZE, same_size, SENTENCE_END


CAPTION_START = re.compile(
    r"^(e?Table|TABLE|e?Figure|FIGURE|Fig\.?)\s*((?:[A-Za-z]?\d+|[IVX]{1,5}(?![A-Za-z])))"
    r"(\s*[.:|]|\s+\(?[A-Z]|\s+\(?cont(inued)?\b|\s*$)")
MAX_CAPTION_LINES = 12
MAX_LEGEND_LINES = 60     # of a figure, in letters smaller than the running text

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
        j = k + 2 if title else k + 1
        return wrapped_caption(lines, k, j)
    j = k + 1
    figure = caption_label(first, body).lower().lstrip("e").startswith("fig")
    limit = (MAX_LEGEND_LINES if figure and first.size < PROSE_SIZE * body
             else MAX_CAPTION_LINES)
    while j < len(lines) and j - k < limit:
        ln, prev = lines[j], lines[j - 1]
        if (limit == MAX_LEGEND_LINES and ln.bottom > prev.top and ln.left > prev.left
                and same_size(ln.size, first.size) and ln.blocks == 1 and len(ln.text) >= PROSE_LENGTH
                and not CAPTION_START.match(ln.text)
                and (ln.text[:1] in "([" or ln.text[:1].islower() and not SENTENCE_END.search(prev.text))):
            j += 1      # the legend goes on at the top of the next column
            continue
        # the boxes of tight lines may overlap a little (tall letters)
        close = -OVERLAP * first.size <= prev.bottom - ln.top <= 0.8 * max(first.size, 1.0)
        aside = (not figure and ln.left > max(x.right for x in lines[k:j]) + ln.size
                 and ln.top < prev.bottom + OVERLAP * ln.size)
        if (not (close and same_size(ln.size, first.size)) or ln.blocks > 1 or aside
                # a gap of a table between words: a header row of the
                # table, set in the caption's size
                or wide_gap(ln, CAPTION_GAP)
                or CAPTION_START.match(ln.text)):
            break
        j += 1
    return j
