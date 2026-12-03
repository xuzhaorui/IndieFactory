"""Opportunity collection: manual inbox, Product Hunt GraphQL, Product Hunt RSS.

Only official APIs, RSS and manual imports are used. Nothing here bypasses a
login wall or scrapes a rendered page.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from datetime import date, timedelta
from xml.etree import ElementTree

from . import config, dossiers
from .store import Store

PH_QUERY = """
query ($after: DateTime, $first: Int) {
  posts(order: RANKING, postedAfter: $after, first: $first) {
    edges {
      node {
        id
        name
        tagline
        url
        website
        votesCount
        commentsCount
      }
    }
  }
}
"""


class CollectError(RuntimeError):
    pass


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()


def classify(text: str, hints: dict, exclusions: list[str]) -> tuple[str, list[str]]:
    haystack = text.lower()
    category = "unknown"
    for key, keywords in (hints or {}).items():
        if any(str(word).lower() in haystack for word in (keywords or [])):
            category = key
            break
    flags = [f"excluded:{word}" for word in (exclusions or []) if str(word).lower() in haystack]
    return category, flags


def build_record(
    raw: dict,
    *,
    source: str,
    hints: dict,
    exclusions: list[str],
    today: str,
) -> dict:
    name = _clean(str(raw.get("name") or ""))
    url = str(raw.get("url") or raw.get("website") or "").strip()
    if not name or not url:
        raise CollectError(f"{source}: record needs name and url: {raw!r}")
    tagline = _clean(str(raw.get("tagline") or raw.get("description") or ""))
    category, flags = classify(f"{name} {tagline}", hints, exclusions)
    dossier = dossiers.build(
        name=name,
        url=url,
        source=source,
        tagline=tagline,
        category=category,
        today=today,
    )
    dossier["product"]["flags"] = flags
    traction = dossier["product"].setdefault("traction", {})
    votes = raw.get("votes")
    comments = raw.get("comments")
    if isinstance(votes, (int, float)) and not isinstance(votes, bool):
        traction["votes"] = int(votes)
    if isinstance(comments, (int, float)) and not isinstance(comments, bool):
        traction["comments"] = int(comments)
    history = traction.setdefault("history", [])
    entry = {"date": today, "votes": int(traction.get("votes") or 0), "comments": int(traction.get("comments") or 0)}
    if history and history[-1].get("date") == today:
        history[-1] = entry
    else:
        history.append(entry)
    dossier["raw"] = {
        key: raw[key]
        for key in ("id", "name", "tagline", "url", "website", "votes", "comments", "published")
        if key in raw
    }
    return dossier


def ingest(store: Store, records: list[dict], source: str, today: str) -> dict:
    store.ensure()
    existing = store.dossiers()
    by_url = {dossiers.canonical_url(d["url"]): d for d in existing if d.get("url")}
    by_name = {dossiers.slugify(d["name"]): d for d in existing if d.get("name")}

    created: list[str] = []
    updated: list[str] = []
    skipped: list[dict] = []
    for dossier in records:
        url_key = dossiers.canonical_url(dossier["url"])
        name_key = dossiers.slugify(dossier["name"])
        match = by_url.get(url_key) or by_name.get(name_key)
        if match is not None:
            changed = _record_snapshot(match, dossier, today)
            if changed:
                store.save(match)
                updated.append(match["id"])
            skipped.append(
                {"name": dossier["name"], "url": dossier["url"], "reason": "duplicate", "updated": changed}
            )
            continue
        dossier["id"] = dossiers.allocate_id(store, dossier["name"], dossier["url"])
        store.save(dossier)
        created.append(dossier["id"])
        by_url[url_key] = dossier
        by_name[name_key] = dossier

    batch = store.load_batch(today)
    batch["sources"] = sorted(set(batch.get("sources") or []) | {source})
    batch["ids"] = list(dict.fromkeys((batch.get("ids") or []) + created))
    store.write_view(f"opportunities/{today}.json", batch)

    return {"created": created, "updated": updated, "skipped": skipped, "batch": str(store.batch_path(today))}


def _record_snapshot(dossier: dict, fresh: dict, today: str) -> bool:
    """Refresh last_seen and append a traction snapshot for growth trends."""
    dossier["last_seen"] = today
    incoming = (fresh.get("product") or {}).get("traction") or {}
    votes = incoming.get("votes")
    comments = incoming.get("comments")
    if votes is None and comments is None:
        return True
    traction = dossier.setdefault("product", {}).setdefault("traction", {})
    history = traction.setdefault("history", [])
    entry = {"date": today, "votes": int(votes or 0), "comments": int(comments or 0)}
    if history and history[-1].get("date") == today:
        history[-1] = entry
    else:
        history.append(entry)
    traction["votes"] = entry["votes"]
    traction["comments"] = entry["comments"]
    return True



def manual_records(inbox_dir) -> list[dict]:
    records: list[dict] = []
    if not inbox_dir.exists():
        return records
    for path in sorted(inbox_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        items = payload.get("records") if isinstance(payload, dict) else payload
        if not isinstance(items, list):
            raise CollectError(f"{path}: expected a list or {{'records': [...]}}")
        records.extend(item for item in items if isinstance(item, dict))
    return records


def producthunt_records(token: str, days: int, limit: int, api: str) -> list[dict]:
    after = (date.today() - timedelta(days=days)).isoformat() + "T00:00:00Z"
    body = json.dumps({"query": PH_QUERY, "variables": {"after": after, "first": limit}}).encode()
    request = urllib.request.Request(
        api,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise CollectError(f"Product Hunt API {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise CollectError(f"Product Hunt API unreachable: {exc.reason}") from exc

    if payload.get("errors"):
        raise CollectError(f"Product Hunt API errors: {payload['errors']}")
    edges = (((payload.get("data") or {}).get("posts") or {}).get("edges")) or []
    records = []
    for edge in edges:
        node = (edge or {}).get("node") or {}
        records.append(
            {
                "id": node.get("id"),
                "name": node.get("name"),
                "tagline": node.get("tagline"),
                "url": node.get("url"),
                "website": node.get("website"),
                "votes": node.get("votesCount"),
                "comments": node.get("commentsCount"),
            }
        )
    return records


def rss_records(feed: str, limit: int) -> list[dict]:
    request = urllib.request.Request(feed, headers={"User-Agent": "indie-factory/0.1"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            xml_bytes = response.read()
    except urllib.error.URLError as exc:
        raise CollectError(f"RSS unreachable: {exc.reason}") from exc

    try:
        root = ElementTree.fromstring(xml_bytes)
    except ElementTree.ParseError as exc:
        raise CollectError(f"RSS parse failed: {exc}") from exc

    atom_ns = "{http://www.w3.org/2005/Atom}"
    entries = root.findall(f".//{atom_ns}entry")
    if entries:
        records = []
        for entry in entries:
            title = _clean(entry.findtext(f"{atom_ns}title") or "")
            link = ""
            for node in entry.findall(f"{atom_ns}link"):
                if node.get("rel") in (None, "alternate"):
                    link = (node.get("href") or "").strip()
                    break
            if not link or not title:
                continue
            body = entry.findtext(f"{atom_ns}content") or entry.findtext(f"{atom_ns}summary") or ""
            records.append(
                {
                    "name": title,
                    "tagline": _clean(body),
                    "url": link,
                    "published": (entry.findtext(f"{atom_ns}published") or "").strip(),
                }
            )
            if len(records) >= limit:
                break
        return records

    records = []
    for item in root.iter("item"):
        link = (item.findtext("link") or "").strip()
        title = _clean(item.findtext("title") or "")
        if not link or not title:
            continue
        records.append(
            {
                "name": title,
                "tagline": _clean(item.findtext("description") or ""),
                "url": link,
                "published": (item.findtext("pubDate") or "").strip(),
            }
        )
        if len(records) >= limit:
            break
    return records


def collect(
    store: Store,
    *,
    source: str,
    days: int = 7,
    limit: int = 20,
    inbox=None,
    today: str | None = None,
    dry_run: bool = False,
) -> dict:
    today = today or date.today().isoformat()
    cfg = config.sources(store)
    hints = cfg.get("category_hints") or {}
    exclusions = (cfg.get("exclusions") or {}).get("keywords") or []
    ph = cfg.get("producthunt") or {}

    if source == "manual":
        raw_records = manual_records(inbox or store.inbox)
    elif source == "producthunt":
        token_env = str(ph.get("token_env") or "PH_API_TOKEN")
        token = os.environ.get(token_env, "").strip()
        if not token:
            raise CollectError(f"missing env {token_env} for Product Hunt API")
        raw_records = producthunt_records(
            token, days, limit, str(ph.get("api") or "https://api.producthunt.com/v2/api/graphql")
        )
    elif source == "rss":
        raw_records = rss_records(str(ph.get("rss") or "https://www.producthunt.com/feed"), limit)
    else:
        raise CollectError(f"unknown source: {source}")

    normalized = [
        build_record(item, source=source, hints=hints, exclusions=exclusions, today=today)
        for item in raw_records
    ]
    if dry_run:
        return {
            "created": [],
            "updated": [],
            "skipped": [],
            "preview": [
                {"name": r["name"], "url": r["url"], "category": r["product"]["category"], "flags": r["product"]["flags"]}
                for r in normalized
            ],
        }
    return ingest(store, normalized, source, today)


def list_sources(store: Store) -> list[dict]:
    cfg = config.sources(store)
    return cfg.get("catalog") or []
