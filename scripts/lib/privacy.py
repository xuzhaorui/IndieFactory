"""Keep commercial data out of the public repository."""

from __future__ import annotations

import subprocess
from pathlib import Path

PRIVATE_PREFIXES = (
    "data/opportunities/",
    "data/validated/",
    "data/rejected/",
    "data/metrics/",
    "data/index.json",
    "data/inbox/",
    "products/",
)
ALLOWED = {
    "products/README.md",
    "products/_template/product.yaml",
    "data/README.md",
}


def is_private(path: str) -> bool:
    if path in ALLOWED or path.endswith(".gitkeep"):
        return False
    if path.startswith("products/_template/"):
        return False
    return path.startswith(PRIVATE_PREFIXES)


def tracked_private(files: list[str]) -> list[str]:
    return [path for path in files if is_private(path)]


def git_tracked_private(root: str | Path) -> list[str]:
    root = Path(root)
    if not (root / ".git").exists():
        return []
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "ls-files"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    return tracked_private(result.stdout.splitlines())
