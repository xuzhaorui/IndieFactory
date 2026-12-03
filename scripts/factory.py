#!/usr/bin/env python3
"""Indie Factory CLI: collect, dossier, score, status, check."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import collect as collect_mod  # noqa: E402
from lib import config, dossiers, report, scoring  # noqa: E402
from lib.store import Store  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _store(args) -> Store:
    return Store(args.root)


def _value(text: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def cmd_collect(args) -> int:
    store = _store(args)
    try:
        result = collect_mod.collect(
            store,
            source=args.source,
            days=args.days,
            limit=args.limit,
            today=args.today,
            dry_run=args.dry_run,
        )
    except collect_mod.CollectError as exc:
        print(f"collect failed: {exc}", file=sys.stderr)
        return 1
    if args.dry_run:
        for item in result["preview"]:
            print(f"{item['category']:<16} {item['name'][:40]:<42} {item['url']}")
            for flag in item["flags"]:
                print(f"    {flag}")
        print(f"dry-run: {len(result['preview'])} record(s), nothing written")
        return 0
    print(f"created {len(result['created'])}: {', '.join(result['created']) or '-'}")
    if result["skipped"]:
        print(f"skipped {len(result['skipped'])} duplicate(s)")
        for item in result["skipped"]:
            print(f"  - {item['name']} ({item['url']})")
    print(f"batch: {result['batch']}")
    return 0


def cmd_dossier(args) -> int:
    store = _store(args)
    if args.action == "new":
        dossier = dossiers.new_dossier(
            store,
            name=args.name,
            url=args.url,
            source=args.source,
            tagline=args.tagline or "",
            category=args.category or "unknown",
            today=args.today or date.today().isoformat(),
        )
        store.ensure()
        store.save(dossier)
        print(dossier["id"])
        return 0
    if args.action == "set":
        dossier = store.load(args.id)
        dossiers.set_path(dossier, args.path, _value(args.value))
        _log(dossier, args.path, args.today)
        store.save(dossier)
        print(f"{args.id}.{args.path} updated")
        return 0
    if args.action == "add":
        dossier = store.load(args.id)
        dossiers.add_path(dossier, args.path, _value(args.value))
        _log(dossier, args.path, args.today)
        store.save(dossier)
        print(f"{args.id}.{args.path} appended")
        return 0
    if args.action == "show":
        print(json.dumps(store.load(args.id), ensure_ascii=False, indent=2))
        return 0
    if args.action == "list":
        rows = []
        for dossier in store.dossiers():
            verdict = (dossier.get("score") or {}).get("verdict", "pending")
            if args.verdict and verdict != args.verdict:
                continue
            if args.stage and dossier.get("stage") != args.stage:
                continue
            total = (dossier.get("score") or {}).get("total")
            rows.append((total, dossier["id"], verdict, dossier["stage"], dossier["name"]))
        rows.sort(key=lambda r: (r[0] is None, -(r[0] or 0), r[1]))
        for total, opp_id, verdict, stage, name in rows:
            shown = "-" if total is None else f"{total:.1f}"
            print(f"{shown:>5}  {verdict:<9} {stage:<10} {opp_id:<36} {name}")
        if not rows:
            print("no dossiers")
        return 0
    raise SystemExit(f"unknown action: {args.action}")


def _log(dossier: dict, path: str, today: str | None) -> None:
    dossier.setdefault("history", []).append(
        {"at": today or date.today().isoformat(), "stage": dossier.get("stage", ""), "note": f"field updated: {path}"}
    )


def cmd_score(args) -> int:
    store = _store(args)
    rubric = config.rubric(store)
    today = args.today or date.today().isoformat()
    only = args.ids or None
    if not only and not args.all:
        print("pass dossier ids or --all", file=sys.stderr)
        return 2
    try:
        rows = scoring.score_all(store, rubric, today, only)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    for path in report.write_views(store, rows, today):
        print(f"wrote {path}")
    candidates = [r for r in rows if r["verdict"] == "candidate"]
    print(f"scored {len(rows)}: {len(candidates)} candidate(s)")
    for row in rows[:5]:
        total = "-" if row["total"] is None else f"{row['total']:.1f}"
        print(f"  {total:>5}  {row['verdict']:<9} {row['name'][:40]}")
    return 0


def cmd_status(args) -> int:
    store = _store(args)
    dossiers_all = store.dossiers()
    if not dossiers_all:
        print("工厂为空。先运行 collect 或 dossier new。")
        return 0
    stages: dict[str, int] = {}
    verdicts: dict[str, int] = {}
    for dossier in dossiers_all:
        stages[dossier.get("stage", "?")] = stages.get(dossier.get("stage", "?"), 0) + 1
        verdict = (dossier.get("score") or {}).get("verdict", "pending")
        verdicts[verdict] = verdicts.get(verdict, 0) + 1
    print(f"档案 {len(dossiers_all)}")
    print("阶段 " + "  ".join(f"{k}={v}" for k, v in sorted(stages.items())))
    print("判定 " + "  ".join(f"{k}={v}" for k, v in sorted(verdicts.items())))

    ranked = sorted(
        (d for d in dossiers_all if (d.get("score") or {}).get("total") is not None),
        key=lambda d: -(d["score"]["total"]),
    )
    for dossier in ranked[:5]:
        score = dossier["score"]
        print(f"  {score['total']:>5.1f}  {score['verdict']:<9} {dossier['name'][:40]}  {dossier['id']}")

    batches = sorted(store.opps.glob("*.json"))
    dated = [p for p in batches if len(p.stem) == 10 and p.stem[4] == "-"]
    if dated:
        print(f"最近批次 {dated[-1].stem}")
    return 0


def cmd_check(args) -> int:
    store = _store(args)
    errors = config.validate(store)
    dossiers_all = store.dossiers()
    for dossier in dossiers_all:
        for error in dossiers.validate(dossier):
            errors.append(f"{dossier.get('id', '?')}: {error}")
        if dossier.get("score", {}).get("total") is not None:
            expected = scoring.evaluate(dossier, config.rubric(store))
            stored = dossier["score"].get("total")
            if expected["total"] is not None and abs(expected["total"] - float(stored)) > 0.05:
                errors.append(f"{dossier['id']}: score drift, stored={stored} computed={expected['total']}")
    if errors:
        print(f"{len(errors)} problem(s):")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(f"ok: {len(dossiers_all)} dossier(s), configs and workflows valid")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory.py", description="Indie Factory toolchain")
    parser.add_argument("--root", default=str(ROOT), help="repo root (default: this repo)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_collect = sub.add_parser("collect", help="collect new opportunities")
    p_collect.add_argument("--source", required=True, choices=["manual", "producthunt", "rss"])
    p_collect.add_argument("--days", type=int, default=7)
    p_collect.add_argument("--limit", type=int, default=20)
    p_collect.add_argument("--today", help="override date, YYYY-MM-DD")
    p_collect.add_argument("--dry-run", action="store_true")
    p_collect.set_defaults(func=cmd_collect)

    p_dossier = sub.add_parser("dossier", help="dossier operations")
    dossier_sub = p_dossier.add_subparsers(dest="action", required=True)
    p_new = dossier_sub.add_parser("new")
    p_new.add_argument("--name", required=True)
    p_new.add_argument("--url", required=True)
    p_new.add_argument("--source", default="manual")
    p_new.add_argument("--tagline", default="")
    p_new.add_argument("--category", default="unknown")
    p_new.add_argument("--today")
    p_set = dossier_sub.add_parser("set")
    p_set.add_argument("id")
    p_set.add_argument("path")
    p_set.add_argument("value")
    p_set.add_argument("--today")
    p_add = dossier_sub.add_parser("add")
    p_add.add_argument("id")
    p_add.add_argument("path")
    p_add.add_argument("value")
    p_add.add_argument("--today")
    p_show = dossier_sub.add_parser("show")
    p_show.add_argument("id")
    p_list = dossier_sub.add_parser("list")
    p_list.add_argument("--verdict")
    p_list.add_argument("--stage")
    p_dossier.set_defaults(func=cmd_dossier)

    p_score = sub.add_parser("score", help="compute totals, gates, views")
    p_score.add_argument("ids", nargs="*")
    p_score.add_argument("--all", action="store_true")
    p_score.add_argument("--today")
    p_score.set_defaults(func=cmd_score)

    p_status = sub.add_parser("status", help="factory overview")
    p_status.set_defaults(func=cmd_status)

    p_check = sub.add_parser("check", help="validate configs, dossiers, score drift")
    p_check.set_defaults(func=cmd_check)

    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
