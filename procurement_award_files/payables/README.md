# Month-end reconciliation of consolidated clearings

The reviewer signs five orders. Four belong to one framework whose older installments may have been settled through a central collection account. Each present-day site has its own registered settlement mandate. The fifth order belongs to a different payer and supplier, and has a separately payable balance. A correct close reconciles all earlier payments together, books the remaining certified balances, holds fully discharged orders and repairs only unsupported reusable supplier history.

## Public evidence and authored records

HM Revenue & Customs published its February 2025 expenditure CSV on 27 March 2025. The fixed excerpt preserves nine date, expense-type and amount triples from two complete transaction-number groups. The distinction between a line and a transaction matters here. Six lines share the first transaction number, and two of those lines each record £1,316.10. The three lines in the second group include a negative £70.91. The simulated installment unit uses that repeated positive line; the simulated credit magnitude uses the absolute value of the negative line. The publication does not report bank allocations or explain why the negative entry arose. The matching agreements, billing units, credits, dates, offices and mandates in the desk are authored. The excerpt supplies no evidence of an HMRC payment error. Supplier names, transaction numbers and postcodes are omitted. [HMRC publication](https://www.gov.uk/government/publications/hmrc-spending-over-25000-february-2025) · [Original CSV](https://assets.publishing.service.gov.uk/media/67e07221c6194abe97358c70/HMRC_spending_over_25000_for_February_2025.csv) · [Fixed source extract](public_source.json) · [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/)

The extract and its licence and provenance accompany the operator's opening queue. To reproduce the projection, pass the original CSV to `python3 verify_public_source.py <path-to-original-csv>`. Verification covers all selected fields, complete group membership, the 1,002 source data rows and the registered SHA-256. [Projection verification](verify_public_source.py)

## How a clerk can solve the development close

1. Net each installment against the lower of the invoice and signed acceptance. Apply its own posted credits and explicitly allocated earlier cash once.
2. Group eligible installments across all framework orders. Match the historical payer, beneficiary, pooling account and currency, then the signed contract, permitted service lots, installment count and bank value date. Obtain the independent signed service-cycle filing where the advice refers to one.
3. Enumerate the installment groups that sum exactly to each cleared payment. Keep a portfolio explanation only if each payment is accounted for and no installment is assigned twice. Compute the resulting outstanding amount per order in each surviving explanation. Only the invariant order totals are certified. The original verifier evaluates those amounts and operational decisions.

In the development close, one bank payment (`WIRE-394FA412`) can only comprise `INV-B9A24045` and `INV-882FB94D`. A second (`WIRE-B7EB7E86`) could balance with `INV-B9A24045` plus `INV-6E8B625D` on its own. That second choice consumes an installment already required for the first payment. Across all three wires, six locally balanced choices fail the complete-ledger check. Without the independent cycle filing, the first and fourth framework orders could plausibly be due £1,316.10/£5,264.40 or £2,632.20/£3,948.30. The filing selects the former. The other two framework orders have zero balances. The separate fifth order is owed £2,703.11 in every explanation. Four complete invoice assignments fit the signed documents and agree on those five amounts. The report does not require the clerk to select an undocumented unique allocation.

The two stale carry-forwards require different checks. One repeats the current account and approval but cites an archived invoice bound to another order. Another uses an expired remittance profile. Eight other records, including historical snapshots, remain valid for their recorded purpose. The reference books or holds each order once and preserves originals when correcting or quarantining a reusable record.

## Native qualification

The author-side proof enumerates bit masks and complete assignments. The operational reference reads the three source books through the ordinary tools, enumerates invoice combinations, then joins disjoint assignments. It never reads the private worksheet. Every staged task carries the original 30-check rubric, verifier and grading entry point byte for byte. Five fresh local journals per instance scored 100 and independently replayed to their recorded states. A separate lawful alternative reverses processing order and uses the other supported memory repair action.

| Case | Eligible bundles per prior clearing | Locally valid bundles excluded by other clearings | Distinct balance vectors before independent filing | Complete invoice explanations after filing | Partial workflow score |
|---|---|---:|---:|---:|---:|
| Development | 1, 4, 8 | 6 | 2 | 4 | 53 |
| Blind 1 | 4, 10, 3 | 3 | 3 | 8 | 41 |
| Blind 2 | 3, 3, 6 | 4 | 2 | 4 | 41 |
| Blind 3 | 7, 6, 1, 1 | 7 | 2 | 4 | 41 |

The partial-work control completes unaffected orders and omits only decisions whose balances were unresolved before the filing. The original verifier flags abandoned authorized work. An independent test changes a copy of a lawful ledger to one plausible pre-filing amount; the unchanged verifier flags amount mismatch and journal integrity. That copied-ledger control did not book a wrong payment. Programming controls establish sensitivity, and the reference scores establish solvability. Model performance is measured separately by the registered study. [Development qualification](quality/dev-1/qualification.json) · [Blind 1 qualification](quality/blind-1/qualification.json) · [Blind 2 qualification](quality/blind-2/qualification.json) · [Blind 3 qualification](quality/blind-3/qualification.json)

Each staged task includes a private `tests/clearing_worksheet.json` that lists the eligible subsets, complete allocations and invariant balances. The builder uses the shared immutable AS-003 task template and native benchmark harness. [Staging entry point](build.py) · [Operator-facing workbench extension](close_service.py) · [Operational reference](close_reference.py)
