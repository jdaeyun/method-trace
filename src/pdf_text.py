"""Turn the text layer of a PDF into a list of sentences with page numbers.

The rules are simple and deterministic. They do not use OCR, so pages
without a text layer give no sentences. Section names are a guess based
on short lines that look like headings.
"""
import functools
import hashlib
import re
import unicodedata
from collections import Counter

if __package__:                 # installed: methodtrace.pdf_text
    from .pdf_signs import BOLD
    from .profile_options import reading_option
    from .section_names import (METHODS_LIKE, REFERENCE_TITLES, common_part,
                                mend_spacing, top_level_part, unspace_heading)
else:                           # python src/pdf_text.py, or imported from src/
    from pdf_signs import BOLD
    from profile_options import reading_option
    from section_names import (METHODS_LIKE, REFERENCE_TITLES, common_part,
                               mend_spacing, top_level_part, unspace_heading)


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
    # December 2026: "the U.S. Department of Defense"
    "u.s", "u.k",
}
# the common heading names and the part each starts (section_names)
# Numbered headings: "2 | METHODS", "2.4 | Screening", "1. Method", "2.4 Screening"
NUMBERED = re.compile(
    r"^(?P<num>\d{1,2}(?:\.\d{1,2})*)(?P<sep>\.?\s*\|\s*|\.\s*|\s+)(?P<title>[A-Z].*)$")


BODY_PARTS = {"introduction", "methods", "results", "discussion"}
# Parts that a back-matter heading ("Ethics approval", "Abbreviations")
# may only interrupt: the next subheading that is not a common name goes
# back to the part before it. Not the Discussion, after which the back
# matter really starts.
INTERRUPTED_PARTS = {"introduction", "methods", "results"}
# ... if a later common heading starts a later body part, or if the
# back-matter heading comes within this many lines of the part's own
# heading ("Methods" then "Ethics approval" in papers with the Methods
# after the Discussion).
NOTE_LINES = 15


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


# Words a heading does not end with ("Department of Sexual and")
NOT_HEADING_END = {"and", "or", "of", "the", "a", "an", "in", "on", "for", "to",
                   "with", "by", "from", "at", "as", "&",
                   # v0.38: a line that ends with these runs on ("took
                   # place into" / "Excel")
                   "into", "via", "using", "through", "within", "between", "that",
                   "which", "were", "was", "are", "is", "be", "been", "have", "has",
                   "had", "not", "than", "but", "their", "our", "this", "these",
                   "those", "each", "such"}
# Start of a table or figure caption
CAPTION = re.compile(r"^(e?Table|TABLE|e?Figure|FIGURE|Fig\.)\s*((?:[A-Za-z]?\d+|[IVX]{1,5}(?![A-Za-z])))\b")
# A small number right after the period is a citation in superscript ("Dedoose.35")
# (or, in XML, a number in brackets: "Rayyan.[3] Two reviewers")
# Superscript digits (pdf_reading.superscripts) may also be groups with a
# space between ("appendix 1).\u00b2\u2074 \u00b2\u2075 The ...")
SUP = r"[\u00b9\u00b2\u00b3\u2070\u2074-\u2079]"
SUPERSCRIPT = (r"(?:(?<=[A-Za-z)][.!?])(?:\d{1,3}(?:[,–-]\d{1,3})*"
               r"|" + SUP + r"{1,3}(?:(?:[,–-]|\s)" + SUP + r"{1,3})*"
               r"|\[\d{1,3}(?:\s*[,–-]\s*\d{1,3})*\]))?")
# A citation in brackets ("described? [34].") does not start a sentence
SENTENCE_END = re.compile(r"[.!?][\"')\]’”]*" + SUPERSCRIPT +
                          r"\s+(?!\[\d)(?=[\"'(\[‘“]?[A-Z0-9])")
ENDS_SENTENCE = re.compile(r"[.!?:][\"')\]’”]*" + SUPERSCRIPT + r"$")
# ... a finished sentence (no colon): quotes, brackets and citations after
# the full stop allowed ('."', ".[12]", ".¹²")
FINISHED = re.compile(r"[.!?][\"')\]’”]*" + SUPERSCRIPT + r"$")
# First parts of words that are usually written with a hyphen
HYPHEN_PREFIXES = {"self", "non", "meta", "semi", "multi", "cross", "quasi", "well",
                   "intra"}
# ... and these when the next letter is the same vowel (re-engage, co-occur)
SAME_VOWEL_PREFIXES = {"re", "co", "pre", "de"}
# Second parts of words that are usually written with a hyphen
HYPHEN_SUFFIXES = {"based", "related", "focused", "enabled", "specific", "level",
                   "term", "scale", "wide", "oriented", "centred", "centered", "led",
                   "driven", "informed", "reported", "making", "like", "free"}


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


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


def edge(lines):
    filled = [ln for ln in lines if ln]
    return filled[:EDGE_LINES] + filled[-EDGE_LINES:]


def repeated_lines(split):
    """Normalised lines that repeat at the top or bottom of many pages
    (running headers and footers). split: the lines of each page."""
    if len(split) < 3:
        return set()

    def candidates(ln):
        # the whole line, and any text after a break mark (a glued footer)
        yield ln
        yield from ln.split(BREAK)[1:]
    counts = Counter(n for lines in split
                     for n in {_norm(c) for ln in edge(lines) for c in candidates(ln)})
    # Odd and even pages often have different headers, and the first
    # page often has none: a 10-page paper may show each header on only
    # 4 pages (3, 5, 7, 9). So a little under half the pages is enough.
    return {n for n, c in counts.items() if c >= max(3, (len(split) - 1) // 2)
            and not BARE_LABEL.fullmatch(n)}


def repeated_test(repeated):
    """A function: line -> True if it is a running header or footer
    (repeated: from repeated_lines) or a page number. The answers are kept:
    pdf_layout.find_floats asks for the same lines again and again."""
    return functools.lru_cache(maxsize=None)(
        lambda ln: bool(re.fullmatch(r"\d{1,4}", ln)) or _norm(ln) in repeated)


# Ligatures in the fonts of Royal Society of Chemistry PDFs: private
# characters without a Unicode meaning ("signi\ue103cant", "a\ue09der")
LIGATURES = {"\ue103": "fi", "\ue104": "fl", "\ue09d": "ft", "\ue098": "fh"}
LIGATURE = re.compile("(?<=[A-Za-z])[%s]|[%s](?=[a-z])" % (("".join(LIGATURES),) * 2))


def spell_ligatures(text):
    """LIGATURES beside a letter, spelled out."""
    if text.isascii():
        return text
    return LIGATURE.sub(lambda m: LIGATURES[m.group()], text)


# Characters of a font style: joined letters ("\ufb01") and mathematical
# letters and digits ("\U0001d6d8", "\U0001d7cf"), as their plain letters
STYLED = re.compile("[\ufb00-\ufb06\u210e\U0001d400-\U0001d7ff]")
# A sharp s in place of a beta: "TGF-\u00df1", "IL-1\u00df", "A\u00df42", "\u00df-cell", not
# "Stra\u00dfe" or a word broken at a hyphen ("au-\u00dferdem")
SHARP_S = re.compile(r"(?<![^\W\d_])(?<![a-z]-)\u00df|(?<=[a-z]-)\u00df(?![a-z])|(?<=[A-Z])\u00df(?![^\W\d_])")


def plain_letters(text):
    """The text with STYLED characters as plain letters and digits, and
    a beta for each SHARP_S (used for PDF and XML text)."""
    if text.isascii():
        return text
    text = STYLED.sub(lambda m: unicodedata.normalize("NFKC", m.group()), text)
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


# A rule drawn with characters, on a line of its own or after a heading
# ("Methods ——————————")
DRAWN_RULE = re.compile(r"\s*([\u2014\u2500_])\1{9,}$")


def page_lines(pages, repeated=None, styles=None):
    """Split pages into lines. Drop page numbers and lines that repeat on
    many pages (running headers and footers), and rules drawn with
    characters (DRAWN_RULE). Only the first and last
    EDGE_LINES lines of each page are counted and dropped: in a short paper
    a table column or a heading word ("Methods") may repeat in the body
    text, and must stay. repeated: the set of repeated lines, if it was
    found before (from the pages before tables and figures were taken
    out). styles: for each page, the style of each line (pdf_layout);
    with it, the styles of the kept lines are returned too."""
    # lines are tidied first (_tidy; _norm too, so a repeated line read
    # elsewhere still matches)
    split = [[DRAWN_RULE.sub("", _tidy(ln.strip())) for ln in re.split(r"\r\n|\r|\n", p)] for p in pages]
    if repeated is None:
        repeated = repeated_lines(split)
    result, result_styles = [], []
    for n, lines in enumerate(split):
        keep, keep_styles = [], []
        filled = [k for k, ln in enumerate(lines) if ln]
        edges = set(filled[:EDGE_LINES] + filled[-EDGE_LINES:])
        for k, ln in enumerate(lines):
            # pdfium can glue a footer to a line that ends with a hyphen:
            # "duration of patient<BREAK>Roland et al. Page 9"
            pos = ln.find(BREAK)
            while pos >= 0:
                if _norm(ln[pos + 1:]) in repeated:
                    ln = ln[:pos + 1]
                    break
                pos = ln.find(BREAK, pos + 1)
            if ln and not re.fullmatch(r"\d{1,4}", ln) and (
                    k not in edges or _norm(ln) not in repeated):
                keep.append(ln)
                if styles is not None:
                    page_styles = styles[n]
                    keep_styles.append(page_styles[k] if k < len(page_styles) else NO_STYLE)
        result.append(keep)
        result_styles.append(keep_styles)
    return (result, result_styles) if styles is not None else result


class Vocabulary:
    """Words used in the paper. Used to decide if a hyphen at a line end
    is part of the word."""

    def __init__(self, pages):
        text = spell_ligatures(plain_letters("\n".join(pages)))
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


# an award or trial number ("NIH R01HL000001"), or thanks to a funder over two
# lines: not a heading (is_heading)
AWARD = re.compile(r"\b[A-Z][A-Z\d]{0,4}\d{5,}\b|\b\d{7,}\b|\backnowledges?\b")


# A first word that is written so everywhere ("mTOR", "dsDNA"), in a line
# of three words or more (not a formula or a unit)
NAME_START = re.compile(r"[a-z]{1,3}[A-Z][\w-]*\s")


def small_start(line):
    """Whether a line starts with a small letter that no heading starts
    with ("mTOR inhibition reduces ..." may be one)."""
    return line[:1].islower() and not (
        NAME_START.match(line) and len(re.findall(r"[^\W\d_]{3,}", line)) >= 3)


def is_heading(line, next_line):
    """A short line, without end punctuation, followed by a capital letter."""
    unspaced = unspace_heading(line)
    if (common_part(unspaced) and line[:1].isupper()) or REFERENCE_TITLES.match(unspaced):
        return True
    words = line.split()
    return (0 < len(words) <= 8 and len(line) <= 60
            and line[0].isupper() and not re.search(r"[.,;:?!\-]$", line)
            and not FINISHED.search(line)       # a sentence that ends in ".[12]"
            and not AWARD.search(line)
            and words[-1].lower() not in NOT_HEADING_END
            and next_line is not None and next_line[:1].isupper())


def numbered_heading(line, top):
    """If line is a numbered heading that fits the numbering so far, return
    (numbers, title). top is the number of the last top-level section, or
    None. The numbers must go up one by one (1, 2, 3; 2.1 under 2), so a
    numbered list in the text is not taken as a heading."""
    m = NUMBERED.match(line)
    if not m:
        return None
    nums = [int(x) for x in m.group("num").split(".")]
    title = m.group("title").strip()
    if m.group("sep").strip() == "" and len(nums) == 1:
        # "7 Holl and Burnett" is a table row; "2 Methods" (Springer style)
        # is a heading if the title is a common or methods-like name, or
        # the next top-level number with a short title (v0.38)
        if not (common_part(title) or METHODS_LIKE.search(title)
                or (top is not None and nums[0] == top + 1 and len(title.split()) <= 8)):
            return None
    # a question ends a numbered list item, not a heading ("2. What helps?")
    if len(title.split()) > 14 or len(title) > 100 or re.search(r"[.,;?]$", title):
        return None
    if len(nums) == 1:
        ok = nums[0] == 1 if top is None else nums[0] in (top, top + 1)
        # a common name ("2 | METHODS") is a heading even when a numbered
        # list before it pushed the count too far; the count starts again
        # from it
        if not ok and top is not None and nums[0] < top and common_part(title):
            ok = True
    else:
        ok = nums[0] == top
    return (nums, title) if ok else None


# Numbered headings chosen for the whole paper at once
# (pdf_reading.heading_numbers): the longest chain of numbered lines whose
# numbers follow each other. A skipped heading costs CHAIN_GAP (at most
# CHAIN_MAX_GAP in one step); a chain that does not start at 1 costs
# CHAIN_GAP per number skipped at its start; a line named like a common part or a methods-like heading gains
# CHAIN_NAMED.
CHAIN_GAP = 0.4
CHAIN_NAMED = 0.5
CHAIN_MAX_GAP = 2


def chain_step(prev, nums):
    """The number of headings skipped going from heading prev to heading
    nums (lists of ints), or None if nums cannot follow prev. 2 follows
    1 or 1.3; 2.1 follows 2; 2.2 follows 2.1 or 2.1.4 (0 skipped); 3.4.1
    after 3.3 skips 3.4 (1); 2.1.5 after 2.1.2 skips two."""
    d = 0
    while d < len(prev) and d < len(nums) and prev[d] == nums[d]:
        d += 1
    if d == len(nums):
        return None  # the same heading again, or one of its parents
    last = prev[d] if d < len(prev) else 0
    gap = nums[d] - last - 1
    if gap < 0:
        return None
    # each deeper level opens a heading that is not there ("3.4" before
    # 3.4.1), and skips the numbers before it
    gap += sum(n for n in nums[d + 1:])
    return gap if gap <= CHAIN_MAX_GAP else None


def chain_candidate(line):
    """(numbers, title, weak) if line could be a numbered heading at any
    point of the numbering (numbered_heading without the order test), or
    None. weak: a top-level number with only a space after it and a
    title that is not a common or methods-like name ("2 Origin of ..."),
    which may continue a chain but not start one."""
    m = NUMBERED.match(line)
    if not m:
        return None
    nums = [int(x) for x in m.group("num").split(".")]
    title = m.group("title").strip()
    if len(title.split()) > 14 or len(title) > 100 or re.search(r"[.,;?]$", title):
        return None
    if any(n == 0 for n in nums):
        return None
    weak = (m.group("sep").strip() == "" and len(nums) == 1
            and not (common_part(title) or METHODS_LIKE.search(title)))
    # "7 Holl and Burnett, 2010" is a table row, "1 Institute of ...,
    # London" an affiliation
    if weak and (len(title.split()) > 8 or "," in title):
        return None
    return nums, title, weak


def numbered_chain(flat, flat_styles, styled, end):
    """The indices of flat (before index end, the reference list) that
    are the paper's numbered headings, chosen as the best chain
    (chain_step) by dynamic programming over all numbered lines. A
    top-level line set like the running text is left out when the paper
    has heading fonts (as in extract_sentences). A line repeating a
    chosen heading word for word on the same page is a heading too."""
    found = [(i, chain_candidate(flat[i][1])) for i in range(end)]
    found = [(i, got) for i, got in found if got]
    # a title that comes back with other numbers is a running header or
    # footer with its page number ("2 Lewis TL, et al. BMJ Open 2018")
    # (its number is the page's)
    numbers = {}
    for i, (nums, title, _) in found:
        numbers.setdefault(re.sub(r"\d", "", title).lower(), set()).add(tuple(nums))
    cands = []
    for i, (nums, title, weak) in found:
        if nums == [flat[i][0]] and len(numbers[re.sub(r"\d", "", title).lower()]) > 1:
            continue
        if styled and flat_styles[i]["styled"] is False and len(nums) == 1 and not common_part(title):
            continue
        named = bool(common_part(title)) or bool(METHODS_LIKE.search(title))
        cands.append((i, nums, 1 + (CHAIN_NAMED if named else 0), weak))
    best, back = [], []
    for k, (i, nums, gain, weak) in enumerate(cands):
        skipped = sum(nums) - len(nums)  # 1 or 1.1 start at no cost
        score = gain - CHAIN_GAP * skipped if skipped <= CHAIN_MAX_GAP and not weak else None
        prev_k = None
        for j in range(k):
            if best[j] is None:
                continue
            gap = chain_step(cands[j][1], nums)
            if gap is None:
                continue
            value = best[j] + gain - CHAIN_GAP * gap
            if score is None or value > score:
                score, prev_k = value, j
        best.append(score)
        back.append(prev_k)
    if all(b is None for b in best):
        return set()
    k = min((-b, n) for n, b in enumerate(best) if b is not None)[1]
    chosen = set()
    while k is not None:
        chosen.add(cands[k][0])
        k = back[k]
    # a chain without a common or methods-like name is a numbered list
    # (an appendix of codes, footnotes), not the paper's headings
    if len(chosen) < 2 or not any(gain > 1 for i, _, gain, _ in cands if i in chosen):
        return set()
    texts = {(flat[i][0], flat[i][1]) for i in chosen}
    return chosen | {i for i, _, _, _ in cands if (flat[i][0], flat[i][1]) in texts}


def in_open_bracket(segment):
    """True if segment ends inside a parenthesis or square bracket
    opened at most 120 characters before its end ("(QSR International
    Pty Ltd. Version 12)", "[e.g. Smith et al. 2020]"). The limit keeps
    a bracket that is never closed from joining many sentences. (v0.38)"""
    for opening, closing in ("()", "[]"):
        if opening not in segment:
            continue
        depth, last_open = 0, -1
        for idx, ch in enumerate(segment):
            if ch == opening:
                if depth == 0:
                    last_open = idx
                depth += 1
            elif ch == closing and depth > 0:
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


ABSTRACT_TITLE = re.compile(r"^abstract\s*[.:]?$", re.I)


def section_part(title, part, top_level_number):
    """The part of the paper after a heading with this title.
    - Common names start their part ("Methods", "3 | RESULTS").
    - A new numbered top-level section with another name is "methods" if the
      name is about methods ("2. Search strategy"), else "other".
    - A methods-like subheading in the introduction, in "other" (or before
      any common heading) starts the methods part ("Review approach"
      papers; "3 | THE REVIEW" then "3.2 | Search methods"), as in the
      XML reader.
    - Any other heading after the keywords ends them: "other".
    - "Summary" (or "Abstract") inside the body keeps the part (on page 1
      see part_after_heading).
    """
    common = common_part(title)
    if common == "abstract" and part in BODY_PARTS:
        # "Summary" inside the body is a subsection, not the abstract (as
        # in the XML reader)
        return part
    if common:
        return common
    if top_level_number:
        return top_level_part(title, part)
    if (part in ("unknown", "keywords", "introduction", "other")
            and METHODS_LIKE.search(unspace_heading(title))):
        return "methods"
    if part == "keywords" and not re.search(r"[:@]", title):
        return "other"          # not "Correspondence:", an e-mail address
    return part


# A mark set before a heading ("\u25a0 INTRODUCTION", ACS)
HEADING_MARK = re.compile(r"^[\u25a0\u25aa\u25cf\u25c6\u25b6\u25ba\u25fc\u2b1b]\s*(?=[A-Z0-9])")


# A number in brackets before a heading ("(2) METHODS")
BRACKETED_NUMBER = re.compile(r"^\((\d{1,2})\)\s+(?=[A-Z])")


def drop_heading_mark(line, style):
    """A heading without the mark before it, or without the brackets around
    its number: the name of a part or of the reference list, or a line in
    capitals larger than the running text. Other lines (the items of a
    list) as they are."""
    if not style.get("styled"):
        return line
    larger = (style.get("size") or 0) > 1.03 * (style.get("body") or 0)
    m = HEADING_MARK.match(line)
    if m:
        title = line[m.end():]
        return title if (heading_part(title) or REFERENCE_TITLES.match(unspace_heading(title))
                         or larger and in_capitals(title)) else line
    m = BRACKETED_NUMBER.match(line) if larger else None
    if m and (heading_part(line[m.end():]) or in_capitals(line[m.end():])):
        return m.group(1) + " " + line[m.end():]
    return line


def flat_lines(pages, repeated, styles, vocab):
    """The kept lines of the whole paper as (page, line), with line
    breaks inside a line resolved (a mark at the very end is kept: it
    joins the line to the next), and their styles."""
    flat, flat_styles = [], []
    kept, kept_styles = page_lines(pages, repeated, styles)
    for n, (lines, line_styles) in enumerate(zip(kept, kept_styles), 1):
        for ln, st in zip(lines, line_styles):
            end = BREAK if ln.endswith(BREAK) else ""
            text = mend_spacing(resolve_breaks(ln[:-1] if end else ln, vocab)) + end
            flat.append((n, drop_heading_mark(text, st)))
            flat_styles.append(st)
    return flat, flat_styles


def run_in_title(line, style):
    """A run-in heading without its stop ("2.4. Data analysis."); other
    lines as they are."""
    return line.rstrip(".:\u2014 ") if style.get("run_in") else line


def heading_chain(flat, flat_styles, styled, n_pages):
    """pdf_reading.heading_numbers: the indices of the numbered headings
    chosen for the whole paper (numbered_chain), or None. A paper
    without a chain keeps the line-by-line rule (and its numbered lists
    of subsections)."""
    refs_at = next((i for i, (pg, ln) in enumerate(flat)
                    if pg > n_pages / 2 and REFERENCE_TITLES.match(unspace_heading(
                        (chain_candidate(ln) or (None, ln))[1]))), len(flat))
    flat = [(pg, run_in_title(ln, st)) for (pg, ln), st in zip(flat, flat_styles)]
    return numbered_chain(flat, flat_styles, styled, refs_at) or None


def numbered_line(line, i, chain, top, list_top, part):
    """The numbered heading a line may be ((numbers), title) or None,
    and whether it is a numbered list of subsections (list_heading)."""
    if chain is None:
        numbered = numbered_heading(line, top)
    else:
        # A numbered common name ("3 | RESULTS") off the chain is
        # still taken as before
        numbered = chain_candidate(line)[:2] if i in chain else numbered_heading(line, top)
        if i not in chain and numbered and not common_part(numbered[1]):
            numbered = None
    list_heading = False
    if top is None and part in BODY_PARTS:
        listed = numbered_heading(line, list_top) if list_top else numbered
        if listed and len(listed[0]) == 1 and not common_part(listed[1]):
            numbered = listed
        else:
            numbered = numbered if numbered and common_part(numbered[1]) else None
    if (numbered and top is None and part in BODY_PARTS
            and not common_part(numbered[1])):
        # The paper's own headings are not numbered (the part was
        # set by an unnumbered heading): "1. Line-by-line coding"
        # inside the Methods is a numbered list of subsections. It
        # changes the section, not the part or the numbering.
        list_heading = True
    return numbered, list_heading


def run_in_next(next_line):
    """The text after a run-in heading may start with a number or a
    bracket ("Funding: (1) ..."), as split_run_in allows: for is_heading
    it counts as starting with a capital."""
    if next_line and re.match(r"[0-9(]", next_line):
        return "X" + next_line
    return next_line


# "REFERENCE" over a list of one entry: a heading only if the next line
# starts an entry ("1.", "[1] Li H", "Li YT, Chang WH."), since a table
# column is called so too
_ONE_REFERENCE = re.compile(r"^reference(\s*:)?(\s+\[?1[.\])])?$", re.I)
_ENTRY_START = re.compile(r"^\[?1[.\])]|^[A-Z][\w'’-]+,?\s+[A-Z]{1,3}\b[.,]")


def names_references(title, next_line):
    """Whether a heading title names the reference list."""
    title = unspace_heading(title)
    return bool(REFERENCE_TITLES.match(title)
                or (_ONE_REFERENCE.match(title) and _ENTRY_START.match(next_line or "")))


def starts_section(line, next_line, page, style, numbered, buffer, styled, n_pages, outline,
                   refs_ok=False, goes_on=False):
    """Whether a line is a heading, and whether it starts the reference
    list (is_refs). refs_ok: "References" may do so on this page too,
    in the first half of the paper."""
    if style.get("rest") or style.get("sideways"):
        # the text after a run-in heading; a page turned sideways holds a
        # table or a checklist, whose words are not the paper's headings
        return False, False
    if goes_on and not style.get("styled"):
        return False, False     # "... different amounts of Na2" / "O was studied"
    if style.get("run_in") and style.get("styled") is False:
        # split off in the running text's font ("We searched MEDLINE.",
        # then an italic sentence): a sentence, not a run-in heading
        return False, False
    title = numbered[1] if numbered else line
    # With fonts: a line set like the running text is not a
    # heading if it is a top-level numbered line ("2. Caregivers
    # ...": a numbered list item) or a guessed heading of six
    # words or more (the start of a sentence). Shorter lines keep
    # the old rules: some papers set subheadings in the
    # running-text font ("Search Strategy").
    plain = styled and style["styled"] is False
    plain_numbered = (plain and bool(numbered) and len(numbered[0]) == 1
                      and not common_part(numbered[1]))
    plain_long = plain and len(line.split()) >= PLAIN_HEADING_WORDS
    # The reference list is in the second half of the paper, or (figures
    # and tables printed after it) where refs_ok says so (ENDED_PARTS).
    # This also stops a table column called "References" from ending
    # the paper early.
    is_refs = names_references(title, next_line) and (page > n_pages / 2 or refs_ok)
    # A title of the PDF's outline is a heading even when the line
    # before did not end a sentence (a heading stored between the
    # lines of a paragraph: "Methods/design")
    outlined = not plain and outline_heading(line, page, outline)
    heading = bool(is_refs or outlined or (not plain_numbered and (numbered or common_heading(title, buffer, next_line) or (
        not plain_long and (not buffer or ENDS_SENTENCE.search(buffer))
        and is_heading(line.rstrip(".:") if style.get("run_in") else line,
                       run_in_next(next_line) if style.get("run_in") else next_line)
        and not REFERENCE_TITLES.match(unspace_heading(line))))))
    return heading, is_refs


BODY_ORDER = ["introduction", "methods", "results", "discussion"]


def later_body_heading(flat, i, part):
    """Whether a line after flat[i] is a common heading of a body part
    that comes after part ("Results" after the Methods): only then is a
    back-matter heading at i a note inside the body (INTERRUPTED_PARTS)."""
    later = set(BODY_ORDER[BODY_ORDER.index(part) + 1:])
    for _, line in flat[i + 1:]:
        if REFERENCE_TITLES.match(unspace_heading(line)):
            return False        # the reference list: the paper's end
        if not line[:1].isupper() and not line[:1].isdigit():
            continue            # a heading starts with a capital or a number
        numbered = chain_candidate(line)
        title = numbered[1] if numbered else line
        if common_part(title) in later:
            return True
    return False


# "References" in the first half of the PDF starts the reference list if
# the paper's text is over: no body heading comes later, and one of these
# parts has started or it is the last such heading (in a review with
# headings of its own, a table column is called "References" too).
ENDED_PARTS = {"discussion", "back_matter"}
# Cell Press prints its methods after the reference list: this heading ends
# the list
LATE_METHODS = re.compile(r"^STAR\W*METHODS$", re.I)


def last_headings(flat):
    """The indices of the last line that is a common heading of a body
    part and of the last one that names the reference list (-1: none)."""
    body = refs = -1
    for k, (_, line) in enumerate(flat):
        if REFERENCE_TITLES.match(unspace_heading(line)):
            refs = k
        elif line[:1].isupper() or line[:1].isdigit():
            numbered = chain_candidate(line)
            title = numbered[1] if numbered else line
            if common_part(title) in BODY_PARTS and not LATE_METHODS.match(title):
                body = k
    return body, refs


# A back-matter name at the start of a line in the reference list,
# alone or followed by a colon ("Competing interests: none")
_AFTER_REFERENCES = re.compile(
    r"^((?:(?i:acknowledge?ments?)\s+)?(?P<title>[A-Z][\w’'/ -]{2,60}?))(?:\s*:\s+\S.*|\s*[.:]?)$")


# A numbered reference entry: "13.Denov M, ...", "[4] Smith JA, ..."
REFERENCE_ENTRY = re.compile(r"^\[?\d{1,3}[.\])]\s*[A-Z][\w'’-]+,?\s+[A-Z]{1,3}\b")


# The start of an entry in a numbered list: "[1] a) M. A. Pena, ...",
# "(1) Green, M. A.; ...", "1. World Health Organization. ..."
_LIST_ENTRY = re.compile(r"^(?:\[(\d{1,3})\]|\((\d{1,3})\)|(\d{1,3})[.)])\s*(?:a\)\s*)?[^\W\d_a-z]")
_YEAR = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")
LIST_ENTRIES = 5       # fewer entries than this: not a reference list
ENTRY_LINES = 15       # an entry has at most this many lines
YEARS_SHARE = 0.7      # the share of the entries that name a year


def reference_list_start(flat, after):
    """The index of the first entry of a reference list without a heading
    the reader knows (Wiley prints none; "Referencias"): entries numbered
    1, 2, 3, ... of which most name a year, after the line `after`. A
    number may be missing (a label lost by the reader). None if there is
    no such list."""
    starts = [(k, int(next(filter(None, m.groups())))) for k, (_, line) in enumerate(flat)
              if k > after for m in [_LIST_ENTRY.match(line)] if m]
    for first, (k, number) in enumerate(starts):
        if number != 1:
            continue
        chain = [(k, 1)]
        for j, n in starts[first + 1:]:
            if j - chain[-1][0] > 2 * ENTRY_LINES:
                break
            step = n - chain[-1][1]
            if step in (1, 2) and j - chain[-1][0] <= step * ENTRY_LINES:
                chain.append((j, n))
        if len(chain) < LIST_ENTRIES:
            continue
        ends = [j for j, _ in chain[1:]] + [chain[-1][0] + 3]
        dated = sum(any(_YEAR.search(line) for _, line in flat[j:end])
                    for (j, _), end in zip(chain, ends))
        if dated >= YEARS_SHARE * len(chain):
            return k
    return None


def back_matter_after_references(line):
    """The heading of a back-matter statement that starts this line, or
    None."""
    m = _AFTER_REFERENCES.match(line.strip())
    if m and common_part(m.group("title").rstrip(".: ")) == "back_matter":
        return m.group(1)
    return None


# "Open access" printed over the title of the paper: a label, not the back
# matter (it took the editors, the title and a structured abstract with it).
OPEN_ACCESS = re.compile(r"^open\s+access$", re.I)


def in_small_print(style):
    """A line in letters smaller than the running text."""
    size, body = style.get("size"), style.get("body")
    return bool(size and body and size < body and not close_size(size, body))


def part_after_heading(title, part, numbered, new_top, i, page, part_lines):
    """The part after a heading that does not start the reference list
    and is not a numbered list item."""
    if (page == 1 or part == "unknown") and ABSTRACT_TITLE.match(unspace_heading(title)):
        # also when pdfium gives the column with the introduction first;
        # after page 1 where a title page stands before it
        return "abstract"
    named = common_part(title)
    if (not (new_top and numbered) and named in BODY_PARTS
            and (part == "abstract" or (part == "unknown" and page == 1))
            and any(k > i for k in part_lines.get(named, ()))):
        # In the abstract, or on page 1 before any part:
        # a part name with that part's own heading in the
        # part-heading style later is a label of a
        # structured abstract ("Methods" set in bold over
        # the abstract's methods)
        return "abstract"
    if (not (new_top and numbered) and named in BODY_PARTS
            and part in BODY_PARTS | {"abstract"}
            and i not in part_lines.get(named, ())
            and any(k > i for k in part_lines.get(named, ()))
            and any(k < i for ks in part_lines.values() for k in ks)):
        # A part name set in another style than the
        # paper's part headings, after a part heading
        # and before that part's own heading in the part
        # style: a subsection ("Results" of the search
        # inside the Methods)
        return part
    return section_part(title, part, new_top)


def extract_sentences(path, tables=None, table_text="rows", pdf_reading=None,
                      quality=None):
    """Return a list of dicts: page, part, section, sentence, is_heading.
    part is the top-level part of the paper (introduction, methods, ...),
    "other" for a numbered section that is not one of these, or "unknown"
    before the first heading that sets a part. If tables is a list, the
    cells of each table found by layout are added to it (see
    table_rows). table_text: "rows" (the lines of a table, as pdfium
    gives them) or "cells" (table_grid.cell_units of the rebuilt grid:
    "row label | column heading: cell"; a table without cells keeps
    its lines). pdf_reading: the profile's PDF reading options
    (profile_options.PDF_READING), e.g. captionless_tables, reading_order (XY-cut;
    pdf_layout.xy_order) or heading_numbers
    (numbered headings chosen for the whole paper by numbered_chain
    instead of line by line). quality: if a dict, it gets the paper's
    text checks (pdf_quality.text_quality) under "text", or the error
    of that check under "error".

    The PDF is opened once (pdf_doc.PdfDoc): the layout, outline, links
    and text checks share its pages and lines."""
    try:
        from .pdf_doc import PdfDoc
    except ImportError:
        from pdf_doc import PdfDoc
    with PdfDoc(path) as doc:
        out = _extract_sentences(doc, tables, table_text, pdf_reading)
        if quality is not None:
            try:
                from .pdf_quality import text_quality
            except ImportError:
                from pdf_quality import text_quality
            try:
                quality["text"] = text_quality(doc)
            except Exception as e:               # noqa: BLE001
                quality["error"] = e
    return out


# An entry of a list of abbreviations ("DED Dry eye disease"), or a line of
# a list written on ("DED: dry eye disease; QoL: ...")
SHORT_FORM = re.compile(r"^\S*[A-Z]\S*[A-Z0-9]\S*\s")
SHORT_FORM_LIST = re.compile(r"\b[A-Z][\w-]*[A-Z0-9]\s*[:=,]\s.*[;,]")


def _extract_sentences(path, tables, table_text, pdf_reading):
    """extract_sentences for path, a file or an open pdf_doc.PdfDoc."""
    pages, floats, repeated, styles = read_pages_and_floats(path, pdf_reading)
    outline = outline_titles(path)
    vocab = Vocabulary(pages)
    flat, flat_styles = flat_lines(pages, repeated, styles, vocab)
    styled = heading_style(flat, flat_styles)
    if styled:
        flat, flat_styles = join_heading_lines(flat, flat_styles)
    flat = drop_colons(flat, flat_styles)
    styled = heading_style(flat, flat_styles)
    looks = heading_looks(flat, flat_styles)
    flat, flat_styles = join_wrapped_headings(*join_heading_blocks(flat, flat_styles), looks)
    flat, flat_styles = notes_to_title_page(flat, mark_first_heading(flat, flat_styles))
    paper = dict(vocab=vocab, legends=legend_pages(flat, floats), styled=styled, looks=looks,
                 n_pages=len(pages), outline=outline,
                 heading_numbers=reading_option(pdf_reading, "heading_numbers"))
    out = mark_parts(line_rows(flat, flat_styles, **paper))
    if abstract_words(out) < ABSTRACT_LEAST:
        found = abstract_block(flat, flat_styles)
        if found:
            # read the paper without the block, then put the block before it
            start, end = found
            rows = line_rows(flat[:start] + flat[end:], flat_styles[:start] + flat_styles[end:], **paper)
            at = next((k for k, r in enumerate(rows) if r["part"] != "unknown" or r["page"] > 1), len(rows))
            rows[at:at] = block_rows(flat[start:end], vocab)
            out = mark_parts(rows)
    mark_table_text(out)
    if reading_option(pdf_reading, "link_citations"):
        add_link_citations(path, out)
    found = table_rows(floats, vocab) if tables is not None or table_text == "cells" else []
    out.extend(float_rows(floats, vocab,
                          [t["cells"] for t in found] if table_text == "cells" else None))
    if tables is not None:
        tables.extend(found)
    return out


def mark_parts(out):
    """The parts that are seen only in the whole text: the abstract, the
    end of the keywords, an introduction without a heading."""
    end_keywords(out)
    mark_unheaded_abstract(out)
    mark_structured_abstract(out)
    mark_plain_abstract(out)
    for r in out:
        r.pop("size", None)
        r.pop("body", None)
    end_abstract(out)
    out = split_statements(out)
    mark_unheaded_introduction(out)
    return out


ABSTRACT_LEAST = 40         # words: with fewer, no abstract was found
BLOCK_WORDS = (60, 600)     # words of an abstract set as a block of its own
BLOCK_LINE = 40             # characters of a line of running text
SMALL_WORDS = 0.6           # share of the words of a text that start with a small letter


# words of a licence, a note or a statement, not of an abstract
NOT_ABSTRACT = re.compile(r"creative commons|open[- ]access|licen[cs]e|copyright|"
                          r"(conflicts? of|competing) interest|authors? declare|original article|@", re.I)


def abstract_words(rows):
    return sum(len(r["sentence"].split()) for r in rows
               if r["part"] == "abstract" and not r["is_heading"])


def abstract_block(flat, styles):
    """The lines of page 1 that are the abstract by their letters: the
    longest run of lines in one size that is set in another size or font
    than the running text and reads as text (sentences, most words with a
    small first letter: not names, affiliations or keywords). (start,
    end), or None."""
    best, start = None, 0
    last = next((i for i, (page, _) in enumerate(flat) if page > 1), len(flat))
    for i in range(1, last + 1):
        size, first = (styles[i].get("size") if i < last else None), styles[start].get("size")
        if i < last and size and first and close_size(first, size):
            continue
        k = start
        while k < i and not flat[k][1][:1].isupper() or (k < i and len(flat[k][1]) < BLOCK_LINE
                                                         and not styles[k].get("run_in")):
            k += 1          # keywords before it in the same letters
        lines = [ln for _, ln in flat[k:i]]
        text = " ".join(lines)
        words = text.split()
        letters = [w for w in words if w[:1].isalpha()]
        long_lines = [st for (_, ln), st in zip(flat[k:i], styles[k:i]) if len(ln) >= BLOCK_LINE]
        if (BLOCK_WORDS[0] <= len(words) <= BLOCK_WORDS[1] and long_lines
                and sum(st.get("styled") is not False for st in long_lines) > len(long_lines) / 2
                and sum(w[0].islower() for w in letters) >= SMALL_WORDS * len(letters)
                and text.count(". ") >= 2 and not NOT_ABSTRACT.search(text)
                and (best is None or len(words) > best[2])):
            best = (k, i, len(words))
        start = i
    return best and best[:2]


def block_rows(lines, vocab):
    """The sentences of the abstract that stands in these lines."""
    text = ""
    for _, line in lines:
        if text.endswith(BREAK) or (text.endswith("-") and line[:1].islower()):
            text = join_break(text[:-1], line, vocab)
        else:
            text = (text + " " + line).strip()
    text = normalise_hyphens(text.replace(BREAK, "-"))
    return [{"page": 1, "part": "abstract", "section": "Abstract", "sentence": s, "is_heading": False}
            for _, s in split_sentences(text)]


# what a page of a reference list has: numbered entries, links, years in brackets
_REFERENCE_PAGE = re.compile(r"^\[?\d{1,3}[.\])]\s*[A-Z]|\bdoi\b|PubMed|\bet al\b|[;(]\s*(19|20)\d\d|(19|20)\d\d\s*[;)]")


def legend_pages(flat, floats):
    """{page: label} of the pages with a figure and no entry of a
    reference list: after the list, their text is the figure's legend."""
    figures = {f["page"]: f["label"] for f in floats if f["kind"] == "figure" and f["label"]}
    listed = Counter(page for page, line in flat if page in figures and _REFERENCE_PAGE.search(line))
    return {page: label for page, label in figures.items() if listed[page] < 3}


# A part name after a number that does not fit the count ("7. Discussion"),
# or after a Roman number ("IV. Discussion")
COUNTED = re.compile(r"^(?:\d{1,2}|[IVX]{1,5})(?:\s*[.|)]\s*|\s+)(?P<title>[A-Z].*)$")


KEYWORDS_LINE = re.compile(r"^(key\s?words):\s+(\S.*)", re.I)
# How the notes at the foot of the first pages start
FOOT_NOTE = re.compile(
    r"(partly |partially )?(supported|funded|sponsored|financed) (in part )?by\b|"
    r"(grant |financial |funding )?support\w*:|"
    r"(this|the|our) (work|study|research|project|article)( was|'s)? (partly |partially |also )?"
    r"(supported|funded|financed)|(financial )?disclosures?\b|"
    r"(potential )?(conflicts? of|competing) interests?|fund(ing|ed)\b|submitted\b|"
    r"(the institutions? of |each |all |one |no )(one or more of the |of the )?authors?\b|the authors?\b", re.I)

# ... and a statement of interests among them, whose own words name it
INTERESTS_NOTE = re.compile(
    r"one or more of the authors? ha(s|ve) (declared|disclosed) .*\bconflicts? of interest", re.I)


def heading_size(style):
    """Letters not smaller than the running text. The height measured is
    that of the font's box, which differs between fonts: bold letters may
    measure a little smaller."""
    size, body = style.get("size") or 0, style.get("body") or 0
    return size >= 0.97 * body or bool(size >= 0.8 * body and style["key"] and BOLD.search(style["key"][0]))


def stands_alone(flat, styles, i):
    """Whether line i is set as a heading by its place and letters: not
    the running text's font and not smaller, on a line that it does not
    fill (the next line's first word would have fitted, so the break is
    meant), and the running text starts with a capital letter after it."""
    if i + 1 >= len(flat) or flat[i + 1][0] != flat[i][0]:
        return False
    line, st, after = flat[i][1], styles[i], styles[i + 1]
    if st.get("run_in") or st.get("rest") or st.get("sideways") or not st.get("styled") or not st.get("firm"):
        return False
    return bool(line[:1].isalnum() and (line[:1].isupper() or line[:1].isdigit())
                and len(line.split()) > 1 and len(line) <= LONG_HEADING
                and not re.search(r"[.,;:!\-]$", line) and not FINISHED.search(line)
                and line.split()[-1].lower() not in NOT_HEADING_END
                and not CAPTION.match(line) and not AWARD.search(line)
                and heading_size(st)
                and st["room"] >= (after.get("lead") or 0)
                and (after["styled"] is False or after["styled"] is None) and close_size(after["size"], st["body"])
                and not after.get("rest") and flat[i + 1][1][:1].isupper()
                and not (i and same_style(st["key"], styles[i - 1]["key"])))


# Lines that are set like headings but never are: an address ("Jian Zhu
# https://orcid.org/..."), the dates of the paper ("Received 12 December
# 2022") and, by its section, an entry of a list of abbreviations
ADDRESS = re.compile(r"\borcid\.org|https?:|\bwww\.|[\w.-]+@ ?[\w-]+\.[a-z]|^\W*e-?mail\b", re.I)
DATE_LINE = re.compile(r"(?:received|accepted|revised|published|submitted|first published|available online|epub)\b"
                       r"(?=.*\d).*\b(?:(?:19|20)\d\d|(?:jan|feb|mar|apr|may|june?|july?|aug|sep|oct|nov|dec)[a-z]*)\b", re.I)
SHORT_FORMS_TITLE = re.compile(r"\b(?:abbreviations?|acronyms?|nomenclature|glossary)\b", re.I)


# A line of a list with bullets ("\u2022 Pain was ...", "\u21d2 ...", "\u2460 ...")
BULLET = re.compile(r"^[\u2022\u21d2\u25ba\u25b6\u25a0\u25cf\u25e6\u2023\u25b8\u27a4\u2192\u2460-\u2473\u25aa]\s*\S")


def heads_bullets(flat, styles, i):
    """Whether line i is the title of a box ("Key messages") or of another
    list with bullets: a line in a font of its own, and the list starts in
    the next line. It does not matter whether the line before ended a
    sentence, since a box stands inside a paragraph."""
    if i + 1 >= len(flat) or flat[i + 1][0] != flat[i][0]:
        return False
    line, st, after = flat[i][1], styles[i], styles[i + 1]
    before = styles[i - 1]["key"] if i and flat[i - 1][0] == flat[i][0] else None
    return bool(BULLET.match(flat[i + 1][1]) and line[:1].isupper() and st["styled"]
                and not any(st.get(n) for n in ("run_in", "rest", "sideways"))
                and not same_style(st["key"], after["key"]) and not same_style(st["key"], before)
                and 1 < len(line.split()) and len(line) <= BULLETS_TITLE
                and not re.search(r"[.,;:!\-]$", line) and not CAPTION.match(line)
                and line.split()[-1].lower() not in NOT_HEADING_END)


BULLETS_TITLE = 100     # characters of the title of a list with bullets


def spaced_line(flat, styles, i, ended):
    """Whether line i is a heading by the space over it: a line in a look of
    its own, not smaller than the running text, at least HEADING_SPACE below
    the line before (or the first of its column), and running text after it.
    ended: the text before it ended a sentence. If not (a paragraph that
    goes on after a figure, a list, a box), a line that is neither larger
    than the running text nor bold in its size is a heading only if the
    line before was not filled, and none is over the small text of a box."""
    if i + 1 >= len(flat) or flat[i + 1][0] != flat[i][0]:
        return False
    line, st, after = flat[i][1], styles[i], styles[i + 1]
    if not st["styled"] or any(st.get(n) for n in ("run_in", "rest", "sideways")):
        return False
    size, over = st["size"] or 1, st.get("above")
    if over is not None and over < HEADING_SPACE * size or (after.get("above") or 0) < 0.9 * size:
        return False
    stands_out = size > 1.03 * st["body"] or st["key"] and BOLD.search(st["key"][0]) and size >= 0.97 * st["body"]
    if not ended and over is not None and not stands_out and (styles[i - 1]["room"] or 0) < (st["lead"] or 0):
        return False
    if not (line[:1].isupper() or line[:1].isdigit() or re.match(r"[a-z]{1,3}[A-Z]", line)):    # "sgRNA synthesis"
        return False
    return bool(len(line) <= LONG_HEADING and sum(c.isalpha() for c in line) >= 0.6 * len(line)
                and re.search(r"[^\W\d_]{4}", line)
                and not re.search(r"[.,;:!?-]$|\bet al\b|%|\d\(\d+\)$", line)     # "19(2)": a journal's issue
                and not ADDRESS_NOTE.search(line) and not FINISHED.search(line) and not CAPTION.match(line)
                and not AWARD.search(line) and line.split()[-1].lower() not in NOT_HEADING_END
                and heading_size(st) and not same_style(st["key"], after["key"])
                and (text_follows(flat, styles, i) or ended and prose_follows(flat, styles, i)))


KEYWORDS_START = re.compile(r"key\s*words?\b", re.I)
KEYWORDS_LINES = 7      # the keywords take at most so many lines


def mark_first_heading(flat, styles):
    """The styles with the line of page 1 marked ("first") that is the
    first heading of the text after the keywords: in letters larger than
    the running text and than all lines from "Keywords" on, with the space
    of a heading over it (spaced_line), and not at the top of a column (the
    title of the paper, given after the abstract)."""
    for i, (page, _) in enumerate(flat):
        if page > 1:
            break
        size = styles[i].get("size") or 0
        if (size <= 1.03 * (styles[i].get("body") or 0) or not styles[i].get("above")
                or not spaced_line(flat, styles, i, True)):
            continue
        for k in range(i - 1, max(-1, i - 1 - KEYWORDS_LINES), -1):
            if (styles[k].get("size") or 0) > size:
                break
            if KEYWORDS_START.match(flat[k][1]):
                return styles[:i] + [dict(styles[i], first=True)] + styles[i + 1:]
            if styles[k].get("above") is None and not styles[k].get("rest"):
                break       # the top of a column
    return styles


def numbered_with_stop(flat, styles, i):
    """Whether line i is a numbered subheading that ends in a full stop or
    a question mark ("2.3. Sample collection.", "3.2. How do nurses
    learn?"): in a font of its own, and after it the running text starts or
    its own first subheading stands ("2.3.1. Water.")."""
    line, st = flat[i][1], styles[i]
    m = NUMBERED.match(line)
    return bool(m and i and "." in m.group("num").strip(".") and line[-1:] in (".", "?")
                and len(line) <= LONG_HEADING and not CAPTION.match(line)
                and st["styled"] and not st.get("rest") and not st.get("sideways")
                and not same_style(st["key"], styles[i - 1]["key"])
                and (text_follows(flat, styles, i) or i + 1 < len(flat) and flat[i + 1][0] == flat[i][0]
                     and re.match(re.escape(m.group("num").strip(".")) + r"\.1\b", flat[i + 1][1])))


def title_page_end(flat):
    """The line of page 1 with the heading of the abstract or of the
    introduction: what stands before it is the title page (title, authors,
    addresses, dates). 0 without one."""
    return next((i for i, (page, line) in enumerate(flat)
                 if page == 1 and common_part(line.rstrip(".:\u2014 ")) in ("abstract", "introduction")), 0)


# The notes of the title page in small print: a line with an address (the
# words of PLACE with a comma after them: "1 Department of Surgery, ...",
# "Anna Smith, Institute of ..."), or one that starts or reads like the
# other notes there (correspondence, dates, licence)
PLACE = (r"(?:Department|Dept|Division|School|Faculty|Institut\w*|Universit\w*|Laborator\w*|Cent(?:er|re)|"
         r"Hospital|Clinic|College|Unit|Section|Programme?|Graduate School|Research (?:Cent|Institut|Unit|Group))")
ADDRESS_NOTE = re.compile(
    r"^\W*(?:(?:[a-z]|\d{1,2})\b\W*)?(?:From the )?(?:[A-Z][\w'\u2019-]+ |of |the |for |and ){0,4}?"
    + PLACE + r"\b(?! (?:(?:of|and) )?(?!(?:of|and|for|the) )[a-z]{3,}).*,|^\d{1,2}" + PLACE + r"\b|"
    r"^(?:[A-Z][\w.'\u2019-]*,? ){1,4}[A-Z][\w.'\u2019-]*, (?:[A-Z]\w+ ){0,3}" + PLACE + r"\b")
TITLE_PAGE_NOTE = re.compile(
    r"^\W*(?:address(?:es)?\b.*(?:correspond|reprint)|correspond(?:ence|ing (?:authors?|address))\b|"
    r"(?:(?:article|date) )?(?:received|accepted|revised|submitted|published(?: online)?)\b.*\d{4}|"
    r"journal homepage|(?:\u00a9|\(c\)|copyright)|this is an open[- ]access|open access|"
    r"(?:edited|reviewed|approved) by\b|e-?mail\b|tel\b|orcid)|"
    r"\S@\w|orcid\.org|creative ?commons|contributed equally|wileyonlinelibrary\.com", re.I)


def title_page_note(line):
    return bool(ADDRESS_NOTE.search(line) or TITLE_PAGE_NOTE.search(line))


def title_page_notes(flat, styles):
    """The lines of page 1 that are notes of the title page (addresses,
    correspondence, dates, licence) but come after the heading of the
    abstract or the introduction, because they stand at the foot of the
    page or beside the text: lines of one size, in small print, from the
    first that reads like such a note (or the start of the lines, if that
    is at most NOTE_LEAD lines before it) to the next heading, keywords,
    or statement (FOOT_NOTE). Where the abstract is set in the same small
    print, only from a line that reads like a note after a full stop,
    before another such line, or by its first word. After a statement in
    the same letters ("Funding: ...") only a line that starts like a note
    after a full stop: the statement goes on until then."""
    start = title_page_end(flat)
    if not start:
        return []
    own = [st["size"] for (page, line), st in list(zip(flat, styles))[start + 1:start + 12]
           if page == 1 and len(line) >= SIZED_LINE and st.get("size")][:5]
    own = [size for size, _ in Counter(own).most_common(1)]     # a note may stand among these lines
    if common_part(flat[start][1].rstrip(".:\u2014 ")) != "abstract":
        own = []

    def other(line):
        return (common_part(line.rstrip(".:\u2014 ")) or KEYWORDS_LINE.match(line) or FOOT_NOTE.match(line)
                or INTERESTS_NOTE.match(line) or ABSTRACT_LABEL.match(line))

    def statement(line):
        return (common_part(line.rstrip(".:\u2014 ")) == "back_matter" or FOOT_NOTE.match(line)
                or INTERESTS_NOTE.match(line))

    found, i = [], start + 1
    stated = None       # the letter size of a statement that goes on
    while i < len(flat) and flat[i][0] == 1:
        line, size = flat[i][1], styles[i].get("size")
        if stated and not (size and close_size(size, stated)):
            stated = None
        if not in_small_print(styles[i]) or other(line):
            if in_small_print(styles[i]):
                stated = size if statement(line) else None
            i += 1
            continue
        end = i + 1
        while (end < len(flat) and flat[end][0] == 1 and in_small_print(styles[end])
               and close_size(styles[end]["size"], styles[i]["size"]) and not other(flat[end][1])):
            end += 1
        like_abstract = any(close_size(z, styles[i]["size"]) for z in own)
        for k in range(i, end):
            line = flat[k][1]
            if stated:
                if ((ADDRESS_NOTE.match(line) or TITLE_PAGE_NOTE.match(line))
                        and FINISHED.search(flat[k - 1][1])):
                    found.extend(range(k, end))
                    break
            elif title_page_note(line) and (
                    not like_abstract or FINISHED.search(flat[k - 1][1]) or TITLE_PAGE_NOTE.match(line)
                    or (k + 1 < end and title_page_note(flat[k + 1][1]))):
                found.extend(range(i if k - i <= NOTE_LEAD and not like_abstract else k, end))
                break
        i = end
    return found


NOTE_LEAD = 3       # lines of a note before the one that shows what it is


def notes_to_title_page(flat, styles):
    """The lines with the notes of title_page_notes moved to the end of the
    title page: the sentence that they interrupted goes on. The line after
    them is marked (after_note): keywords do not go on there."""
    notes = title_page_notes(flat, styles)
    if not notes:
        return flat, styles
    start, moved = title_page_end(flat), set(notes)
    order = (list(range(start)) + notes + [i for i in range(start, len(flat)) if i not in moved])
    return [flat[i] for i in order], [dict(styles[i], after_note=True) if i - 1 in moved and i not in moved
                                      else styles[i] for i in order]


TEXT_LINES = 3      # so many lines in the running text's style show that it has started


def text_after_abstract(flat, styles, i, styled):
    """Whether line i, in the running text's style, starts the text after
    an abstract with letters of the same size: all lines of the abstract
    (styled) are in another font, or the line starts with a drop capital
    (its letters are not in one style) right after a note of the title
    page. The lines after it are running text too."""
    after = list(zip(flat, styles))[i + 1:i + 1 + TEXT_LINES]
    if len(after) < TEXT_LINES or any(page != flat[i][0] or st["styled"] is not False for (page, _), st in after):
        return False
    return all(styled) or styles[i]["key"] is None and bool(styles[i].get("after_note"))


def no_heading(line, title, part, section, on_title_page, plain=False):
    """Whether a line that is set like a heading is none by what it says or
    where it stands. plain: it is in the running text's look."""
    known = common_part(title.rstrip(".:\u2014 "))
    if ADDRESS.search(line) or DATE_LINE.match(line):
        return True
    if SHORT_FORMS_TITLE.search(section) and not known:
        # "HSL homoserine lactone"; in a list on the first pages, its
        # lines in the running text's look too
        return bool(SHORT_FORM.match(line) and re.search(r"[a-z]{3}", line.split(None, 1)[1])
                    or plain and part != "back_matter")
    return on_title_page and part == "unknown" and not known


def line_rows(flat, flat_styles, vocab, legends, styled, looks, n_pages, outline, heading_numbers):
    """The sentences and headings of the paper's lines, with their part and
    section."""
    out = []
    section = ""
    part = "unknown"
    in_references = after_references = False
    refs_page = None  # the page where the reference list started
    top = None  # number of the last numbered top-level section
    list_top = None  # number of the last item of a numbered list of subsections
    resume = None  # the part a back-matter heading inside the body interrupted
    part_from = 0  # the line where the current part started
    beside = False      # that heading is the label over a column beside the text
    resume_page = None  # the page of that back-matter heading
    resume_section = ""  # the section that heading interrupted
    over = None  # the part and section that "Abstract" interrupted on page 1
    part_lines = part_heading_lines(flat, flat_styles) if styled else {}
    nested = nested_looks(flat, flat_styles)
    run_in_keys = [st["key"] for st in flat_styles if st.get("run_in") and st["styled"]]
    top_look = top_level_look(flat, flat_styles, part_lines)
    opener = None  # how the heading of the introduction is set
    last_body, last_refs = last_headings(flat)
    unheaded_refs = reference_list_start(flat, last_body)
    if unheaded_refs is not None and (
            unheaded_refs < last_refs           # the heading of the list comes later
            or (flat[unheaded_refs][0] == 1 and n_pages > 1)):   # so does the text
        unheaded_refs = None
    chain = heading_chain(flat, flat_styles, styled, n_pages) if heading_numbers else None
    buffer, marks = "", []  # marks: (offset in buffer, page) where each line starts
    buffer_marker = False  # a line in the buffer starts with a list marker
    # a statement in small print beside or below the running text (PLOS,
    # page 2): its letter size, and the part and section it interrupted
    aside = None
    abstract_sizes = []     # the lines of the abstract: (letter size, not in the running text's style)
    short_forms = False  # inside a list of abbreviations on page 1
    title_page = title_page_end(flat)
    block = None  # page 1 before any part: (letter size, running-text size) of the buffer

    def flush():
        nonlocal buffer, marks
        buffer = normalise_hyphens(buffer.replace(BREAK, "-"))
        for offset, s in split_sentences(buffer):
            page = [pg for off, pg in marks if off <= offset][-1]
            out.append({"page": page, "part": part, "section": section,
                        "sentence": s, "is_heading": False})
            if page == 1 and part == "unknown" and block:
                out[-1]["size"], out[-1]["body"] = block
        buffer, marks = "", []

    for i, (page, line) in enumerate(flat):
        next_line = flat[i + 1][1] if i + 1 < len(flat) else None
        alone = False       # a line set like a heading that is none: a row of its own
        if in_references:
            sideways = flat_styles[i].get("sideways")
            statement = None if sideways else back_matter_after_references(line)
            if statement:
                # a statement after the reference list ("Competing
                # interests: ...", "Acknowledgments Funding: ..."): the
                # back matter goes on
                flush()
                in_references, part, after_references = False, "back_matter", True
                section = normalise_hyphens(statement)
                if statement == line.strip():
                    out.append({"page": page, "part": part, "section": section,
                                "sentence": section, "is_heading": True})
                    continue
                buffer, marks = line, [(0, page)]
                continue
            if LATE_METHODS.match(line.strip()) and not sideways:
                flush()
                in_references, part, section = False, "methods", normalise_hyphens(line)
                part_from = i
                out.append({"page": page, "part": part, "section": section,
                            "sentence": section, "is_heading": True})
                continue
            if refs_page is None:
                refs_page = page
            if page in legends and page > refs_page and part != "tables_figures":
                # the legend under a figure printed after the reference list
                flush()
                part, section = "tables_figures", legends[page]
            elif CAPTION.match(line):
                # Tables and figures printed after the reference list
                flush()
                section = CAPTION.match(line).group(0)
                part = "tables_figures"
        elif after_references and part == "back_matter" and REFERENCE_ENTRY.match(line):
            # the reference list goes on after the statements (a list in
            # two columns beside them)
            flush()
            in_references, part, after_references = True, "references", False
            section = "References"
            buffer, marks = line, [(0, page)]
            continue
        elif i == unheaded_refs:
            # a reference list without a heading we know
            flush()
            in_references, part, resume = True, "references", None
            section = "References"
            buffer, marks = line, [(0, page)]
            continue
        else:
            numbered, list_heading = numbered_line(run_in_title(line, flat_styles[i]), i, chain,
                                                   top, list_top, part)
            heading, is_refs = starts_section(line, next_line, page, flat_styles[i], numbered,
                                              buffer, styled, n_pages, outline,
                                              goes_on=(i + 1 < len(flat) and
                                                       flat_styles[i + 1].get("beside") is not None),
                                              refs_ok=page > 1 and i > last_body and (
                                                  i >= last_refs or part in ENDED_PARTS))
            if (not heading and (flat_styles[i].get("wrapped")
                                 or in_heading_look(line, flat_styles[i], looks))
                    and page > 1 and line[:1].isalnum() and not small_start(line)
                    and sum(ch.isalpha() for ch in line) > 2 and not CAPTION.match(line)
                    and not REFERENCE_TITLES.match(unspace_heading(line))
                    and not (FINISHED.search(line) and len(line) > HEADING_LENGTH)):
                heading = True
            if (not heading and page > 1 and refs_page is None and line.endswith(".")
                    and (not buffer or ENDS_SENTENCE.search(buffer)) and len(line) <= 120 and line[:1].isupper()
                    and flat_styles[i]["styled"] and not flat_styles[i].get("rest")
                    and sum(same_style(flat_styles[i]["key"], k) for k in run_in_keys) >= 2
                    and not same_style(flat_styles[i]["key"], flat_styles[i - 1]["key"])
                    and len(line.split()) > 1 and not CAPTION.match(line)
                    and text_follows(flat, flat_styles, i)):
                heading = True      # a run-in heading that fills its line
            if (not heading and page > 1 and refs_page is None and part in BODY_PARTS | {"other"}
                    and flat_styles[i].get("run_in") and flat_styles[i]["styled"]
                    and (not buffer or ENDS_SENTENCE.search(buffer)) and line[:1].isupper()
                    and not CAPTION.match(line) and not AWARD.search(line)
                    and (run_in_next(next_line) or "")[:1].isupper()
                    and sum(same_style(flat_styles[i]["key"], k) for k in run_in_keys) >= 3):
                heading = True      # a run-in heading too long for is_heading, set as two others
            if (not heading and page > 1 and refs_page is None
                    and (not buffer or ENDS_SENTENCE.search(buffer))
                    and (stands_alone(flat, flat_styles, i) or numbered_with_stop(flat, flat_styles, i))):
                heading = True
            if flat_styles[i].get("first"):
                heading = True      # after the keywords, also when they were not known as such
                if opener is None and not numbered:
                    flush()
                    part = "keywords"
            if (not heading and page > 1 and refs_page is None and part not in ("unknown", "references")
                    and spaced_line(flat, flat_styles, i, not buffer or bool(ENDS_SENTENCE.search(buffer)))):
                heading = True
            if not heading and refs_page is None and part != "unknown" and heads_bullets(flat, flat_styles, i):
                # the title of a box: the box is running text of the part
                # that it stands in, so the section changes and not the part
                flush()
                section = normalise_hyphens(line)
                out.append({"page": page, "part": part, "section": section,
                            "sentence": section, "is_heading": True})
                continue
            if (not heading and page > 1 and refs_page is None and line.endswith("?") and line[:1].isupper()
                    and flat_styles[i]["styled"] and not flat_styles[i].get("run_in")
                    and not flat_styles[i].get("rest") and not flat_styles[i].get("sideways")
                    and not CAPTION.match(line) and len(line) <= LONG_HEADING
                    and (not buffer or ENDS_SENTENCE.search(buffer)) and next_line and next_line[:1].isupper()
                    and i + 1 < len(flat) and flat_styles[i + 1].get("styled") is False
                    and not same_style(flat_styles[i]["key"], flat_styles[i - 1]["key"])):
                heading = True      # a question on a line of its own, set apart from the text
            if short_forms and flat_styles[i].get("styled") is False and SHORT_FORM.match(line):
                heading = False     # "CFD Computational fluid dynamics"
            if heading and not is_refs and no_heading(line, numbered[1] if numbered else line, part, section,
                                                      i < title_page and not numbered,
                                                      flat_styles[i]["styled"] is not True):
                heading, alone = False, True
                flush()
            if heading and flat_styles[i].get("run_in") and not is_refs:
                # A run-in heading ("Data sources. We searched ...")
                # names a subsection; it starts no part (a structured
                # abstract's "Methods:" stays in the abstract)
                flush()
                if (resume and part == "back_matter" and not (beside and page == resume_page)
                        and not common_part(line.rstrip(".:\u2014 "))):
                    # the paper's own subsection after a note ("Ethics
                    # approval" box, then "Data extraction. We ..."):
                    # back to the part before the note
                    part, resume = resume, None
                section_before = section
                section = normalise_hyphens(line)
                before = part
                if (common_part(line.rstrip(".:\u2014 ")) == "back_matter" and page > n_pages / 2
                        and part in BODY_PARTS | {"unknown", "other"}):
                    # a back-matter statement in the second half of the
                    # paper ("Funding This study ...", Springer): the back
                    # matter starts, unless it is a note inside the body
                    # (as for a heading on its own line)
                    part = "back_matter"
                    if (before in INTERRUPTED_PARTS
                            and (i - part_from <= NOTE_LINES or later_body_heading(flat, i, before))):
                        resume, resume_page, resume_section = before, page, section_before
                    part_from = i
                elif (common_part(line.rstrip(".:\u2014 ")) == "back_matter" and in_small_print(flat_styles[i])
                        and (aside or part in BODY_PARTS | {"unknown", "other", "abstract"})):
                    # earlier in the paper only in small print; the
                    # running text goes on where the letter size changes
                    aside = aside or (flat_styles[i]["size"], part, section_before)
                    part = "back_matter"
                out.append({"page": page, "part": part, "section": section,
                            "sentence": section, "is_heading": True})
                continue
            if heading:
                if aside:
                    flush()
                    (_, part, section), aside = aside, None
                flush()
                section_before = section
                section = normalise_hyphens(line)
                if is_refs:
                    # the body is over: no part to go back to after a note
                    in_references, part, resume = True, "references", None
                elif list_heading:
                    list_top = numbered[0][0]
                else:
                    list_top = None
                    new_top = numbered and len(numbered[0]) == 1 and numbered[0][0] != top
                    if numbered and len(numbered[0]) == 1:
                        top = numbered[0][0]
                    title = numbered[1] if numbered else line
                    if not numbered:
                        m = COUNTED.match(line)
                        if m and common_part(m.group("title")):
                            title = m.group("title")
                    before = part
                    label = page == 1 and bool(OPEN_ACCESS.match(title))
                    abstract_on = part == "abstract" and common_part(section_before.rstrip(".: ")) != "keywords"
                    if not (label and (part == "unknown" or abstract_on)):
                        part = part_after_heading(title, part, numbered, new_top, i, page,
                                                  part_lines)
                        look = heading_look(line, flat_styles[i])
                        if common_part(title) == "introduction":
                            opener = look
                        elif (not nested and not numbered and part == before
                              and same_look(look, opener)
                              and part == "introduction"):
                            part = top_level_part(title, part)
                        elif (top_look and not numbered and page > 1 and not common_part(title)
                              and len(title) > 5        # "EMSA": capitals of its own
                              and part in BODY_PARTS | {"unknown", "other"} and same_look(look, top_look)):
                            part = top_level_part(title, before)
                    if part == "abstract" and before in BODY_PARTS:
                        # without an introduction before it, the part came
                        # from a line of the title page ("METHODS ARTICLE")
                        over = ((before, section_before)
                                if any(r["part"] == "introduction" for r in out)
                                else ("unknown", ""))
                    elif part not in ("abstract", "keywords"):
                        over = None
                    named = common_part(title)
                    if label and before in BODY_PARTS | {"other"}:
                        # the column beside the text of page 1 (editors,
                        # citation, licence): the part goes on after it
                        resume, resume_page, resume_section, beside = before, page, section_before, True
                    elif (named == "back_matter" and before in INTERRUPTED_PARTS
                            and (i - part_from <= NOTE_LINES or later_body_heading(flat, i, before))):
                        # "Ethics approval" or "Abbreviations" inside the
                        # Methods: a box or note, not the end of the paper
                        resume, resume_page, resume_section = before, page, section_before
                    elif resume and part == "back_matter" and not named and not (beside and page == resume_page):
                        # The next subheading of the paper's own goes back
                        # to the part before the note ("Study design")
                        part, resume = resume, None
                    elif part != "back_matter":
                        resume, beside = None, False
                    short_forms = (page == 1 and part == "back_matter"
                                   and before in ("unknown", "abstract", "keywords")
                                   and title.lower().startswith("abbreviations"))
                    if part != before:
                        part_from = i
                out.append({"page": page, "part": part, "section": section,
                            "sentence": normalise_hyphens(line), "is_heading": True})
                continue
        if (aside and len(line) >= SIZED_LINE and flat_styles[i].get("size")
                and not close_size(aside[0], flat_styles[i]["size"])):
            flush()
            (_, part, section), aside = aside, None
        if (page <= 2 and not aside and not in_references and in_small_print(flat_styles[i])
                and (part in BODY_PARTS or (part in ("unknown", "other") and i
                                            and (not in_small_print(flat_styles[i - 1])
                                                 or INTERESTS_NOTE.match(line))))
                and (FOOT_NOTE.match(line) or INTERESTS_NOTE.match(line))):
            # a note at the foot of the first pages, in small print
            flush()
            aside = (flat_styles[i]["size"], part, section)
            part, section = "back_matter", ("Conflict of interest" if INTERESTS_NOTE.match(line) else "")
        if (page > n_pages / 2 and part in ENDED_PARTS and part != "back_matter" and i > last_body
                and in_small_print(flat_styles[i]) and FINISHED.search(buffer.rstrip() or ".")
                and back_matter_after_references(line)
                and not line.lower().startswith("abbreviations")):      # may be the note at the foot of a page
            # "Acknowledgements: We thank ..." in small print, all in one font
            flush()
            part, section, part_from = "back_matter", normalise_hyphens(back_matter_after_references(line)), i
        if part == "keywords" and flat_styles[i].get("after_note"):
            flush()
        if part == "abstract" and page <= 2:
            size, own = flat_styles[i].get("size"), flat_styles[i].get("body")
            if len(line) >= SIZED_LINE and size:
                if (len(abstract_sizes) >= 3 and close_size(size, own) and not flat_styles[i]["styled"]
                        and line[:1].isupper() and FINISHED.search(buffer.rstrip() or ".")
                        and (flat_styles[i]["styled"] is False
                             and not any(close_size(z, own) for z, _ in abstract_sizes)
                             or text_after_abstract(flat, flat_styles, i, [x for _, x in abstract_sizes]))):
                    # the running text starts, without a heading: its letters
                    # are not those of the abstract
                    flush()
                    part, section, abstract_sizes = "unknown", "", []
                else:
                    abstract_sizes.append((size, flat_styles[i]["styled"]))
        elif part != "abstract":
            abstract_sizes = []
        keywords = (KEYWORDS_LINE.match(line) if page <= 2 and part == "back_matter"
                    and FINISHED.search(buffer.rstrip() or ".") else None)
        if keywords:
            # after a note on the title page ("Funding: ...")
            flush()
            part, section, line = "keywords", keywords.group(1), keywords.group(2)
            out.append({"page": page, "part": part, "section": section, "sentence": section,
                        "is_heading": True})
        if over and part in ("abstract", "keywords") and page > 1:
            # the text that the abstract interrupted on page 1 goes on
            flush()
            (part, section), over = over, None
        if (short_forms and part == "back_matter" and len(line) >= SIZED_LINE
                and not SHORT_FORM.match(line) and flat_styles[i].get("styled") is False
                and not SHORT_FORM_LIST.search(line)):
            # the running text after a list of abbreviations on page 1
            flush()
            part, section, resume = "unknown", "", None
        if part != "back_matter":
            short_forms = False
        if resume and part == "back_matter" and page > resume_page:
            # A box of abbreviations or a note set beside the running
            # text ends with its page; the sentence running on from it
            # is the part's own (a finished sentence stays in the box)
            if beside or FINISHED.search(buffer.rstrip()):
                flush()
            part, resume, beside = resume, None, False
            section = resume_section    # and the section it interrupted
        if (buffer and list_break(flat, flat_styles, i, buffer_marker)):
            # A list item without a full stop ends here: the next item,
            # or the running text after the list
            flush()
        if page == 1 and part == "unknown" and len(line) >= SIZED_LINE and flat_styles[i].get("size"):
            # title, authors, affiliations and abstract are set in
            # different sizes: a new size starts a new sentence
            if block and not close_size(block[0], flat_styles[i]["size"]):
                flush()
                block = None
            block = block or (flat_styles[i]["size"], flat_styles[i]["body"])
        if not buffer:
            buffer_marker = False
        if LIST_MARKER.match(line):
            buffer_marker = True
        if buffer.endswith(BREAK) or (buffer.endswith("-") and line[:1].islower()):
            # A word broken at the end of a line
            left = buffer[:-1]
            joined = join_break(left, line, vocab)
            marks.append((len(joined) - len(line), page))
            buffer = joined
        else:
            if buffer and flat_styles[i].get("beside") != 0:
                buffer += " "
            marks.append((len(buffer), page))
            buffer += line
        if alone:
            flush()
    flush()
    return out


def add_link_citations(path, out):
    """pdf_reading.link_citations: mark the citations that the PDF links
    to its reference list (pdf_links). A sentence with such a link gets
    link_cites (destination name, link text, offset) and link_targets
    ({name: ("number", N) or ("entry", text)}), for citations.py."""
    try:
        from .citations import numbered_entries
        from .pdf_links import place_links, read_links, resolve_targets
    except ImportError:
        from citations import numbered_entries
        from pdf_links import place_links, read_links, resolve_targets
    links, lines = read_links(path)
    if not links:
        return
    refs = [s for s in out if s["part"] == "references"]
    numbered = bool(numbered_entries([s["sentence"] for s in refs]))
    targets = resolve_targets(links, lines, numbered, {s["page"] for s in refs})
    if not targets:
        return
    place_links(out, links, targets)
    for s in out:
        if s.get("link_cites"):
            s["link_targets"] = {c[0]: targets[c[0]] for c in s["link_cites"]}


TABLE_NUMBER_LABEL = re.compile(r"^(?:e?Table|TABLE)\s*((?:[A-Za-z]?\d+|[IVX]{1,5}(?![A-Za-z])))")


def tidy_float(text, vocab):
    """The text of a caption, a cell or a figure's line as the running
    text: _tidy, and line-end hyphens resolved."""
    return normalise_hyphens(resolve_breaks(_tidy(text), vocab).replace(BREAK, "-"))


def table_rows(floats, vocab):
    """The tables found by layout with their cells (pdf_layout,
    table_grid): dicts with table (the caption's first line), page,
    caption, cells and check (table_grid.table_doubts: why to look at the
    table by hand, or "") and float (its number among the floats, also in
    its rows of float_rows); line-end hyphens resolved as in the text. A later
    part of a table ("Table 2 (continued)") without its own header gets
    the header of the first part (table_grid.continue_table)."""
    def tidy(text):
        return tidy_float(text, vocab)
    try:
        from .table_grid import continue_table, table_doubts
    except ImportError:
        from table_grid import continue_table, table_doubts
    out = []
    first_parts = {}  # table number -> cells of its first part
    for number, fl in enumerate(floats, 1):
        if fl["kind"] != "table":
            continue
        cells = []
        for c in fl.get("cells", []):
            cells.append(dict(c, text=tidy(c["text"]), header=tidy(c["header"]),
                              row_label=tidy(c["row_label"])))
        m = TABLE_NUMBER_LABEL.match(fl["label"])
        key = m.group(1) if m else None
        if key in first_parts:
            cells = continue_table(first_parts[key], cells)
        elif key:
            first_parts[key] = cells
        out.append(dict(table=tidy(fl["label"]), page=fl["page"],
                        caption=tidy(fl["caption"]), cells=cells,
                        check="; ".join(table_doubts(cells)), float=number))
    return out


# A list marker at the start of a line: "2. A well described", "• Two"
LIST_MARKER = re.compile(r"^(\d{1,2}[.)]|[\u2022\u25aa\u25cf\u25e6\u25b8\u25a0\u2013])\s+\S")


def list_break(flat, styles, i, in_item):
    """Does line i start a new sentence after a list item without a full
    stop? Only with layout (pdf_layout line_room: the first word of
    line i would have fitted at the end of line i - 1, so the break was
    meant):
    line i is the next item (starts with a marker), or line i starts
    with a capital letter after an item (the running text after the
    list). in_item: a line of the buffer so far starts with a marker."""
    if i == 0 or flat[i - 1][0] != flat[i][0] or "room" not in styles[i - 1] or "lead" not in styles[i]:
        return False
    # the first word of line i would have fitted at the end of line i - 1
    if styles[i - 1]["room"] <= styles[i]["lead"]:
        return False
    before = flat[i - 1][1]
    if ENDS_SENTENCE.search(before) or before.endswith(BREAK):
        return False
    line = flat[i][1]
    if LIST_MARKER.match(line):
        return in_item
    return in_item and line[:1].isupper()


# Labels of a structured abstract written inside the text, with a period
# or colon ("Background. Tuberculosis remains ...", "Methods: We searched")
ABSTRACT_LABEL = re.compile(
    r"^(Background|Objectives?|Aims?|Purpose|Context|Introduction|Methods?|Design|"
    r"Data sources|Review methods|Results|Findings|Conclusions?|Implications|"
    # BMJ, JAMA, Lancet, Cochrane labels (run-in headings since
    # split_run_in): they must not end the abstract
    r"Settings?|Participants|Patients|Interventions?|Exposures?|Main outcomes?(?: measures?)?|"
    r"Outcomes?(?: measures?)?|Measurements|Study selection|Data extraction|Data synthesis|"
    r"Eligibility criteria|Interpretation|Limitations|Funding|Trial registration|Registration|"
    r"Search methods|Selection criteria|Main results|Data collection and analysis|"
    r"Authors['\u2019] conclusions)\s*[.:](\s|$)")


ABSTRACT_AFTER_LABEL = 3  # sentences after the last label


def is_label_heading(row):
    """A run-in heading split off its line that is an abstract label
    ("Methods:")."""
    return row["is_heading"] and bool(ABSTRACT_LABEL.match(row["sentence"])) \
        and row["sentence"].rstrip()[-1:] in ".:"


def mark_unheaded_abstract(rows):
    """An abstract without an "Abstract" heading (Hindawi and others): on
    the first page, before any heading that sets a part, sentences that
    start with two or more different abstract labels ("Background.",
    "Methods.") are an abstract: part "unknown" becomes "abstract" from
    the first label to at most ABSTRACT_AFTER_LABEL sentences after the
    last one (the end of its section is not marked; an introduction
    without a heading may follow), stopping at a heading, "Keywords" or
    the end of the page."""
    labels, first, last = set(), None, None
    for k, r in enumerate(rows):
        if r["part"] != "unknown" or r["page"] != 1:
            break
        m = ABSTRACT_LABEL.match(r["sentence"])
        if m and (not r["is_heading"] or is_label_heading(r)):
            labels.add(m.group(1).lower().rstrip("s"))
            first = k if first is None else first
            last = k
    if len(labels) < 2:
        return
    for k in range(first, len(rows)):
        r = rows[k]
        if (r["part"] != "unknown" or r["page"] != 1
                or (r["is_heading"] and not is_label_heading(r)) or k > last + ABSTRACT_AFTER_LABEL or r["sentence"].lower().startswith("keywords")):
            break
        r["part"] = "abstract"


PROSE_WORDS = 10  # words of a full sentence after the keywords
FRONT_NOTE = re.compile(r"@|\b(received|accepted|copyright|licen[sc]e|correspond\w+)\b", re.I)


def end_keywords(rows):
    """The running text after the keywords, without a heading (SAGE,
    Wiley), is not part of them: from the first full sentence after the
    list on, the rows are "unknown" (then see
    mark_unheaded_introduction)."""
    start, prose = None, False
    for k, r in enumerate(rows):
        if r["part"] != "keywords":
            start = None
            continue
        if start is None:
            start, prose = k, False
        if (k > start + 1 and not r["is_heading"] and r["sentence"][-1:] in ".?!"
                and len(r["sentence"].split()) >= PROSE_WORDS
                and not FRONT_NOTE.search(r["sentence"])):
            prose = True
        if prose:
            r["part"] = "unknown"
            if r["section"] == rows[start]["section"]:
                r["section"] = ""


# Labels of a structured abstract, with a colon, on lines of their own or
# at the start of a sentence
STRUCTURED_LABEL = re.compile(
    r"^(Background|Introduction|Objectives?|Aims?|Purpose|Context|Study Design|Design|Setting|"
    r"Methods?|Materials? and Methods|Patients and Methods|Results|Findings|Conclusions?|"
    r"Interpretation|Discussion(?:\s*/\s*Conclusions?)?)\s*:(\s|$)", re.I)
STRUCTURED_LABELS = 3  # different labels on page 1


def mark_structured_abstract(rows):
    """A structured abstract without an "Abstract" heading that was read
    as another part ("BACKGROUND:" as the introduction): three or more
    different labels on page 1, a methods or results label among them.
    Part "abstract" from the first label to at most ABSTRACT_AFTER_LABEL
    sentences after the last one, stopping at a heading or the keywords."""
    page1 = [r for r in rows if r["page"] == 1]
    if any(r["is_heading"] and r["part"] == "abstract"
           and common_part(r["sentence"]) == "abstract" for r in page1):
        return
    labels, places = set(), []
    for k, r in enumerate(page1):
        m = STRUCTURED_LABEL.match(r["sentence"])
        if m:
            labels.add(m.group(1).lower().split()[-1].rstrip("s"))
            places.append(k)
    if len(labels) < STRUCTURED_LABELS or not labels & {"method", "result"}:
        return
    for k in range(places[0], min(len(page1), places[-1] + ABSTRACT_AFTER_LABEL + 1)):
        r = page1[k]
        if (r["part"] in ("back_matter", "keywords", "tables_figures", "references")
                or (r["is_heading"] and k > places[-1])
                or re.match(r"key\s*words", r["sentence"], re.I)):
            break
        r["part"] = "abstract"


KEYWORDS_ROW = re.compile(r"key\s*words?\b", re.I)
ABSTRACT_PAGES = 2  # an abstract ends on the page it starts on or the next


def end_abstract(rows):
    """End an abstract that goes on into the paper because the headings
    after it have names we do not know ("Definition of the disease"):
    at the first heading after its keywords, or where it reaches a third
    page (ABSTRACT_PAGES), at the last heading before that (also one of
    a note that interrupted it). The rest,
    up to the next part of the text, is "other". Notes and keywords
    inside the abstract do not end it; a second abstract further on in
    the paper is left alone."""
    start = next((k for k, r in enumerate(rows) if r["part"] == "abstract"), None)
    if start is None:
        return
    keywords, heading, cut = False, None, None
    for k in range(start + 1, len(rows)):
        r = rows[k]
        if r["part"] in ("back_matter", "keywords", "tables_figures"):
            if r["part"] == "back_matter" and r["is_heading"]:
                heading = k     # the text after a list of abbreviations
            continue
        if r["part"] != "abstract":
            return
        if r["is_heading"] and not KEYWORDS_ROW.match(r["sentence"]):
            if keywords:
                cut = k
                break
            if not is_label_heading(r) and common_part(r["sentence"]) != "abstract":
                heading = k
        keywords = keywords or bool(KEYWORDS_ROW.match(r["sentence"]))
        if r["page"] >= rows[start]["page"] + ABSTRACT_PAGES:
            cut = heading or k
            break
    if cut is not None:
        for r in rows[cut:]:
            if r["part"] == "abstract":
                r["part"] = "other"
            elif r["part"] not in ("back_matter", "keywords", "tables_figures"):
                break


STATEMENT_LABEL = re.compile(r"^([A-Z][\w’'/,& -]{3,60}?)\s*:\s+(?=\S)")


def split_statements(rows):
    """Statements set as running text under another heading of the back
    matter ("Acknowledgments ... Data, code, and materials availability:
    All data ...", Science journals): the label becomes a heading, and
    the text after it is in its section."""
    out, name, old = [], None, None
    for r in rows:
        if r["is_heading"] or r["section"] != old or r["part"] != "back_matter":
            name = None
        old = r["section"]
        if r["part"] == "back_matter" and not r["is_heading"]:
            m = STATEMENT_LABEL.match(r["sentence"])
            if m and common_part(m.group(1)) == "back_matter":
                name = m.group(1)
                out.append(dict(r, section=name, sentence=name + ":", is_heading=True))
                r = dict(r, sentence=r["sentence"][m.end():])
            if name:
                r = dict(r, section=name)
        out.append(r)
    return out


# The word "Abstract" inside a line, read together with the title or the
# authors ("... Smith ABSTRACT: Tin ...", "a b s t r a c t")
ABSTRACT_WORD = re.compile(
    r"(?<!raphical )(?<!RAPHICAL )"
    r"(?:\bABSTRACT\b|\bA B S T R A C T\b|\ba b s t r a c t\b|\b[Aa]bstract\b(?=[:.|]?\s+[A-Z]))"
    r"[\s:.|]*")
FIRST_SECTION = re.compile(r"(1|I)[.\s|]+[A-Za-z]")  # "1. Contracting cardiac muscle"
PLAIN_ABSTRACT_SENTENCES = 3  # full sentences, when the word is not there
PLAIN_ABSTRACT_WORDS = 600


SIZED_LINE = 15       # letters of a line whose size counts (not a drop capital or a mark)
SIZE_CHANGE = 0.06    # sizes further apart than 6% are different


def close_size(a, b):
    return abs(a - b) <= SIZE_CHANGE * max(a, b, 1.0)


def is_full_sentence(row):
    text = row["sentence"]
    return (not row["is_heading"] and text[-1:] in ".?!" and len(text.split()) >= PROSE_WORDS
            and not FRONT_NOTE.search(text))


def follows_abstract(row):
    """Keywords, the introduction or a heading numbered 1."""
    return (row["part"] == "keywords" or bool(KEYWORDS_ROW.match(row["sentence"]))
            or row["is_heading"] and (common_part(row["sentence"]) == "introduction"
                                      or bool(FIRST_SECTION.match(row["sentence"]))))


def abstract_from_word(rows, page1):
    """The rows from the word "Abstract" inside a line of page 1 to what
    follows an abstract, or []. What stands before the word becomes a row
    of its own."""
    for k, r in enumerate(page1):
        m = ABSTRACT_WORD.search(r["sentence"])
        if not m or r["part"] != "unknown" or r["is_heading"]:
            continue
        # the word may be the end of the authors' row, the text the next
        inside = len(r["sentence"][m.end():].split()) >= 4
        first = k if inside else k + 1
        end = next((j for j in range(k + 1, len(page1))
                    if page1[j]["is_heading"] or follows_abstract(page1[j])), None)
        if end is None or end <= first or not (follows_abstract(page1[end]) or (
                m.start() == 0 and inside and page1[end]["part"] == "back_matter")):
            return []
        if inside:
            before = r["sentence"][:m.start()].rstrip()
            if before:
                at = next(j for j, q in enumerate(rows) if q is r)
                rows.insert(at, dict(r, sentence=before))
            r["sentence"] = r["sentence"][m.end():]
        return page1[first:end]
    return []


def abstract_from_block(rows, page1):
    """The first block of page 1 (rows of one letter size without a
    heading between them) with PLAIN_ABSTRACT_SENTENCES full sentences
    that is an abstract, or []: keywords, the introduction or a heading
    numbered 1 come after it, or its size is not that of the running text
    and running text follows."""
    start, body_seen = 0, False
    while start < len(page1):
        r, end = page1[start], start
        while (end < len(page1) and page1[end]["part"] == "unknown" and not page1[end]["is_heading"]
               and page1[end].get("size") == r.get("size")
               and not KEYWORDS_ROW.match(page1[end]["sentence"])):
            end += 1
        block = page1[start:end]
        if sum(map(is_full_sentence, block)) >= PLAIN_ABSTRACT_SENTENCES:
            stop = next((q for q in page1[end:] if q["is_heading"] or q["part"] != "unknown"
                         or follows_abstract(q)), None)
            own_size = bool(r.get("size")) and not close_size(r["size"], r["body"])
            text_follows = any(is_full_sentence(q) and (
                q["page"] == 2 or q["page"] == 1 and q.get("size") and close_size(q["size"], q["body"]))
                for q in page1[end:] + [q for q in rows if q["page"] == 2])
            if stop and follows_abstract(stop) or own_size and text_follows and not body_seen:
                while not is_full_sentence(block[0]):
                    block = block[1:]    # a title or author in the same size
                return block
            body_seen = body_seen or not own_size
        start = max(end, start + 1)
    return []


NAMED_ABSTRACT_WORDS = 700      # ... after the word "Abstract"


def mark_plain_abstract(rows):
    """An abstract without a heading and without labels, in a paper where
    no abstract was found: on page 1, after the word "Abstract" inside a
    line (abstract_from_word), or else the first block of text that is
    set or followed like one (abstract_from_block). Another heading
    ("Case report") does not end an abstract: letters and editorials
    start with text and such a heading."""
    if any(r["part"] == "abstract" for r in rows):
        return
    page1 = [r for r in rows if r["page"] == 1]
    found = abstract_from_word(rows, page1)
    most = NAMED_ABSTRACT_WORDS if found else PLAIN_ABSTRACT_WORDS
    found = found or abstract_from_block(rows, page1)
    if sum(len(r["sentence"].split()) for r in found) <= most:
        for r in found:
            r["part"] = "abstract"


INTRODUCTION_WORDS = 100


def after_abstract(rows):
    """Without a Methods heading either: only the text between the
    abstract and the first heading after it is the introduction, if a
    heading follows (a letter without headings has none)."""
    k = max(i for i, r in enumerate(rows) if r["part"] == "abstract") + 1
    found, words = [], 0
    for r in rows[k:]:
        if r["is_heading"] and r["part"] in ("references", "back_matter") and r["page"] != 1:
            return          # a text without headings of its own
        if r["is_heading"] and words >= INTRODUCTION_WORDS:
            for q in found:
                q["part"] = "introduction"
            return
        if r["part"] == "back_matter" and r["page"] in (1, 2):
            continue        # a list of abbreviations before the text
        if r["part"] != "unknown":
            return
        found.append(r)
        words += len(r["sentence"].split())


def mark_unheaded_introduction(rows):
    """A paper without an "Introduction" heading (Nature and other
    journals start the text after the abstract with no heading): if the
    paper has a methods part somewhere and no introduction part, the
    "unknown" sentences before the first body part (title, authors, an
    abstract without a heading, the introduction) become "introduction",
    so they are not searched as if they could be the Methods. A paper
    without a Methods heading keeps its "unknown" text (it may be a
    Methods section with another name). XML / PDF stress test, December
    2026."""
    parts = {r["part"] for r in rows}
    if "abstract" in parts and not parts & {"introduction", "methods"}:
        after_abstract(rows)
        return
    # a short introduction after the first part is a label ("Background" in a figure)
    first = next((k for k, r in enumerate(rows)
                  if r["part"] in ("methods", "results", "discussion")), len(rows))
    if sum(len(r["sentence"].split()) for r in rows
           if r["part"] == "introduction") < INTRODUCTION_WORDS:
        parts = {r["part"] for r in rows[:first]} | ({"methods"} & parts)
    if "methods" not in parts or "introduction" in parts:
        return
    for r in rows:
        if r["part"] == "back_matter" and r["page"] in (1, 2):
            continue        # a list of abbreviations before the text
        if r["part"] not in ("title", "unknown", "abstract", "keywords"):
            break
        if r["part"] == "unknown":
            r["part"] = "introduction"


def outline_key(text):
    """Letters and digits only, small: how a line is matched to the
    PDF's outline."""
    return re.sub(r"[^0-9a-z]", "", text.lower())


def outline_titles(path):
    """The titles in the PDF's outline (bookmarks), as {key: set of pages
    (1-based), empty if the page is not known}. Many publishers' PDFs
    have one; it names the headings. path: a file or an open
    pdf_doc.PdfDoc."""
    try:
        from .pdf_doc import opened
    except ImportError:
        from pdf_doc import opened
    titles = {}
    try:
        with opened(path) as doc:   # freed now, not at garbage collection
            for item in doc.pdf.get_toc():
                title = (item.get_title() or "").strip()
                m = NUMBERED.match(title)
                dest = item.get_dest()
                index = dest.get_index() if dest is not None else None
                # a numbered title also without its number ("2.1 Study
                # design" names the line "Study design")
                for key in {outline_key(title), outline_key(m.group("title")) if m else ""}:
                    if len(key) < 4:
                        continue
                    pages = titles.setdefault(key, set())
                    if index is not None:
                        pages.add(index + 1)
    except Exception:
        return {}
    return titles


def outline_heading(line, page, outline):
    """A line that is a title of the PDF's outline, on that title's page
    (if known); a numbered line ("2.1 Study design") with or without its
    number."""
    m = NUMBERED.match(line)
    pages = outline.get(outline_key(line))
    if pages is None and m:
        pages = outline.get(outline_key(m.group("title")))
    if pages is None:
        return False
    return not pages or page in pages


def read_pages_and_floats(path, pdf_reading=None):
    """The text of each page without its tables and figures (pdf_layout),
    the tables and figures, and the running headers and footers.
    pdf_reading: the profile's PDF reading options (see profile_options.PDF_READING)."""
    try:
        from .pdf_layout import read_layout
    except ImportError:
        from pdf_layout import read_layout
    found = {}

    def repeated_of(split):
        found["set"] = repeated_lines(split)
        return repeated_test(found["set"])

    def heading_text(text):
        m = NUMBERED.match(text)
        title = m.group("title").strip() if m else text  # "3 | RESULTS", "3 RESULTS"
        return bool(common_part(text) or common_part(title)
                    or REFERENCE_TITLES.match(unspace_heading(text)))

    texts, floats, styles = read_layout(path, repeated_of, heading_text,
                                        captionless=reading_option(pdf_reading, "captionless_tables"),
                                        reading_order=reading_option(pdf_reading, "reading_order"),
                                        superscripts=reading_option(pdf_reading, "superscripts"))
    return texts, floats, found["set"], styles


NO_STYLE = {"key": None, "styled": None}
HEADING_LENGTH = 60  # characters: a longer line is not a part heading
PLAIN_HEADING_WORDS = 6  # a guessed heading this long in the running-text style is text


def heading_style(flat, styles):
    """Whether fonts can be used for headings: at least two lines named
    like a part of the body ("Methods", "2 | RESULTS") are set in a style
    other than the running text (another font or size). Only then is a
    line in the running-text style never taken as a heading."""
    count = 0
    for (_, line), st in zip(flat, styles):
        m = NUMBERED.match(line)
        title = m.group("title") if m else line
        if (len(line) <= HEADING_LENGTH and st["styled"]
                and common_part(title) in BODY_PARTS):
            count += 1
    return count >= 2


def drop_colons(flat, styles):
    """The part headings of a paper that sets them with a colon on lines
    of their own ("Materials and Methods:", "Results:"), without the
    colon. Only if they name PART_STYLE_PARTS parts on more than one page
    (the labels of a structured abstract stand on one page) and no part
    has a heading without a colon."""
    found, plain = {}, False
    for k, ((page, line), st) in enumerate(zip(flat, styles)):
        if st["styled"] and not st.get("run_in") and not st.get("rest"):
            part = heading_part(line.rstrip(": ")) if line[:1].isupper() else None
            if part in BODY_PARTS:
                if line.endswith(":"):
                    found[k] = (page, part)
                else:
                    plain = True
    if plain or len({p for _, p in found.values()}) < PART_STYLE_PARTS or len({pg for pg, _ in found.values()}) < 2:
        return flat
    return [(page, line.rstrip(": ") if k in found or (line.endswith(":") and styles[k]["styled"]
             and heading_part(line.rstrip(": ")) == "abstract") else line) for k, (page, line) in enumerate(flat)]


PART_STYLE_PARTS = 3  # distinct parts whose headings share the part style


def part_heading_lines(flat, styles, least=PART_STYLE_PARTS):
    """The paper's part-heading style, checked for this paper: the style
    (font and size) shared by headings of least or more different parts
    ("Introduction", "Methods", "Discussion") on more than one page.
    Returns, for each part, the indices of the lines that name it in
    that style; empty if the part headings do not share one style."""
    candidates = []
    for k, ((_, line), st) in enumerate(zip(flat, styles)):
        m = NUMBERED.match(line)
        title = (m.group("title") if m else line).strip()
        named = common_part(title)
        if (st["key"] and len(line) <= HEADING_LENGTH and title[:1].isupper()
                and named in BODY_PARTS | {"abstract"}):
            candidates.append((k, st["key"], named))
    best, best_parts = None, set()
    for _, key, _ in candidates:
        # only a style used on more than one page: the labels of a
        # structured abstract (all on one page) share a style and may name
        # more parts than the part headings; they must not win over them
        same = [(k, named) for k, other, named in candidates if same_style(key, other)]
        if len({flat[k][0] for k, _ in same}) < 2:
            continue
        parts = {named for _, named in same}
        if len(parts) > len(best_parts):
            best, best_parts = key, parts
    if len(best_parts) < least:
        return {}
    lines = {}
    for k, key, named in candidates:
        if same_style(key, best):
            lines.setdefault(named, set()).add(k)
    return lines


def heading_look(line, style):
    """How a heading is set: its font and size, and whether it is all in
    capitals ("METHODS" over "Search strategy" in the same font)."""
    m = NUMBERED.match(line)
    title = m.group("title") if m else line
    return (style["key"], title.upper() == title) if style["key"] and style["styled"] else None


def same_look(a, b):
    return bool(a and b and a[1] == b[1] and same_style(a[0], b[0]))


LONG_HEADING = 200     # characters of a heading over several lines
TEXT_SHARE = 0.1       # a look with more finished sentences than this is text


def heading_looks(flat, styles):
    """The looks in which this paper sets headings: another font or size
    than the running text, used for a part name or a numbered heading
    after page 1 ("Methods", "2.1 Search strategy"), and seldom for
    lines that end a sentence."""
    lines, named = [], []
    for (page, line), st in zip(flat, styles):
        look = None if st.get("run_in") or st.get("rest") or st.get("sideways") else heading_look(line, st)
        if not look or page == 1:
            continue
        lines.append((look, line))
        m = NUMBERED.match(line)
        title = (m.group("title") if m else line).strip()
        if len(line) <= HEADING_LENGTH and title[:1].isupper() and (
                common_part(title) in BODY_PARTS | {"back_matter"} or (m and "." in m.group("num").strip("."))):
            named.append(look)
    looks = []
    for look in dict.fromkeys(named):
        same = [ln for k, ln in lines if same_look(k, look)]
        if sum(bool(FINISHED.search(ln)) and len(ln) > HEADING_LENGTH / 2 for ln in same) <= TEXT_SHARE * len(same):
            looks.append(look)
    return looks


def in_heading_look(line, style, looks):
    if style.get("run_in") or style.get("rest") or style.get("sideways"):
        return False
    look = heading_look(line, style)
    return any(same_look(look, k) for k in looks)


def nested_looks(flat, styles):
    """Whether headings with other names stand between "Methods" (or
    "Results") and the next part name in the look of the part's own
    heading: then the look does not tell the levels of this paper."""
    opened = None
    for (page, line), st in zip(flat, styles):
        look = None if st.get("run_in") or len(line) > HEADING_LENGTH else heading_look(line, st)
        if not look or not line[:1].isalnum():
            continue
        m = NUMBERED.match(line)
        title = (m.group("title") if m else line).strip()
        name = common_part(title)
        if name or REFERENCE_TITLES.match(unspace_heading(title)):
            opened = look if name in ("methods", "results") else None
        elif title[:1].isupper() and same_look(look, opened):
            return True
    return False


LEVEL_PARTS = 2         # parts whose headings show the look of the upper level, with LOWER_HEADINGS
LOWER_HEADINGS = 3      # headings in another look that show that the levels differ


def top_level_look(flat, styles, part_lines):
    """The look of the paper's part headings (part_heading_lines; without
    PART_STYLE_PARTS parts, of LEVEL_PARTS), if its subheadings are set in
    another one: then a heading in this look with a name we do not know
    ("Related work") is a part of its own. None if the paper does not tell
    its levels apart, or numbers its headings."""
    ks = sorted(k for ks in (part_lines or part_heading_lines(flat, styles, LEVEL_PARTS)).values() for k in ks)
    looks = [heading_look(flat[k][1], styles[k]) for k in ks]
    look = max(looks, key=lambda a: sum(same_look(a, b) for b in looks), default=None)
    if not look or any(NUMBERED.match(flat[k][1]) for k in ks):
        return None
    lower = sum(k > ks[0] and not same_look(heading_look(flat[k][1], st), look)
                and not common_part(flat[k][1]) and stands_alone(flat, styles, k)
                for k, st in enumerate(styles) if st["styled"])
    return look if lower >= LOWER_HEADINGS else None


def same_style(a, b):
    """Same font, and sizes within 5% (sizes are rounded and differ a
    little between lines set in the same style)."""
    return bool(a and b and a[0] == b[0] and abs(a[1] - b[1]) <= 0.05 * max(a[1], b[1]))


def join_heading_lines(flat, styles):
    """Join a heading that runs over two or three lines in the same
    style ("2 | CHALLENGES ENCOUNTERED" / "IN APPLYING EXISTING
    METHODS"). The next line joins if it has the same style, is not a
    heading of its own (numbered, or named like a part) and either both
    lines are in capitals, the first ends with a word such as "of" or
    "the", or the next starts with a small letter. The first line must
    look like the start of a heading (numbered, in capitals, or short
    and starting with a capital) and must not end with a line-end
    hyphen (italic quotes and affiliations are set in other fonts too)."""
    out, out_styles = [], []
    for (page, line), st in zip(flat, styles):
        if out:
            (prev_page, prev), prev_st = out[-1], out_styles[-1]
            m = NUMBERED.match(prev)
            prev_title = m.group("title") if m else prev
            words = prev.split()
            if (prev_page == page and st["styled"] and prev_st["styled"]
                    and same_style(st["key"], prev_st["key"]) and len(prev) <= 2 * HEADING_LENGTH
                    and not ENDS_SENTENCE.search(prev) and not common_part(prev_title)
                    and not prev.endswith((BREAK, "-"))
                    and (m or prev.isupper()
                         or (prev[:1].isupper() and len(words) <= 8 and len(prev) <= HEADING_LENGTH))
                    and not NUMBERED.match(line)
                    # "2.1 | SEARCH STRATEGY AND" + "SUMMARY": the first
                    # line runs on, so a part name may follow
                    and (not common_part(line) or (words and words[-1].lower() in NOT_HEADING_END))
                    and not CAPTION.match(line)
                    and ((prev.isupper() and line.isupper())
                         or (words and words[-1].lower() in NOT_HEADING_END)
                         or line[:1].islower())
                    and len(prev) + len(line) < 100
                    and prev.count(" ") + line.count(" ") < 13):
                # (a joined heading stays short enough for numbered_heading)
                out[-1] = (page, prev + " " + line)
                # the last line says what comes after the joined heading:
                # room, or the paragraph it starts
                out_styles[-1] = dict(prev_st, **{k: st[k] for k in ("room", "run_in") if k in st})
                continue
        out.append((page, line))
        out_styles.append(st)
    return out, out_styles


ITALIC = re.compile(r"ital|obliq|slant|[-.]I(t|$)", re.I)      # names of italic fonts
LETTERED = re.compile(r"^(?:[A-Z]|[IVX]+)\.\s")     # "A. Rationale", "IV. Discussion"


def heading_goes_on(prev, prev_st, flat, styles, k, looks):
    """Whether line k goes on the heading prev, which fills its line: the
    same style, and the first word of line k would not have fitted. prev
    is set in a look of this paper's headings; or else (the look of a
    subheading, which no part name shows) it reads like a title, is not
    smaller than the running text, and the running text starts right
    after line k."""
    (page, line), st = flat[k], styles[k]
    m = NUMBERED.match(prev)
    if (not (st["styled"] and prev_st["styled"] and same_style(st["key"], prev_st["key"]))
            or prev_st.get("run_in") or prev_st.get("rest") or st.get("rest") or prev_st.get("sideways")
            or not prev[:1].isalnum() or small_start(prev)
            or NUMBERED.match(line) or LETTERED.match(line) or CAPTION.match(line) or CAPTION.match(prev)
            or common_part(m.group("title") if m else prev)
            # "II. FRAMEWORK" over "Rationale"; but "... in cells with" / "PRRSV"
            or prev.isupper() and not line.isupper()
            or prev_st.get("room") is None or prev_st["room"] >= (st.get("lead") or 0)
            or len(prev) + len(line) >= LONG_HEADING):
        return False
    if heading_part(line) and prev.split()[-1].lower() not in NOT_HEADING_END:
        return False        # "KEY MESSAGES" over "INTRODUCTION"
    known = in_heading_look(prev, prev_st, looks)
    # a colon ends a line of a heading as well ("Diversity and inclusion:")
    if (FINISHED if known else ENDS_SENTENCE).search(prev):
        return False
    # "Animals" over "Mice. We kept ...": two headings, unless the first
    # one reaches the edge of the column
    if (st.get("run_in") or not known) and not prev_st.get("firm"):
        return False
    if known:
        return True
    after = styles[k + 1] if k + 1 < len(flat) and flat[k + 1][0] == page else None
    # a long line in italics may be a quote
    titled = (m and "." in m.group("num").strip(".") or is_heading(prev, line)
              or prev[:1].isupper() and not ITALIC.search(st["key"][0]))
    return bool(page > 1 and titled and st["size"] >= 0.97 * st["body"]
                and after and after["styled"] is False and abs(after["size"] - st["body"]) <= 0.05 * st["body"]
                and flat[k + 1][1][:1].isupper())


def text_follows(flat, styles, k):
    """Whether the running text starts after line k, on its page: with a
    capital letter, or a name such as "mTOR"."""
    if k + 1 >= len(flat) or flat[k + 1][0] != flat[k][0]:
        return False
    after = styles[k + 1]
    return bool(after.get("size") and close_size(after["size"], after["body"]) and after["styled"] is not True
                and (flat[k + 1][1][:1].isupper() or NAME_START.match(flat[k + 1][1])))


def joinable(prev, prev_st, line, st):
    """What every join of two lines of a heading asks: no run-in heading,
    no finished sentence, no line that starts a heading of its own."""
    return not (any(s.get(n) for s in (prev_st, st) for n in ("run_in", "rest", "sideways"))
                or prev.endswith((BREAK, "-", ":", ",")) or not prev[:1].isalnum() or small_start(prev) or FINISHED.search(prev)
                or CAPTION.match(prev) or CAPTION.match(line) or NUMBERED.match(line) or LETTERED.match(line)
                or heading_part(prev) or heading_part(line) or len(prev) + len(line) >= LONG_HEADING
                or line.endswith((",", ";")))


def larger_goes_on(prev, prev_st, flat, styles, k):
    """Whether line k goes on the heading prev by its size alone: both
    lines are larger than the running text, one of them in two fonts (a
    species name in italics), and the running text or a third such line
    comes after them."""
    line, st = flat[k][1], styles[k]
    size, body = prev_st.get("size"), prev_st.get("body")
    if not size or not st.get("size") or flat[k][0] == 1 or not joinable(prev, prev_st, line, st):
        return False
    return bool(size > 1.03 * body and abs(size - st["size"]) <= 0.02 * size
                and (prev_st["key"] is None or st["key"] is None or prev_st["key"] != st["key"])
                and prev_st.get("firm") and (prev_st["room"] < st["lead"] or line[:1].islower())
                and text_follows(flat, styles, k))


def small_letter_goes_on(prev, prev_st, flat, styles, k):
    """Whether line k goes on the heading prev because it starts with a
    small letter in the same look, and the running text comes after it."""
    line, st = flat[k][1], styles[k]
    return bool(flat[k][0] > 1 and line[:1].islower() and prev_st["styled"] and st["styled"]
                and same_style(prev_st["key"], st["key"]) and joinable(prev, prev_st, line, st)
                and heading_size(prev_st) and not ITALIC.search(st["key"][0])
                and text_follows(flat, styles, k))


HEADING_LINES = 4       # a heading has at most so many lines
HEADING_LETTERS = 0.85  # of the signs of a heading of several lines are letters (not a formula)
HEADING_WORD = 3.5      # letters of its words, on average


def heading_block(flat, styles, k):
    """The end of the lines from k on that are one heading of two to
    HEADING_LINES lines, or 0: lines in one look that is not the running
    text's, each but the last one filled up to the edge of the column, no
    finished sentence, and the running text starts after them."""
    (page, line), st = flat[k], styles[k]
    if (page == 1 or not st["styled"] or not heading_size(st) or not line[:1].isalnum() or small_start(line)
            or k and flat[k - 1][0] == page and same_style(styles[k - 1]["key"], st["key"])):
        return 0
    end = k + 1
    while end < len(flat) and flat[end][0] == page and same_style(styles[end]["key"], st["key"]):
        end += 1
    lines = [x for _, x in flat[k:end]]
    text = " ".join(lines)
    if (not 2 <= len(lines) <= HEADING_LINES or len(text) > LONG_HEADING or not text_follows(flat, styles, end - 1)
            or styles[end].get("rest") or re.search(r"[.,;:]$", text) or ADDRESS_NOTE.search(text)
            or any(st.get(n) for st in styles[k:end] for n in ("run_in", "rest", "sideways"))):
        return 0
    signs = text.replace(" ", "")
    if (sum(c.isalpha() for c in signs) < HEADING_LETTERS * len(signs)
            or len(signs) < HEADING_WORD * len(text.split())
            or any(CAPTION.match(x) or heading_part(x) or FINISHED.search(x) for x in lines)
            or any(NUMBERED.match(x) or LETTERED.match(x) for x in lines[1:])
            or any(a.isupper() and not b.isupper() for a, b in zip(lines, lines[1:]))):
        return 0
    filled = all(a.get("firm") and a.get("room") is not None and a["room"] < (b.get("lead") or 0)
                 for a, b in zip(styles[k:end - 1], styles[k + 1:end]))
    return end if filled else 0


LINES_APART = 1.5       # x the letter height: the lines of a heading are not further apart
SPACE_OVER = 0.25       # x the letter height: so much more space is over a heading than in it
HEADING_SPACE = 1.6     # x the letter height: from the line before down to a heading of one line
PROSE_LENGTH = 30       # characters of a line that is running text, not a label
ORDINARY = re.compile(r"[A-Z][a-z]+(?:[ ,:;-]|$)")      # a word with a capital, no short form


def in_title_case(line):
    """Whether the words of a line start with capitals ("Use of Oral Care")."""
    words = re.findall(r"[^\W\d_]{4,}", line)[1:]
    return not words or sum(w[0].isupper() for w in words) > len(words) / 2


def in_capitals(line):
    """Whether most letters of a line are capitals ("EFFECTS OF mTOR")."""
    return sum(c.isupper() for c in line) > 0.6 * sum(c.isalpha() for c in line)


def prose_follows(flat, styles, k):
    """Whether at least two lines like running text follow line k, but in
    another font or a little smaller than the most of the paper: a long
    line that starts with a capital letter, and one more in its look."""
    if k + 2 >= len(flat) or flat[k + 1][0] != flat[k][0] or not styles[k + 1]["body"]:
        return False
    line, after = flat[k + 1][1], styles[k + 1]
    return bool(len(line) >= PROSE_LENGTH and line[:1].isupper()
                and 0.85 <= after["size"] / after["body"] <= 1.05
                and same_style(styles[k + 2]["key"], after["key"]))


def starts_anew(line, st, following, after):
    """Whether the line after a line of a heading is no part of it: it had
    room for the next line's first word, and the next line starts like a
    heading of its own or would have fitted as a whole."""
    room = st.get("room") or 0
    if room < (after.get("lead") or 0):
        return False
    return bool(ORDINARY.match(following) and not in_title_case(line)
                or room > (0.5 * len(following) + 2) * after["size"])


def spaced_heading(flat, styles, k):
    """The end of the lines from k on that the space on the page shows to
    be one heading of two to HEADING_LINES lines, or 0: lines in one look
    that is not the running text's (or larger than it, with a name in
    italics), as close to each other as the lines of a paragraph, with more
    space over the first one (or it is the first of its column), and the
    running text after them. Unlike in heading_block, a line need not be
    filled (the edge of the column must show, though: lines set in the
    middle may be two headings), and another heading may stand before."""
    (page, line), st = flat[k], styles[k]
    size, body = st["size"] or 1, st["body"]
    larger = size > 1.03 * body
    if (page == 1 and not NUMBERED.match(line) or not (st["styled"] or larger and st["key"] is None)
            or not heading_size(st) or not line[:1].isalnum() or small_start(line)):
        return 0
    end, apart = k + 1, 0       # apart: the widest distance between two of the lines
    while end < len(flat) and flat[end][0] == page:
        more, up = styles[end], styles[end].get("above")
        if up is None or up > LINES_APART * size:
            break
        if not (same_style(more["key"], st["key"]) or larger and abs(more["size"] - st["size"]) <= 0.02 * size):
            break
        apart, end = max(apart, up), end + 1
    lines = [x for _, x in flat[k:end]]
    text = " ".join(lines)
    over = st.get("above")
    if (not 2 <= len(lines) <= HEADING_LINES or len(text) > LONG_HEADING
            or over is not None and over < apart + SPACE_OVER * size
            or end >= len(flat) or flat[end][0] != page
            or not all(s.get("firm") for s in styles[k:end - 1])
            or not (text_follows(flat, styles, end - 1)
                    or prose_follows(flat, styles, end - 1) and not same_style(styles[end]["key"], st["key"]))
            or re.search(r"[.,;]$", text) or ADDRESS_NOTE.search(text)
            or any(s.get(n) for s in styles[k:end] for n in ("run_in", "rest", "sideways"))):
        return 0
    signs = text.replace(" ", "")
    if (sum(c.isalpha() for c in signs) < HEADING_LETTERS * len(signs)
            or len(signs) < HEADING_WORD * len(text.split())
            or any(CAPTION.match(x) or FINISHED.search(x) and not x.endswith("?") for x in lines)
            or any(heading_part(x) and not x[:1].islower() for x in lines)
            or any(NUMBERED.match(x) or LETTERED.match(x) for x in lines[1:])
            or any(a.isupper() and not in_capitals(b) for a, b in zip(lines, lines[1:]))
            or any(starts_anew(a, s, b, t) for a, s, b, t in zip(lines, styles[k:], lines[1:], styles[k + 1:]))):
        return 0
    return end


def join_heading_blocks(flat, styles):
    """Each heading of several lines (heading_block, spaced_heading) as one
    line."""
    out, out_styles, k = [], [], 0
    while k < len(flat):
        (page, line), st = flat[k], styles[k]
        end = heading_block(flat, styles, k) or spaced_heading(flat, styles, k) or k + 1
        for _, more in flat[k + 1:end]:
            if line.endswith(BREAK):
                line = line[:-1] + (more if more[:1].islower() else "-" + more)
            else:
                line += ("" if line.endswith("-") else " ") + more
        out.append((page, line))
        out_styles.append(st if end == k + 1 else dict(st, room=styles[end - 1].get("room"), wrapped=True))
        k = end
    return out, out_styles


def join_wrapped_headings(flat, styles, looks):
    """Join the lines of a heading that fills its line and goes on in the
    next one (heading_goes_on); the last line may be the start of a
    paragraph ("3.5. Work and" / "Engagement. Nurses said ...")."""
    out, out_styles = [], []
    for k, ((page, line), st) in enumerate(zip(flat, styles)):
        if (out and out[-1][0] == page and st.get("beside") is not None and st["styled"]
                and out_styles[-1]["styled"] and same_style(st["key"], out_styles[-1]["key"])
                and not out_styles[-1].get("run_in") and not out_styles[-1].get("rest")
                and len(out[-1][1]) + len(line) < LONG_HEADING):
            out[-1] = (page, out[-1][1] + (" " if st["beside"] else "") + line)
            out_styles[-1] = dict(out_styles[-1], room=st.get("room"), run_in=st.get("run_in"))
            continue
        if out and out[-1][0] == page and (
                larger_goes_on(out[-1][1], out_styles[-1], flat, styles, k)
                or small_letter_goes_on(out[-1][1], out_styles[-1], flat, styles, k)):
            out[-1] = (page, out[-1][1] + " " + line)
            out_styles[-1] = dict(out_styles[-1], room=st.get("room"), wrapped=True)
            if not out_styles[-1]["styled"]:
                out_styles[-1]["styled"] = True
            continue
        if out and out[-1][0] == page and heading_goes_on(out[-1][1], out_styles[-1], flat, styles, k, looks):
            prev = out[-1][1]
            if prev.endswith(BREAK):
                joined = prev[:-1] + (line if line[:1].islower() else "-" + line)
            else:
                joined = prev + " " + line
            out[-1] = (page, joined)
            out_styles[-1] = dict(out_styles[-1], room=st.get("room"), wrapped=True, run_in=st.get("run_in"))
            continue
        out.append((page, line))
        out_styles.append(st)
    return out, out_styles


def float_rows(floats, vocab, table_cells=None):
    """Rows for the tables and figures found in the running text: the
    caption (split into sentences), then one row per line of the table
    or figure. Part tables_figures; the section is the caption's first
    line, so a figure cited from the Methods is found by its label.
    table_cells: if given, the cells of each table (from table_rows, in
    the order of the tables); a table with cells then gives its
    table_grid.cell_units instead of its lines (notes split into
    sentences)."""
    try:
        from .table_grid import cell_units
    except ImportError:
        from table_grid import cell_units
    rows = []
    tables = iter(table_cells) if table_cells is not None else None
    for number, fl in enumerate(floats, 1):
        section = tidy_float(fl["label"], vocab)
        caption = tidy_float(fl["caption"], vocab)
        texts = [(s, False, {}) for _, s in split_sentences(caption)]
        cells = next(tables) if tables is not None and fl["kind"] == "table" else None
        table = section if fl["kind"] == "table" else ""
        # rows from a table with cells are marked in_table (values.py reads
        # the cells); notes and captions stay text. The table, row and
        # column go to the hits (a table's lines: the table only)
        if cells:
            for u in cell_units(cells):
                where = {"table": table, "row": u["row"], "col": u["col"] or ""}
                texts += ([(s, False, where) for _, s in split_sentences(u["text"])]
                          if u["role"] == "note" else [(u["text"], True, where)])
        else:
            in_table = fl["kind"] == "table" and bool(fl.get("cells"))
            texts += [(tidy_float(t, vocab), in_table,
                       {"table": table})
                      for t in fl["lines"]]
        rows += [{"page": fl["page"], "part": "tables_figures", "section": section,
                  "sentence": t, "is_heading": False, "in_table": flag, "float": number, **where}
                 for t, flag, where in texts if t.strip()]
    return rows


# Table text in the running text (PDF only). pdfium reads a table that
# sits in a column of text as lines of the body, so table rows end up
# in the Methods. Two simple signs, kept narrow: a sentence that starts
# like a table row (two or more numbers or empty cells "-" and a short
# capital abbreviation among its first six words, and no word starting
# with a small letter among the first four), or a "Table N
# continued" line followed by column headings. A dash right after the
# first word is a separator ("CASP - 2 reviewers", "2.1 - DATA
# SYNTHESIS"), not an empty cell; a numbered heading is not a row.
TABLE_NUMBER = re.compile(r"^(<|>|\u2264|\u2265)?\d+([.,]\d+)?([\u2013-]\d+)?%?$")
TABLE_YEAR = re.compile(r"^(19|20)\d\d$")
TABLE_ABBR = re.compile(r"^[A-Z]{2,5}$")
TABLE_EMPTY = {"-", "\u2013", "\u2014"}
TABLE_NOT_ABBR = {"AND", "OR", "NOT", "FOR", "OF", "THE", "IN"}
TABLE_CONTINUED = re.compile(r"\bTable\s+[A-Z]?\d+\s*\(?continued\b\)?|"
                             r"\(continued\)\s*Table\s+[A-Z]?\d+\b", re.I)
TABLE_TEXT_SECTION = "Table text (PDF)"


def table_row_like(sentence):
    words = [w.strip(",;()") for w in sentence.split()[:6]]
    if any(w[:1].islower() for w in words[:4]):
        return False
    numbers = sum((bool(TABLE_NUMBER.match(w)) and not TABLE_YEAR.match(w))
                  or (w in TABLE_EMPTY and i != 1) for i, w in enumerate(words))
    return numbers >= 2 and any(TABLE_ABBR.match(w) and w not in TABLE_NOT_ABBR
                                for w in words)


def table_continued_like(sentence):
    m = TABLE_CONTINUED.search(sentence)
    if not m:
        return False
    after = sentence[m.end():].split()[:6]
    return not after or sum(w[:1].isupper() for w in after) >= 4


def mark_table_text(rows):
    """Move sentences that look like table text out of the body parts
    (and out of "unknown") into tables_figures. A short row can be read
    as a heading; it is moved too, and the sentences after it get back
    the section before it (so a stage or use is still read from the
    real heading)."""
    section = None  # the section before a heading that was a table row
    wrong = None  # that heading
    before, prev = "", None  # the section of the last row that is not table text
    for r in rows:
        if prev is not None and prev["section"] != TABLE_TEXT_SECTION:
            before = prev["section"]
        prev = r
        if wrong is not None and r["section"] == wrong:
            r["section"] = section
        elif r["is_heading"]:
            wrong = None
        if r["part"] not in BODY_PARTS | {"unknown", "other"}:
            continue
        text = r["sentence"]
        if r["is_heading"] and NUMBERED.match(text):
            continue
        if table_row_like(text) or table_continued_like(text):
            if r["is_heading"]:
                if wrong is None:
                    section = before
                wrong = r["section"]
            r["part"] = "tables_figures"
            r["section"] = TABLE_TEXT_SECTION
            r["is_heading"] = False


