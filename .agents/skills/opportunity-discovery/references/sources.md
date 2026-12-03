# 信息源使用说明

| 平台 | 能拿到什么 | 拿不到什么 | 接入方式 |
|---|---|---|---|
| Product Hunt | 新品、tagline、upvotes、评论、官网 | 真实营收、留存 | 官方 GraphQL API / 官方 RSS |
| TrustMRR | 创始人自报 MRR、增长率、产品链接 | 未经审计的财务口径 | ego-browser 只读，手动摘录 |
| Indie Hackers | 变现路径、定价实验、失败复盘 | 标准化营收 | ego-browser 只读 |
| X | 创始人 MRR 截图、build in public | 可验证性 | ego-browser 只读，标注自述 |
| Reddit | 未满足需求、替代方案抱怨 | 国内需求 | ego-browser 只读 |
| App Store | 付费榜产品、差评 | 真实收入 | ego-browser 只读 |
| 小红书 | 国内用户抱怨、求推荐、价格接受 | 规模化量化 | ego-browser 只读 |
| 微信搜一搜 | 小程序竞品、服务号、内容供给 | 竞品收入 | ego-browser 只读 |

`python3 scripts/factory.py sources` 打印当前目录与命令；`config/sources.yaml` 是唯一来源。

## 采集边界

- 只用公开 API、RSS、平台导出；不模拟登录、不绕验证码。
- 登录态单页核验统一用 `ego-browser` 复用本人会话；不导出 Cookie，不批量翻页。
- 不把整页内容复制进仓库。只留 URL、≤200 字短引用、观察日期。
- 付费墙后的数据不猜、不估算；拿不到写 `unknown` 并记录缺口。

## 增长信号

- 同一产品至少两次采集，比较 `product.traction.history` 的 votes/comments。
- 首次出现收入、涨价、付费用户讨论，写 `history` 备注。
- 只高 upvotes、无付费信号 → 观察池，不进入验证。
- 连续两期热度下降 → 降权，不因旧数据给高分。

## 搜索式模板

- 小红书：`<需求词> 求推荐`、`<需求词> 好用吗`、`<需求词> 多少钱`
- 微信搜一搜：`<功能词> 小程序`、`<功能词> 会员`
- Product Hunt：topic + pricing，优先看评论区「已经付钱」
- Indie Hackers：`<品类> revenue`、`<品类> pricing`
- Reddit：`<problem> alternative`、`willing to pay for`
