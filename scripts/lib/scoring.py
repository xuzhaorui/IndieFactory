"""Weighted scoring, hard gates and verdicts.

The agent supplies six dimension scores plus reasons. This module only does
arithmetic, gate checks and verdict selection, so a missing evidence trail can
never be papered over by a number.
"""

from __future__ import annotations

from .store import Store

STRENGTH_RANK = {"weak": 1, "medium": 2, "strong": 3}


def evaluate(dossier: dict, rubric: dict) -> dict:
    weights = rubric.get("weights") or {}
    thresholds = rubric.get("thresholds") or {}
    gates = rubric.get("gates") or {}

    blockers: list[str] = []
    dims = (dossier.get("score") or {}).get("dimensions") or {}
    for key in weights:
        item = dims.get(key)
        if not isinstance(item, dict):
            blockers.append(f"dimension:{key}:missing")
            continue
        raw = item.get("score")
        if not isinstance(raw, (int, float)) or isinstance(raw, bool):
            blockers.append(f"dimension:{key}:not-a-number")
            continue
        if not 0 <= raw <= 100:
            blockers.append(f"dimension:{key}:out-of-range")
            continue
        if not str(item.get("reason") or "").strip():
            blockers.append(f"dimension:{key}:no-reason")

    total = None
    if not blockers:
        total = round(sum(float(weights[k]) * float(dims[k]["score"]) for k in weights) / 100.0, 1)

    blockers.extend(_gate_blockers(dossier, gates))
    verdict = _verdict(total, blockers, thresholds)
    return {"total": total, "verdict": verdict, "blockers": blockers}


def _gate_blockers(dossier: dict, gates: dict) -> list[str]:
    out: list[str] = []
    product = dossier.get("product") or {}
    evidence = product.get("evidence") or []
    required = gates.get("required_evidence_kinds") or []
    min_strength = STRENGTH_RANK.get(str(gates.get("min_evidence_strength") or "medium").lower(), 2)
    if required:
        qualified = [
            e
            for e in evidence
            if isinstance(e, dict)
            and e.get("kind") in required
            and STRENGTH_RANK.get(str(e.get("strength") or "").lower(), 0) >= min_strength
            and str(e.get("url") or "").strip()
        ]
        if not qualified:
            out.append("gate:overseas_paid_proof:no-qualified-evidence")

    if gates.get("require_pricing") and not (product.get("pricing") or []):
        out.append("gate:pricing:unknown")

    china = dossier.get("china") or {}
    signals = china.get("demand_signals") or []
    min_signals = int(gates.get("min_demand_signals") or 0)
    if len(signals) < min_signals:
        out.append(f"gate:china_demand:need-{min_signals}-signals")

    competitors = china.get("competitors") or []
    min_competitors = int(gates.get("min_competitors") or 0)
    if len(competitors) < min_competitors:
        out.append(f"gate:competition:need-{min_competitors}-competitors")
    if gates.get("require_competitor_gap"):
        missing = [
            str((c or {}).get("name") or "?")
            for c in competitors
            if not str((c or {}).get("gap") or "").strip()
        ]
        if missing:
            out.append("gate:competition:missing-gap:" + ",".join(missing))
    return out


def _verdict(total: float | None, blockers: list[str], thresholds: dict) -> str:
    if blockers or total is None:
        return "pending"
    if total >= float(thresholds.get("candidate", 80)):
        return "candidate"
    if total >= float(thresholds.get("watch", 60)):
        return "watch"
    return "reject"


def apply(dossier: dict, result: dict, rubric: dict, today: str) -> None:
    score = dossier.setdefault("score", {})
    score["rubric_version"] = str(rubric.get("version") or "")
    score["total"] = result["total"]
    score["verdict"] = result["verdict"]
    score["blockers"] = result["blockers"]
    score["computed_at"] = today


def score_all(store: Store, rubric: dict, today: str, only: list[str] | None = None) -> list[dict]:
    rows: list[dict] = []
    targets = store.dossiers()
    if only:
        wanted = set(only)
        targets = [d for d in targets if d["id"] in wanted]
        missing = wanted - {d["id"] for d in targets}
        if missing:
            raise FileNotFoundError(f"unknown dossier ids: {sorted(missing)}")
    for dossier in targets:
        result = evaluate(dossier, rubric)
        apply(dossier, result, rubric, today)
        store.save(dossier)
        rows.append(_row(dossier))
    rows.sort(key=lambda r: (r["total"] is None, -(r["total"] or 0), r["name"]))
    return rows


def _row(dossier: dict) -> dict:
    score = dossier.get("score") or {}
    return {
        "id": dossier["id"],
        "name": dossier["name"],
        "url": dossier.get("url", ""),
        "stage": dossier.get("stage", ""),
        "category": (dossier.get("product") or {}).get("category", "unknown"),
        "total": score.get("total"),
        "verdict": score.get("verdict", "pending"),
        "blockers": score.get("blockers") or [],
        "decision": (dossier.get("decision") or {}).get("status", "pending"),
        "updated": score.get("computed_at"),
    }
