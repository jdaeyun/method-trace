"""Profile options that change how papers are read and matched: their
names, defaults and checks, in one place.

matcher.load_profile calls check_shape and check_options on every
profile it reads, and tries every pattern (patterns).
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
# parts whose reading makes a profile read more than the Methods
READ_WHOLE = {"abstract", "introduction", "results", "discussion", "back_matter"}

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


# keys of a profile whose value maps names to something
MAPPINGS = ("dimensions", "scope_rules", "use_vocabularies", "dimension_sections")
# keys with one pattern, of the profile and of an entry of a dimension
PROFILE_PATTERNS = ("negation_pattern", "negation_following_only", "negation_after_needs",
                    "ordinal_context", "ordinal_unless", "tool_definition_pattern")
ENTRY_PATTERNS = ("pattern", "unless", "near", "sections", "not_sections", "reference_pattern",
                  "pattern_if_listed", "supplement_pattern")


# keys with one pattern, of scope_rules
SCOPE_PATTERNS = ("agent_breaks", "negation_break_clause")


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


def check_shape(profile):
    """Raise ValueError if the profile is not built as the code reads it:
    mappings and lists where they belong, a name or id for each entry, and
    the keys that matching always needs."""
    if not isinstance(profile, dict):
        raise ValueError("a profile must be a mapping (key: value)")
    for key in MAPPINGS:
        if profile.get(key) is not None and not isinstance(profile[key], dict):
            raise ValueError(f"{key} must be a mapping (key: value)")
    lists = [(name, entries, "name") for name, entries in (profile.get("dimensions") or {}).items()]
    lists += [(key, profile.get(key), "id") for key in ("stages", *use_vocabularies(profile))]
    lists.append(("values", profile.get("values"), "name"))
    for where, entries, named in lists:
        if entries is not None and not isinstance(entries, list):
            raise ValueError(f"{where} must be a list of entries")
        for n, entry in enumerate(entries or [], 1):
            if not isinstance(entry, dict) or not entry.get(named):
                raise ValueError(f"{where}, entry {n}: must be a mapping with {named}")
    missing = [key for key in ("dimensions", "negation_pattern") if not profile.get(key)]
    missing += [f"scope_rules.{key}" for key, default in SCOPE_RULES.items()
                if default is REQUIRED and key not in (profile.get("scope_rules") or {})]
    if any(s.get("ordinal_patterns") for s in profile.get("stages") or []) and not profile.get("ordinal_context"):
        missing.append("ordinal_context (for the ordinal_patterns of stages)")
    if missing:
        raise ValueError(f"the profile has no {', '.join(missing)}")


def patterns(profile):
    """(where, pattern, case_sensitive) of every regular expression in a
    profile whose phrases are expanded, for checking them when it is loaded."""
    def listed(where, values):
        if values is not None and not isinstance(values, list):
            raise ValueError(f"{where} must be a list")
        return [(where, p, False) for p in values or []]

    out = [(key, profile[key], False) for key in PROFILE_PATTERNS if profile.get(key)]
    out += [(f"dimension_sections, {name}", p, False)
            for name, p in (profile.get("dimension_sections") or {}).items()]
    for key in SCOPE_PATTERNS:
        if scope_rule(profile, key):
            out.append((f"scope_rules.{key}", scope_rule(profile, key), False))
    for key in ("clause_delimiters", "negation_breaks", "use_coordinators"):
        found = listed(f"scope_rules.{key}", scope_rule(profile, key))
        out += found if key == "use_coordinators" else []       # (the others are plain text)
    for name, entries in (profile.get("dimensions") or {}).items():
        for entry in entries or []:
            where = f"dimension {name}, {entry['name']}: "
            out += [(where + key, entry[key], bool(entry.get("case_sensitive")))
                    for key in ENTRY_PATTERNS if entry.get(key)]
            rule = entry.get("unless_list")
            if rule:
                if not isinstance(rule, dict) or not rule.get("pattern"):
                    raise ValueError(where + "unless_list must be a mapping with pattern")
                out.append((where + "unless_list", rule["pattern"], False))
    for stage in profile.get("stages") or []:
        for key in ("exact_patterns", "ordinal_patterns"):
            out += listed(f"stage {stage['id']}: {key}", stage.get(key))
    for vocab in use_vocabularies(profile):
        for use in profile.get(vocab) or []:
            where = f"{vocab}, {use['id']}: "
            if not use.get("patterns"):
                raise ValueError(where + "no patterns and no phrases")
            out += listed(where + "patterns", use["patterns"])
            out += [(where + key, use[key], False) for key in ("object_lead", "object_stop") if use.get(key)]
    return out


def reads_only_methods(profile):
    """Whether the profile keeps hits from the Methods and from no other
    part of the text: without a Methods heading in the paper only the text
    before the first heading is left."""
    include = set(profile.get("include_parts") or [])
    return "methods" in include and not include & READ_WHOLE


def check_parts(entry, where):
    """Raise ValueError if the entry's parts or not_parts is not a list of part names."""
    for key in ("parts", "not_parts"):
        value = entry.get(key) if isinstance(entry, dict) else None
        # an empty list would silently mean every part
        if value is not None and (not isinstance(value, list) or not value
                                  or any(p not in PART_NAMES for p in value)):
            raise ValueError(f"{where} / {entry.get('name')}: {key} must be a "
                             f"non-empty list of part names ({', '.join(PART_NAMES)})")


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
            check_parts(entry, dimension)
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
