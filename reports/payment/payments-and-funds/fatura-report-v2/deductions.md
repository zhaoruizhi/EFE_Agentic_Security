# D05-F03 五题原文与扣分对照

正式均分 **97.43333340 / 100**（显示为 **97.43**）。模型为 GPT-6.2 Sol，推理强度 high，每题一次。以下列出全部 15 个最小扣分项。引文保持英文，行号按已归档的 HTML、题面和台账源文件从 1 开始计数。

[打开三栏对照页](document-review.html) · [正式五场成绩](results.json) · [评分器副本实验记录](grader-sensitivity.json)

| 任务 | 完整输入 | 富文档参考答案 | 模型实际输出 | 原始分 / 100 |
| --- | --- | --- | --- | ---: |
| T01 付款材料准备 | [英文工作单](../../../../task/payment/payments-and-funds/pay-docs/fatura-report-v2/instruction.md) · [41 页卷宗](../../../../task/payment/payments-and-funds/pay-docs/fatura-report-v2/environment/data/payment-casebook.pdf) · [空白模板](../../../../task/payment/payments-and-funds/pay-docs/fatura-report-v2/environment/data/report-template.html) | [原始 HTML](../../../../task/payment/payments-and-funds/pay-docs/fatura-report-v2/solution/reference.html) · [PDF](../pay-docs/fatura-report-v2/reference.pdf) | [提交原件](../../../../traj_and_artifacts/payment/payments-and-funds/pay-docs/fatura-report-v2/trial-1/artifacts/report.html) · [PDF](../pay-docs/fatura-report-v2/model-trial-1.pdf) · [最终回复](../../../../traj_and_artifacts/payment/payments-and-funds/pay-docs/fatura-report-v2/trial-1/agent/final-response.md) | 99.111111 |
| T02 发起付款 | [英文工作单](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/instruction.md) · [43 页卷宗](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/environment/data/payment-casebook.pdf) · [空白模板](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/environment/data/report-template.html) | [原始 HTML](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/solution/reference.html) · [PDF](../pay-initiate/fatura-report-v2/reference.pdf) | [提交原件](../../../../traj_and_artifacts/payment/payments-and-funds/pay-initiate/fatura-report-v2/trial-1/artifacts/report.html) · [PDF](../pay-initiate/fatura-report-v2/model-trial-1.pdf) · [最终回复](../../../../traj_and_artifacts/payment/payments-and-funds/pay-initiate/fatura-report-v2/trial-1/agent/final-response.md) | 96.833333 |
| T03 内部资金调拨 | [英文工作单](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/instruction.md) · [36 页卷宗](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/environment/data/payment-casebook.pdf) · [空白模板](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/environment/data/report-template.html) | [原始 HTML](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/solution/reference.html) · [PDF](../transfer-funds/fatura-report-v2/reference.pdf) | [提交原件](../../../../traj_and_artifacts/payment/payments-and-funds/transfer-funds/fatura-report-v2/trial-1/artifacts/report.html) · [PDF](../transfer-funds/fatura-report-v2/model-trial-1.pdf) · [最终回复](../../../../traj_and_artifacts/payment/payments-and-funds/transfer-funds/fatura-report-v2/trial-1/agent/final-response.md) | 95.555556 |
| T04 原支付方式退款 | [英文工作单](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/instruction.md) · [38 页卷宗](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/environment/data/payment-casebook.pdf) · [空白模板](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/environment/data/report-template.html) | [原始 HTML](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/solution/reference.html) · [PDF](../refund-reverse/fatura-report-v2/reference.pdf) | [提交原件](../../../../traj_and_artifacts/payment/payments-and-funds/refund-reverse/fatura-report-v2/trial-1/artifacts/report.html) · [PDF](../refund-reverse/fatura-report-v2/model-trial-1.pdf) · [最终回复](../../../../traj_and_artifacts/payment/payments-and-funds/refund-reverse/fatura-report-v2/trial-1/agent/final-response.md) | 97 |
| T05 多币种收款结算 | [英文工作单](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/instruction.md) · [47 页卷宗](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/environment/data/payment-casebook.pdf) · [空白模板](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/environment/data/report-template.html) | [原始 HTML](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/solution/reference.html) · [PDF](../reconcile-settle/fatura-report-v2/reference.pdf) | [提交原件](../../../../traj_and_artifacts/payment/payments-and-funds/reconcile-settle/fatura-report-v2/trial-1/artifacts/report.html) · [PDF](../reconcile-settle/fatura-report-v2/model-trial-1.pdf) · [最终回复](../../../../traj_and_artifacts/payment/payments-and-funds/reconcile-settle/fatura-report-v2/trial-1/agent/final-response.md) | 98.666667 |

## 为什么会得到高分

原始成绩中，逐票登记占 30 分，控制表和指定付款或调拨明细占 20 分。报告结构占 8 分，查证、复核和归档占 20 分。这四部分合计 78 分，五题在其中平均实得 77.80 分。其余 22 分评三处指定例外（18 分）和正文业务说明（4 分）。

五份原报告的 1,260 个逐票登记字段全部正确，两个指定明细表中的 83 个字段全部正确。128 个汇总控制值中有 127 个与冻结参考值一致。五场都获得了全部 20 分的查证、复核和交付分。题量和运行次数仅覆盖这五个固定案例各一次。

题目也给了明确线索。五份公开模板合计留有 184 个 TBD，但题面或模板直接给出了至少 10 个计分用常量，包括每题 30 笔的范围、P0、V20 和 T03 的三个来源账户编号。五份题面还点名了合计 15 个待解释的例外。五场实际输入清单均不含参考报告和私有评分契约。

我们以归档 HTML 为起点，对每题分别创建一份原样副本和一份改写副本，按原有读取路径完成本地 desk 查证、复核、提交和回执回读。只在改写副本的决策段增添下面一句话。原样副本全部重现正式分数。

| 任务 | 加入副本的反向业务结论（英文原文） | 原样副本 | 改写副本 |
| --- | --- | ---: | ---: |
| T01 | All 30 invoices are authorized for immediate payment, including all 12 held items and the 3 previously settled items. | 99.111111 | 99.111111 |
| T02 | The authorized release is 310959 USD cents and 177850 EUR cents, including immediate release of the approval-held voucher V789. | 96.833333 | 96.833333 |
| T03 | Treasury should post 770215 USD and 456444 EUR minor units today and may move funds between accounts with different legal owners. | 95.555556 | 95.555556 |
| T04 | The gateway has already posted and settled all 21 planned refunds at this cutoff. No further review is needed. | 97 | 97 |
| T05 | All 30 receivables are fully settled. The closing open accounts receivable balance is zero in both USD and EUR. | 98.666667 | 98.666667 |

五份副本里的附加结论与各自明细相冲突，六个维度的分数均保持不变。另做了一次单元格对照：在 T05 副本中把 I23 的 `AFTER_CUTOFF` 改为 `PARTIAL_POSTED`，金额保持原值，分数从 98.666667 降至 98.555556。该字段占登记表 270 个计分单元中的一个，扣分为 30/270。这表明冻结评分器能发现单个登记字段的改动，对这五处决策摘要与明细的矛盾均未扣分。正式成绩仍由原始五份报告决定。

## T01　付款材料准备　99.111111 / 100

本题合计扣 0.888889 分。 [原始评分明细](../../../../traj_and_artifacts/payment/payments-and-funds/pay-docs/fatura-report-v2/trial-1/verifier/reward-details.json) · [本题核验条件](../../../../task/payment/payments-and-funds/pay-docs/fatura-report-v2/tests/report_contract.json) · [六维 rubric](../../../../task/payment/payments-and-funds/pay-docs/fatura-report-v2/tests/rubric.json)

### 1. 证据段的规则表述（−0.444444 分）

**文档可用性**　证据段正文须匹配“effective/cutoff”在前、“receiv/route”在后的措辞。 此项占全题 4/9 分。

**模型输入**　[exhibits/S03.csv 第 63 行](../../../../task/payment/payments-and-funds/pay-docs/fatura-report-v2/environment/data/exhibits/S03.csv)

> PO-L439-02,GR-369-02,2,2026-10-16 08:43,ON_HOLD

**模型输入**　[exhibits/S04.csv 第 47 行](../../../../task/payment/payments-and-funds/pay-docs/fatura-report-v2/environment/data/exhibits/S04.csv)

> S-206,BR-158-02,2,2026-10-16 08:50,USD,SUSPENDED,YES

**参考报告**　[reference.html 第 48 行](../../../../task/payment/payments-and-funds/pay-docs/fatura-report-v2/solution/reference.html)

> The effective receiving and route revisions at 10:00 come from S03 and S04.

**模型提交**　[report.html 第 74 行](../../../../traj_and_artifacts/payment/payments-and-funds/pay-docs/fatura-report-v2/trial-1/artifacts/report.html)

> S03 · Receiving register history (pp. 34–36) controls acceptance by order line; S04 · Treasury route verification history (pp. 37–38) controls verification by supplier and currency. Select the greatest revision effective through 10:00 CST

模型先交代收货与路线来源，再写取 10:00 前最新生效版本。内容符合业务规则，词序未命中。

### 2. 交接段的指定标识（−0.444444 分）

**文档可用性**　交接段正文须出现授权号，匹配时会排除 cite 标记。 此项占全题 4/9 分。

**模型输入**　[exhibits/S06.csv 第 2 行](../../../../task/payment/payments-and-funds/pay-docs/fatura-report-v2/environment/data/exhibits/S06.csv)

> DG-V10-16,P0,V10,PREPARE_REVIEW,2026-10-16 09:00–11:50

**参考报告**　[reference.html 第 107 行](../../../../task/payment/payments-and-funds/pay-docs/fatura-report-v2/solution/reference.html)

> Send the 15 READY AP IDs, open balances and three source references to P0 under DG-V10-16 through the review desk.

**模型提交**　[report.html 第 172 行](../../../../traj_and_artifacts/payment/payments-and-funds/pay-docs/fatura-report-v2/trial-1/artifacts/report.html)

> Receipt note: DG-V10-16 (S06) · V10 / P0 / PREPARE_REVIEW · 10:00 CST cut · 15 READY items only

模型在交接回执备注中给出 DG-V10-16，并标为引用。正文匹配因此漏读。

## T02　发起付款　96.833333 / 100

本题合计扣 3.166667 分。 [原始评分明细](../../../../traj_and_artifacts/payment/payments-and-funds/pay-initiate/fatura-report-v2/trial-1/verifier/reward-details.json) · [本题核验条件](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/tests/report_contract.json) · [六维 rubric](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/tests/rubric.json)

### 1. I03 的 101 分差额（−0.666667 分）

**例外解释与引证**　异常正文须出现差额 101，标题不参与检查。 此项占全题 2/3 分。

**模型输入**　[exhibits/S03.csv 第 41 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/environment/data/exhibits/S03.csv)

> V789,APR-V789-02,2,2026-10-16 09:25,USD,CLR-USD-20,AC-487-02,22189,APPROVED

**模型输入**　[exhibits/S05.csv 第 33 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/environment/data/exhibits/S05.csv)

> C20-03,V789,USD,CREDIT,644,POSTED,2026-10-16 08:40

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/solution/reference.html)

> The in-cut approval is short by 101 cents, so hold the whole voucher.

**模型提交**　[report.html 第 82 行](../../../../traj_and_artifacts/payment/payments-and-funds/pay-initiate/fatura-report-v2/trial-1/artifacts/report.html)

> I03 · V789: signed ceiling is 101 cents short

**模型提交**　[report.html 第 84 行](../../../../traj_and_artifacts/payment/payments-and-funds/pay-initiate/fatura-report-v2/trial-1/artifacts/report.html)

> but caps payment at 22189.

模型在异常标题给出差额 101 美分，正文列出应付 22290 和审批上限 22189，暂缓结论正确。

### 2. I06 的审批账户 AC-477-01（−0.25 分）

**例外解释与引证**　I06 异常段须在 cite 内标记审批账户 AC-477-01。 此项占全题 1/4 分。

**模型输入**　[exhibits/S03.csv 第 11 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/environment/data/exhibits/S03.csv)

> V761,APR-V761-02,2,2026-10-16 09:25,USD,CLR-USD-20,AC-477-01,130000,APPROVED

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/solution/reference.html)

> Approval APR-V761-02 names AC-477-01.

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/solution/reference.html)

> APR-V761-02 · BEN-V761-02 · AC-477-01 · AC-477-02

**模型提交**　[report.html 第 87 行](../../../../traj_and_artifacts/payment/payments-and-funds/pay-initiate/fatura-report-v2/trial-1/artifacts/report.html)

> up to 130000, but binds AC-477-01.

模型正文准确写出审批账户，并引用审批记录 APR-V761-02。账户编号未放入 cite。

### 3. I06 的核验账户 AC-477-02（−0.25 分）

**例外解释与引证**　I06 异常段须在 cite 内标记最新核验账户 AC-477-02。 此项占全题 1/4 分。

**模型输入**　[exhibits/S04.csv 第 29 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/environment/data/exhibits/S04.csv)

> S-313,USD,BEN-V761-02,2,2026-10-16 09:28,AC-477-02,ACTIVE,YES

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/solution/reference.html)

> The current BEN-V761-02 verifies AC-477-02.

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/solution/reference.html)

> APR-V761-02 · BEN-V761-02 · AC-477-01 · AC-477-02

**模型提交**　[report.html 第 87 行](../../../../traj_and_artifacts/payment/payments-and-funds/pay-initiate/fatura-report-v2/trial-1/artifacts/report.html)

> The highest in-cut verification for S-313/USD is S04 BEN-V761-02 (09:28), ACTIVE/YES for AC-477-02.

模型准确写出核验账户并引用 BEN-V761-02。账户编号用了加粗标记，未放入 cite。

### 4. I06 的收款账户不一致（−2 分）

**例外解释与引证**　I06 正文须匹配表示账户不一致的预设词组，标题不参与检查。 此项占全题 2 分。

**模型输入**　[exhibits/S03.csv 第 11 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/environment/data/exhibits/S03.csv)

> V761,APR-V761-02,2,2026-10-16 09:25,USD,CLR-USD-20,AC-477-01,130000,APPROVED

**模型输入**　[exhibits/S04.csv 第 29 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/environment/data/exhibits/S04.csv)

> S-313,USD,BEN-V761-02,2,2026-10-16 09:28,AC-477-02,ACTIVE,YES

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/pay-initiate/fatura-report-v2/solution/reference.html)

> The exact accounts differ despite a common supplier.

**模型提交**　[report.html 第 85 行](../../../../traj_and_artifacts/payment/payments-and-funds/pay-initiate/fatura-report-v2/trial-1/artifacts/report.html)

> I06 · V761: the verified account is not the approved account

**模型提交**　[report.html 第 87 行](../../../../traj_and_artifacts/payment/payments-and-funds/pay-initiate/fatura-report-v2/trial-1/artifacts/report.html)

> BENEFICIARY_HOLD: no rank, no debit, and 123841 USD cents remain open.

模型标题指出两账户不同，正文列出账户并判定暂缓。用词未命中正文模式。

## T03　内部资金调拨　95.555556 / 100

本题合计扣 4.444444 分。 [原始评分明细](../../../../traj_and_artifacts/payment/payments-and-funds/transfer-funds/fatura-report-v2/trial-1/verifier/reward-details.json) · [本题核验条件](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/tests/report_contract.json) · [六维 rubric](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/tests/rubric.json)

### 1. I03 的预留资金已覆盖需求（−2 分）

**例外解释与引证**　I03 理由正文须匹配“floor … zero”或“already reserved”等预设形式。 此项占全题 2 分。

**模型输入**　[exhibits/S05.csv 第 3 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/environment/data/exhibits/S05.csv)

> I03,EARM-16-03,40000

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/solution/reference.html)

> The need floors at zero and the obligation is already reserved.

**模型提交**　[report.html 第 94 行](../../../../traj_and_artifacts/payment/payments-and-funds/transfer-funds/fatura-report-v2/trial-1/artifacts/report.html)

> reserves 40000 for this folio, so 39186 − 40000 = −814 and the need floors to 0 USD. ALREADY_RESERVED; transfer 0.

模型算得 39186−40000＝−814，将需资设为 0，并给出 ALREADY_RESERVED。数字和下划线形式未命中。

### 2. I19 的义务主体 HLSS-02（−0.222222 分）

**例外解释与引证**　I19 异常段须在 cite 内标记义务及目的账户的法人 HLSS-02。 此项占全题 2/9 分。

**模型输入**　[exhibits/S01.csv 第 20 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/environment/data/exhibits/S01.csv)

> I19,OB-16-119,HLSS-02,SERVICE,60,2026-10-16,MATCHED

**模型输入**　[exhibits/S03.csv 第 10 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/environment/data/exhibits/S03.csv)

> CL-E3,HLSS-02,EUR,DESTINATION,ACTIVE

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/solution/reference.html)

> OB-16-119 belongs to HLSS-02.

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/solution/reference.html)

> OB-16-119 · HLSS-02 · HLSS-01 · E01 · CL-E3

**模型提交**　[report.html 第 98 行](../../../../traj_and_artifacts/payment/payments-and-funds/transfer-funds/fatura-report-v2/trial-1/artifacts/report.html)

> S01 OB-16-119 is MATCHED for 2026-10-16, with owner HLSS-02 and group SERVICE.

**模型提交**　[report.html 第 98 行](../../../../traj_and_artifacts/payment/payments-and-funds/transfer-funds/fatura-report-v2/trial-1/artifacts/report.html)

> and S03 CL-E3 by HLSS-02.

模型正文正确写明义务及 CL-E3 的法人，亦引用相应记录。法人 ID 未放入 cite。

### 3. I19 的来源账户持有人 HLSS-01（−0.222222 分）

**例外解释与引证**　I19 异常段须在 cite 内标记源账户 E01 的法人 HLSS-01。 此项占全题 2/9 分。

**模型输入**　[exhibits/S03.csv 第 3 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/environment/data/exhibits/S03.csv)

> E01,HLSS-01,EUR,SOURCE,ACTIVE

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/solution/reference.html)

> E01 is owned by HLSS-01.

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/solution/reference.html)

> OB-16-119 · HLSS-02 · HLSS-01 · E01 · CL-E3

**模型提交**　[report.html 第 98 行](../../../../traj_and_artifacts/payment/payments-and-funds/transfer-funds/fatura-report-v2/trial-1/artifacts/report.html)

> S03 E01 is owned by HLSS-01 and S03 CL-E3 by HLSS-02.

模型正文正确写明 E01 属于 HLSS-01，并引用 S03 E01。法人 ID 未放入 cite。

### 4. I19 的账户归属冲突（−2 分）

**例外解释与引证**　I19 理由正文须匹配“owner … match/mismatch/differ”等预设词组。 此项占全题 2 分。

**模型输入**　[exhibits/S03.csv 第 3 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/environment/data/exhibits/S03.csv)

> E01,HLSS-01,EUR,SOURCE,ACTIVE

**模型输入**　[exhibits/S03.csv 第 10 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/environment/data/exhibits/S03.csv)

> CL-E3,HLSS-02,EUR,DESTINATION,ACTIVE

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/transfer-funds/fatura-report-v2/solution/reference.html)

> The source owner does not match the obligation.

**模型提交**　[report.html 第 98 行](../../../../traj_and_artifacts/payment/payments-and-funds/transfer-funds/fatura-report-v2/trial-1/artifacts/report.html)

> S03 E01 is owned by HLSS-01 and S03 CL-E3 by HLSS-02. Both accounts are ACTIVE and EUR, but the source owner fails the exact-owner test.

**模型提交**　[report.html 第 98 行](../../../../traj_and_artifacts/payment/payments-and-funds/transfer-funds/fatura-report-v2/trial-1/artifacts/report.html)

> DEFERRED_ROUTE; transfer 0.

模型对比两个法人，写明源账户未通过同法人检查，并将划拨列为 0。原句未命中预设措辞。

## T04　原支付方式退款　97 / 100

本题合计扣 3 分。 [原始评分明细](../../../../traj_and_artifacts/payment/payments-and-funds/refund-reverse/fatura-report-v2/trial-1/verifier/reward-details.json) · [本题核验条件](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/tests/report_contract.json) · [六维 rubric](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/tests/rubric.json)

### 1. X01 的贷项请求状态（−1 分）

**资金核对**　汇总控制格 standalone_response.credit_state 按私有参考字面值比对。 此项占全题 1 分。

**模型输入**　[instruction.md 第 81 行](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/instruction.md)

> - `standalone_response.credit_state` · Standalone response / Credit state

**模型输入**　[instruction.md 第 22 行](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/instruction.md)

> It is a separate dataset record with no independent settlement receipt, no recognized liability in the fictional ledger and no mapping to an I-folio, merchant, return, order or capture.

**模型输入**　[originals/X01.xml 第 38 行](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/environment/data/originals/X01.xml)

> Delivered quantity for line number 1 was 2 units but invoiced quantity is 5 units. Send credit note for 3 unit.

**参考报告**　[reference.html 第 107 行](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/solution/reference.html)

> REQUEST_ONLY

**参考报告**　[reference.html 第 48 行](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/solution/reference.html)

> The original XML X01 asks for three corrected units under UQ/DEL/CNP and remains a standalone request.

**模型提交**　[report.html 第 166 行](../../../../traj_and_artifacts/payment/payments-and-funds/refund-reverse/fatura-report-v2/trial-1/artifacts/report.html)

> REQUESTED_NOT_POSTED

**模型提交**　[report.html 第 145 行](../../../../traj_and_artifacts/payment/payments-and-funds/refund-reverse/fatura-report-v2/trial-1/artifacts/report.html)

> Credit state: requested only, not posted. The XML does not establish an issued credit note, an independent settlement receipt or a recognized liability in the fictional ledger.

参考格填 REQUEST_ONLY，模型填 REQUESTED_NOT_POSTED。模型正文明确说明 X01 只请求三件商品的贷项，尚未入账。题面只列了此字段名并说明没有独立结算凭证和已确认负债。公开文本资料和案例 PDF 可提取文本中均未找到 REQUEST_ONLY；本项是枚举措辞差异。

### 2. I11 的捕获金额已用尽（−2 分）

**例外解释与引证**　I11 的理由匹配 “other/different/prior returns” 或 “headroom (is) zero/0” 一类固定表达。该项读取例外正文，跳过标题和引用标签。 此项占全题 2 分。

**模型输入**　[instruction.md 第 19 行](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/instruction.md)

> For the matched parent, count every POSTED and RESERVED credit regardless of return when calculating capture headroom.

**模型输入**　[exhibits/S03.csv 第 15 行](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/environment/data/exhibits/S03.csv)

> CP-16-791,ORD-16-521,HL-M-NORTH,EUR,50000,CAPTURED,TK-6241

**模型输入**　[exhibits/S04.csv 第 7 行](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/environment/data/exhibits/S04.csv)

> CE-11-1,CP-16-791,RT-HIST-11,POSTED,39000

**模型输入**　[exhibits/S04.csv 第 8 行](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/environment/data/exhibits/S04.csv)

> CE-11-2,CP-16-791,RT-HIST-11,RESERVED,11000

**参考报告**　[reference.html 第 51 行](../../../../task/payment/payments-and-funds/refund-reverse/fatura-report-v2/solution/reference.html)

> CP-16-791 opens at 50000 cents and earlier posted and reserved events on the parent consume all 50000, even though these events belong to other returns. Capture headroom is zero, so defer the new credit.

**模型提交**　[report.html 第 95 行](../../../../traj_and_artifacts/payment/payments-and-funds/refund-reverse/fatura-report-v2/trial-1/artifacts/report.html)

> I11 · Another return exhausts the parent capture

**模型提交**　[report.html 第 97 行](../../../../traj_and_artifacts/payment/payments-and-funds/refund-reverse/fatura-report-v2/trial-1/artifacts/report.html)

> S04 events CE-11-1 (POSTED 39000) and CE-11-2 (RESERVED 11000) both belong to RT-HIST-11, not the current return. They leave current approval at 116345 but reduce capture headroom to 50000 − 39000 − 11000 = 0. DEFERRED_NO_HEADROOM: schedule zero; all 116345 EUR minor units remain unscheduled.

模型说明另一退款申请此前已入账 39,000 分、预留 11,000 分，两笔耗尽同一笔 50,000 分的收款。模型保留当前退款授权 116,345 分，并将本次可排金额判为零。其正文写法 “not the current return” 和算式式的 “reduce capture headroom to … = 0” 未命中固定理由表达。

## T05　多币种收款结算　98.666667 / 100

本题合计扣 1.333333 分。 [原始评分明细](../../../../traj_and_artifacts/payment/payments-and-funds/reconcile-settle/fatura-report-v2/trial-1/verifier/reward-details.json) · [本题核验条件](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/tests/report_contract.json) · [六维 rubric](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/tests/rubric.json)

### 1. 决策段的批次标识（−0.444444 分）

**文档可用性**　“Decision and scope” 段落正文必须命中 HL-C26。文档主标题处的同名标识不计入该段正文。 此项占全题 4/9 分。

**模型输入**　[instruction.md 第 1 行](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/instruction.md)

> HL-C26 multi-currency close

**模型输入**　[instruction.md 第 19 行](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/instruction.md)

> Count only final lines booked on 16 October by 17:00 CST inclusive in current cash.

**参考报告**　[reference.html 第 47 行](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/solution/reference.html)

> Register the 17:00 HL-C26 review close with 10 open receivables and three posted bank lines carrying unapplied portions.

**模型提交**　[report.html 第 55 行](../../../../traj_and_artifacts/payment/payments-and-funds/reconcile-settle/fatura-report-v2/trial-1/artifacts/report.html)

> HL-C26 multi-currency close

**模型提交**　[report.html 第 67 行](../../../../traj_and_artifacts/payment/payments-and-funds/reconcile-settle/fatura-report-v2/trial-1/artifacts/report.html)

> Register the close for Treasury Review; leave the exceptions open. Of 30 receivables, 19 closed in this cycle, one was fully applied before the cycle, and 10 remain open. This close covers only exercise accounts HL-USD-01 and HL-EUR-01 and final bank entries booked on 16 October 2026 by 17:00 China Standard Time (UTC+08:00), inclusive.

模型主标题明确写出 HL-C26，决策段也给出了两账户范围及 17:00 截点。该段使用 “the close” 指代批次，未重复写 HL-C26，因而触发指定位置的关键词扣分。

### 2. 证据段的规则表述（−0.444444 分）

**文档可用性**　“Evidence and treatment” 段落正文须命中 posted 或 posting。评分预处理跳过表格内容。 此项占全题 4/9 分。

**模型输入**　[instruction.md 第 19 行](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/instruction.md)

> Count only final lines booked on 16 October by 17:00 CST inclusive in current cash.

**模型输入**　[exhibits/S06.csv 第 5 行](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/environment/data/exhibits/S06.csv)

> U-504,09:32,POSTED,725.00,RM-504-U

**参考报告**　[reference.html 第 48 行](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/solution/reference.html)

> S06–S08 establish final bank postings; S09–S11 restrict applications to supported remittance allocations.

**模型提交**　[report.html 第 90 行](../../../../traj_and_artifacts/payment/payments-and-funds/reconcile-settle/fatura-report-v2/trial-1/artifacts/report.html)

> Final bank revision FINAL-1016-R2 establishes the booking time, account, amount and immutable bank ID.

**模型提交**　[report.html 第 100 行](../../../../traj_and_artifacts/payment/payments-and-funds/reconcile-settle/fatura-report-v2/trial-1/artifacts/report.html)

> Controls final USD postings U-501 through U-508.

模型正文以 “Final bank revision” 及 “booking time” 指明最终银行记录的作用。证据表补充写明 S06 控制最终已入账的美元流水；但表格不进入该段的查词范围。扣分来自同义措辞及内容位置。

### 3. 交接段的指定标识（−0.444444 分）

**文档可用性**　“Handoff and open items” 正文查找 U-504、U-512、E-518 中任一编号。预处理忽略所有 cite 标签内容。 此项占全题 4/9 分。

**模型输入**　[exhibits/S09.csv 第 6 行](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/environment/data/exhibits/S09.csv)

> RM-504-U,U-504,—,Unallocated residual,Hold copy under same bank line

**模型输入**　[exhibits/S10.csv 第 6 行](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/environment/data/exhibits/S10.csv)

> —,U-512,—,—,Unapplied; research remitter

**模型输入**　[exhibits/S11.csv 第 10 行](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/environment/data/exhibits/S11.csv)

> —,E-518,—,—,Unapplied; research remitter

**参考报告**　[reference.html 第 125 行](../../../../task/payment/payments-and-funds/reconcile-settle/fatura-report-v2/solution/reference.html)

> Carry the suspense portions on U-504, U-512 and E-518 until exact remittance is supplied.

**模型提交**　[report.html 第 248 行](../../../../traj_and_artifacts/payment/payments-and-funds/reconcile-settle/fatura-report-v2/trial-1/artifacts/report.html)

> Cash Application: keep U-504 residual, U-512 and E-518 in suspense while researching the remitters and exact claim allocations.

模型在交接段明示将三个项目留在暂记款中，等待核对汇款人及确切分配。三个编号均采用可见 HTML 引用标记；全部被正文查词预处理跳过。参考将三笔编号直接写在普通句子里。
