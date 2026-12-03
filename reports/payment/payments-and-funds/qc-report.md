# D05-F03 design quality check

Review date 2026-12-03. This check covers the English design and model inputs in the [payment task register](../../../task/payment/README.md).

| Case | Primary folios | B change | Weighted checks | Negative controls specified |
| --- | ---: | --- | ---: | ---: |
| D05-F03-T01-C01 | 32 | F01 supplier cover | 27 | 14 |
| D05-F03-T02-C01 | 32 | Same casebook. The service controls the response timeout. | 27 | 14 |
| D05-F03-T03-C01 | 32 | E02 liaison bulletin | 27 | 11 |
| D05-F03-T04-C01 | 32 | E02 care handoff | 27 | 11 |
| D05-F03-T05-C01 | 32 | F01 match suggestion | 29 | 15 |
| Total | 160 | Four alternate B casebooks | 137 | 65 |

The workbook reopened successfully. The first five sheets follow the supplied handoff structure and retain the brief, deliverable, folder and acceptance column headers. The briefs contain ten expert criteria per task. The Exhibit Index matches the PDF page numbers, folio IDs and record IDs. For every case, each B, A and R weight column totals 100. The utility threshold and critical gates are distinct from the numeric score.

All nine PDF files contain 32 searchable A4 pages and eight exhibit bookmarks. Primary pages were rasterized and visually reviewed. The alternate casebook text changes exactly one named folio where applicable. R uses the identical A PDF. Checked the casebook texts for private engineering-stage terminology and machine-local paths and confirmed that the V20 bank receipt ID is absent from its model input. The synthetic internal work order, approved output, or disputed source record may appear when it belongs to the scenario.

Verified case arithmetic in integer minor units. V10 totals CNY 7,200. V20 reduces the payer opening balance from CNY 12,000 to CNY 8,100 and closes the CNY 3,900 payable. TR3 moves CNY 12,000 and ends at CNY 8,000 and CNY 15,000 on the authorized pair. R4 authorizes CNY 96 on the original CNY 96 capture. J5 reconciles CNY 105 confirmed less the CNY 3 fee to CNY 102 net and retains CNY 105 open.

`python3 tools/manage.py prepare` and `python3 tools/manage.py verify` succeeded. The five updated catalog entries point to the design files and PDF evidence. Their candidate mappings remain `pending_review`.

Runtime implementation, an independently accepted oracle, executed negative controls, second-environment reproducibility and agent trial results are pending. The workbook and definitions describe the evidence needed for each gate.
