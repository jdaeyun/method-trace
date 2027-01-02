"""List what a change does to tests that are already there.

Usage:
    python tests/compare_tests.py BASE          (a git ref: origin/main)

A test says what the tool should do. When a test fails, the code is
fixed, not the test (docs/architecture/development.md, "Changing a
test"). This script finds every statement of the tests and every case of
cases.yaml that is in BASE and is gone or different now: an expected
value, an input, a condition, a whole check. The browser tests (.js) are
read too, by their statements (js_statements). The scripts that measure
the tool (MEASURES) are read in the same way: a new definition of a
measure moves its numbers as well as a better tool does. New tests,
moved ones, comments, docstrings, names of imports and layout do not
count. A check whose text stays also counts when its input is another
one: the statements that give the names it uses their values are followed
back ("rows = ..." above it is a new statement, or rows is changed in
between), also when the old statement is still there for another check.

Each one found needs a line in tests/CHANGED_TESTS.md, added in the same
change, that begins with its label and gives the reason:

    - `test_xml.py: TeX becomes plain text`: REASON

Exit status 1 if a line is missing or has no reason. On GitHub the list,
with the old and the new text, is also written to the summary of the run,
for the person who decides about the pull request.
"""
import ast
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REASONS = "tests/CHANGED_TESTS.md"
# where the scripts that measure the tool are: all of evaluation/, and the accuracy against the judgements
MEASURES = ("evaluation", "annotation/compare.py")
# not a reason
EMPTY = re.compile(r"^\W*(reason|todo|tbd|fix(ed)? tests?|update[ds]? tests?|\W*)\W*$", re.I)


def text_of(node):
    return ast.unparse(node)


def check_name(node):
    """The name of the check(...) call in a statement, or None."""
    for call in ast.walk(node):
        if isinstance(call, ast.Call) and getattr(call.func, "id", "") == "check" and call.args:
            name = call.args[0]
            return name.value if isinstance(name, ast.Constant) else text_of(name)
    return None


def table_rows(node):
    """The rows of a table of cases (CASES = [(...), (...)]), so that a
    case more is no change of the others; else None."""
    value = getattr(node, "value", None)
    if (isinstance(node, ast.Assign) and isinstance(value, ast.List) and value.elts
            and all(isinstance(e, (ast.Tuple, ast.List, ast.Dict)) for e in value.elts)):
        return value.elts
    return None


def statements(source):
    """[(text, label)] of the innermost statements of a Python file and
    the first lines of those that hold others ("for x in y:"). label: the
    check a statement is or leads to (the next one), else the function it
    is in; a row of a table of cases: its first text."""
    found, rows = [], set()

    def walk(body, where):
        for k, node in enumerate(body):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                continue            # a docstring
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                found.append(("def " + node.name, node.name))
                if isinstance(node, ast.FunctionDef):
                    found.append((f"def {node.name}({text_of(node.args)})", node.name))
                walk(node.body, node.name)
                continue
            inner = [getattr(node, f) for f in ("body", "orelse", "finalbody") if getattr(node, f, None)]
            inner += [h.body for h in getattr(node, "handlers", [])]
            for row in table_rows(node) or []:
                first = next((n.value for n in ast.walk(row) if isinstance(n, ast.Constant)
                              and isinstance(n.value, str)), text_of(row))
                rows.add(len(found))
                found.append((f"{text_of(node.targets[0])}: {text_of(row)}", first))
            if table_rows(node):
                continue
            if not inner:
                found.append((text_of(node), check_name(node) or where))
                continue
            for part in ("test", "target", "iter", "items"):
                value = getattr(node, part, None)
                for v in value if isinstance(value, list) else [value] if value is not None else []:
                    found.append((f"{type(node).__name__.lower()} {part}: {text_of(v)}", where))
            for h in getattr(node, "handlers", []):
                found.append(("except " + (text_of(h.type) if h.type else ""), where))
            for part in inner:
                walk(part, where)
    walk(ast.parse(source).body, None)
    # a statement before a check belongs to it
    label, out = "how the cases are judged", []
    for k in reversed(range(len(found))):
        text, own = found[k]
        if k not in rows:
            label = own or label
        out.append((text, own if k in rows else label))
    return out[::-1]


# methods that add to what a value holds already; others ("write_text") put something new
ADDS = {"add", "append", "extend", "insert", "pop", "remove", "reverse", "setdefault", "sort", "update"}


def reads(node):
    """The names a statement uses, without those of its own comprehensions."""
    names = [n for n in ast.walk(node) if isinstance(n, ast.Name)]
    own = {n.id for c in ast.walk(node) if isinstance(c, ast.comprehension)
           for n in ast.walk(c.target) if isinstance(n, ast.Name)}
    own |= {a.arg for f in ast.walk(node) if isinstance(f, ast.Lambda) for a in ast.walk(f.args)
            if isinstance(a, ast.arg)}
    return {n.id for n in names if isinstance(n.ctx, ast.Load)} - own


def base_of(node):
    """The name whose value x.y, x[y] or x is a part of, or None."""
    while isinstance(node, (ast.Attribute, ast.Subscript, ast.Starred)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def inputs(source):
    """[(text, label, key, statements)] of the statements with a check.
    statements: those that gave the names it uses their values, directly
    or through other names; key: the same for the same statements in the
    same order. A function called uses the names of the file that it
    reads; its own text is compared by statements()."""
    out, functions = [], {}
    nothing = ("", frozenset())

    def value(text, names, now):
        """(key, statements) of a statement that uses these names."""
        used, todo = set(), list(names)
        while todo:
            name = todo.pop()
            if name not in used:
                used.add(name)
                todo += functions.get(name, ())
        parts = [now[n] for n in sorted(used) if n in now]
        key = hashlib.sha256("\0".join([text] + [k for k, _ in parts]).encode()).hexdigest()
        return key, frozenset([text]).union(*[s for _, s in parts])

    def store(target, text, names, now):
        for n in ast.walk(target):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                now[n.id], first[n.id] = (value(text, names, now),) * 2
        for part in target.elts if isinstance(target, (ast.Tuple, ast.List)) else [target]:
            name = base_of(part)
            if name and not isinstance(part, ast.Name):         # x[k] = ...: x and what it was
                now[name] = value(text, names | {name}, now)

    first = {}          # the values names had when they were given, before calls changed them

    def walk(body, now, where):
        for node in body:
            if isinstance(node, ast.FunctionDef):
                own = {a.arg for a in ast.walk(node.args) if isinstance(a, ast.arg)}
                own |= {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
                functions[node.name] = reads(node) - own
                now.pop(node.name, None)        # no longer a variable of this name
                walk(node.body, {}, node.name)
                continue
            inner = [getattr(node, f) for f in ("body", "orelse", "finalbody") if getattr(node, f, None)]
            handlers = getattr(node, "handlers", [])
            if inner:
                if isinstance(node, ast.For):
                    store(node.target, f"for {text_of(node.target)} in {text_of(node.iter)}", reads(node.iter), now)
                for item in getattr(node, "items", []):
                    if item.optional_vars is not None:
                        store(item.optional_vars, "with " + text_of(item), reads(item.context_expr), now)
                for part in inner:
                    walk(part, now, where)
                for h in handlers:
                    if h.name:          # the error of what was tried
                        tried = [n for part in node.body for n in reads(part)]
                        now[h.name] = first[h.name] = value(
                            "\n".join(["except " + text_of(h.type)] + [text_of(n) for n in node.body]), tried, now)
                    walk(h.body, now, where)
                continue
            text, names = text_of(node), reads(node)
            if check_name(node):
                out.append((text, check_name(node) or where, *value(text, names, now)))
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                    store(target, text, names, now)
            elif isinstance(node, ast.AugAssign):
                store(node.target, text, names | {base_of(node.target)}, now)
            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and not check_name(node):
                # a call may change its object or its first argument (write_pdf(path, lines)), but
                # not a constant; the last such call counts
                call = node.value
                for part in [call.func] + call.args[:1]:
                    name = base_of(part)
                    if name is None or name.isupper() or (part is call.func and name not in now):
                        continue
                    if part is call.func and getattr(part, "attr", "") in ADDS:
                        now[name] = value(text, names, now)
                    else:
                        now[name] = value(text, names, dict(now, **{name: first.get(name, nothing)}))
    walk(ast.parse(source).body, {}, None)
    return out


def cases(source):
    """[(text, label)] of the cases of cases.yaml."""
    data = yaml.safe_load(source) or []
    return [(json.dumps(c, ensure_ascii=False, sort_keys=True),
             " ".join(c["s"]) if isinstance(c, dict) and "s" in c else str(c)[:80]) for c in data]


JS_TOKEN = re.compile(r"""(?P<gap>\s+|//[^\n]*|/\*.*?\*/)|(?P<text>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
    |(?P<word>[\w$]+)|(?P<sign>=>|\+\+|--|[=!]==?|[-+*/%]=|&&|\|\||.)""", re.S | re.X)
JS_REGEX = re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\[\n])+/\w*")
JS_OPEN, JS_CLOSE = {"(", "[", "{"}, {")", "]", "}"}


def template_end(source, at):
    """Where the template string that starts at this place ends, over each
    ${...} with what is in it."""
    at += 1
    while source[at] != "`":
        if source.startswith("${", at):
            at = js_piece(source, at + 2, True)[1]
        else:
            at += 2 if source[at] == "\\" else 1
    return at


def js_tokens(source):
    """The tokens of a JavaScript file, without comments and spaces. A
    string, a regular expression and a template string are one token."""
    return js_piece(source, 0, False)[0]


def js_piece(source, at, inside):
    """(tokens, the place after them) from a place to the end; inside: to
    the "}" that closes the ${ before this place."""
    out, depth = [], 0
    while at < len(source):
        if source[at] == "`":
            end = template_end(source, at)
            out.append(source[at:end + 1])
            at = end + 1
            continue
        if inside and source[at] in "{}":
            depth += 1 if source[at] == "{" else -1
            if depth < 0:
                return out, at + 1
        # a "/" after a value divides; else it starts a regular expression
        if source[at] == "/" and source[at:at + 2] not in ("//", "/*") and not (
                out and (re.fullmatch(r"[\w$]+|[)\]}]|\+\+|--", out[-1]) or out[-1][0] in "\"'`")
                and out[-1] not in ("return", "typeof", "case")):
            m = JS_REGEX.match(source, at) or JS_TOKEN.match(source, at)
        else:
            m = JS_TOKEN.match(source, at)
        if m.lastgroup != "gap":
            out.append(m.group())
        at = m.end()
    return out, at


def js_checks(source):
    """[(name, condition)] of the check(...) calls of a JavaScript file, each
    a list of tokens."""
    tokens, out = js_tokens(source), []
    for k in range(len(tokens) - 1):
        if tokens[k] != "check" or tokens[k + 1] != "(" or k and tokens[k - 1] == ".":     # page.check("#box")
            continue
        parts, depth = [[]], 0
        for t in tokens[k + 2:]:
            if t in JS_CLOSE and not depth:
                break
            depth += (t in JS_OPEN) - (t in JS_CLOSE)
            if t == "," and not depth:
                parts.append([])
            else:
                parts[-1].append(t)
        out.append((parts + [[]])[:2])
    return out


def js_statements(source):
    """[(text, label)] of the statements of a JavaScript file: what stands
    between ";", "{" and "}" outside of round and square brackets, so that a
    check with all it holds is one. Labels as for statements()."""
    found, now, depth = [], [], 0
    for t in js_tokens(source) + [";"]:
        depth += (t in ("(", "[")) - (t in (")", "]"))
        if depth or t not in (";", "{", "}"):
            now.append(t)
        elif now:
            found.append(" ".join(now))
            now = []
    label, out = "the end of the file", []
    for text in reversed(found):
        m = re.match(r"(?:await )?check \( (.*)", text, re.S)
        if m:
            name = js_checks(text)[0][0]
            label = name[0][1:-1] if len(name) == 1 and name[0][0] in "\"'`" else " ".join(name)
        out.append((text, label))
    return out[::-1]


def read(path, source):
    if path.endswith(".js"):
        return js_statements(source)
    return cases(source) if path.endswith(".yaml") else statements(source)


def in_order(before, after):
    """The places in before of the longest row of texts that stand in both
    lists in the same order."""
    size = [[0] * (len(after) + 1) for _ in range(len(before) + 1)]
    for i in range(len(before) - 1, -1, -1):
        for j in range(len(after) - 1, -1, -1):
            size[i][j] = (size[i + 1][j + 1] + 1 if before[i] == after[j]
                          else max(size[i + 1][j], size[i][j + 1]))
    out, i, j = set(), 0, 0
    while i < len(before) and j < len(after):
        if before[i] == after[j]:
            out.add(i)
            i, j = i + 1, j + 1
        elif size[i + 1][j] >= size[i][j + 1]:
            i += 1
        else:
            j += 1
    return out


def changed(path, old, new):
    """{label: (gone, added)}: statements of old that new does not have,
    by label, with the statements that are new under the same label."""
    before, after = read(path, old), read(path, new) if new else []
    left = Counter(t for t, _ in after)
    gone = {}
    for text, label in before:
        if left[text] > 0:
            left[text] -= 1
        else:
            gone.setdefault(label, []).append(text)
    extra = [(t, lab) for t, lab in after if left[t] > 0]
    out = {}
    for label, texts in gone.items():
        added = [t for t, lab in extra if lab == label]
        if not added:        # renamed: the new statement most like it
            added = difflib.get_close_matches(texts[-1], [t for t, _ in extra], n=1, cutoff=0.5)
        out[label] = (texts, added)
    if new and path.endswith(".js"):
        # the steps of a browser test follow each other: one at another place is a change too
        kept, missing = in_order([t for t, _ in before], [t for t, _ in after]), Counter(t for texts in gone.values() for t in texts)
        for k, (text, label) in enumerate(before):
            if k in kept:
                continue
            if missing[text] > 0:       # gone, and in the list above
                missing[text] -= 1
                continue
            texts, added = out.setdefault(label, ([], []))
            texts.append(text)
            added.append(text + "    (at another place)")
    if not new or not path.endswith(".py"):
        return out
    # checks with the same text and another input
    gone = Counter(t for texts, _ in out.values() for t in texts)
    now = {}
    for text, _, key, given in inputs(new):
        now.setdefault(text, []).append((key, given))
    rest = []
    for text, label, key, given in inputs(old):
        # the unchanged ones first, so that a changed one does not take their pair
        match = next((k for k, (other, _) in enumerate(now.get(text, [])) if other == key), None)
        if match is None:
            rest.append((text, label, given))
        else:
            now[text].pop(match)
    for text, label, given in rest:
        # none left: the check itself is changed; or it is in the list by the statement that is changed
        if not now.get(text) or any(gone[t] for t in given):
            continue
        given_now = now[text].pop(0)[1]
        texts, added = out.setdefault(label, ([], []))
        texts += sorted(given - given_now) or [text]
        added += sorted(given_now - given) or [text + "    (its input: the same statements in another order)"]
    return out


def reasons(old, new):
    """{label: reason} of the lines added to CHANGED_TESTS.md."""
    def split(text):        # without the empty line before a heading, which a release puts between them
        return [entry.strip() for entry in re.split(r"(?m)^(?=[-#])", text)]
    out, entries = {}, split(new or "")
    was = Counter(split(old or ""))
    for entry in entries:
        m = re.match(r"- `(.+?)`:(.*)", entry, re.S)
        if was[entry] > 0:
            was[entry] -= 1
        elif m:
            out[m.group(1)] = " ".join(m.group(2).split())
    return out


def label_of(path, label):
    """One line, without the marks that the list itself uses."""
    return f"{Path(path).name}: {' '.join(label.replace('`', chr(39)).split())}"


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    base = sys.argv[1]

    def git(*args):
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                              encoding="utf-8", check=True).stdout
    paths = [p for p in git("ls-tree", "-r", "--name-only", base, "--", "tests", *MEASURES).splitlines()
             if re.fullmatch(r"tests/\w+\.(py|yaml|js)|(evaluation|annotation)/.*\.py", p)]
    has_list = git("ls-tree", "--name-only", base, "--", REASONS).strip()
    given = reasons(git("show", f"{base}:{REASONS}") if has_list else "",
                    (ROOT / REASONS).read_text(encoding="utf-8") if (ROOT / REASONS).exists() else "")
    lines, missing = [], []
    for path in paths:
        file = ROOT / path
        new = file.read_text(encoding="utf-8") if file.exists() else ""
        for label, (gone, added) in changed(path, git("show", f"{base}:{path}"), new).items():
            name = label_of(path, label)
            reason = given.get(name, "")
            if EMPTY.match(reason):
                missing.append(name)
                reason = "**no reason given**"
            lines += [f"- `{name}`: {reason}", "", "  ```diff"]
            lines += ["  - " + x for t in gone for x in t.splitlines()]
            lines += ["  + " + x for t in added for x in t.splitlines()] + ["  ```", ""]
    head = f"Tests and measures of {base} that this change alters: {sum(x.startswith('- `') for x in lines)}"
    print("\n".join([head, ""] + lines))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n".join(["## " + head, ""] + lines) + "\n")
    if missing:
        print(f"{len(missing)} without a reason in {REASONS}. If a test failed, fix the code and leave "
              "the test; if the behaviour was changed on purpose or the test was wrong, add:")
        print("\n".join(f"- `{name}`: " for name in missing))
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
