---
name: revenue-validation
description: 按 S/A/B/C/D 分级验证海外付费，定价页不算有人付钱
---

# 付费真实性验证

目标：回答一个问题——**有人真的为这个功能掏钱吗？** 定价页只证明「想收钱」。

## 证据分级

| 级别 | 证据形态 | 判定 |
|---|---|---|
| S | 第三方可核对的收入：TrustMRR 已验证条目、公开财务、公开 Stripe 数据 | 通过 |
| A | 多个独立用户确认实际付款、续费、涨价后仍付费 | 通过 |
| B | 创始人自述 MRR / 收入截图，缺少独立来源 | 待验证 |
| C | 定价页、付费墙、套餐说明 | 待验证 |
| D | 点赞、下载量、浏览量、媒体报道、logo 墙 | 不通过 |

只有 S / A 能过闸门。B、C 可以记录，但档案会停在 `discovered`。

## 步骤

1. 打开定价页，记录套餐、价格、周期、免费额度。需要登录时用 `ego-browser`：
   先读 `skill://ego-browser`，复用本人会话，登录交给本人。

2. 找付费侧证，按级别写：

   - S：TrustMRR 等第三方收入页，或可复现的公开财务数据。
   - A：X / Reddit / G2 / PH 评论区里**多人独立**描述付款、续费、涨价容忍。
   - B：创始人自述，标注来源与时间。
   - C：官网定价页。
   - D：热度，只记录，不入闸门。

3. 写入档案：

   ```bash
   python3 scripts/factory.py dossier add <id> product.evidence '{
     "kind": "revenue",
     "tier": "A",
     "url": "https://x.com/user/status/123",
     "quote": "三个用户回复说已经在付 $9/月，续费了两个月",
     "observed_at": "2026-12-03",
     "revenue": {
       "mrr_usd": 3000,
       "cycle": "month",
       "source": "founder thread + user replies",
       "trend": "growing",
       "core_feature": true
     }
   }'
   ```

   `revenue` 只对 S/A/B 有意义，写清：收入周期、来源、趋势、是否来自核心功能。

4. 复核：

   ```bash
   python3 scripts/factory.py score
   ```

   出现 `gate:overseas_paid_proof:no-A/S-evidence` 说明只有 B/C/D，不能推进。

5. 通过后：

   ```bash
   python3 scripts/factory.py dossier advance <id> validated
   ```

## 禁止

- 把定价页、付费墙当作「有人付钱」。
- 用估值、融资额、下载量、MAU 推断付费。
- 把创始人自述升格为 S 级。
- 为了让商机过闸门改 tier；脚本校验引用，但造假仍由人负责。

## 完成标准

- 至少一条 S 或 A 级证据，带 URL、原文、日期
- 定价结构清楚：免费额度、付费点、价格、周期
- 写清「用户为什么愿意为这一步付钱」
- 收入类证据带上 `revenue` 上下文
