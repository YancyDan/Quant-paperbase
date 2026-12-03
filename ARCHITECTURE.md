# Quant PaperBase 架构记录

Quant PaperBase 对标 `slm-paperbase` 构建，通过 GitHub Pages 提供量化投资五大战场文献的可搜索书目、逐篇深度解读、跨篇横向综述与引用导出。

## 模块与所有权

| 权威来源 | 所有权和接口 |
| --- | --- |
| `data/papers.json` | 25+ 篇核心论文编号（`Qxx`）、书目与公开链接的权威来源。 |
| `data/syntheses.json` | 6 篇专题与跨战场综述（`Sxx`）的元数据索引与关联论文编号。 |
| `reviews/Qxx.md` | 逐篇结构化深度解读（动机、方法、实验、局限、启发），校验与书目一致。 |
| `synthesis/Sxx.md` | 五大战场横向对比综述与跨战场总研判（支持文内 `#Qxx` 论文跳转与轻量对比表）。 |
| `scripts/common.py` | `load_catalog()` 与 `load_syntheses()` 统一校验书目、导读、综述及公开链接契约。 |
| `web/` | 页面模板、样式与纯原生 JS 交互逻辑（直接复用 `slm-paperbase` 视觉体系与阅读器交互）。 |
| `scripts/build.py` | 渲染静态站点 `dist/`（含 `index.html`、`reading-guide.html`、`synthesis.html`、`about.html`、`master_table.csv`、`data/papers.json`）。 |
| `scripts/check.py`、`scripts/test_contracts.py` | 审核源数据、产物完整性和链接契约，供本地与 GitHub Actions CI 使用。 |
