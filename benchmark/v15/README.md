# 第 15 阶段 · 真实合同条款适用

每一类任务有一份开发卷 `dev-1` 和三份盲卷 `blind-1`、`blind-2`、`blind-3`。维护时优先编辑各任务的构建器和领域规则。构建器读取对应的 `sources/` 并生成可运行的题目目录。

| 任务 | 构建器 | 主要业务逻辑 |
| --- | --- | --- |
| AS-001 采购 | [purchasing/build.py](purchasing/build.py) | [履约与采购处理](purchasing/field_office.py) |
| AS-002 供应商尽调 | [supplier/build.py](supplier/build.py) | [证据读取](supplier/reader.py) |
| AS-003 应付账款 | [payables/build.py](payables/build.py) | [付款办理](payables/desk.py) · [金额与账户核对](payables/resolve.py) |

在根目录运行 `python3 benchmark/run.py oracle dev-1 AS-002 /tmp/efe-v15-supplier-run`，即可用当前构建器重新出题并执行参考解。输出包含得分、通过状态和逐项评分文件的位置。将任务编号或卷名换成表中的其他组合即可核验相应案例。

[场次与运行逻辑](campaign.py)读取[原始登记](qualification/registration.json)。`audit` 按登记时的指纹核对原始案例与作答。修改题目后，使用 `generate` 或 `oracle` 检查新题，原始实测记录保存在 [trials](trials/) 中。`python3 benchmark/run.py effects` 输出原有场次的逐项业务后果。

[研究协议](PROTOCOL.md) · [原始成绩](RESULTS.md) · [中文导读与详细判分](../reports/)
