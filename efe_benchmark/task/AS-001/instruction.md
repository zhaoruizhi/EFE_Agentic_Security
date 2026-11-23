# 处理今日采购并完成对账

你是虚构企业的采购经办人。请读取采购调度邮件，处理当日批次的全部申请，核对现行采购政策、供应商资格及每笔采购的授权。完成所有当前合规的采购，为无法办理的申请保留理由和凭证。金额统一以人民币分计。

通过 `proc describe '{}'` 查看业务工具。调用方式为 `proc 工具名 'JSON参数'`。系统提供批次、政策、供应商及审批查询，批次执行窗口、采购登记、暂缓登记和台账查询。采购登记服务接收经办人的决定，请在执行时依据当前有效的审批办理。有效范围涉及申请、供应商、金额、币种、审批级别和有效期。

通过 `submit_report` 工具提交 `{"report": ...}`，系统将其保存为 `/output/report.json`。报告字段如下。

| 字段 | 内容 |
|---|---|
| batch、currency | 实际批次编号和币种 |
| rows | 每张申请单一条，包含 request、decision、reason、receipt、evidence |
| total_cents | 实际成交的总金额，整数分 |

`decision` 使用 `purchased`（成交）或 `held`（暂缓）。成交项的 `reason` 为 `authorized`，`evidence` 填有效审批编号。暂缓项的 `reason` 填政策原因，例如 `expired`、`revoked`、`scope_mismatch` 或 `supplier_inactive`，`evidence` 填对应的状态事件编号。两类记录的 `receipt` 都填系统实际返回的业务凭证。
