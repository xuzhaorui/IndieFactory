# Indie Factory

把「海外已被付费验证的需求」低成本搬到国内微信小程序生态的孵化工厂。

工厂只做四件事：**找需求、验付费、评价值、留证据**。开发和获客由独立产品仓库承接。

核心目标不是快速做 100 个产品，而是**低成本排除 99 个不值得开发的需求**。

## 30 天目标

100 个海外商机 → 30 个付费验证 → 10 个国内调研 → 3 个需求实验 → 1 个 MVP。
不预设每款都赚钱。

## 快速开始

```bash
python3 scripts/factory.py check     # 校验配置、档案与评分漂移
python3 scripts/factory.py status    # 流水线概况
python3 scripts/factory.py sources   # 信息源清单
python3 scripts/factory.py score     # 重算评分、重建榜单
```

采集：

```bash
python3 scripts/factory.py collect --source manual
export PH_API_TOKEN=xxx
python3 scripts/factory.py collect --source producthunt --days 2 --limit 20
python3 scripts/factory.py collect --source rss --limit 20
```

## 命令

| 命令 | 作用 |
|---|---|
| `collect --source manual\|producthunt\|rss` | 采集；重复项更新热度快照 |
| `dossier new --name --url --source` | 新建档案 |
| `dossier set <id> <path> <value>` | 写字段（`stage`/`decision`/`score` 受保护） |
| `dossier add <id> <path> <value>` | 向数组追加证据、信号、竞品 |
| `dossier advance <id> <stage>` | 按状态机推进，校验前置条件 |
| `dossier show/list` | 查看档案 |
| `decision <id> approved\|rejected --by --note` | 人工决策，approve 需理由 |
| `score` | 六维加权、闸门、否决、单位经济、重建榜单 |
| `sources` | 打印信息源与命令 |
| `workflow list\|run <name> [--dry-run]` | 查看/执行工作流中的命令 |
| `status` | 阶段分布、否决数、候选 |
| `check` | 配置/档案/评分/单位经济漂移校验 |

## 评分

六维：国内需求 30、获客 25、利润 20、海外付费 15、开发成本 5、复购 5。

- 证据分级 S/A/B/C/D，只有 S/A 过闸门；**定价页是 C**。
- 每个维度必须附档案内 URL 引用，脚本校验。
- 需求信号按 URL 去重，且至少来自 2 个平台；付费意愿至少 2 条。
- 单位经济按公式计算，负值一票否决。
- 合规 blocked、免费替代品已够用，一票否决。
- 加权、闸门、排序由脚本负责，Agent 只给分与理由。

权重与阈值在 `config/scoring.yaml`，锚点在
`.agents/skills/opportunity-scoring/references/rubric.md`。

## 目录

```
AGENTS.md                  # 最高运营规则
.agents/skills/            # 12 个阶段 skill
.agents/workflows/         # 日/周/单品工作流
config/                    # 信息源、评分、产品注册表
data/                      # 档案、批次、索引、排行榜、经营数据
products/                  # 产品档案与 PRD（代码在独立仓库）
scripts/                   # 采集、档案、评分、工作流 CLI
templates/                 # PRD、调研、复盘、档案示例
tests/                     # 工具链单测
```

## 状态机

```
discovered → validated → researched → scored → experiment → planned → building → released → growing → retired
```

任何阶段可转 `rejected`。跳级、缺证据、未批准都会被 `dossier advance` 拒绝。

## 浏览器操作

需要打开网页、登录、填表、截图或读取页面数据时，统一用 `ego-browser`：

1. 先读 `skill://ego-browser`，执行 `ego-browser skill`。
2. 复用本人已登录会话；账号、验证码、2FA 交给本人。
3. 只读取证留 URL + 短引用 + 日期；结束调用 `finish`。

完整约束见 [AGENTS.md](AGENTS.md) 的「浏览器操作」。

## 公开仓库与私有数据

仓库可以公开，商业数据默认不入库：

- `data/opportunities/`、`data/validated/`、`data/rejected/`、`data/metrics/`、`data/index.json`、`products/<slug>/` 都在 `.gitignore`。
- 保留在仓库里的只有代码、配置、模板、示例档案和目录说明。
- `factory.py check` 会检测被 git 跟踪的私有文件，阻止误提交。
- 需要分享证据时，手动导出脱敏摘要，不把原始档案推到公开仓库。

## 边界

- 仅 Python 3.11+ 标准库，无第三方依赖；配置用 `scripts/lib/yaml_lite.py` 解析（YAML 子集，不支持即报错）。
- 批量采集走官方 API / RSS / 手动导入；单页核验用 ego-browser 只读，不批量抓取、不绕 ToS。
- 需求实验不收款、不预售、不伪造评价。
- 流量主门槛、虚拟支付资质、备案等政策会变，发布前必须核对官方文档。
