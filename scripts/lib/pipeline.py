"""Stage machine: allowed transitions, preconditions and human approval."""

from __future__ import annotations

from datetime import date

from . import scoring

TRANSITIONS = {
    "discovered": {"validated", "rejected"},
    "validated": {"researched", "rejected"},
    "researched": {"scored", "rejected"},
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
    _preconditions(dossier, target, rubric)
    dossier["stage"] = target
    dossier.setdefault("history", []).append({"at": today, "stage": target, "note": f"advanced from {current}"})
    store.save(dossier)


def _preconditions(dossier: dict, target: str, rubric: dict) -> None:
    china = dossier.get("china") or {}
    gates = rubric.get("gates") or {}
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

    if target == "scored":
        score = dossier.get("score") or {}
        if not score.get("computed_at"):
            problems.append("run score first")

    if target == "experiment":
        if (dossier.get("score") or {}).get("verdict") != "candidate":
            problems.append("verdict must be candidate")

    if target == "planned":
        experiment = dossier.get("experiment") or {}
        exp_gate = rubric.get("experiment") or {}
        if experiment.get("result") != "passed":
            problems.append("experiment must be passed")
        intents = int(experiment.get("intent_signals") or 0)
        if intents < int(exp_gate.get("min_intent_signals") or 0):
            problems.append("not enough intent signals")
        rate = float(experiment.get("price_accepts") or 0) / intents if intents else 0.0
        if rate < float(exp_gate.get("min_price_accept_rate") or 0):
            problems.append("price acceptance below threshold")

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
        if (dossier.get("score") or {}).get("verdict") != "candidate":
            raise PipelineError("cannot approve a dossier below candidate verdict")
    dossier["decision"] = {"status": status, "by": by.strip(), "at": today, "note": str(note or "").strip()}
    dossier.setdefault("history", []).append(
        {"at": today, "stage": dossier.get("stage", ""), "note": f"decision={status} by {by.strip()}"}
    )
    store.save(dossier)
