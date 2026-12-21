"""Citations by number (Vancouver style), and author-year citations in
XML through their <xref rid>.

In papers with numbered references, the text cites a work only by its
number ("thematic synthesis [37]", "thematic synthesis,30"). The name of
the work is only in the reference list. This module:
1. rebuilds the numbered reference list from the sentences in the
   "references" part (entries must be numbered 1, 2, 3, ... in order);
2. finds the numbers whose entry matches a citation item's
   `reference_pattern` in the profile;
3. adds a row for each sentence outside the reference list that cites one
   of those numbers.
Papers with author-year references have no numbered list. Their
citations are found by the item's `pattern`; in XML, also through the
citation's <xref rid>: if the <ref id> it points to matches
`reference_pattern`, a row is added (rule `xml_reference:ID`, v0.39).
In an author-year PDF only `pattern` is used.
"""
import re

if __package__:
    from .matcher import clauses, excluded, hit_row, in_scope, match_fields, near_ok, rx
    from .profile_options import scope_rule
else:
    from matcher import clauses, excluded, hit_row, in_scope, match_fields, near_ok, rx
    from profile_options import scope_rule

# Numbers in square brackets: "[37]", "[12, 37]", "[30-38]", "[[39], p326]"
BRACKETS = re.compile(r"\[\s*(\d{1,3}(?:\s*[,;–-]\s*\d{1,3})*)\s*\]")
# Superscript numbers glued to the text before them: "synthesis,30 an",
# "forma.28", "clinicians.8–10"
# (after a word of two or more letters, or after punctuation; not "p75",
# a page number, not decimals such as "0.82" or "2.0", not "2008;8:45",
# not "Fig.1"). Tool names with a version ("NVivo12") are masked first,
# see cited_numbers.
# (v0.38: not after "Table", "Stage", "Phase", "Step", "Fig", "p.", "pp.",
# "v.", "ICD", "DSM", "SF": "Stage2", "ICD10", "SF36" are not citations)
GLUED = re.compile(r"(?:(?<=[A-Za-z]{2})|(?<=[)\]’'\".,;:]))(?<!\d[.,;:])(?<!Fig\.)(?<!Figs\.)"
                   r"(?<!Fig)(?<!Figs)(?<!Table)(?<!Stage)(?<!Phase)(?<!Step)"
                   r"(?<!FIG)(?<!FIGS)(?<!TABLE)(?<!STAGE)(?<!PHASE)(?<!STEP)"
                   r"(?<!fig)(?<!figs)(?<!table)(?<!stage)(?<!phase)(?<!step)"
                   r"(?<!\bp\.)(?<!\bpp\.)(?<!\bv\.)(?<!ICD)(?<!DSM)(?<!SF)"
                   r"(\d{1,3}(?:[,–-]\d{1,3})*)(?=[\s.,;:)]|$)")
# Numbers after "ref." / "refs." ("based on refs. 12–14", "(ref. 23,
# p.195)"); not a grant number ("ref. 10/145/01") or a decimal (0.1.0)
WORDS = re.compile(r"\b[Rr]efs?\.\s*(\d{1,3}(?:\s*[,;–-]\s*\d{1,3})*)(?![/.]?\d)(?!/)(?!\s*[,;–-]\s*\d)")
MIN_ENTRIES = 5   # fewer numbered entries than this: not a numbered list
# Superscript digits (pdf_reading.superscripts) are read as the digits
# they stand for, so "synthesis\u00b3\u2070" is cited like "synthesis30"
# (one character for one: offsets stay)
PLAIN_DIGITS = str.maketrans("\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079", "0123456789")


# What an entry starts with after its label: a capital letter (an author's
# name or a title), a number ("111th Congress"), a bracket or quote, or a
# name particle ("van Manen", "dos Santos")
ENTRY_START = (r"(?=[A-Z0-9\u00C0-\u00DE\[(\"“'‘]|"
               r"(?:van|von|de|da|di|du|del|der|den|des|dos|das|do|le|la|ten|ter|op|al|el|af|zu|bin|ibn)\b)")


def _marker(n):
    """The label of entry n: "37. Doe", "37 Doe" or "[37] Doe", at the start
    of the text or after a space, and followed by the start of an entry, so
    a number inside a title ("Stages 2 and 3 of coding") is not a label."""
    return re.compile(r"(?:^|(?<=\s))(?:\[" + str(n) + r"\]|" + str(n) + r"\.(?!\d)|"
                      + str(n) + r"(?=\s))\s*" + ENTRY_START)


def numbered_entries(ref_sentences):
    """{number: entry text} if the reference list is numbered, else {}.
    Entries must be numbered 1, 2, 3, ... in order. The next number may be
    anywhere in a sentence, because the PDF reader sometimes glues it to the
    end of the entry before ("... 2019. https://osf.io/x/ 29.")."""
    # One entry per sentence (XML, and some PDFs): each starts with its label
    rows = [s.strip() for s in ref_sentences if s.strip()]
    rows = [r for r in rows if not re.fullmatch(r"(?i)references|bibliography", r)]
    if len(rows) >= MIN_ENTRIES and all(_marker(k).match(r) for k, r in enumerate(rows, 1)):
        return {k: r[_marker(k).match(r).end():].strip() for k, r in enumerate(rows, 1)}
    entries, current = {}, 0
    text = " ".join(rows)
    pos = 0
    starts = []                           # (number, start of label, end of label)
    while True:
        m = _marker(current + 1).search(text, pos)
        if not m and current:
            # one label the reader lost ("... 2019. 7 Doe" read without
            # its "7"): go on from the next number, so the entries after
            # it are not lost; the lost entry stays in the one before
            m = _marker(current + 2).search(text, pos)
            if m:
                current += 1
        if not m:
            break
        current += 1
        starts.append((current, m.start(), m.end()))
        pos = m.end()
    for k, (n, _, end) in enumerate(starts):
        stop = starts[k + 1][1] if k + 1 < len(starts) else len(text)
        entries[n] = text[end:stop].strip()
    return entries if len(entries) >= MIN_ENTRIES else {}


def expand(group):
    """"12, 30-32" -> {12, 30, 31, 32}"""
    out = set()
    for part in re.split(r"\s*[,;]\s*", group):
        m = re.fullmatch(r"(\d+)\s*[–-]\s*(\d+)", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a <= b <= a + 50:
                out.update(range(a, b + 1))
        elif part.isdigit():
            out.add(int(part))
    return out


def cited_numbers(sentence, mask=()):
    """Reference numbers cited in a sentence. Text matching a pattern in
    mask (tool names such as "NVivo12") is blanked out first."""
    sentence = sentence.translate(PLAIN_DIGITS)
    for pattern in mask:
        sentence = pattern.sub(lambda m: " " * len(m.group(0)), sentence)
    out = set()
    for pattern in (BRACKETS, GLUED, WORDS):
        for m in pattern.finditer(sentence):
            out |= expand(m.group(1))
    return out


def citation_position(sentence, numbers, mask=()):
    """(start, end) of the first citation of one of these numbers (a range
    such as "[30-38]" counts for 37). The whole citation counts, so its
    numbers are not counted as words between it and a negation."""
    sentence = sentence.translate(PLAIN_DIGITS)
    for pattern in mask:
        sentence = pattern.sub(lambda m: " " * len(m.group(0)), sentence)
    found = [m.span() for pattern in (BRACKETS, GLUED, WORDS) for m in pattern.finditer(sentence)
             if expand(m.group(1)) & set(numbers)]
    return min(found, default=(0, 1))


def citation_rows(paper, profile, existing=(), keep=None):
    """Rows for citations by number, and (XML only) for author-year
    citations whose <xref rid> points to a matching <ref id> (v0.39; the
    name patterns already find most author-year citations, this adds the
    ones written differently). existing: rows already found by name;
    a sentence that already has a row for the item gets no second row.
    keep: as in search(), only sentences with these indices get rows.
    paper: a Paper (src/paper.py); its records may give, per sentence,
    ref_id (the id of a reference entry) and cited_rids (a list of
    (rids, citation text, offset in the sentence)); a PDF read with
    pdf_reading.link_citations gives link_cites and link_targets
    (pdf_links; rows with rule pdf_link:...).
    Returns (rows, {item name: [numbers]})."""
    sentences, parts = paper.texts, paper.parts
    if not parts:
        return [], {}
    targets = _reference_targets(paper)
    if not targets["entries"] and not targets["by_rid"] and not targets["link_entries"]:
        return [], {}
    # a sentence's text and its context: a sentence written twice (in the
    # abstract and in the Methods) is told apart by its neighbours
    have = {(r["sentence"], r.get("context_before", ""), r.get("context_after", ""), r["item"])
            for r in existing}
    mask = _tool_mask(profile)
    rows, numbers = [], {}
    done = set()                          # (sentence index, item name) with a row
    cache = {}                            # sentence index -> cited numbers

    def cited(i):
        if i not in cache:
            cache[i] = cited_numbers(sentences[i], mask)
        return cache[i]
    for dimension, items in profile["dimensions"].items():
        for item in items:
            pattern = item.get("reference_pattern")
            if not pattern:
                continue
            pat = rx(pattern, item.get("case_sensitive", False))
            wanted = {n for n, text in targets["entries"].items() if pat.search(text)}
            wanted_rids = {rid for rid, text in targets["by_rid"].items() if pat.search(text)}
            wanted_links = {name for name, text in targets["link_entries"].items()
                            if pat.search(text)}
            if not wanted and not wanted_rids and not wanted_links:
                continue
            if wanted:
                # an item listed twice: the numbers of all its entries
                numbers[item["name"]] = sorted(set(numbers.get(item["name"], [])) | wanted)
            for i, sent in enumerate(sentences):
                if (parts[i] == "references"
                        or (sent, " ".join(sentences[max(0, i - 2):i]),
                            " ".join(sentences[i + 1:i + 3]), item["name"]) in have
                        or (i, item["name"]) in done
                        or (keep is not None and i not in keep)):
                    continue
                # as in search(): unless / unless_list give no row
                if excluded(item, sent):
                    continue
                hit = cited(i) & wanted if wanted else set()
                found = _citation_in(paper, i, targets, hit, wanted, wanted_rids, wanted_links,
                                     mask)
                if found is None:
                    continue
                sec = paper.section(i)
                # as in search(): the entry's sections and parts
                if not in_scope(paper, i, item, sec):
                    continue
                if not near_ok(item, sentences, i, profile, paper.blocks, paper.headings, sec):
                    continue
                rows.append(_citation_row(paper, i, profile, sec, item, dimension, found))
                # an item listed twice in the profile gives one row
                done.add((i, item["name"]))
    return rows, numbers


def _reference_targets(paper):
    """What citations can point to in a paper: entries ({number: entry
    text} of a numbered reference list), by_rid ({ref id: entry text},
    XML), link_entries ({link name: entry text}, PDF links), and per
    sentence xml_cites (cited_rids) and link_cites ((name, link text,
    offset), pdf_reading.link_citations)."""
    sentences, parts = paper.texts, paper.parts
    entries = numbered_entries([s for s, p in zip(sentences, parts) if p == "references"])
    xml_cites = [paper.field(i, "cited_rids", []) for i in range(len(paper))]
    # PDF links: each name's target is ("number", N) or ("entry", entry text)
    link_cites = [paper.field(i, "link_cites", []) for i in range(len(paper))]
    link_entries = {}
    for i in range(len(paper)):
        for name, target in paper.field(i, "link_targets", {}).items():
            if target[0] == "entry":
                link_entries[name] = target[1]
    by_rid = {}
    if any(xml_cites):
        by_rid = {paper.field(i, "ref_id"): s for i, (s, p) in enumerate(zip(sentences, parts))
                  if p == "references" and paper.field(i, "ref_id")}
    return dict(entries=entries, by_rid=by_rid, link_entries=link_entries,
                xml_cites=xml_cites, link_cites=link_cites)


def _tool_mask(profile):
    """Patterns masked before numbers are read as citations: only tool
    names ("NVivo12"); other use dimensions (checking: "Both authors
    coded") have long patterns that would hide a citation such as "[3]"."""
    vocab = profile.get("use_vocabularies", {})
    return [rx(item["pattern"], item.get("case_sensitive", False))
            for d in profile.get("use_dimensions", [])
            if vocab.get(d, "tool_uses") == "tool_uses"
            for item in profile["dimensions"].get(d, [])]


def _citation_in(paper, i, targets, hit, wanted, wanted_rids, wanted_links, mask):
    """Where sentence i cites the item, as (start, end, match text, rule),
    or None. hit: the wanted numbers the sentence cites by number. Else
    citations marked by the PDF's links that the number patterns miss
    ("synthesis 30", spaced superscripts) and author-year citations
    linked to a matching entry; else (XML) citations whose rid points to
    a wanted entry."""
    sent = paper.texts[i]
    if hit:
        pos, end = citation_position(sent, hit, mask)
        return (pos, end, "; ".join(f"[{n}]" for n in sorted(hit)),
                "numbered_reference:" + "|".join(map(str, sorted(hit))))
    linked, link_names = [], []
    for name, label, offset in targets["link_cites"][i]:
        target = paper.field(i, "link_targets", {}).get(name)
        if (target and (target[0] == "number" and target[1] in wanted
                        or target[0] == "entry" and name in wanted_links)):
            linked.append((offset, label, target))
            link_names.append(name)
    labels, rids, first = [], [], -1
    if wanted_rids:
        for cite in targets["xml_cites"][i]:
            cite_rids, label = cite[0], cite[1]
            matched = [r for r in cite_rids if r in wanted_rids]
            if matched:
                labels.append(label)
                rids += matched
                if len(labels) == 1:
                    # where the citation stands (offset from xml_text),
                    # else its first occurrence
                    first = cite[2] if len(cite) > 2 else sent.find(label)
    if labels:
        pos = max(first, 0)
        return (pos, pos + len(labels[0]), "; ".join(dict.fromkeys(labels)),
                "xml_reference:" + "|".join(sorted(set(rids))))
    if not linked:
        return None
    linked.sort()
    pos, end = linked[0][0], linked[0][0] + len(linked[0][1])
    numbers_linked = sorted({t[1] for _, _, t in linked if t[0] == "number"})
    if numbers_linked:
        return (pos, end, "; ".join(f"[{n}]" for n in numbers_linked),
                "pdf_link:" + "|".join(map(str, numbers_linked)))
    return (pos, end, "; ".join(dict.fromkeys(label for _, label, _ in linked)),
            "pdf_link:" + "|".join(sorted(set(link_names))))


def _citation_row(paper, i, profile, sec, item, dimension, found):
    """The hit row of a citation found in sentence i: stage and negation
    as for a match by name, from the clause with the first citation."""
    pos, end, match, rule = found
    spans = clauses(paper.texts[i], scope_rule(profile, "clause_delimiters"),
                    bool(scope_rule(profile, "bracket_keeps_clause")))
    _, stage, candidates, _, negation = match_fields(
        paper, i, spans, pos, end, item, dimension, profile, sec)
    return hit_row(paper, i, profile, sec,
                   dimension=dimension, item=item["name"], match=match,
                   stage=stage, stage_candidates=candidates,
                   negation_suspected=negation, rule=rule)
