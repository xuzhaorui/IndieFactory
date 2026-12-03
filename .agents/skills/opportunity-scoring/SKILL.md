---
name: opportunity-scoring
description: 按六维锚点打分，校验证据引用、单位经济与一票否决
---

# 商业价值评分

分工：**Agent 给六维分数、理由和引用；脚本算总分、查闸门、跑否决、排序。** 越界即流程失效。

## 六维与权重

| 维度 | 权重 | 高分意味着 |
|---|---|---|
| china_demand | 30 | 多平台真实需求 + 明确付费意愿 |
| acquisition | 25 | 微信内可闭环传播，获客不靠投放 |
| margin | 20 | 单位经济为正，客单覆盖 AI 与平台成本 |
| overseas_paid_proof | 15 | 有 S/A 级付费证据 |
| dev_cost | 5 | 半天到两天可交付、可维护 |
| retention | 5 | 有重复使用或主动分享理由 |

0/50/100 锚点见 `references/rubric.md`。中间值取整到 5 的倍数。

## 步骤

1. 每个维度写分数、理由、引用。引用必须是档案里已有的 URL
   （evidence、demand_signals、willingness_to_pay、competitors、experiment.evidence）：

   ```bash
   python3 scripts/factory.py dossier set <id> score.dimensions.china_demand \
     '{"score": 85, "reason": "3 条跨平台原声 + 2 条明确价格接受", "citations": ["https://xhs.example/1", "https://xhs.example/4"]}'
   ```

   六维：`china_demand`、`acquisition`、`margin`、`overseas_paid_proof`、`dev_cost`、`retention`。

2. 填单位经济（脚本算净贡献，不靠口头判断）：

   ```bash
   python3 scripts/factory.py dossier set <id> unit_economics '{
     "price_cny": 9.9,
     "paid_rate": 0.02,
     "ai_cost_cny_per_active_month": 0.05,
     "fixed_cost_cny_month": 0,
     "platform_fee_rate": 0,
     "refund_rate": 0.02,
     "ad_ecpm_cny": 0,
     "ad_impressions_per_active": 0,
     "monthly_active_assumption": 1000
   }'
   ```

3. 评分并重建榜单：

   ```bash
   python3 scripts/factory.py score
   ```

4. 读 `data/metrics/ranking-<today>.md`：

   - `candidate`（≥80，闸门全过，无否决）：进入需求实验，不是直接开发。
   - `watch`（60–79）：补最缺的一维证据，7 天后复评。
   - `reject`：低于阈值或命中一票否决，归档并写明原因。
   - `pending`：缺证据/缺引用/缺单位经济，按 `blockers` 补，不许改分绕过。

5. 阶段推进：

   ```bash
   python3 scripts/factory.py dossier advance <id> scored
   python3 scripts/factory.py dossier advance <id> experiment
   ```

   `experiment` 只接受 candidate。

## 一票否决

脚本自动判定，出现即 reject：

- `veto:compliance:blocked` — 国内无法合规上线。
- `veto:free_alternative:sufficient` — 免费替代品已够用且无差异化。
- `veto:unit_economics:negative` — 按假设规模净贡献为负。

否决项不改分、不豁免；要么改方案，要么淘汰。
阶段流转前会重算闸门，排行榜只列候选开发阶段，已上线/归档不参与排序。

## 反偏差规则

- 先写证据，再写分；顺序反过来必然抬分。
- 引用必须能点开；引用档案外 URL 会被脚本拦截。
- 开发成本按自己 + AI 的实际工时估，不按外包报价。
- 获客分不因「可以投流」而抬高；未验证付费前投流等于买亏损。
- 不能因为「想做」把某维提高 10 分以上而不附新证据。

## 校准

每积累 10 个真实样本（上线产品的 UV、付费率、净贡献）回看：

- 预测 candidate 但无付费 → 检查 `china_demand`、`margin` 是否虚高。
- 误判 reject 但同类赚钱 → 检查 `acquisition` 是否低估。
- 校准写回 `config/scoring.yaml`，同步 `references/rubric.md`。

## 完成标准

- 六维齐全、有理由、有档案内引用
- 单位经济有输入，净贡献由脚本计算
- 榜单已生成，候选、否决、缺口可读
- 未手改 `score.total` / `score.verdict`
