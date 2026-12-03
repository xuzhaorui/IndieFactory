# data/

| 目录 | 内容 | 谁写 |
|---|---|---|
| `inbox/` | 手动导入的原始 JSON（已被 gitignore） | 人 |
| `opportunities/<id>.json` | 商机档案，唯一事实源 | Agent 通过 `dossier` 命令 |
| `opportunities/<date>.json` | 当日批次 id 清单 | `collect` |
| `validated/index.json` | 候选商机索引 | `score` 生成 |
| `rejected/index.json` | 淘汰商机索引 | `score` 生成 |
| `metrics/ranking-<date>.md` | 商机排行榜 | `score` 生成 |
| `metrics/<slug>/` | 单品经营数据与复盘 | `business-review` |
| `index.json` | 全量索引 | `score` 生成 |

规则：

- 生成物禁止手改，重跑 `python3 scripts/factory.py score --all` 即可重建。
- 档案只追加语义：阶段用 `stage` 推进，判断留 `history`，旧证据不删。
- 导入文件放 `inbox/`，规范化后即可删除，仓库只保留档案。
