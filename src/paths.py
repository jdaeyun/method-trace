"""Where the bundled files are: in the repository (src/ next to config/
and annotation/) or installed with pipx / pip (methodtrace/profiles/,
methodtrace/annotation/). Standard library only, so any module can import
it without loading the others."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
# bundled profiles: methodtrace/profiles/ when installed, config/profiles/
# in the repository. The installed folder is looked at first: installed,
# HERE.parent is site-packages, where another package could have a
# config/profiles/ of its own
PROFILE_FOLDERS = (HERE / "profiles", HERE.parent / "config" / "profiles")
# items file: methodtrace/annotation/items.yaml (installed), or
# annotation/items.yaml next to src/ (repository); if neither exists, the
# repository path, so that an error names it
DEFAULT_ITEMS = next((p for p in (HERE / "annotation" / "items.yaml",
                                  HERE.parent / "annotation" / "items.yaml") if p.exists()),
                     HERE.parent / "annotation" / "items.yaml")
# bundled items files (items.yaml, items_tte.yaml): the installed folder
# first, as for profiles
ITEM_FOLDERS = (HERE / "annotation", HERE.parent / "annotation")


def resolve_items(name):
    """An items file: the path given, or the name of a bundled items file
    ("items_tte" or "items_tte.yaml"). None if neither exists."""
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


def bundled_items():
    """Names of the bundled items files."""
    return sorted({p.stem for folder in ITEM_FOLDERS if folder.is_dir()
                   for p in folder.glob("items*.yaml")})
