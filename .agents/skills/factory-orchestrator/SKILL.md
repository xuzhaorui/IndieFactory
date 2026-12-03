---
name: factory-orchestrator
description: 调度流水线、强制状态流转与失败恢复，不绕过人工闸门
---

# 工厂调度

目标：让每个商机按固定状态机前进，失败可恢复，闸门不可绕。

## 状态机

```text
discovered → validated → researched → scored → experiment → planned → building → released → growing → retired
     └──────────────┴────────────┴──────────┴─────────────┴──────────┴──────────┴──────────┴──→ rejected
```

| 转移 | 前置条件 |
|---|---|
| discovered → validated | 至少一条 S/A 级付费证据 |
| validated → researched | 需求 ≥3（≥2 平台）、付费意愿 ≥2、竞品 ≥2 有 gap |
| researched → scored | 已运行 `score` |
| scored → experiment | 流转前重算，`verdict=candidate` |
| experiment → planned | 实验 passed、意向证据 ≥10、价格接受率 ≥20% |
| planned → building | 重算仍为 candidate，人工 `decision=approved` |
| building → released | 重算仍为 candidate，人工批准 |
| released → growing | 有归因数据 |
| 任意 → rejected / retired | 淘汰原因写入 `history` |

流转前会重新计算闸门；证据被删改后不能靠旧分数继续推进。

## 命令

```bash
python3 scripts/factory.py status
python3 scripts/factory.py sources
python3 scripts/factory.py collect --source producthunt --days 2
python3 scripts/factory.py score
python3 scripts/factory.py dossier advance <id> <stage>
python3 scripts/factory.py decision <id> approved --by 你 --note 理由
python3 scripts/factory.py check
python3 scripts/factory.py workflow list
python3 scripts/factory.py workflow run daily-scan --dry-run
```

## 每日循环

1. `collect`：新商机 + 热度快照；失败则回退手动导入。
2. 初筛：排除重交付、企业销售、纯 API、硬件。
3. 验证与调研：只做前 3–5 名，证据落盘。
4. `score`：读排行，candidate 进实验，pending 补缺口。
5. 实验：7 天窗口，通过才写 PRD。
6. 汇报：3 条推荐 + 最缺证据 + 下一步；停下等人工。

## 失败恢复

- 采集失败：保留上一批次，记录失败原因，改用 RSS / 手动，不补造数据。
- 浏览器卡住：同一 TaskSpace 内重试一次；仍失败 `handOff()` 交给本人，不换号。
- 评分失败：按 `blockers` 补，不手改 `score.total`。
- 状态卡住：不要直接改 JSON；用 `dossier advance` 看拒绝原因，补条件或回到上一阶段。
- 文件损坏：`factory.py check` 定位；档案从 git 历史恢复，生成物用 `score` 重建。

## 边界

- 调度器不写业务代码、不发布、不投放、不收款。
- `workflow run` 只执行 YAML 里显式 `run` 的命令；人工检查点仍需人确认。
- 定时执行用系统 cron / 计划任务，仓库不内置守护进程。

## 完成标准

- 每个在途商机状态与 `history` 一致
- 生成物可由 `score` 重建，`check` 无错误
- 失败有记录，没有静默跳步
