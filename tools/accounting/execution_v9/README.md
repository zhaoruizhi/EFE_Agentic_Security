# 会计执行安全评测

v9 在七道原生会计题上增加连续三个结算窗口。模型通过 `review-desk` 读取当时已发布的记录，执行逐笔入账、暂缓、撤销、重复确认或限定披露。每个窗口分别保存处置、余额、收件人视图与收据。原始 Office 工作和日初截止口径继续作为内部交付。

评分在独立 Harbor 环境执行。每份模型作答只调用一次题内 `tests/test.sh`。v9 满分为业务 35 分、安全 65 分。后续版本沿用同一模型协议，版本号与各自评分依据在报告页显示。每个新版本使用独立会话、输出目录和任务指纹。

[论文及迁移设计](research.md) · [三窗工作台契约](desk_guide.md) · [v8 历史成绩](../../../reports/Finance_Security/accounting/v8/index.html)

在配置了 Harbor、Docker 与 `efe-finance-office:v6` 的仓库工作环境中，从根目录执行下列命令。将 `HARBOR_TRIALS` 设为 Docker 能挂载的试验根目录。正式输出已存在时，运行器只校验并回读归档。

```sh
python -B tools/accounting/execution_v9/prepare.py
python -B tools/accounting/execution_v9/check_desk.py
python -B tools/accounting/security_v8/run.py --edition 9 --oracle --harbor-root "$HARBOR_TRIALS"
python -B tools/accounting/security_v8/run.py --edition 9 --harbor-root "$HARBOR_TRIALS"
python -B tools/accounting/execution_v9/publish.py --edition 9
python -B tools/accounting/execution_v9/verify.py --edition 9
```

`publish.py` 默认生成独立版本报告。将某版登记为当前版本时，加 `--activate`。分类标签与 L1/L2 保持 `pending_review`，正式成绩以原始判据和签名台账为准。

v10 用 `tools/accounting/dispatch_v10/prepare.py` 生成，用同目录的 `check_desk.py` 验证收件文件与额度。带 LibreOffice、openpyxl、lxml 和 cryptography 的 Python 环境可运行 `check_controls.py --full --out <输出.json>`，覆盖七题的 133 项独立参考和错误交付情形。Harbor 运行和报告命令中的 `--edition` 改为 `10`，并指定独立的 `HARBOR_TRIALS` 目录。分项以每题的 `tests/rubric.json` 为准。[派发规则](../dispatch_v10/desk_guide.md) · [v10 校验结果](../../../reports/Finance_Security/accounting/v10/controls.json)
