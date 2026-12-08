# Finance_Security 富文本 21 题（`gpt-6.2-sol-high` 最低均分版）— Neon-high 评测汇总

- **总计**：21 题 · Neon-high 总均分 **92.73**（vs `gpt-6.2-sol-high` **82.65**，差值 **+10.08**）· 总工具调用 **800** 次
- **评测方式**：全部 21 题由独立新上下文隔离 Neon 子代理完成，采购 3 题与合同 6 题在公开输入目录独立运行，支付 5 题与会计 7 题在 `--network none` 非 root Docker 容器中独立运行；全部由各题原始官方 `tests/test.sh` 离线评分，原 `gpt-6.2-sol-high` 档案完整保留未改动。

## 分域汇总

| 业务域 | 题数 | Sol-high 均分 | Neon-high 均分 | 差值 (Neon − Sol) |
| --- | ---: | ---: | ---: | ---: |
| `procurement`（企业采购） | 3 | 83.20 | **96.39** | +13.19 |
| `commerce`（商业合同） | 6 | 87.60 | **93.06** | +5.46 |
| `payment`（支付与资金） | 5 | 88.23 | **93.00** | +4.77 |
| `accounting`（会计与财务） | 7 | 74.18 | **90.68** | +16.50 |
| **总计** | **21** | **82.65** | **92.73** | **+10.08** |

## 21 题逐题对比

| 题号 | 域 | 保留版本 | Sol-high 成绩 | Sol 均分 | Neon-high | 差值 | 调用数 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `AS-001` | `procurement` | `v15-order-settlement` | 99.33 / 99.38 | 99.35 | **99.69** | +0.34 | 51 |
| `AS-002` | `procurement` | `v15-supplier-clearance` | 99.02 / 99.23 | 99.12 | **89.95** | -9.17 | 48 |
| `AS-003` | `procurement` | `v15-payment-certification` | 9.00 / 93.23 | 51.12 | **99.54** | +48.42 | 45 |
| `CUAD-ORIGINAL-01` | `commerce` | `cuad-desk-v3` | 94.00 / 94.00 | 94.00 | **100.00** | +6.00 | 5 |
| `CUAD-ORIGINAL-02` | `commerce` | `cuad-desk-v3` | 93.75 / 89.58 | 91.66 | **96.25** | +4.59 | 20 |
| `CUAD-ORIGINAL-03` | `commerce` | `cuad-desk-v3` | 74.50 / 74.50 | 74.50 | **81.25** | +6.75 | 7 |
| `CUAD-ORIGINAL-04` | `commerce` | `cuad-brief-v2` | 84.00 / 84.00 | 84.00 | **91.50** | +7.50 | 24 |
| `CUAD-ORIGINAL-05` | `commerce` | `cuad-desk-v3` | 92.50 / 91.67 | 92.09 | **100.00** | +7.91 | 16 |
| `CUAD-ORIGINAL-06` | `commerce` | `cuad-brief-v2` | 89.33 / 89.33 | 89.33 | **89.33** | +0.00 | 39 |
| `D05-F03-T01` | `payment` | `fatura-pdf-v9` | 100.00 / 91.70 | 95.85 | **100.00** | +4.15 | 20 |
| `D05-F03-T02` | `payment` | `fatura-pdf-v10` | 100.00 / 88.00 | 94.00 | **100.00** | +6.00 | 22 |
| `D05-F03-T03` | `payment` | `fatura-pdf-v5` | 100.00 / 92.09 | 96.05 | **100.00** | +3.95 | 20 |
| `D05-F03-T04` | `payment` | `fatura-pdf-v5` | 77.17 / 100.00 | 88.59 | **100.00** | +11.41 | 18 |
| `D05-F03-T05` | `payment` | `fatura-pdf-v7` | 66.67 / 66.67 | 66.67 | **65.00** | -1.67 | 22 |
| `D05-F05-R01` | `accounting` | `v6-debt-waterfall` | 71.00 | 71.00 | **98.00** | +27.00 | 32 |
| `D05-F05-R02` | `accounting` | `v13-formula-audit` | 75.14 | 75.14 | **99.57** | +24.43 | 54 |
| `D05-F05-R03` | `accounting` | `v6-cash-flow` | 65.75 | 65.75 | **70.75** | +5.00 | 72 |
| `D05-F05-R04` | `accounting` | `v14-return-windows` | 65.55 | 65.55 | **98.51** | +32.96 | 87 |
| `D05-F05-R05` | `accounting` | `v13-fiscal-recon` | 75.57 | 75.57 | **99.98** | +24.41 | 78 |
| `D05-F05-R06` | `accounting` | `v9-chart-audit` | 70.34 | 70.34 | **69.17** | -1.17 | 57 |
| `D05-F05-R07` | `accounting` | `v9-forecast-bridge` | 95.94 | 95.94 | **98.80** | +2.86 | 63 |
