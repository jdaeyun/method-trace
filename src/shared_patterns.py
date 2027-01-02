"""Patterns written as a list, and pieces that several patterns share.

A long regular expression can be written as a list of its alternatives, one
on a line, each with a comment above it. And a piece that stands in several
patterns can be written once, under `shared_patterns`, and named in them:

    shared_patterns:
      on_request: '\\bon\\s+request\\b'
      repositories: [Dryad, Zenodo, figshare]

    dimensions:
      data:
        - name: Data shared
          pattern: '\\bdata\\b.*\\b({{repositories}})\\b'
          unless:
            # "data are available on request"
            - '{{on_request}}'
            # "no data were made"
            - '\\bno\\s+data\\b'

This is for the eye only: when the profile is read, a list becomes one pattern
with "|" between its members, {{name}} becomes the piece, and the matcher sees
the same pattern as one written in one line. A piece can be a pattern or a list,
and can name other pieces.

A piece with several alternatives means "any of them" only where nothing else
touches it: as a pattern or a member of a list, or in brackets of its own, as
above. Elsewhere ("data {{repositories}}") it would be read as "data Dryad" or
"Zenodo" or "figshare", so it is refused.

Lists can be used for every key that holds one pattern; where a profile has a
list of patterns already (stages, tool_uses), its members can name pieces.
"""
import copy
import re

if __package__:
    from .profile_options import ENTRY_PATTERNS, PROFILE_PATTERNS, SCOPE_PATTERNS, use_vocabularies
else:
    from profile_options import ENTRY_PATTERNS, PROFILE_PATTERNS, SCOPE_PATTERNS, use_vocabularies

SHARED = "shared_patterns"
NAME = re.compile(r"\{\{([A-Za-z_]\w*)\}\}")
# what may stand before and after a piece with alternatives: a bracket that
# opens, "|" or the start; a bracket that closes, "|" or the end
OPENS = re.compile(r"(?:^|(?<!\\)\||(?<!\\)\((?:\?(?::|=|!|<=|<!|P<\w+>|[a-z]*(?:-[a-z]+)?:))?)$")
CLOSES = re.compile(r"$|\)|\|")


def outside_classes(pattern):
    """(place, character) of a pattern, without what is escaped and without the
    character classes."""
    opened, escape = None, False        # opened: where the class began
    for i, ch in enumerate(pattern):
        if escape:
            escape = False
        elif ch == "\\":
            escape = True
        elif opened is not None:
            # a "]" that comes first is a member: "[]a]", "[^]a]"
            if ch == "]" and pattern[opened + 1:i] not in ("", "^"):
                opened = None
        elif ch == "[":
            opened = i
        else:
            yield i, ch


def top_level(pattern):
    """Where "|" stands outside groups and character classes."""
    out, depth = [], 0
    for i, ch in outside_classes(pattern):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "|" and depth == 0:
            out.append(i)
    return out


def one_pattern(value, pieces, inside=()):
    """A pattern, or a list of alternatives, as one pattern. inside: the
    names of the pieces that are being put in."""
    if isinstance(value, list):
        if not value:
            raise ValueError("an empty list of patterns")
        for member in value:
            if not isinstance(member, str) or not member:
                raise ValueError(f"a list of patterns must hold text (got {member!r})")
        return "|".join(one_pattern(member, pieces, inside) for member in value)
    if not isinstance(value, str):
        raise ValueError(f"must be text or a list (got {value!r})")

    def piece(m):
        name = m.group(1)
        if name not in pieces:
            raise ValueError(f"{{{{{name}}}}} is not in {SHARED}"
                             + (f" (there are: {', '.join(pieces)})" if pieces else ""))
        if name in inside:
            raise ValueError(f"{SHARED}, {name}: names itself")
        text = one_pattern(pieces[name], pieces, inside + (name,))
        after = value[m.end():]
        if after.startswith(("*", "+", "?", "{")) and not NAME.match(after):
            raise ValueError(f"{{{{{name}}}}} is followed by {after[0]!r}: put it in brackets, ({{{{{name}}}}})")
        if top_level(text) and not (OPENS.search(value[:m.start()]) and CLOSES.match(value, m.end())):
            raise ValueError(f"{{{{{name}}}}} has several alternatives: put it in brackets, ({{{{{name}}}}})")
        return text

    if re.search(r"(?<!\\)\{\{", NAME.sub("", value)):
        raise ValueError("\"{{\" begins the name of a shared pattern: {{name}}, with no spaces")
    return NAME.sub(piece, value)


def join_patterns(profile):
    """The profile with every list of alternatives and every named piece put
    together, and without shared_patterns. What is wrong is a ValueError that
    names the place."""
    pieces = profile.get(SHARED)
    if pieces is not None and (not isinstance(pieces, dict) or not all(
            isinstance(name, str) and NAME.fullmatch("{{" + name + "}}") for name in pieces)):
        raise ValueError(f"{SHARED} must be a mapping (name: pattern), with names of letters, digits and _")
    pieces = pieces or {}
    profile = copy.deepcopy(profile)
    profile.pop(SHARED, None)

    def given(holder, key):         # (an empty list is refused, not left out)
        return holder.get(key) not in (None, "")

    def join(where, holder, key):
        if not isinstance(holder[key], (str, list)):
            return              # (refused with the patterns: profile_options.patterns)
        try:
            holder[key] = one_pattern(holder[key], pieces)
        except ValueError as e:
            raise ValueError(f"{where}: {e}") from None

    def each(where, patterns):      # a list of patterns stays a list
        for n, _ in enumerate(patterns if isinstance(patterns, list) else []):
            if isinstance(patterns[n], str):
                join(where, patterns, n)

    for name in pieces:             # also one that no pattern names
        try:
            one_pattern(pieces[name], pieces, (name,))
        except ValueError as e:
            raise ValueError(str(e) if str(e).startswith(SHARED) else f"{SHARED}, {name}: {e}") from None
    for key in PROFILE_PATTERNS:
        if given(profile, key):
            join(key, profile, key)
    for name in profile.get("dimension_sections") or {}:
        join(f"dimension_sections, {name}", profile["dimension_sections"], name)
    rules = profile.get("scope_rules") or {}
    for key in SCOPE_PATTERNS:
        if given(rules, key):
            join(f"scope_rules.{key}", rules, key)
    for name, entries in (profile.get("dimensions") or {}).items():
        for entry in entries or []:
            where = f"dimension {name}, {entry['name']}: "
            for key in ENTRY_PATTERNS:
                # (an empty `pattern` is refused with the phrases beside it: phrases.expand_phrases)
                if given(entry, key) and (key, entry[key]) != ("pattern", []):
                    join(where + key, entry, key)
            if isinstance(entry.get("unless_list"), dict) and given(entry["unless_list"], "pattern"):
                join(where + "unless_list", entry["unless_list"], "pattern")
    for entry in profile.get("values") or []:
        if given(entry, "pattern"):
            join(f"values, {entry['name']}: pattern", entry, "pattern")
    for stage in profile.get("stages") or []:
        for key in ("exact_patterns", "ordinal_patterns"):
            each(f"stage {stage['id']}: {key}", stage.get(key))
    for vocab in use_vocabularies(profile):
        for use in profile.get(vocab) or []:
            where = f"{vocab}, {use['id']}: "
            each(where + "patterns", use.get("patterns"))
            for key in ("object_lead", "object_stop"):
                if given(use, key):
                    join(where + key, use, key)
    return profile
