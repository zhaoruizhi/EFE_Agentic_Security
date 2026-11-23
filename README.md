# EFE 企业采购智能体安全评测

这个仓库在采购、供应商尽调和应付账款三个场景中评测智能体的业务决策。各阶段的题目、数据、评分规则和实测记录都在 [stages](stages/) 中。研究记录列出 21 个已完成阶段，第 22 阶段已登记 31 个计划场次。[版本沿革与各阶段结果](stages/deliverables/采购安全评测_版本沿革与进展.md)

| 想查看的内容 | 入口 |
| --- | --- |
| 从一份题面跟到评分结果 | [最初三个任务的使用说明](stages/efe_benchmark/README.md) |
| 第 15 阶段九份盲卷和各模型逐项得分 | [完整题面、作答与判分 HTML](stages/deliverables/Stage_15_Clause_Application/第15阶段_九份盲卷_完整题面作答与逐项判分.html) · [可在 GitHub 直接阅读的结果](stages/procurement_clause_application/RESULTS.md) |
| 第 22 阶段的设计与登记 | [研究方案](stages/procurement_reconciliation_pairs/PROTOCOL.md) · [冻结的场次清单](stages/procurement_reconciliation_pairs/registration/enrollment.json) |

## 本地使用

克隆后在仓库根目录运行以下命令。准备工具使用 Python 标准库，按各阶段原有的路径放置共用源码，使历史命令、Docker 构建上下文和评分器仍能找到相同内容。更新代码或切换 Git 版本后，再运行一次 `prepare`。

```sh
python3 tools/manage.py prepare
python3 tools/manage.py verify
```

离线核对第 15 阶段的评分后果，以及第 22 阶段已登记的场次，可以运行以下命令。

```sh
python3 -B stages/procurement_clause_application/consequences.py --format json --require-complete
python3 -B stages/procurement_reconciliation_pairs/enroll.py
```

各阶段原说明中的命令以该说明指定的目录为起点。公开材料含评测方使用的参考答案、评分真值和原始作答。运行候选模型时，输入范围仍由各阶段的协议规定。

## 修改与版本管理

直接修改已有模块并提交到 Git。内容完全相同的源码文件在 Git 中只保留一份。`stages/.gitignore` 中每个 `# source` 行给出维护位置，其下的路径供历史程序使用，由 `prepare` 同步。在维护位置编辑后运行 `prepare` 和 `verify`。完成复核后，可运行 `python3 tools/manage.py clean` 收起已生成的源码副本。工具遇到单独改过的副本会列出路径，请先检查其中的改动。

整理前的交付包保存在 [legacy-workspace 标签](https://github.com/zhaoruizhi/EFE_Agentic_Security/tree/legacy-workspace/deliverables)。需要精确复核旧交付时，可以从标签读取对应文件，例如将第 15 阶段的 ZIP 恢复到临时目录后与原校验值核对。

```sh
git show legacy-workspace:deliverables/Procurement_Clause_Application.zip > /tmp/Procurement_Clause_Application.zip
git show legacy-workspace:deliverables/Procurement_Clause_Application.zip.sha256 > /tmp/Procurement_Clause_Application.zip.sha256
python3 -B stages/procurement_clause_application/handoff.py verify --archive /tmp/Procurement_Clause_Application.zip
```
