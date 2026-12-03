"""Weighted scoring, evidence tiers, hard gates, vetoes and verdicts.

The agent supplies six dimension scores with reasons and citations. This module
does arithmetic, gate checks, unit economics and verdict selection. Missing
evidence can never be papered over by a number.
"""

from __future__ import annotations

from . import dossiers, econ
from .store import Store


def pass_tiers(rubric: dict) -> set[str]:
    tiers = (rubric.get("evidence_tiers") or {}).get("pass") or ["S", "A"]
    return {str(tier).upper() for tier in tiers}


def qualified_evidence(dossier: dict, rubric: dict) -> list[dict]:
    allowed = pass_tiers(rubric)
    return [
        item
        for item in (dossier.get("product") or {}).get("evidence") or []
        if isinstance(item, dict)
        and str(item.get("tier") or "").upper() in allowed
        and str(item.get("url") or "").strip()
    ]


def unique_signals(dossier: dict) -> list[dict]:
    seen: set[str] = set()
    unique: list[dict] = []
    for item in (dossier.get("china") or {}).get("demand_signals") or []:
        if not isinstance(item, dict):
            continue
        key = dossiers.canonical_url(item.get("url") or "") or str(item.get("quote") or "")
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def unique_wtp(dossier: dict) -> list[dict]:
    seen: set[str] = set()
    unique: list[dict] = []
    for item in (dossier.get("china") or {}).get("willingness_to_pay") or []:
        if not isinstance(item, dict):
            continue
        key = dossiers.canonical_url(item.get("url") or "") or str(item.get("quote") or "")
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def evaluate(dossier: dict, rubric: dict) -> dict:
    weights = rubric.get("weights") or {}
    thresholds = rubric.get("thresholds") or {}
    gates = rubric.get("gates") or {}
    vetoes: list[str] = []
    blockers: list[str] = []

    dims = (dossier.get("score") or {}).get("dimensions") or {}
    pool = dossiers.citation_pool(dossier)
    dim_ready = True
    for key in weights:
        item = dims.get(key)
        if not isinstance(item, dict):
            blockers.append(f"dimension:{key}:missing")
            dim_ready = False
            continue
        raw = item.get("score")
        if not isinstance(raw, (int, float)) or isinstance(raw, bool):
            blockers.append(f"dimension:{key}:not-a-number")
            dim_ready = False
        elif not 0 <= raw <= 100:
            blockers.append(f"dimension:{key}:out-of-range")
            dim_ready = False
        if not str(item.get("reason") or "").strip():
            blockers.append(f"dimension:{key}:no-reason")
            dim_ready = False
        if gates.get("require_dimension_citations"):
            citations = item.get("citations") or []
            if not citations:
                blockers.append(f"citation:{key}:missing")
            for url in citations:
                if dossiers.canonical_url(str(url)) not in pool:
                    blockers.append(f"citation:{key}:not-in-dossier")

    total = None
    if dim_ready:
        total = round(sum(float(weights[k]) * float(dims[k]["score"]) for k in weights) / 100.0, 1)

    blockers.extend(_gate_blockers(dossier, gates, rubric, pool))
    econ_result = econ.compute((dossier.get("unit_economics") or {}))
    blockers.extend(_econ_blockers(econ_result, gates))
    vetoes.extend(_vetoes(dossier, econ_result))

    verdict = _verdict(total, blockers, vetoes, thresholds)
    return {
        "total": total,
        "verdict": verdict,
        "blockers": _dedupe(blockers),
        "vetoes": _dedupe(vetoes),
        "econ": econ_result,
    }


def _gate_blockers(dossier: dict, gates: dict, rubric: dict, pool: set[str]) -> list[str]:
    out: list[str] = []
    product = dossier.get("product") or {}
    china = dossier.get("china") or {}

    if gates.get("require_pricing", True) and not (product.get("pricing") or []):
        out.append("gate:pricing:unknown")

    if not qualified_evidence(dossier, rubric):
        allowed = "/".join(sorted(pass_tiers(rubric)))
        out.append(f"gate:overseas_paid_proof:no-{allowed}-evidence")

    signals = unique_signals(dossier)
    min_signals = int(gates.get("min_demand_signals") or 0)
    if len(signals) < min_signals:
        out.append(f"gate:china_demand:need-{min_signals}-unique-signals")
    min_platforms = int(gates.get("min_demand_platforms") or 0)
    platforms = {str(s.get("platform") or "") for s in signals if s.get("platform")}
    if len(platforms) < min_platforms:
        out.append(f"gate:china_demand:need-{min_platforms}-platforms")

    min_wtp = int(gates.get("min_wtp_signals") or 0)
    if len(unique_wtp(dossier)) < min_wtp:
        out.append(f"gate:china_demand:need-{min_wtp}-wtp-signals")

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

    if gates.get("require_compliance_checked"):
        status = str((china.get("compliance") or {}).get("status") or "unknown")
        if status == "unknown":
            out.append("gate:compliance:unknown")

    if gates.get("require_distribution") and not str((china.get("localization") or {}).get("distribution") or "").strip():
        out.append("gate:acquisition:no-channel")

    if gates.get("require_dimension_citations"):
        for key, item in ((dossier.get("score") or {}).get("dimensions") or {}).items():
            for url in (item or {}).get("citations") or []:
                if dossiers.canonical_url(str(url)) not in pool:
                    out.append(f"citation:{key}:not-in-dossier")
    return out


def _econ_blockers(result: dict, gates: dict) -> list[str]:
    if not gates.get("require_unit_economics"):
        return []
    if not result["ok"]:
        return ["gate:unit_economics:missing-inputs:" + ",".join(result["missing"])]
    if gates.get("require_positive_unit_economics") and result["net_margin_cny"] < 0:
        return ["gate:unit_economics:negative"]
    return []


def _vetoes(dossier: dict, econ_result: dict) -> list[str]:
    out: list[str] = []
    china = dossier.get("china") or {}
    if str((china.get("compliance") or {}).get("status") or "") == "blocked":
        out.append("veto:compliance:blocked")
    if china.get("free_alternative_sufficient") is True:
        out.append("veto:free_alternative:sufficient")
    if econ_result["ok"] and econ_result["net_margin_cny"] < 0:
        out.append("veto:unit_economics:negative")
    return out


def _verdict(total: float | None, blockers: list[str], vetoes: list[str], thresholds: dict) -> str:
    if vetoes:
        return "reject"
    if blockers or total is None:
        return "pending"
    if total >= float(thresholds.get("candidate", 80)):
        return "candidate"
    if total >= float(thresholds.get("watch", 60)):
        return "watch"
    return "reject"


def _dedupe(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def apply(dossier: dict, result: dict, rubric: dict, today: str) -> None:
    score = dossier.setdefault("score", {})
    score["rubric_version"] = str(rubric.get("version") or "")
    score["total"] = result["total"]
    score["verdict"] = result["verdict"]
    score["blockers"] = result["blockers"]
    score["vetoes"] = result["vetoes"]
    score["computed_at"] = today
    econ_result = result.get("econ") or {}
    if econ_result.get("ok"):
        unit = dossier.setdefault("unit_economics", {})
        unit["net_margin_cny"] = econ_result["net_margin_cny"]
        unit["computed_at"] = today


def score_all(store: Store, rubric: dict, today: str) -> list[dict]:
    """Score every dossier and rebuild all views, so single-id runs never drop entries."""
    rows: list[dict] = []
    for dossier in store.dossiers():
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
        "vetoes": score.get("vetoes") or [],
        "decision": (dossier.get("decision") or {}).get("status", "pending"),
        "updated": score.get("computed_at"),
    }
