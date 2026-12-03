"""Config loading and static validation."""

from __future__ import annotations

from . import yaml_lite
from .store import Store

DIMENSION_KEYS = (
    "overseas_paid_proof",
    "china_demand",
    "acquisition",
    "margin",
    "dev_cost",
    "retention",
)


def load(store: Store, name: str) -> dict:
    path = store.config / name
    if not path.exists():
        raise FileNotFoundError(f"missing config: {path}")
    data = yaml_lite.load(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: top level must be a mapping")
    return data


def rubric(store: Store) -> dict:
    return load(store, "scoring.yaml")


def sources(store: Store) -> dict:
    return load(store, "sources.yaml")


def projects(store: Store) -> dict:
    return load(store, "projects.yaml")


def validate(store: Store) -> list[str]:
    errors: list[str] = []
    try:
        data = rubric(store)
    except (yaml_lite.YamlError, ValueError, FileNotFoundError) as exc:
        return [f"config/scoring.yaml: {exc}"]

    weights = data.get("weights")
    if not isinstance(weights, dict) or not weights:
        errors.append("config/scoring.yaml: weights must be a non-empty mapping")
    else:
        for key in DIMENSION_KEYS:
            if key not in weights:
                errors.append(f"config/scoring.yaml: weights.{key} missing")
        extra = set(weights) - set(DIMENSION_KEYS)
        if extra:
            errors.append(f"config/scoring.yaml: unknown dimensions: {sorted(extra)}")
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in weights.values()):
            total = sum(weights.values())
            if abs(total - 100) > 1e-9:
                errors.append(f"config/scoring.yaml: weights sum to {total}, expected 100")
        else:
            errors.append("config/scoring.yaml: weights must be numbers")

    thresholds = data.get("thresholds") or {}
    candidate = thresholds.get("candidate")
    watch = thresholds.get("watch")
    if not isinstance(candidate, (int, float)) or not isinstance(watch, (int, float)):
        errors.append("config/scoring.yaml: thresholds.candidate/watch must be numbers")
    elif not 0 <= watch < candidate <= 100:
        errors.append("config/scoring.yaml: need 0 <= watch < candidate <= 100")

    gates = data.get("gates") or {}
    if not isinstance(gates, dict):
        errors.append("config/scoring.yaml: gates must be a mapping")
    tiers = (data.get("evidence_tiers") or {}).get("pass") or []
    if not tiers or any(str(t).upper() not in ("S", "A", "B", "C", "D") for t in tiers):
        errors.append("config/scoring.yaml: evidence_tiers.pass must list S/A/B/C/D tiers")

    experiment = data.get("experiment") or {}
    for key in ("min_intent_signals", "min_price_accept_rate"):
        if key not in experiment:
            errors.append(f"config/scoring.yaml: experiment.{key} missing")

    for name in ("sources.yaml", "projects.yaml"):
        try:
            load(store, name)
        except (yaml_lite.YamlError, ValueError, FileNotFoundError) as exc:
            errors.append(f"config/{name}: {exc}")

    if store.workflows.exists():
        for path in sorted(store.workflows.glob("*.yaml")):
            try:
                yaml_lite.load(path)
            except yaml_lite.YamlError as exc:
                errors.append(str(exc))

    return errors
