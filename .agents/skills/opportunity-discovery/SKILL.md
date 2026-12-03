---
name: opportunity-discovery
description: 从官方渠道采集海外新上线产品，去重、记录增长快照并生成商机档案
---

# 商机采集

目标：每天得到一批**有据可查、能看趋势**的商机，而不是一堆链接。采集只做发现，不做判断。

## 输入

- `config/sources.yaml`：信息源目录、归类关键词、排除关键词
- Product Hunt 官方 API（`PH_API_TOKEN`）或官方 RSS，或人工导出的 JSON

先看有哪些源：

```bash
python3 scripts/factory.py sources
```

## 步骤

1. 采集，优先 API，其次 RSS，最后人工导入：

   ```bash
   export PH_API_TOKEN=xxx
   python3 scripts/factory.py collect --source producthunt --days 2 --limit 20
   python3 scripts/factory.py collect --source rss --limit 20
   python3 scripts/factory.py collect --source manual   # 读 data/inbox/*.json
   ```

2. 干跑确认归类与排除标记：

   ```bash
   python3 scripts/factory.py collect --source rss --limit 20 --dry-run
   ```

3. 看输出：`created` 新增、`updated` 热度快照、`skipped` 重复。重复项会追加
   `product.traction.history`，连续两次以上才能判断增长趋势，不要只看当天名次。

4. 初筛，只保留同时满足的产品：

   - 有明确付费入口或定价页（免费且无付费设计 → 丢弃）
   - 核心交付是「打开即用」的单一功能，不是咨询、代运营、企业销售
   - 不依赖硬件、物流、重人工
   - 不属于 `product.flags` 里的 `excluded:*`

5. 对保留项补齐 `product.pricing`：

   ```bash
   python3 scripts/factory.py dossier set <id> product.pricing '[
     {"model":"subscription","price":19,"currency":"USD","period":"month"}
   ]'
   ```

6. 记录增长信号：同一产品第二次采集后，比较 `traction.history` 的 votes/comments 变化；
   首次看到 MRR、涨价、付费用户讨论时，写入 `history` 备注。

## 浏览器取证

需要登录才能看的页面（X、Indie Hackers、TrustMRR、Reddit、App Store）用 `ego-browser`：

1. 先读 `skill://ego-browser` 并执行 `ego-browser skill`。
2. 复用本人已登录会话；登录、验证码、2FA 用 `task.handOff()` 交给本人。
3. 只摘 URL、≤200 字原文、观察日期；截图不入库。
4. 不做批量翻页；Product Hunt 仍走 API / RSS。

## 输出契约

- 每个新产品一个 `data/opportunities/<id>.json`，`stage=discovered`
- 当日批次 `data/opportunities/<today>.json` 只存 id
- 不写 `product.evidence`、`china.*`、`score.*`、`unit_economics`（属于后续阶段）

## 完成标准

- 当日新增无重复（按规范化 URL + 名称）
- 每条有 URL、名称、tagline、category、traction
- 重复采集产生了可比较的热度快照
- 被排除项能在 `product.flags` 找到原因

## 失败处理

- API 401/403：token 失效，改用 RSS 或手动导入，不爬网页。
- RSS 为空或结构变化：记录失败，转人工导入，不补造数据。
- 全量重复且无新快照：说明没有新供给，如实汇报。
