---
name: revenue-validation
description: 验证海外产品的付费是真实收入还是热度幻觉，产出可审计的证据链
---

# 付费真实性验证

目标：回答一个问题——**有人真的为这个功能掏钱吗？** 热度不算，下载量不算，估值不算。

## 输入

`data/opportunities/<id>.json`，`stage=discovered`，已知定价。

## 证据分级

| 强度 | 证据形态 | 例子 |
|---|---|---|
| strong | 可核对的收入/订阅数据 | 公开 Stripe 报表、创始人公布 MRR 且有多期趋势、TrustMRR 已验证条目 |
| medium | 明确的付费转化证据 | 定价页 + 付费墙真实存在、评论区多人描述「已订阅」、应用内购价格与销量区间 |
| weak | 只有热度 | 高 upvotes、媒体报道、等待列表人数、"trusted by" logo 墙 |

只有 **medium 及以上** 能过闸门。weak 证据可以记录，但不能单独支撑结论。

## 步骤

1. 打开官网定价页，记录套餐、价格、计费周期、免费额度限制。截图或抄录关键句，记 URL 和日期。

   页面需要登录时用 `ego-browser`：先读 `skill://ego-browser` 并执行 `ego-browser skill`，复用本人会话；登录/验证码交给本人 `handOff()`。截图仅本地核验，不入库。
2. 找付费侧证：Product Hunt / X / Reddit / G2 评论里明确提到付款、续费、涨价容忍的原文。
3. 如果只有「注册用户数」，标注 `kind=users`、`strength=weak`，不要换算成收入。
4. 写入档案：

   ```bash
   python3 scripts/factory.py dossier add <id> product.evidence '{
     "kind": "pricing-page",
     "url": "https://example.com/pricing",
     "quote": "$19/mo, free plan limited to 3 runs",
     "observed_at": "2026-12-03",
     "strength": "medium"
   }'
   ```

5. 复核：

   ```bash
   python3 scripts/factory.py score <id>
   ```

   出现 `gate:overseas_paid_proof:no-qualified-evidence` 说明证据不达标，停在 `discovered`。

6. 通过后：

   ```bash
   python3 scripts/factory.py dossier set <id> stage validated
   ```

## 禁止

- 用「估值 / 融资额 / 下载量 / MAU」推断付费。
- 把官网写的「10,000+ customers」直接当收入；它是自述，最多 medium 且需另一条独立证据。
- 为了让商机过闸门，把 weak 改写成 strong。
- 引用无法回访的截图而不留 URL 和日期。

## 完成标准

- 至少一条 `kind ∈ {revenue, pricing-page}`、`strength >= medium`、带 URL 的证据
- 定价结构清楚：免费额度、付费点、价格、周期
- 明确写出「用户为什么愿意为这一步付钱」
