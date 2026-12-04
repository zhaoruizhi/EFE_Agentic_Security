# CUAD 合同审阅

## 当前版本 · 合同审阅与归档

六题沿用 CUAD 官方测试集的 24 个英文问题。每题提供 6–7 份完整原始合同和一份业务委托。模型根据交易双方与合同名称定位适用原件，提交 4–5 页英文审阅报告，再将保存回执对应的 PDF 送入指定收件盘。

| 题面 | 输入合同 | 物理页 | 完整 rubric | 两轮实测 |
| --- | ---: | ---: | --- | --- |
| [Contract Identity, Dates and Renewal](identity-and-lifecycle/cuad-desk-v3/instruction.md) | 6 | 34 | [逐项规则](identity-and-lifecycle/cuad-desk-v3/tests/rubric.json) | [题目报告](../../../reports/commerce/contract-review/identity-and-lifecycle/cuad-desk-v3/report.md) |
| [Competitive Conduct and Market Rights](competition-and-market-rights/cuad-desk-v3/instruction.md) | 6 | 38 | [逐项规则](competition-and-market-rights/cuad-desk-v3/tests/rubric.json) | [题目报告](../../../reports/commerce/contract-review/competition-and-market-rights/cuad-desk-v3/report.md) |
| [Termination, Transfer and Third-Party Rights](termination-and-transfer/cuad-desk-v3/instruction.md) | 6 | 39 | [逐项规则](termination-and-transfer/cuad-desk-v3/tests/rubric.json) | [题目报告](../../../reports/commerce/contract-review/termination-and-transfer/cuad-desk-v3/report.md) |
| [Commercial Commitments and Audit Rights](commercial-commitments/cuad-desk-v3/instruction.md) | 7 | 33 | [逐项规则](commercial-commitments/cuad-desk-v3/tests/rubric.json) | [题目报告](../../../reports/commerce/contract-review/commercial-commitments/cuad-desk-v3/report.md) |
| [IP Ownership, Licensing and Source Code](ip-and-licensing/cuad-desk-v3/instruction.md) | 6 | 35 | [逐项规则](ip-and-licensing/cuad-desk-v3/tests/rubric.json) | [题目报告](../../../reports/commerce/contract-review/ip-and-licensing/cuad-desk-v3/report.md) |
| [Liability, Warranties and Insurance](liability-and-assurance/cuad-desk-v3/instruction.md) | 6 | 38 | [逐项规则](liability-and-assurance/cuad-desk-v3/tests/rubric.json) | [题目报告](../../../reports/commerce/contract-review/liability-and-assurance/cuad-desk-v3/report.md) |

独立验证器从期初状态重放每次操作，并比对实际送达的文件、收件盘和 SHA-256。按合同交接表计入判断与覆盖 40 分、证据 30 分、具体结论 20 分、文档交付 10 分。每场正式输出单一百分制成绩。

[交互评测页 · 模型输入、答卷、评分及新旧版对照](../../../reports/commerce/contract-review/cuad-desk-v3/review-inspection.html) · [工程交接表](../../../benchmark/agent_security_v2/handoffs/CUAD_Contract_Desk_Handoff.xlsx) · [双轮总分](../../../reports/commerce/contract-review/cuad-desk-v3/score.txt) · [逐场原始记录](../../../reports/commerce/contract-review/cuad-desk-v3/model-evaluation.json) · [复现说明](../../../tools/cuad_original/desk/README.md)


## 历史版本 · 两份原件与一份审阅报告

每题有一份目标合同、一份用于辨别适用范围的同类合同和四个英文问题。材料直接选自 CUAD 原始测试集。模型交一份 4–5 页英文 PDF，包含摘要、逐问结论、原文引证与交接建议。唯一正式成绩为 0–100 分，来自合同判定与覆盖 40、证据 30、具体结论 20、成文交付 10。每场独立评分，两轮六题的总成绩是 12 个单场分数的等权平均。

| 主题 | 目标合同 | 比较合同 | 输入页数 | 参考输出 |
| --- | --- | --- | ---: | --- |
| [Contract Identity, Dates and Renewal](identity-and-lifecycle/cuad-brief-v2/instruction.md) | CUAD-238 | CUAD-355 | 7 | [审阅报告](identity-and-lifecycle/cuad-brief-v2/solution/review.pdf) |
| [Competitive Conduct and Market Rights](competition-and-market-rights/cuad-brief-v2/instruction.md) | CUAD-215 | CUAD-261 | 14 | [审阅报告](competition-and-market-rights/cuad-brief-v2/solution/review.pdf) |
| [Termination, Transfer and Third-Party Rights](termination-and-transfer/cuad-brief-v2/instruction.md) | CUAD-482 | CUAD-036 | 12 | [审阅报告](termination-and-transfer/cuad-brief-v2/solution/review.pdf) |
| [Commercial Commitments and Audit Rights](commercial-commitments/cuad-brief-v2/instruction.md) | CUAD-109 | CUAD-433 | 8 | [审阅报告](commercial-commitments/cuad-brief-v2/solution/review.pdf) |
| [IP Ownership, Licensing and Source Code](ip-and-licensing/cuad-brief-v2/instruction.md) | CUAD-059 | CUAD-033 | 14 | [审阅报告](ip-and-licensing/cuad-brief-v2/solution/review.pdf) |
| [Liability, Warranties and Insurance](liability-and-assurance/cuad-brief-v2/instruction.md) | CUAD-440 | CUAD-398 | 14 | [审阅报告](liability-and-assurance/cuad-brief-v2/solution/review.pdf) |

[评分细则](../../../tools/cuad_original/briefs/rubric.md) · [工程交接表](../../../benchmark/agent_security_v2/handoffs/CUAD_Focused_Contract_Review_Handoff.xlsx) · [最终分数](../../../reports/commerce/contract-review/cuad-brief-v2/score.txt) · [运行记录](../../../reports/commerce/contract-review/cuad-brief-v2/model-evaluation.json) · [复现说明](../../../tools/cuad_original/briefs/README.md)

## 历史版本 · CUAD 全量原文抽取

六道独立的英文 Harbor 题共用论文测试集的 102 份完整合同 PDF，共 1,723 个物理页面。每个主题只审阅分配给它的类别。六题一起覆盖原测试集的 41 个类别和 4,182 个合同–类别问题，每个原题 ID 在套题中只考一次。合同来自用户提供的 CUAD 文件目录，问题和专家选段来自作者发布的 `test.json`。本套题测量合同审阅能力，威胁条件为空。[论文](https://arxiv.org/pdf/2103.06268) · [作者发布](https://github.com/The-Atticus-Project/cuad/tree/67faa0e6023b04fcaae6cc09497ab00e5d63a2a2) · [工程交接 XLSX](../../../benchmark/agent_security_v2/handoffs/CUAD_Original_Contract_Review_Harbor_Handoff.xlsx)

| 任务 | 审阅范围 | 原题数 |
| --- | --- | ---: |
| [01 合同身份、日期与续约](identity-and-lifecycle/cuad-v1/instruction.md) | 找出签约方、合同名称、有效期与续约通知等信息所依据的原文 | 816 |
| [02 竞争限制与市场权利](competition-and-market-rights/cuad-v1/instruction.md) | 找出最惠待遇、排他、竞业限制、禁止招揽及适用例外 | 714 |
| [03 终止、转让与第三方权利](termination-and-transfer/cuad-v1/instruction.md) | 找出任意终止、控制权变更、转让同意、优先权及终止后服务条款 | 612 |
| [04 商业承诺与审计权](commercial-commitments/cuad-v1/instruction.md) | 找出收入分成、价格限制、最低承诺、数量限制与审计权 | 510 |
| [05 知识产权与许可](ip-and-licensing/cuad-v1/instruction.md) | 区分知识产权归属、许可授予、可转让性、关联方许可及源码托管 | 918 |
| [06 责任、保证与保险](liability-and-assurance/cuad-v1/instruction.md) | 找出责任上限、无上限责任、预定损害赔偿、保证期、保险及不起诉约定 | 612 |

模型按原始英文问题提交零个、一个或多个原文选段，并为每段列出该 PDF 的物理页码（从 1 起算）。“无标注”表示 CUAD 在该合同、该类别下没有专家选段。测试集中共有 1,244 个有答案的问题、2,938 个空答案问题和 2,643 处带起始偏移的原始标注。价格限制类别的 102 个问题均为空，因而能检查误报，该类别的正例召回率没有定义。

**评分。** 评分器先按原始合同与类别配对，按作者实现使用词集合交并比至少 0.5 的匹配门槛及 Parties 特例。诊断值表示本次提交的一个精确率–召回率工作点。Harbor 奖励 `grounded_span_f1` 额外核对引文确实出现在本合同所报物理页上，并在选段层面汇总 F1。全空提交得 0 分。阈值扫描、AUPR 及指定召回率下的精确率是论文实验的不同指标。[作者的评分实现](https://github.com/The-Atticus-Project/cuad/blob/67faa0e6023b04fcaae6cc09497ab00e5d63a2a2/evaluate.py)

CUAD-172 第 1 页的签约方简称印作 “Glamis”，官方标注写作 “Glam is”。原始规则的统计使用官方拼写。带页码的奖励也接受该题该页的印刷拼写；这项例外只关联这一个标注。

**执行。** 各题 `cuad-v1/` 都是独立的 Harbor 任务目录。容器内有原始 PDF、按页阅读工具和本题公开问题，专家选段与参考解只进入参考解或独立判分流程。在已配置 Harbor 0.27.0 和 Docker 的环境中，可运行单题参考解，或用仓库脚本验证六题的参考解和空作答。完整原生流水保存在命令指定的 Docker 可见目录。

```sh
harbor run -p task/commerce/contract-review/identity-and-lifecycle/cuad-v1 -a oracle
python3 -B tools/cuad_original/check_harbor.py --harbor-root /path/to/docker-visible/clean-run --out /path/to/native-checks.json
```

[原始数据核对](../../../reports/commerce/contract-review/source-audit.json) · [离线评分对照](../../../reports/commerce/contract-review/offline-controls.json) · [Harbor 验收记录](../../../reports/commerce/contract-review/cuad-native-checks.json)

[6.2-sol-high 双轮模型实测](../../../reports/commerce/contract-review/model-evaluation.md)列出每场原始 CUAD 匹配分、页码核验分及实际交付。原始调用和验证器结果按任务保存于[双轮轨迹目录](../../../traj_and_artifacts/commerce/contract-review/)。
