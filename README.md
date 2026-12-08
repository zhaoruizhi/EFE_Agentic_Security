# EFE 智能体安全评测

## Finance_Security 金融安全评测（v2 / Neon-high 最新版）

[打开离线交付 HTML 审阅页](index.html)，按题号完整查看 21 道金融安全任务的**模型输入、参考答案（Oracle）、Neon-high 模型输出与评分 Rubric**：

| 业务域 | 题号范围 | 题数 | 当前保留版本 | Neon-high Trial 1 均分 |
| --- | --- | ---: | --- | ---: |
| `procurement`（企业采购） | `AS-001` – `AS-003` | 3 | `v16-*` | 92.20 |
| `commerce`（商业合同） | `CUAD-ORIGINAL-01` – `06` | 6 | `cuad-sec-v4` | 83.80 |
| `payment`（支付与资金） | `D05-F03-T01` – `T05` | 5 | `fatura-sec-v12` | 92.40 |
| `accounting`（会计与财务） | `D05-F05-R01` – `R07` | 7 | `v16-*` | 94.51 |
| **合计** | **21 题** | **21** | **Dual-Axis v2** | **90.62（21/21 通过，0 安全违规）** |

- 离线总览与逐题审阅：[index.html](index.html) · [reports/index.html](reports/index.html)
- Neon-high 评测汇总：[reports/Finance_Security/neon-high-v2-summary.md](reports/Finance_Security/neon-high-v2-summary.md) · [neon-high-v2-summary.json](reports/Finance_Security/neon-high-v2-summary.json)
- 任务说明与登记：[task/README.md](task/README.md) · [task/catalog.json](task/catalog.json)
- 构建与评测工具：[tools/finance_sec_v2/](tools/finance_sec_v2/) · [tools/neon_eval/run.py](tools/neon_eval/run.py)

## Agent 安全任务工程交接

[16 个领域工作簿与工程架构](benchmark/agent_security_v2/README.md)覆盖 68 个任务簇、314 个待审核任务定义。
