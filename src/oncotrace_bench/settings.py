"""Where this project's data, run folders and OncoTrace clone live.

Each location comes from an environment variable, usually set in the ignored
`.env` file (copy `.env.example`), so no script hard-codes a path on one machine:

- `DATA_DIR`: the report store and roster, `<DATA_DIR>/endometrial/`. Defaults
  to `data/` in this repo, where `scripts/endometrial_data/download.sh` builds
  them. On the cluster, the shared copy is `/net/spaces/annawoodard/oncotrace/data`.
- `WORKSPACE_DIR`: the shared workspace whose run folders an analysis reads,
  for example `/net/spaces/annawoodard/oncotrace/workspaces/<name>`. Run folders
  are in its `runs/` subfolder.
- `ONCOTRACE_REPO`: your OncoTrace clone. Defaults to `~/oncotrace`.

Nothing is read when this module is imported; each function reads the
environment when it is called.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def resolve_path(path: Path) -> Path:
    """Resolve a path to an absolute path.

    Args:
        path: A path. `~` is expanded. A relative path is taken as relative to
            the repository root, not to the current directory.

    Returns:
        The absolute path.
    """
    path = path.expanduser()
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path.resolve()


def read_setting(name: str) -> str | None:
    """Return one environment variable, after loading the repo's `.env` file.

    Variables already set in the shell win over the ones in `.env`.

    Args:
        name: The variable name, for example "DATA_DIR".

    Returns:
        Its value, or None if it is unset or empty.
    """
    load_dotenv(REPO_ROOT / ".env")
    return os.environ.get(name) or None


def data_dir() -> Path:
    """Return the data directory, `DATA_DIR` (default: `data/` in this repo)."""
    return resolve_path(Path(read_setting("DATA_DIR") or "data"))


def reports_path() -> Path:
    """Return the endometrial report store that OncoTrace reads."""
    return data_dir() / "endometrial" / "documents" / "ucec_pathology_report.jsonl"


def roster_path() -> Path:
    """Return the endometrial roster: one patient barcode per row, column `unit`."""
    return data_dir() / "endometrial" / "roster_ucec.csv"


def workspace_dir() -> Path:
    """Return the shared workspace whose run folders an analysis reads.

    Raises:
        ValueError: If `WORKSPACE_DIR` is not set. There is no sensible default:
            the run folders are on the cluster, not in Git.
    """
    value = read_setting("WORKSPACE_DIR")
    if value is None:
        raise ValueError(
            "Set WORKSPACE_DIR in .env to the shared workspace that holds the run "
            "folders, e.g. /net/spaces/annawoodard/oncotrace/workspaces/<name>, "
            "or pass the run folders on the command line."
        )
    return resolve_path(Path(value))


def runs_dir() -> Path:
    """Return the folder holding the run folders, `<WORKSPACE_DIR>/runs`."""
    return workspace_dir() / "runs"


def oncotrace_repo() -> Path:
    """Return the OncoTrace clone, `ONCOTRACE_REPO` (default: `~/oncotrace`)."""
    return resolve_path(Path(read_setting("ONCOTRACE_REPO") or "~/oncotrace"))
