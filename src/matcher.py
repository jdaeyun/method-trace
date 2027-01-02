"""Deterministic search and stage assignment based on a YAML dictionary.
Do not put method-specific words in this file."""
import csv
import functools
import re
import sys

import yaml

if __package__:                 # installed (pipx / pip): methodtrace.matcher
    from .errors import MethodTraceError
    from .paper import Paper
    from .profile_options import check_options, check_shape, patterns, scope_rule
    from .phrases import PhraseError, expand_phrases
    from .shared_patterns import join_patterns
    from .version import __version__
else:                           # run as a script from src/
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from errors import MethodTraceError  # noqa: E402
    from paper import Paper
    from profile_options import check_options, check_shape, patterns, scope_rule
    from phrases import PhraseError, expand_phrases
    from shared_patterns import join_patterns
    from version import __version__

COLUMNS = ["paper_id", "file", "page", "part", "section", "dimension", "item", "match", "use",
           "context_before", "sentence", "context_after", "stage", "stage_candidates",
           "rule", "use_candidates", "use_rule", "use_basis", "negation_suspected", "tool_version", "profile_version", "file_sha256",
           "table", "row", "col", "human_judgement", "memo"]
# table, row, col: the table (its label) and the cell a hit in a table
# comes from (run.read_paper rows; row only for a whole table row)


# Patterns come from profiles only (about 270 for thematic synthesis, a
# few dozen for the others), so the cache holds every pattern of several
# profiles; it is bounded so that a program loading many profiles does
# not grow it without end.
RX_CACHE_SIZE = 4096


@functools.lru_cache(maxsize=RX_CACHE_SIZE)
def rx(pattern, case_sensitive=False):
    """Compiled pattern. Cached, so each pattern is compiled only once."""
    return re.compile(pattern, 0 if case_sensitive else re.IGNORECASE)


def load_profile(path):
    """A profile, with its phrases turned into patterns (src/phrases.py).
    One that cannot be used is a MethodTraceError that names the file and
    the place."""
    try:
        with open(path, encoding="utf-8") as f:
            profile = yaml.safe_load(f)
        check_shape(profile)
        profile = join_patterns(profile)        # lists of alternatives, shared pieces
        # table_text, pdf_reading, scope_rules (src/profile_options.py)
        check_options(profile)
        profile = expand_phrases(profile)
        found = patterns(profile)
    except (yaml.YAMLError, ValueError, PhraseError) as e:
        raise MethodTraceError(f"{path}: {e}") from None
    for where, pattern, case_sensitive in found:
        try:
            rx(pattern, case_sensitive)
        except (re.error, TypeError) as e:
            raise MethodTraceError(f"{path}: {where}: not a valid pattern: {e}") from None
    # value entries (values.py; imported here, as values imports this module)
    try:
        from .values import check_values
    except ImportError:
        from values import check_values
    try:
        check_values(profile)
    except (ValueError, re.error) as e:
        raise MethodTraceError(f"{path}: {e}") from None
    return profile


def bracketed(text):
    """For each position of text, True if it is inside round or square
    brackets that are opened before it (closed later or not)."""
    out, depth = [], 0
    for ch in text:
        if ch in ")]" and depth:
            depth -= 1
        out.append(depth > 0)
        if ch in "([":
            depth += 1
    return out


def clauses(sentence, delimiters, keep_brackets=False):
    """Split a sentence into clauses. Return a list of (start, end).
    keep_brackets (scope_rules.bracket_keeps_clause): a delimiter inside
    brackets does not split ("(I2 = 48%; 95% CI 20 to 70)")."""
    if not delimiters:
        return [(0, len(sentence))]
    inside = bracketed(sentence) if keep_brackets else None
    spans, start = [], 0
    for m in rx("|".join(map(re.escape, delimiters))).finditer(sentence):
        if inside and inside[m.start()]:
            continue
        spans.append((start, m.start()))
        start = m.end()
    spans.append((start, len(sentence)))
    return spans


def ordinal_allowed(sentence, profile):
    """Ordinal words ("step 1") count only in a sentence with a context word
    (ordinal_context) and without an ordinal_unless match ("the papers
    included in Stage 2")."""
    context = profile.get("ordinal_context")
    if not context or not rx(context).search(sentence):
        return False
    unless = profile.get("ordinal_unless")
    return not (unless and rx(unless).search(sentence))


def stage_hits(text, profile, context=None):
    """Stages found in text. Ordinal words (e.g. "step 1") count only if
    context (the whole sentence) has a context word."""
    ordinal_ok = ordinal_allowed(context or text, profile)
    found = {}
    for stage in profile.get("stages", []):
        if any(rx(p).search(text) for p in stage.get("exact_patterns", [])):
            found[stage["id"]] = "exact"
        elif ordinal_ok and any(rx(p).search(text) for p in stage.get("ordinal_patterns", [])):
            found[stage["id"]] = "ordinal"
    return found


def neighbours(sentences, i, profile, blocks=None, headings=None):
    """(name, sentence) for the sentences before and after sentence i that
    may be used as context. If blocks is given (one value per sentence, e.g.
    the section), only sentences in the same block count: the first
    sentence of Methods does not look back into the Introduction. If
    headings is given (True for each heading line), headings are skipped:
    a section's heading is used only at the heading level, last."""
    def ok(j):
        return ((blocks is None or blocks[j] == blocks[i])
                and not (headings and headings[j]))
    lookback = scope_rule(profile, "lookback_sentences")
    lookahead = scope_rule(profile, "lookahead_sentences")
    out = []
    d = 0
    for j in range(i - 1, -1, -1):
        if d == lookback or (blocks is not None and blocks[j] != blocks[i]):
            break
        if ok(j):
            d += 1
            out.append((f"previous_{d}", sentences[j]))
    d = 0
    for j in range(i + 1, len(sentences)):
        if d == lookahead or (blocks is not None and blocks[j] != blocks[i]):
            break
        if ok(j):
            d += 1
            out.append((f"next_{d}", sentences[j]))
    return out


def assign_stage(sentences, i, clause_text, heading, profile, blocks=None, headings=None):
    """Order: same clause > same sentence > previous sentences > next sentences
    > heading. If two stages tie, return unassigned."""
    if not profile.get("stages"):
        return "unassigned", "", "none"
    sent = sentences[i]
    levels = [("same_clause", clause_text, sent), ("same_sentence", sent, sent)]
    levels += [(name, text, None)
               for name, text in neighbours(sentences, i, profile, blocks, headings)]
    if scope_rule(profile, "allow_heading_scope") and heading:
        levels.append(("heading", heading, None))
    for name, text, context in levels:
        found = stage_hits(text, profile, context)
        if len(found) == 1:
            stage, kind = next(iter(found.items()))
            return stage, stage, f"{name}:{kind}"
        if found:
            return "unassigned", "|".join(found), f"{name}:conflict"
    return "unassigned", "", "none"


def hit_row(paper, i, profile, sec, **fields):
    """A hits row (COLUMNS) for sentence i of a Paper: the paper's meta,
    the sentence's own fields (Paper.row_fields), its section (sec),
    context, versions, then fields."""
    sentences = paper.texts
    row = dict.fromkeys(COLUMNS, "")
    row.update(paper.meta)
    row.update(paper.row_fields(i))
    if sec:
        row["section"] = sec
    row.update(context_before=" ".join(sentences[max(0, i - 2):i]),
               sentence=sentences[i],
               context_after=" ".join(sentences[i + 1:i + 3]),
               tool_version=__version__, profile_version=profile.get("version", ""), **fields)
    return row


WORD = re.compile(r"\w+")


def negated(sent, spans, start, end, profile, dimension=None):
    """Whether the match at start..end is negated (negation_word)."""
    return bool(negation_word(sent, spans, start, end, profile, dimension))


def negation_word(sent, spans, start, end, profile, dimension=None):
    """The first negation word in the clause of the match at start..end
    and near it, or "": at most scope_rules.negation_window words between them
    (no window: anywhere in the clause). Words that match
    negation_following_only ("rather than", "instead of") negate only what
    comes after them: "coded on paper rather than in software" does not
    negate "on paper". If negation_after_needs is given, a negation word
    after the match counts only if the text just before it matches that
    pattern ("NVivo was not used"; not "concepts not found in any single
    study"). dimension: the match's dimension, for
    scope_rules.bracket_isolates_negation_dimensions."""
    negation = rx(profile["negation_pattern"])
    after_only = profile.get("negation_following_only")
    after_needs = profile.get("negation_after_needs")
    window = scope_rule(profile, "negation_window")
    cs, ce = next(((s, e) for s, e in spans if s <= start < e), (0, len(sent)))
    # a match inside parentheses or brackets (a citation such as "(Braun &
    # Clarke, 2006)") is negated only by a word inside them, unless the
    # profile sets scope_rules.bracket_isolates_negation: false (a measure
    # named in brackets after a negated sentence: "Heterogeneity was not
    # assessed (I2)")
    # bracket_isolates_negation_dimensions ({dimension: true / false})
    # sets it for single dimensions
    isolate = scope_rule(profile, "bracket_isolates_negation")
    by_dimension = scope_rule(profile, "bracket_isolates_negation_dimensions") or {}
    if dimension in by_dimension:
        isolate = by_dimension[dimension]
    inner = enclosing_brackets(sent, start, end) if isolate else None
    if inner:
        cs, ce = inner
    else:
        cs, ce = negation_part(sent, cs, ce, start, end, profile)
    for m in negation.finditer(sent, cs, ce):
        if after_only and rx(after_only).fullmatch(m.group(0)) and m.start() >= start:
            continue
        if after_needs and m.start() >= end and not rx(after_needs).search(sent[cs:m.start()]):
            continue
        if window is None:
            return m.group(0)
        if m.end() <= start:
            gap = len(WORD.findall(sent[m.end():start]))
        elif m.start() >= end:
            gap = len(WORD.findall(sent[end:m.start()]))
        else:
            gap = 0
        if gap <= window:
            return m.group(0)
    return ""


def negation_part(sent, cs, ce, start, end, profile):
    """The part of the clause cs..ce, around the match at start, that a
    negation word can reach. scope_rules.negation_breaks (", and ", ", but
    ") end it, but only if the text on both sides is a clause of its own
    (matches negation_break_clause): "Grey literature was not searched,
    and EndNote was used" stops the negation; "We did not use NVivo,
    Atlas.ti, and MAXQDA" does not. The text after a break with a comma
    runs on over a bare " and " to the next break with a comma ("..., and
    NVivo and EndNote were used" is a clause). The clause itself (and so the use of
    a tool) is not changed. A break inside the match is ignored."""
    breaks = scope_rule(profile, "negation_breaks")
    if not breaks:
        return cs, ce
    clause_rx = scope_rule(profile, "negation_break_clause")
    found = sorted((m.start(), m.end()) for b in breaks
                   for m in re.finditer(re.escape(b), sent[cs:ce], re.I))
    # overlapping breaks (", and " and " and "): keep the first, longest
    found.sort(key=lambda ab: (ab[0], -ab[1]))
    cuts = []
    for a, b in found:
        if not cuts or a >= cuts[-1][1] - cs:
            cuts.append((cs + a, cs + b))
    edges = [(cs, cs)] + cuts + [(ce, ce)]
    keep = []
    for k in range(1, len(edges) - 1):
        # the text before reaches back to the last break kept (a list
        # break before it is not an edge): "We did not use NVivo, and
        # Atlas.ti, and EndNote was used" breaks at the second ", and "
        start_before = keep[-1][1] if keep else cs
        before = sent[start_before:edges[k][0]]
        # after a break with a comma, the text after runs on over bare
        # list breaks (" and ") to the next break with a comma: "..., and
        # NVivo and EndNote were used" is a clause after ", and", although
        # "NVivo" alone is not. A bare " and " looks only to the next break
        # ("the titles and abstracts independently and excluded ...")
        def has_comma(e):
            return sent[e[0]:e[1]].lstrip().startswith(",")
        j = k + 1
        if has_comma(edges[k]):
            while j < len(edges) - 1 and not has_comma(edges[j]):
                j += 1
        after = sent[edges[k][1]:edges[j][0]]
        if not clause_rx or (rx(clause_rx).search(before) and rx(clause_rx).search(after)):
            keep.append(edges[k])
    lo, hi = cs, ce
    for a, b in keep:
        if b <= start:
            lo = b
        elif a >= end and hi == ce:
            hi = a
    return lo, hi


def enclosing_brackets(sent, start, end):
    """(start, end) of the innermost round or square brackets around
    sent[start:end], or None. A match that is itself a whole bracket (a
    numbered citation "[2]", an XML citation "(Braun et al., 2006)")
    counts as inside it."""
    pairs = {")": "(", "]": "["}
    stack = []
    for k, ch in enumerate(sent):
        if ch in "([":
            stack.append((ch, k))
        elif ch in pairs and stack and stack[-1][0] == pairs[ch]:
            _, open_at = stack.pop()
            if (open_at < start and end <= k) or (open_at == start and end == k + 1):
                return open_at + 1, k
    return None


def near_ok(item, sentences, i, profile, blocks, headings, sec):
    """An item with `near` counts only if that pattern is in the sentence,
    the sentences around it (same block) or the section heading."""
    pattern = item.get("near")
    if not pattern:
        return True
    texts = [sentences[i], sec or ""]
    texts += [t for _, t in neighbours(sentences, i, profile, blocks, headings)]
    return any(rx(pattern).search(t) for t in texts)


def in_list(item, sent):
    """An item with `unless_list` gives no row when the sentence names at
    least `min` different words of `pattern` (a list of study designs or
    search terms: "phenomenology, grounded theory, or ethnography")."""
    rule = item.get("unless_list")
    if not rule:
        return False
    found = {m.group(0).lower() for m in rx(rule["pattern"]).finditer(sent)}
    return len(found) >= rule.get("min", 3)


def clause_span_at(sent, spans, pos):
    """(start, end) of the clause (from clauses()) that holds pos; the
    whole sentence if none does."""
    return next(((s, e) for s, e in spans if s <= pos < e), (0, len(sent)))


# the part of every sentence of a supplementary file (src/supplements.py)
SUPPLEMENT_PART = "supplement"


def in_parts(item, paper, i):
    """Whether sentence i may give a hit of this entry by its parts /
    not_parts: True when the paper has no part information, and in a
    supplementary file, which has no parts of a paper (as
    judge.supplement_item leaves the item's parts out there)."""
    part = paper.parts[i] if paper.parts else None
    if part == SUPPLEMENT_PART:
        return True
    return not (part and ((item.get("parts") and part not in item["parts"])
                          or (item.get("not_parts") and part in item["not_parts"])))


def excluded(item, sent):
    """True if the sentence gives no row for the item, whatever matches:
    its `unless` pattern is in the sentence ("We found it difficult to
    exclude studies on quality") or the item is named in a list
    (unless_list, see in_list). Used for matches by name (search) and by
    citation (citations.citation_rows)."""
    return bool(item.get("unless") and rx(item["unless"]).search(sent)) or in_list(item, sent)


def match_fields(paper, i, spans, start, end, item, dimension, profile, heading):
    """What a match at start..end of sentence i says, for its row: the
    span of its clause, its stage (assign_stage: stage, candidates,
    rule) and whether a negation is suspected (negated; not for an entry
    with ignore_negation). spans: clauses() of the sentence. heading:
    the section title (or the heading given to search)."""
    sent = paper.texts[i]
    span = clause_span_at(sent, spans, start)
    stage, candidates, rule = assign_stage(paper.texts, i, sent[span[0]:span[1]], heading,
                                           profile, paper.blocks, paper.headings)
    negation = (not item.get("ignore_negation")
                and negated(sent, spans, start, end, profile, dimension))
    return span, stage, candidates, rule, negation


def stage_item_matches(sent, stage, profile):
    """Matches that show a stage was reported in this sentence.
    Ordinal words count only if the sentence has a context word."""
    found = [(m, "exact") for p in stage.get("exact_patterns", [])
             for m in rx(p).finditer(sent)]
    if ordinal_allowed(sent, profile):
        found += [(m, "ordinal") for p in stage.get("ordinal_patterns", [])
                  for m in rx(p).finditer(sent)]
    return sorted(found, key=lambda f: f[0].start())


def use_cues(text, profile, generic=True, avoid=None, vocab="tool_uses"):
    """(use id, start, end) for every use word in text. Uses marked
    `generic: true` in the profile (words that name no step, like "managed")
    are left out if generic is False, or if they overlap a specific use word
    ("references were managed" is reference management, not generic). A
    generic word followed closely by a specific one ("to support the
    analysis") joins it: the specific use word then starts at the generic
    word. "Closely" is at most scope_rules.generic_window words between,
    with no comma, clause break or tool name (the span avoid) between.
    vocab is the profile key of the word list (tool_uses by default; a
    dimension can have its own, see use_vocabularies)."""
    specific, vague = [], []
    for use in profile.get(vocab, []):
        target = vague if use.get("generic") else specific
        for p in use["patterns"]:
            target += [(use["id"], m.start(), m.end()) for m in rx(p).finditer(text)]
    # A use word inside a longer use phrase of another step does not count:
    # "Abstracts identified were extracted to an EndNote database" is
    # reference management, not data extraction
    specific = [c for c in specific if not any(
        o[0] != c[0] and o[1] <= c[1] and c[2] <= o[2] and (o[2] - o[1]) > (c[2] - c[1])
        for o in specific)]
    # A neutral use phrase (neutral: true) names no step: it only hides the
    # use words inside it, then is dropped ("the findings were extracted
    # verbatim and imported into NVivo": the step comes from the context)
    neutral = {u["id"] for u in profile.get(vocab, []) if u.get("neutral")}
    specific = [c for c in specific if c[0] not in neutral]
    # a generic word does not join a step across a clause or sentence break
    breaks = [";", ".", ":", "!", "?"] + list(scope_rule(profile, "clause_delimiters"))
    # A use with object_window can name what was done with the things after
    # it: in "to keep track of study details and the quality assessment
    # process" the appraisal is what was recorded, not a use of the tool.
    # Step words are dropped if they come at most object_window words after
    # such a word, the words between start with an object word (object_lead:
    # "of", "on", "about"), and nothing between starts a new phrase
    # (object_stop: a comma, "and to"). "To keep an audit trail and to code
    # the findings" keeps the coding.
    windows = {u["id"]: u for u in profile.get(vocab, []) if "object_window" in u}

    def is_object(c, o):
        use = windows.get(o[0])
        if not use or o[0] == c[0] or c[1] < o[2]:
            return False
        between = text[o[2]:c[1]]
        return (len(re.findall(r"\w+", between)) <= use["object_window"]
                and rx(use.get("object_lead", r"(?!x)x")).match(between.lstrip()) is not None
                and not rx(use.get("object_stop", r"(?!x)x")).search(between)
                and not any(b in between for b in breaks))
    if windows:
        specific = [c for c in specific if not any(is_object(c, o) for o in specific)]
    if not generic:
        return specific
    window = scope_rule(profile, "generic_window")
    starts = {}                           # specific cue -> new start
    kept = []
    for v in vague:
        if any(v[1] < c[2] and c[1] < v[2] for c in specific):
            continue                      # inside a specific use word
        # "to facilitate the synthesis": the generic word leads into a named
        # step, so the two count as one use word of that step
        after = [c for c in specific if c[1] >= v[2]
                 and len(re.findall(r"\w+", text[v[2]:c[1]])) <= window
                 and not any(b in text[v[2]:c[1]] for b in breaks + [","])
                 and not (avoid and v[2] <= avoid[0] and avoid[1] <= c[1])]
        if after:
            c = min(after, key=lambda c: c[1])
            starts[c] = min(starts.get(c, c[1]), v[1])
            continue
        kept.append(v)
    return [(c[0], starts.get(c, c[1]), c[2]) for c in specific] + kept


def generic_ids(profile, vocab="tool_uses"):
    return {u["id"] for u in profile.get(vocab, []) if u.get("generic")}


def nearest_use(cues, start, end, text):
    """The use whose word is nearest to the span (start, end) of text,
    counted in words (and commas) between them. Return (use, candidates); use is None if
    two uses are equally near (also a generic and a specific one)."""
    if not cues:
        return None, ""
    def gap(c):
        if c[1] >= end:
            between = text[end:c[1]]
        elif c[2] <= start:
            between = text[c[2]:start]
        else:
            return 0                      # the use word overlaps the tool name
        # a comma counts as a word: in "managed in NVivo, screening in
        # Rayyan" the screening is not nearer to NVivo than "managed"
        return len(re.findall(r"\w+", between)) + between.count(",")
    best = min(gap(c) for c in cues)
    nearest = sorted({c[0] for c in cues if gap(c) == best})
    return (nearest[0] if len(nearest) == 1 else None), "|".join(nearest)


def step_groups(cues, match_span, text, profile):
    """Group step words that are joined to each other by a coordinating word
    (scope_rules.use_coordinators), at most coordination_window words apart,
    with the tool name not between them. Then keep only the groups the tool
    reaches without a coordinating word between (if there are any): in
    "Duplicates were removed and records screened before NVivo was used for
    coding" NVivo reaches the coding, not the screening. Returns a list of
    groups (lists of cues)."""
    coordinator = rx("|".join(scope_rule(profile, "use_coordinators")) or r"(?!x)x")
    window = scope_rule(profile, "coordination_window")
    # a phrase naming who did a step ("by one reviewer") between two step
    # words: the steps may be done by different people, so not joined
    # ("screened by one author and coded independently by two"; 0.1.0)
    agent_breaks = scope_rule(profile, "agent_breaks")
    agent = rx(agent_breaks) if agent_breaks else None
    cues = sorted(cues, key=lambda c: c[1])
    groups, current = [], cues[:1]
    for a, b in zip(cues, cues[1:]):
        between = text[a[2]:b[1]]
        tool_between = a[2] <= match_span[0] and match_span[1] <= b[1]
        if agent is not None and a[0] != b[0] and agent.search(between):
            groups.append(current)
            current = [b]
            continue
        if (a[0] != b[0] and not tool_between and coordinator.search(between)
                and len(re.findall(r"\w+", between)) <= window):
            current.append(b)
        elif a[0] == b[0] and not tool_between and len(re.findall(r"\w+", between)) <= window:
            current.append(b)             # the same step named twice
        else:
            groups.append(current)
            current = [b]
    groups.append(current)
    groups = [g for g in groups if g]

    def reached(g):
        ms, me = match_span
        between = [text[c[2]:ms] if c[2] <= ms else text[me:c[1]] if c[1] >= me else ""
                   for c in g]
        # a bracket after the tool name ("DistillerSR (Evidence Partners,
        # Ottawa) to conduct screening") and a comma ("using DistillerSR,
        # to organize the search") are not coordinating words here
        return any(not coordinator.search(re.sub(r"\([^()]*\)|,", " ", b)) for b in between)
    near = [g for g in groups if reached(g)]
    return near or groups


def joined_steps(cues, match_span, text, profile):
    """Steps (sorted ids) of the largest group of joined step words that the
    tool reaches (see step_groups); one step or none if nothing is joined."""
    groups = step_groups(cues, match_span, text, profile)
    best = max(groups, key=lambda g: len({c[0] for c in g}), default=[])
    return sorted({c[0] for c in best})


def assign_use(sentences, i, clause_span, match_span, heading, profile,
               blocks=None, other_tools=False, headings=None, vocab="tool_uses"):
    """What a tool was used for. Order: nearest use word in the same clause >
    in the same sentence > previous sentences > next sentences > heading.
    Returns (use, candidates, rule, basis). basis is:
      stated       the use is named in the sentence itself
      context      the use comes from sentences around it or the heading
      unspecified  the paper does not say (only generic words, or none)
      conflict     the tool cannot decide (two uses equally near)
    use is "unassigned" for conflict, and the generic use id (or
    "unspecified") when the paper does not say. Several uses are joined
    with "|" (rule all_uses).
    If a generic word is nearest ("used to manage data and support thematic
    analysis"), a step named further away in the same clause still counts,
    but only if no other tool is named in the sentence
    (other_tools): in "managed in NVivo and screened in Rayyan", the
    screening belongs to Rayyan.
    vocab: the profile key of the use words (see use_vocabularies)."""
    sent = sentences[i]
    found, vague_rule = use_in_sentence(sent, clause_span, match_span, profile,
                                        other_tools, vocab)
    if found:
        return found
    return use_from_context(sentences, i, heading, profile, blocks, headings, vocab,
                            vague_rule)


def use_in_sentence(sent, clause_span, match_span, profile, other_tools, vocab):
    """The use named in the tool's own clause or sentence (assign_use):
    ((use, candidates, rule, basis), vague_rule), or (None, vague_rule)
    when the sentence does not decide. vague_rule: (use, candidates, rule)
    of a nearest generic word, or None."""
    generic = generic_ids(profile, vocab)
    cs, ce = clause_span
    ms, me = match_span
    all_cues = use_cues(sent, profile, avoid=match_span, vocab=vocab)
    in_clause = [c for c in all_cues if c[1] >= cs and c[2] <= ce]
    # step words the tool reaches only across a coordinating word ("...
    # screened before NVivo was used for coding") are left out when others
    # are reached directly
    specific_in_clause = [c for c in in_clause if c[0] not in generic]
    reached = [c for g in step_groups(specific_in_clause, match_span, sent, profile) for c in g]
    in_clause = [c for c in in_clause if c[0] in generic or c in reached]
    # One tool, several steps in its clause, joined by "and", "before" and
    # so on: the tool was used for all of them ("Duplicates were removed
    # before screening using Covidence"). Not when another tool is named:
    # then each step may belong to either.
    steps = joined_steps([c for c in in_clause if c[0] not in generic],
                         match_span, sent, profile)
    vague_rule = None
    if len(steps) > 1 and not other_tools:
        return ("|".join(steps), "|".join(steps), "same_clause:all_uses", "stated"), vague_rule
    for name, cues in (("same_clause", in_clause), ("same_sentence", all_cues)):
        use, candidates = nearest_use(cues, ms, me, sent)
        if use and use not in generic:
            return (use, candidates, f"{name}:nearest", "stated"), vague_rule
        if use:                           # the nearest word is generic
            vague_rule = vague_rule or (use, candidates, f"{name}:generic")
            specific = [c for c in cues if c[0] not in generic]
            # only in the tool's own clause: in "NVivo was used to manage
            # data; analysis was done by hand" the analysis is not NVivo's
            if specific and not other_tools and name == "same_clause":
                use, candidates = nearest_use(specific, ms, me, sent)
                if use:
                    return (use, candidates, f"{name}:after_generic", "stated"), vague_rule
                return (("unassigned", candidates, f"{name}:after_generic:tie", "conflict"),
                        vague_rule)
            if name == "same_clause":
                # the tool's own clause says only "managed": a step in
                # another clause ("After screening; NVivo was used to
                # manage data") is not this tool's; look at the context
                break
            continue
        if candidates:
            tied = [c for c in candidates.split("|") if c not in generic]
            if len(tied) == 1 and not other_tools:
                # a generic and one specific word equally near, one tool:
                # "managed using NVivo to aid analysis"
                return (tied[0], candidates, f"{name}:tie_with_generic", "stated"), vague_rule
            return ("unassigned", candidates, f"{name}:tie", "conflict"), vague_rule
    return None, vague_rule


def use_from_context(sentences, i, heading, profile, blocks, headings, vocab, vague_rule):
    """The use from the sentences around the tool and the heading
    (assign_use), when its own sentence does not decide."""
    sent = sentences[i]
    levels = neighbours(sentences, i, profile, blocks, headings)
    # for some word lists the section heading comes before the sentences
    # around it (checking: "Quality appraisal" names the stage of "Two
    # reviewers worked independently"); a heading that names two stages
    # is then skipped (0.1.0)
    heading_first = vocab in profile.get("use_heading_first", [])
    if scope_rule(profile, "allow_heading_scope") and heading:
        if heading_first:
            levels.insert(0, ("heading", heading))
        else:
            levels.append(("heading", heading))
    prefix = f"{vague_rule[2]}>" if vague_rule else ""
    # A neutral phrase with context_prefers ("the findings were imported
    # into NVivo") takes that step if any sentence around it names it
    # (coding before or after), even if another step is nearer
    for use in profile.get(vocab, []):
        want = use.get("context_prefers")
        if not (use.get("neutral") and want
                and any(rx(p).search(sent) for p in use["patterns"])):
            continue
        for name, text in levels:
            if any(c[0] == want for c in use_cues(text, profile, generic=False, vocab=vocab)):
                return want, want, f"{prefix}{name}:{use['id']}", "context"
    # A neutral phrase with default_use ("the findings were imported into
    # NVivo") gives that step unless context_prefers found its step above:
    # before the steps named in the sentences around it, which do not
    # decide here (tried in December 2026 with the default last: more
    # disagreements on the check sets)
    default = next((u for u in profile.get(vocab, [])
                    if u.get("neutral") and u.get("default_use")
                    and any(rx(p).search(sent) for p in u["patterns"])), None)
    if default:
        return (default["default_use"], default["default_use"],
                f"{prefix}{default['id']}:default", "context")
    heading_conflict = None
    for name, text in levels:
        found = sorted({c[0] for c in use_cues(text, profile, generic=False, vocab=vocab)})
        if len(found) == 1:
            return found[0], found[0], prefix + name, "context"
        if found and heading_first and name == "heading":
            # skipped for now; a conflict if nothing else decides
            heading_conflict = ("unassigned", "|".join(found), f"{prefix}{name}:conflict",
                                "conflict")
        elif found:
            return "unassigned", "|".join(found), f"{prefix}{name}:conflict", "conflict"
    if heading_conflict:
        return heading_conflict
    if vague_rule:
        return vague_rule[0], vague_rule[1], vague_rule[2], "unspecified"
    return "unspecified", "", "none", "unspecified"


def merge_uses(uses):
    """One tool named twice in a sentence: uses is a list of (use,
    candidates, rule, basis), one per match. Same use: keep it. Otherwise
    the tool did each step it is stated for ("Excel was used for screening;
    Excel was also used for data extraction"): join the stated uses (or, if
    none is stated, the uses from context) with "|". A match whose use is
    unspecified adds nothing; a conflict makes the row a conflict, with the
    candidates of every match."""
    conflict = any(u[3] == "conflict" for u in uses)
    if len({u[0] for u in uses}) == 1 and not (conflict and len({u[1] for u in uses}) > 1):
        # the same use twice: a stated match wins over one from context,
        # whatever the order of the matches
        order = {"stated": 0, "context": 1}
        use, candidates, rule, basis = min(uses, key=lambda u: order.get(u[3], 2))
        return dict(use=use, use_candidates=candidates, use_rule=rule, use_basis=basis)
    candidates = "|".join(sorted({c for u in uses for c in u[1].split("|") if c}))
    if conflict:
        # the steps of the other matches are candidates too: a match with
        # a use of its own has no candidates of its own to add
        candidates = "|".join(sorted(
            {c for u in uses for c in u[1].split("|") if c}
            | {s for u in uses if u[3] in ("stated", "context") for s in u[0].split("|")}))
        return dict(use="unassigned", use_candidates=candidates,
                    use_rule="multiple_matches:conflict", use_basis="conflict")
    for basis in ("stated", "context"):
        steps = sorted({s for u in uses if u[3] == basis for s in u[0].split("|")})
        if steps:
            return dict(use="|".join(steps), use_candidates=candidates,
                        use_rule="multiple_matches:all_uses", use_basis=basis)
    u = uses[0]
    return dict(use=u[0], use_candidates=candidates, use_rule=u[2], use_basis=u[3])


def search(sentences, profile, heading="", pages=None, sections=None, parts=None,
           headings=None, keep=None, **meta):
    """Search the sentences of a paper. Return one row per sentence and
    item. sentences: a Paper (src/paper.py), or a list of sentences with,
    if known, pages, sections, parts and headings (True for heading
    lines) as lists with one value per sentence and meta as columns of
    every row. A sentence's section is also used
    as its heading for stage and use assignment; heading lines are not used
    as sentences around a hit. keep: if given, only sentences with these
    indices are searched (for speed: rows elsewhere would be dropped by
    keep_parts); all sentences are still used as context."""
    paper = sentences if isinstance(sentences, Paper) else Paper(
        sentences, pages=pages, sections=sections, parts=parts, headings=headings, meta=meta)
    sentences, parts = paper.texts, paper.parts
    rows = []
    delimiters = scope_rule(profile, "clause_delimiters")
    keep_brackets = bool(scope_rule(profile, "bracket_keeps_clause"))
    # Items with pattern_if_listed (e.g. "Thomas 2008" without Harden) use
    # that pattern too, but only if the reference list has the work
    # (reference_pattern on a sentence in the part "references")
    listed = {item["name"] for items in profile["dimensions"].values() for item in items
              if item.get("pattern_if_listed") and item.get("reference_pattern") and parts
              and any(p == "references"
                      and rx(item["reference_pattern"], item.get("case_sensitive", False)).search(x)
                      for x, p in zip(sentences, parts))}
    for i, sent in enumerate(sentences):
        if keep is not None and i not in keep:
            continue
        spans = clauses(sent, delimiters, keep_brackets)
        sec = paper.section(i)
        rows.extend(stage_rows(paper, i, spans, sec, profile))
        for dimension, items in profile["dimensions"].items():
            rows.extend(dimension_rows(paper, i, spans, sec, heading, profile,
                                       dimension, items, listed))
    return rows


def stage_rows(paper, i, spans, sec, profile):
    """search(): rows of the stages themselves, as items (dimension
    "stages", with stages_as_items)."""
    sent = paper.texts[i]
    rows = []
    if profile.get("stages_as_items"):
        for stage in profile.get("stages", []):
            found = stage_item_matches(sent, stage, profile)
            if not found:
                continue
            kinds = sorted({k for _, k in found})
            rows.append(hit_row(
                paper, i, profile, sec,
                dimension="stages", item=stage.get("name", stage["id"]),
                match="; ".join(dict.fromkeys(m.group(0) for m, _ in found)),
                stage=stage["id"], stage_candidates=stage["id"],
                rule="stage_item:" + "|".join(kinds),
                # negated only if every match is ("line-by-line coding
                # ... as free codes without a hierarchy")
                negation_suspected=all(
                    negated(sent, spans, m.start(), m.end(), profile, "stages")
                    for m, _ in found)))
    return rows


def entry_applies(paper, i, item, sec, heading, profile, listed):
    """Whether a profile entry gives a row in sentence i: its pattern (or
    pattern_if_listed, for listed items) matches and every condition of
    the entry holds. Used for the item's own row and for the other items
    named in the sentence, so both follow the same conditions."""
    sent = paper.texts[i]
    # the part first (no search needed), then the item's own pattern: they
    # rule out most sentences, and the order of the conditions does not
    # change the result
    if not in_parts(item, paper, i):
        return False
    if not rx(item["pattern"], item.get("case_sensitive", False)).search(sent) and \
            not (item.get("pattern_if_listed") and item["name"] in listed
                 and rx(item["pattern_if_listed"],
                        item.get("case_sensitive", False)).search(sent)):
        return False
    # unless / unless_list: the sentence gives no row for the item
    if not in_scope(paper, i, item, sec) or excluded(item, sent):
        return False
    return near_ok(item, paper.texts, i, profile, paper.blocks, paper.headings, sec or heading)


def in_scope(paper, i, item, sec):
    """Whether sentence i (in section sec) is where the entry may give a
    row: its sections, not_sections, parts and not_parts. Used for rows by
    name (entry_applies) and by citation (citations.citation_rows)."""
    headings = paper.headings
    # sections (per entry): only sentences in a section whose title
    # matches ("Funding": the funder and award number alone); the
    # heading line itself is not a statement
    if item.get("sections") and (not rx(item["sections"]).search(sec or "")
                                 or (headings and headings[i])):
        return False
    # not_sections (per entry): never in a section whose title matches
    # (grants named in "Competing interests" are not the study's funding)
    if item.get("not_sections") and rx(item["not_sections"]).search(sec or ""):
        return False
    # parts / not_parts (per entry, review 10): only in, or never in,
    # these parts of the paper. A sentence without a part (no part
    # information given) is kept; the part "unknown" (before the
    # first heading that sets one) is a part like the others
    return in_parts(item, paper, i)


def dimension_rows(paper, i, spans, sec, heading, profile, dimension, items, listed):
    """search(): the rows of one dimension's items in sentence i.
    listed: names of items whose pattern_if_listed applies."""
    sentences, blocks, headings = paper.texts, paper.blocks, paper.headings
    sent = sentences[i]
    named = None   # items of this dimension named in the sentence (when first needed)
    with_use = dimension in profile.get("use_dimensions", [])
    # the words that give the use: tool_uses, or the dimension's own
    # list ("checking": selection or analysis) (0.1.0)
    vocab = profile.get("use_vocabularies", {}).get(dimension, "tool_uses")
    per_item = {}                 # item name -> (matches, uses), all its entries
    # a sentence that says what a tool is designed to do ("EROS is a
    # web-based software designed to ...") is not a use (v0.38)
    if with_use and vocab == "tool_uses" and profile.get("tool_definition_pattern") and \
            rx(profile["tool_definition_pattern"]).search(sent):
        items = []
    for item in items:
        if not entry_applies(paper, i, item, sec, heading, profile, listed):
            continue
        source = item["pattern"]
        # (an item listed twice: only the entry that has it)
        if item.get("pattern_if_listed") and item["name"] in listed:
            source = f"(?:{source})|(?:{item['pattern_if_listed']})"
        pattern = rx(source, item.get("case_sensitive", False))
        found = []  # one entry per match: (text, stage, candidates, rule, negation)
        uses = []   # one entry per match: (use, candidates, rule)
        for m in pattern.finditer(sent):
            # ignore_negation (per entry): the negation is part of
            # the item ("No studies were excluded on the basis of
            # quality")
            clause_span, stage, candidates, rule, negation = match_fields(
                paper, i, spans, m.start(), m.end(), item, dimension, profile,
                sec or heading)
            found.append((m.group(0), stage, candidates, rule, negation, m.span()))
            if with_use:
                if named is None:
                    # which items of this dimension (tools) are
                    # named in this sentence
                    # (every condition of the entry, as for the item's own row)
                    named = {it["name"] for it in items
                             if entry_applies(paper, i, it, sec, heading, profile, listed)}
                uses.append(assign_use(sentences, i, clause_span, m.span(),
                                       sec or heading, profile, blocks,
                                       # (tools only: two checks in one
                                       # sentence share their stage)
                                       other_tools=(vocab == "tool_uses" and bool(
                                           named - {item["name"]})),
                                       headings=headings, vocab=vocab))
        if not found:
            continue
        # an item may be listed twice (a second entry with other
        # conditions, e.g. `near`, or another negation rule): the
        # matches of all its entries make one row per sentence and
        # item; a match found by two entries counts once
        got = per_item.setdefault(item["name"], ([], []))
        seen = {f[5] for f in got[0]}
        for k, f in enumerate(found):
            if f[5] not in seen:
                seen.add(f[5])
                got[0].append(f)
                if uses:
                    got[1].append(uses[k])
    return [merged_row(paper, i, profile, sec, dimension, name, found, uses)
            for name, (found, uses) in per_item.items()]


def merged_row(paper, i, profile, sec, dimension, name, found, uses):
    """One row per sentence and item, even if the item matches twice
    (found, uses: one entry per match; see dimension_rows)."""
    matches = list(dict.fromkeys(f[0] for f in found))
    if len({f[1] for f in found}) == 1:
        _, stage, candidates, rule, _, _ = found[0]
    else:
        stage, rule = "unassigned", "multiple_matches:conflict"
        candidates = "|".join(sorted(
            {c for f in found for c in f[2].split("|") if c}))
    use_fields = {}
    if uses:
        use_fields = merge_uses(uses)
    return hit_row(
        paper, i, profile, sec,
        dimension=dimension, item=name, match="; ".join(matches),
        stage=stage, stage_candidates=candidates, rule=rule,
        # negated only if every match is: "We used NVivo 12, not
        # NVivo 10" is not a negation of NVivo
        negation_suspected=all(f[4] for f in found), **use_fields)


# "Figure 1", "Fig. 2", "Table 3", "Figures 1 and 2", "Tables 1–3",
# "Figure S1" (supplementary), "Figure A1" (appendix)
FLOAT_LABEL = re.compile(r"\b(Fig(?:ure)?s?\.?|Tables?)\s*([A-Z]?\d+)"
                         r"((?:\s*(?:,|and|&|–|-|to)\s*[A-Z]?\d+)*)", re.I)


FLOAT_RANGE = re.compile(r"(?<![A-Za-z\d])([A-Z]?\d+)\s*(?:–|-|to)\s*([A-Z]?\d+)", re.I)


def float_labels(text):
    """Figures and tables named in text, as ("figure", "1"), ("table", "3")
    or ("figure", "S1"). Ranges ("Figures 1–3") are expanded."""
    out = set()
    for m in FLOAT_LABEL.finditer(text):
        kind = "table" if m.group(1).lower().startswith("table") else "figure"
        labels = m.group(2) + m.group(3)
        for span in FLOAT_RANGE.finditer(labels):
            a, b = span.group(1).upper(), span.group(2).upper()
            pa, pb = a.rstrip("0123456789"), b.rstrip("0123456789")
            pb = pb or pa       # "Figures A1–3" is A1 to A3, not Figures 1 to 3
            x, y = int(a[len(pa):]), int(b.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
            out.update([(kind, f"{pa}{x}"), (kind, f"{pb}{y}")])
            if pa == pb and x < y <= x + 20:
                out.update((kind, f"{pa}{k}") for k in range(x, y + 1))
        out.update((kind, x.upper()) for x in re.findall(r"[A-Z]?\d+", FLOAT_RANGE.sub(" ", labels), re.I))
    return out


def cited_floats(sentences, parts, profile):
    """Figures (and tables) cited by sentences in the kept parts, for the
    kinds listed in include_cited_floats."""
    kinds = set(profile.get("include_cited_floats") or [])
    include = profile.get("include_parts") or []
    if not kinds or not parts:
        return set()
    # A table of contents line ("Figure 1 ........ 17") is not a citation
    return {lab for s, p in zip(sentences, parts) if p in include and not TOC_LEADER.search(s)
            for lab in float_labels(s) if lab[0] in kinds}


TOC_LEADER = re.compile(r"\.{5,}|(\.\s){5,}|…{2,}")


def keep_parts(rows, profile, cited=None):
    """Keep only rows in the parts of the paper listed in the profile
    (include_parts). Rows without a part are kept. cited: figures and tables
    (from cited_floats) whose rows are kept too. dimension_sections: rows
    of a dimension are also kept in sections whose title matches its
    pattern, whatever the part (checking: "Authors' contributions")."""
    include = profile.get("include_parts")
    if not include:
        return rows
    cited = cited or set()
    extra = profile.get("dimension_sections") or {}
    return [r for r in rows if part_kept(r["part"], r["section"], include, cited)
            or (r.get("dimension") in extra
                and rx(extra[r["dimension"]]).search(r.get("section") or ""))]


def part_kept(part, section, include, cited):
    """True if a row in this part and section is kept (see keep_parts)."""
    if not part or part in include:
        return True
    # only the float's own label at the start of its section: "Fig. 3
    # Coding tree (adapted from Figure 1)" is Figure 3, not Figure 1
    own = FLOAT_LABEL.match((section or "").strip())
    return part == "tables_figures" and bool(own) and bool(float_labels(own.group(0)) & cited)


def kept_indices(parts, sections, profile, cited=None):
    """Indices of the sentences whose rows keep_parts would keep, or None
    if all are kept. Used to search only these sentences (for speed)."""
    include = profile.get("include_parts")
    if not include or not parts:
        return None
    sections = sections or [""] * len(parts)
    extra = list((profile.get("dimension_sections") or {}).values())
    return {i for i, (p, s) in enumerate(zip(parts, sections))
            if part_kept(p, s, include, cited or set())
            or any(rx(x).search(s or "") for x in extra)}


def write_csv(rows, stream):
    writer = csv.DictWriter(stream, fieldnames=COLUMNS)
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    # Usage: python src/matcher.py profile.yaml sentences.txt hits.csv  (one sentence per line)
    with open(sys.argv[2], encoding="utf-8-sig") as f:
        lines = [line.strip() for line in f if line.strip()]
    # utf-8-sig: Excel opens the CSV without broken characters
    with open(sys.argv[3], "w", encoding="utf-8-sig", newline="") as out:
        write_csv(search(lines, load_profile(sys.argv[1]), file=sys.argv[2]), out)
