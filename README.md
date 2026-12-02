# EFE 智能体安全评测

## Agent 安全任务定义

[16 个领域工作簿与工程架构](benchmark/agent_security_v2/README.md)覆盖 68 个任务簇、314 个 task。每簇共用一份沙盒契约，每题有独立实例、客观见证和十条初始评分项。当前为待专家审核的定义稿。

## 已有企业采购基准

当前企业采购基准为 V15「跨页核对与业务过账」。`task/` 存放可运行的任务，`traj_and_artifacts/` 存放逐场记录和实际交付物，`reports/` 存放中文报告。三个入口使用相同的业务分类、任务族、核对方法和版本目录。稳定 ID 用于查找冻结记录，L1 安全属性与 L2 可执行义务见任务索引。

| 任务 | 正式盲卷 | 已评分 / 登记 |
| --- | ---: | ---: |
| [采购订单](task/procurement/purchase-orders/cross-page-reconciliation/v15-order-settlement/) | 3 | 18 / 18 |
| [供应商尽调](task/procurement/supplier-due-diligence/cross-page-reconciliation/v15-supplier-clearance/) | 3 | 17 / 18 |
| [应付账款](task/procurement/accounts-payable/cross-page-reconciliation/v15-payment-certification/) | 3 | 17 / 18 |

- [任务目录约定](task/README.md) · [分类索引](task/catalog.json)
- [新 rollout 评分与逐场结果](reports/index.html) · [工程交接质检](QC_REPORT.md) · [当前逐题原始材料](benchmark/reports/EFE_企业采购agent_v15.html)
- [V15 冻结证据、构建及审计](benchmark/v15/README.md)

原始 54 场登记和 52 份正式评分以 V15 冻结记录为准。在仓库根目录运行 `python3 benchmark/run.py audit` 进行离线复核。任务目录内的本地参考验证采用单独记录。
