"""Where the bundled files are: in the repository (src/ next to config/
and annotation/) or installed with pipx / pip (methodtrace/profiles/,
methodtrace/annotation/). Standard library only, so any module can import
it without loading the others."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
# bundled profiles: config/profiles/ in the repository, methodtrace/profiles/
# when installed
PROFILE_FOLDERS = (HERE.parent / "config" / "profiles", HERE / "profiles")
# items file: annotation/items.yaml next to src/ (repository), or
# methodtrace/annotation/items.yaml (installed); if neither exists, the
# repository path, so that an error names it
DEFAULT_ITEMS = next((p for p in (HERE.parent / "annotation" / "items.yaml",
                                  HERE / "annotation" / "items.yaml") if p.exists()),
                     HERE.parent / "annotation" / "items.yaml")
