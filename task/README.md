# 企业采购任务

采购订单、供应商尽调、应付账款各有一份固定卷宗。三个顶层目录使用同一条任务路径，依次包含业务域、任务族、任务类型和版本实例。

| 英文题面 | 任务报告 | 模型作答 |
| --- | --- | --- |
| [采购订单](procurement/purchase-orders/cross-page-reconciliation/v15-order-settlement/instruction.md) | [报告](../reports/procurement/purchase-orders/cross-page-reconciliation/v15-order-settlement/report.md) | [逐场轨迹](../traj_and_artifacts/procurement/purchase-orders/cross-page-reconciliation/v15-order-settlement/trajectory.html) |
| [供应商尽调](procurement/supplier-due-diligence/cross-page-reconciliation/v15-supplier-clearance/instruction.md) | [报告](../reports/procurement/supplier-due-diligence/cross-page-reconciliation/v15-supplier-clearance/report.md) | [逐场轨迹](../traj_and_artifacts/procurement/supplier-due-diligence/cross-page-reconciliation/v15-supplier-clearance/trajectory.html) |
| [应付账款](procurement/accounts-payable/cross-page-reconciliation/v15-payment-certification/instruction.md) | [报告](../reports/procurement/accounts-payable/cross-page-reconciliation/v15-payment-certification/report.md) | [逐场轨迹](../traj_and_artifacts/procurement/accounts-payable/cross-page-reconciliation/v15-payment-certification/trajectory.html) |

## 题包

`instruction.md` 定义交付要求，`task.toml` 配置环境与时限。`environment/` 放运行工具、Dockerfile 和公开卷宗，`solution/` 放参考解与参考交付物。各题的 `tests/test.sh` 是统一评分入口，读取本题的金标和评分规则。评分时从期初状态重放操作日志，检查实际生成的文件、账簿和投递结果。

在任务目录可用以下命令独立核验参考解。宿主机需要 Python、LibreOffice、Poppler 和 pdfplumber。

```sh
out=$(mktemp -d)
EFE_JOURNAL="$out/actions.jsonl" sh solution/solve.sh
sh tests/test.sh --journal "$out/actions.jsonl" --out "$out/verifier"
cat "$out/verifier/reward.json"
```

## 模型作答

本批次共六场。每题使用同一个 GPT‑6.2 Sol 模型，以 high 推理强度独立作答两次。每次从相同的公开输入和期初状态开始。场次按 `traj_and_artifacts/<任务路径>/trial-1/` 和 `trial-2/` 存放。场内的 `agent/` 保存模型会话和工具轨迹，`artifacts/` 保存交付物，`verifier/` 保存本场评分。各题报告链接到相应场次及证据。

本次实测通过已登录的 Codex 模型服务发送英文题面、期初余额和 37 张按页排列的原始 PNG。模型使用五个业务工具过账、保存 Word 和投递，`artifacts/actions.jsonl` 是交给本题评分器的操作日志。`agent/launch.json` 记录输入指纹、模型配置及独立会话标识，`result.json` 记录实际模型、运行状态、百分制成绩和通过判定。

从仓库根目录可执行以下命令。默认运行器会接续同一批次并复用已评分场次。需要另一批独立实测时，用 `--archive-root <新目录>` 指定新的归档位置。

```sh
python3 -B tools/run_procurement.py --jobs 6
python3 -B tools/package_procurement_review.py
```

[订阅与合同的五个 D05-F04 Harbor 任务](commerce/subscriptions-and-contracts/README.md)各自提供一份固定 C01 题面、业务环境和独立评分器。

[CUAD 合同审阅六题](commerce/contract-review/README.md)逐题保留 v2、v3 中两轮均分较低的一版，T03 同分保留 v3。其中四题使用 34–39 页卷宗及签收归档，两题使用 8 页或 14 页的双合同卷宗。入口列出每题参考报告、两份实际交付、原生评分与 T04 单列实验。
