# D05-F04 条款评分复核

初次完整盲测后，逐条对照了 20 项判断的评分依据和已发布 PDF，并请独立复核者在看不到模型成绩的条件下审阅。两题的私有引用规则作了修订。

- T02 的联合财税复核须同时引用 E/2/2.1 和 F/4/4.1。保全条件可用 C/1/1.1 证明当前保全，用 C/2/2.1 说明查看权限，或用 C/2/2.2 说明交接范围。只有配齐前述两条及一种适用保全依据，才满足该项引用要求。
- T04 的 C/2/2.1 解释初步接收与封账的一般流程。C/2/2.2 才记载本案法人、发票、凭证与业务状态。判定已封账红票复核队列现须一并引用 C/2/2.2 和 D/3/3.2。

两题的英文题面、六份公开合同、桌面业务与排版环境均逐字节相同。修订只涉及私有评分和参考依据。在同一份已提交文件上重放，可以单独测量引用修订的影响。随后每个修订任务另跑两个全新模型会话和五场参考解。最终报告使用这四场新作答，以及其他三题原有的六场完整作答。

| 任务 | 场次 | 原始冻结评分 | 原作答按修订规则重放 | 新会话正式复测 |
| --- | ---: | --- | --- | --- |
| T02 | 1 | [94.25 / 未通过](../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits-initial-scoring/trial-1/verifier/reward-details.json) | 98.25 / 通过 | 98.25 / 通过 |
| T02 | 2 | [94.25 / 未通过](../../../traj_and_artifacts/commerce/subscriptions-and-contracts/subscription-cancellation/c01-contract-exhibits-initial-scoring/trial-2/verifier/reward-details.json) | 98.25 / 通过 | 98.25 / 通过 |
| T04 | 1 | [88.67 / 未通过](../../../traj_and_artifacts/commerce/subscriptions-and-contracts/billing-profile-change/c01-contract-exhibits-initial-scoring/trial-1/verifier/reward-details.json) | 97.67 / 通过 | 97.67 / 未通过 |
| T04 | 2 | [97.67 / 通过](../../../traj_and_artifacts/commerce/subscriptions-and-contracts/billing-profile-change/c01-contract-exhibits-initial-scoring/trial-2/verifier/reward-details.json) | 97.67 / 通过 | 97.67 / 通过 |

首批完整面板为 4/10，均分 96.78。对同十份作答采用修订评分后为 7/10，均分 98.48。含四场新作答的最终面板为 6/10，均分 98.48。

初次完整面板与对应源码保存在 Git 提交 `d3643266`。服务端配额中断的尝试另行保留。[中断记录](contract-exhibits-interrupted-attempts.json) · [最终报告](CONTRACT_EXHIBITS_QC.md)
