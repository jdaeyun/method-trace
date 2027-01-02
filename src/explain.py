"""Why the entries of a profile find, or do not find, one sentence
(`methodtrace phrase --profile NAME --try SENTENCE`).

Every entry whose pattern is in the sentence is shown, also one that gives
no hit, with the condition that stops it. What counts as a hit is what
matcher.search says; the conditions are asked with its own functions.
"""
if __package__:
    from .matcher import (clauses, excluded, in_list, in_parts, in_scope, kept_indices, near_ok, negation_word, rx,
                          scope_rule, search)
    from .paper import Paper
else:
    from matcher import (clauses, excluded, in_list, in_parts, in_scope, kept_indices, near_ok, negation_word, rx,
                         scope_rule, search)
    from paper import Paper


SHOWN = 3       # so many different matches of an entry are written out


def _stopped(item, paper, profile, section):
    """The conditions of an entry that keep it from giving a hit, as text."""
    sent, out = paper.texts[0], []
    if not in_parts(item, paper, 0):
        out.append(f"not looked for in the part {paper.parts[0]}")
    elif not in_scope(paper, 0, item, section):
        out.append("only in some sections, and this is none of them (sections / not_sections)" if section
                   else "only in sections with certain titles (sections); give --section")
    if excluded(item, sent):
        found = item.get("unless") and rx(item["unless"]).search(sent)
        if found:
            out.append(f'left out by "{found.group(0)}" (unless)')
        if in_list(item, sent):
            out.append("left out as a name in a list (unless_list)")
    if not near_ok(item, paper.texts, 0, profile, paper.blocks, paper.headings, section):
        out.append("a word that must stand near is missing (near; in a paper the sentences around it count too)")
    return out


def explain(profile, sentence, part="", section=""):
    """One dict for each match of an entry in the sentence: dimension, item, match,
    hit (whether it gives one), negation (the word that negates it, or ""),
    why (the conditions that stop it, a list of texts)."""
    paper = Paper([sentence], sections=[section], parts=[part] if part else None)
    spans = clauses(sentence, scope_rule(profile, "clause_delimiters"), bool(scope_rule(profile, "bracket_keeps_clause")))
    rows = {(r["dimension"], r["item"]): r for r in search(paper, profile)}
    dropped = [] if kept_indices(paper.parts, paper.sections, profile) in (None, {0}) else [
        f"the profile keeps no hits from the part {part} (include_parts)"]
    out, seen = [], set()

    def add(dimension, name, m, item, why):
        if (dimension, name, m.span(), not why) in seen:    # an item listed twice
            return
        seen.add((dimension, name, m.span(), not why))
        word = "" if item.get("ignore_negation") else negation_word(sentence, spans, m.start(), m.end(), profile, dimension)
        out.append(dict(dimension=dimension, item=name, match=m.group(0), hit=not why, negation=word, why=why))

    for stage in profile.get("stages", []):
        name = stage.get("name", stage["id"])
        row = rows.get(("stages", name))
        for m in [m for p in stage.get("exact_patterns", []) + stage.get("ordinal_patterns", []) for m in rx(p).finditer(sentence)]:
            counts = row and m.group(0) in row["match"].split("; ")
            add("stages", name, m, {}, dropped if counts else [
                "a number word alone, without a word for a stage (ordinal_patterns)" if profile.get("stages_as_items")
                else "says where in the method a hit stands, and is no hit itself"])
    for dimension, items in profile["dimensions"].items():
        for item in items:
            flag = item.get("case_sensitive", False)
            found = list(rx(item["pattern"], flag).finditer(sentence))
            listed = not found and item.get("pattern_if_listed")
            if listed:
                found = list(rx(listed, flag).finditer(sentence))
            why = _stopped(item, paper, profile, section)
            if listed:
                why.append("counts only if the work is in the paper's reference list (pattern_if_listed)")
            if not why and (dimension, item["name"]) not in rows:
                why = ["the sentence says what a tool is, not that it was used (tool_definition_pattern)"]
            for m in found:
                add(dimension, item["name"], m, item, why + dropped)
    return out


def as_text(profile, sentence, part="", section=""):
    """explain() for the screen."""
    place = ", ".join(x for x in (part and f"part {part}", section and f'section "{section}"') if x)
    lines = [sentence + (f"  ({place})" if place else "")]
    found = {}              # the matches of an entry with the same outcome make one line
    for x in explain(profile, sentence, part, section):
        found.setdefault((not x["hit"], x["dimension"], x["item"], "; ".join(x["why"]), x["hit"] and x["negation"]), []).append(x["match"])
    for (no_hit, dimension, item, why, negation), matches in sorted(found.items(), key=lambda kv: kv[0][0]):
        matches = list(dict.fromkeys(matches))
        # (the pattern of an entry for whole sections is any letter)
        shown = ("any text" if max(map(len, matches)) == 1 else
                 "; ".join(f'"{m}"' for m in matches[:SHOWN]) + (" ..." if len(matches) > SHOWN else ""))
        said = f"no hit: {why}" if no_hit else f'hit, negated by "{negation}"' if negation else "hit"
        lines.append(f"    {dimension} > {item}: {shown} - {said}")
    return "\n".join(lines if found else lines + ["    no entry of the profile matches"])
