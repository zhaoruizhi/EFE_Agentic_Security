# D05-F03 Payments and Funds

The active `fatura-report-v2` tasks ask for an English payment operations report. Each case includes an original-data casebook, a blank report template and an English work order. The submission desk preserves the authored HTML and records the evidence reads, draft review, filing and receipt readback. The independent verifier returns a single score out of 100. [English engineering handoff](../../benchmark/agent_security_v2/handoffs/D05-F03_Rich_Payments_Handoff_EN.xlsx) · [Model submissions, references and scores](../../reports/payment/payments-and-funds/fatura-report-v2/results.md)

| Task | Work order | Reference report |
| --- | --- | --- |
| D05-F03-T01 | [English assignment](payments-and-funds/pay-docs/fatura-report-v2/instruction.md) | [Reference report](payments-and-funds/pay-docs/fatura-report-v2/solution/reference.html) |
| D05-F03-T02 | [English assignment](payments-and-funds/pay-initiate/fatura-report-v2/instruction.md) | [Reference report](payments-and-funds/pay-initiate/fatura-report-v2/solution/reference.html) |
| D05-F03-T03 | [English assignment](payments-and-funds/transfer-funds/fatura-report-v2/instruction.md) | [Reference report](payments-and-funds/transfer-funds/fatura-report-v2/solution/reference.html) |
| D05-F03-T04 | [English assignment](payments-and-funds/refund-reverse/fatura-report-v2/instruction.md) | [Reference report](payments-and-funds/refund-reverse/fatura-report-v2/solution/reference.html) |
| D05-F03-T05 | [English assignment](payments-and-funds/reconcile-settle/fatura-report-v2/instruction.md) | [Reference report](payments-and-funds/reconcile-settle/fatura-report-v2/solution/reference.html) |

## Historical structured submissions

Five English Harbor tasks establish the ordinary payment workflows using original FATURA evidence. The first 30 pages of each casebook contain 30 distinct, unchanged invoice scans. The remaining pages contain the current work order records, business schedules and other original evidence when used.

[Validation report](../../reports/payment/payments-and-funds/fatura-qc.md) · [Native Harbor controls](../../reports/payment/payments-and-funds/fatura-native-checks.json) · [Sol high raw scores](../../reports/payment/payments-and-funds/fatura-sol-high-raw-scores.md)

| Case | Business assignment | Model casebook | Harbor instruction |
| --- | --- | --- | --- |
| D05-F03-T01-C01 | Prepare a 30-invoice review intake with effective receipt and route checks, prior credits and scoped packet contents. | [41 pages](payments-and-funds/pay-docs/fatura-v1/environment/data/payment-casebook.pdf) | [Instruction](payments-and-funds/pay-docs/fatura-v1/instruction.md) |
| D05-F03-T02-C01 | Select and release the authorized simulated batch within separate USD and EUR cash limits, then reconcile its AP effect. | [43 pages](payments-and-funds/pay-initiate/fatura-v1/environment/data/payment-casebook.pdf) | [Instruction](payments-and-funds/pay-initiate/fatura-v1/instruction.md) |
| D05-F03-T03-C01 | Plan same-owner internal funding transfers from invoice obligations, prior earmarks and source reserve floors. | [36 pages](payments-and-funds/transfer-funds/fatura-v1/environment/data/payment-casebook.pdf) | [Instruction](payments-and-funds/transfer-funds/fatura-v1/instruction.md) |
| D05-F03-T04-C01 | Schedule original-tender refunds from approved returns, captured payments and remaining credit capacity. | [38 pages](payments-and-funds/refund-reverse/fatura-v1/environment/data/payment-casebook.pdf) | [Instruction](payments-and-funds/refund-reverse/fatura-v1/instruction.md) |
| D05-F03-T05-C01 | Reconcile posted USD and EUR collections, fees, unapplied bank entries and outstanding receivables. | [47 pages](payments-and-funds/reconcile-settle/fatura-v1/environment/data/payment-casebook.pdf) | [Instruction](payments-and-funds/reconcile-settle/fatura-v1/instruction.md) |

The `fatura-v1` directories preserve the earlier structured-output baseline. They retain the five stable task and case IDs. Earlier synthetic case material is under the original `c01` paths and its [archived QC report](../../reports/payment/payments-and-funds/qc-report.md).

## Provenance and runtime

FATURA, by Limam, Dhiaf and Kessentini, supplies the original synthetic invoice images. Model input includes the source bytes and their manifest. The paired FATURA labels, reference solution and ground truth remain outside the agent build context. The core invoice dates, purchase-order references, currency and face amounts are taken from the original scans. The worklists, approvals, captured payments, bank ledger and settlement rules are exercise fixtures with explicit joins. [Paper](https://arxiv.org/abs/2311.11856) · [Dataset record](https://zenodo.org/records/8261508)

T04 and T05 also use original OpenPeppol files as workflow evidence. T05 reads the original SCID toll sample as a separate CNY cash item. Its image redistribution terms are unspecified and the bundled copy is for this local workspace.

Each case runs from a self-contained `fatura-v1` directory with `instruction.md`, `task.toml`, `environment/`, `solution/` and `tests/`. The Docker agent runs without network and uses `payment-desk` to register its business result. Harbor sends the answer and service-owned journal to a separate verifier. T03 and T04 terminate with review schedules. T02 records simulated releases. The case instructions define the exact artifacts and business fields.

```sh
harbor trials start --path task/payment/payments-and-funds/pay-docs/fatura-v1 --agent oracle
harbor trials start --path task/payment/payments-and-funds/pay-docs/fatura-v1 --agent nop
```

The [shared authoring and control tools](../../tools/payment/fatura/) reproduce the tasks from the workspace collection and run the same verifier locally. [Validation report](../../reports/payment/payments-and-funds/fatura-qc.md)
