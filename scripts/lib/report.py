"""Generated views: master index, validated/rejected indexes, ranking report."""

from __future__ import annotations

from datetime import date

from .store import Store


def write_views(store: Store, rows: list[dict], today: str | None = None) -> list[str]:
    today = today or date.today().isoformat()
    written = []
    written.append(str(store.write_view("index.json", {"schema": "indie-factory/index@1", "generated_at": today, "items": rows})))
    written.append(
        str(
            store.write_view(
                "validated/index.json",
                {"generated_at": today, "items": [r for r in rows if r["verdict"] == "candidate"]},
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
    lines = [
        f"# 商机排行榜 {today}",
        "",
        "由 `scripts/factory.py score` 生成，禁止手改。总分 100，候选线 80，观察线 60。",
        "",
        "| # | 商机 | 总分 | 判定 | 类别 | 卡点 |",
        "|---|---|---|---|---|---|",
    ]
    for idx, row in enumerate(rows, 1):
        total = "-" if row["total"] is None else f"{row['total']:.1f}"
        blockers = "；".join(row["blockers"]) or "-"
        name = f"[{row['name']}]({row['url']})" if row.get("url") else row["name"]
        lines.append(f"| {idx} | {name} | {total} | {row['verdict']} | {row['category']} | {blockers} |")

    candidates = [r for r in rows if r["verdict"] == "candidate"]
    lines.extend(["", "## 待人工确认", ""])
    if candidates:
        for row in candidates:
            lines.append(f"- `{row['id']}` {row['name']} — {row['total']:.1f} 分，下一步写 PRD 并确认是否开发")
    else:
        lines.append("- 暂无达到候选线的商机。先补齐证据，不要开发。")

    gaps = [r for r in rows if r["verdict"] == "pending"]
    if gaps:
        lines.extend(["", "## 证据缺口", ""])
        for row in gaps:
            lines.append(f"- `{row['id']}` {row['name']} — {'；'.join(row['blockers'])}")
    return "\n".join(lines) + "\n"
