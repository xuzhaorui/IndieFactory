# data/

| 目录 | 内容 | 谁写 |
|---|---|---|
| `inbox/` | 手动导入的原始 JSON（gitignore） | 人 |
| `opportunities/<id>.json` | 商机档案，唯一事实源 | 命令 / Agent |
| `opportunities/<date>.json` | 当日批次 id 清单 | `collect` |
| `validated/index.json` | 候选商机索引 | `score` 生成 |
| `rejected/index.json` | 淘汰商机索引 | `score` 生成 |
| `index.json` | 全量索引 | `score` 生成 |
| `metrics/ranking-<date>.md` | 商机排行榜 | `score` 生成 |
| `metrics/<slug>/` | 单品经营复盘（`YYYY-Www.md`） | `business-review` |
| `metrics/calibration.md` | 评分校准记录 | 人工复盘 |

规则：

- 本目录下的档案、索引、榜单、经营数据默认被 `.gitignore`，公开仓库只留代码与模板。
- 生成物禁止手改，重跑 `python3 scripts/factory.py score` 重建。
- 档案只追加语义：阶段用 `advance`，判断留 `history`，旧证据不删。
- `stage`、`decision.*`、`score.*` 只能由命令写入。
- 导入文件放 `inbox/`，规范化后可删，仓库只留档案。
