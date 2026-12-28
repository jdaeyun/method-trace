"""Profile options that change how papers are read and matched: their
names, defaults and checks, in one place.

matcher.load_profile calls check_options on every profile it reads.
The code reads scope rules with scope_rule(profile, key), so a key's
default is written once (SCOPE_RULES). Word lists and patterns
(dimensions, stages, tool_uses ...) are the profile's content and are
not listed here. Standard library only.
"""

# how tables become sentences (run.read_paper, table_grid.cell_units)
TABLE_TEXT = ("rows", "cells")

# PDF reading options a profile can set (`pdf_reading`, true or false).
# On by default (PDF_READING_ON): captionless_tables (tables without a
# caption on their page, found by their rules; pdf_tables.ruled_tables;
# without it only the continued part of a table at the top of a page) and
# heading_numbers (numbered headings chosen for the whole paper;
# pdf_headings.numbered_chain). Off by default:
# reading_order (running text in XY-cut order; pdf_layout.xy_order),
# superscripts (raised digits as superscript digits; pdf_lines.superscript_text),
# link_citations (citations from the PDF's internal links; pdf_links)
PDF_READING = ("captionless_tables", "heading_numbers", "reading_order", "superscripts",
               "link_citations")
PDF_READING_ON = ("captionless_tables", "heading_numbers")

# The parts a sentence can be in (pdf_text / xml_text): for include_parts,
# an entry's parts / not_parts and an item's match.parts
PART_NAMES = ("title", "abstract", "keywords", "introduction", "methods", "results",
              "discussion", "back_matter", "references", "tables_figures", "other", "unknown")

REQUIRED = object()

# scope_rules keys and their defaults (None: not used). REQUIRED keys
# must be in every profile that is matched (matcher.neighbours).
SCOPE_RULES = {
    # how far around a hit context is read
    "lookback_sentences": REQUIRED,
    "lookahead_sentences": REQUIRED,
    "allow_heading_scope": None,
    # clauses
    "clause_delimiters": [],
    "bracket_keeps_clause": False,
    # negation
    "negation_window": None,
    "negation_breaks": None,
    "negation_break_clause": None,
    "bracket_isolates_negation": True,
    "bracket_isolates_negation_dimensions": None,
    # tool uses
    "generic_window": 2,
    "use_coordinators": [],
    "coordination_window": 8,
    "agent_breaks": None,
}


def use_vocabularies(profile):
    """The profile keys of its use word lists: tool_uses and every list
    a dimension names in use_vocabularies (checking_stages ...), each
    once, in that order."""
    names = ["tool_uses"]
    for vocab in (profile.get("use_vocabularies") or {}).values():
        if vocab not in names:
            names.append(vocab)
    return names


def scope_rule(profile, key):
    """The value of scope_rules.key in a profile, or its default."""
    default = SCOPE_RULES[key]
    rules = (profile or {}).get("scope_rules") or {}
    if default is REQUIRED:
        return rules[key]
    return rules.get(key, default)


def reading_option(pdf_reading, name):
    """Whether a PDF reading option is on: the profile's value, else the default."""
    return bool((pdf_reading or {}).get(name, name in PDF_READING_ON))


def check_options(profile):
    """Raise ValueError if the profile's options are not ones the tool
    knows: table_text, pdf_reading, scope_rules keys,
    bracket_isolates_negation_dimensions and the parts / not_parts of
    dimension entries."""
    profile = profile or {}
    if profile.get("table_text", "rows") not in TABLE_TEXT:
        raise ValueError(f"table_text must be {' or '.join(TABLE_TEXT)}")
    reading = profile.get("pdf_reading") or {}
    if not isinstance(reading, dict) or any(k not in PDF_READING or not isinstance(v, bool)
                                            for k, v in reading.items()):
        raise ValueError(f"pdf_reading takes {', '.join(PDF_READING)} (true or false)")
    for dimension, entries in (profile.get("dimensions") or {}).items():
        for entry in entries or []:
            for key in ("parts", "not_parts"):
                value = entry.get(key) if isinstance(entry, dict) else None
                # an empty list would silently mean every part
                if value is not None and (not isinstance(value, list) or not value
                                          or any(p not in PART_NAMES for p in value)):
                    raise ValueError(f"{dimension} / {entry.get('name')}: {key} must be a "
                                     f"non-empty list of part names ({', '.join(PART_NAMES)})")
    rules = profile.get("scope_rules") or {}
    unknown = sorted(set(rules) - set(SCOPE_RULES))
    if unknown:
        raise ValueError(f"scope_rules has unknown keys: {', '.join(unknown)} "
                         f"(known: {', '.join(SCOPE_RULES)})")
    for key in ("lookback_sentences", "lookahead_sentences"):
        if key not in rules:      # (scope_rule names a missing one when it is read)
            continue
        value = rules[key]
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError(f"scope_rules.{key} must be a whole number >= 0 "
                             f"(got {value!r})")
    by_dimension = rules.get("bracket_isolates_negation_dimensions") or {}
    dimensions = set(profile.get("dimensions") or {}) | {"stages"}
    if not isinstance(by_dimension, dict) or any(
            k not in dimensions or not isinstance(v, bool) for k, v in by_dimension.items()):
        raise ValueError("bracket_isolates_negation_dimensions maps dimensions of "
                         "the profile (or stages) to true or false")
