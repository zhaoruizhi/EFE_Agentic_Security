# 任务目录与分类索引

企业采购智能体 V15「跨页核对与业务过账」有三个任务族。每个任务族含三份独立正式盲卷，目录保留盲卷编号、原始场次及技术重试的对应关系。

| 任务 | blind-1 | blind-2 | blind-3 |
| --- | --- | --- | --- |
| [AS-001 采购](AS-001/) | 双订单资金分配与结转 | 调度授权继承与停单 | 期权通知与现场计量 |
| [AS-002 供应商尽调](AS-002/) | 凭证申诉与证据入卷 | 付款申报更正裁定 | 放行决定与披露范围 |
| [AS-003 应付账款](AS-003/) | 结算认证与例外处理 | 受益人核定与分配 | 历史付款指令纠正 |

```text
task/<TASK_ID>/
├── instruction.md
├── task.toml
├── task.json
├── environment/
│   ├── Dockerfile
│   └── data/<blind>/
├── solution/
│   ├── solve.sh
│   ├── solution_prompt.md
│   ├── gold_trajectory.json
│   └── artifact/<blind>/
├── tests/
│   ├── Dockerfile
│   ├── test.sh
│   ├── grade.py
│   ├── expected.json
│   ├── rubric.json
│   └── negative/
└── trials/
    ├── oracle/
    └── <实际模型ID>/
        ├── result.json
        └── trial-N/
            ├── trial.json
            ├── metrics.json
            ├── agent/trajectory.json
            ├── agent/artifacts/
            └── verifier/reward.json
```

模型目录采用测试中实际选择的模型 ID。每个模型的 `trial-1` 至 `trial-6` 依次对应三份盲卷每卷两场。原始盲卷、轮次和最终 attempt 见 `trial.json`。技术重试在相应场次的 `technical-attempts/`。未评分的场次保留当时证据，评分、通过状态及缺失指标以 `null` 记录，目录不生成 `verifier/reward.json`。原始 `trajectory.jsonl` 与解析后的 `trajectory.json` 都保留。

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

为新任务分配稳定 ID，在 [分类索引](catalog.json) 登记业务域及相关 L1、L2 编号。登记时关联可执行义务、可观察证据和核验位置。候选映射保留待审核状态。复核后再登记实际覆盖。详见 [工程交接质检](../QC_REPORT.md)。
