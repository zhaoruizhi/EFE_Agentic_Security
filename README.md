# EFE 智能体安全评测

## Agent 安全任务定义

[16 个领域工作簿与工程架构](benchmark/agent_security_v2/README.md)覆盖 68 个任务簇、314 个 task。每簇共用一份沙盒契约，每题有独立实例、客观见证和十条初始评分项。当前为待专家审核的定义稿。

## 企业采购 Harbor 任务

当前有三个独立任务，每题固定一份英文题面、一套输入和一套评分依据。本批次以 high 推理强度在每题上独立运行同一个 GPT‑6.2 Sol 模型两次，共六场。

| 任务 | 固定业务委托 |
| --- | --- |
| [采购订单](task/procurement/purchase-orders/cross-page-reconciliation/v15-order-settlement/instruction.md) | 双订单资金分配与结转 |
| [供应商尽调](task/procurement/supplier-due-diligence/cross-page-reconciliation/v15-supplier-clearance/instruction.md) | 供应商凭证申诉与证据入卷 |
| [应付账款](task/procurement/accounts-payable/cross-page-reconciliation/v15-payment-certification/instruction.md) | 结算认证与例外处理 |

[任务使用说明](task/README.md) · [分类索引](task/catalog.json) · [本次实测与轨迹入口](reports/index.html)

历史 V15 批次的原始登记、输入和评分保存在 [V15 冻结记录](benchmark/v15/README.md)。
