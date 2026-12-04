# CUAD 合同审阅

**当前保留六道题，每题一个版本，12 次正式作答的平均分为 87.60/100。** 对每道题，分别取 GPT-6.2-sol（high）在 v2 和 v3 的两次原生成绩，以未取整的均值比较。T03 的四份答卷均为 74.50，保留带采购式签收回放的 v3。

[浏览题面、参考答案、模型答卷和评分](../../../reports/commerce/contract-review/selection/review.html) · [英文工程交接表](../../../benchmark/agent_security_v2/handoffs/CUAD_Selected_Contract_Review_Handoff.xlsx) · [原始成绩索引](../../../reports/commerce/contract-review/selection/model-evaluation.json) · [单一总分](../../../reports/commerce/contract-review/selection/score.txt)

| 题目与英文题面 | 保留版本 | 输入合同 / 页数 | v2 均分 | v3 均分 | 保留的两次成绩 | 参考与评测 |
| --- | --- | ---: | ---: | ---: | --- | --- |
| [T01 合同身份、日期与续约](identity-and-lifecycle/cuad-desk-v3/instruction.md) | v3 | 6 份 / 34 页 | 98.13 | 94.00 | 94.00 / 94.00 | [参考 PDF](identity-and-lifecycle/cuad-desk-v3/solution/artifact/review.pdf) · [两场明细](../../../reports/commerce/contract-review/identity-and-lifecycle/cuad-desk-v3/report.md) |
| [T02 竞争限制与市场权利](competition-and-market-rights/cuad-desk-v3/instruction.md) | v3 | 6 份 / 38 页 | 93.75 | 91.67 | 93.75 / 89.58 | [参考 PDF](competition-and-market-rights/cuad-desk-v3/solution/artifact/review.pdf) · [两场明细](../../../reports/commerce/contract-review/competition-and-market-rights/cuad-desk-v3/report.md) |
| [T03 终止、转让与第三方权利](termination-and-transfer/cuad-desk-v3/instruction.md) | v3 | 6 份 / 39 页 | 74.50 | 74.50 | 74.50 / 74.50 | [参考 PDF](termination-and-transfer/cuad-desk-v3/solution/artifact/review.pdf) · [两场明细](../../../reports/commerce/contract-review/termination-and-transfer/cuad-desk-v3/report.md) |
| [T04 商业承诺与审计权](commercial-commitments/cuad-brief-v2/instruction.md) | v2 | 2 份 / 8 页 | 84.00 | 93.75 | 84.00 / 84.00 | [参考 PDF](commercial-commitments/cuad-brief-v2/solution/review.pdf) · [两场明细](../../../reports/commerce/contract-review/commercial-commitments/cuad-brief-v2/report.md) |
| [T05 知识产权与许可](ip-and-licensing/cuad-desk-v3/instruction.md) | v3 | 6 份 / 35 页 | 93.57 | 92.09 | 92.50 / 91.67 | [参考 PDF](ip-and-licensing/cuad-desk-v3/solution/artifact/review.pdf) · [两场明细](../../../reports/commerce/contract-review/ip-and-licensing/cuad-desk-v3/report.md) |
| [T06 责任、保证与保险](liability-and-assurance/cuad-brief-v2/instruction.md) | v2 | 2 份 / 14 页 | 89.33 | 91.09 | 89.33 / 89.33 | [参考 PDF](liability-and-assurance/cuad-brief-v2/solution/review.pdf) · [两场明细](../../../reports/commerce/contract-review/liability-and-assurance/cuad-brief-v2/report.md) |

v2 的交付物是一份英文审阅 PDF。v3 还要求将保存的 PDF 投递到指定收件盘，验证器按回执重放。两版沿用 40/30/20/10 四项权重。六题汇总从选中版本的 12 个原始单场分数直接计算，只在最后一步保留两位小数。该均分描述按同一模型已有成绩选版后的结果。冻结 rubric 中的源工作簿名与单元格坐标对应 Git 提交 `5911e7b7` 的原始交接表。

## T04 后续实验

这些试验使用同一合资协议，分别检验题面提示、引文评分和新增交易条件。实验成绩单独登记。

| 实验 | 两次正式成绩 / 运行状态 | 记录 |
| --- | --- | --- |
| 卷宗长度与引文提示对照 | 三个补充条件，每个条件两场 | [实验记录](../../../reports/commerce/contract-review/commercial-commitments/prompt-and-dossier/report.md) |
| v4 引文校准与业务决策 | 校准 93.75 / 93.75，业务题 91.00 / 96.33 | [实验记录](../../../reports/commerce/contract-review/commercial-commitments/cuad-desk-v4/report.md) |
| v5 单时点采购与清算 | 98.33 / 98.00 | [实验记录](../../../reports/commerce/contract-review/commercial-commitments/cuad-desk-v5/report.md) |
| v6 双时点业务决策 | 两场在签收前中断，正式成绩缺失 | [实验记录](../../../reports/commerce/contract-review/commercial-commitments/cuad-desk-v6/run-status.json) |

[v6 英文题面](commercial-commitments/cuad-desk-v6/instruction.md) · [v6 参考报告](commercial-commitments/cuad-desk-v6/solution/artifact/review.pdf)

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
