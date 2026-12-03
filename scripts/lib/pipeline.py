"""Stage machine: allowed transitions, fresh gate evaluation and human approval."""

from __future__ import annotations

from datetime import date

from . import dossiers, scoring

TRANSITIONS = {
    "discovered": {"validated", "rejected"},
    "validated": {"researched", "rejected"},
    "researched": {"scored", "validated", "rejected"},
    "scored": {"experiment", "rejected", "retired"},
    "experiment": {"planned", "rejected", "retired"},
    "planned": {"building", "rejected", "retired"},
    "building": {"released", "retired"},
    "released": {"growing", "retired"},
    "growing": {"retired"},
    "retired": set(),
    "rejected": set(),
}


class PipelineError(RuntimeError):
    pass


def advance(store, dossier: dict, target: str, rubric: dict, today: str | None = None) -> None:
    today = today or date.today().isoformat()
    current = dossier.get("stage", "")
    if target not in TRANSITIONS.get(current, set()):
        allowed = ", ".join(sorted(TRANSITIONS.get(current, set()))) or "无"
        raise PipelineError(f"{dossier['id']}: {current} -> {target} not allowed (allowed: {allowed})")

    stored = dossier.get("score") or {}
    if target == "scored" and not stored.get("computed_at"):
        raise PipelineError(f"{dossier['id']}: run score first")
    if target in ("experiment", "planned", "building", "released") and not stored.get("computed_at"):
        raise PipelineError(f"{dossier['id']}: run score first")

    # 证据可能在上次评分后变化，流转前重新计算，避免用历史结论跳闸门。
    fresh = scoring.evaluate(dossier, rubric)
    if (
        fresh["total"] != stored.get("total")
        or fresh["verdict"] != stored.get("verdict")
        or fresh["blockers"] != (stored.get("blockers") or [])
        or fresh["vetoes"] != (stored.get("vetoes") or [])
    ):
        scoring.apply(dossier, fresh, rubric, today)
        store.save(dossier)

    _preconditions(dossier, target, rubric, fresh)
    dossier["stage"] = target
    dossier.setdefault("history", []).append({"at": today, "stage": target, "note": f"advanced from {current}"})
    store.save(dossier)


def _preconditions(dossier: dict, target: str, rubric: dict, fresh: dict) -> None:
    china = dossier.get("china") or {}
    gates = rubric.get("gates") or {}
    exp_gate = rubric.get("experiment") or {}
    problems: list[str] = []

    if target == "validated":
        if not scoring.qualified_evidence(dossier, rubric):
            allowed = "/".join(sorted(scoring.pass_tiers(rubric)))
            problems.append(f"need {allowed}-tier evidence")

    if target == "researched":
        signals = scoring.unique_signals(dossier)
        platforms = {str(s.get("platform") or "") for s in signals}
        if len(signals) < int(gates.get("min_demand_signals") or 0):
            problems.append("not enough unique demand signals")
        if len(platforms) < int(gates.get("min_demand_platforms") or 0):
            problems.append("demand signals come from too few platforms")
        if len(scoring.unique_wtp(dossier)) < int(gates.get("min_wtp_signals") or 0):
            problems.append("not enough willingness-to-pay signals")
        competitors = china.get("competitors") or []
        if len(competitors) < int(gates.get("min_competitors") or 0):
            problems.append("not enough competitors")
        if gates.get("require_competitor_gap") and any(
            not str((c or {}).get("gap") or "").strip() for c in competitors
        ):
            problems.append("competitor gap missing")

    if target == "experiment" and fresh["verdict"] != "candidate":
        problems.append(f"fresh verdict is {fresh['verdict']}, need candidate")

    if target in ("building", "released") and fresh["verdict"] != "candidate":
        problems.append(f"fresh verdict is {fresh['verdict']}, need candidate")

    if target == "planned":
        experiment = dossier.get("experiment") or {}
        stats = dossiers.experiment_stats(experiment)
        if experiment.get("result") != "passed":
            problems.append("experiment must be passed")
        if stats["intents"] < int(exp_gate.get("min_intent_signals") or 0):
            problems.append(f"intent evidence {stats['intents']} < {exp_gate.get('min_intent_signals')}")
        if stats["price_accept_rate"] < float(exp_gate.get("min_price_accept_rate") or 0):
            problems.append(
                f"price acceptance {stats['price_accept_rate']:.0%} below {float(exp_gate.get('min_price_accept_rate') or 0):.0%}"
            )

    if target in ("building", "released"):
        status = (dossier.get("decision") or {}).get("status")
        if status != "approved":
            problems.append("human approval required")

    if problems:
        raise PipelineError(f"{dossier['id']}: cannot move to {target}: " + "; ".join(problems))


def decide(store, dossier: dict, status: str, by: str, note: str, today: str | None = None) -> None:
    today = today or date.today().isoformat()
    if status not in ("approved", "rejected"):
        raise PipelineError("status must be approved or rejected")
    if not str(by or "").strip():
        raise PipelineError("--by is required: only a human can record a decision")
    if status == "approved":
        if not str(note or "").strip():
            raise PipelineError("--note is required for approval")
        rubric = config_rubric(store)
        fresh = scoring.evaluate(dossier, rubric)
        scoring.apply(dossier, fresh, rubric, today)
        store.save(dossier)
        if fresh["verdict"] != "candidate":
            raise PipelineError(f"cannot approve a dossier below candidate verdict (fresh: {fresh['verdict']})")
    dossier["decision"] = {"status": status, "by": by.strip(), "at": today, "note": str(note or "").strip()}
    dossier.setdefault("history", []).append(
        {"at": today, "stage": dossier.get("stage", ""), "note": f"decision={status} by {by.strip()}"}
    )
    store.save(dossier)


def config_rubric(store) -> dict:
    from . import config

    return config.rubric(store)
