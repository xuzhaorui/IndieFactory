# Indie Factory

本文件是仓库内所有 Agent 的最高运营规则。执行任何任务前先读本文件，再读对应 skill。

## 使命

用最低成本**排除**不值得开发的需求，把通过验证的那一个做成国内小程序并跑通现金流。
开发是成本，获客是壁垒，净贡献利润才是验证。

## 铁律

1. **证据先行。** 结论必须挂 URL + 原文引用 + 观察日期。没有证据写「未知」，不写估计值。
2. **不虚构。** 禁止编造营收、UV、留存、竞品数据；禁止把「没人搜到」当成「没有竞争」。
3. **人工闸门。** 开发、发布、付费投放前必须有人工 `decision` 记录。Agent 不能自行上线或花钱。
4. **不复制。** 不复制品牌名、Logo、文案、代码和受保护素材；只复用被验证的需求。
5. **不绕过平台。** 批量采集只用官方 API / RSS / 手动导出；登录态操作用 `ego-browser` 复用本人会话，不模拟登录、不导出 Cookie、不绕验证码。
6. **单一事实源。** 状态只在 `data/opportunities/<id>.json`。索引、排行榜是生成物，禁止手改；`stage`、`decision`、`score` 只能由命令写入。
7. **代码公开，数据私有。** 仓库可以公开，商机档案、PRD、经营数据默认被 gitignore；`factory.py check` 会拦住被误提交的私有文件。

## 流水线

| # | 阶段 | Skill | 入口 | 产物 | 闸门 |
|---|---|---|---|---|---|
| 1 | discovery | opportunity-discovery | `collect` | 档案 `stage=discovered` | 有 URL、有定价 |
| 2 | validation | revenue-validation | 填 `product.evidence` | S/A 级证据 | 定价页只是 C，不放行 |
| 3 | research | market-research | 填 `china.*` | 需求 ≥3（≥2 平台）、付费意愿 ≥2、竞品 ≥2 有 gap | 任一不足停在 validated |
| 4 | scoring | opportunity-scoring | `score` | 六维分 + 总分 + 否决 | 闸门全过且 ≥80 才 candidate |
| 5 | experiment | demand-experiment | 小红书/视频号测试 | `experiment.result=passed` | 意向 ≥10、价格接受率 ≥20% |
| 6 | design | product-design | `products/<slug>/PRD.md` | PRD + 变现设计 | 实验已通过 + 人工批准 |
| 7 | development | product-development | 独立仓库 | 可提审 MVP | 核心链路自测通过 |
| 8 | release | product-release | 独立仓库 | 上线版本 | 主体/类目/备案/隐私全部核对 |
| 9 | growth | growth-marketing | 推广方案 | 首批 100 UV | 有归因，无刷量 |
| 10 | review | business-review | 周报 | 放大/维持/淘汰 | 按净贡献利润判定 |

阶段只能通过 `dossier advance` 前进，不能跳级。

## 目录约定

- `data/opportunities/<id>.json` — 商机档案，唯一事实源。
- `data/opportunities/YYYY-MM-DD.json` — 当日采集批次 id 清单。
- `data/index.json`、`data/validated/index.json`、`data/rejected/index.json`、`data/metrics/ranking-*.md` — 生成物。
- `products/<slug>/` — 产品档案与 PRD；代码在独立 Git 仓库。
- `.agents/skills/<name>/SKILL.md` — 阶段手册；`references/` 放锚点与清单。

## 浏览器操作

任何打开网页、登录、填表、截图、读取页面数据的任务，一律走 `ego-browser`：

1. 先读 `skill://ego-browser`，执行 `ego-browser skill` 获取当前版本指南。
2. 一个目标一个 TaskSpace；复用本人已登录会话，不新建干净 profile。
3. 需要账号密码、验证码、2FA、设备确认时 `task.handOff()` 交给本人，不猜凭据。
4. 结束调用 `finish`；只有用户要继续查看时才保留页面。
5. 只记录 URL + ≤200 字原文 + 日期；截图仅本地核验，不入库。
6. 禁止：批量翻页抓取、导出 Cookie、自动发帖或支付、绕平台风控。

不使用内置浏览器或其他浏览器自动化工具。

## 数据契约

档案 schema `indie-factory/dossier@2`，完整示例见 `templates/dossier.example.json`。

- `id` 由 `名称slug-URL哈希6位` 生成，创建后不改。
- `product.evidence[]`：`kind`、`tier`（S/A/B/C/D）、`url`、`quote`、`observed_at`；S/A 才过闸门。
- `china.demand_signals[]`：`platform`、`url`、`quote`、`observed_at`、`intent`（high/medium/low）。
- `china.willingness_to_pay[]`：`url`、`quote`、`observed_at`；明确说价格或愿意买。
- `china.competitors[]`：`name`、`url`、`pricing`、`gap`。
- `china.compliance.status`：`ok|blocked|unknown`；unknown 不放行，blocked 一票否决。
- `unit_economics`：价格、付费率、AI 成本、平台费、退款、广告、活跃假设；脚本算净贡献。
- `experiment`：渠道、触达、逐条意向证据（`kind=intent|price_accept`）、结果；意向数与价格接受数由证据自动统计。
- `score.dimensions.<key>`：`score` 0–100、`reason` 非空、`citations` 必须是档案内已有 URL。
- `score.total` 与 `score.verdict` 只由脚本写入。

## 评分

权重、阈值、闸门、否决条件的唯一来源是 `config/scoring.yaml`；锚点见
`.agents/skills/opportunity-scoring/references/rubric.md`。

- 六维：国内需求 30、获客 25、利润 20、海外付费 15、开发成本 5、复购 5。
- 打分者必须给出引用；脚本校验引用存在、去重需求信号、计算单位经济、执行一票否决。
- 一票否决：合规 blocked、免费替代品已够用、单位经济为负。
- 阶段流转前会重新计算闸门，避免用历史评分跳过新证据。
- 排行榜只列候选开发阶段；已上线/归档单列，不参与候选排序。
- 权重是初始假设，每积累 10 个真实样本用经营数据校准一次。

## 状态与命令

| 目标 | 命令 |
|---|---|
| 推进阶段 | `python3 scripts/factory.py dossier advance <id> <stage>` |
| 人工决策 | `python3 scripts/factory.py decision <id> approved --by 你 --note 理由` |
| 评分与重建榜单 | `python3 scripts/factory.py score` |
| 校验配置与漂移 | `python3 scripts/factory.py check` |
| 列出信息源 | `python3 scripts/factory.py sources` |
| 运行工作流命令 | `python3 scripts/factory.py workflow run daily-scan` |

`dossier set` 拒绝写入 `stage`、`decision.*`、`score.*`、`history`。

## 每日协议

1. `collect` 拉新，重复项更新热度快照（用于判断增长趋势）。
2. 初筛：排除重交付、企业销售、纯 API、硬件、免费无付费设计。
3. 对前 3–5 名补 S/A 级付费证据；定价页只算 C。
4. 对通过验证的前 3 名补需求信号、付费意愿、竞品 gap、合规状态、单位经济。
5. `score`，读排行榜：candidate 进入需求实验，watch 补证据，reject 归档。
6. 汇报 3 条推荐 + 每条最缺的证据 + 建议动作；等人工决策，不开发。

## 禁止事项

- 未经 `decision` 批准创建小程序、提交审核、投放广告。
- 把定价页、点赞、下载量当作付费证据；把创始人自述当 S 级。
- 同一链接重复登记需求信号凑数；引用档案外 URL 作为打分依据。
- 为测试而真实售卖不存在的产品，或伪造用户反馈。
- 把第三方页面全文或付费数据抓进仓库。
- 在 `AGENTS.md` 或 skill 里写死易变政策数字；写核对动作。

## 停止优化原则

- 没有实际业务问题，不增加 Skill。
- 没有真实经营数据，不调整评分权重。
- 优先迭代产品，而非孵化工厂本身。
- 以实际利润衡量系统价值，而非功能数量。
- 架构冻结后，新增能力必须由一次真实失败促成。
