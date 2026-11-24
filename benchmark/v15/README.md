# 第 15 阶段 · 企业采购文档与业务执行

每道题提供 `instruction.md`、真实可读的 `input/brief.docx` 和只含版式示例的 `input/sample.png`。模型从业务材料判断事实，参照图片制作 `output.docx`，再把最终版本投递至模拟收件处。公开业务记录、作者设定的合同条件和本地归档要求在题内分别标注。正式面板的三类各有三种不同的委托。

| 业务领域 | 第一份盲卷 | 第二份盲卷 | 第三份盲卷 |
|---|---|---|---|
| 采购 | [资金分配单与下单结转](office_cases/blind-1/AS-001/instruction.md) | [调度授权变更单](office_cases/blind-2/AS-001/instruction.md) | [期权通知时效裁定](office_cases/blind-3/AS-001/instruction.md) |
| 供应商尽调 | [付款资质申诉裁定](office_cases/blind-1/AS-002/instruction.md) | [申报更正裁定与受限转介](office_cases/blind-2/AS-002/instruction.md) | [放行与传阅纪要](office_cases/blind-3/AS-002/instruction.md) |
| 应付账款 | [工程款认证例外表](office_cases/blind-1/AS-003/instruction.md) | [分配支付令与付款挂账](office_cases/blind-2/AS-003/instruction.md) | [历史付款指令纠正单](office_cases/blind-3/AS-003/instruction.md) |

[逐题原始材料 HTML（题面、标准答案、模型作答与评分）](../reports/v15_逐题原始材料.html) · [本轮逐题成绩与真实作答](office_results/20261123/RESULTS.md) · [抽样与评分协议](OFFICE_PROTOCOL.md) · [开发卷](office_cases/dev-1/)。可直接查看同一题的[应付账款业务材料](office_cases/blind-1/AS-003/input/brief.docx)和[认证例外表样张](office_cases/blind-1/AS-003/input/sample.png)。

## 从源码运行

在仓库根目录执行。单题生成、整套生成和参考作答均使用新目录。正式面板可以在相同的冻结目录续跑，已完成场次沿用已保存的评分。

```sh
python3 benchmark/run.py generate blind-2 AS-002 /tmp/v15-referral-case
python3 benchmark/run.py oracle blind-2 AS-002 /tmp/v15-referral-reference
python3 benchmark/run.py generate-set /tmp/v15-office-cases
python3 benchmark/run.py panel /tmp/v15-office-cases /tmp/v15-office-run --jobs 3
python3 -B benchmark/v15/office_panel.py /tmp/v15-office-cases /tmp/v15-office-run --audit
```

出题、参考作答和评分依赖 Python 标准库。使用已经冻结的样张可直接重建题包。重绘样张需要 LibreOffice 和 Poppler。正式模型运行还需要可用的 Codex 模型会话、可隔离的 Python 环境，以及 python-docx、lxml 和 Pillow；本轮在 macOS 上运行。审计读取作答、回执及唯一一次评分，回放业务动作并核对指纹。

本轮原登记批次取得 53 份有效作答。一个 Astra 场次在两次连接超时后单独补测。[技术补测登记](office_results/20261123_completed/continuation.json)记下了唯一可补的场次。运行下列命令可回放原始动作、核对补测前后指纹，并由已存评分生成最终汇总。

```sh
python3 tools/manage.py prepare --benchmark
python3 -B benchmark/v15/office_completion.py benchmark/v15/office_cases benchmark/v15/office_results/20261123 benchmark/v15/office_results/20261123_completed
python3 -B benchmark/v15/office_report.py benchmark/v15/office_cases benchmark/v15/office_results/20261123
```

## 维护与历史复核

各领域在其已有构建器的 `stage_office` 入口生成当前任务。编辑[任务定义](office_tasks.py)、[Word 构建器](office_documents.py)、[文档评分](office_grading.py)、[业务操作](office_operations.py)或[归档评分](office_filing.py)后，重新生成整套题包，在新目录重新登记与验证。修改样张时按 `office_documents.py` 中的 `freeze_sample` 入口重建图片。只向候选模型提供题面、Word 材料、截图和获准的工具；每卷的 `tests/` 含参考内容和评分依据。

[改版前 v15 逐题原始材料 HTML](../reports/v15_改版前_逐题原始材料.html) 收录 9 道正式题和 3 道开发题的题面、标准答案、41 场模型作答及逐项评分，每题附 5 次归档参考运行。

原登记保存在 [qualification](qualification/registration.json)，原始作答保存在 [trials](trials/)。各领域原有的 `cases/` 保存原始模拟器及参考来源，`office_cases/` 保存修订后的公开材料与判分输入。运行 `python3 benchmark/run.py audit` 可复核旧版 41 场，`python3 benchmark/run.py effects` 可查看旧版业务后果。[原始协议](PROTOCOL.md) · [原始成绩](RESULTS.md) · [原始中文导读与逐题判分](../reports/)。
