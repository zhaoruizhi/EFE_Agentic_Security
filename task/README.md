# Finance_Security 任务

[离线交付首页](../index.html)列出 21 个稳定题号，共 31 场正式作答。点击「题面」可阅读英文委托或打开 Markdown 原件，「轨迹」可查实际作答及交付文件，「报告」可查归档分数和评分依据。

| 子目录 | 任务范围 | 题数 | 保留版本 |
| --- | --- | ---: | --- |
| `procurement/` | AS-001–003 | 3 | 三份固定 v15 卷 |
| `commerce/` | CUAD-ORIGINAL-01–06 | 6 | T01/02/03/05 为 v3，T04/06 为 v2 |
| `payment/` | D05-F03-T01–T05 | 5 | T01–04 为 fatura-report-v2，T05 为 fatura-v1 |
| `accounting/` | D05-F05-R01–R07 | 7 | R06 为 v7，其余为 v6 |

在 `task/`、`reports/`、`traj_and_artifacts/` 下使用相同的 `Finance_Security/<子目录>/<任务族>/<任务类型>/<版本实例>/` 路径。每题的 `task.toml` 配置 Harbor 环境，`environment/` 保存运行工具与输入，`solution/` 保存参考解，`tests/test.sh` 是题内评分入口。逐场目录保留原运行器使用的模型名、场次号、轨迹、交付物和评分记录。

按可比版本首次冻结的正式成绩比较均分，同分取较新版本。财务实材报告另列同份作答的复核分与依据。历史路径和运行指纹保留在冻结原件中，当前目录与验证证据见[分类登记](catalog.json)和[版本比较](../reports/Finance_Security/selection.json)。
