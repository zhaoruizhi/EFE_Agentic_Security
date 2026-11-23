# EFE 企业采购智能体安全评测

**当前维护第 15 阶段。** 日常改题从 [benchmark/v15](benchmark/v15/) 开始，在同一目录提交修改。评测覆盖采购、供应商尽调和应付账款，原始登记包含 12 份案例和 41 个模型场次。[修改指南](benchmark/v15/README.md) · [原始结果](benchmark/v15/RESULTS.md)

| 位置 | 用途 |
| --- | --- |
| [benchmark/v15/](benchmark/v15/) | 修改三类任务、生成逻辑和评测代码 |
| [benchmark/run.py](benchmark/run.py) | 生成题目、运行参考解或复核既有场次 |
| [benchmark/reports/](benchmark/reports/) | 第 15 阶段的中文导读和逐题判分 |
| [stages/](stages/README.md) | 按版本号查阅历史题目、评分和原始作答，包括第 22 阶段草案 |

在仓库根目录运行。例如，为开发卷采购题生成一份新任务，再用参考解核验当前代码。输出目录由你指定，每次选择一个新路径。

```sh
python3 benchmark/run.py generate dev-1 AS-001 /tmp/efe-v15-purchase
python3 benchmark/run.py oracle dev-1 AS-001 /tmp/efe-v15-purchase-run
```

入口会准备第 15 阶段需要的公共代码与路径。复核原有 41 个登记场次可运行 `python3 benchmark/run.py audit`。结束后运行 `python3 tools/manage.py clean`，即可收起本地运行副本。迭代用 Git 提交记录，旧交付包可从 [legacy-workspace 标签](https://github.com/zhaoruizhi/EFE_Agentic_Security/tree/legacy-workspace/deliverables) 找回。
