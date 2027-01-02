"""Phrases: a simpler way to write the patterns of a profile.

A profile entry can list phrases instead of (or next to) a regular
expression. They are turned into regular expressions when the profile
is read, so the matching is the same as for a pattern written by hand.

    phrases: ["free code*", "line by line", "screen/screened/screening"]

How a phrase is read:

    word          the word itself; letters, digits and other characters
                  as written ("Atlas.ti", "GRADE-CERQual")
    word*         the word with any ending: cod* = code, codes, coded, coding
    a/b/c         any one of the words: screened/screening
    [word]        the word may be there or not: "[the] full text"
    ...           up to 5 other words in between, within the sentence
                  ("excluded ... quality"); ...2 for up to 2 words
    a space       one or more spaces or hyphens: "line by line" also
                  matches "line-by-line"

A phrase starts and ends at a word edge, so "log" does not match
"blog" or "logging" (write "log*" for those). Case is ignored unless the
entry has case_sensitive: true.

Where phrases can be used in a profile:

    dimensions:      phrases (with pattern, if any), unless_phrases
                     (with unless), near_phrases (with near)
    stages:          phrases (with exact_patterns)
    tool_uses and the lists named in use_vocabularies (checking_stages
                     ...): phrases (with patterns)

Try phrases on a sentence:

    methodtrace phrase "free code*" "line by line" --try "We used free coding."

or all entries of a profile, with the reason for each hit that is not
counted (explain.py):

    methodtrace phrase --profile transparency --try "No funding was received."
"""
import argparse
import copy
import re
import sys

if __package__:
    from .profile_options import use_vocabularies
else:
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from profile_options import use_vocabularies  # noqa: E402

SEPARATOR = r"[\s\-\u2010\u2011\u2013]+"   # spaces, hyphens, dashes (ASCII escapes)
# a word skipped by "...": no hyphen or dash in it, so a word and a
# separator can never take the same characters (a word that may hold a
# hyphen backtracks exponentially on a run of hyphens); "well-known"
# counts as two words
GAP_TAIL = r"[^\s\-\u2010\u2011\u2013.;]+"
GAP_WORD = GAP_TAIL + SEPARATOR
DEFAULT_GAP = 5
GAP = re.compile(r"\.\.\.(\d*)")


class PhraseError(ValueError):
    pass


def _word(text, phrase):
    """One word of a phrase, possibly with "*" at the end."""
    star = text.endswith("*")
    core = text[:-1] if star else text
    if not core or "*" in core:
        raise PhraseError(f"{phrase!r}: '*' goes only at the end of a word ({text!r})")
    return re.escape(core) + (r"\w*" if star else ""), core[0], (core[-1] if not star else "a")


def _token(text, phrase):
    """A word or a set of words "a/b/c": regex, first and last character."""
    parts = text.split("/")
    if any(not w for w in parts):
        raise PhraseError(f"{phrase!r}: empty word in {text!r}")
    words = [_word(w, phrase) for w in parts]
    if len(words) == 1:
        return words[0]
    # all alternatives must agree on the word edges
    first = "a" if all(_is_word(w[1]) for w in words) else "."
    last = "a" if all(_is_word(w[2]) for w in words) else "."
    return "(?:" + "|".join(w[0] for w in words) + ")", first, last


def _is_word(ch):
    return bool(re.match(r"\w", ch))


def to_regex(phrase):
    """The regular expression for one phrase."""
    if not isinstance(phrase, str) or not phrase.strip():
        raise PhraseError(f"empty phrase: {phrase!r}")
    parts = []      # (kind, regex, optional, first, last); kind: word or gap
    for raw in phrase.split():
        m = GAP.fullmatch(raw)
        if m:
            parts.append(("gap", int(m.group(1) or DEFAULT_GAP), False, "", ""))
            continue
        optional = raw.startswith("[") and raw.endswith("]")
        if optional:
            raw = raw[1:-1]
        if not raw or "[" in raw or "]" in raw:
            raise PhraseError(f"{phrase!r}: write an optional word as [word] ({raw!r})")
        regex, first, last = _token(raw, phrase)
        parts.append(("word", regex, optional, first, last))
    words = [p for p in parts if p[0] == "word"]
    if not words or all(p[2] for p in words):
        raise PhraseError(f"{phrase!r}: a phrase needs at least one word that is not optional")
    # a gap must have a word that must be there on both sides: "foo ...
    # [bar]" would only ever match "foo"
    required = [i for i, p in enumerate(parts) if p[0] == "word" and not p[2]]
    if any(p[0] == "gap" and not required[0] < i < required[-1] for i, p in enumerate(parts)):
        raise PhraseError(f"{phrase!r}: '...' goes between two words that must be there")
    # Before the first word that must be there, each part carries the
    # separator after it; from that word on, each part carries the
    # separator before it. So optional words and gaps can stand anywhere,
    # one after another, and never leave a separator of their own behind.
    first = next(i for i, p in enumerate(parts) if p[0] == "word" and not p[2])
    out = []
    for i, (kind, regex, optional, _, _) in enumerate(parts):
        if i < first:
            out.append(f"(?:{GAP_WORD}){{0,{regex}}}?" if kind == "gap"
                       else f"(?:{regex}{SEPARATOR})?")
        elif i == first:
            out.append(regex)
        elif kind == "gap":
            out.append(f"(?:{SEPARATOR}{GAP_TAIL}){{0,{regex}}}?")
        elif optional:
            out.append(f"(?:{SEPARATOR}{regex})?")
        else:
            out.append(SEPARATOR + regex)
    # word edges: before the first word and after the last one; if that
    # word is optional, the first (last) word that must be there decides too
    words = [p for p in parts if p[0] == "word"]
    required = [p for p in words if not p[2]]
    lead = r"\b" if _is_word(words[0][3]) and _is_word(required[0][3]) else ""
    end = r"\b" if _is_word(words[-1][4]) and _is_word(required[-1][4]) else ""
    return lead + "".join(out) + end


def phrases_regex(phrases):
    """One regular expression for a list of phrases (any of them)."""
    if isinstance(phrases, str):
        phrases = [phrases]
    if not phrases:
        # "(?:pattern)|(?:)" would match every sentence
        raise PhraseError("empty list of phrases")
    regexes = [to_regex(p) for p in phrases]
    return regexes[0] if len(regexes) == 1 else "|".join(f"(?:{r})" for r in regexes)


def _phrase_list(phrases):
    """A list of phrases: one phrase as text is a list of one; anything
    else that is not a list of text is refused."""
    if isinstance(phrases, str):
        return [phrases]
    if isinstance(phrases, list) and not phrases:
        # "(?:pattern)|(?:)" would match every sentence
        raise PhraseError("empty list of phrases")
    if not isinstance(phrases, list) or not all(isinstance(p, str) for p in phrases):
        raise PhraseError("phrases must be a phrase or a list of phrases")
    return phrases


def _join(pattern, phrases):
    extra = phrases_regex(_phrase_list(phrases))
    if pattern is not None and not isinstance(pattern, str):
        raise PhraseError(f"a pattern must be text (got {pattern!r})")
    return extra if not pattern else f"(?:{pattern})|(?:{extra})"


def _with_phrases(patterns, phrases, key):
    """The list of patterns with those of the phrases added."""
    if patterns is not None and not isinstance(patterns, list):
        raise PhraseError(f"{key} must be a list")
    return (patterns or []) + [to_regex(p) for p in _phrase_list(phrases)]


def expand_phrases(profile):
    """The profile with every phrase turned into a pattern. The phrase keys
    are removed, so the matcher sees the same keys as before."""
    profile = copy.deepcopy(profile)
    try:
        for dimension, entries in (profile.get("dimensions") or {}).items():
            for entry in entries or []:
                where = f"dimension {dimension}, {entry.get('name', '?')}"
                for key, target in (("phrases", "pattern"), ("unless_phrases", "unless"),
                                    ("near_phrases", "near")):
                    if key in entry:
                        entry[target] = _join(entry.get(target), entry.pop(key))
                if not entry.get("pattern"):
                    raise PhraseError("no pattern and no phrases")
        for stage in profile.get("stages") or []:
            where = f"stage {stage.get('id', '?')}"
            if "phrases" in stage:
                stage["exact_patterns"] = _with_phrases(stage.get("exact_patterns"), stage.pop("phrases"),
                                                        "exact_patterns")
        for entry in profile.get("values") or []:
            where = f"values, {entry.get('name', '?')}"
            if "phrases" in entry:
                entry["pattern"] = _join(entry.get("pattern"), entry.pop("phrases"))
        for vocab in use_vocabularies(profile):
            for use in profile.get(vocab) or []:
                where = f"{vocab}, {use.get('id', '?')}"
                if "phrases" in use:
                    use["patterns"] = _with_phrases(use.get("patterns"), use.pop("phrases"), "patterns")
    except PhraseError as e:
        raise PhraseError(f"{where}: {e}") from None
    return profile


def _tried(args):
    """The text for --profile, one piece per sentence."""
    if __package__:
        from .errors import MethodTraceError
        from .explain import as_text
        from .matcher import load_profile
        from .run import resolve_profile
    else:
        from errors import MethodTraceError
        from explain import as_text
        from matcher import load_profile
        from run import resolve_profile
    try:
        profile = load_profile(resolve_profile(args.profile))
    except MethodTraceError as e:
        sys.exit(str(e))
    return [as_text(profile, x, args.part, args.section) for x in args.sentences]


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Show the regular expression of each phrase, and try it on sentences. With --profile: "
                    "try all entries of a profile on sentences, and say why an entry gives no hit.")
    ap.add_argument("phrase", nargs="*", help='a phrase, e.g. "free code*"')
    ap.add_argument("--try", dest="sentences", action="append", default=[],
                    metavar="SENTENCE", help="a sentence to try the phrases on (repeatable)")
    ap.add_argument("--case-sensitive", action="store_true", help="do not ignore case")
    ap.add_argument("--profile", help="try the entries of this profile (a YAML file or the name of a bundled "
                                      "profile) in place of phrases; needs --try")
    ap.add_argument("--part", default="", help="with --profile: the part of the paper the sentence stands in, e.g. methods")
    ap.add_argument("--section", default="", metavar="TITLE", help="with --profile: the title of its section")
    args = ap.parse_args(argv)
    if bool(args.phrase) == bool(args.profile):
        ap.error("give phrases or --profile, one of them")
    if args.profile and (not args.sentences or args.case_sensitive):
        ap.error("--profile needs --try SENTENCE, and takes the case of letters from the profile")
    if not args.profile and (args.part or args.section):
        ap.error("--part and --section are used with --profile")
    flags = 0 if args.case_sensitive else re.IGNORECASE
    if hasattr(sys.stdout, "reconfigure"):   # a console that cannot show a character
        sys.stdout.reconfigure(errors="backslashreplace")
    if args.profile:
        print("\n".join(_tried(args)))
        return
    for phrase in args.phrase:
        try:
            regex = to_regex(phrase)
        except PhraseError as e:
            sys.exit(f"Not a valid phrase: {e}")
        print(f"{phrase}\n    {regex}")
        for sentence in args.sentences:
            hits = [m.group(0) for m in re.finditer(regex, sentence, flags)]
            print(f"    {'matches' if hits else 'no match'}: {sentence}"
                  + (f"  -> {'; '.join(hits)}" if hits else ""))


if __name__ == "__main__":
    main()
