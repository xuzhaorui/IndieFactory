# 证据分级细则

## 五级证据

| 级别 | 定义 | 通过闸门 | 例子 |
|---|---|---|---|
| S | 第三方可核对收入 | 是 | TrustMRR 已验证、公开财务、公开 Stripe 数据 |
| A | 多个独立用户确认付款 | 是 | 评论区 3 人自述订阅、续费、涨价后仍付费 |
| B | 创始人自述收入 | 否 | 「我们做到 $5k MRR」，无独立来源 |
| C | 收费意向 | 否 | 定价页、付费墙、套餐说明 |
| D | 注意力 | 否 | upvotes、下载量、浏览量、媒体报道、logo 墙 |

**定价页是 C，不是付费证据。**

## 收入上下文

S/A/B 级证据补 `revenue`：

```json
{
  "mrr_usd": 3000,
  "cycle": "month",
  "source": "founder thread + user replies",
  "trend": "growing",
  "core_feature": true
}
```

- `trend`：growing / flat / declining，至少两次观察才写。
- `core_feature`：收入是否来自你准备复刻的功能；来自周边服务要降分。

## 常见伪证据

| 说法 | 为什么不算 | 怎记 |
|---|---|---|
| Product Hunt 日榜第一 | 只证明关注度 | D |
| 「Trusted by Google」 | logo 墙常来自免费用户 | 忽略 |
| 10k+ users | 注册不等于付费 | 只作 context，不入证据 |
| 下载量估算 | 第三方误差大 | 只作 context |
| waitlist 人数 | 尚未发生付费 | C 以下 |
| 创始人截图 | 可能口径不一 | B |

## 升级为 S 的条件

满足任意两条：

1. 第三方平台可核对，且能回访。
2. 有多期数据，趋势与产品迭代吻合。
3. 有支付入口与价格，收入能从公开信息交叉验证。

## 复核节奏

- 定价页 30 天复查；价格变动、停止收费、被收购都写 `history` 并重评。
- 同一产品连续两期热度下降，`china_demand` / `retention` 不得给高分。
