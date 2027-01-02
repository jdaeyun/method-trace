"""Test the methodtrace command (src/cli.py), run from the repository, and
that every module also imports as a package (as pipx / pip install it)."""
import importlib
import os
import re
import subprocess
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, str(ROOT / "src" / "cli.py")]
checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def cli(*args):
    r = subprocess.run(CLI + list(args), capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout + r.stderr


# the version read as text: src/ is not put on sys.path, so a module whose
# package imports are wrong cannot be found there by a plain import below
__version__ = re.search(r'__version__ = "([^"]+)"',
                        (ROOT / "src" / "version.py").read_text(encoding="utf-8")).group(1)

code, out = cli("--version")
check("--version", code == 0 and __version__ in out, out)
code, out = cli("profiles")
check("bundled profiles listed", code == 0 and out.split() == ["transparency"], out)
code, out = cli("items")
check("bundled items files listed", code == 0 and "items_transparency" in out, out)
code, out = cli()
check("help without a command", code == 0 and "methodtrace batch" in out, out)
code, out = cli("nothing")
check("unknown command refused", code != 0 and "Unknown command" in out, out)
code, out = cli("run", "no_such_profile", "x.xml", "x.csv")
check("unknown profile named", code != 0 and "Profile not found" in out, out)
code, out = cli("batch", "--help")
check("subcommand help", code == 0 and "--recursive" in out, out)

# Import every module the way the installed package does: the package
# "methodtrace" is the src folder, "methodtrace.annotation" the annotation
# folder (as in pyproject.toml), so relative imports must work.
for name in [m for m in list(sys.modules) if m.startswith("methodtrace")]:
    del sys.modules[name]
pkg = types.ModuleType("methodtrace")
pkg.__path__ = [str(ROOT / "src")]
sys.modules["methodtrace"] = pkg
sub = types.ModuleType("methodtrace.annotation")
sub.__path__ = [str(ROOT / "annotation")]
sys.modules["methodtrace.annotation"] = sub
modules = ["version", "matcher", "pdf_text", "pdf_layout", "pdf_links", "xml_text", "citations",
           "judge", "run", "batch", "export_json", "rulebook", "phrases", "paths", "table_grid",
           "values", "paper", "profile_options", "accuracy", "map_svg", "make_map", "pdf_quality",
           "supplements", "about", "paper_values", "map_numbers", "rates_svg", "run_record", "errors", "pdf_doc", "pdf_signs", "pdf_shapes", "cli", "ppi", "section_names", "sampling",
           "parse", "sentences", "pdf_boxes", "pdf_equations", "letter_marks", "pdf_places", "pdf_lines", "pdf_captions", "pdf_tags", "pdf_tables", "pdf_headings", "pdf_front",
           "pdf_sections", "table_columns", "table_rows", "table_heads", "explain", "shared_patterns", "check_rules"]
assert sorted([*modules, "__init__"]) == sorted(p.stem for p in (ROOT / "src").glob("*.py")), "list every module"
failed = []
for m in modules:
    try:
        importlib.import_module(f"methodtrace.{m}")
    except Exception as e:  # noqa: BLE001
        failed.append(f"{m}: {e}")
check("all modules import as a package", not failed, failed)

# the names for Python programs (src/__init__.py), in a process of its own: nothing is loaded before it is used
code = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location("methodtrace", sys.argv[1], submodule_search_locations=[sys.argv[2]])
sys.modules["methodtrace"] = methodtrace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(methodtrace)
print(sorted(m for m in sys.modules if m.startswith("methodtrace")))
print(methodtrace.markdown(methodtrace.parse_paper(sys.argv[3])).splitlines()[0])
print(methodtrace.__version__, issubclass(methodtrace.MethodTraceError, Exception), round(methodtrace.ppi_mean([(1, 1), (0, 0)] * 10, [1, 0] * 50)["rate"], 3))
print([n for n in methodtrace.__all__ if not getattr(methodtrace, n) or n not in dir(methodtrace)], hasattr(methodtrace, "lamps"))
from methodtrace import *
print(parse_paper is methodtrace.parse_paper, sorted(methodtrace.__all__))
"""
done = subprocess.run([sys.executable, "-c", code, ROOT / "src" / "__init__.py", ROOT / "src", ROOT / "examples" / "papers" / "example_a.xml"],
                      capture_output=True, text=True)
check("import methodtrace: the names for Python programs", done.stdout.splitlines() == [
    "['methodtrace']", "# example_a", f"{sys.modules['methodtrace.version'].__version__} True 0.5", "[] False",
    "True ['MethodTraceError', '__version__', 'markdown', 'parse_paper', 'ppi_among', 'ppi_cluster', 'ppi_difference', 'ppi_mean', "
     "'ppi_number', 'ppi_number_difference', 'ppi_pair', 'ppi_stratified']"],
    done.stdout + done.stderr)
failed = []
for m in ("annotate", "records", "agree"):       # they need no openpyxl
    try:
        importlib.import_module(f"methodtrace.annotation.{m}")
    except Exception as e:  # noqa: BLE001
        failed.append(f"{m}: {e}")
check("the annotation page imports as a package", not failed, failed)
try:
    import openpyxl  # noqa: F401
    have_openpyxl = True
except ImportError:
    have_openpyxl = False
if have_openpyxl:
    failed = []
    for m in ("compare", "make_workbook", "upgrade_workbook"):
        try:
            importlib.import_module(f"methodtrace.annotation.{m}")
        except Exception as e:  # noqa: BLE001
            failed.append(f"{m}: {e}")
    check("annotation scripts import as a package", not failed, failed)

# imports inside functions are not run by importing the module: a function
# that needs its own modules, called in the package
from make_pdf import make_pdf  # noqa: E402
with tempfile.TemporaryDirectory() as folder:
    make_pdf(Path(folder) / "supplement.pdf", [["The halls were counted twice."]])
    _got = sys.modules["methodtrace.supplements"].pdf_paragraphs(Path(folder) / "supplement.pdf")
check("a PDF supplement is read in the package", [p.strip() for p in _got] == ["The halls were counted twice."], _got)
_got = sys.modules["methodtrace.annotation.annotate"].named_papers([str(ROOT / "examples" / "papers")])
check("annotate finds papers in the package", [p for p, _ in _got] == sorted(
    p.stem for p in (ROOT / "examples" / "papers").glob("*.xml")), _got)
run_mod = sys.modules.get("methodtrace.run")
check("bundled profile found by name in package mode",
      run_mod is not None
      and run_mod.resolve_profile("transparency").name == "transparency.yaml")

import contextlib as _cl  # noqa: E402
import io as _io  # noqa: E402
sys.path.insert(0, str(ROOT / "src"))
import cli as _cli  # noqa: E402
before = list(sys.argv)
with _cl.redirect_stdout(_io.StringIO()):
    try:
        _cli.main(["phrase", "free code*"])
    except SystemExit:
        pass
check("main puts sys.argv back", sys.argv == before, sys.argv)

# library functions raise MethodTraceError (a ValueError); only main
# turns it into a message and exit status 1, without a traceback
import run as _run  # noqa: E402
from errors import MethodTraceError  # noqa: E402
try:
    _run.resolve_profile("no_such_profile")
    _raised = None
except MethodTraceError as e:
    _raised = e
check("a library function raises MethodTraceError, a ValueError",
      isinstance(_raised, ValueError) and "no_such_profile" in str(_raised), _raised)
for _main, _args in ((_cli.main, ["run", "no_such_profile", "x.xml", "out.csv"]),
                     (_run.main, ["no_such_profile", "x.xml", "out.csv"])):
    try:
        with _cl.redirect_stderr(_io.StringIO()):
            _main(_args)
        _code = None
    except SystemExit as e:
        _code = e.code
    check(f"{_main.__module__}.main reports it as a message and exits",
          isinstance(_code, str) and "Profile not found: no_such_profile" in _code, _code)

# a file that is not there: its name, and no traceback
for _args in (["map", "no_such_table.csv", "--out", "x"], ["agree", "no_such_a.csv", "no_such_b.csv"],
              ["rulebook", "no_such_profile.yaml"]):
    code, out = cli(*_args)
    check(f"{_args[0]}: a file that is not there is named, without a traceback",
          code == 1 and _args[1] in out and "Traceback" not in out and len(out.strip().splitlines()) == 1, out)

# a paper without Methods: only a profile that reads nothing else is left without text
import tempfile as _tf  # noqa: E402
with _tf.TemporaryDirectory() as _d:
    _paper = Path(_d) / "letter.xml"
    _paper.write_text("<article><body><sec><title>Results</title><p>The oaks were counted.</p></sec></body></article>", encoding="utf-8")
    for _name, _want, _not in (("transparency", "Note: no Methods part found.", "were kept"),
                               ("thematic_synthesis", "Only hits before the first heading", "Note: ")):
        _given = str(ROOT / "tests" / "profiles" / f"{_name}.yaml") if _name == "thematic_synthesis" else _name
        code, out = cli("run", _given, str(_paper), str(Path(_d) / "hits.csv"))
        check(f"no Methods part, profile {_name}", code == 0 and _want in out and _not not in out, out)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
