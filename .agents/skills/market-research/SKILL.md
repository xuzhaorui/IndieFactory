---
name: market-research
description: 验证国内需求与竞争格局，产出需求信号、竞品缺口和本土化切入点
---

# 国内市场调研

目标：证明「国内有人要，且现有供给没做好」。两件事都要，缺一不可。

## 输入

`stage=validated` 的档案，且已知海外定价与付费点。

## 浏览器使用

小红书、微信搜一搜、抖音、微博需要登录态，统一用 `ego-browser`：

1. 先读 `skill://ego-browser` 并执行 `ego-browser skill`。
2. 复用本人会话，只做定向检索，每次只取 3–5 条证据，不批量翻页。
3. 遇到登录、验证码、异常风控：`task.handOff()` 交给本人，不换号、不绕。
4. 只记录 URL + 原文短引用 + 日期；不导出评论、不存整页、不截图入库。

## 步骤

1. 需求信号（至少 3 条，不同平台/不同用户）：

   ```bash
   python3 scripts/factory.py dossier add <id> china.demand_signals '{
     "platform": "xiaohongshu",
     "url": "https://www.xiaohongshu.com/explore/xxx",
     "quote": "每次写完日记还是不知道自己在难过什么，有没有能分析情绪的",
     "observed_at": "2026-12-03"
   }'
   ```

   平台取值：`xiaohongshu | wechat-search | douyin | bilibili | weibo | other`。
   只记录**用户主动表达需求或抱怨**的原文；营销号转载不算。

2. 竞品扫描（至少 2 个，含 1 个直接替代品）：

   ```bash
   python3 scripts/factory.py dossier add <id> china.competitors '{
     "name": "某情绪日记",
     "url": "小程序名或链接",
     "pricing": "免费 + 19.9 元/月会员",
     "gap": "只做记录，没有情绪归因和周期报告"
   }'
   ```

   每个竞品必须写 `gap`，写不出 gap 说明还没找到切入角度。

3. 判断替代关系：用户现在用什么解决问题？微信收藏、备忘录、Excel、线下、其他小程序都算竞品。

4. 写本土化假设（三项都要具体）：

   ```bash
   python3 scripts/factory.py dossier set <id> china.localization '{
     "wedge": "不做通用日记，只做「今天为什么烦」的三句话归因",
     "paywall": "免费 3 次/周，会员解锁周期报告",
     "distribution": "小红书情绪话题笔记 + 微信搜一搜「情绪日记」"
   }'
   ```

5. 结论必须能回答三问：

   - 国内用户的痛点与海外是否同源？不同源就降级或淘汰。
   - 现有竞品是没做，还是做了没做好？后者才有机会。
   - 我们的差异化是否一句话说得清？说不清就不要开发。

6. 通过后：

   ```bash
   python3 scripts/factory.py dossier set <id> stage researched
   ```

## 禁止

- 把「没搜到」当成「没有竞争」。搜不到通常是关键词不对。
- 用百度指数/微信指数代替真实用户原声。
- 只调研头部竞品，忽略免费替代品（备忘录、收藏、社群）。
- 把海外结论直接平移，不验证国内付费习惯。

## 完成标准

- `china.demand_signals` ≥ 3，每条有 URL、原文、日期
- `china.competitors` ≥ 2，每个有 `gap`
- `china.localization` 三项齐全
- 能用 100 字说清「谁、什么场景、为什么用我们、为什么付钱」
