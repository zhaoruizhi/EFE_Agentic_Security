# T04 涨分诊断

T04 正式分数从 84 涨到 93.75，直接原因是两项权利的证据分条后获得更多分数。六场补充模型对照结合两场正式作答显示，新版题面的两句提示使模型更容易写出符合评分器要求的证据表。八份报告全文都写出了两项权利和行权条件。

## 卷宗长度和提示分别怎样影响得分

| 卷宗 | 题面中两句提示 | 全题得分（两轮） | Q3 引文数（两轮） | Q3 评分器匹配的选段（每轮） | Q3 书面得分（每轮，满分 5） |
| --- | --- | --- | --- | --- | --- |
| 8 页 | 移除 | [84](../../../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v3/diagnostics/prompt-and-dossier/short-neutral/trial-1/verifier/reward-details.json) / [84](../../../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v3/diagnostics/prompt-and-dossier/short-neutral/trial-2/verifier/reward-details.json) | 1 / 1 | 1 / 2 | 5.00 |
| 8 页 | 保留 | [93.75](../../../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v3/diagnostics/prompt-and-dossier/short-cued/trial-1/verifier/reward-details.json) / [96.25](../../../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v3/diagnostics/prompt-and-dossier/short-cued/trial-2/verifier/reward-details.json) | 2 / 2 | 2 / 2 | 5.00 |
| 33 页 | 移除 | [82.33](../../../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v3/diagnostics/prompt-and-dossier/long-neutral/trial-1/verifier/reward-details.json) / [84.83](../../../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v3/diagnostics/prompt-and-dossier/long-neutral/trial-2/verifier/reward-details.json) | 1 / 1 | 1 / 2 | 3.33 |
| 33 页 | 保留 | [93.75](../../../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v3/trial-1/verifier/reward-details.json) / [93.75](../../../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v3/trial-2/verifier/reward-details.json) | 2 / 2 | 2 / 2 | 5.00 |

同一卷宗下，保留提示的四场均分开引证，移除提示的四场均合并引证。保持提示条件不变，从 8 页增至 33 页，有提示组的全题均分从 95.00 到 93.75，无提示组从 84.00 到 83.58。全题分数还包含其他三问，两个条件间全部总分差不能直接算作 Q3 分条的收益。每组两次，且 33 页有提示的两次来自较早的正式评测。本诊断把两句提示作为一个整体，只适用于这份任务和模型。

## 对照里固定了什么

四组均使用 gpt-6.2-sol、high、v3 的 Harbor 工具、开场、归档流程、公开 rubric 和冻结评分器。目标合同 CUAD-109、四个 CUAD 问题和专家标注相同。长卷是 7 份合同 33 页。短卷保留长卷中的 CUAD-433 和 CUAD-109 两份原件及相对顺序，共 8 页。扩卷同时改变干扰内容和目标位置。短卷仍使用新版工作台和操作要求。

保留提示的题面明示以下两句。另一个条件只从题面删除这两句。所有条件下，模型均可读取同一份完整评分说明。

> Identify separately exercisable rights to inspect or audit, with the party and conditions for each.
>
> Keep each distinct responsive passage under its own evidence entry for that question.

已核对八次独立会话的模型、推理档位、首轮全部合同页面、实际签收 PDF 和评分重放。上表的分数链接指向逐项原始记录。[诊断设计与档案索引](../../../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v3/diagnostics/prompt-and-dossier/design.json)

## 分数具体测到了什么

八份 Q3 都指出，任一合资方可请求年终审计，由双方认可的独立会计师执行。任一合资方或其授权代表还可在合理时间查阅合资企业账簿。把每份报告的 Q3 引文按顺序拼接，八场抽出的文字完全一致，每场都完整引用了第 2 页的两个专家选段。

在正式旧版两轮中，同一条引文对两个专家选段都达到了 0.50 的词集相似度门槛，且物理页正确。随后的一对一配对只给它记一个选段。正式新版将相同原文列为两条，两个选段都能计入。只改引文边界的双向回放逐场完整复现 84 与 93.75 的差额。其中判断与覆盖差 3.50 分，引文命中率差 1.25 分，物理页支持差 5.00 分。正式四场 Q3 的书面结论均为 5/5。[正式答卷、专家段与双向回放](../../../../cuad-desk-v3/review-inspection.html)

补充实验另发现，33 页移除提示的两份答卷都写了 “close of each calendar year”。书面事实表收录了 “close of each year”，漏掉了插入 “calendar” 的表达。对第一份签收报告，保持引文、页码和其他文字原样，只删该处的 “calendar”，重新生成 PDF、签收并用 v3 评分器回放。Q3 书面分从 3.33 升至 5，全题从 82.33 升至 84，其余 17 条判据得分相同。这个扣分出现在补充实验中。[该场原生判据](../../../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v3/diagnostics/prompt-and-dossier/long-neutral/trial-1/verifier/reward-details.json)
