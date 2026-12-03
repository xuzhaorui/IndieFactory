---
name: market-research
description: 验证国内需求、付费意愿与竞争格局，产出可打分的证据
---

# 国内市场调研

目标：证明「国内有人要，而且愿意付钱，现有供给没做好」。三者缺一，不进入评分。

## 输入

`stage=validated` 的档案，且已知海外定价与付费点。

## 浏览器使用

小红书、微信搜一搜、抖音、微博需要登录态，统一用 `ego-browser`：

1. 先读 `skill://ego-browser` 并执行 `ego-browser skill`。
2. 复用本人会话，只做定向检索，每次只取 3–5 条证据，不批量翻页。
3. 登录、验证码、异常风控：`task.handOff()` 交给本人，不换号、不绕。
4. 只记录 URL + 原文短引用 + 日期；不导出评论、不存整页。

## 步骤

1. 需求信号（闸门：≥3 条**去重 URL**，≥2 个平台）：

   ```bash
   python3 scripts/factory.py dossier add <id> china.demand_signals '{
     "platform": "xiaohongshu",
     "url": "https://www.xiaohongshu.com/explore/xxx",
     "quote": "每次写完日记还是不知道自己在难过什么",
     "observed_at": "2026-12-03",
     "intent": "high"
   }'
   ```

   `intent`：`high` 明确在找工具/求推荐，`medium` 有痛点无行动，`low` 只是讨论。
   同一链接换个参数不算新信号，脚本会去重。

2. 付费意愿（闸门：≥2 条去重 URL）：找「多少钱」「哪里买」「9.9 可以」「求链接」这类原文。

   ```bash
   python3 scripts/factory.py dossier add <id> china.willingness_to_pay '{
     "url": "https://www.xiaohongshu.com/explore/yyy",
     "quote": "要是有小程序能出报告，9块9我买",
     "observed_at": "2026-12-03"
   }'
   ```

3. 竞品（闸门：≥2 个，每个写 gap，含免费替代品）：

   ```bash
   python3 scripts/factory.py dossier add <id> china.competitors '{
     "name": "某情绪日记",
     "url": "小程序名或链接",
     "pricing": "免费 + 19.9 元/月",
     "gap": "只做记录，没有情绪归因和周期报告",
     "free_alternative": "备忘录 + 微信收藏"
   }'
   ```

4. 判断免费替代品是否已经够用。若够用且没有明显差异化：

   ```bash
   python3 scripts/factory.py dossier set <id> china.free_alternative_sufficient true
   ```

   这是一票否决，分数再高也不开发。

5. 合规状态（闸门：必须查过）：

   ```bash
   python3 scripts/factory.py dossier set <id> china.compliance.status ok
   python3 scripts/factory.py dossier set <id> china.compliance.note "工具类，不做医疗诊断"
   ```

   `blocked` 一票否决；`unknown` 不放行。涉及医疗、心理诊断、金融、教育资质时从严。

6. 本土化假设（三项都要具体）：

   ```bash
   python3 scripts/factory.py dossier set <id> china.localization '{
     "wedge": "只做「今天为什么烦」的三句话归因",
     "paywall": "免费 3 次/周，会员解锁周期报告",
     "distribution": "小红书情绪话题 + 微信搜一搜「情绪日记」"
   }'
   ```

7. 通过后：

   ```bash
   python3 scripts/factory.py dossier advance <id> researched
   ```

## 禁止

- 把「没搜到」当成「没有竞争」；换关键词再搜。
- 把点赞、收藏当成付费意愿。
- 同一链接重复登记凑够 3 条。
- 只调研头部竞品，忽略备忘录、收藏、表格、大厂免费功能。
- 合规没查就写 ok。

## 完成标准

- 需求信号 ≥3 条、≥2 平台，URL 去重
- 付费意愿 ≥2 条，含价格或购买表达
- 竞品 ≥2 个，每个有 gap，已判断免费替代品
- 合规状态为 ok，且有依据
- `localization` 三项齐全，100 字能说清差异化
