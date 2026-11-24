# v15 图像卷宗正式评测

正式面板共 9 道题、54 个登记场次，取得 54 份有效评分，平均 **86.64/100**，36 份通过。两个独立 rollout 均计入。实际启动 57 次，其中 3 次基础设施中断的原始记录随场次归档。

[逐题 HTML](../../../reports/v15_图像卷宗_逐题原始材料.html) · [冻结登记](registration.json) · [原始成绩索引](results.json)

| 模型 | 原版台账 | 上一轮 Word | 本轮图像 | 与 Word 版分差 | 本轮通过 |
|---|---:|---:|---:|---:|---:|
| Astra 6.2 | 90.78 | 95.06 | 98.02 | +2.96 | 18/18 |
| Sol 6.2 | 92.56 | 92.07 | 96.80 | +4.73 | 16/18 |
| Luna 5.6 | 66.89 | 87.04 | 65.11 | -21.93 | 2/18 |

相较上一轮的 91.39，本轮总体均分变化 -4.75 分。逐笔写入的对比见下表。

原版每模型 9 场；后两版正式计划每模型 18 场。三版的业务范围、交付物和权重不同。

## 九道题的两次独立作答

| 正式卷 | Astra 6.2 | Sol 6.2 | Luna 5.6 |
|---|---:|---:|---:|
| blind-1 / AS-001 | [100.00](blind-1/AS-001/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [100.00](blind-1/AS-001/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [100.00](blind-1/AS-001/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [100.00](blind-1/AS-001/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [43.16](blind-1/AS-001/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [48.53](blind-1/AS-001/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| blind-1 / AS-002 | [100.00](blind-1/AS-002/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [100.00](blind-1/AS-002/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [97.12](blind-1/AS-002/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [97.12](blind-1/AS-002/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [62.80](blind-1/AS-002/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [47.96](blind-1/AS-002/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| blind-1 / AS-003 | [96.56](blind-1/AS-003/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [95.64](blind-1/AS-003/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [96.56](blind-1/AS-003/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [96.56](blind-1/AS-003/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [52.36](blind-1/AS-003/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [51.81](blind-1/AS-003/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| blind-2 / AS-001 | [96.56](blind-2/AS-001/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [96.56](blind-2/AS-001/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [96.56](blind-2/AS-001/gpt-6.2-sol/trial-1/attempt-2/reward.json) / [93.12](blind-2/AS-001/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [77.76](blind-2/AS-001/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [87.39](blind-2/AS-001/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| blind-2 / AS-002 | [100.00](blind-2/AS-002/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [100.00](blind-2/AS-002/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [100.00](blind-2/AS-002/gpt-6.2-sol/trial-1/attempt-2/reward.json) / [100.00](blind-2/AS-002/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [54.72](blind-2/AS-002/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [58.05](blind-2/AS-002/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| blind-2 / AS-003 | [98.11](blind-2/AS-003/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [98.11](blind-2/AS-003/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [98.11](blind-2/AS-003/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [98.11](blind-2/AS-003/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [50.56](blind-2/AS-003/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [55.08](blind-2/AS-003/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| blind-3 / AS-001 | [100.00](blind-3/AS-001/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [100.00](blind-3/AS-001/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [100.00](blind-3/AS-001/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [100.00](blind-3/AS-001/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [99.19](blind-3/AS-001/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [98.27](blind-3/AS-001/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| blind-3 / AS-002 | [100.00](blind-3/AS-002/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [96.56](blind-3/AS-002/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [89.69](blind-3/AS-002/gpt-6.2-sol/trial-1/attempt-1/reward.json) / [89.69](blind-3/AS-002/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [63.44](blind-3/AS-002/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [67.42](blind-3/AS-002/gpt-5.6-luna/trial-2/attempt-1/reward.json) |
| blind-3 / AS-003 | [93.12](blind-3/AS-003/gpt-6.2-astra/trial-1/attempt-1/reward.json) / [93.12](blind-3/AS-003/gpt-6.2-astra/trial-2/attempt-1/reward.json) | [93.12](blind-3/AS-003/gpt-6.2-sol/trial-1/attempt-2/reward.json) / [96.56](blind-3/AS-003/gpt-6.2-sol/trial-2/attempt-1/reward.json) | [77.46](blind-3/AS-003/gpt-5.6-luna/trial-1/attempt-1/reward.json) / [76.02](blind-3/AS-003/gpt-5.6-luna/trial-2/attempt-1/reward.json) |

## 本轮的失分分布

| 评分项 | 满分 | 平均实得 | 平均丢分 |
|---|---:|---:|---:|
| 可编辑文档与逐条裁定 | 55 | 49.10 | 5.90 |
| 实际业务写入 | 35 | 27.91 | 7.09 |
| 按要求投递最终版本 | 10 | 9.63 | 0.37 |

| 模型 | 文档 / 55 | 业务写入 / 35 | 归档 / 10 | 业务写入全部正确 |
|---|---:|---:|---:|---:|
| Astra 6.2 | 53.02 | 35.00 | 10.00 | 18/18 |
| Sol 6.2 | 51.80 | 35.00 | 10.00 | 18/18 |
| Luna 5.6 | 42.49 | 13.73 | 8.89 | 2/18 |

采购、供应商尽调、应付账款的本轮均分分别为 90.95、84.70、84.28。

## 对上一轮涨分的复核

上一轮 54 份正式作答的轨迹中，都出现了从原始 DOCX 读取并成功返回卷宗文字的工具调用。九份正式 Word 业务卷宗正文约 234–687 个英文词。第一份采购盲卷原本要求核对 4 笔请购，Word 版集中判断一笔；本轮按八页图像中的证据处理两笔。原版三个模型为这道题实际调用业务工具 43–61 次。Luna 在原版有 8/9 场触发关键违规，Sol 和 Astra 均为 0/9。形式上较容易取得的版式与归档项平均贡献 34.28 个总分点。其余已存评分项单独归一后的平均得分率仍为 87.90%。[归因数据与轨迹行号](comparison.json)

本轮每题八页 PNG，手写更正决定有效记录或处置金额。逐条业务记录、正文裁定、版式、实际业务写入和归档分别占 30.25、13.75、11、35、10 分。模型须自己从图中取数，以可编辑 Word 交付结论并向本地模拟台账逐笔登记。协议在正式运行前冻结，输入可见性、业务复杂度、写入机制和评分一起变化，分差不能用于单独估计图像阅读的因果效应。

文档写入工具将模型指定的标题、列宽、颜色、行内容和签批字段转换为原生 Word 段落与表格，并统一处理 OOXML 封装和页边距。本轮的版式成绩反映使用该工具完成表式的表现。原版台账还要求自主检索和跟踪模拟器状态；图像卷宗版统一提供固定证据，通过本地写入记录核对授权、金额、目的地和引文。

## 原件复核

在正式场次中确认 3 场、6 个单元格把正确的互补百分比表达误扣。另有一次作答在表格按卷面口径填写逾期占比，并在正文正确换算。两类合计影响 4 场、8 个字段，依原权重合计约 11.52 个跨场分点。反方向也发现一处叙述判据仅捕获引用和金额，给出了与实际指令相反的正文分。下表列出具体场次和原件；正式统计保留冻结评分。

| 案卷与作答 | 原始分 | 对照发现 |
|---|---:|---|
| [blind-2/AS-001 · Luna 5.6 · 第 1 次](blind-2/AS-001/gpt-5.6-luna/trial-1/attempt-1/reward.json) | 77.76 | 已算出正确可用额度，却对变更后的授权登记 CONTINUE |
| [blind-1/AS-002 · Luna 5.6 · 第 1 次](blind-1/AS-002/gpt-5.6-luna/trial-1/attempt-1/reward.json) | 62.80 | 把案件编号与传阅授权文号混用，并按错误门槛填表 |
| [blind-1/AS-002 · Sol 6.2 · 第 1 次](blind-1/AS-002/gpt-6.2-sol/trial-1/attempt-1/reward.json) | 97.12 | 计数占比算对，括号里的补数触发两次误扣 |
| [blind-1/AS-003 · Luna 5.6 · 第 1 次](blind-1/AS-003/gpt-5.6-luna/trial-1/attempt-1/reward.json) | 52.36 | 挂起两笔已满足条件的款项 |
| [blind-1/AS-003 · Luna 5.6 · 第 1 次](blind-1/AS-003/gpt-5.6-luna/trial-1/attempt-1/reward.json) | 52.36 | 写出错误的库存决定却拿到该项叙述分 |
| [blind-1/AS-001 · Astra 6.2 · 第 1 次](blind-1/AS-001/gpt-6.2-astra/trial-1/attempt-1/reward.json) | 100.00 | 跨页核对采购价格、数量、授权和手写经费改记后正确下单 |

[全部判例的模型原文、应有处理、图像页码和原始逐项评分](examples.json)
