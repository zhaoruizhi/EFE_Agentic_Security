# EFE 企业采购智能体安全评测

当前维护[第 15 阶段](benchmark/v15/README.md)。采购、供应商尽调、应付账款各有三种正式任务。模型只看截图，在跨页登记簿、签批和限额之下作出业务裁定，自行编写原生 Word、登记交易并核对共享账户余额。九题由 Astra、Sol 和 Luna 各独立作答两次。

| 入口 | 内容 |
|---|---|
| [供应商申报更正 · 到账后核定余款](benchmark/reports/v15_供应商申报更正_到账后拨付_题面标准答案与原始作答.html) | 三栏查看实际输入截图、标准答案和模型原件，可追到到账凭据、实际划拨与逐项评分 |
| [供应商申报更正 · 共享余额优先级试点](benchmark/reports/v15_供应商共享额度优先级_新旧逐场对照.html) | 两版各六场作答逐一对照，核查签署裁定、先后顺序、当时余额与前置回执 |
| [供应商申报更正 · 中途改签试点](benchmark/reports/v15_供应商申报更正_中途改签前后对照.html) | 单题六场；两批截图，初始封存、终签原件与实际资金流水逐笔对照 |
| [本轮逐题原始材料](benchmark/reports/v15_跨页核对与业务过账_逐题原始材料.html) | 与模型实际收到的扫描图相同的输入、参考答案、原始作答和逐项评分 |
| [本轮正式成绩](benchmark/v15/office_results/20261124_reconciliation/RESULTS.md) · [评测协议](benchmark/v15/RECONCILIATION_PROTOCOL.md) | 正式样本、评测方法、业务写入与离线核验 |
| [八页截图版](benchmark/reports/v15_图像卷宗_逐题原始材料.html) · [Word 版](benchmark/reports/v15_逐题原始材料.html) · [原版业务台账](benchmark/reports/v15_改版前_逐题原始材料.html) | 历史版本的逐题证据 |
| [历史阶段](stages/README.md) | 各版本的题目、评分差异和留存证据 |

在仓库根目录运行 `python3 benchmark/run.py --help` 查看生成、参考作答、真实运行和审计的命令。
