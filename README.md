# Indie Factory

把「海外已被付费验证的需求」低成本搬到国内微信小程序生态的孵化工厂。

工厂只做四件事：**找需求、验付费、评价值、留证据**。开发和获客由独立产品仓库承接，工厂本身不写业务代码。

## 30 天目标

10 个候选商机 → 3 个上线 → 1 个跑通正向现金流。不预设每款都赚钱。

## 快速开始

```bash
python3 scripts/factory.py check          # 校验配置与全部商机档案
python3 scripts/factory.py status         # 当前流水线概况
python3 scripts/factory.py dossier list   # 列出商机
python3 scripts/factory.py score --all    # 重算评分、生成排行榜
```

采集（三选一）：

```bash
# 1. 手动投放：把导出的 JSON 放进 data/inbox/，格式见 templates/dossier.example.json
python3 scripts/factory.py collect --source manual

# 2. Product Hunt 官方 API（需要 token，勿抓网页）
export PH_API_TOKEN=xxx
python3 scripts/factory.py collect --source producthunt --days 7 --limit 20

# 3. Product Hunt 官方 RSS（无 token）
python3 scripts/factory.py collect --source rss --limit 20
```

## 浏览器操作

需要打开网页、登录、填表、截图或读取页面数据时，统一用 `ego-browser`，不用内置浏览器：

1. 先读 `skill://ego-browser`，执行 `ego-browser skill` 获取当前版本指南。
2. 复用本人已登录会话；账号、验证码、2FA 交给本人，不猜凭据。
3. 只读取证留 URL + 短引用 + 日期；结束调用 `finish`。

完整约束见 [AGENTS.md](AGENTS.md) 的「浏览器操作」一节。

## 命令

| 命令 | 作用 |
|---|---|
| `collect --source manual\|producthunt\|rss` | 采集并去重，写入 `data/opportunities/` |
| `dossier new --name --url --source` | 手动新建商机档案 |
| `dossier set <id> <path> <value>` | 按点路径写字段，value 可为 JSON |
| `dossier add <id> <path> <value>` | 向数组字段追加（证据、需求信号、竞品） |
| `dossier show <id>` | 查看档案 |
| `dossier list [--verdict] [--stage]` | 列表 |
| `score [id ...] --all` | 校验六维评分 → 算总分 → 过闸门 → 出榜 |
| `status` | 阶段分布、候选榜、最近批次 |
| `check` | 配置/档案/评分漂移全量校验，失败退出码 1 |

`dossier set` 示例：

```bash
python3 scripts/factory.py dossier set ph-ai-voice-1a2b3c \
  product.pricing '[{"model":"subscription","price":19,"currency":"USD","period":"month"}]'
```

## 目录

```
AGENTS.md                  # 最高运营规则，Agent 必读
.agents/skills/            # 9 个阶段 skill（SKILL.md + references/）
.agents/workflows/         # 日/周/单品工作流契约
config/                    # 信息源、评分权重与闸门、产品注册表
data/                      # 商机档案、批次、索引、排行榜、经营数据
products/                  # 每个产品的档案与 PRD（代码在独立仓库）
scripts/                   # 采集、档案、评分、报表 CLI
templates/                 # PRD、调研、复盘模板
tests/                     # 工具链单测
```

## 数据流

```
data/inbox/*.json ──┐
Product Hunt API ───┼─> collect ─> data/opportunities/<id>.json（唯一事实源）
Product Hunt RSS ───┘                    │
                                         ├─ revenue-validation 填 product.evidence
                                         ├─ market-research   填 china.*
                                         └─ opportunity-scoring 填 score.dimensions
                                                    │
                                         score ──> data/index.json
                                                   data/validated/index.json
                                                   data/rejected/index.json
                                                   data/metrics/ranking-<date>.md
```

档案一旦建立只增不改语义：阶段推进用 `stage`，判断留 `history`，不覆盖旧证据。

## 边界

- 仅 Python 3.11+ 标准库，无第三方依赖；配置文件用 `scripts/lib/yaml_lite.py` 解析（YAML 子集，遇到不支持的语法直接报错，不猜）。
- 评分脚本只做算术与闸门校验。六维分数和理由由 Agent 依据证据填写，脚本拒绝无理由分数。
- 批量采集走官方 API / RSS / 手动导入；单页核验用 ego-browser 在本人会话里只读取证，不做批量抓取，不绕平台 ToS。
- 需要登录态的操作（竞品页面、小红书、后台取数、发草稿）统一用 `ego-browser`，复用本人会话；先读 `skill://ego-browser` 并执行 `ego-browser skill`。
- 流量主门槛、虚拟支付资质、小程序备案等政策会变，`product-release` 阶段必须现场核对官方文档，仓库内不存过期的政策结论。
