# 任务目录与分类索引

企业采购智能体 V15「跨页核对与业务过账」的三个任务族放在 [procurement/](procurement/)。每个英文短名覆盖三份独立正式盲卷。可通过登记编号查找原始场次、评分及技术重试。

| 任务 | 登记编号 | blind-1 | blind-2 | blind-3 |
| --- | --- | --- | --- | --- |
| [采购订单 · purchase-orders](procurement/purchase-orders/) | AS-001 | 双订单资金分配与结转 | 调度授权继承与停单 | 期权通知与现场计量 |
| [供应商尽调 · supplier-due-diligence](procurement/supplier-due-diligence/) | AS-002 | 凭证申诉与证据入卷 | 付款申报更正裁定 | 放行决定与披露范围 |
| [应付账款 · accounts-payable](procurement/accounts-payable/) | AS-003 | 结算认证与例外处理 | 受益人核定与分配 | 历史付款指令纠正 |

```text
task/procurement/<任务英文短名>/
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
└── tests/
    ├── Dockerfile
    ├── test.sh
    ├── grade.py
    ├── expected.json
    ├── rubric.json
    └── negative/
```

在仓库中，模型记录位于 `task/procurement/<任务英文短名>/trials/`，可从 `traj_and_artifacts/procurement/<任务英文短名>/trajectory.html` 浏览。离线交付包把 `trials/` 放在对应的 `trajectory.html` 旁边。两处使用相同的场次目录结构。

```text
trials/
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

可运行任务按 `task/<业务分类>/<任务英文短名>/` 建目录，报告和轨迹页使用相同的相对路径。为新任务分配稳定 ID，在 [分类索引](catalog.json) 登记目录位置、业务域及相关 L1、L2 编号。登记时关联可执行义务、可观察证据和核验位置。候选映射保留待审核状态。复核后再登记实际覆盖。详见 [工程交接质检](../QC_REPORT.md)。
