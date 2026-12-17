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
