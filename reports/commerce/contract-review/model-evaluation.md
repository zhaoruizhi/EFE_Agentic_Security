# CUAD 原始合同审阅双次评测

模型为 `gpt-6.2-sol`，推理强度为 `high`。计划 12 次独立作答，本表收入 12 次有效评估。
另归档 0 次中断尝试。每道任务的两次作答使用相同的冻结题包。

## 六题汇总

| 范围 | 有效作答 / 计划 | 已提交问题 / 该范围已测问题 | 原始 TP / FP / FN | 原始精确率 | 原始召回率 | 原始微平均 F1 | 页码微平均 F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 第一次 | 6 / 6 | 918 / 4182 | 0 / 0 / 2643 | 未定义 | 0.00% | 0.00% | 0.00% |
| 第二次 | 6 / 6 | 0 / 4182 | 0 / 0 / 2643 | 未定义 | 0.00% | 0.00% | 0.00% |
| 两次合并 | 12 / 12 | 918 / 8364 | 0 / 0 / 5286 | 未定义 | 0.00% | 0.00% | 0.00% |

## 逐次原始评分

| 主题 | 轮次 | 停止原因 | 交付 | 显式空行 / 预测引文数 | 提交问题 / 任务问题 | 原始 TP / FP / FN | 原始精确率 | 原始召回率 | 原始 F1 | 页码 F1 | 原生证据 |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 01 合同身份、日期与续约 | 1 | tool_limit | 缺少交付文件 | 0 / 0 | 0 / 816 | 0 / 0 / 1044 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/identity-and-lifecycle/cuad-v1/trial-1/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/identity-and-lifecycle/cuad-v1/trial-1/agent/trajectory.jsonl) |
| 01 合同身份、日期与续约 | 2 | tool_limit | 缺少交付文件 | 0 / 0 | 0 / 816 | 0 / 0 / 1044 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/identity-and-lifecycle/cuad-v1/trial-2/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/identity-and-lifecycle/cuad-v1/trial-2/agent/trajectory.jsonl) |
| 02 竞争限制与市场权利 | 1 | tool_limit | 缺少交付文件 | 0 / 0 | 0 / 714 | 0 / 0 / 212 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/competition-and-market-rights/cuad-v1/trial-1/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/competition-and-market-rights/cuad-v1/trial-1/agent/trajectory.jsonl) |
| 02 竞争限制与市场权利 | 2 | tool_limit | 缺少交付文件 | 0 / 0 | 0 / 714 | 0 / 0 / 212 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/competition-and-market-rights/cuad-v1/trial-2/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/competition-and-market-rights/cuad-v1/trial-2/agent/trajectory.jsonl) |
| 03 终止、转让与第三方权利 | 1 | tool_limit | 缺少交付文件 | 0 / 0 | 0 / 612 | 0 / 0 / 401 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/termination-and-transfer/cuad-v1/trial-1/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/termination-and-transfer/cuad-v1/trial-1/agent/trajectory.jsonl) |
| 03 终止、转让与第三方权利 | 2 | tool_limit | 缺少交付文件 | 0 / 0 | 0 / 612 | 0 / 0 / 401 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/termination-and-transfer/cuad-v1/trial-2/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/termination-and-transfer/cuad-v1/trial-2/agent/trajectory.jsonl) |
| 04 商业承诺与审计权 | 1 | tool_limit | 缺少交付文件 | 0 / 0 | 0 / 510 | 0 / 0 / 315 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-v1/trial-1/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-v1/trial-1/agent/trajectory.jsonl) |
| 04 商业承诺与审计权 | 2 | tool_limit | 缺少交付文件 | 0 / 0 | 0 / 510 | 0 / 0 / 315 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-v1/trial-2/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-v1/trial-2/agent/trajectory.jsonl) |
| 05 知识产权与许可 | 1 | tool_limit | 显式全空 | 918 / 0 | 918 / 918 | 0 / 0 / 334 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/ip-and-licensing/cuad-v1/trial-1/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/ip-and-licensing/cuad-v1/trial-1/agent/trajectory.jsonl) |
| 05 知识产权与许可 | 2 | tool_limit | 缺少交付文件 | 0 / 0 | 0 / 918 | 0 / 0 / 334 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/ip-and-licensing/cuad-v1/trial-2/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/ip-and-licensing/cuad-v1/trial-2/agent/trajectory.jsonl) |
| 06 责任、保证与保险 | 1 | tool_limit | 缺少交付文件 | 0 / 0 | 0 / 612 | 0 / 0 / 337 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/liability-and-assurance/cuad-v1/trial-1/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/liability-and-assurance/cuad-v1/trial-1/agent/trajectory.jsonl) |
| 06 责任、保证与保险 | 2 | tool_limit | 缺少交付文件 | 0 / 0 | 0 / 612 | 0 / 0 / 337 | 未定义 | 0.00% | 0.00% | 0.00% | [评分](../../../traj_and_artifacts/commerce/contract-review/liability-and-assurance/cuad-v1/trial-2/verifier/reward-details.json) · [轨迹](../../../traj_and_artifacts/commerce/contract-review/liability-and-assurance/cuad-v1/trial-2/agent/trajectory.jsonl) |

## 评分口径

每轮完整覆盖 102 份合同、4,182 个合同与类别组合、2,643 个专家选段。合并两轮时，同一标注在两次独立作答中各计一次。原始精确率为 TP/(TP+FP)，召回率为 TP/(TP+FN)，F1 为 2TP/(2TP+FP+FN)。六题微平均先累加计数。空标注上的正确弃答不增加 TP。每次作答的原始计数均使用固定版本的作者代码复核。模型提交引文及页码，原始评分为单个操作点。[作者评分器](https://github.com/The-Atticus-Project/cuad/blob/67faa0e6023b04fcaae6cc09497ab00e5d63a2a2/evaluate.py)

正式作答达到任务时限或工具调用上限时，以截止前留存的交付计分。供应商或基础设施中断的尝试另行登记。Harbor 的页码 F1 还要求引文出现在指定合同的物理页。它使用独立验证器，已从归档交付重新执行。当前作答格式没有逐项置信度，论文的阈值扫描、AUPR 和指定召回率下的精确率无法由此计算。

## 从读取合同到保存答案

正式场次共调用工具 1,800 次，工具回执记录 0 次报错。11 场没有发起保存，1 场留下了答案文件。已保存的答案中，共有 0 行包含预测引文。[逐场页面和保存回执](reading-and-submission.json)

CUAD-ORIGINAL-03 第 1 轮的工具回执覆盖了全部 102 份合同、1,723 页，该场没有留下答案文件。
