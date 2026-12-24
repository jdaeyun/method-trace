"""List what a change does to tests that are already there.

Usage:
    python tests/compare_tests.py BASE          (a git ref: origin/main)

A test says what the tool should do. When a test fails, the code is
fixed, not the test (docs/architecture/development.md, "Changing a
test"). This script finds every statement of the tests and every case of
cases.yaml that is in BASE and is gone or different now: an expected
value, an input, a condition, a whole check. The scripts that measure
the tool (MEASURES) are read in the same way: a new definition of a
measure moves its numbers as well as a better tool does. New tests,
moved ones, comments, docstrings, names of imports and layout do not
count.

Each one found needs a line in tests/CHANGED_TESTS.md, added in the same
change, that begins with its label and gives the reason:

    - `test_xml.py: TeX becomes plain text`: REASON

Exit status 1 if a line is missing or has no reason. On GitHub the list,
with the old and the new text, is also written to the summary of the run,
for the person who decides about the pull request.
"""
import ast
import difflib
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
MEASURES = ("evaluation/structure_vs_xml.py", "evaluation/tables_vs_xml.py",
            "evaluation/pdf_vs_xml.py", "annotation/compare.py")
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


def cases(source):
    """[(text, label)] of the cases of cases.yaml."""
    data = yaml.safe_load(source) or []
    return [(json.dumps(c, ensure_ascii=False, sort_keys=True),
             " ".join(c["s"]) if isinstance(c, dict) and "s" in c else str(c)[:80]) for c in data]


def read(path, source):
    return cases(source) if path.endswith(".yaml") else statements(source)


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
    return out


def reasons(old, new):
    """{label: reason} of the lines added to CHANGED_TESTS.md."""
    known, out = Counter((old or "").splitlines()), {}
    entries = re.split(r"(?m)^(?=[-#])", new or "")
    was = Counter(re.split(r"(?m)^(?=[-#])", old or "")) if known else Counter()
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
             if p in MEASURES or re.fullmatch(r"tests/(\w+\.py|\w+\.yaml)", p)]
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
