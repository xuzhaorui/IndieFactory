# 证据判定细则

## 常见伪证据

| 说法 | 为什么不算 | 正确处理 |
|---|---|---|
| 「Product Hunt #1 Product of the Day」 | 只证明当天关注度 | 记为 `weak` 热度，不作为付费证据 |
| 「Trusted by Google, Meta」 | logo 墙常来自免费用户或旧合作 | 忽略，除非有采购公告 |
| 「10k+ users」 | 注册不等于付费 | `kind=users`, `strength=weak` |
| App Store 下载量估算 | 第三方估算误差大 | 只作参考，不入证据链 |
| 「即将收费」「waitlist」 | 尚未发生付费 | 记为风险，不记为验证 |
| 创始人自述 MRR | 可能夸大、口径不一 | 可记 `medium`，需第二来源或连续多期数据 |

## 升级为 strong 的条件

满足任意两条：

1. 有可复现的支付入口，且价格与套餐公开可查。
2. 有第三方可核对的数据源（TrustMRR、公开财务、应用内购价格与排名趋势）。
3. 有多名独立用户在公开评论区描述实际付款与续费。
4. 创始人公布了跨月趋势，且与产品迭代节奏吻合。

## 档案字段

```json
{
  "kind": "revenue | pricing-page | users | review | churn | other",
  "url": "必须可回访",
  "quote": "原文短引用，禁止改写",
  "observed_at": "YYYY-MM-DD",
  "strength": "weak | medium | strong"
}
```

## 复核节奏

- 定价页每 30 天复查一次，价格变动是重要信号。
- 产品下线、停止收费、被收购：写入 `history`，重新评估。
