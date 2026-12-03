# products/

每个产品一个子目录，只放**档案与需求**，代码在各自的独立 Git 仓库。

```
products/
  <slug>/
    PRD.md          # 由 product-design 产出
    assets/         # 图标、截图、素材源文件
    notes.md        # 决策记录与复盘链接
```

约定：

- `<slug>` 与商机档案 id 一致，便于从产品反查证据链。
- 建仓、AppID、变现方式登记在 `config/projects.yaml`。
- 不把小程序代码、`node_modules`、构建产物放进本仓库。
- 上线后经营数据写 `data/metrics/<slug>/`，不回填到 PRD。
