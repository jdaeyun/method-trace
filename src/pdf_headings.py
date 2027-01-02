"""Which lines of a PDF are headings: by their words, their number, and
how they are set compared with the paper's other headings and its text.
"""
import re

if __package__:
    from .pdf_doc import opened
    from .pdf_signs import BOLD
    from .section_names import common_part, METHODS_LIKE, REFERENCE_TITLES, unspace_heading
    from .sentences import BREAK, ENDS_SENTENCE, heading_part, NUMBERED, SUPERSCRIPT
else:
    from pdf_doc import opened
    from pdf_signs import BOLD
    from section_names import common_part, METHODS_LIKE, REFERENCE_TITLES, unspace_heading
    from sentences import BREAK, ENDS_SENTENCE, heading_part, NUMBERED, SUPERSCRIPT


BODY_PARTS = {"introduction", "methods", "results", "discussion"}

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

# ... a finished sentence (no colon): quotes, brackets and citations after
# the full stop allowed ('."', ".[12]", ".¹²")
FINISHED = re.compile(r"[.!?][\"')\]’”]*" + SUPERSCRIPT + r"$")

# an award or trial number ("NIH R01HL000001"), or thanks to a funder over two
# lines: not a heading (is_heading)
AWARD = re.compile(r"\b[A-Z][A-Z\d]{0,4}\d{5,}\b|\b\d{7,}\b|\backnowledges?\b")

# A first word that is written so everywhere ("mTOR", "circRNA"), in a line
# of three words or more (not a formula or a unit)
NAME_START = re.compile(r"[a-z]{1,4}[A-Z][\w-]*\s")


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


# An author with initials, as reference lists give them: "Y. Zhang,", "Zhang, Y.," or "Zhang Y,"
_NAME = r"[A-Z][\w'\u2019-]+"
AUTHOR = re.compile(rf"(?:\b[A-Z]\.[ -]?){{1,3}}({_NAME}),|\b({_NAME}),? (?:[A-Z]\.[ -]?){{1,3}}(?:,|;|\band\b|&)|"
                    rf"\b({_NAME}) [A-Z]{{1,3}}(?=[,;.])")


def is_entry(title):
    """Whether the text after a number is an entry of a reference list, not
    a heading: "et al." or two authors with initials (AUTHOR) and different
    names (not "Phase I, Phase II, and Phase III")."""
    return bool(re.search(r"\bet\s+al\b", title)) or len({"".join(m) for m in AUTHOR.findall(title)}) >= 2


def numbered_heading(line, top):
    """If line is a numbered heading that fits the numbering so far, return
    (numbers, title). top is the number of the last top-level section, or
    None. The numbers must go up one by one (1, 2, 3; 2.1 under 2), so a
    numbered list in the text is not taken as a heading; nor is an entry of
    a reference list (is_entry)."""
    m = NUMBERED.match(line)
    if not m or is_entry(m.group("title")):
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
UNNAMED_CHAIN = 4       # top-level headings of a chain in which no name is known (one_look)

# "a Sampling of the trees", "B. Counts"
LETTER_NUMBER = re.compile(r"^([a-z]|[A-Z])[.)]?\s+[A-Z][^\W\d_]{2}")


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
    None (also for is_entry). weak: a top-level number with only a space after it and a
    title that is not a common or methods-like name ("2 Origin of ..."),
    which may continue a chain but not start one."""
    m = NUMBERED.match(line)
    if not m or is_entry(m.group("title")):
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
    titles = {(tuple(nums), title) for _, (nums, title, _) in found}
    cands = []
    for i, (nums, title, weak) in found:
        if nums == [flat[i][0]] and len(numbers[re.sub(r"\d", "", title).lower()]) > 1:
            continue
        m = re.match(rf"(.*\S)\s+{flat[i][0]}$", title)
        if m and (tuple(nums), m.group(1)) in titles:
            continue        # the running header of the section, with the page number after it
        if styled and flat_styles[i]["styled"] is False and len(nums) == 1 and not common_part(title):
            continue
        named = bool(common_part(title)) or bool(METHODS_LIKE.search(title))
        # the first heading of a paper may have a name of its own ("1 Rooms of the town")
        cands.append((i, nums, 1 + (CHAIN_NAMED if named else 0), weak and not larger_letters(flat_styles[i])))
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
    # (an appendix of codes, footnotes), not the paper's headings, unless it is
    # set like the headings of a paper
    if len(chosen) < 2 or not any(gain > 1 for i, _, gain, _ in cands if i in chosen) and not one_look(
            [(flat[i][1], flat_styles[i]) for i, nums, _, _ in cands if i in chosen and len(nums) == 1]):
        return set()
    texts = {(flat[i][0], flat[i][1]) for i in chosen}
    return chosen | {i for i, _, _, _ in cands if (flat[i][0], flat[i][1]) in texts}


def larger_letters(style):
    """Whether a line is in a font of its own and larger than the running text."""
    return bool(style.get("styled")) and (style.get("size") or 0) > 1.03 * (style.get("body") or 0)


def one_look(lines):
    """Whether the numbered lines [(line, style)], UNNAMED_CHAIN or more, are
    all set in one look and in letters larger than the running text."""
    looks = [heading_look(line, st) for line, st in lines]
    return (len(lines) >= UNNAMED_CHAIN and looks[0] is not None
            and all(look is not None and same_style(look[0], looks[0][0]) for look in looks)
            and all(larger_letters(st) for _, st in lines))


def lettered_headings(flat, styles):
    """The indices of the subheadings that have a letter for a number ("a
    Sampling", "b Counts", "B. Counts"): lines of one look, after page 1, each on a line of
    its own over running text, whose letters go a, b, c (and start again
    at a), two or more in a row."""
    found, last = set(), None       # last: (index, letter, style) of the line before in the row
    for i, (page, line) in enumerate(flat):
        m, st = LETTER_NUMBER.match(line), styles[i]
        if (not m or page == 1 or not st.get("styled") or not heading_size(st) or len(line) > LONG_HEADING
                or any(st.get(n) for n in ("run_in", "rest", "sideways")) or re.search(r"[.,;:]$", line)
                or not text_follows(flat, styles, i)):
            continue
        letter = m.group(1)
        if last and ord(letter) == ord(last[1]) + 1 and same_style(st["key"], last[2]["key"]):
            found |= {last[0], i}
        elif letter.lower() != "a":
            continue
        last = (i, letter, st)
    return found


def in_small_print(style):
    """A line in letters smaller than the running text."""
    size, body = style.get("size"), style.get("body")
    return bool(size and body and size < body and not close_size(size, body))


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
SIZE_CHANGE = 0.06    # sizes further apart than 6% are different


def close_size(a, b):
    return abs(a - b) <= SIZE_CHANGE * max(a, b, 1.0)


def outline_key(text):
    """Letters and digits only, small: how a line is matched to the
    PDF's outline."""
    return re.sub(r"[^0-9a-z]", "", text.lower())


def outline_titles(path):
    """The titles in the PDF's outline (bookmarks), as {key: set of pages
    (1-based), empty if the page is not known}. Many publishers' PDFs
    have one; it names the headings. path: a file or an open
    pdf_doc.PdfDoc."""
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


HEADING_LENGTH = 60  # characters: a longer line is not a part heading


STYLED_HEADINGS = 2     # so many known headings in a style of their own show that the paper's headings have one


def heading_style(flat, styles, outline=None):
    """Whether fonts can be used for headings: STYLED_HEADINGS lines that
    are headings for another reason than their font are set in a style
    other than the running text (another font or size). These are lines named
    like a part of the body ("Methods", "2 | RESULTS"); or, for a paper whose
    sections have other names, titles of the PDF's outline (outline_titles), or
    the top-level headings of its numbering (numbered_chain). Only then is a
    line in the running-text style never taken as a heading."""
    def enough(known):
        return sum(bool(styles[k]["styled"]) for k in known) >= STYLED_HEADINGS

    def part_name(line):
        m = NUMBERED.match(line)
        return len(line) <= HEADING_LENGTH and common_part(m.group("title") if m else line) in BODY_PARTS
    return (enough(k for k, (_, line) in enumerate(flat) if part_name(line))
            or bool(outline) and enough(k for k, (page, line) in enumerate(flat) if outline_heading(line, page, outline))
            or enough(k for k in numbered_chain(flat, styles, False, len(flat))
                      if len(chain_candidate(flat[k][1])[0]) == 1))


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
RUN_IN_PARTS = {"introduction", "methods", "results", "discussion"}      # where run-in headings are subheadings
LOWER_HEADINGS = 3      # headings in another look that show that the levels differ


# "Results", "4. Our findings", "Discussion and implications"
OUTCOME_HEADING = re.compile(r"(?:\W*\d[\d.]*\s*)?(?:(?:main|our|study)\s+)?(?:results?|findings?|discussions?)\b"
                             r"[\w\s,&]{0,30}", re.IGNORECASE)
TOPIC_HEADINGS = 3      # so many headings of unknown names between the Methods and the Conclusion are chapters


def chapters_by_topic(flat, styles, start, look):
    """Whether the paper has no Results and no Discussion but chapters named
    by their topic between its Methods and its Conclusion, all in the look
    of the part headings. (A protocol has no Results either, but its
    headings after "Methods" are the Methods', and no Conclusion ends it.)
    start: the line of the first part heading."""
    lines = range(start, len(flat))
    if any(OUTCOME_HEADING.fullmatch(flat[k][1].rstrip(".: ")) for k in lines):
        return False
    topics, after_methods = 0, False
    for k in lines:
        line, st = flat[k][1], styles[k]
        if not st["styled"] or not same_look(heading_look(line, st), look):
            continue
        name = common_part(line.rstrip(".: "))
        if name == "methods" or re.search(r"\bmethod(s|ology)\b", line, re.IGNORECASE):     # "Sources and methods"
            topics, after_methods = 0, True
        elif name == "discussion" and line.lower().startswith("conclu"):
            return after_methods and topics >= TOPIC_HEADINGS
        elif not name and stands_alone(flat, styles, k):
            topics += 1
    return False


def top_level_look(flat, styles, part_lines):
    """The look of the paper's part headings (part_heading_lines; without
    PART_STYLE_PARTS parts, of LEVEL_PARTS), if its subheadings are set in
    another one: then a heading in this look with a name we do not know
    ("Related work") is a part of its own. None if the paper does not tell
    its levels apart, or numbers its headings. Run-in headings ("Sample. We
    asked ...") are a lower level too, if the headings under Methods,
    Results and Discussion are not in the look of the parts. A paper without
    any lower level can have chapters_by_topic."""
    ks = sorted(k for ks in (part_lines or part_heading_lines(flat, styles, LEVEL_PARTS)).values() for k in ks)
    looks = [heading_look(flat[k][1], styles[k]) for k in ks]
    look = max(looks, key=lambda a: sum(same_look(a, b) for b in looks), default=None)
    if not look or any(NUMBERED.match(flat[k][1]) for k in ks):
        return None
    if chapters_by_topic(flat, styles, ks[0], look):
        return look
    lower = sum(k > ks[0] and not same_look(heading_look(flat[k][1], st), look)
                and not common_part(flat[k][1]) and stands_alone(flat, styles, k)
                for k, st in enumerate(styles) if st["styled"])
    if lower >= LOWER_HEADINGS:
        return look
    part = None
    for k in range(ks[0], len(flat)):
        line, st = flat[k][1], styles[k]
        name = common_part(line.rstrip(".: "))
        if st.get("run_in"):
            lower += not name and part in RUN_IN_PARTS
        elif st["styled"] and same_look(heading_look(line, st), look):
            if name:
                part = name
            elif part in ("methods", "results", "discussion") and stands_alone(flat, styles, k):
                return None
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


SMALL_HEADING = 0.8     # x the running text's letter height: a heading is not smaller
INSIDE_QUOTE = re.compile(r"[.?!]\W|[\[\u2026]")     # a sentence ends inside, or words are left out


def font_family(style):
    """The name of a line's font without its weight ("Helvetica" of
    "Helvetica-Bold")."""
    return re.split(r"[-,.]", style["key"][0])[0] if style["key"] else ""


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
    middle may be two headings), and another heading may stand before.
    Letters smaller than the running text's (the box of another font may only
    measure smaller) are those of a heading when the font is another one than
    that of the text after it and no sentence ends inside: a quotation is
    often set smaller too."""
    (page, line), st = flat[k], styles[k]
    size, body = st["size"] or 1, st["body"]
    larger = size > 1.03 * body
    if (page == 1 and not NUMBERED.match(line) or not (st["styled"] or larger and st["key"] is None)
            or st["size"] < SMALL_HEADING * body or not line[:1].isalnum()):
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
    if not heading_size(st) and (font_family(st) == font_family(styles[end]) or INSIDE_QUOTE.search(text)):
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
