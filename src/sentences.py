"""The text of lines and sentences: hyphens, ligatures, words broken at
the end of a line (Vocabulary), and cutting a text into sentences.
Used for PDFs and for XML. Standard library only.
"""
import functools
import re
import statistics
import unicodedata
from collections import Counter

if __package__:
    from .section_names import common_part
else:
    from section_names import common_part


# pdfium puts this character where a line ended with a hyphen, and joins
# the two lines. The hyphen may be real ("self-management") or only a
# break inside a word ("qual-itative").
BREAK = "\ufffe"  # written as an escape so editors cannot change it

# Words that end with a period but do not end a sentence
ABBREVIATIONS = {
    "al", "e.g", "i.e", "eg", "ie", "cf", "vs", "etc", "fig", "figs", "no",
    "nos", "vol", "pp", "p", "ed", "eds", "approx", "dr", "prof", "st",
    "table", "ref", "refs", "suppl", "appx", "ch", "sec",
    # v0.38: company names and versions in brackets, months, titles
    "ltd", "inc", "corp", "co", "reg", "ver", "dept", "univ",
    "jan", "feb", "mar", "apr", "aug", "sept", "oct", "nov", "dec",
    "mr", "ms", "mrs",
    # December 2026: "the U.S. Department of Defense", "given in Eq. (5)"
    "u.s", "u.k", "eq", "eqs", "eqn", "eqns",
}

# the common heading names and the part each starts (section_names)
# Numbered headings: "2 | METHODS", "2.4 | Screening", "1. Method", "2.4 Screening"
NUMBERED = re.compile(
    r"^(?P<num>\d{1,2}(?:\.\d{1,2})*)(?P<sep>\.?\s*\|\s*|\.\s*|\s+)(?P<title>[A-Z].*)$")


def common_heading(title, buffer, next_line):
    """A line with only a common name ("Methods", "FINDINGS") is a heading if
    it starts with a capital letter and, in the middle of a sentence, the
    next line starts with a capital letter or a number too. So a word left
    alone on a line by a column break ("...we report the / findings / of")
    does not start a new part."""
    if not common_part(title) or not title[:1].isupper():
        return False
    if not buffer or ENDS_SENTENCE.search(buffer):
        return True
    return next_line is None or bool(re.match(r"[A-Z0-9]", next_line))


def heading_part(line):
    """The part a common heading line starts (numbered or not), or None."""
    m = NUMBERED.match(line)
    return common_part(m.group("title") if m else line)


# A small number right after the period is a citation in superscript ("Dedoose.35")
# (or, in XML, a number in brackets: "Rayyan.[3] Two reviewers")
# Superscript digits (pdf_reading.superscripts) may also be groups with a
# space between ("appendix 1).\u00b2\u2074 \u00b2\u2075 The ...")
SUP = r"[\u00b9\u00b2\u00b3\u2070\u2074-\u2079]"
SUPERSCRIPT = (r"(?:(?:(?<=[A-Za-z)%][.!?])|(?<=[.!?][\"'’”]))(?:\d{1,3}(?:[,–-]\d{1,3})*"
               r"|" + SUP + r"{1,3}(?:(?:[,–-]|\s)" + SUP + r"{1,3})*"
               r"|\[\d{1,3}(?:\s*[,–-]\s*\d{1,3})*\]))?")

# A citation in brackets ("described? [34].") does not start a sentence
SENTENCE_END = re.compile(r"[.!?][\"')\]’”]*" + SUPERSCRIPT +
                          r"\s+(?!\[\d)(?=[\"'(\[‘“]?[A-Z0-9])")
ENDS_SENTENCE = re.compile(r"[.!?:][\"')\]’”]*" + SUPERSCRIPT + r"$")

# First parts of words that are usually written with a hyphen
HYPHEN_PREFIXES = {"self", "non", "meta", "semi", "multi", "cross", "quasi", "well",
                   "intra"}

# ... and these when the next letter is the same vowel (re-engage, co-occur)
SAME_VOWEL_PREFIXES = {"re", "co", "pre", "de"}

# Second parts of words that are usually written with a hyphen
HYPHEN_SUFFIXES = {"based", "related", "focused", "enabled", "specific", "level",
                   "term", "scale", "wide", "oriented", "centred", "centered", "led",
                   "driven", "informed", "reported", "making", "like", "free"}

# Hyphen-like characters that dictionaries should see as "-": hyphen
# U+2010, non-breaking hyphen U+2011, minus sign U+2212. En and em dashes
# are kept (they join number ranges and clauses).
HYPHENS = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2212": "-"})


def normalise_hyphens(text):
    return text if text.isascii() else text.translate(HYPHENS)


def _norm(line):
    """The line in small letters, with # for each number and without a
    page number at either end (left on even pages, right on odd ones)."""
    text = re.sub(r"\d+", "#", _tidy(line.strip()).lower())
    if ("#" in (text[:1], text[-1:]) and len(text.split()) >= 4
            and sum(c.isalpha() for c in text) >= 4):
        text = re.sub(r"^# ?\|? |[ |]+#$", "", text)
    return text


# A caption's label alone on its line ("FIGURE 1", "Table 2 (continued)"),
# as _norm gives it: the same on every page, but no running header
BARE_LABEL = re.compile(r"(?:e?table|e?figure|fig\.?)\s*#\s*[.:|]?(?:\s*\(?cont(?:inued|\.)?\)?)?")
EDGE_LINES = 3   # lines at the top and the bottom of a page that may be headers
SAME_PLACE = 2.0    # points: a footer stands at one height on all pages, but for this
SHUFFLED = 4     # words: so many, in another order, are the same footer


def edge(lines):
    filled = [ln for ln in lines if ln]
    return filled[:EDGE_LINES] + filled[-EDGE_LINES:]


def words_of(norm):
    """The words of a normalised line without the numbers alone, sorted:
    "Doe et al. | Halls 2020" and "Halls 2020 | Doe et al." are the same line,
    on odd and even pages. For a line of few words, or of numbers only, the line."""
    words = norm.split()
    named = sorted(w for w in words if w != "#")
    return " ".join(named) if named and len(words) >= SHUFFLED else norm


def repeated_lines(split, heights=None):
    """Normalised lines that repeat at the top or bottom of many pages
    (running headers and footers). split: the lines of each page. heights:
    how high each line stands; with them, more lines than EDGE_LINES can be
    footers, when only footers follow on the page and they stand at the same
    height on all pages (the last rows of tables do not)."""
    if len(split) < 3:
        return set()

    def candidates(ln):
        # the whole line, and any text after a break mark (a glued footer)
        yield ln
        yield from ln.split(BREAK)[1:]
    norms = [{_norm(c) for ln in edge(lines) for c in candidates(ln)} for lines in split]
    counts = Counter(w for page in norms for w in {words_of(n) for n in page})
    least = enough_pages(len(split))
    found = {n for page in norms for n in page if counts[words_of(n)] >= least and not BARE_LABEL.fullmatch(n)}
    more = found if heights else None
    while more:
        above = [(n, height) for lines, page in zip(split, heights)
                 for n, height in last_line(lines, page, repeated_test(found))]
        counts = Counter(n for n, _ in above)
        usual = {n: statistics.median(h for m, h in above if m == n) for n in counts}
        counts = Counter(n for n, h in above if abs(h - usual[n]) <= SAME_PLACE)
        more = {n for n, c in counts.items() if c >= least and not BARE_LABEL.fullmatch(n)} - found
        found |= more
    return found


def enough_pages(pages):
    """On how many pages a running header or footer stands at least. Odd and
    even pages often have different headers, and the first page often has none:
    a 10-page paper may show each header on only 4 pages (3, 5, 7, 9). So a
    little under half the pages is enough."""
    return max(3, (pages - 1) // 2)


def running_by_place(pages):
    """For each page, the numbers of its lines that are running headers or
    footers by their place: among the EDGE_LINES highest or lowest lines of the
    page, and with the same words (words_of) at the same height on enough
    pages. The file can have such a line in the middle of the text, where
    repeated_lines does not look. pages: for each page, the
    (text, top, bottom) of its lines; None for a line that does not count."""
    found = [set() for _ in pages]
    if len(pages) < 3:
        return found
    places = {}
    for n, lines in enumerate(pages):
        flat = [k for k, ln in enumerate(lines) if ln and ln[0].strip()]
        highest = sorted(flat, key=lambda k: -lines[k][1])[:EDGE_LINES]
        lowest = sorted(flat, key=lambda k: lines[k][2])[:EDGE_LINES]
        for k in {*highest, *lowest}:
            text = _norm(lines[k][0])
            if text != "#" and not BARE_LABEL.fullmatch(text):
                places.setdefault(words_of(text), []).append((n, k, lines[k][2]))
    for stands in places.values():
        for n, k, height in stands:
            if len({m for m, _, other in stands if abs(other - height) <= SAME_PLACE}) >= enough_pages(len(pages)):
                found[n].add(k)
    return found


def footers(lines, repeated):
    """How many of the last lines of a page are running footers. A line that
    comes twice is text."""
    seen = set()
    for k, ln in enumerate(reversed(lines)):
        if ln and (not repeated(ln) or _norm(ln) in seen):
            return k
        seen.add(_norm(ln))
    return len(lines)


def last_line(lines, heights, repeated):
    """[(normalised line, its height)] of the last line of a page above its
    footers; empty without any, or when the page has no footer."""
    k = len(lines) - footers(lines, repeated) - 1
    return [(_norm(lines[k]), heights[k])] if 0 <= k < len(lines) - 1 else []


def repeated_test(repeated):
    """A function: line -> True if it is a running header or footer
    (repeated: from repeated_lines) or a page number. The answers are kept:
    pdf_tables.find_floats asks for the same lines again and again."""
    return functools.lru_cache(maxsize=None)(
        lambda ln: bool(re.fullmatch(r"\d{1,4}", ln)) or _norm(ln) in repeated)


# Ligatures in the fonts of Royal Society of Chemistry PDFs: private
# characters without a Unicode meaning ("signi\ue103cant", "a\ue09der")
LIGATURES = {"\ue103": "fi", "\ue104": "fl", "\ue09d": "ft", "\ue098": "fh"}
LIGATURE = re.compile("(?<=[A-Za-z])[%s]|[%s](?=[a-z])" % (("".join(LIGATURES),) * 2))


def spell_ligatures(text):
    """LIGATURES beside a letter, spelled out."""
    if text.isascii() or not any(ch in text for ch in LIGATURES):
        return text
    return LIGATURE.sub(lambda m: LIGATURES[m.group()], text)


# Characters of a font style: joined letters ("\ufb01") and mathematical
# letters and digits ("\U0001d6d8", "\U0001d7cf"), as their plain letters
STYLED = re.compile("[\ufb00-\ufb06\u210e\U0001d400-\U0001d7ff]")

# A sharp s in place of a beta: "TGF-\u00df1", "IL-1\u00df", "A\u00df42", "\u00df-cell", not
# "Stra\u00dfe" or a word broken at a hyphen ("au-\u00dferdem")
SHARP_S = re.compile(r"(?<![^\W\d_])(?<![a-z]-)\u00df|(?<=[a-z]-)\u00df(?![a-z])|(?<=[A-Z])\u00df(?![^\W\d_])")


# A 10 that may have an exponent: not the end of a longer number ("110",
# "0.10") or of a name ("CD10", "IL-10"), but also after a letter x ("5x10")
TEN = r"(?:(?<![^\W_])(?<![.,])(?<![^\W\d_]-)|(?<=[\s\d(][xX\u0445\u0425])|(?<=^[xX\u0445\u0425]))10"
SIGNS = "-+\u2010\u2011\u2012\u2013\u2212"       # of an exponent: hyphens, a dash, a minus
TIMES = "\u00d7xX\u0445\u0425*\u00b7\u22c5\u2219\u2217\u2022"     # written between a number and its power of ten
RAISED = str.maketrans("\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079", "0123456789")
_RAISED = "[\u2070\u00b9\u00b2\u00b3\u2074-\u2079]"
# (raised numbers with a comma or a dash between them, "10" and "1,2", are citations)
RAISED_POWER = re.compile(f"({TEN})\\^?([{SIGNS}\u207a\u207b]?)({_RAISED}{{1,3}})(?!{_RAISED}|[{SIGNS}\u207b,;]\\s?{_RAISED})")


def exponent_sign(sign):
    """The sign of an exponent as it is written: "-", "+" or nothing."""
    return sign if sign in ("", "+") else "+" if sign == "\u207a" else "-"


# signs that look like a Greek letter and are given for it: fonts call the letter
# "Delta" U+2206 (the increment sign) and "mu" U+00B5 (the micro sign)
GREEK = str.maketrans({"\u2206": "\u0394", "\u00b5": "\u03bc"})


def plain_letters(text):
    """The text with STYLED characters as plain letters and digits, a
    letter with its accent as one character (NFC: "e" + U+0301 is U+00E9),
    the Greek letters of GREEK, a beta for each SHARP_S, and a power of ten in raised characters
    ("10\u207b\u2075") as "10^-5" (used for PDF and XML text)."""
    if text.isascii():
        return text
    text = unicodedata.normalize("NFC", text)
    if "\u2206" in text or "\u00b5" in text:
        text = text.translate(GREEK)
    text = STYLED.sub(lambda m: unicodedata.normalize("NFKC", m.group()), text)
    if "10" in text:
        text = RAISED_POWER.sub(lambda m: f"{m[1]}^{exponent_sign(m[2])}{m[3].translate(RAISED)}", text)
    return SHARP_S.sub("\u03b2", text) if "\u00df" in text else text


def _tidy(ln):
    """A line as pdfium gives it, before lines are joined: plain_letters
    and spell_ligatures, zero-width spaces (U+200B) and soft hyphens
    (U+00AD) left out, a soft hyphen at the end a line-end break (BREAK,
    so the word is joined), and the hyphens of HYPHENS made "-" (so a
    word broken at a hyphen U+2010 is joined as one broken at "-")."""
    if ln.isascii():        # most lines: nothing to do
        return ln
    ln = spell_ligatures(plain_letters(ln.replace("\u200b", "")))
    if ln.endswith("\u00ad"):
        ln = ln[:-1] + BREAK
    return ln.replace("\u00ad", "").translate(HYPHENS)


class Vocabulary:
    """Words used in the paper. Used to decide if a hyphen at a line end
    is part of the word."""

    def __init__(self, pages):
        # as the lines are tidied before they are joined (_tidy)
        text = re.sub("\u00ad(?=[\r\n]|$)", BREAK, "\n".join(pages).replace("\u200b", "")).replace("\u00ad", "")
        text = spell_ligatures(plain_letters(text)).translate(HYPHENS)
        clean = re.sub(r"\S*" + BREAK + r"\S*", " ", text)  # drop broken words
        clean = re.sub(r"\S*-\s*[\r\n]+\S*", " ", clean)     # and words broken by a plain hyphen
        self.hyphenated = set()
        for m in re.finditer(r"[A-Za-z]+(?:-[A-Za-z]+)+", clean):
            parts = m.group(0).lower().split("-")
            self.hyphenated.update(f"{x}-{y}" for x, y in zip(parts, parts[1:]))
        self.words = {w.lower() for w in re.findall(r"[A-Za-z]+", clean)}

    def keep_hyphen(self, left, right, in_compound=False):
        """left and right are the letters before and after the break.
        in_compound: the word before the break already has a hyphen."""
        a, b = left.lower(), right.lower()
        if not a or not b:
            return bool(a or b)
        if left.isupper() and right.isupper() and a + b in self.words:
            return False                               # THEMA-TIC in a heading
        if right[0].isupper():
            return True                                # Hallum-Montes
        if len(left) >= 2 and left.isupper():
            return True                                # HIV-related
        if f"{a}-{b}" in self.hyphenated:
            return True                                # used with a hyphen elsewhere
        if a + b in self.words:
            return False                               # used as one word elsewhere
        if in_compound:
            return True                                # line-by-line
        if b in HYPHEN_SUFFIXES:
            return True                                # household-based
        if a.endswith("ly") and len(a) >= 5 and len(b) >= 4 and a in self.words:
            return True                                # previously-validated
        if len(a) >= 3 and len(b) >= 3 and a in self.words and b in self.words:
            return True                                # patient-clinician
        if a in SAME_VOWEL_PREFIXES and b[0] == a[-1]:
            return True                                # re-engagement, co-occur
        return a in HYPHEN_PREFIXES                    # self-management


def join_break(left, right, vocab):
    """Join two pieces of text split at a line-end hyphen."""
    a = re.search(r"[A-Za-z]*$", left).group(0)
    b = re.match(r"[A-Za-z]*", right).group(0)
    in_compound = "-" in re.search(r"\S*$", left).group(0)
    return left + ("-" if vocab.keep_hyphen(a, b, in_compound) else "") + right


def resolve_breaks(line, vocab):
    """Resolve the BREAK marks that pdfium put inside a line."""
    line = spell_ligatures(line)
    while BREAK in line:
        left, right = line.split(BREAK, 1)
        line = join_break(left, right, vocab)
    return line


BRACKET_PAIRS = {"()": re.compile(r"[()]"), "[]": re.compile(r"[\[\]]")}


def in_open_bracket(segment):
    """True if segment ends inside a parenthesis or square bracket
    opened at most 120 characters before its end ("(QSR International
    Pty Ltd. Version 12)", "[e.g. Smith et al. 2020]"). The limit keeps
    a bracket that is never closed from joining many sentences. (v0.38)"""
    for (opening, _), either in BRACKET_PAIRS.items():
        if opening not in segment:
            continue
        depth, last_open = 0, -1
        for m in either.finditer(segment):
            if m.group() == opening:
                if depth == 0:
                    last_open = m.start()
                depth += 1
            elif depth > 0:
                depth -= 1
        if depth > 0 and (len(segment) - last_open) <= 120:
            return True
    return False


# words that often start a sentence and are not a name
OPENING_WORDS = {"the", "this", "these", "those", "that", "we", "in", "an", "all",
                 "of", "for", "it", "its", "there", "our", "each", "no", "most",
                 "both", "after", "before", "data", "patients", "participants"}


def label_ends(before, after):
    """Whether a sentence ends at a capital letter after a word in lower
    case ("in group A. The ...", "hepatitis B. Most ..."): the next word
    is one that starts sentences. Otherwise one capital letter is taken
    for an initial ("thank J. Smith", "Smith J. A trial")."""
    following = after.split()[:1]
    return (len(before) >= 2 and re.fullmatch(r"[A-Z]\.?", before[-1]) is not None
            and re.fullmatch(r"[a-z][a-z-]+", before[-2]) is not None
            and bool(following) and following[0].lower() in OPENING_WORDS
            and following[0][:1].isupper())


def split_sentences(text):
    """Return a list of (start offset, sentence)."""
    sentences, start = [], 0
    for m in SENTENCE_END.finditer(text):
        segment = text[start:m.start()]
        if in_open_bracket(segment):
            continue
        before = segment.split()
        # "(e.g." and "(Fig." are abbreviations too
        last = before[-1].lower().lstrip("(\"'[‘“").rstrip(".") if before else ""
        if last in ABBREVIATIONS or (re.fullmatch(r"[a-z]", last)
                                     and not label_ends(before, text[m.end():])):
            continue
        sentences.append((start, text[start:m.end()].strip()))
        start = m.end()
    if text[start:].strip():
        sentences.append((start, text[start:].strip()))
    return sentences
