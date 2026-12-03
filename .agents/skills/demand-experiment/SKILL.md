---
name: demand-experiment
description: 开发前用效果图与内容测试真实需求、价格接受度，避免为伪需求写代码
---

# 需求实验

目标：在写代码前，用最低成本回答「有人会打开吗？会付 9.9 吗？」
不卖不存在的产品，不伪造评价，不误导用户付款。

## 输入

- `stage=scored` 且 `verdict=candidate` 的档案
- `china.localization` 的 wedge、paywall、distribution
- 现有需求原声与竞品 gap

## 产物

`experiment` 对象：

```json
{
  "result": "pending",
  "channel": "xiaohongshu",
  "started_at": "2026-12-04",
  "ended_at": "2026-12-10",
  "reach": 0,
  "intent_signals": 0,
  "price_accepts": 0,
  "notes": "",
  "evidence": []
}
```

## 步骤

1. 做 3 张效果图：输入页、结果页、付费墙。可以用设计工具或小程序截图拼，
   但必须标明是「效果预览」，不得伪装成已上线产品。

2. 发 3 类内容，连续 7 天，每天 1 条：

   - 痛点型：只讲场景，不露产品。
   - 演示型：录屏/图文走一遍核心链路。
   - 价格型：直接说「准备做，9.9/月，有人要吗」。

3. 只统计三类高意向行为，**每条一个证据**，逐条记 URL、原文和 `kind`：

   - 评论/私信问「哪里用」「怎么买」「求链接」→ `kind=intent`。
   - 明确说价格可接受、愿意付费 → `kind=price_accept`（同时算作意向）。
   - 只点赞收藏 → 不记。

   意向数与价格接受数由脚本按去重 URL 自动统计，不要手填。

4. 写入档案：

   ```bash
   python3 scripts/factory.py dossier set <id> experiment '{
     "result": "pending",
     "channel": "xiaohongshu",
     "started_at": "2026-12-04",
     "ended_at": "2026-12-10",
     "reach": 800,
     "intent_signals": 0,
     "price_accepts": 0,
     "notes": "演示型笔记带来主要意向",
     "evidence": [
       {"kind": "intent", "url": "https://xhs.example/post/1", "quote": "这个在哪能用", "observed_at": "2026-12-06"},
       {"kind": "price_accept", "url": "https://xhs.example/post/2", "quote": "9块9可以，什么时候上线", "observed_at": "2026-12-06"}
     ]
   }'
   ```

   `intent_signals` / `price_accepts` 保持 0 或照抄推导值，`factory.py check` 会校验一致性。

5. 判定（阈值来自 `config/scoring.yaml` 的 `experiment`）：

   - 通过：意向证据 ≥10，且 `price_accept / intent ≥ 20%`。
   - 失败：触达足够但意向不足，或价格接受率过低 → 改楔子或淘汰。
   - 无效：触达 <100，先换选题/渠道重做，不下结论。

   脚本按证据重新计数，填大数字不会放行。

   ```bash
   python3 scripts/factory.py dossier set <id> experiment.result passed
   python3 scripts/factory.py dossier advance <id> planned
   ```

## 禁止

- 收钱、预售、承诺交付时间；实验不是卖货。
- 伪造评论、找人刷「求链接」。
- 把点赞收藏算作意向。
- 被问到时否认是预览；必须说明「还没上线，在验证需求」。
- 平台不允许的导流方式（评论区留微信号等）一律不用。

## 完成标准

- 至少 3 条内容、7 天窗口、可回访链接
- 意向与价格接受逐条有原文，计数由脚本按证据去重统计
- 结论明确：通过 / 失败 / 无效，并写下一步
- 未上线、未收款、未误导
