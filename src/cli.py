"""The `methodtrace` command (installed with pipx or pip).

    methodtrace run PROFILE PAPER HITS.csv [--sentences S.csv] [--all-parts]
    methodtrace batch PROFILE INPUT [INPUT ...] --out FOLDER [...]
    methodtrace parse PAPER --out PAPER.json   (or .md; the text of a paper, by section)
    methodtrace parse INPUT [INPUT ...] --out FOLDER [--parts methods] [--format md] [...]
    methodtrace parse INPUT [INPUT ...] --out PAPERS.jsonl   (all in one file, a paper on each line)
    methodtrace map TABLE.csv --out FOLDER [...]
    methodtrace export BATCH_FOLDER --out REVIEW.json [--html REVIEW.html]
    methodtrace rulebook [PROFILE] [--out RULEBOOK.md]
    methodtrace phrase PHRASE [PHRASE ...] [--try SENTENCE]   (phrases -> patterns)
    methodtrace phrase --profile PROFILE --try SENTENCE   (what a profile makes of a sentence, and why)
    methodtrace check PROFILE [--items ITEMS.yaml]   (try the examples written beside the rules)
    methodtrace workbook OUT.xlsx PAPER [PAPER ...]   (reference standard)
    methodtrace workbook OUT.xlsx --from-batch RESULTS --sample N [--strata COLUMN]
    methodtrace upgrade-workbook OLD.xlsx NEW.xlsx [--drop]   (or OLD.csv NEW.csv)
    methodtrace annotate RECORDS.csv PAPER [PAPER ...]   (the same in the browser, beside the paper)
    methodtrace annotate RECORDS.csv --from-batch RESULTS --sample N   (then: annotate RECORDS.csv)
    methodtrace agree AB.csv CD.csv [...] [--out A.csv] [--final FINAL.csv]   (several people)
    methodtrace compare WORKBOOK.xlsx HITS.csv [...] [--out D.csv] [--results R.csv]
    methodtrace profiles        (list the bundled profiles)
    methodtrace items           (list the bundled items files)
    methodtrace --version

Each subcommand takes the same options as src/run.py, src/batch.py,
src/parse.py, src/make_map.py, src/export_json.py, src/rulebook.py,
src/phrases.py, src/check_rules.py and the annotation/ scripts (see `methodtrace COMMAND
--help`). The workbook commands need openpyxl: install with
`pipx install "methodtrace[annotation]"` or `pip install openpyxl`. PROFILE is a YAML
file or the name of a bundled profile, e.g. transparency.
"""
import contextlib
import importlib
import sys

if __package__:
    from .errors import reported
    from .paths import bundled_items, bundled_profiles
    from .version import __version__
else:                                   # python src/cli.py
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from errors import reported  # noqa: E402
    from paths import bundled_items, bundled_profiles
    from version import __version__

# the module of each command: only the one that is used is imported
COMMANDS = {"run": "run", "batch": "batch", "parse": "parse", "map": "make_map",
            "export": "export_json", "rulebook": "rulebook", "phrase": "phrases", "check": "check_rules"}
# annotation scripts (imported only when used; those for workbooks need openpyxl)
ANNOTATION = {"annotate": ("annotate", lambda m, a: m.main(a)),
              "agree": ("agree", lambda m, a: m.main(a)),
              "compare": ("compare", lambda m, a: m.main(a)),
              "workbook": ("make_workbook", lambda m, a: m.main(a)),
              "upgrade-workbook": ("upgrade_workbook", lambda m, a: m.main(a))}


def command_module(name):
    return importlib.import_module(f"{__package__}.{name}" if __package__ else name)


def annotation_module(name):
    if __package__:
        return importlib.import_module(f"{__package__}.annotation.{name}")
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "annotation"))
    return importlib.import_module(name)


@contextlib.contextmanager
def _openpyxl_named():
    """Says how to install openpyxl when a workbook needs it."""
    try:
        yield
    except ModuleNotFoundError as e:
        if e.name == "openpyxl":
            sys.exit("This command needs openpyxl: pip install openpyxl "
                     "(or install MethodTrace with the [annotation] extra).")
        raise


@contextlib.contextmanager
def _program_name(name, args):
    """sys.argv as the command's own (argparse shows the name in its
    help), put back afterwards (main may be called from Python)."""
    saved = sys.argv
    sys.argv = [name] + list(args)
    try:
        yield
    finally:
        sys.argv = saved


@reported
def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return
    if argv[0] == "--version":
        print(f"MethodTrace {__version__}")
        return
    if argv[0] == "profiles":
        print("\n".join(bundled_profiles()) or "No bundled profiles found.")
        return
    if argv[0] == "items":
        print("\n".join(bundled_items()) or "No bundled items files found.")
        return
    if argv[0] in ANNOTATION:
        module, call = ANNOTATION[argv[0]]
        with _openpyxl_named(), _program_name(f"methodtrace {argv[0]}", argv[1:]):
            call(annotation_module(module), argv[1:])
        return
    if argv[0] not in COMMANDS:
        sys.exit(f"Unknown command {argv[0]!r}. Use one of: run, batch, parse, map, export, rulebook, "
                 "phrase, check, workbook, upgrade-workbook, annotate, agree, compare, profiles, items (methodtrace --help).")
    with _program_name(f"methodtrace {argv[0]}", argv[1:]):
        command_module(COMMANDS[argv[0]]).main(argv[1:])


if __name__ == "__main__":
    main()
