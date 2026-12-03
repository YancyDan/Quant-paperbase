# Quant PaperBase

- GitHub Pages 是公开阅读入口。书目唯一来源是 `data/papers.json`，跨篇综述索引在 `data/syntheses.json`，逐篇公开导读在 `reviews/Qxx.md`，跨篇对比综述在 `synthesis/Sxx.md`。保持编号稳定，新增时取下一编号。
- 本地原文按论文编号放在 `papers/`（例如 `Q01.pdf`），由 `.gitignore` 忽略，禁止提交大文件或受版权限制的 PDF。
- 更新书目、导读或综述后，运行 `python3 scripts/check.py`、`python3 scripts/build.py` 和 `python3 scripts/check.py --dist`。修改代码后运行 `python3 -m unittest discover -s scripts`。Pages 仅部署校验后的 `dist/`。
- `papers/`、`research/` 和 `archive/` 由 `.gitignore` 忽略；私密路径、凭据、内部计划与未公开记录禁止写入公开目录。
