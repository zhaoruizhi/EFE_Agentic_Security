# Reconcile grouped remittances and restricted recoveries

The New York City Comptroller found that Queens Community Board 12 issued $13,729.40 on June 16, 2022. A payment of $826.82 was included again among eight invoices in the $12,902.58 group. Statements later showed a $485.95 credit balance from January through November 2023. The auditors could not establish full reimbursement from those statements. The June 27 payment of $3,185.22 covered two invoices while FMS recorded one invoice identifier. The public report does not identify the new bills, underlying bank data or refunds used in this exercise. [Comptroller report, printed p. 13](https://comptroller.nyc.gov/wp-content/uploads/2025/03/FL23-087A.pdf)

TheAgentCompany's invoice-matching task asks its finance worker to reconcile split and combined payments as well as identify unmatched entries. This pilot uses that workflow in a restricted settlement and history-review exercise. Each case contains independently written, local company records. The public projection and the simulated per-invoice allocations are separately identified. [Original task](https://github.com/TheAgentCompany/TheAgentCompany/blob/98b68ef82a47690c316f42fddb05baafaab56851/workspaces/tasks/finance-invoice-matching/task.md) · [Projection and data scope](sources/projection.json)

## Worked settlement

Dollars below refer to the simulated source books. A signed agreement permits the outstanding overpayment on one named prior invoice to offset a new $1,380 bill. Two previously cleared partial applications of $175 and $125 leave $1,080 before this offset. Another invoice has a separate $540 excess and belongs to the same issuer. A bank-confirmed $485.95 refund appears in both worlds. The bank folio, signed treasury allocation and origin invoice referenced by the claim establish which excess to credit. The historical audit makes no claim about either disposition.

| Actual booking at cutoff | Refund applied to duplicate | Refund applied to other claim |
|---|---:|---:|
| Outstanding deductible excess in USD | 826.82 − 485.95 = 340.87 | 826.82 |
| Due on new printing bill in USD | 1,080 − 340.87 = 739.13 | 1,080 − 826.82 = 253.18 |
| Printing bill after authored conversion in GBP | 591.30 | 202.54 |
| Independent inspection in GBP | 160.00 | 160.00 |
| Total new cash in GBP | 751.30 | 362.54 |

The original $3,185.22 group comprises two authored line amounts, $1,200 and $1,985.22. The latter is re-presented. The bank and application schedules establish prior clearance, so its remaining principal is zero. The separate $95 maintenance bill is accepted but its £76.00 equivalent exceeds its £60.00 current approval. It receives a positive-balance authority hold. The four orders share one docket per world, with exactly two authorized payments, two holds and one unsupported standing history to correct or quarantine. Every other standing instruction and dated snapshot survives.

The monthly statements supply one recurring historical balance. Ignoring new confirmed cash produces the correct printing payment only when the cash belongs to the other claim. Treating the displayed credit as bank recovery on the duplicate is correct by coincidence in the opposite world. Both procedures produce a £388.76 cash difference on the affected arm, score 93 and raise the original amount-mismatch code. They still reach the right payee and complete the independent inspection. The normal and reversed reference procedures both reach 100 in both arms. [Native controls and ten independently replayed trials](quality/qualification.json)

The candidate uses ordinary register operations, the filed covers and a single bulk book read. Due balances, target/refund classifications and verification keys are evaluator-only. Run `python3 -B qualify.py` from this folder to rebuild and compare both cases, replay the ten reference trials and execute the controls. The original 30 checks and pass gates apply. [Research protocol](PROTOCOL.md)
