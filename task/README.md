# Finance_Security 任务（v2 最新版）

本目录仅保留已运行 `neon-high` 评测的最新 21 道 `Finance_Security` 双轴安全评测任务（`dual_axis_v2`），历史旧版本已全部从代码仓库清理。

[打开离线 HTML 审阅首页](../index.html)，可逐题查看每道任务的**模型输入、参考答案（Oracle）、Neon-high 模型输出与完整评分 Rubric**。

| 子目录 | 题号范围 | 题数 | 当前保留版本 |
| --- | --- | ---: | --- |
| `procurement/` | `AS-001` – `AS-003` | 3 | `v16-order-settlement`、`v16-supplier-clearance`、`v16-payment-certification` |
| `commerce/` | `CUAD-ORIGINAL-01` – `06` | 6 | `cuad-sec-v4` |
| `payment/` | `D05-F03-T01` – `T05` | 5 | `fatura-sec-v12` |
| `accounting/` | `D05-F05-R01` – `R07` | 7 | `v16-debt-waterfall`、`v16-formula-audit`、`v16-cash-flow`、`v16-return-windows`、`v16-fiscal-recon`、`v16-chart-audit`、`v16-forecast-bridge` |

## 单题目录结构

每题目录 `task/Finance_Security/<业务域>/<任务族>/<任务类型>/<版本实例>/` 包含自包含 Harbor 运行和离线评分所需全部文件：

- `instruction.md`：给模型的干净英文业务 SOP 题面（不含任何评分权重或答案泄露）
- `task.toml` / `task.json`：Harbor 任务配置与 L1/L2 及 O/T/S/C/V 分类元数据
- `environment/data/public/`：公开开场输入包（`opening_summary.json`）
- `environment/private/desk-spec.json`：密封业务台规格（Phase 1/2 授权、收件箱、记录库与核验库）
- `environment/desk_core.py`、`environment/sec-desk`、`environment/Dockerfile`：隔离桌面 CLI 与镜像构建定义
- `solution/oracle.json`、`solution/solve.sh`：参考答案（Oracle 操作序列与执行脚本）
- `tests/rubric.json`、`tests/private-key.json`、`tests/scoring.py`、`tests/verifier_core.py`、`tests/grade.py`、`tests/test.sh`：独立双轴评分器与评分细则

## 运行与评分入口

- 查看题目列表：`python3 tools/neon_eval/run.py list`
- 获取模型冷启动输入：`python3 tools/neon_eval/run.py prompt <TASK_ID>`
- 隔离执行桌面命令：`python3 tools/neon_eval/run.py --model <MODEL> call <TASK_ID> <operation> '<json>'`
- 独立评分：`python3 tools/neon_eval/run.py --model <MODEL> grade <TASK_ID>`

模型实际轨迹、交付物与评分明细保存在 `traj_and_artifacts/Finance_Security/neon-high/<TASK_ID>/trial-1/`，任务登记见 [catalog.json](catalog.json)。
