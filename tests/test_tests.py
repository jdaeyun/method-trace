"""Tests about the tests: a check accepts one result only, and
compare_tests.py finds what a change does to the tests."""
import ast
import contextlib
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare_tests as ct  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def either(node):
    """Whether a condition accepts one thing or another (A or B)."""
    if isinstance(node, ast.BoolOp):
        return isinstance(node.op, ast.Or) or any(either(v) for v in node.values)
    return isinstance(node, ast.UnaryOp) and either(node.operand)


def weak(source):
    """Checks that cannot fail, or that accept two results: [(line, why)].
    check(name, True) is right in an except block (the error is what is
    expected), when check(name, False) ends the try block."""
    tree, out = ast.parse(source), []
    expected = {id(n) for h in ast.walk(tree) if isinstance(h, ast.ExceptHandler) for n in ast.walk(h)}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and getattr(node.func, "id", "") == "check"
                and len(node.args) > 1):
            continue
        ok = node.args[1]
        if either(ok):
            out.append((node.lineno, "accepts one thing or another"))
        if isinstance(ok, ast.Constant) and ok.value and id(node) not in expected:
            out.append((node.lineno, "cannot fail"))
    return out


check("weak checks are found", weak('check("a", x == 1 or x == 2)\ncheck("b", True)\ncheck("c", x == 1)\n'
                                    'try:\n    f()\n    check("d", False)\nexcept ValueError:\n    check("d", True)\n')
      == [(1, "accepts one thing or another"), (2, "cannot fail")])
for path in sorted(HERE.glob("test_*.py")):
    source = path.read_text(encoding="utf-8")
    found = weak(source)
    check(f"{path.name}: every check can fail and accepts one result", not found, found)
    # what stands after the exit would never run
    exits = [line for line in source.splitlines() if line.startswith("sys.exit(")]
    last = source.rstrip().splitlines()[-1]
    check(f"{path.name}: ends with its one exit, 1 when a check failed",
          exits == [last] and last in ("sys.exit(0 if all(checks) else 1)",
                                       "sys.exit(1 if failed else 0)"), (exits, last))

# compare_tests.py on made-up tests
OLD = '''"""Docstring."""
import sys
size = 10
check("small", f(size) == [1, 2])
check("large", f(100) == [3])
CASES = [("a cat", 1), ("a dog", 2)]
for x in y:
    check("each", x > 0)
'''


def names(new, old=OLD, path="tests/test_x.py"):
    return sorted(ct.changed(path, old, new))


check("the same test, a comment and another layout: no change",
      names(OLD.replace("[1, 2])", "[1,\n      2])  # two").replace("Docstring", "Other")) == [])
check("a new check and a new case: no change",
      names(OLD.replace('("a dog", 2)]', '("a dog", 2), ("a cow", 3)]') + 'check("new", True)\n') == [])
check("a moved check: no change", names(OLD.replace('check("large", f(100) == [3])\n', "")
                                        + 'check("large", f(100) == [3])\n') == [])
check("another expected value", names(OLD.replace("[1, 2]", "[1]")) == ["small"])
check("another input", names(OLD.replace("size = 10", "size = 9")) == ["small"])
check("a check taken out", names(OLD.replace('check("large", f(100) == [3])\n', "")) == ["large"])
check("a case changed", names(OLD.replace('("a dog", 2)', '("a dog", 1)')) == ["a dog"])
check("a loop over fewer things", names(OLD.replace("in y:", "in y[:1]:")) == ["each"])
check("a file taken out", names("") == ["a cat", "a dog", "each", "large", "small"])
check("a case of cases.yaml", names('- {s: ["One."], items: []}\n- {s: ["Two."], items: []}\n',
                                    '- {s: ["One."], items: [X]}\n- {s: ["Two."], items: []}\n',
                                    "tests/cases.yaml") == ["One."])

# the same check with another input, although every old statement is still there
SHARED = '''rows = [1, 2]
other = rows + [3]
check("three", total(other) == 6)
write(path, "a b")
check("words", count(path) == 2)
'''


def shared(*changes, old=SHARED):
    new = old
    for a, b in changes:
        assert new.count(a) == 1, a
        new = new.replace(a, b)
    return ct.changed("tests/test_x.py", old, new)


_three = 'check("three", total(other) == 6)\n'
_text = "check('three', total(other) == 6)"
_got = shared((_three, "other = [6]\n" + _three + "other = rows + [3]\n" + _three.replace("three", "four")))
check("another input, the old one kept for a new check",
      _got == {"three": (["other = rows + [3]", "rows = [1, 2]"], ["other = [6]"])}, _got)
_got = shared((_three, "rows = [0]\n" + _three))
check("... a value given again that the check does not see: no change", _got == {}, _got)
_got = shared(("other = rows", "rows = [0]\nother = rows"))
check("... found through another name", _got == {"three": (["rows = [1, 2]"], ["rows = [0]"])}, _got)
_got = shared(("other = rows", "rows.append(4)\nother = rows"))
check("... an input that is added to", _got == {"three": ([_text], ["rows.append(4)"])}, _got)
_twice = SHARED.replace("other = rows", "rows.append(5)\nother = rows")
_got = shared(("rows.append(5)", "rows.append(4)\nrows.append(5)"), old=_twice)
check("... also when the last addition is the same", list(_got.values()) == [([_text], ["rows.append(4)"])], _got)
_got = shared(("other = rows", "rows += [4]\nother = rows"))
check("... with +=", _got == {"three": ([_text], ["rows += [4]"])}, _got)
_got = shared(("other = rows", "rows[0] = 4\nother = rows"))
check("... or changed in one place", _got == {"three": ([_text], ["rows[0] = 4"])}, _got)
_got = shared(('write(path, "a b")\n', 'write(path, "a b")\nwrite(path, "a b c")\n'))
check("... a file that is written again", _got == {"words": (["write(path, 'a b')"], ["write(path, 'a b c')"])}, _got)
_new = 'write(path, "a")\ncheck("one", count(path) == 1)\n'
_got = shared(('write(path, "a b")\n', _new + 'write(path, "a b")\n'))
check("... not when a new check writes it before", _got == {}, _got)
_got = shared((_three, "copy(1, other)\nother.size\n" + _three))
check("... nor for a call that has the value after its first argument", _got == {}, _got)
_own = 'x = 1\nrows = [1, 2]\ncheck("own", [x for x in rows] == rows and (lambda k: k)(1) == 1)\n'
_got = shared(("rows =", "x = 2\nk = 3\nrows ="), old=_own)
check("... nor for a name that the check gives its own value", _got == {}, _got)
_got = shared((_three, "other = [6]\n" + _three + "other = rows + [3]\n" + _three))
check("... nor when a new check with the same text stands before it", _got == {}, _got)
_words = 'check("words", count(path) == 2)\n'
_got = shared((_words, _words + _words.replace("words", "new").replace("path", "rows")))
check("... nor for a new check after it", _got == {}, _got)
_got = shared(("rows = [1, 2]", "rows = [1, 3]"))
check("... a statement that is changed is named once", _got == {"three": (["rows = [1, 2]"], ["rows = [1, 3]"])}, _got)
_got = shared(("rows = [1, 2]\nother = rows + [3]\n", "other = rows + [3]\nrows = [1, 2]\n"))
check("... the same statements in another order", list(_got) == ["three"], _got)
_loop = '''size = 2
def grid(n):
    return n * size
for k in (1, 2):
    check("each", grid(k) == 2 * k)
try:
    grid(None)
    check("refused", False)
except TypeError as e:
    check("refused, and why", "None" in str(e))
'''
_got = shared(("for k", "size = 3\nfor k"), old=_loop)
check("... an input that a function of the file reads",
      _got == {k: (["size = 2"], ["size = 3"]) for k in ("each", "refused, and why")}, _got)
_got = shared(("    grid(None)", "    e = 1\n    grid(None)"), old=_loop)
check("... the error of a try block", list(_got) == ["refused, and why"], _got)
_got = shared(("x = parts()", "parts = 2\ndef parts(): pass\nx = parts()"), old='x = parts()\ncheck("x", x == 1)\n')
check("... not an old variable whose name is a function now", _got == {}, _got)

check("only new lines of the list are reasons",
      ct.reasons("# T\n\n- `a`: old\n", "# T\n\n- `a`: old\n- `b`: new,\n  two lines\n") == {"b": "new, two lines"})
check("what is no reason", [bool(ct.EMPTY.match(t)) for t in
                            ("", " ", "REASON", "todo", "updated test", "the unit is kmh now")]
      == [True] * 5 + [False])


def run(reason):
    """main() in a repository whose last commit has OLD, with a changed
    test and this line in the list: (exit status, what it printed)."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "tests").mkdir()

        def git(*args):
            subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@example.org",
                            "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)
        git("init", "-q")
        (root / "tests" / "test_x.py").write_text(OLD, encoding="utf-8")
        git("add", ".")
        git("commit", "-q", "-m", "old")
        (root / "tests" / "test_x.py").write_text(OLD.replace("[1, 2]", "[1]"), encoding="utf-8")
        (root / "tests" / "CHANGED_TESTS.md").write_text("# List\n\n" + reason, encoding="utf-8")
        summary = root / "summary.md"
        kept = ct.ROOT, sys.argv, os.environ.get("GITHUB_STEP_SUMMARY")
        ct.ROOT, sys.argv = root, ["compare_tests.py", "HEAD"]
        os.environ["GITHUB_STEP_SUMMARY"] = str(summary)
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                ct.main()
        except SystemExit as e:
            return e.code, out.getvalue(), summary.read_text(encoding="utf-8")
        finally:
            ct.ROOT, sys.argv = kept[:2]
            if kept[2] is None:
                del os.environ["GITHUB_STEP_SUMMARY"]
            else:
                os.environ["GITHUB_STEP_SUMMARY"] = kept[2]


code, out, _ = run("")
check("a changed test without a reason fails", code == 1 and "- `test_x.py: small`: \n" in out, out)
code, out, summary = run("- `test_x.py: small`: f gives the first only, as the manual says\n")
check("... with a reason passes, and the summary shows the old and the new test",
      code == 0 and "as the manual says" in summary and "- check('small', f(size) == [1, 2])" in summary
      and "+ check('small', f(size) == [1])" in summary, (code, out))

# two checks with the same text, of which one gets another input: the unchanged
# one keeps its pair wherever it stands, and the statement named is the one that changed
_same = 'check("same", total(rows) == 6)\n'
_got = ct.changed("tests/test_x.py", "rows = [1]\n" + _same + "rows = [2]\n" + _same,
                  "rows = [2]\n" + _same + "rows = [1]\nrows = [3]\n" + _same)
check("of two checks with the same text the changed one is found", _got == {"same": (["rows = [1]"], ["rows = [3]"])}, _got)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
