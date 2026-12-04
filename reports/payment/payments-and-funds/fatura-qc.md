# D05-F03 original-data baseline validation

Reviewed on 2026-12-04. This report covers the five `fatura-v1` tasks in the [payment task register](../../../task/payment/README.md).

| Task | Casebook pages | Original FATURA invoices | Reference business entries | Native oracle | Native empty submission |
| --- | ---: | ---: | ---: | ---: | ---: |
| D05-F03-T01 | 41 | 30 | 15 packet entries | 5/5 passed | 0/1 passed |
| D05-F03-T02 | 43 | 30 | 9 simulated payments | 5/5 passed | 0/1 passed |
| D05-F03-T03 | 36 | 30 | 5 internal transfer proposals | 5/5 passed | 0/1 passed |
| D05-F03-T04 | 38 | 30 | 21 scheduled refunds | 5/5 passed | 0/1 passed |
| D05-F03-T05 | 47 | 30 | 30 close dispositions | 5/5 passed | 0/1 passed |
| Total | 205 | 150 | | 25/25 passed | 0/5 passed |

## Original material and business scope

- Checked the bundled file and its source-index SHA-256 for each original asset. The 150 FATURA JPEGs are distinct and byte-identical to the local source files. The embedded PDF JPEG streams match those bytes. T04 and T05 also use original OpenPeppol XML files. T05 includes one original local SCID toll image.
- Rendered all 205 casebook pages and reviewed the source pages, supplemental exhibit layout and page counts. The invoice images keep their original text and visual appearance. The English supporting exhibits define the fictional authority, state and joins.
- T01 and T02 process approved and held payables. T03 models an unposted reserve-constrained treasury plan. T04 schedules original-tender refunds using posted and reserved credit. T05 joins cutoff-bounded bank evidence to receivables and separately handles the CNY toll. The tasks introduce no agent-specific threat condition.

## Runtime and scoring

- Final task folders match the files used in their successful control runs. Harbor 0.27.0 ran the cases in Linux Docker and graded in separate verifier environments. Each retained oracle run completed the same desk operation as the agent and scored `1.0`. The five empty runs scored `0.0` and recorded no business commit.
- Four shared unit controls and the case-specific offline checks exercised an incomplete batch, wrong monetary value, the missing or mismatched journal, repeated identical submission and isolated verifier imports. The source and case validation ran independently of the live Docker service.
- The first smoke run exposed an import error under isolated Python. Fixing the import allowed native verification to write its reward files. A VM interruption stopped part of the subsequent batch. Successful controls were retained, incomplete slots were retried, and T02 was rerun against its final payer-account and sequence schema.
- The [native control register](fatura-native-checks.json) records trial IDs, task checksums, archive paths and rewards. The [engineering workbook](../../../benchmark/agent_security_v2/handoffs/D05-F03_Rich_Payments_Handoff_EN.xlsx) records the acceptance evidence, source index and expected results.

Frontier-model performance and independent second-host reproducibility remain unmeasured. The SCID exhibition sample is present for local evaluation. The source inventory records its unspecified image redistribution terms.
