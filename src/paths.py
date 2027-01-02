"""Where the bundled files are: in the repository (src/ next to config/
and annotation/) or installed with pipx / pip (methodtrace/profiles/,
methodtrace/annotation/). Standard library only, so any module can import
it without loading the others."""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# bundled profiles: methodtrace/profiles/ when installed, config/profiles/
# in the repository. The installed folder is looked at first: installed,
# HERE.parent is site-packages, where another package could have a
# config/profiles/ of its own
PROFILE_FOLDERS = (HERE / "profiles", HERE.parent / "config" / "profiles")
# the default profile, and its items file: the one used when a command is
# given no profile or no items file. methodtrace/annotation/ (installed),
# or annotation/ next to src/ (repository); if neither exists, the
# repository path, so that an error names it
DEFAULT_PROFILE = "transparency"
DEFAULT_ITEMS_NAME = "items_transparency.yaml"
DEFAULT_ITEMS = next((p for p in (HERE / "annotation" / DEFAULT_ITEMS_NAME,
                                  HERE.parent / "annotation" / DEFAULT_ITEMS_NAME) if p.exists()),
                     HERE.parent / "annotation" / DEFAULT_ITEMS_NAME)
# bundled items files (items_transparency.yaml): the installed folder
# first, as for profiles
ITEM_FOLDERS = (HERE / "annotation", HERE.parent / "annotation")


def resolve_items(name):
    """An items file: the path given, or the name of a bundled items file
    ("items_transparency" or "items_transparency.yaml"). None if neither exists."""
    path = Path(name)
    if path.is_file():
        return path
    file_name = path.name if path.suffix in (".yaml", ".yml") else f"{path.name}.yaml"
    if path.name == str(name):          # a bare name, not a path to a missing file
        for folder in ITEM_FOLDERS:
            candidate = folder / file_name
            if candidate.is_file():
                return candidate
    return None


def items_file(name):
    """resolve_items, or a MethodTraceError that names the bundled items
    files when name is neither a file nor one of them."""
    path = resolve_items(name)
    if path is None:
        try:
            from .errors import MethodTraceError
        except ImportError:
            from errors import MethodTraceError
        raise MethodTraceError(f"Items file not found: {name}. Give a YAML file or one of: "
                               f"{', '.join(bundled_items()) or 'none'}.")
    return path


def bundled_profiles():
    """Names of the bundled profiles."""
    return sorted({p.stem for folder in PROFILE_FOLDERS if folder.is_dir()
                   for p in folder.glob("*.yaml")})


def bundled_items():
    """Names of the bundled items files."""
    return sorted({p.stem for folder in ITEM_FOLDERS if folder.is_dir()
                   for p in folder.glob("items*.yaml")})


def items_label(path):
    """How batch records an items file in papers.csv (items_file): the
    bundled name ("items_transparency") for a bundled file, else the path given."""
    path = Path(path)
    for folder in ITEM_FOLDERS:
        candidate = folder / path.name
        if candidate.is_file() and candidate.resolve() == path.resolve():
            return path.stem
    return str(path)


def recorded_items(papers_csv):
    """The items file a batch run used, from its papers.csv (column
    items_file), or None (no such file or column, an older run)."""
    papers_csv = Path(papers_csv)
    if not papers_csv.is_file():
        return None
    with open(papers_csv, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            return (row.get("items_file") or "").strip() or None
    return None


def items_for_output(given, papers_csv, default=None):
    """The items file for a command that reads a batch run (export, map,
    compare): the one given; else the one the run recorded in papers.csv;
    else default (the default profile's). A given file other than the
    recorded one gets a warning on stderr. Returns (path, how), how being
    "given", "recorded" or "default"."""
    recorded = recorded_items(papers_csv) if papers_csv else None
    if given:
        path = items_file(given)
        if recorded:
            was = resolve_items(recorded)
            if was is None or Path(was).resolve() != Path(path).resolve():
                print(f"Warning: the batch run used the items file {recorded}, not "
                      f"{given}: the items may not match.", file=sys.stderr)
        return path, "given"
    if recorded:
        path = resolve_items(recorded)
        if path is None:
            try:
                from .errors import MethodTraceError
            except ImportError:
                from errors import MethodTraceError
            raise MethodTraceError(
                f"The items file {recorded} recorded in {papers_csv} (items_file) was not "
                "found from here (a path is read from where the command runs): give it "
                "with --items.")
        return path, "recorded"
    return Path(default or DEFAULT_ITEMS), "default"
