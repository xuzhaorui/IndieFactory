---
name: opportunity-discovery
description: 从官方渠道采集海外新上线产品，去重、归类并生成商机档案
---

# 商机采集

目标：每天得到一批**有据可查**的新商机，而不是一堆链接。采集只做发现，不做判断。

## 输入

- `config/sources.yaml`：信息源、归类关键词、排除关键词
- Product Hunt 官方 API（`PH_API_TOKEN`）或官方 RSS，或人工导出的 JSON

## 步骤

1. 采集，优先 API，其次 RSS，最后人工导入：

   ```bash
   export PH_API_TOKEN=xxx
   python3 scripts/factory.py collect --source producthunt --days 2 --limit 20
   python3 scripts/factory.py collect --source rss --limit 20
   python3 scripts/factory.py collect --source manual   # 读 data/inbox/*.json
   ```

2. 先干跑确认归类是否正确：

   ```bash
   python3 scripts/factory.py collect --source rss --limit 20 --dry-run
   ```

3. 检查输出：新增 id 数量、跳过重复数量、批次文件 `data/opportunities/<today>.json`。

4. 初筛，只保留同时满足以下条件的产品：

   - 有明确付费入口或定价页（免费 + 无任何付费设计 → 丢弃）
   - 核心交付是「打开即用」的单一功能，不是咨询、代运营、企业销售
   - 不依赖硬件、物流、人工审核重交付
   - 不属于 `product.flags` 里的 `excluded:*`

5. 对保留项补齐 `product.pricing`，并用一句话写清「它替用户省了什么」：

   ```bash
   python3 scripts/factory.py dossier set <id> product.pricing '[
     {"model":"subscription","price":19,"currency":"USD","period":"month"}
   ]'
   ```

6. 记录 `history`：批量操作可用 `dossier set` 备注，逐条判断必须留痕。

## 浏览器取证

需要登录才能看的页面（X、Indie Hackers、TrustMRR 详情）用 `ego-browser`：

1. 先读 `skill://ego-browser` 并执行 `ego-browser skill`。
2. 复用本人已登录会话；遇到登录、验证码、2FA 用 `task.handOff()` 交给本人。
3. 只摘 URL、≤200 字原文、观察日期，写入档案；截图不入库。
4. 不做批量翻页抓取；Product Hunt 仍走 API / RSS，不用浏览器。

## 输出契约

- 每个新产品一个 `data/opportunities/<id>.json`，`stage=discovered`
- 当日批次 `data/opportunities/<today>.json` 只存 id 清单
- 不写 `product.evidence`、不写 `china.*`、不写 `score.dimensions`（属于后续阶段）

## 完成标准

- 当日新增无重复（脚本已按规范化 URL + 名称去重）
- 每条有 URL、名称、tagline、category
- 被排除的项能在 `product.flags` 找到原因

## 失败处理

- API 401/403：token 失效，改用 RSS 或手动导入，不要爬网页。
- RSS 为空或结构变化：记录一次失败，转人工导入，不补造数据。
- 全量重复：说明当天没有新供给，如实汇报，不重复建档案。
