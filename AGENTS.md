# Indie Factory

本文件是仓库内所有 Agent 的最高运营规则。执行任何任务前先读本文件，再读对应 skill。

## 使命

发现海外已经产生真实付费的需求，用半天级 MVP 做本土化微创新，在微信小程序生态内变现。
开发是成本，获客是壁垒，持续盈利才算验证。

## 铁律

1. **证据先行。** 任何关于需求、营收、用户量的结论必须挂 URL + 原文引用 + 观察日期。没有证据就写「未知」，不写估计值。
2. **不虚构。** 禁止编造营收、UV、留存、竞品数据，禁止把「没人搜到」当成「没有竞争」。
3. **人工闸门。** 开发、发布、付费投放前必须有人工确认。Agent 只能产出候选和方案，不能自行上线或花钱。
4. **不复制。** 不复制他人品牌名、Logo、文案、代码和受保护素材；只复用被验证的需求，界面与交互必须独立设计。
5. **不绕过平台。** 批量采集只用官方 API / RSS / 手动导出；不刷量。需要登录态才能看或做的操作（后台取数、定价页、评论区、内容草稿）统一用 `ego-browser` 在本人会话里完成，不模拟登录、不导出 Cookie、不绕验证码。
6. **单一事实源。** 商机状态只存在于 `data/opportunities/<id>.json`。索引与排行榜是生成物，禁止手改。

## 流水线

| # | 阶段 | Skill | 入口 | 产物 | 闸门 |
|---|---|---|---|---|---|
| 1 | discovery | opportunity-discovery | `factory.py collect` | 档案 `stage=discovered` | 有 URL、有定价或付费信号 |
| 2 | validation | revenue-validation | 填 `product.evidence` | 至少一条 medium 以上付费证据 | 无证据 → 停在 discovered |
| 3 | research | market-research | 填 `china.*` | 需求信号 ≥3、竞品 ≥2 且写明 gap | 竞品 gap 空白不得进入评分 |
| 4 | scoring | opportunity-scoring | `factory.py score` | 六维分 + 总分 + 判定 | ≥80 candidate，60–79 watch，<60 reject |
| 5 | design | product-design | 写 `products/<slug>/PRD.md` | PRD + 变现设计 | 人工确认才可开发 |
| 6 | development | product-development | 独立仓库 | 可提审 MVP | 核心链路自测通过 |
| 7 | release | product-release | 独立仓库 | 上线版本 | 主体/类目/备案/隐私全部核对 |
| 8 | growth | growth-marketing | 推广方案 | 首批 100 UV | 有归因参数，无刷量 |
| 9 | review | business-review | 周报 | 放大/维持/淘汰 | 连续两周无增长即降级 |

阶段只能前进或归档，不能跳级。跳级等于没有验证。

## 目录约定

- `data/opportunities/<id>.json` — 商机档案，唯一事实源。
- `data/opportunities/YYYY-MM-DD.json` — 当日采集批次清单，只存 id，不存副本。
- `data/index.json`、`data/validated/index.json`、`data/rejected/index.json`、`data/metrics/ranking-*.md` — 脚本生成，禁止手改。
- `products/<slug>/` — 产品档案与 PRD；代码在独立 Git 仓库，不放进本仓库。
- `.agents/skills/<name>/SKILL.md` — 阶段操作手册；`references/` 放清单与锚点。

## 浏览器操作

任何打开网页、登录、填表、截图、读取页面数据的任务，一律走 `ego-browser`：

1. 先读 `skill://ego-browser`，并执行 `ego-browser skill` 获取当前版本指南；指南缺失结尾标记时按提示落盘再读。
2. 一个目标一个 TaskSpace；复用本人已登录的会话，不新建干净 profile。
3. 需要账号密码、验证码、2FA、设备确认时调用 `task.handOff()` 交给本人，不猜凭据、不绕过。
4. 结束前调用 `finish`；只有用户需要继续查看时才保留页面。
5. 只记录 URL + 必要短引用（≤200 字）+ 观察日期；截图只作本地核验，不入库，不保存整页副本。
6. 禁止：批量翻页抓取、导出 Cookie/存储、自动发帖或支付、绕过平台风控。

不使用内置浏览器或其他浏览器自动化工具；ego-browser 不可用时停下来说明，不降级硬做。

## 数据契约

档案 schema `indie-factory/dossier@1`，字段定义见 `templates/dossier.example.json`。
关键约束：

- `id` 由 `名称slug-URL哈希6位` 生成，创建后不改。
- `product.evidence[]` 每条必须有 `kind`、`url`、`quote`、`observed_at`、`strength`。
- `china.demand_signals[]` 每条必须有 `platform`、`url`、`quote`、`observed_at`。
- `china.competitors[]` 每条必须有 `name`、`url`、`pricing`、`gap`。
- `score.dimensions` 六维齐全，每维 `score` 0–100 且 `reason` 非空；`score.total` 只能由脚本写入。
- `decision.status` 取 `pending|approved|rejected`，只能由人工改为 approved。

## 评分

权重、阈值、闸门的唯一来源是 `config/scoring.yaml`；评分锚点见
`.agents/skills/opportunity-scoring/references/rubric.md`。

Agent 的职责是依据证据给六维打分并写理由，不是算总分。脚本负责加权、闸门、排序、索引。
权重和阈值是初始假设，每积累 10 个真实样本回看一次，用实际经营数据校准。

## 每日协议

1. `factory.py collect` 拉取或导入新商机，去重。
2. 对当日新增做初筛：排除重交付、企业销售、纯 API、硬件类。
3. 对通过初筛的 top 3–5 做付费验证与国内调研，证据写入档案。
4. `factory.py score --all`，输出排行榜与证据缺口。
5. 汇报：3 条推荐 + 每条最缺的证据 + 建议动作。
6. 等人工确认，不开发、不投放。

## 禁止事项

- 未经人工确认创建小程序、提交审核、投放广告。
- 把第三方页面全文或付费数据抓进仓库；只留 URL 和必要短引用。
- 在 `AGENTS.md` 或 skill 里写死易变的平台政策数字；写核对动作。
- 为了让分数过线而调高维度分；理由与证据不匹配视为造假。
