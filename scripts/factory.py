#!/usr/bin/env python3
"""Indie Factory CLI: collect, dossier, decision, score, workflow, status, check."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import collect as collect_mod  # noqa: E402
from lib import config, dossiers, pipeline, privacy, report, scoring, yaml_lite  # noqa: E402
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
    print(f"updated {len(result['updated'])} snapshot(s): {', '.join(result['updated']) or '-'}")
    if result["skipped"]:
        print(f"skipped {len(result['skipped'])} duplicate(s)")
        for item in result["skipped"]:
            print(f"  - {item['name']} ({item['url']}) updated={item['updated']}")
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
    if args.action == "advance":
        dossier = store.load(args.id)
        pipeline.advance(store, dossier, args.stage, config.rubric(store), args.today)
        print(f"{args.id}: {args.stage}")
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


def cmd_decision(args) -> int:
    store = _store(args)
    dossier = store.load(args.id)
    pipeline.decide(store, dossier, args.status, args.by, args.note, args.today)
    print(f"{args.id}: decision={args.status} by {args.by}")
    return 0


def cmd_score(args) -> int:
    store = _store(args)
    rubric = config.rubric(store)
    today = args.today or date.today().isoformat()
    rows = scoring.score_all(store, rubric, today)
    for path in report.write_views(store, rows, today):
        print(f"wrote {path}")
    candidates = [r for r in rows if r["verdict"] == "candidate"]
    vetoed = [r for r in rows if r["vetoes"]]
    print(f"scored {len(rows)}: {len(candidates)} candidate(s), {len(vetoed)} vetoed")
    for row in rows[:5]:
        total = "-" if row["total"] is None else f"{row['total']:.1f}"
        print(f"  {total:>5}  {row['verdict']:<9} {row['name'][:40]}")
    return 0


def cmd_sources(args) -> int:
    store = _store(args)
    for item in collect_mod.list_sources(store):
        print(f"{item.get('mode', '?'):<6} {item.get('name', '?'):<22} {item.get('signal', '')}")
        if item.get("command"):
            print(f"       {item['command']}")
    return 0


def cmd_workflow(args) -> int:
    store = _store(args)
    if args.action == "list":
        for path in sorted(store.workflows.glob("*.yaml")):
            data = yaml_lite.load(path)
            steps = data.get("steps") or []
            print(f"{path.stem:<16} {str(data.get('cadence') or '-'):<8} {len(steps)} steps  {data.get('goal', '')}")
        return 0

    path = store.workflows / f"{args.name}.yaml"
    if not path.exists():
        print(f"no workflow: {args.name}", file=sys.stderr)
        return 1
    data = yaml_lite.load(path)
    print(f"workflow {args.name}: {data.get('goal', '')}")
    for step in data.get("steps") or []:
        step_id = step.get("id", "?")
        command = step.get("run")
        if not command:
            print(f"  skip {step_id}: {step.get('action') or step.get('note') or 'manual'}")
            continue
        print(f"  run  {step_id}: {command}")
        if args.dry_run:
            continue
        result = subprocess.run(command, shell=True, cwd=str(store.root))
        if result.returncode != 0:
            print(f"step {step_id} failed with exit {result.returncode}", file=sys.stderr)
            return result.returncode
    if data.get("human_checkpoints"):
        print("human checkpoints:")
        for item in data["human_checkpoints"]:
            print(f"  - {item}")
    return 0


def cmd_status(args) -> int:
    store = _store(args)
    dossiers_all = store.dossiers()
    if not dossiers_all:
        print("工厂为空。先运行 collect 或 dossier new。")
        return 0
    stages: dict[str, int] = {}
    verdicts: dict[str, int] = {}
    vetoed = 0
    for dossier in dossiers_all:
        stages[dossier.get("stage", "?")] = stages.get(dossier.get("stage", "?"), 0) + 1
        verdict = (dossier.get("score") or {}).get("verdict", "pending")
        verdicts[verdict] = verdicts.get(verdict, 0) + 1
        if (dossier.get("score") or {}).get("vetoes"):
            vetoed += 1
    print(f"档案 {len(dossiers_all)} | 否决 {vetoed}")
    print("阶段 " + "  ".join(f"{k}={v}" for k, v in sorted(stages.items())))
    print("判定 " + "  ".join(f"{k}={v}" for k, v in sorted(verdicts.items())))

    ranked = sorted(
        (
            d
            for d in dossiers_all
            if (d.get("score") or {}).get("total") is not None and d.get("stage") in report.ACTIVE_STAGES
        ),
        key=lambda d: -(d["score"]["total"]),
    )
    for dossier in ranked[:5]:
        score = dossier["score"]
        print(f"  {score['total']:>5.1f}  {score['verdict']:<9} {dossier['name'][:40]}  {dossier['id']}")

    dated = [p for p in sorted(store.opps.glob("*.json")) if len(p.stem) == 10 and p.stem[4] == "-"]
    if dated:
        print(f"最近批次 {dated[-1].stem}")
    return 0


def cmd_check(args) -> int:
    store = _store(args)
    errors = config.validate(store)
    rubric = config.rubric(store)
    for dossier in store.dossiers():
        for error in dossiers.validate(dossier):
            errors.append(f"{dossier.get('id', '?')}: {error}")
        expected = scoring.evaluate(dossier, rubric)
        stored_total = (dossier.get("score") or {}).get("total")
        if expected["total"] is not None and stored_total is not None:
            if abs(expected["total"] - float(stored_total)) > 0.05:
                errors.append(f"{dossier['id']}: score drift, stored={stored_total} computed={expected['total']}")
        stored_verdict = (dossier.get("score") or {}).get("verdict")
        if stored_verdict and stored_verdict != expected["verdict"]:
            errors.append(f"{dossier['id']}: verdict drift, stored={stored_verdict} computed={expected['verdict']}")
        stored_econ = (dossier.get("unit_economics") or {}).get("net_margin_cny")
        if expected["econ"]["ok"] and stored_econ is not None:
            if abs(expected["econ"]["net_margin_cny"] - float(stored_econ)) > 0.05:
                errors.append(f"{dossier['id']}: unit economics drift")
        if (dossier.get("decision") or {}).get("status") == "approved" and expected["verdict"] != "candidate":
            errors.append(f"{dossier['id']}: approved but verdict is {expected['verdict']}")
        if (dossier.get("decision") or {}).get("status") == "approved" and not str(
            (dossier.get("decision") or {}).get("by") or ""
        ).strip():
            errors.append(f"{dossier['id']}: approved without a human --by record")
        experiment = dossier.get("experiment") or {}
        stats = dossiers.experiment_stats(experiment)
        if int(experiment.get("intent_signals") or 0) != stats["intents"]:
            errors.append(
                f"{dossier['id']}: experiment.intent_signals={experiment.get('intent_signals')} but evidence has {stats['intents']}"
            )
        if int(experiment.get("price_accepts") or 0) != stats["accepts"]:
            errors.append(
                f"{dossier['id']}: experiment.price_accepts={experiment.get('price_accepts')} but evidence has {stats['accepts']}"
            )

    for path in privacy.git_tracked_private(store.root):
        errors.append(f"private data tracked by git: {path}")
    if errors:
        print(f"{len(errors)} problem(s):")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(f"ok: {len(store.dossiers())} dossier(s), configs and workflows valid")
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
    p_advance = dossier_sub.add_parser("advance")
    p_advance.add_argument("id")
    p_advance.add_argument("stage", choices=list(dossiers.STAGES))
    p_advance.add_argument("--today")
    p_show = dossier_sub.add_parser("show")
    p_show.add_argument("id")
    p_list = dossier_sub.add_parser("list")
    p_list.add_argument("--verdict")
    p_list.add_argument("--stage")
    p_dossier.set_defaults(func=cmd_dossier)

    p_decision = sub.add_parser("decision", help="record a human approval or rejection")
    p_decision.add_argument("id")
    p_decision.add_argument("status", choices=["approved", "rejected"])
    p_decision.add_argument("--by", required=True)
    p_decision.add_argument("--note", default="")
    p_decision.add_argument("--today")
    p_decision.set_defaults(func=cmd_decision)

    p_score = sub.add_parser("score", help="score all dossiers and rebuild views")
    p_score.add_argument("--today")
    p_score.set_defaults(func=cmd_score)

    p_status = sub.add_parser("status", help="factory overview")
    p_status.set_defaults(func=cmd_status)

    p_check = sub.add_parser("check", help="validate configs, dossiers, drift")
    p_check.set_defaults(func=cmd_check)

    p_sources = sub.add_parser("sources", help="list configured sources")
    p_sources.set_defaults(func=cmd_sources)

    p_workflow = sub.add_parser("workflow", help="inspect or run workflow contracts")
    wf_sub = p_workflow.add_subparsers(dest="action", required=True)
    wf_sub.add_parser("list")
    p_run = wf_sub.add_parser("run")
    p_run.add_argument("name")
    p_run.add_argument("--dry-run", action="store_true")
    p_workflow.set_defaults(func=cmd_workflow)

    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (pipeline.PipelineError, ValueError, FileNotFoundError, KeyError) as exc:
        print(f"error: {exc if not isinstance(exc, KeyError) else exc.args[0]}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
