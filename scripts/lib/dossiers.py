"""Dossier creation, dot-path access, schema validation and ID rules."""

from __future__ import annotations

import hashlib
import re

from .store import Store

SCHEMA = "indie-factory/dossier@2"
STAGES = (
    "discovered",
    "validated",
    "researched",
    "scored",
    "experiment",
    "planned",
    "building",
    "released",
    "growing",
    "retired",
    "rejected",
)
DECISIONS = ("pending", "approved", "rejected")
TIERS = ("S", "A", "B", "C", "D")
EVIDENCE_KINDS = ("revenue", "pricing-page", "users", "review", "churn", "other")
SIGNAL_PLATFORMS = ("xiaohongshu", "wechat-search", "douyin", "bilibili", "weibo", "zhihu", "other")
INTENTS = ("high", "medium", "low")
COMPLIANCE = ("ok", "blocked", "unknown")
EXPERIMENT_RESULTS = ("pending", "passed", "failed")

# 写入这些路径会被拒绝，必须走 decision / advance / score 命令。
PROTECTED_PATHS = (
    "schema",
    "id",
    "stage",
    "history",
    "decision",
    "score.total",
    "score.verdict",
    "score.blockers",
    "score.vetoes",
    "score.computed_at",
    "score.rubric_version",
    "unit_economics.net_margin_cny",
    "unit_economics.computed_at",
)


def slugify(name: str) -> str:
    ascii_name = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return ascii_name[:40] or "opp"


def canonical_url(url: str) -> str:
    from urllib.parse import parse_qsl, urlencode, urlsplit

    parts = urlsplit(url.strip())
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = parts.path.rstrip("/")
    tracking = {"ref", "source", "spm_id_from", "fbclid", "gclid", "xsec_source", "share_from"}
    query = urlencode(
        sorted(
            (key, value)
            for key, value in parse_qsl(parts.query, keep_blank_values=True)
            if not key.lower().startswith("utm_") and key.lower() not in tracking
        )
    )
    base = f"{parts.scheme.lower()}://{host}{path}".rstrip("/") or url.strip().lower()
    return f"{base}?{query}" if query else base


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
    return {
        "schema": SCHEMA,
        "id": make_id(name, url),
        "name": name.strip(),
        "url": url.strip(),
        "source": source,
        "first_seen": today,
        "last_seen": today,
        "stage": "discovered",
        "product": {
            "tagline": tagline.strip(),
            "category": category,
            "pricing": [],
            "traction": {"votes": 0, "comments": 0, "history": [{"date": today, "votes": 0, "comments": 0}]},
            "flags": [],
            "evidence": [],
        },
        "china": {
            "demand_signals": [],
            "willingness_to_pay": [],
            "competitors": [],
            "localization": {},
            "compliance": {"status": "unknown", "note": ""},
            "free_alternative_sufficient": False,
        },
        "unit_economics": {
            "price_cny": None,
            "paid_rate": None,
            "ai_cost_cny_per_active_month": None,
            "fixed_cost_cny_month": 0,
            "platform_fee_rate": 0,
            "refund_rate": 0,
            "ad_ecpm_cny": 0,
            "ad_impressions_per_active": 0,
            "monthly_active_assumption": 1000,
            "net_margin_cny": None,
            "computed_at": None,
        },
        "experiment": {
            "result": "pending",
            "channel": "",
            "started_at": "",
            "ended_at": "",
            "reach": 0,
            "intent_signals": 0,
            "price_accepts": 0,
            "notes": "",
            "evidence": [],
        },
        "score": {
            "rubric_version": None,
            "dimensions": {},
            "total": None,
            "verdict": "pending",
            "blockers": [],
            "vetoes": [],
            "computed_at": None,
        },
        "decision": {"status": "pending", "by": None, "at": None, "note": ""},
        "history": [{"at": today, "stage": "discovered", "note": f"source={source}"}],
    }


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


def is_protected(path: str) -> bool:
    return any(path == item or path.startswith(item + ".") for item in PROTECTED_PATHS)


def set_path(obj: dict, path: str, value) -> None:
    if is_protected(path):
        raise ValueError(f"{path} is managed by commands, not dossier set")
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


def citation_pool(dossier: dict) -> set[str]:
    urls: set[str] = set()
    product = dossier.get("product") or {}
    china = dossier.get("china") or {}
    for item in product.get("evidence") or []:
        if (item or {}).get("url"):
            urls.add(canonical_url(item["url"]))
    for key in ("demand_signals", "willingness_to_pay", "competitors"):
        for item in china.get(key) or []:
            if (item or {}).get("url"):
                urls.add(canonical_url(item["url"]))
    for item in (dossier.get("experiment") or {}).get("evidence") or []:
        if (item or {}).get("url"):
            urls.add(canonical_url(item["url"]))
    return urls


def experiment_stats(experiment: dict) -> dict:
    """Count unique intent and price-accept evidence, ignoring self-reported totals."""
    intents: set[str] = set()
    accepts: set[str] = set()
    for item in (experiment or {}).get("evidence") or []:
        if not isinstance(item, dict):
            continue
        url = canonical_url(str(item.get("url") or ""))
        if not url:
            continue
        kind = str(item.get("kind") or "intent")
        if kind == "price_accept":
            accepts.add(url)
            intents.add(url)
        elif kind == "intent":
            intents.add(url)
    return {
        "intents": len(intents),
        "accepts": len(accepts),
        "price_accept_rate": (len(accepts) / len(intents)) if intents else 0.0,
    }


def validate(dossier: dict) -> list[str]:
    errors: list[str] = []
    for key in (
        "schema",
        "id",
        "name",
        "url",
        "source",
        "first_seen",
        "last_seen",
        "stage",
        "product",
        "china",
        "unit_economics",
        "experiment",
        "score",
        "decision",
        "history",
    ):
        if key not in dossier:
            errors.append(f"missing field: {key}")
    if errors:
        return errors
    if dossier["schema"] != SCHEMA:
        errors.append(f"schema must be {SCHEMA}, run a migration")
    if dossier["stage"] not in STAGES:
        errors.append(f"invalid stage: {dossier['stage']}")
    if dossier["decision"].get("status") not in DECISIONS:
        errors.append("decision.status must be pending|approved|rejected")
    if not isinstance(dossier["history"], list) or not dossier["history"]:
        errors.append("history must be a non-empty list")

    product = dossier["product"]
    evidence = product.get("evidence")
    if not isinstance(evidence, list):
        errors.append("product.evidence must be a list")
        evidence = []
    for idx, item in enumerate(evidence):
        if not isinstance(item, dict):
            errors.append(f"product.evidence[{idx}] must be an object")
            continue
        for field in ("kind", "tier", "url", "quote", "observed_at"):
            if not str(item.get(field) or "").strip():
                errors.append(f"product.evidence[{idx}].{field} is empty")
        if item.get("kind") and item["kind"] not in EVIDENCE_KINDS:
            errors.append(f"product.evidence[{idx}].kind invalid: {item['kind']}")
        if item.get("tier") and item["tier"] not in TIERS:
            errors.append(f"product.evidence[{idx}].tier invalid: {item['tier']}")

    china = dossier["china"]
    for idx, item in enumerate(china.get("demand_signals") or []):
        for field in ("platform", "url", "quote", "observed_at"):
            if not str((item or {}).get(field) or "").strip():
                errors.append(f"china.demand_signals[{idx}].{field} is empty")
        platform = (item or {}).get("platform")
        if platform and platform not in SIGNAL_PLATFORMS:
            errors.append(f"china.demand_signals[{idx}].platform invalid: {platform}")
        intent = (item or {}).get("intent")
        if intent and intent not in INTENTS:
            errors.append(f"china.demand_signals[{idx}].intent invalid: {intent}")
    for idx, item in enumerate(china.get("willingness_to_pay") or []):
        for field in ("url", "quote", "observed_at"):
            if not str((item or {}).get(field) or "").strip():
                errors.append(f"china.willingness_to_pay[{idx}].{field} is empty")
    for idx, item in enumerate(china.get("competitors") or []):
        if not isinstance(item, dict):
            errors.append(f"china.competitors[{idx}] must be an object")
            continue
        for field in ("name", "url", "pricing"):
            if not str(item.get(field) or "").strip():
                errors.append(f"china.competitors[{idx}].{field} is empty")
    compliance = (china.get("compliance") or {}).get("status")
    if compliance and compliance not in COMPLIANCE:
        errors.append("china.compliance.status must be ok|blocked|unknown")

    experiment = dossier.get("experiment") or {}
    if experiment.get("result") not in EXPERIMENT_RESULTS:
        errors.append("experiment.result must be pending|passed|failed")
    for idx, item in enumerate(experiment.get("evidence") or []):
        if not isinstance(item, dict):
            errors.append(f"experiment.evidence[{idx}] must be an object")
            continue
        for field in ("url", "quote", "observed_at"):
            if not str(item.get(field) or "").strip():
                errors.append(f"experiment.evidence[{idx}].{field} is empty")
        kind = item.get("kind")
        if kind and kind not in ("intent", "price_accept"):
            errors.append(f"experiment.evidence[{idx}].kind must be intent|price_accept")

    dims = dossier["score"].get("dimensions")
    if not isinstance(dims, dict):
        errors.append("score.dimensions must be an object")
        dims = {}
    pool = citation_pool(dossier)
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
        citations = item.get("citations")
        if citations is not None and not isinstance(citations, list):
            errors.append(f"score.dimensions.{key}.citations must be a list")
        else:
            for url in citations or []:
                if canonical_url(str(url)) not in pool:
                    errors.append(f"score.dimensions.{key}.citations not in dossier: {url}")
    return errors
