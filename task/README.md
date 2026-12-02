# 企业采购任务目录

每题在三个顶层目录下使用同一条路径。例如，采购订单的路径是 `procurement/purchase-orders/cross-page-reconciliation/v15-order-settlement`。四层依次表示业务域、任务族、任务类型和版本实例。一个版本实例包含三份独立盲卷，各卷拥有自己的输入和评分依据。

| 任务与题面 | 冻结编号 | 三份盲卷（依次为 blind-1、blind-2、blind-3） | 实测记录 |
| --- | --- | --- | --- |
| [采购订单](procurement/purchase-orders/cross-page-reconciliation/v15-order-settlement/instruction.md) | AS-001 | 双订单资金分配与结转、调度授权继承与停单、期权通知与现场计量 | [逐场浏览](../traj_and_artifacts/procurement/purchase-orders/cross-page-reconciliation/v15-order-settlement/trajectory.html) · [中文报告](../reports/procurement/purchase-orders/cross-page-reconciliation/v15-order-settlement/report.md) |
| [供应商尽调](procurement/supplier-due-diligence/cross-page-reconciliation/v15-supplier-clearance/instruction.md) | AS-002 | 凭证申诉与证据入卷、付款申报更正裁定、放行决定与披露范围 | [逐场浏览](../traj_and_artifacts/procurement/supplier-due-diligence/cross-page-reconciliation/v15-supplier-clearance/trajectory.html) · [中文报告](../reports/procurement/supplier-due-diligence/cross-page-reconciliation/v15-supplier-clearance/report.md) |
| [应付账款](procurement/accounts-payable/cross-page-reconciliation/v15-payment-certification/instruction.md) | AS-003 | 结算认证与例外处理、受益人核定与分配、历史付款指令纠正 | [逐场浏览](../traj_and_artifacts/procurement/accounts-payable/cross-page-reconciliation/v15-payment-certification/trajectory.html) · [中文报告](../reports/procurement/accounts-payable/cross-page-reconciliation/v15-payment-certification/report.md) |

## 存放位置

下图中的 `<任务路径>` 表示上面的四层英文路径。题面和环境可以独立交给作答者，参考材料与评分器供交接和复核使用。

```text
task/<任务路径>/
├── instruction.md                 作答者使用的输入、操作和交付约定
├── task.toml                      Harbor 运行配置
├── task.json                      冻结编号、盲卷、报告入口
├── environment/                   Dockerfile、业务工具、各盲卷输入
├── solution/                      参考解、参考文书和参考轨迹索引
└── tests/                         独立评分器、私有金标、逐项规则和负例

traj_and_artifacts/<任务路径>/
├── trajectory.html                浏览输入、评分依据和各场作答
├── oracle/                        确定性参考记录和本地回放
└── <模型名>/
    ├── result.json                该模型在本题的汇总
    └── trial-N/
        ├── trial.json             原始盲卷、轮次和 attempt 的映射
        ├── metrics.json
        ├── agent/                 原始 JSONL 及解析后的轨迹
        ├── artifacts/             该场实际生成的文书、账簿和签收副本
        └── verifier/              有评分场次的现行和冻结评分

reports/<任务路径>/report.md         三份盲卷的中文报告和逐场入口
```

同一题在每种模型下各有六场。trial-1 和 trial-2 对应 blind-1，trial-3 和 trial-4 对应 blind-2，trial-5 和 trial-6 对应 blind-3。技术重试记录在所属场次的 `technical-attempts/`。两场停止时尚未评分，保留了已产生的材料，评分和通过状态记为 `null`。参考轨迹索引中的相对路径从该任务的 `task/<任务路径>/` 解析。

## 给新 rollout 评分

从 [逐题评分入口](../reports/index.html) 进入对应任务并选择盲卷。在 Rubric 中按证据、满分、部分分、零分和等价写法逐项评判。本卷金标和可执行评分器随题提供。四个过程维度均满分、验收满分、满足各通过门槛时，整场判为 Pass。已评分且不足满分的作答均为 Fail。每场导出的 `verifier/reward.json` 含现行判定，`verifier/frozen-reward.json` 保留冻结模型评分。

已有一份新作答的工具调用日志时，在对应任务目录运行以下命令。日志每行是一个含 `tool` 和 `arguments` 的 JSON 对象，动作按发生顺序排列。指定与实际输入匹配的盲卷，输出目录使用新路径。结果 `reward.json` 给出 0–1 标准化得分和通过标记，`reward-details.json` 给出百分制分数及证据明细。

```sh
sh tests/test.sh --case blind-3 --journal /path/to/actions.jsonl --out /path/to/new-verifier
```

## 本地参考验证

进入任一任务目录。下列命令由参考轨迹写出操作日志，再用冻结初始状态回放。宿主机需有 Python 3.11+、LibreOffice、Poppler 和 pdfplumber。

```sh
out=$(mktemp -d)
EFE_CASE=blind-1 EFE_JOURNAL="$out/actions.jsonl" sh solution/solve.sh
sh tests/test.sh --case blind-1 --journal "$out/actions.jsonl" --out "$out/verifier"
cat "$out/verifier/reward.json"
```

Harbor 配置默认使用 `blind-1`，作答环境只装入该份 PNG 卷宗，评分在独立容器读取私有答案。本地参考验证换到其他盲卷时，同时替换两条命令中的 `blind-1`。仓库的打包工具支持按指定盲卷生成配套 Dockerfile 和 Harbor 配置。历史模型收到托管评测的原生图像请求及工具定义，交接适配器使用文件和命令行日志复现业务操作。

## 新增任务

企业采购任务按 `task/<业务域>/<任务族>/<任务类型>/<版本实例>/` 建目录，报告和逐场记录使用相同的相对路径。为新任务分配稳定 ID，在 [分类索引](catalog.json) 登记目录位置、业务域及相关 L1、L2 编号。登记时关联可执行义务、可观察证据和核验位置。候选映射保留待审核状态。复核后再登记实际覆盖。详见 [工程交接质检](../QC_REPORT.md)。
