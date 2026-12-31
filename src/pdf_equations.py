"""Where the formulas on lines of their own stand in a PDF, and which
sentences they belong to: for `methodtrace parse` (docs/parsed_papers.md,
"Where formulas stand").

A PDF has no formulas, only characters with their places: a fraction is
some letters over a line over other letters, and pdfium gives them as
short lines in an order of its own. So nothing is said here of what a
formula means. Its place is found from what it is not: running text.

- The columns of a page are where its long lines of running text start
  and end (columns).
- The lines of a column are cut into pieces at wide spaces and jumps
  (pieces). Pieces with words that stand side by side are rows; rows with
  some words are running text (text_rows), and what stands in or right
  beside such a row, a raised letter for example, belongs to it.
- The pieces left over that stand close together, with no running text
  between them, are one formula (blocks) when they have a sign of one
  (RELATION) and are set apart from the text: by their number at the right
  end of the column, by an indent, or by space above.
- The sentence before a formula is found by the letters that stand before it
  (sentence_before), those that name it by its number (citing).

Standard library only.
"""
import re
from bisect import bisect_right
from functools import partial

if __package__:
    from .pdf_lines import SIDEWAYS
    from .sentences import plain_letters
else:
    from pdf_lines import SIDEWAYS
    from sentences import plain_letters

COLUMN_LINE = 40        # characters of a line of running text that shows the width of its column
COLUMN_LINES = 3        # lines that a column has at least
SURE_COLUMN = 20        # ... and one with so many is that of a page on which lines only start at its left edge
EDGE = 1.0              # x the size of the running text: edges this near are the same
SMALL = 0.75            # x that size: smaller letters are no running text
CUT = 1.0               # x that size: a space, or a jump back, that ends a piece
SAME_ROW = 0.35         # x that size: pieces whose baselines are this near stand in one row
IN_ROW = 0.75           # ... and what is this near to the baseline of a row of text
BESIDE = 1.5            # ... and this near to its end belongs to it
ENOUGH = 20             # letters that tell the baseline of a piece
TALL = 1.5              # x that size: a taller character (a bracket, a sum) does not say where its piece stands
ROW_SPACE = 1.0         # x that size: the parts of one formula are no further apart
INDENT = 0.7            # x that size: a formula starts this far right of the edge of its column
MIDDLE = 0.3            # x that size: the middle of small letters over their baseline
UP, DOWN = 0.75, 0.25   # x that size: a row of text reaches this far over and under its baseline
APART = 1.3             # x the usual distance of two lines: a line this far from the one above is set apart
NUMBER_EDGE = 5.0       # x that size: the number of a formula ends this near to the right edge
# signs of a relation in what is no formula: a group size or a P value, a limit, a mutation ("175C>T"),
# a value ("HR = 0.94 (0.53", but not "y = 0.37x" or "= 3 / 4")
VALUES = re.compile(r"\b[nNpP]\s?[=<>\u2264\u2265]\s?[\d.,\u00a0 ]*\d|[<>\u2264\u2265~\u223c]\s?\d[\d.,]*|[ACGT]>[ACGT]\b"
                    r"|=\s?[-\u2212\u2013+]?\s?\d[\d.,]*(?![\w.,]|\s?[+\u00d7x*/\u00b7\u2212\u2217-]\s?[\w(])")
# an address on the web, a line of a program
OTHER = re.compile(r"https?:|www\.|\bdoi\b|(?<!\d)10\.\d{4,}/|[?&]\w+=|[a-z]_[a-z_]+\s*=", re.I)
TEXT_WORDS = 3          # words of a row of running text
WORD = re.compile(r"[^\W\d_]{3,}")
# names of functions and the like, which are no words of a sentence
FUNCTION = re.compile(r"(?:arc)?(?:sin|cos|tan)h?|exp|log|max|min|lim|sup|inf|arg|argmax|argmin|det|var|cov|"
                      r"diag|mod|sgn|sign|rank|erf|for|and|otherwise|subject|with|where|all|else|such|that", re.I)
# the first words of a sentence, no function: "where x is", "Here"
OPENS = re.compile(r"(?!(?:sin|cos|tan|exp|log|max|min|lim|sup|inf|arg|det|var|cov)\b)[a-z]{2,}\b|[A-Z][a-z]+[,:]?(?:\s+[a-z]{2,}\b|$)")
# ... and those of a sentence, which a formula written in words does not have
SENTENCE = re.compile(r"\b(?:we|is|are|was|were|this|that|which|have|has|be|been|can|it|its|our|if|by|from|follows?|given|let|then)\b", re.I)
RELATION = re.compile("[=<>~\u2190-\u21ff\u2208\u2211\u220f\u222b\u223c\u2248\u2245\u2261\u2264\u2265\u221d\u2a7d\u2a7e]")
NUMBER = re.compile(r"[(\[]\s*(?:Eq(?:uation|n)?\b\.?\s*)?((?:[A-Z]{1,2}[.\s]?)?[1-9]\d{0,2}(?:[.\u2013-]\d{1,3})*\s?[a-z]?['\u2032*]?)\s*[)\]]\.?"
                    r"|Eq(?:uation|n)?\b\.?\s*(\d{1,3}[a-z]?)[.:]?")
ENDS_WITH_NUMBER = re.compile(rf"(?:{NUMBER.pattern})\s*$")
LEAD = (30, 20, 12)     # letters before a formula by which its sentence is found: the more the surer
PROSE = re.compile(r"\b[a-z]{2,}\b.*\b[a-z]{2,}\b|^[A-Za-z][a-z]+[:,]?$")   # a line with words, no part of a formula
# ("in 2 models": only capitals belong to a number)
ONE = r"[(\[]?\s*(?-i:[A-Z]{1,2}[.\s]?)?\d{1,3}(?:[.\u2013-]\d{1,3})*(?:[A-Za-z]\b)?['\u2032*]?\s*[)\]]?"
# "Eq. (3)", "Equations 3 and 4", "Eqs. (3)-(5)"
CITES = re.compile(rf"\b(?:Eqs?|Eqns?|Equations?|Formulas?|Formulae)\b\.?\s*({ONE}(?:\s*(?:,\s*and|,|;|and|&|to|[\u2013-])\s*{ONE})*)", re.I)
# ... of numbers that differ in the last part only: "(3)-(5)", "(2.1) to (2.4)", "A1-A3"
RANGE = re.compile(r"(?<![\w.])((?:[A-Z]{1,2}[.\s]?)?(?:\d+\.)*)(\d+)[)\]]?\s*(?:to|[\u2013-])\s*[(\[]?\1(\d+)(?![\da-z]|\.\d)")
LONGEST_RANGE = 30


def columns(pages, body):
    """For each page (its lines) the (left, right) of its columns: where the
    lines of running text start and end. One around two others (an abstract
    over two columns) is one too; a formula belongs to the narrowest. The
    whole paper says which there are: on a page full of formulas few lines
    show it."""
    found, on = [], [set() for _ in pages]
    for n, lines in enumerate(pages):
        for ln in lines:
            if len(ln.text) < COLUMN_LINE or ln.angle in SIDEWAYS or ln.size < SMALL * body:
                continue
            for k, c in enumerate(found):
                if abs(c[0] - ln.left) <= EDGE * body and abs(c[1] - ln.right) <= EDGE * body:
                    break
            else:
                k = len(found)
                found.append([ln.left, ln.right, 0])
            found[k][2] += 1
            on[n].add(k)
    # long formulas and the lines of a list also share an edge with their column
    good = {k for k, a in enumerate(found) if a[2] >= COLUMN_LINES and not any(
        a[2] < b[2] and (abs(a[0] - b[0]) <= EDGE * body or abs(a[1] - b[1]) <= EDGE * body)
        and b[0] - EDGE * body <= a[0] and a[1] <= b[1] + EDGE * body for b in found)}
    for own, lines in zip(on, pages):
        own |= {k for k in good if found[k][2] >= SURE_COLUMN and sum(
            abs(ln.left - found[k][0]) <= EDGE * body and ln.right <= found[k][1] + EDGE * body
            for ln in lines) >= COLUMN_LINES}
    return [[tuple(found[k][:2]) for k in sorted(own & good)] for own in on]


def is_ink(char):
    """Whether a character is on the page: no space, no hyphen at a line's end."""
    return not char[0].isspace() and char[0] != "\ufffe"


class Piece:
    """Characters of a line that stand next to each other. base: the height
    of the line on which they stand; tall: it is one tall sign (a bracket)."""

    def __init__(self, line, chars, body, baseline):
        ink = [c for c in chars if is_ink(c)]
        even = [c for c in ink if c[4] - c[2] <= TALL * body] or ink
        self.line = line
        self.text = "".join(c[0] for c in chars).replace("\ufffe", "").strip()
        self.left, self.right = min(c[1] for c in ink), max(c[3] for c in ink)
        self.bottom, self.top = min(c[2] for c in ink), max(c[4] for c in ink)
        self.tall = len(even) == len(ink) and even[0][4] - even[0][2] > TALL * body
        # not that of its raised letters, which may be more; some letters of a long piece tell it
        tell = [c for c in even if c[4] - c[2] >= SMALL * body] or even
        bases = sorted(map(baseline, tell[::1 + len(tell) // ENOUGH]))
        self.base = (self.top + self.bottom) / 2 - MIDDLE * body if self.tall else bases[len(bases) // 2]
        heights = sorted(c[4] - c[2] for c in even)
        self.size = heights[-1] if len(even) < 3 else heights[len(heights) * 3 // 4]
        self.low, self.high = min(c[2] for c in even), max(c[4] for c in even)


def pieces(lines, body, baseline, skip):
    """The lines cut at wide spaces and where the text jumps back (the
    next line after a hyphen; a part of a formula). skip(text): whether a
    line is a running header or footer."""
    out = []
    for k, ln in enumerate(lines):
        if ln.angle in SIDEWAYS or not ln.text or skip(ln.text):
            continue
        part, last = [], None
        for c in ln.chars:
            if is_ink(c):
                if last and (c[1] - last[3] > CUT * body or last[1] - c[1] > CUT * body):
                    out.append(Piece(k, part, body, baseline))
                    part = []
                last = c
            if last:
                part.append(c)
        if part:
            out.append(Piece(k, part, body, baseline))
    return out


def words(text):
    return [w for w in WORD.findall(text) if not FUNCTION.fullmatch(w)]


class Row:
    """A row of running text of a column."""

    def __init__(self, own):
        self.own = own
        self.base = own[0].base
        self.left, self.right = min(p.left for p in own), max(p.right for p in own)
        self.text = " ".join(p.text for p in sorted(own, key=lambda p: p.left))


def text_rows(own, left, right, body):
    """(rows of running text from top to bottom, the pieces that are none)."""
    rows, rest = [], []
    for p in sorted(own, key=lambda p: -p.base):
        if p.size < SMALL * body or not (WORD.search(p.text) or p.left - left <= INDENT * body and OPENS.match(p.text)):
            rest.append(p)
        elif rows and abs(rows[-1][0].base - p.base) <= SAME_ROW * body:
            rows[-1].append(p)
        else:
            rows.append([p])
    text = []
    for row in map(Row, rows):
        if (len(words(row.text)) >= TEXT_WORDS
                or row.left - left <= INDENT * body and (OPENS.match(row.text) or SENTENCE.search(row.text))):
            text.append(row)
        else:
            rest += row.own
    lead = usual_distance(text)
    for k, row in enumerate(text):
        # a formula in words: "Cell viability (%) = living cells / all cells"
        if (RELATION.search(row.text) and not SENTENCE.search(row.text) and row.left - left > EDGE * body
                and (k == 0 or text[k - 1].base - row.base > APART * lead)
                and (right - row.right > EDGE * body or any(is_number(p, right, body) for p in rest + row.own
                                                           if abs(p.base - row.base) <= IN_ROW * body))):
            rest += row.own
            row.own = []
    # ... and what stands over and under the line of its fraction
    signs = [p for p in rest if RELATION.search(p.text)]
    for row in text:
        if row.own and not SENTENCE.search(row.text) and right - row.right > EDGE * body and any(
                SAME_ROW * body < abs(p.base - row.base) <= BESIDE * body and p.left + EDGE * body < row.left for p in signs):
            rest += row.own
            row.own = []
    text = [row for row in text if row.own]
    more = True
    while more:
        more, left_over = False, []
        for p in rest:
            row = min(text, key=lambda r: abs(r.base - p.base), default=None)
            if (row and abs(row.base - p.base) <= IN_ROW * body and p.left - row.right <= BESIDE * body
                    and row.left - p.right <= BESIDE * body and not is_number(p, right, body)):
                row.left, row.right, more = min(row.left, p.left), max(row.right, p.right), True
                row.own.append(p)
            else:
                left_over.append(p)
        rest = left_over
    return text, rest


def usual_distance(rows):
    """The distance of two lines of running text: a small one, as formulas
    and headings stand between many of the rows."""
    steps = sorted(a.base - b.base for a, b in zip(rows, rows[1:]))
    return steps[len(steps) // 4] if steps else 0


def is_number(p, right, body):
    """The number of a formula: "(3)" at the right end of its column."""
    return bool(NUMBER.fullmatch(p.text)) and abs(p.right - right) <= NUMBER_EDGE * body


def may_have_one(lines):
    """Whether a page has a number of a formula or a sign of one at all: most
    have not, and need no closer look."""
    return any(ENDS_WITH_NUMBER.search(ln.text) or RELATION.search(VALUES.sub("", ln.text)) for ln in lines)


def find_equations(pages, body, baseline, skip=lambda text: False):
    """The formulas of a paper, a list of dicts with page (from 1), lines (the
    numbers of its lines in the page's lines), number ("3" of "(3)", or
    ""), text (as pdfium reads it), box (left, bottom, right, top) and before
    ([(page, text)]: what stands before it, the surest first).
    pages: the lines of running text of each page; body: the size of the
    running text; baseline(page, character): the height at which a character
    of these lines stands; skip(text): whether a line is a running header
    or footer."""
    if not body:
        return []
    out = []
    for n, (lines, cols) in enumerate(zip(pages, columns(pages, body))):
        inside, found = {}, []
        for p in pieces(lines, body, partial(baseline, n), skip) if cols and may_have_one(lines) else []:
            at = [c for c in cols if c[0] - 2 * body <= p.left and p.right <= c[1] + 2 * body]
            if at:
                inside.setdefault(min(at, key=lambda c: c[1] - c[0]), []).append(p)
        for (left, right), own in inside.items():
            text, rest = text_rows(own, left, right, body)
            for block in blocks(rest, text, body):
                for part in by_number(block, right, body):
                    found += equation(part, text, left, right, body)
        out += [dict(e, page=n + 1, before=[(n + 1, e["before"])] if e["before"] else [])
                for e in sorted(found, key=lambda e: min(e["lines"]))]
    formulas = {(e["page"], k) for e in out for k in e["lines"]}
    for e in out:
        for without in (formulas, ()):
            e["before"] += lines_before(pages, e["page"], min(e["lines"]), without, skip)
    return out


def lines_before(pages, page, first, formulas, skip):
    """[(page, text)] of the lines before line first of a page, back to the
    page before: for a formula at the top of its column. formulas: the (page,
    line) of all formulas, for the lines of running text only; () for all
    lines, as "where" or "which gives" between two formulas is too short to
    be found alone. skip(text): whether a line is a running header or footer."""
    text, on = "", None
    while page and len(letters(text)) < LEAD[0]:
        if not first:
            page -= 1
            first = len(pages[page - 1]) if page else 0
            continue
        first -= 1
        line = pages[page - 1][first].text
        if not skip(line) and (not formulas or (page, first) not in formulas and PROSE.search(line)):
            text, on = f"{line} {text}", on or page
    return [(on, text)] if text else []


def letters(text):
    """The letters and digits of a text, in small letters."""
    return "".join(c for c in plain_letters(text).lower() if c.isalnum())


class Sentences:
    """The sentences of a paper, to be found by their letters."""

    def __init__(self, sentences):
        """sentences: dicts with id, page and text, in the order of the paper."""
        self.all = sentences
        self.starts, parts, n = [], [], 0
        for s in sentences:
            self.starts.append(n)
            parts.append(letters(s["text"]))
            n += len(parts[-1])
        self.letters = "".join(parts)

    def ending(self, text, page):
        """The sentence in which the last letters of a text on this page
        stand (it may start on the page before), or None."""
        wanted = letters(text)
        for n in LEAD:
            if len(wanted) < n:
                continue
            found, at = [], self.letters.find(wanted[-n:])
            while at >= 0:
                s = self.all[bisect_right(self.starts, at + n - 1) - 1]
                if abs(s["page"] - page) <= 1:
                    found.append(s)
                at = self.letters.find(wanted[-n:], at + 1)
            if found:
                return min(found, key=lambda s: (abs(s["page"] - page), s["page"]))
        return None


def plain_number(number):
    return re.sub(r"[\s.()\[\]]+", ".", number.replace("\u2013", "-").replace("\u2032", "'")).strip(".").lower()


def cited_numbers(text, known):
    """The numbers of formulas that a sentence names, of the known ones."""
    out = set()
    for m in CITES.finditer(text):
        whole = [plain_number(x) for x in re.findall(ONE, m.group(1))]
        out.update(x for x in whole if x in known)
        for start, a, b in RANGE.findall(m.group(1)):
            if plain_number(f"{start}{a}-{b}") not in known and 0 < int(b) - int(a) <= LONGEST_RANGE:
                out.update(known.intersection(plain_number(f"{start}{k}") for k in range(int(a), int(b) + 1)))
    return out


def link(equations, sentences):
    """For each formula (the sentence before it or None, the sentences that
    name it by its number), as ids. A number that two formulas have (an
    appendix that starts again) says nothing."""
    paper = Sentences(sentences)
    numbers = [plain_number(e["number"]) for e in equations]
    known = {n for n in numbers if n and numbers.count(n) == 1}
    named = {n: [] for n in known}
    for s in sentences if known else []:
        for n in cited_numbers(s["text"], known):
            named[n].append(s["id"])
    out = []
    for e, n in zip(equations, numbers):
        before = next(filter(None, (paper.ending(text, page) for page, text in e["before"])), None)
        out.append((before["id"] if before else None, named.get(n, [])))
    return out


def blocks(rest, text, body):
    """The pieces left over in groups: no row of text between them, and no
    more than ROW_SPACE."""
    out = []
    for p in sorted(rest, key=lambda p: -p.high):
        if out and low - p.high <= ROW_SPACE * body and not any(
                p.base < row.base < out[-1][-1].base for row in text):
            out[-1].append(p)
            low = min(low, p.low)
        else:
            out.append([p])
            low = p.low
    return out


def by_number(block, right, body):
    """A block with several numbers cut between them, where the space is
    widest."""
    numbers = sorted((p.base for p in block if is_number(p, right, body)), reverse=True)
    out, rest = [], sorted(block, key=lambda p: -p.base)
    for a, b in zip(numbers, numbers[1:]):
        if a - b <= SAME_ROW * body:
            continue
        best, cut = None, None
        for k in range(1, len(rest)):
            if not a >= rest[k - 1].base or not rest[k].base >= b:
                continue
            space = min(p.low for p in rest[:k]) - max(p.high for p in rest[k:])
            if best is None or space > best:
                best, cut = space, k
        if cut:
            out.append(rest[:cut])
            rest = rest[cut:]
    return out + [rest]


def equation(block, text, left, right, body):
    """[the formula] of a block, or [] when it is none."""
    number = next((next(filter(None, NUMBER.fullmatch(p.text).groups())) for p in block if is_number(p, right, body)), "")
    own = [p for p in block if not is_number(p, right, body)]
    said = " ".join(p.text for p in own)
    if (OTHER.search(said) or len(re.sub(r"\W", "", said)) < 2
            or not number and (SENTENCE.search(said) or not RELATION.search(VALUES.sub("", said)))):
        return []
    # where its first and its last row stand: not a raised letter
    bases = [p.base for p in own if p.size >= SMALL * body and not p.tall] or [p.base for p in own]
    top, bottom = max(bases), min(bases)
    above = min((r.base for r in text if r.base > top), default=None)
    below = max((r.base for r in text if r.base < bottom), default=None)
    apart = above is not None and above - top > APART * usual_distance(text)
    if min(p.left for p in own) - left < INDENT * body and not number and not apart:
        return []
    # the box of a tall character is larger than what is seen of it
    high = max(min(p.top, p.base + (1 + MIDDLE) * body) if not p.tall else min(p.top, p.base + 2 * body) for p in block)
    low = min(max(p.bottom, p.base - MIDDLE * body) if not p.tall else max(p.bottom, p.base - TALL * body) for p in block)
    if above is not None:
        high = max(min(high, above - DOWN * body), top)
    if below is not None:
        low = min(max(low, below + UP * body), bottom)
    over = [r.text for r in text if r.base > top][-3:]
    return [dict(lines=sorted({p.line for p in block}), number=number, text=said, before=" ".join(over),
                 box=(min(p.left for p in block), low, max(p.right for p in block), high))]
