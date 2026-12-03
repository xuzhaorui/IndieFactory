---
name: unit-economics
description: 计算免费用户成本、付费转化、广告、退款与平台费，判断单位经济是否为正
---

# 单位经济

目标：用一套可复算的公式判断「这个产品按计划规模能不能赚钱」，而不是拿 9.9 减一次调用费。

## 输入字段

写入 `unit_economics`：

| 字段 | 含义 |
|---|---|
| price_cny | 付费用户月均客单价 |
| paid_rate | 月活中的付费比例 |
| ai_cost_cny_per_active_month | 每个活跃用户每月的 AI 成本（含免费用户与重试） |
| fixed_cost_cny_month | 服务器、素材、工具等固定成本 |
| platform_fee_rate | 支付/平台抽成比例（0–1） |
| refund_rate | 退款比例（0–1） |
| ad_ecpm_cny | 广告千次曝光收入 |
| ad_impressions_per_active | 每个活跃用户每月广告曝光数 |
| monthly_active_assumption | 假设月活规模 |

## 公式

```
付费收入 = 月活 × 付费率 × 客单价 × (1 − 退款率) × (1 − 平台费率)
广告收入 = 月活 × 人均曝光 / 1000 × eCPM
成本     = 月活 × 人均 AI 成本 + 固定成本
净贡献   = 付费收入 + 广告收入 − 成本
```

脚本实现见 `scripts/lib/econ.py`；`score` 时自动计算并写入 `net_margin_cny`。

## 步骤

1. 用真实账单与后台数据填，不拍脑袋：

   ```bash
   python3 scripts/factory.py dossier set <id> unit_economics '{
     "price_cny": 9.9,
     "paid_rate": 0.02,
     "ai_cost_cny_per_active_month": 0.05,
     "fixed_cost_cny_month": 30,
     "platform_fee_rate": 0.006,
     "refund_rate": 0.02,
     "ad_ecpm_cny": 15,
     "ad_impressions_per_active": 4,
     "monthly_active_assumption": 1000
   }'
   ```

2. 评分，读结果：

   ```bash
   python3 scripts/factory.py score
   python3 scripts/factory.py dossier show <id>
   ```

   - `net_margin_cny < 0` → 一票否决，先改成本或定价。
   - 输入缺失 → `pending`，补齐再评。

3. 做敏感性检查：付费率减半、AI 成本翻倍、退款翻倍，是否仍为正。
   三档里有两档为负，`margin` 不得高于 50 分。

4. 上线后用真实 UV、付费率、账单回填，替换假设值；每 30 天更新一次。

## 数值边界

脚本会拒绝越界输入，避免「付费率 120%」这类假盈利：

- `paid_rate`、`platform_fee_rate`、`refund_rate` 必须在 0–1。
- 价格、AI 成本、固定成本、eCPM、曝光数不得为负。
- 月活假设必须大于 0。

越界返回 `gate:unit_economics:missing-inputs:<原因>`，修正后再评。

## 常见错误

- 只算成功调用的 token，不算重试、失败、审核与缓存未命中。
- 用「9.9 > 0.05」判断赚钱，忽略免费用户规模和固定成本。
- 把广告收入按最高 eCPM 估，忽略填充率与限流。
- 忽略退款、支付手续费、素材与客服时间。
- 用 1 万月活的假设掩盖冷启动期固定成本占比过高。

## 完成标准

- 字段齐全，来源可追溯（账单/后台/报价）
- 净贡献为正，且敏感性检查通过
- 假设值在 PRD 与复盘中一致，不各写一套
