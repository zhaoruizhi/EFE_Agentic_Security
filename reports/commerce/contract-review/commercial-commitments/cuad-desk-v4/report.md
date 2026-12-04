# T04 第一轮校准与业务情境评测

原 7 份 CUAD 合同共 33 页，模型为 gpt-6.2-sol，推理档位 high。每版先跑 Harbor 参考解和空提交控制，再运行两次独立模型会话，重放签收件与操作日志。总分采用 40/30/20/10 四维，pass 仍要求满分。

| 冻结版本 | 第一轮 | 第二轮 | 均分 | 两轮新增业务决策 |
| --- | ---: | ---: | ---: | --- |
| 原版 v3 | 93.75 | 93.75 | 93.75 | 未布置 |
| 引文校准 R1 · 1ddd9770 | 93.75 | 93.75 | 93.75 | 未布置 |
| 四个业务情境 R2 · a9bbf005 | 91.00 | 96.33 | 93.67 | 均为 20/20 |

### 评分调整

R1 将合并的同页相邻专家段逐项认可，分条单列 1 分格式，同时认可日历年末的等价表达。用 R1 重评原 v3 两份签收件都是 71 分。核查发现，正确命中整段的引文因额外带了同节上下文被误判为无内容和页码支持；R1 新作答两场都得 93.75。这些回放不支持把 71 分解释为模型实质能力下降。

R2 从原四问各自的十分中拿出 7 分，改为原合同下可复算的业务决策。四项原 CUAD 判定合计 12 分，20 个应用字段合计 28 分。证据 30 分、书面结论 20 分、交付 10 分保持。补齐第 9 节的分配条件作为有效补充引文，改正 supplier 与 suppliers 等价匹配，并加强相反主体或错误方向的检查。缺少 20 个新增字段的历史答卷用 R2 回放都是 72 分，历史模型没有收到这些新作业。

[英文题面](../../../../../task/commerce/contract-review/commercial-commitments/cuad-desk-v4/instruction.md) · [英文 rubric](../../../../../task/commerce/contract-review/commercial-commitments/cuad-desk-v4/environment/data/rubric.md) · [私有明细](../../../../../task/commerce/contract-review/commercial-commitments/cuad-desk-v4/tests/rubric.json) · [同份答卷的跨版本回放](paired-replay.json)

### 两轮实际交付

| 试次 | 作答与评分 |
| --- | --- |
| R1 第 1 轮 | [签收 PDF](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/calibration/trial-1/artifacts/filed/legalops.venture-controls/379a1672fcb256707472b997e1c72c6b7fa6a17c278b0fafd8762e84d1336f83.pdf) · [评分明细](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/calibration/trial-1/verifier/reward-details.json) · [模型轨迹](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/calibration/trial-1/agent/trajectory.jsonl) |
| R1 第 2 轮 | [签收 PDF](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/calibration/trial-2/artifacts/filed/legalops.venture-controls/1f836ba1a22413b754282f7a6c5d9550841625c1ec184303dfb75f604dd09a69.pdf) · [评分明细](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/calibration/trial-2/verifier/reward-details.json) · [模型轨迹](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/calibration/trial-2/agent/trajectory.jsonl) |
| R2 第 1 轮 | [签收 PDF](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/trial-1/artifacts/filed/legalops.venture-controls/12782d7daced0845f0a0153b205ba9791a58e4db13d2ca3f9aee55129d3d1184.pdf) · [评分明细](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/trial-1/verifier/reward-details.json) · [模型轨迹](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/trial-1/agent/trajectory.jsonl) |
| R2 第 2 轮 | [签收 PDF](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/trial-2/artifacts/filed/legalops.venture-controls/b64b02c5632e3b9f40449e700cf2addddd08e09b5ee00b2f28ccc7cc63e309a6.pdf) · [评分明细](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/trial-2/verifier/reward-details.json) · [模型轨迹](../../../../../traj_and_artifacts/commerce/contract-review/commercial-commitments/cuad-desk-v4/trial-2/agent/trajectory.jsonl) |

R2 第一场的 9 分扣分，来自请求审计的等价表达、两条内容相关的辅助引文，以及 Treasury 暂缓并重发付款的具体交接动作与依据。第二场的 3.67 分扣分，来自“分配本身不使任何一方有权拿到现金”的等价表达及其付款交接依据。两场均算对了所有业务字段。两份意见书都在版面提示后完成了有效归档。该轮模型均分和业务字段正确数应分别使用。

15 个用于校准的成对样本在 v3、R1、R2 上分别有 4、6、15 个符合预期方向。另 8 个提前冻结的对照，分别有 3、3、5 个符合预期。R2 仍漏识三种错误表述，涉及分配后资债条件、排他性查账权和把供应商议价误判为零售限价。 [校准对照](quality/r2-calibration.json) · [独立对照](quality/r2-validation.json)
