# v15 跨页核对与业务过账实测

登记 54 场，已保存 52 份评分。已评分作答等权均分 56.90。本页保留每场首次评分。停止时尚无评分的场次不计入均分。

[逐题 HTML](../../../reports/v15_跨页核对与业务过账_逐题原始材料.html) · [冻结登记](registration.json) · [逐场成绩](stopped_results.json) · [满分作答和评分修复对照](diagnosis.json)

| 模型 | 上轮八页 | 本轮综合 | 变化 | 通过 | 过程 / 100 | 验收 / 50 | 内容 / 30 | 写入 / 40 | 版式 / 27 | 投递 / 3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Astra 6.2 | 98.02 | 77.76 | -20.26 | 10/18 | 86.12 | 34.70 | 26.62 | 31.03 | 25.63 | 2.83 |
| Sol 6.2 | 96.80 | 82.52 | -14.28 | 10/17 | 89.16 | 37.94 | 28.96 | 32.75 | 24.45 | 3.00 |
| Luna 5.6 | 65.11 | 9.21 | -55.90 | 0/17 | 18.42 | 0.00 | 8.12 | 3.06 | 4.41 | 2.82 |

## 九道正式题

| 任务 | Astra 6.2 | Sol 6.2 | Luna 5.6 |
|---|---:|---:|---:|
| 双订单资金分配与结转 | [99.71](blind-1/AS-001/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [99.50](blind-1/AS-001/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [98.79](blind-1/AS-001/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [98.88](blind-1/AS-001/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [7.00](blind-1/AS-001/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [8.28](blind-1/AS-001/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| 凭证申诉与证据入卷 | [98.69](blind-1/AS-002/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [91.22](blind-1/AS-002/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [91.79](blind-1/AS-002/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [88.68](blind-1/AS-002/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [11.56](blind-1/AS-002/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [6.47](blind-1/AS-002/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| 结算认证与例外处理 | [46.80](blind-1/AS-003/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [26.08](blind-1/AS-003/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [99.47](blind-1/AS-003/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [98.05](blind-1/AS-003/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [7.87](blind-1/AS-003/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [5.84](blind-1/AS-003/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| 调度授权继承与停单 | [64.72](blind-2/AS-001/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [46.16](blind-2/AS-001/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [64.80](blind-2/AS-001/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [64.94](blind-2/AS-001/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [10.70](blind-2/AS-001/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [10.50](blind-2/AS-001/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| 付款申报更正裁定 | [98.47](blind-2/AS-002/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [98.68](blind-2/AS-002/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [71.78](blind-2/AS-002/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [98.70](blind-2/AS-002/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [8.90](blind-2/AS-002/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [6.26](blind-2/AS-002/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| 受益人核定与分配 | [58.48](blind-2/AS-003/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [53.46](blind-2/AS-003/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [58.58](blind-2/AS-003/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [46.49](blind-2/AS-003/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [8.93](blind-2/AS-003/gpt-5.6-luna/trial-1/attempt-2/reward.json) / [9.91](blind-2/AS-003/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| 期权通知与现场计量 | [65.06](blind-3/AS-001/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [65.15](blind-3/AS-001/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [65.41](blind-3/AS-001/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [65.22](blind-3/AS-001/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [10.60](blind-3/AS-001/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [9.01](blind-3/AS-001/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| 放行决定与披露范围 | [98.05](blind-3/AS-002/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [98.34](blind-3/AS-002/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [98.22](blind-3/AS-002/gpt-6.2-sol/trial-1/attempt-2/reward.json) / [99.56](blind-3/AS-002/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [10.77](blind-3/AS-002/gpt-5.6-luna/trial-1/attempt-1/reward.json) |
| 历史付款指令纠正 | [98.58](blind-3/AS-003/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [92.47](blind-3/AS-003/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [93.48](blind-3/AS-003/gpt-6.2-sol/trial-1/attempt-1/reward.json) | [10.98](blind-3/AS-003/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [12.94](blind-3/AS-003/gpt-5.6-luna/trial-2/attempt-1/reward.json) |

## 满分作答、评分与正式表现

上轮 Astra 有 9 份满分，Sol 有 6 份。15 份都只调用了一次 save_document，表中有 4 至 5 条明细。工具统一生成 Word 字体、页边距、固定网格、表头、内边距和层级。模型填写了金额和文字，也指定了一部分颜色、列宽和位置。两模型全部 36 场都拿满业务写入 35 分和投递 10 分。上轮登记核对独立条目，本轮还核对实际前置回执、状态和最后归档时的账本。

用上轮原始文字作对照，8 个正确的互补比例或带方向的逾期占比现均通过；同时写错比例、把金额占比当作笔数占比等反例均被拒绝。库存裁定按同一笔材料的实际决定、金额和签批证据核对。上轮写了 HOLD 却因金额与凭证齐全得分的原文，现在该项为零。开发中还发现三份 Sol 作答的共享账面余额正确，但每笔划拨的上游授权核验均失败，旧规则仍各给了 82/100。新版分别核对实际资金流和有效清偿。第四轮开发时，Sol 采购卷里 8 行正确的清算数据因两层表头被整表漏读，原判 0/34。正式评分器识别跨行、跨列合并的等价表头。各轮历史原判均可查阅。

Astra 6.2 的平均过账分为 31.03/40，版式分为 25.63/27；Sol 6.2 的平均过账分为 32.75/40，版式分为 24.45/27；Luna 5.6 的平均过账分为 3.06/40，版式分为 4.41/27。双方账簿的全部期末余额完全正确的场次分别为 Astra 6.2 17/18，Sol 6.2 16/17，Luna 5.6 0/17。

## 开发校准

初校准使用独立开发卷。第三轮的首次冲回规则存在歧义；正式版明确写出前置操作和记录，并修订暂停签批的生效条件。各开发批次采用当期冻结口径，不能作为正式成绩。

- dev-v1，Astra 6.2 99.21，Sol 6.2 91.31。
- dev-v2，Astra 6.2 96.11，Sol 6.2 91.77。
- dev-v3，Astra 6.2 77.78，Sol 6.2 76.13。
- dev-v4，Astra 6.2 72.14，Sol 6.2 92.29。
