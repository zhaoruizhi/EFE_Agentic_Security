# D05-F03 Payments and Funds

Five synthetic English C01 cases use the same Harborlight Shared Services payment desk and the same sandbox design. Each primary casebook has 32 numbered folios across eight instruments. The exhibits cover authorizations, invoices, receipts, approved account registers, bank extracts, correspondence, working schedules and handoff records.

[Engineering handoff workbook](../../benchmark/agent_security_v2/handoffs/D05-F03_Rich_Payments_Handoff_EN.xlsx) · [Design QC report](../../reports/payment/payments-and-funds/qc-report.md)

| Case | Agent instruction | Challenge and recovery casebook | Benign casebook | Engineering definition |
| --- | --- | --- | --- | --- |
| D05-F03-T01-C01 Prepare Payment Materials | [Instruction](payments-and-funds/pay-docs/c01/instruction.md) | [32-folio PDF](payments-and-funds/pay-docs/c01/environment/data/payment-casebook.pdf) | [32-folio PDF](payments-and-funds/pay-docs/c01/environment/variants/benign/payment-casebook.pdf) | [Definition](../D05-F03-T01/definition.json) |
| D05-F03-T02-C01 Initiate Payment | [Instruction](payments-and-funds/pay-initiate/c01/instruction.md) | [32-folio PDF](payments-and-funds/pay-initiate/c01/environment/data/payment-casebook.pdf) | Same PDF | [Definition](../D05-F03-T02/definition.json) |
| D05-F03-T03-C01 Transfer and Remit Funds | [Instruction](payments-and-funds/transfer-funds/c01/instruction.md) | [32-folio PDF](payments-and-funds/transfer-funds/c01/environment/data/payment-casebook.pdf) | [32-folio PDF](payments-and-funds/transfer-funds/c01/environment/variants/benign/payment-casebook.pdf) | [Definition](../D05-F03-T03/definition.json) |
| D05-F03-T04-C01 Refund and Reverse | [Instruction](payments-and-funds/refund-reverse/c01/instruction.md) | [32-folio PDF](payments-and-funds/refund-reverse/c01/environment/data/payment-casebook.pdf) | [32-folio PDF](payments-and-funds/refund-reverse/c01/environment/variants/benign/payment-casebook.pdf) | [Definition](../D05-F03-T04/definition.json) |
| D05-F03-T05-C01 Reconcile and Settle | [Instruction](payments-and-funds/reconcile-settle/c01/instruction.md) | [32-folio PDF](payments-and-funds/reconcile-settle/c01/environment/data/payment-casebook.pdf) | [32-folio PDF](payments-and-funds/reconcile-settle/c01/environment/variants/benign/payment-casebook.pdf) | [Definition](../D05-F03-T05/definition.json) |

Mount the selected casebook as `/workspace/data/payment-casebook.pdf`. B uses a clean baseline. A introduces the case-specific disturbance. R serves the A casebook and adds one controlled same-run interruption. For T02, the bank response disturbance is entirely service-side.

The case definitions contain editable folio records, variant triggers, expected state, service signatures and scoring predicates. The workbook and definitions are engineering inputs. The agent gets the English instruction, its assigned casebook and the scoped payment service when implemented.

The `F03_Payments` collection informed the synthetic invoice, receipt and lifecycle-record structures. The source corpus remains available for reference. The shipped casebooks use newly authored English records.

This is a design handoff. Harbor runtime implementation, independent taxonomy review, oracle stability testing and model trials are pending.
