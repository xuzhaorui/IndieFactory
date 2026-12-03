---
name: opportunity-scoring
description: 按六维锚点给商机打分并过闸门，输出可解释的商业价值排序
---

# 商业价值评分

分工：**Agent 给六维分数和理由，脚本算总分、查闸门、排序。** 任何一方越界都算流程失效。

## 输入

`stage=researched`，且 `product.pricing`、`product.evidence`、`china.*` 已就绪。

## 六维与权重

| 维度 | 权重 | 高分意味着 |
|---|---|---|
| overseas_paid_proof | 25 | 有 medium 以上付费证据，价格与付费点清晰 |
| china_demand | 25 | 多平台真实需求信号，痛点与海外同源 |
| acquisition | 20 | 微信内可闭环传播，获客不依赖投放 |
| margin | 15 | 客单价覆盖推理与运营成本，毛利空间足 |
| dev_cost | 10 | 半天到两天可交付 MVP |
| retention | 5 | 有重复使用或主动分享的理由 |

0/50/100 分锚点见 `references/rubric.md`。中间值按证据强度取整到 5 的倍数。

## 步骤

1. 逐维写分与理由，理由必须指向具体证据（哪条 URL、哪个竞品、哪个成本项）：

   ```bash
   python3 scripts/factory.py dossier set <id> score.dimensions.overseas_paid_proof \
     '{"score": 85, "reason": "定价页 $19/mo 且付费墙真实，PH 评论区 3 人自述已订阅"}'
   ```

   六维依次写入：`overseas_paid_proof`、`china_demand`、`acquisition`、`margin`、`dev_cost`、`retention`。

2. 计算并生成榜单：

   ```bash
   python3 scripts/factory.py score --all
   ```

3. 读 `data/metrics/ranking-<today>.md`：

   - `candidate`（≥80）：写 PRD，等人工确认。
   - `watch`（60–79）：补最缺的那一维证据，7 天后复评。
   - `reject`（<60）：归档，写明淘汰原因。
   - `pending`：有闸门未过，按 `blockers` 逐条补，不许改分绕过。

4. 达到 candidate 后：

   ```bash
   python3 scripts/factory.py dossier set <id> stage candidate
   ```

   然后停下，等人工 `decision.status=approved`。

## 反偏差规则

- 先写证据，再写分；顺序反过来必然抬分。
- 同一维度半年内不要因为「我觉得」调整超过 10 分，调整必须附新证据。
- 开发成本按「自己 + AI 的实际工时」估，不按外包报价估。
- 获客分不因「可以投流」而抬高；没验证 PMR 前投流等于买亏损。

## 校准

每积累 10 个真实样本（上线产品的实际 UV、付费率、毛利）回看一次：

- 预测 candidate 但上线后无付费 → 检查 `china_demand` 与 `margin` 是否虚高。
- 误判 reject 但同类产品赚钱 → 检查 `acquisition` 是否低估。
- 校准结果写进 `config/scoring.yaml` 的权重与阈值，并更新 `references/rubric.md`。

## 完成标准

- 六维齐全、每维有理由、脚本输出无 `dimension:*` 卡点
- 榜单已生成，候选与证据缺口可读
- 未修改 `score.total`（只由脚本写入）
