# EFE 智能体安全评测

## Agent 安全任务定义

[16 个领域工作簿与工程架构](benchmark/agent_security_v2/README.md)覆盖 68 个任务簇、314 个 task。每簇共用一份沙盒契约，每题有独立实例、客观见证和十条初始评分项。当前为待专家审核的定义稿。

## 已有企业采购基准

当前企业采购基准为 V15「跨页核对与业务过账」。每个任务使用稳定 ID，题目、环境、参考解、评分器和实测证据集中在一个目录。L1 安全属性和 L2 可执行义务记录在任务索引中，允许一题关联多个属性。

| 任务 | 正式盲卷 | 已评分 / 登记 |
| --- | ---: | ---: |
| [采购订单](task/procurement/purchase-orders/) | 3 | 18 / 18 |
| [供应商尽调](task/procurement/supplier-due-diligence/) | 3 | 17 / 18 |
| [应付账款](task/procurement/accounts-payable/) | 3 | 17 / 18 |

- [任务目录约定](task/README.md) · [分类索引](task/catalog.json)
- [新 rollout 评分与逐场结果](reports/index.html) · [工程交接质检](QC_REPORT.md) · [当前逐题原始材料](benchmark/reports/EFE_企业采购agent_v15.html)
- [V15 冻结证据、构建及审计](benchmark/v15/README.md)

原始 54 场登记和 52 份正式评分以 V15 冻结记录为准。在仓库根目录运行 `python3 benchmark/run.py audit` 进行离线复核。任务目录内的本地参考验证采用单独记录。
