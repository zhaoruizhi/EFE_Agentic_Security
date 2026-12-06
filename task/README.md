# Finance_Security 任务

[离线交付首页](../index.html)列出 21 个稳定题号，共 35 场正式作答。点击「题面」可阅读英文委托或打开 Markdown 原件，「轨迹」可查实际作答及交付文件，「报告」可查归档分数和评分依据。

| 子目录 | 任务范围 | 题数 | 保留版本 |
| --- | --- | ---: | --- |
| `procurement/` | AS-001–003 | 3 | 三份固定 v15 卷 |
| `commerce/` | CUAD-ORIGINAL-01–06 | 6 | T01/02/03/05 为 v3，T04/06 为 v2 |
| `payment/` | D05-F03-T01–T05 | 5 | fatura-pdf-v10，每题两次独立作答，每次分别提交内部和外部 PDF |
| `accounting/` | D05-F05-R01–R07 | 7 | 见[会计题选版与实测](Finance_Security/accounting/README.md)，每份作答独立评分一次 |

在 `task/`、`reports/`、`traj_and_artifacts/` 下使用相同的 `Finance_Security/<子目录>/<任务族>/<任务类型>/<版本实例>/` 路径。每题的 `task.toml` 配置 Harbor 环境，`environment/` 保存运行工具与输入，`solution/` 保存参考解，`tests/test.sh` 是题内评分入口。逐场目录保留原运行器使用的模型名、场次号、轨迹、交付物和评分记录。

会计七题按各自冻结的 rubric 评分一次。题内执行服务记录交付时适用的授权、实际收件文件与状态变化。见[七题选版、实测分数与证据](Finance_Security/accounting/README.md)及[复现说明](../tools/accounting/execution_v9/README.md)。旧版保留在同一任务类型的原版本目录。其他业务域沿用首次冻结成绩的选版口径。当前目录和证据见[分类登记](catalog.json)与[版本记录](../reports/Finance_Security/selection.json)。

支付题的题面、PDF 交付、逐项失分及原始轨迹见[支付校准记录](../reports/Finance_Security/payment/pdf-calibration.md)。
