"""Filesystem layout and atomic JSON persistence."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

DATE_STEM_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class Store:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.data = self.root / "data"
        self.opps = self.data / "opportunities"
        self.validated = self.data / "validated"
        self.rejected = self.data / "rejected"
        self.metrics = self.data / "metrics"
        self.inbox = self.data / "inbox"
        self.config = self.root / "config"
        self.workflows = self.root / ".agents" / "workflows"

    def ensure(self) -> None:
        for path in (self.opps, self.validated, self.rejected, self.metrics, self.inbox):
            path.mkdir(parents=True, exist_ok=True)

    # -- dossiers ---------------------------------------------------------

    def dossier_path(self, opp_id: str) -> Path:
        if not opp_id or "/" in opp_id or opp_id.startswith("."):
            raise ValueError(f"invalid dossier id: {opp_id!r}")
        return self.opps / f"{opp_id}.json"

    def load(self, opp_id: str) -> dict:
        path = self.dossier_path(opp_id)
        if not path.exists():
            raise FileNotFoundError(f"no dossier: {opp_id}")
        return json.loads(path.read_text(encoding="utf-8"))

    def save(self, dossier: dict) -> Path:
        path = self.dossier_path(dossier["id"])
        _write_json(path, dossier)
        return path

    def dossiers(self) -> list[dict]:
        if not self.opps.exists():
            return []
        items = []
        for path in sorted(self.opps.glob("*.json")):
            if path.name.startswith(".") or DATE_STEM_RE.match(path.stem):
                continue
            items.append(json.loads(path.read_text(encoding="utf-8")))
        return items

    def batch_path(self, day: str) -> Path:
        return self.opps / f"{day}.json"

    def load_batch(self, day: str) -> dict:
        path = self.batch_path(day)
        if not path.exists():
            return {"schema": "indie-factory/batch@1", "date": day, "sources": [], "ids": []}
        return json.loads(path.read_text(encoding="utf-8"))

    # -- generated views --------------------------------------------------

    def write_view(self, name: str, payload: object) -> Path:
        path = self.data / name
        _write_json(path, payload)
        return path


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
