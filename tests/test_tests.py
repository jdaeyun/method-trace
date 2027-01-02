"""Tests about the tests: a check accepts one result only, also in the
browser tests, and compare_tests.py finds what a change does to the tests."""
import ast
import contextlib
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import MappingProxyType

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
    return isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not) and both(node.operand)    # not (A and B)


def both(node):
    """Whether a condition needs one thing and another (A and B): a failure
    that needs two faults accepts one of them."""
    if isinstance(node, ast.BoolOp):
        return isinstance(node.op, ast.And) or any(both(v) for v in node.values)
    return isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not) and either(node.operand)


def counts_failure(node):
    """Whether a statement is "failed += 1"."""
    return isinstance(node, ast.AugAssign) and getattr(node.target, "id", "") == "failed"


def weak(source):
    """Checks that cannot fail, or that accept two results: [(line, why)].
    check(name, True) is right in an except block (the error is what is
    expected), when check(name, False) ends the try block. Where there is no
    check(): "if WRONG: failed += 1", or checks.append(ok) outside of a function
    after "ok = ..."."""
    tree, out = ast.parse(source), []
    expected = {id(n) for h in ast.walk(tree) if isinstance(h, ast.ExceptHandler) for n in ast.walk(h)}
    within = {id(n) for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) for n in ast.walk(f)}
    given = {}      # name -> [(line, value)]
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            given.setdefault(node.targets[0].id, []).append((node.lineno, node.value))
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and any(map(counts_failure, node.body)):
            if both(node.test):
                out.append((node.lineno, "accepts one thing or another"))
            if isinstance(node.test, ast.Constant) and not node.test.value:
                out.append((node.lineno, "cannot fail"))
        if not isinstance(node, ast.Call):
            continue
        if getattr(node.func, "id", "") == "check" and len(node.args) > 1:
            ok = node.args[1]
        elif (isinstance(node.func, ast.Attribute) and node.func.attr == "append" and getattr(node.func.value, "id", "") == "checks"
                and id(node) not in within):
            ok = node.args[0]
            if isinstance(ok, ast.Call) and getattr(ok.func, "id", "") == "bool":
                ok = ok.args[0]
            if isinstance(ok, ast.Name):
                ok = max((x for x in given.get(ok.id, []) if x[0] < node.lineno), key=lambda x: x[0], default=(0, ok))[1]
        else:
            continue
        if either(ok):
            out.append((node.lineno, "accepts one thing or another"))
        if isinstance(ok, ast.Constant) and ok.value and id(node) not in expected:
            out.append((node.lineno, "cannot fail"))
    return out


def either_js(tokens, negated=False):
    """either() for the tokens of a JavaScript condition; negated: both().
    Brackets count when they hold a part of the condition, not when
    something is done with what is in them: (a || b) === 1."""
    parts, signs, depth = [[]], set(), 0
    for token in tokens:
        depth += (token in ct.JS_OPEN) - (token in ct.JS_CLOSE)
        if token in ("||", "&&") and not depth:
            parts.append([])
            signs.add(token)
        else:
            parts[-1].append(token)
    if ("&&" if negated else "||") in signs:
        return True
    if signs:
        return any(either_js(p, negated) for p in parts)
    turned = negated
    while tokens[:1] == ["!"]:
        tokens, turned = tokens[1:], not turned
    if tokens[:1] != ["("]:
        return False
    depth = 0
    for k, token in enumerate(tokens):
        depth += (token in ct.JS_OPEN) - (token in ct.JS_CLOSE)
        if not depth:
            return k == len(tokens) - 1 and either_js(tokens[1:-1], turned)
    return False


def weak_js(source):
    """The same for a JavaScript file: [(name of the check, why)]."""
    out = []
    for name, ok in ct.js_checks(source):
        if either_js(ok):
            out.append((" ".join(name), "accepts one thing or another"))
        if "".join(ok) in ("true", "!0", "!false", "1", ""):
            out.append((" ".join(name), "cannot fail"))
    return out


check("weak checks are found", weak('check("a", x == 1 or x == 2)\ncheck("b", True)\ncheck("c", x == 1)\n'
                                    'try:\n    f()\n    check("d", False)\nexcept ValueError:\n    check("d", True)\n')
      == [(1, "accepts one thing or another"), (2, "cannot fail")])
check("... also where failures are counted without check()", weak(
    "if got != want:\n    failed += 1\nif a != 1 and b != 1:\n    failed += 1\nif not (a == 1 or a == 2):\n    failed += 1\n"
    "if a != 1 or b != 1:\n    failed += 1\nif False:\n    failed += 1\nif a and b:\n    x = 1\n")
      == [(3, "accepts one thing or another"), (5, "accepts one thing or another"), (9, "cannot fail")])
check("... also within a not, which turns the two around", sorted(weak(
    'check("a", not (x == 1 and x == 2))\ncheck("b", not (x == 1 or x == 2))\ncheck("c", not not (x == 1 or x == 2))\n'
    "if not (a and b):\n    failed += 1\nif not (a == 1 or a == 2):\n    failed += 1\n"))
      == [(1, "accepts one thing or another"), (3, "accepts one thing or another"), (6, "accepts one thing or another")])
check("... also where the results are added to checks at once", weak(
    "def check(ok):\n    checks.append(bool(ok))\nok = a == 1 or a == 2\nchecks.append(ok)\nok = a == 1\nchecks.append(bool(ok))\nchecks.append(True)\n")
      == [(4, "accepts one thing or another"), (7, "cannot fail")])
check("... and in the browser tests", weak_js(
    'check("a", x === 1 || x === 2);\ncheck("b", true);\ncheck("c", /a||b/.test(x) && (await f(1, 2) || "||") === "a,b", x);\n'
    '// check("d", true)\nawait page.check("#box"); check("e, f", true, x); const s = `check("g", true)`;\n')
      == [('"a"', "accepts one thing or another"), ('"b"', "cannot fail"), ('"e, f"', "cannot fail")])
check("... there too with brackets and not, but not within a comparison", [name for name, _ in weak_js(
    'check("a", (x === 1 || x === 2));\ncheck("b", y && (x === 1 || x === 2));\ncheck("c", !(x === 1 && y));\ncheck("d", !(x === 1 || y));\n'
    'check("e", (x || y) === 1);\ncheck("f", !(!(x && y)));\ncheck("g", (x || 1).a);\ncheck("h", !(x && !(y && z)));\ncheck("i", y && !(x && z));\n')]
      == ['"a"', '"b"', '"c"', '"h"', '"i"'])


def after_exit(source):
    """What is wrong with the end of a browser test: its exits but the last
    must fail, and nothing but brackets comes after the last."""
    tokens = ct.js_tokens(source)
    exits = [tokens[k + 4:tokens.index(")", k)] for k in range(len(tokens)) if tokens[k:k + 4] == ["process", ".", "exit", "("]]
    last = max((k for k in range(len(tokens)) if tokens[k:k + 3] == ["process", ".", "exit"]), default=len(tokens))
    rest = tokens[tokens.index(")", last) + 1:] if exits else tokens
    return [x for x in exits[:-1] if x not in (["1"], ["2"])] + [rest] * bool(set(rest) - {")", "}", ";"}) + (
        [exits[-1:]] if exits[-1:] != [["failed", "?", "1", ":", "0"]] else [])


_end = "if (!x) process.exit(2);\nmain().finally(() => {\n  process.exit(failed ? 1 : 0);\n});\n"
check("what stands after the exit of a browser test is found, and an exit without an error before it",
      [bool(after_exit(s)) for s in (_end, _end + "// the end\n", _end + 'check("late", x);\n', "process.exit(0);\n" + _end,
                                     _end.replace("failed ? 1 : 0", "0"), "main();\n")] == [False, False, True, True, True, True])
for path in sorted(HERE.glob("*.js")):
    source = path.read_text(encoding="utf-8")
    found = weak_js(source)
    check(f"{path.name}: every check can fail and accepts one result", not found, found)
    if path.name.endswith("_browser.js"):
        found = after_exit(source)
        check(f"{path.name}: ends with its exit, 1 when a check failed", not found, found)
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

# a browser test: a check is one statement, with all it holds
SCRIPT = """"use strict";
const made = (n) => `row ${n ? `no. ${n}` : "}`"} {`;      // a "quoted" { word
async function look(page) {
  await page.click("#next");
  check("the next row", /^row; "2"/.test(await page.textContent("#name")), [1, 2]);
  for (const x of rows) { total += x / 2; count /= 2; }
  check(`all ${rows.length}`, total === 6);
}
"""


def script(old, new):
    assert SCRIPT.count(old) == 1, old
    return names(SCRIPT.replace(old, new), SCRIPT, "tests/x.js")


check("the statements of a browser test", [t for t, _ in ct.js_statements(SCRIPT)] == [
    '"use strict"', 'const made = ( n ) => `row ${n ? `no. ${n}` : "}`"} {`', "async function look ( page )",
    'await page . click ( "#next" )', 'check ( "the next row" , /^row; "2"/ . test ( await page . textContent ( "#name" ) ) , [ 1 , 2 ] )',
    "for ( const x of rows )", "total += x / 2", "count /= 2", "check ( `all ${rows.length}` , total === 6 )"], ct.js_statements(SCRIPT))
check("a browser test: another layout and comment", script('// a "quoted" { word\n', "\n\n  /* check(1); */") == [])
check("... a new check", script('  for (const x', '  check("new", 1 === 1);\n  for (const x') == [])
check("... another expected value", [script('"2"/', '"3"/'), script("=== 6", ">= 6")] == [["the next row"], ["`all ${rows.length}`"[1:-1]]],
      [script('"2"/', '"3"/'), script("=== 6", ">= 6")])
check("... a step before it taken out", script('  await page.click("#next");\n', "") == ["the next row"])
check("... a step put after it", names(SCRIPT.replace('  await page.click("#next");\n', "").replace("  check(`all", '  await page.click("#next");\n  check(`all'),
                                         SCRIPT, "tests/x.js") == ["the next row"])
check("... a check taken out", script("  check(`all ${rows.length}`, total === 6);\n", "") == ["all ${rows.length}"])

check("... a new check before it, with the same step", script('  await page.click("#next");\n', '  await page.click("#next");\n  check("new", x === 2);\n  await page.click("#next");\n') == [])
_got = ct.changed("tests/x.js", SCRIPT, SCRIPT.replace("#next", "#last"))
check("... a step changed in its place is listed once", [(len(a), len(b)) for a, b in _got.values()] == [(1, 1)], _got)
_steps = 'await go(1);\ncheck("one", a);\nawait go(2);\ncheck("two", b);\n'
check("... two steps that change places", len(ct.changed("tests/x.js", _steps, 'await go(2);\ncheck("one", a);\nawait go(1);\ncheck("two", b);\n')) > 0)
check("the words of a script: one more or less, and a division after it", ct.js_tokens("const y = a++ / 2; --b;") == ["const", "y", "=", "a", "++", "/", "2", ";", "--", "b", ";"],
      ct.js_tokens("const y = a++ / 2; --b;"))
_inside = ["`${ /* } ` */ 1 }`", '`${ /[}"`]/.test(x) }`', "`${ x // } `\n }`", "`${ {a: `}${1}`}.a } \\` $ {`", "`${ {a: 1}[`a`] }`"]
check("... and a template string with a comment, a regular expression and another string in it", [ct.js_tokens(f"f({t});") for t in _inside]
      == [["f", "(", t, ")", ";"] for t in _inside], [ct.js_tokens(f"f({t});") for t in _inside])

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


def run(reason, others=MappingProxyType({})):
    """main() in a repository whose last commit has OLD, with a changed
    test and this line in the list: (exit status, what it printed).
    others: {path: text} of files of the last commit that are gone now."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "tests").mkdir()

        def git(*args):
            subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@example.org",
                            "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)
        git("init", "-q")
        (root / "tests" / "test_x.py").write_text(OLD, encoding="utf-8")
        for place, text in others.items():
            (root / place).parent.mkdir(parents=True, exist_ok=True)
            (root / place).write_text(text, encoding="utf-8")
        git("add", ".")
        git("commit", "-q", "-m", "old")
        (root / "tests" / "test_x.py").write_text(OLD.replace("[1, 2]", "[1]"), encoding="utf-8")
        for place in others:
            (root / place).unlink()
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

_others = {p: "size = 1\n" for p in ("evaluation/one.py", "evaluation/arxiv/two.py", "annotation/compare.py", "annotation/other.py", "src/three.py")}
code, out, _ = run("- `test_x.py: small`: f gives the first only, as the manual says\n", {**_others, "tests/four.js": 'check("five", x === 1);\n'})
check("... browser tests and every script that measures the tool are looked at, other code is not",
      code == 1 and [line for line in out.splitlines() if line.endswith("`: ")]
      == [f"- `{n}`: " for n in ("compare.py: how the cases are judged", "two.py: how the cases are judged", "one.py: how the cases are judged", "four.js: five")], out)

# two checks with the same text, of which one gets another input: the unchanged
# one keeps its pair wherever it stands, and the statement named is the one that changed
_same = 'check("same", total(rows) == 6)\n'
_got = ct.changed("tests/test_x.py", "rows = [1]\n" + _same + "rows = [2]\n" + _same,
                  "rows = [2]\n" + _same + "rows = [1]\nrows = [3]\n" + _same)
check("of two checks with the same text the changed one is found", _got == {"same": (["rows = [1]"], ["rows = [3]"])}, _got)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
