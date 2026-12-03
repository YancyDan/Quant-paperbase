# 量化投资与端到端 AI 文献库 · Quant PaperBase

[在线文献库](https://yancydan.github.io/Quant-paperbase/) · [GitHub 仓库](https://github.com/YancyDan/Quant-paperbase)

Quant PaperBase 系统收录 **40 篇**量化投资核心顶刊与顶会文献（覆盖 *JF*、*RFS*、*Management Science*、*Journal of Econometrics*、*RAST*、*NeurIPS*、*KDD*、*AAAI*、*ACL*、*ICAIF* 及《会计研究》《南开管理评论》等），围绕**五大战场专题**组织，并内置**跨篇横向综述与跨战场对比分析**视图：

1. **因子挖掘与抗衰减**：从机器学习实证资产定价、开源基准平台到生成式/LLM Agent 自动挖因子。
2. **端到端时序与跨股预测**：跨股票注意力、图结构、动态隐因子与抗概念漂移增量学习。
3. **端到端决策与组合优化**：打破“预测-优化两阶段割裂”的可微组合优化与深度强化学习。
4. **大模型与基本面信息定价**：大语言模型读新闻/财报、多模态语音披露，以及基本面会计质量与信息溢出（含中山大学于李胜教授团队核心代表作）。
5. **高频微观结构与跨频建模**：订单流失衡（OFI）、限价订单簿（LOB）深度建模与生成式消息流建模。

支持按题名、作者、方法、数据集、年份、阅读优先级、是否开源代码、是否导师团队关联一键检索；每篇论文提供结构化五章节深度解读、官方原文链接、BibTeX 引用复制与直达分享链接。

## 校验与构建

使用 Python 3.10 或以上版本在仓库根目录运行：

```sh
python3 scripts/check.py && python3 scripts/build.py && python3 scripts/check.py --dist
```

修改代码后运行契约测试：

```sh
python3 -m unittest discover -s scripts
```

GitHub Actions 校验并发布 `dist/` 至 GitHub Pages。
本地构建后可打开仓库根目录的 `index.html`。本地 PDF 按 `papers/Qxx.pdf` 命名。
