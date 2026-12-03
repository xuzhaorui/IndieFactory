"""Dossier creation, dot-path access and schema validation."""

from __future__ import annotations

import hashlib
import re

from .store import Store

SCHEMA = "indie-factory/dossier@1"
STAGES = (
    "discovered",
    "validated",
    "researched",
    "candidate",
    "building",
    "review",
    "released",
    "growing",
    "retired",
    "rejected",
)
DECISIONS = ("pending", "approved", "rejected")
EVIDENCE_KINDS = ("revenue", "pricing-page", "users", "review", "churn", "other")
SIGNAL_PLATFORMS = ("xiaohongshu", "wechat-search", "douyin", "bilibili", "weibo", "other")


def slugify(name: str) -> str:
    ascii_name = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return ascii_name[:40] or "opp"


def canonical_url(url: str) -> str:
    from urllib.parse import urlsplit

    parts = urlsplit(url.strip())
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = parts.path.rstrip("/")
    return f"{parts.scheme.lower()}://{host}{path}".rstrip("/") or url.strip().lower()


def make_id(name: str, url: str) -> str:
    return f"{slugify(name)}-{hashlib.sha1(canonical_url(url).encode()).hexdigest()[:6]}"


def allocate_id(store: Store, name: str, url: str) -> str:
    base = make_id(name, url)
    opp_id = base
    suffix = 2
    while store.dossier_path(opp_id).exists():
        opp_id = f"{base}-{suffix}"
        suffix += 1
    return opp_id


def build(
    *,
    name: str,
    url: str,
    source: str,
    tagline: str = "",
    category: str = "unknown",
    today: str,
) -> dict:
    dossier = {
        "schema": SCHEMA,
        "id": make_id(name, url),
        "name": name.strip(),
        "url": url.strip(),
        "source": source,
        "first_seen": today,
        "stage": "discovered",
        "product": {
            "tagline": tagline.strip(),
            "category": category,
            "pricing": [],
            "traction": {},
            "flags": [],
            "evidence": [],
        },
        "china": {"demand_signals": [], "competitors": [], "localization": {}},
        "score": {
            "rubric_version": None,
            "dimensions": {},
            "total": None,
            "verdict": "pending",
            "blockers": [],
            "computed_at": None,
        },
        "decision": {"status": "pending", "by": None, "at": None, "note": ""},
        "history": [{"at": today, "stage": "discovered", "note": f"source={source}"}],
    }
    return dossier


def new_dossier(
    store: Store,
    *,
    name: str,
    url: str,
    source: str,
    tagline: str = "",
    category: str = "unknown",
    today: str,
) -> dict:
    dossier = build(name=name, url=url, source=source, tagline=tagline, category=category, today=today)
    dossier["id"] = allocate_id(store, name, url)
    return dossier


def get_path(obj: dict, path: str):
    current = obj
    for key in path.split("."):
        if not isinstance(current, dict) or key not in current:
            raise KeyError(path)
        current = current[key]
    return current


def set_path(obj: dict, path: str, value) -> None:
    keys = path.split(".")
    current = obj
    for key in keys[:-1]:
        nxt = current.get(key)
        if not isinstance(nxt, dict):
            nxt = {}
            current[key] = nxt
        current = nxt
    current[keys[-1]] = value


def add_path(obj: dict, path: str, value) -> None:
    keys = path.split(".")
    current = obj
    for key in keys[:-1]:
        nxt = current.get(key)
        if not isinstance(nxt, dict):
            nxt = {}
            current[key] = nxt
        current = nxt
    target = current.get(keys[-1])
    if target is None:
        target = []
        current[keys[-1]] = target
    if not isinstance(target, list):
        raise ValueError(f"{path} is not a list")
    target.append(value)


def validate(dossier: dict) -> list[str]:
    errors: list[str] = []
    for key in ("schema", "id", "name", "url", "source", "first_seen", "stage", "product", "china", "score", "decision", "history"):
        if key not in dossier:
            errors.append(f"missing field: {key}")
    if errors:
        return errors
    if dossier["schema"] != SCHEMA:
        errors.append(f"schema must be {SCHEMA}")
    if dossier["stage"] not in STAGES:
        errors.append(f"invalid stage: {dossier['stage']}")
    if dossier["decision"].get("status") not in DECISIONS:
        errors.append("decision.status must be pending|approved|rejected")
    if not isinstance(dossier["history"], list) or not dossier["history"]:
        errors.append("history must be a non-empty list")

    evidence = dossier["product"].get("evidence")
    if not isinstance(evidence, list):
        errors.append("product.evidence must be a list")
    else:
        for idx, item in enumerate(evidence):
            if not isinstance(item, dict):
                errors.append(f"product.evidence[{idx}] must be an object")
                continue
            for field in ("kind", "url", "quote", "observed_at", "strength"):
                if not str(item.get(field) or "").strip():
                    errors.append(f"product.evidence[{idx}].{field} is empty")
            if item.get("kind") and item["kind"] not in EVIDENCE_KINDS:
                errors.append(f"product.evidence[{idx}].kind invalid: {item['kind']}")
            if item.get("strength") and item["strength"] not in ("weak", "medium", "strong"):
                errors.append(f"product.evidence[{idx}].strength invalid: {item['strength']}")

    china = dossier["china"]
    for idx, item in enumerate(china.get("demand_signals") or []):
        for field in ("platform", "url", "quote", "observed_at"):
            if not str((item or {}).get(field) or "").strip():
                errors.append(f"china.demand_signals[{idx}].{field} is empty")
        platform = (item or {}).get("platform")
        if platform and platform not in SIGNAL_PLATFORMS:
            errors.append(f"china.demand_signals[{idx}].platform invalid: {platform}")
    for idx, item in enumerate(china.get("competitors") or []):
        if not isinstance(item, dict):
            errors.append(f"china.competitors[{idx}] must be an object")
            continue
        for field in ("name", "url", "pricing"):
            if not str(item.get(field) or "").strip():
                errors.append(f"china.competitors[{idx}].{field} is empty")

    dims = dossier["score"].get("dimensions")
    if not isinstance(dims, dict):
        errors.append("score.dimensions must be an object")
    else:
        for key, item in dims.items():
            if not isinstance(item, dict):
                errors.append(f"score.dimensions.{key} must be an object")
                continue
            score = item.get("score")
            if not isinstance(score, (int, float)) or isinstance(score, bool):
                errors.append(f"score.dimensions.{key}.score must be a number")
            elif not 0 <= score <= 100:
                errors.append(f"score.dimensions.{key}.score out of range")
            if not str(item.get("reason") or "").strip():
                errors.append(f"score.dimensions.{key}.reason is empty")
    return errors
