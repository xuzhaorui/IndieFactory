"""Generated views: master index, validated/rejected indexes, ranking report."""

from __future__ import annotations

from datetime import date

from .store import Store

ACTIVE_STAGES = {"discovered", "validated", "researched", "scored", "experiment", "planned", "building"}
ARCHIVED_STAGES = {"released", "growing", "retired", "rejected"}


def write_views(store: Store, rows: list[dict], today: str | None = None) -> list[str]:
    today = today or date.today().isoformat()
    written = []
    written.append(str(store.write_view("index.json", {"schema": "indie-factory/index@2", "generated_at": today, "items": rows})))
    written.append(
        str(
            store.write_view(
                "validated/index.json",
                {
                    "generated_at": today,
                    "items": [r for r in rows if r["verdict"] == "candidate" and r["stage"] in ACTIVE_STAGES],
                },
            )
        )
    )
    written.append(
        str(
            store.write_view(
                "rejected/index.json",
                {"generated_at": today, "items": [r for r in rows if r["verdict"] == "reject"]},
            )
        )
    )
    path = store.metrics / f"ranking-{today}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_ranking(rows, today), encoding="utf-8")
    written.append(str(path))
    return written


def render_ranking(rows: list[dict], today: str) -> str:
    active = [r for r in rows if r["stage"] in ACTIVE_STAGES]
    archived = [r for r in rows if r["stage"] in ARCHIVED_STAGES]
    counts = {"candidate": 0, "watch": 0, "reject": 0, "pending": 0}
    for row in active:
        counts[row["verdict"]] = counts.get(row["verdict"], 0) + 1
    lines = [
        f"# 商机排行榜 {today}",
        "",
        "由 `scripts/factory.py score` 生成，禁止手改。只列出候选开发阶段；已上线/归档单列。",
        f"候选 {counts['candidate']} · 观察 {counts['watch']} · 淘汰 {counts['reject']} · 待补证据 {counts['pending']}",
        "",
        "| # | 商机 | 总分 | 判定 | 类别 | 阶段 | 卡点/否决 |",
        "|---|---|---|---|---|---|---|",
    ]
    for idx, row in enumerate(active, 1):
        total = "-" if row["total"] is None else f"{row['total']:.1f}"
        reasons = list(row["vetoes"]) + list(row["blockers"])
        detail = "；".join(reasons) or "-"
        name = f"[{row['name']}]({row['url']})" if row.get("url") else row["name"]
        lines.append(f"| {idx} | {name} | {total} | {row['verdict']} | {row['category']} | {row['stage']} | {detail} |")

    candidates = [r for r in active if r["verdict"] == "candidate"]
    lines.extend(["", "## 待人工确认", ""])
    if candidates:
        for row in candidates:
            lines.append(f"- `{row['id']}` {row['name']} — {row['total']:.1f} 分，下一步做需求实验，不是直接开发")
    else:
        lines.append("- 暂无达到候选线的商机。先补证据，不要开发。")

    vetoed = [r for r in active if r["vetoes"]]
    if vetoed:
        lines.extend(["", "## 一票否决", ""])
        for row in vetoed:
            lines.append(f"- `{row['id']}` {row['name']} — {'；'.join(row['vetoes'])}")

    gaps = [r for r in active if r["verdict"] == "pending"]
    if gaps:
        lines.extend(["", "## 证据缺口", ""])
        for row in gaps:
            lines.append(f"- `{row['id']}` {row['name']} — {'；'.join(row['blockers'])}")

    if archived:
        lines.extend(["", "## 已上线 / 归档", ""])
        for row in archived:
            total = "-" if row["total"] is None else f"{row['total']:.1f}"
            lines.append(f"- `{row['id']}` {row['name']} — {row['stage']} / {row['verdict']} / {total}")
    return "\n".join(lines) + "\n"
