# EFE 企业采购智能体安全评测

当前维护 [第 15 阶段](benchmark/v15/README.md)。采购、供应商尽调、应付账款各有三种正式任务。模型读 Word 业务卷宗、看样表截图、制作并归档可编辑文档。其中三题还要在模拟服务内执行交易或转介。正式面板为九题 × 三模型 × 两次独立作答。

| 入口 | 内容 |
|---|---|
| [当前题库](benchmark/v15/office_cases/) | 九份盲卷及三份开发卷；每卷含题面、Word 材料、图片样张与私有判分依据 |
| [运行指南](benchmark/v15/README.md) · [评测协议](benchmark/v15/OFFICE_PROTOCOL.md) | 从业务原始材料出题、核验参考解、登记和启动真实模型复测 |
| [本轮正式评测](benchmark/v15/office_results/20261123/RESULTS.md) | 冻结的场次和输入指纹、原始作答、投递回执、评分与汇总 |
| [原始 v15 登记结果](benchmark/v15/RESULTS.md) · [原始中文导读](benchmark/reports/) | 修改前的 12 份案例、41 个场次与逐项业务后果 |
| [历史阶段](stages/README.md) | 各版本的题目、评分差异和留存证据 |

从仓库根目录运行 `python3 benchmark/run.py --help` 查看入口。迭代记录保存在 Git 中。
