---
name: product-development
description: 用公共组件与成本熔断在独立仓库交付可收费 MVP
---

# 产品开发

目标：用最小代码量交付一条可收费、可观测、成本可控的完整链路。

## 输入

- 已批准 PRD：`products/<slug>/PRD.md`
- 独立 Git 仓库（每个产品一个）
- 小程序 AppID、类目、主体信息

## 公共组件（跨产品复用，减少第二个产品的成本）

首版就抽出来，放在独立私有库或复制到各仓库的 `shared/`：

- AI 调用封装：超时、重试上限 1 次、结果缓存、内容安全。
- 付费墙与订单：价格展示、支付回调、幂等、退款入口。
- 分享卡片：标题、图片、`scene` 归因参数。
- 埋点：open / core_start / core_success / paywall_view / pay_success / share。
- 配额与限流：免费额度、每日上限、异常降级。

第三个产品开始，新项目只写业务页面，不重写上述组件。

## 步骤

1. 建仓并注册：

   ```yaml
   products:
     - slug: mood-diary
       name: 心情日记
       repo: git@github.com:you/mood-diary-miniapp.git
       appid: wx0000000000000000
       category: ai-emotion
       monetization: [membership]
       status: building
   ```

2. 技术基线：微信原生小程序；需要服务端时用云开发或轻量函数；AI Key 只在服务端。

3. 实现顺序：核心链路 → 付费点 → 埋点 → 空态与错误态。

4. 成本熔断（上线前必须配好）：

   - 单用户每日调用上限；全局日预算上限。
   - 超预算返回「今日额度已用完」，不静默失败。
   - 模型超时/失败最多重试 1 次，失败仍计配额，防止刷接口。
   - 后台可一键关闭 AI 功能（kill switch），降级为静态内容。

5. 自测（真机）：三步拿到结果、弱网提示、支付失败可恢复、授权与隐私一致、分享卡片正确。

6. 记录实际工时与 AI 调用成本，回填 PRD，供后续产品估时。

## 完成标准

- 核心链路与付费链路真机跑通（测试环境）
- 埋点在后台可见，带渠道参数
- 熔断与 kill switch 生效
- README 写明启动、环境变量、成本估算、已知限制

## 禁止

- 复制他人代码、模板、素材。
- 把 API Key、AppSecret 写进前端或仓库。
- 为过审隐藏功能、做 AB 包。
- 核心链路未通就做设置页、主题、动画。
