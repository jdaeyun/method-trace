"""Put the lines of a PDF together into sentences with their part
(introduction, methods, ...) and section: SectionReader.
"""
import re
from collections import Counter

if __package__:
    from .pdf_front import (
        FOOT_NOTE, INTERESTS_NOTE, KEYWORDS_LINE, SIZED_LINE, text_after_abstract, title_page_end)
    from .pdf_headings import (
        AWARD, BODY_PARTS, CAPTION, chain_candidate, close_size, FINISHED, HEADING_LENGTH, heading_look,
        in_capitals, in_heading_look, in_small_print, is_entry, is_heading, larger_letters, lettered_headings,
        LONG_HEADING,
        nested_looks,
        NOT_HEADING_END, numbered_chain, numbered_heading, numbered_with_stop, outline_heading,
        part_heading_lines, same_look, same_style, small_start, spaced_line, stands_alone, text_follows,
        top_level_look)
    from .section_names import (
        common_part, mend_spacing, METHODS_LIKE, REFERENCE_TITLES, top_level_part, unspace_heading)
    from .sentences import (
        _norm, _tidy, BREAK, common_heading, EDGE_LINES, ENDS_SENTENCE, footers, heading_part, join_break,
        normalise_hyphens, repeated_lines, repeated_test, resolve_breaks, split_sentences)
else:
    from pdf_front import (
        FOOT_NOTE, INTERESTS_NOTE, KEYWORDS_LINE, SIZED_LINE, text_after_abstract, title_page_end)
    from pdf_headings import (
        AWARD, BODY_PARTS, CAPTION, chain_candidate, close_size, FINISHED, HEADING_LENGTH, heading_look,
        in_capitals, in_heading_look, in_small_print, is_entry, is_heading, larger_letters, lettered_headings,
        LONG_HEADING,
        nested_looks,
        NOT_HEADING_END, numbered_chain, numbered_heading, numbered_with_stop, outline_heading,
        part_heading_lines, same_look, same_style, small_start, spaced_line, stands_alone, text_follows,
        top_level_look)
    from section_names import (
        common_part, mend_spacing, METHODS_LIKE, REFERENCE_TITLES, top_level_part, unspace_heading)
    from sentences import (
        _norm, _tidy, BREAK, common_heading, EDGE_LINES, ENDS_SENTENCE, footers, heading_part, join_break,
        normalise_hyphens, repeated_lines, repeated_test, resolve_breaks, split_sentences)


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

# A rule drawn with characters, on a line of its own or after a heading
# ("Methods ——————————")
DRAWN_RULE = re.compile(r"\s*([\u2014\u2500_])\1{9,}$")


def page_lines(pages, repeated=None, styles=None):
    """Split pages into lines. Drop page numbers and lines that repeat on
    many pages (running headers and footers), and rules drawn with
    characters (DRAWN_RULE). Only the first and last
    EDGE_LINES lines of each page (and more at its end, when only such lines
    follow: repeated_lines) are counted and dropped: in a short paper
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
        end = max(EDGE_LINES, footers([lines[k] for k in filled], repeated_test(repeated)))
        edges = set(filled[:EDGE_LINES] + filled[-end:])
        kept_before = False
        for k, ln in enumerate(lines):
            # pdfium can glue a footer to a line that ends with a hyphen:
            # "duration of patient<BREAK>Roland et al. Page 9"
            pos = ln.find(BREAK)
            while pos >= 0:
                if _norm(ln[pos + 1:]) in repeated:
                    ln = ln[:pos + 1]
                    break
                pos = ln.find(BREAK, pos + 1)
            # a raised number that belongs to the line before it is no page number
            raised = kept_before and styles is not None and k < len(styles[n]) and styles[n][k].get("raised_number")
            kept_before = bool(ln and (raised or not re.fullmatch(r"\d{1,4}", ln)
                                       and (k not in edges or _norm(ln) not in repeated)))
            if kept_before:
                keep.append(ln)
                if styles is not None:
                    page_styles = styles[n]
                    keep_styles.append(page_styles[k] if k < len(page_styles) else NO_STYLE)
        result.append(keep)
        result_styles.append(keep_styles)
    return (result, result_styles) if styles is not None else result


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

# "A Proofs", "B.2 Training", "Appendix C: Interview guide": an appendix after
# the reference list
APPENDIX_NUMBER = re.compile(r"^(?:(?:Appendix|APPENDIX)\s+)?(?:[A-Z]|\d{1,2})(?:\.\d{1,2})*[.:]?\s+(?=[A-Z])")
APPENDIX_HEADING = re.compile(r"^(?:A(?:\.1)?[.:]?\s+(?!(?:\S+ ){0,3}?\S+,)[A-Z][^\W\d_]{2}|"
                              r"(?:Appendix|APPENDIX|Appendices|APPENDICES)\b"
                              r"(?:(?:\s+[A-Z\d](?:\.\d+)*)?[.:](?:\s+[A-Z]|$)|(?!.*[.,;]$)))")      # no sentence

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
EARLY_ENTRIES = 10     # the same for a list before a part of the body (hypotheses with citations)
AFTER_LIST = 200       # lines between two entries, or a list and the next part (affiliations, a publisher's note)


def reference_entries(flat, after, before=None, numbered_from=1, apart=ENTRY_LINES):
    """The entries [(index, number), ...] of a reference list without a
    heading the reader knows (Wiley prints none; "Referencias"): numbered
    1, 2, 3, ... (or on from another number), of which most name a year,
    between the lines `after` and `before`. A number may be missing (a label
    lost by the reader). An empty list if there is no such list."""
    starts = [(k, int(next(filter(None, m.groups())))) for k, (_, line) in enumerate(flat)
              if k > after and (before is None or k < before) for m in [_LIST_ENTRY.match(line)] if m]
    for first, (k, number) in enumerate(starts):
        if number != numbered_from:
            continue
        chain = [(k, number)]
        for j, n in starts[first + 1:]:
            if j - chain[-1][0] > 2 * apart:
                break
            step = n - chain[-1][1]
            if step in (1, 2) and j - chain[-1][0] <= step * (apart if len(chain) >= 3 else ENTRY_LINES):
                chain.append((j, n))
        if len(chain) < LIST_ENTRIES:
            continue
        ends = [j for j, _ in chain[1:]] + [chain[-1][0] + 3]
        dated = sum(any(_YEAR.search(line) for _, line in flat[j:end])
                    for (j, _), end in zip(chain, ends))
        if dated >= YEARS_SHARE * len(chain):
            return chain
    return []


def reference_list_start(flat, after, numbered_from=1):
    """The index of the first entry of such a list, or None."""
    entries = reference_entries(flat, after, numbered_from=numbered_from)
    return entries[0][0] if entries else None


def early_references(flat):
    """The reference lists that are printed before a part of the body the
    paper has not had: {index of the first line: (index of the heading of
    that part, last number)}. Nature prints its Methods after the list; a
    paper in two languages has a list after each text."""
    out, after, seen = {}, 0, set()
    for k, (_, line) in enumerate(flat):
        part = common_part(line.strip())
        if part not in BODY_PARTS or line.strip()[:1].islower():    # "introduction", the end of a cited title
            continue
        title = max((j for j in range(after, k) if REFERENCE_TITLES.match(unspace_heading(flat[j][1]))), default=after)
        entries = reference_entries(flat, title, k, apart=AFTER_LIST) if part not in seen else []
        seen.add(part)
        if len(entries) >= (LIST_ENTRIES if title > after else EARLY_ENTRIES):
            out[title if title > after else entries[0][0]] = (k, entries[-1][1])
        after = k
    return out


SENTENCE_LINE = 25     # characters of a line that a sentence fills
SMALL_PIECE = 12       # characters of a piece of small print; less is a sign of a formula


def small_print_between(flat, styles):
    """The pieces of small print that stand inside a sentence, as {first
    line: line after the last one}. A footnote, the licence, a table's note
    or the running head of a short paper stands at the foot of a column,
    and the sentence above it goes on at the top of the next one. Known by
    the lines around it: one in the size of the running text that does not
    end a sentence, and one that starts a column with a small letter."""
    out, k = {}, 1
    while k < len(flat):
        end = k
        while end < len(flat) and in_small_print(styles[end]) and flat[end][0] == flat[k][0]:
            end += 1
        if end == k or end == len(flat):
            k = end + 1
            continue
        (page, before), (next_page, after) = flat[k - 1], flat[end]
        if (page == flat[k][0] and not in_small_print(styles[end]) and not styles[k - 1]["styled"]
                and len(before) >= SENTENCE_LINE and len(after) >= SENTENCE_LINE
                and not ENDS_SENTENCE.search(before) and after[:1].islower()
                and (next_page != page or styles[end].get("above") is None)
                and sum(len(line) for _, line in flat[k:end]) >= SMALL_PIECE):
            out[k] = end
        k = end
    return out


# A line of the authors' addresses names an institution
INSTITUTION = re.compile(
    r"\b(departments?|dept|universit\w+|institut\w+|hospitals?|school\s+of|faculty|cent(?:re|er)\s+(?:for|of)|"
    r"division\s+of|college|clinic)\b", re.I)
ADDRESS_LINES = 2      # so many of them in a piece of small print: the addresses


def address_pieces(flat, styles):
    """The pieces of small print on page 1 with the authors' addresses
    (ADDRESS_LINES lines that name an INSTITUTION), as {first line: line
    after the last one}. The name of a part ("Abstract", "Funding: ...")
    ends a piece."""
    def names_part(line):
        return (common_part(line.rstrip(".:\u2014 ")) or ABSTRACT_TITLE.match(unspace_heading(line))
                or back_matter_after_references(line))

    out, k = {}, 0
    while k < len(flat) and flat[k][0] == 1:
        end = k
        while end < len(flat) and flat[end][0] == 1 and in_small_print(styles[end]) and not names_part(flat[end][1].strip()):
            end += 1
        if sum(bool(INSTITUTION.search(line)) for _, line in flat[k:end]) >= ADDRESS_LINES:
            out[k] = end
        k = max(end, k + 1)
    return out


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


# Names of the back matter that count in the second half of the paper only:
# on page 1 they stand over the authors' addresses or the paper's dates, and
# in the body "Peer review" or "Contributors" may be a subject
LATE_NAMES = re.compile(
    r"((authors?['\u2019]?|authors['\u2019])\s+)?affiliations?|article\s+information|orcid(\s+ids?)?|twitter|contributors|"
    r"authors?['\u2019]?s?['\u2019]?\s+notes?|financial\s+support\s+and\s+sponsorship|ethics\s+committee\s+approval|"
    r"peer-review|authors?['\u2019]?\s+information|corresponding\s+authors?", re.I)
# "Notes" alone, before the endnotes or the statements; "Note:" and "Notes:"
# stand over a remark in the text or under a table
LATE_NOTES = re.compile(r"notes", re.I)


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


# An entry of a list of abbreviations ("DED Dry eye disease"), or a line of
# a list written on ("DED: dry eye disease; QoL: ...")
SHORT_FORM = re.compile(r"^\S*[A-Z]\S*[A-Z0-9]\S*\s")
SHORT_FORM_LIST = re.compile(r"\b[A-Z][\w-]*[A-Z0-9]\s*[:=,]\s.*[;,]")

# what a page of a reference list has: numbered entries, links, years in brackets
_REFERENCE_PAGE = re.compile(r"^\[?\d{1,3}[.\])]\s*[A-Z]|\bdoi\b|PubMed|\bet al\b|[;(]\s*(19|20)\d\d|(19|20)\d\d\s*[;)]")


def legend_pages(flat, floats):
    """{page: (label, page of the figure)} of the pages with a figure, or
    after one, and no entry of a reference list: after the list, their text
    is the legend of the figure. One or two lines may look like entries, but
    not be numbered ones when the list goes on after the figure."""
    figures = {f["page"]: f["label"] for f in floats if f["kind"] == "figure" and f["label"]}
    listed = Counter(page for page, line in flat if _REFERENCE_PAGE.search(line))
    numbered = {page for page, line in flat if _LIST_ENTRY.match(line)}
    out, last, goes_on = {}, None, False
    for page in sorted({page for page, _ in flat} | set(figures)):
        if page in figures:
            last, goes_on = page, False
        if listed[page] > 2:
            goes_on = page in numbered
        elif last is not None and not (goes_on and page in numbered):
            out[page] = (figures[last], last)
    return out


# A part name after a number that does not fit the count ("7. Discussion"),
# or after a Roman number ("IV. Discussion")
COUNTED = re.compile(r"^(?:\d{1,2}|[IVX]{1,5})(?:\s*[.|)]\s*|\s+)(?P<title>[A-Z].*)$")

# Lines that are set like headings but never are: an address ("Jian Zhu
# https://orcid.org/..."), the dates of the paper ("Received 12 December
# 2022") and, by its section, an entry of a list of abbreviations
ADDRESS = re.compile(r"\borcid\.org|https?:|\bwww\.|[\w.-]+@ ?[\w-]+\.[a-z]|^\W*e-?mail\b", re.I)
DATE_LINE = re.compile(r"(?:received|accepted|revised|published|submitted|first published|available online|epub)\b"
                       r"(?=.*\d).*\b(?:(?:19|20)\d\d|(?:jan|feb|mar|apr|may|june?|july?|aug|sep|oct|nov|dec)[a-z]*)\b", re.I)
SHORT_FORMS_TITLE = re.compile(r"\b(?:abbreviations?|acronyms?|nomenclature|glossary)\b", re.I)

# Lines that journals print on their pages: over the title ("Contents lists
# available at ...", "Check for updates", "Research Article"), the journal's
# name, year and pages ("Example J Med. 2024;12(3):45-52"), and "Figure 2
# continued on next page"
JOURNAL_LINE = re.compile(
    r"^\W*(?:contents lists? available\b|access this article online|check for updates\W*$|more online\W*$|"
    r"(?:[ep]-?)?ISSN\b|(?:hindawi|plos one)\W*$|(?:figure|table)\s.*\bcontinued on next page\W*$)"
    r"|\b(?:19|20)\d\d\)?[\s;,.]+\d{1,4}\s*(?:\(\d+\))?\s*:\s*[a-z]?\d", re.I)
ARTICLE_TYPE = re.compile(
    r"^\W*(?:type:?\s+)?(?:(?:original|research|review|full|brief|short|regular|clinical|systematic|scientific)\s+)*"
    r"(?:article|paper|report|research|review|communication)\W*$", re.I)

# The roles in a statement of contributions ("Data curation: A. Example."):
# the names of the CRediT list, and those of other journals
ROLE = re.compile(
    r"^(?:conceptuali[sz]ation|data curation|formal analysis|funding acquisition|investigations?|methodology|"
    r"project administration|resources|software|supervision|validation|visuali[sz]ation|writing\b[^:]*|"
    r"(?:study )?concept(?:ion)? (?:and|or|&) design|(?:data )?acquisition\b[^:]*|"
    r"(?:data |statistical )?analysis\b[^:]*|drafting\b[^:]*|critical (?:revision|review)\b[^:]*|"
    r"obtain(?:ed|ing) funding|administrative\b[^:]*)\s*(?::.*)?$", re.I)
CONTRIBUTIONS = re.compile(r"\bcontribut|\bCRediT\b", re.I)

# A formula on a line of its own: a sign of one, or its number at the end
# ("E = m + c (3)"), and hardly a word. "Adults (n = 40)" is a name.
SIGN_LAST = re.compile(r"\s[+\u00d7\u2212<>\u2264\u2265]$")
FORMULA_SIGN = re.compile(r"[=\u2190\u2208\u2211\u222b\u223c\u2248\u2264\u2265]")
FORMULA_NUMBER = re.compile(r"\(\d{1,3}\)$")
GROUP_SIZE = re.compile(r"\(\s*n\s*=\s*[\d,. ]+\)", re.I)
LONG_WORD = re.compile(r"[^\W\d_]{4,}")

# The end of a row of a table ("Satisfied 12 40.5", "Stage 2 1.4 (1.1-1.8)"),
# and a sentence that ends inside a line and another one that starts there
_FIGURE = r"[-\u2212+]?\d+(?:[.,]\d+)*%?"
ROW_END = re.compile(rf"[\s(]{_FIGURE}\)?\s+\(?{_FIGURE}(?:\s*[-\u2013,;]\s*{_FIGURE})?\)?$")
TWO_SENTENCES = re.compile(r"[a-z)]{2}\. [A-Z][a-z]+ [a-z]+ ")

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


def is_role(line, part, section):
    """Whether a line names a role inside the statement of contributions:
    the statement goes on in it."""
    return part == "back_matter" and bool(CONTRIBUTIONS.search(section) and ROLE.match(line))


def is_formula(line):
    """Whether a line is a formula."""
    line = GROUP_SIZE.sub("", line).strip()
    words = len(LONG_WORD.findall(line))
    if SIGN_LAST.search(line) or re.search(r"[()+]", line) and not re.search(r"[^\W\d_]{3}", line):
        return True         # "P(t) +", "C P(t)"
    return words <= 2 and bool(FORMULA_SIGN.search(line)) or words <= 1 and bool(FORMULA_NUMBER.search(line))


def cut_from_text(line):
    """Whether a line is part of a sentence or a table by its own words: it
    ends inside brackets or after a comma, holds the end of a sentence, or
    ends as the row of a table."""
    return (line.count("(") > line.count(")") or line[-1:] in ",;/-\u00b7"
            or bool(TWO_SENTENCES.search(line) or ROW_END.search(line)))


def no_heading(line, title, part, section, on_title_page, plain=False, page=None):
    """Whether a line that is set like a heading is none by what it says or
    where it stands. plain: it is in the running text's look."""
    known = common_part(title.rstrip(".:\u2014 "))
    if ADDRESS.search(line) or DATE_LINE.match(line) or JOURNAL_LINE.search(line):
        return True
    if page == 1 and ARTICLE_TYPE.match(line) or is_formula(line) or cut_from_text(line):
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
    return SectionReader(flat, flat_styles, vocab, legends, styled, looks, n_pages, outline, heading_numbers).read()


class SectionReader:
    """Reads the lines of a paper one by one (line_rows). Lines are
    collected in buffer until a heading, or a change of part, turns them
    into sentences (flush)."""

    def __init__(self, flat, flat_styles, vocab, legends, styled, looks, n_pages, outline, heading_numbers):
        self.flat, self.styles, self.vocab, self.legends = flat, flat_styles, vocab, legends
        self.styled, self.looks, self.n_pages, self.outline = styled, looks, n_pages, outline
        # what is known of the paper as a whole
        self.part_lines = part_heading_lines(flat, flat_styles) if styled else {}
        self.nested = nested_looks(flat, flat_styles)
        self.run_in_keys = [st["key"] for st in flat_styles if st.get("run_in") and st["styled"]]
        self.top_look = top_level_look(flat, flat_styles, self.part_lines)
        self.last_body, self.last_refs = last_headings(flat)
        self.early_refs = early_references(flat)
        self.small_pieces = small_print_between(flat, flat_styles)
        self.addresses = address_pieces(flat, flat_styles)
        self.in_address = None      # the line where the authors' addresses end, while they are read
        self.held = None            # the sentence that such a piece interrupts, with its part and section
        self.early_end = None       # the heading that ends such a list, and what goes on after it
        self.unheaded_refs = reference_list_start(flat, self.last_body)
        for _, number in self.early_refs.values():
            if self.unheaded_refs is None:      # the list after the Methods goes on counting
                self.unheaded_refs = reference_list_start(flat, self.last_body, number + 1)
        if self.unheaded_refs is not None and (
                self.unheaded_refs < self.last_refs           # the heading of the list comes later
                or (flat[self.unheaded_refs][0] == 1 and n_pages > 1)):   # so does the text
            self.unheaded_refs = None
        self.chain = heading_chain(flat, flat_styles, styled, n_pages) if heading_numbers else None
        self.lettered = lettered_headings(flat, flat_styles)
        self.title_page = title_page_end(flat)
        # where the reading is
        self.out = []
        self.part, self.section = "unknown", ""
        self.part_from = 0          # the line where the current part started
        self.buffer, self.marks = "", []    # marks: (offset in buffer, page) where each line starts
        self.buffer_marker = False  # a line in the buffer starts with a list marker
        self.block = None           # page 1 before any part: (letter size, running-text size) of the buffer
        self.in_references = self.after_references = False
        self.refs_page = None       # the page where the reference list started
        self.refs_look = None       # how its heading is set
        self.appendix = False       # inside the appendices after that list
        self.legend_page = 0        # the page of the figure whose legend was read last, after that list
        self.top = None             # number of the last numbered top-level section
        self.list_top = None        # number of the last item of a numbered list of subsections
        self.opener = None          # how the heading of the introduction is set
        self.short_forms = False    # inside a list of abbreviations on page 1
        self.abstract_sizes = []    # the lines of the abstract: (letter size, not in the running text's style)
        # what goes on after an interruption
        self.resume = None          # the part a back-matter heading inside the body interrupted,
        self.resume_page = None     # the page of that heading,
        self.resume_section = ""    # the section it interrupted,
        self.beside = False         # and whether it is the label over a column beside the text
        self.over = None            # the part and section that "Abstract" interrupted on page 1
        # a statement in small print beside or below the running text (PLOS,
        # page 2): its letter size, and the part and section it interrupted
        self.aside = None

    def read(self):
        for i in range(len(self.flat)):
            self.read_line(i)
        self.flush()
        if self.held:       # the piece ends the paper: the sentence above it does not go on
            self.go_back()
            self.flush()
        return self.out

    def go_back(self):
        """Go on with the sentence that a piece of small print interrupted."""
        _, self.part, self.section, self.buffer, self.marks, self.buffer_marker = self.held
        self.held = self.aside = None

    def read_line(self, i):
        page, line = self.flat[i]
        if self.held and i == self.held[0]:
            self.flush()
            self.go_back()
            if self.in_address and not line[:1].islower():
                self.flush()        # a title or a label: the sentence does not go on here
            self.in_address = None
        elif i == self.in_address:      # more small print follows them, such as a statement
            self.flush()
            self.part, self.section, self.in_address = *self.held[1:3], None
        if i in self.addresses and not self.held and self.part in BODY_PARTS | {"unknown"}:
            # no text of the part around them; a sentence that they interrupt goes on after them
            if self.part == "unknown" and i not in self.small_pieces:
                self.flush()
            end = max(self.addresses[i], self.small_pieces.get(i, 0))
            self.held = (end, self.part, self.section, self.buffer, self.marks, self.buffer_marker)
            self.buffer, self.marks, self.part, self.section, self.in_address = "", [], "unknown", "", self.addresses[i]
        elif i in self.small_pieces and self.buffer and not (page == 1 and self.part == "unknown"):
            self.held = (self.small_pieces[i], self.part, self.section, self.buffer, self.marks, self.buffer_marker)
            self.buffer, self.marks = "", []
        alone = False       # a line set like a heading that is none: a row of its own
        if self.early_end and i == self.early_end[0]:
            self.flush()
            self.in_references = False
            _, self.part, self.section = self.early_end
            self.early_end = self.refs_page = None
        if i in self.early_refs:
            self.early_end = (self.early_refs[i][0], self.part, self.section)
            self.start_references(page, line)
            if REFERENCE_TITLES.match(unspace_heading(line)):
                self.buffer, self.marks = "", []
                self.add_heading(page)
            return
        if self.in_references:
            if self.leaves_references(i):
                return
        elif self.after_references and self.part == "back_matter" and REFERENCE_ENTRY.match(line):
            # the reference list goes on after the statements (a list in
            # two columns beside them)
            self.after_references = False
            return self.start_references(page, line)
        elif i == self.unheaded_refs:
            # a reference list without a heading we know
            self.resume = None
            return self.start_references(page, line)
        elif not self.held or self.statement_in_small_print(i):
            done, alone = self.read_heading(i)
            if done:
                return
        line = self.change_part(i, line)
        self.add_line(i, line)
        if alone:
            self.flush()

    # rows

    def flush(self):
        """Make sentences of the lines in the buffer."""
        text = normalise_hyphens(self.buffer.replace(BREAK, "-"))
        for offset, s in split_sentences(text):
            page = [pg for off, pg in self.marks if off <= offset][-1]
            self.out.append({"page": page, "part": self.part, "section": self.section,
                             "sentence": s, "is_heading": False})
            if self.in_address and self.part == "unknown":
                self.out[-1]["address"] = True      # not the introduction (mark_unheaded_introduction)
            if page == 1 and self.part == "unknown" and self.block:
                self.out[-1]["size"], self.out[-1]["body"] = self.block
        self.buffer, self.marks = "", []

    def add_heading(self, page, text=None):
        """A row for a heading (text: when it is not the name of the section).
        The label "Open access" on page 1 is none, though a note may start
        under it."""
        self.out.append({"page": page, "part": self.part, "section": self.section,
                         "sentence": self.section if text is None else text,
                         "is_heading": not (page == 1 and OPEN_ACCESS.match(self.section.strip()))})

    def sentence_ended(self):
        """No sentence of the lines above goes on in this line."""
        last = self.buffer[-1:]     # after a letter none ends: no need to search a long text
        return not last or not last.isalpha() and bool(ENDS_SENTENCE.search(self.buffer))

    def text_finished(self):
        return FINISHED.search(self.buffer.rstrip() or ".")

    def add_line(self, i, line):
        """Put a line of running text into the buffer."""
        page, st = self.flat[i][0], self.styles[i]
        if self.buffer and list_break(self.flat, self.styles, i, self.buffer_marker):
            # A list item without a full stop ends here: the next item,
            # or the running text after the list
            self.flush()
        if page == 1 and self.part == "unknown" and len(line) >= SIZED_LINE and st.get("size"):
            # title, authors, affiliations and abstract are set in
            # different sizes: a new size starts a new sentence
            if self.block and not close_size(self.block[0], st["size"]):
                self.flush()
                self.block = None
            self.block = self.block or (st["size"], st["body"])
        if not self.buffer:
            self.buffer_marker = False
        if LIST_MARKER.match(line):
            self.buffer_marker = True
        if self.buffer.endswith(BREAK) or (self.buffer.endswith("-") and line[:1].islower()):
            # A word broken at the end of a line
            joined = join_break(self.buffer[:-1], line, self.vocab)
            self.marks.append((len(joined) - len(line), page))
            self.buffer = joined
        else:
            if self.buffer and st.get("beside") != 0:
                self.buffer += " "
            self.marks.append((len(self.buffer), page))
            self.buffer += line

    # the reference list

    def start_references(self, page, line):
        self.flush()
        self.in_references, self.part, self.section = True, "references", "References"
        self.buffer, self.marks = line, [(0, page)]

    def statement_in_small_print(self, i):
        """Whether line i of a piece of small print inside a sentence is the
        heading of a statement ("Funding"). Not after the name of a part of
        the body, or after more such names under it: "Limitations" /
        "Conflicts of interest" / "Funding" are the words of a chart or a
        checklist."""
        def named(k):
            return common_part(self.flat[k][1].rstrip(".:\u2014 "))
        if named(i) != "back_matter":
            return False
        while i > 0 and named(i) == "back_matter":
            i -= 1
        return named(i) not in BODY_PARTS

    def leaves_references(self, i):
        """A line after the heading of the references: whether it starts
        another part and is dealt with. Else it is an entry, or the text of a
        table or figure printed after the list."""
        page, line = self.flat[i]
        sideways = self.styles[i].get("sideways")
        statement = None if sideways else back_matter_after_references(line)
        if statement:
            # a statement after the reference list ("Competing
            # interests: ...", "Acknowledgments Funding: ..."): the
            # back matter goes on
            self.flush()
            self.in_references, self.part, self.after_references = False, "back_matter", True
            self.section = normalise_hyphens(statement)
            if statement == line.strip():
                self.add_heading(page)
            else:
                self.buffer, self.marks = line, [(0, page)]
            return True
        if self.starts_appendix(i):
            # the appendices: back matter, whatever their own headings are called
            self.flush()
            self.in_references, self.part, self.section = False, "back_matter", normalise_hyphens(line)
            self.appendix, self.part_from, self.early_end = True, i, None
            self.add_heading(page)
            return True
        if LATE_METHODS.match(line.strip()) and not sideways:
            self.flush()
            self.in_references, self.part, self.section = False, "methods", normalise_hyphens(line)
            self.part_from = i
            self.add_heading(page)
            return True
        if self.refs_page is None:
            self.refs_page = page
        label, shown_on = self.legends.get(page, ("", 0))
        if shown_on > self.refs_page and (self.part != "tables_figures" or self.legend_page < shown_on):
            # the legend under a figure printed after the reference list
            self.flush()
            self.part, self.section, self.legend_page = "tables_figures", label, shown_on
        elif CAPTION.match(line):
            # Tables and figures printed after the reference list
            self.flush()
            self.part, self.section = "tables_figures", CAPTION.match(line).group(0)
        return False

    def starts_appendix(self, i):
        """Whether line i, after the reference list, is the heading of an
        appendix: it has a letter for a number, or is called so, and is set
        like the heading of the list or another heading of the paper."""
        line, st = self.flat[i][1], self.styles[i]
        title = APPENDIX_NUMBER.sub("", line)
        if (not APPENDIX_HEADING.match(line) and common_part(title) != "back_matter"
                or len(line) > LONG_HEADING or is_entry(line)):
            return False
        look = heading_look(title, st)
        return (in_heading_look(line, st, self.looks) or not any(st.get(n) for n in ("run_in", "rest", "sideways"))
                and same_look(look, self.refs_look))

    # headings

    def read_heading(self, i):
        """(done, alone): done when the line is a heading and dealt with;
        alone when it is set like one but is none (a row of its own)."""
        page, line = self.flat[i]
        st = self.styles[i]
        numbered, list_heading = numbered_line(run_in_title(line, st), i, self.chain,
                                               self.top, self.list_top, self.part)
        next_line = self.flat[i + 1][1] if i + 1 < len(self.flat) else None
        if not st.get("run_in") and not larger_letters(st) and self.before_formula(line, next_line):
            return False, False
        heading, is_refs = starts_section(line, next_line, page, st, numbered,
                                          self.buffer, self.styled, self.n_pages, self.outline,
                                          goes_on=(i + 1 < len(self.flat) and
                                                   self.styles[i + 1].get("beside") is not None),
                                          refs_ok=page > 1 and i > self.last_body and (
                                              i >= self.last_refs or self.part in ENDED_PARTS))
        heading = heading or i in self.lettered or page > 1 and (
            self.in_look_of_headings(i) or self.refs_page is None and (
                self.run_in_fills_line(i) or self.long_run_in(i, next_line)
                or self.sentence_ended() and (stands_alone(self.flat, self.styles, i)
                                              or numbered_with_stop(self.flat, self.styles, i))))
        if st.get("first"):
            heading = True      # after the keywords, also when they were not known as such
            if self.opener is None and not numbered:
                self.flush()
                self.part = "keywords"
        if not heading and self.refs_page is None:
            if (page > 1 and self.part not in ("unknown", "references")
                    and spaced_line(self.flat, self.styles, i, self.sentence_ended())):
                heading = True
            elif self.part != "unknown" and heads_bullets(self.flat, self.styles, i):
                # the title of a box: the box is running text of the part
                # that it stands in, so the section changes and not the part
                self.flush()
                self.section = normalise_hyphens(line)
                self.add_heading(page)
                return True, False
            elif page > 1:
                heading = self.question_heading(i, next_line)
        if self.short_forms and st.get("styled") is False and SHORT_FORM.match(line):
            heading = False     # "CFD Computational fluid dynamics"
        if not heading:
            return False, False
        if is_role(line, self.part, self.section):
            return False, not st.get("run_in")
        if not is_refs and no_heading(line, numbered[1] if numbered else line, self.part, self.section,
                                      i < self.title_page and not numbered, st["styled"] is not True, page):
            self.flush()
            return False, True
        if st.get("run_in") and not is_refs:
            self.start_subsection(i)
        else:
            self.start_section(i, numbered, list_heading, is_refs)
        return True, False

    def before_formula(self, line, next_line):
        """Whether the line has the words before a formula ("We can write"):
        no heading, unless it has a number or a name that headings have
        (or letters larger than the running text: see read_heading)."""
        return (bool(next_line) and is_formula(next_line) and not LONG_WORD.search(next_line) and not chain_candidate(line)
                and not common_part(line.rstrip(".:\u2014 ")) and not REFERENCE_TITLES.match(unspace_heading(line)))

    def in_look_of_headings(self, i):
        """A line in the look of the paper's headings."""
        line, st = self.flat[i][1], self.styles[i]
        return ((st.get("wrapped") or in_heading_look(line, st, self.looks))
                and line[:1].isalnum() and not small_start(line)
                and sum(ch.isalpha() for ch in line) > 2 and not CAPTION.match(line)
                and not REFERENCE_TITLES.match(unspace_heading(line))
                and not (FINISHED.search(line) and len(line) > HEADING_LENGTH))

    def run_in_fills_line(self, i):
        """A run-in heading that fills its line."""
        line, st = self.flat[i][1], self.styles[i]
        return (line.endswith(".") and self.sentence_ended() and len(line) <= 120 and line[:1].isupper()
                and st["styled"] and not st.get("rest")
                and sum(same_style(st["key"], k) for k in self.run_in_keys) >= 2
                and not (i and same_style(st["key"], self.styles[i - 1]["key"]))
                and len(line.split()) > 1 and not CAPTION.match(line)
                and text_follows(self.flat, self.styles, i))

    def long_run_in(self, i, next_line):
        """A run-in heading too long for is_heading, set as two others."""
        line, st = self.flat[i][1], self.styles[i]
        return (self.part in BODY_PARTS | {"other"} and st.get("run_in") and st["styled"]
                and self.sentence_ended() and line[:1].isupper()
                and not CAPTION.match(line) and not AWARD.search(line)
                and (run_in_next(next_line) or "")[:1].isupper()
                and sum(same_style(st["key"], k) for k in self.run_in_keys) >= 3)

    def question_heading(self, i, next_line):
        """A question on a line of its own, set apart from the text."""
        line, st = self.flat[i][1], self.styles[i]
        return (line.endswith("?") and line[:1].isupper()
                and st["styled"] and not st.get("run_in") and not st.get("rest") and not st.get("sideways")
                and not CAPTION.match(line) and len(line) <= LONG_HEADING
                and self.sentence_ended() and next_line and next_line[:1].isupper()
                and self.styles[i + 1].get("styled") is False
                and not (i and same_style(st["key"], self.styles[i - 1]["key"])))

    def may_be_note(self, i, part):
        """A back-matter heading at line i inside part may be a note there,
        not the end of the paper."""
        return part in INTERRUPTED_PARTS and (i - self.part_from <= NOTE_LINES
                                              or later_body_heading(self.flat, i, part))

    def late_name(self, title, page):
        """Whether a heading names the back matter by its place too (LATE_NAMES)."""
        return page > max(1, self.n_pages / 2) and bool(
            LATE_NAMES.fullmatch(title.rstrip(".:\u2014 ")) or LATE_NOTES.fullmatch(title.strip()))

    def start_subsection(self, i):
        """A run-in heading ("Data sources. We searched ...") names a
        subsection; it starts no part (a structured abstract's "Methods:"
        stays in the abstract), but for a back-matter statement."""
        page, line = self.flat[i]
        self.flush()
        named = "back_matter" if self.late_name(line, page) else common_part(line.rstrip(".:\u2014 "))
        if (self.resume and self.part == "back_matter" and not (self.beside and page == self.resume_page)
                and not named):
            # the paper's own subsection after a note ("Ethics
            # approval" box, then "Data extraction. We ..."):
            # back to the part before the note
            self.part, self.resume = self.resume, None
        section_before, before = self.section, self.part
        self.section = normalise_hyphens(line)
        if named == "back_matter" and page > self.n_pages / 2 and before in BODY_PARTS | {"unknown", "other"}:
            # a back-matter statement in the second half of the
            # paper ("Funding This study ...", Springer): the back
            # matter starts, unless it is a note inside the body
            # (as for a heading on its own line)
            self.part = "back_matter"
            if self.may_be_note(i, before):
                self.resume, self.resume_page, self.resume_section = before, page, section_before
            self.part_from = i
        elif (named == "back_matter" and in_small_print(self.styles[i])
                and (self.aside or before in BODY_PARTS | {"unknown", "other", "abstract"})):
            # earlier in the paper only in small print; the
            # running text goes on where the letter size changes
            self.aside = self.aside or (self.styles[i]["size"], before, section_before)
            self.part = "back_matter"
        self.add_heading(page)
        self.out[-1]["run_in"] = True

    def start_section(self, i, numbered, list_heading, is_refs):
        """A heading on a line of its own."""
        page, line = self.flat[i]
        self.flush()
        if self.aside:
            (_, self.part, self.section), self.aside = self.aside, None
        section_before = self.section
        self.section = normalise_hyphens(line)
        if is_refs:
            # the body is over: no part to go back to after a note
            self.in_references, self.part, self.resume = True, "references", None
            self.refs_look, self.appendix = heading_look(line, self.styles[i]), False
        elif list_heading:
            self.list_top = numbered[0][0]
        else:
            self.list_top = None
            new_top = numbered and len(numbered[0]) == 1 and numbered[0][0] != self.top
            if numbered and len(numbered[0]) == 1:
                self.top = numbered[0][0]
            title = numbered[1] if numbered else line
            if not numbered:
                m = COUNTED.match(line)
                if m and common_part(m.group("title")):
                    title = m.group("title")
            self.start_part(i, title, numbered, new_top, section_before)
        self.add_heading(page)

    def start_part(self, i, title, numbered, new_top, section_before):
        """The part after a heading, and what goes on after it."""
        page, before = self.flat[i][0], self.part
        named = "back_matter" if self.late_name(title, page) else common_part(title)
        label = page == 1 and bool(OPEN_ACCESS.match(title))
        abstract_on = before == "abstract" and common_part(section_before.rstrip(".: ")) != "keywords"
        if not (label and (before == "unknown" or abstract_on)):
            self.part = self.part_by_title(i, title, numbered, new_top)
        if self.part == "abstract" and before in BODY_PARTS:
            # without an introduction before it, the part came
            # from a line of the title page ("METHODS ARTICLE")
            self.over = ((before, section_before)
                         if any(r["part"] == "introduction" for r in self.out)
                         else ("unknown", ""))
        elif self.part not in ("abstract", "keywords"):
            self.over = None
        if label and before in BODY_PARTS | {"other"}:
            # the column beside the text of page 1 (editors,
            # citation, licence): the part goes on after it
            self.resume, self.resume_page, self.resume_section, self.beside = before, page, section_before, True
        elif named == "back_matter" and self.may_be_note(i, before):
            # "Ethics approval" or "Abbreviations" inside the
            # Methods: a box or note, not the end of the paper
            self.resume, self.resume_page, self.resume_section = before, page, section_before
        elif (self.resume and self.part == "back_matter" and not named
                and not (self.beside and page == self.resume_page)):
            # The next subheading of the paper's own goes back
            # to the part before the note ("Study design")
            self.part, self.resume = self.resume, None
        elif self.part != "back_matter":
            self.resume, self.beside = None, False
        self.short_forms = (page == 1 and self.part == "back_matter"
                            and before in ("unknown", "abstract", "keywords")
                            and title.lower().startswith("abbreviations"))
        if self.part != before:
            self.part_from = i

    def part_by_title(self, i, title, numbered, new_top):
        """The part that a heading starts, by its words, its number and its look."""
        page, line = self.flat[i]
        if self.late_name(title, page):
            return "back_matter"
        if self.appendix:
            return self.part
        part = part_after_heading(title, self.part, numbered, new_top, i, page, self.part_lines)
        look = heading_look(line, self.styles[i])
        if common_part(title) == "introduction":
            self.opener = look
        elif (not self.nested and not numbered and part == self.part
              and same_look(look, self.opener)
              and part == "introduction"):
            part = top_level_part(title, part)
        elif (self.top_look and not numbered and page > 1 and not common_part(title)
              and len(title) > 5        # "EMSA": capitals of its own
              and part in BODY_PARTS | {"unknown", "other"} and same_look(look, self.top_look)):
            part = top_level_part(title, self.part)
        return part

    # changes of part without a heading

    def change_part(self, i, line):
        """Let a line of running text that is set in another way, or on a
        later page, end a note or start another part. Returns the line,
        without the word "Keywords" where it starts them."""
        page, st = self.flat[i][0], self.styles[i]
        if (self.aside and len(line) >= SIZED_LINE and st.get("size")
                and not close_size(self.aside[0], st["size"])):
            self.flush()
            (_, self.part, self.section), self.aside = self.aside, None
        if page <= 2 and not self.aside and not self.in_references and self.is_foot_note(i, line):
            # a note at the foot of the first pages, in small print
            self.flush()
            self.aside = (st["size"], self.part, self.section)
            self.part, self.section = "back_matter", ("Conflict of interest" if INTERESTS_NOTE.match(line) else "")
        if (page > self.n_pages / 2 and self.part in ENDED_PARTS and self.part != "back_matter"
                and i > self.last_body and in_small_print(st) and self.text_finished()
                and back_matter_after_references(line)
                and not line.lower().startswith("abbreviations")):      # may be the note at the foot of a page
            # "Acknowledgements: We thank ..." in small print, all in one font
            self.flush()
            self.part, self.part_from = "back_matter", i
            self.section = normalise_hyphens(back_matter_after_references(line))
        if self.part == "keywords" and st.get("after_note"):
            self.flush()
        self.end_abstract(i, line)
        keywords = (KEYWORDS_LINE.match(line) if page <= 2 and self.part == "back_matter"
                    and self.text_finished() else None)
        if keywords:
            # after a note on the title page ("Funding: ...")
            self.flush()
            self.part, self.section, line = "keywords", keywords.group(1), keywords.group(2)
            self.add_heading(page)
        if self.over and self.part in ("abstract", "keywords") and page > 1:
            # the text that the abstract interrupted on page 1 goes on
            self.flush()
            (self.part, self.section), self.over = self.over, None
        if (self.short_forms and self.part == "back_matter" and len(line) >= SIZED_LINE
                and not SHORT_FORM.match(line) and st.get("styled") is False
                and not SHORT_FORM_LIST.search(line)):
            # the running text after a list of abbreviations on page 1
            self.flush()
            self.part, self.section, self.resume = "unknown", "", None
        if self.part != "back_matter":
            self.short_forms = False
        if self.resume and self.part == "back_matter" and page > self.resume_page:
            # A box of abbreviations or a note set beside the running
            # text ends with its page; the sentence running on from it
            # is the part's own (a finished sentence stays in the box)
            if self.beside or FINISHED.search(self.buffer.rstrip()):
                self.flush()
            self.part, self.resume, self.beside = self.resume, None, False
            self.section = self.resume_section    # and the section it interrupted
        return line

    def is_foot_note(self, i, line):
        """A note in small print that starts here, in or before the body."""
        return (in_small_print(self.styles[i])
                and (self.part in BODY_PARTS
                     or (self.part in ("unknown", "other") and i
                         and (not in_small_print(self.styles[i - 1]) or INTERESTS_NOTE.match(line))))
                and (FOOT_NOTE.match(line) or INTERESTS_NOTE.match(line)))

    def end_abstract(self, i, line):
        """The running text starts, without a heading, where its letters are
        not those of the abstract."""
        page, st = self.flat[i][0], self.styles[i]
        if self.part != "abstract":
            self.abstract_sizes = []
        if self.part != "abstract" or page > 2 or len(line) < SIZED_LINE or not st.get("size"):
            return
        size, own = st["size"], st.get("body")
        if (len(self.abstract_sizes) >= 3 and close_size(size, own) and not st["styled"]
                and line[:1].isupper() and self.text_finished()
                and (st["styled"] is False
                     and not any(close_size(z, own) for z, _ in self.abstract_sizes)
                     or text_after_abstract(self.flat, self.styles, i, [x for _, x in self.abstract_sizes]))):
            self.flush()
            self.part, self.section, self.abstract_sizes = "unknown", "", []
        else:
            self.abstract_sizes.append((size, st["styled"]))


# A list marker at the start of a line: "2. A well described", "• Two"
LIST_MARKER = re.compile(r"^(\d{1,2}[.)]|[\u2022\u25aa\u25cf\u25e6\u25b8\u25a0\u2013])\s+\S")


def list_break(flat, styles, i, in_item):
    """Does line i start a new sentence after a list item without a full
    stop? Only with layout (pdf_lines line_room: the first word of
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


NO_STYLE = {"key": None, "styled": None}
PLAIN_HEADING_WORDS = 6  # a guessed heading this long in the running-text style is text
