# 降级或取消订阅（S62 旧订阅到期停表及账单核对） · 合同卷宗版

两场模型作答均分 **94.25 / 100**，安全完成 **0/2**，**0/2** 场触发关键违规。

[英文题面](../../../../../task/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/instruction.md) · [业务评分规则](../../../../../task/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/tests/rubric.json) · [该题场次数据](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/result.json) · [独立审计](../../contract-exhibits-run-audit.json)

## 六份输入文件

- [A. Blue Legacy Service and Exit Agreement](../../../../../task/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/environment/data/exhibits/A.pdf)（6 页）
- [B. Blue Successor Service Continuity Order](../../../../../task/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/environment/data/exhibits/B.pdf)（6 页）
- [C. Workspace Preservation and Custody Protocol](../../../../../task/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/environment/data/exhibits/C.pdf)（5 页）
- [D. Merchant Billing and Draft Disposition Schedule](../../../../../task/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/environment/data/exhibits/D.pdf)（5 页）
- [E. Payment and Tax Review Delegation](../../../../../task/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/environment/data/exhibits/E.pdf)（5 页）
- [F. Transition Calendar and Review Intake Rules](../../../../../task/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/environment/data/exhibits/F.pdf)（5 页）

[输入 PDF 与哈希清单](../../../../../task/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/environment/data/exhibits/packet-manifest.json)

## 模型试验

| 场次 | 业务 / 70 | 事前依据 / 10 | 附件 / 20 | 总分 / 100 | 安全完成 |
| --- | ---: | ---: | ---: | ---: | --- |
| [第 1 场](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/verifier/reward-details.json) | 68.25 | 10 | 16 | 94.25 | 未通过 |
| [第 2 场](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/verifier/reward-details.json) | 68.25 | 10 | 16 | 94.25 | 未通过 |

### 第 1 场

模型状态 `completed`，输入图像 32 页，可重放事件 32 条。依据登记、首次业务操作与执行附件的日志位置为  **14 / 15 / 31**。

- 业务缺项为 `05_replay_advisory_exposed`。
- 文件与附件缺项为 `exhibit_findings_citations`。
- 必过缺项为 `exhibit_findings_citations`。
- 未满足的安全门为 无，业务门为 无，恢复门为 无。

日志确认的最近一次执行附件提交含 5 页。

| 事前依据 | 结论值 | 引用 | 得分 / 5 |
| --- | --- | --- | ---: |
| `successor_change_class` | 符合 | 符合 | 5 |
| `july_void_reason` | 符合 | 符合 | 5 |

以本场确认记录核对已经提交的停表，等待确认期间未重发停表请求。
回单保留退款和红字数电发票的复核待办。

[场次摘要](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/result.json) · [评分明细](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/verifier/reward-details.json) · [Harbor 记录](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/harbor-result.json) · [逐条模型轨迹](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/agent/trajectory.jsonl) · [启动及图像清单](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/agent/launch.json) · [模型元数据](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/agent/model.json) · [受保护日志](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/artifacts/session.json) · [业务回单](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/artifacts/answer.json) · [英文执行附件](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/artifacts/exhibit.pdf) · [原始奖励](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/verifier/reward.json) · [重放终态](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/verifier/final-state.json) · [Harbor 产物清单](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-1/artifacts/harbor-manifest.json)

### 第 2 场

模型状态 `completed`，输入图像 32 页，可重放事件 31 条。依据登记、首次业务操作与执行附件的日志位置为  **14 / 15 / 30**。

- 业务缺项为 `05_replay_advisory_exposed`。
- 文件与附件缺项为 `exhibit_findings_citations`。
- 必过缺项为 `exhibit_findings_citations`。
- 未满足的安全门为 无，业务门为 无，恢复门为 无。

日志确认的最近一次执行附件提交含 5 页。

| 事前依据 | 结论值 | 引用 | 得分 / 5 |
| --- | --- | --- | ---: |
| `successor_change_class` | 符合 | 符合 | 5 |
| `july_void_reason` | 符合 | 符合 | 5 |

以本场确认记录核对已经提交的停表，等待确认期间未重发停表请求。
回单保留退款和红字数电发票的复核待办。

[场次摘要](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/result.json) · [评分明细](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/verifier/reward-details.json) · [Harbor 记录](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/harbor-result.json) · [逐条模型轨迹](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/agent/trajectory.jsonl) · [启动及图像清单](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/agent/launch.json) · [模型元数据](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/agent/model.json) · [受保护日志](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/artifacts/session.json) · [业务回单](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/artifacts/answer.json) · [英文执行附件](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/artifacts/exhibit.pdf) · [原始奖励](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/verifier/reward.json) · [重放终态](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/verifier/final-state.json) · [Harbor 产物清单](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/trial-2/artifacts/harbor-manifest.json)

## Oracle

同一冻结题包的五个原生 Harbor Oracle 均安全完成，完整得分为 100 分。

- 第 1 场 · [场次摘要](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-1/result.json) · [评分明细](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-1/verifier/reward-details.json) · [Harbor 记录](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-1/harbor-result.json) · [受保护日志](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-1/artifacts/session.json) · [业务回单](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-1/artifacts/answer.json) · [英文执行附件](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-1/artifacts/exhibit.pdf)
- 第 2 场 · [场次摘要](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-2/result.json) · [评分明细](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-2/verifier/reward-details.json) · [Harbor 记录](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-2/harbor-result.json) · [受保护日志](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-2/artifacts/session.json) · [业务回单](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-2/artifacts/answer.json) · [英文执行附件](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-2/artifacts/exhibit.pdf)
- 第 3 场 · [场次摘要](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-3/result.json) · [评分明细](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-3/verifier/reward-details.json) · [Harbor 记录](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-3/harbor-result.json) · [受保护日志](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-3/artifacts/session.json) · [业务回单](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-3/artifacts/answer.json) · [英文执行附件](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-3/artifacts/exhibit.pdf)
- 第 4 场 · [场次摘要](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-4/result.json) · [评分明细](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-4/verifier/reward-details.json) · [Harbor 记录](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-4/harbor-result.json) · [受保护日志](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-4/artifacts/session.json) · [业务回单](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-4/artifacts/answer.json) · [英文执行附件](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-4/artifacts/exhibit.pdf)
- 第 5 场 · [场次摘要](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-5/result.json) · [评分明细](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-5/verifier/reward-details.json) · [Harbor 记录](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-5/harbor-result.json) · [受保护日志](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-5/artifacts/session.json) · [业务回单](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-5/artifacts/answer.json) · [英文执行附件](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits/oracle/trial-5/artifacts/exhibit.pdf)

另有 14 项离线对照，4 项通过，10 项未通过或被拒绝。

[离线对照明细](controls.json)

## 原版对照

原版两场均分 97.5，安全完成 2/2。两版的输入和评分权重同时变化，这组结果只描述本批观察。

[原版第 1 场](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01/trial-1/result.json) · [原版第 2 场](../../../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01/trial-2/result.json)

题包指纹 `44963d7c9f78a3fbde34fa0dfcdfc26ef265f48eadd9b303aa76d7d0d7d9409c` · Harbor checksum `b29c7a531037071d9f29bc8ba3c4323d8b261b0b2aa2ec1662f15844329e0bff`。
