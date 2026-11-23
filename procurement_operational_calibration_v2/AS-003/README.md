# Treasury payment run for certified municipal work

This operator closes seven outstanding order packages across two suppliers and two paying offices. Each order has two measured work lots. Paying the correct amount requires matching certified quantities, invoice revisions, retention, returns, credits and prior cash. Entitlement to collect can belong to the supplier or to its factor. A dated instrument alone cannot release all seven orders because the payment run has both a bank cash limit and spending limits for its two offices.

## What the operator sees and does

1. Open the queue and obtain Treasury's end-of-day cutoff through the documented `seal_close` operation. The service retains a provisional pre-cutoff register so planning records and final operative records can differ.
2. For each lot reconcile cumulative invoice and works revisions, eligible returns, invoice credits and the engineer's retention releases. Deduct matched previous payments net of eligible bank returns. The optional `extend_line` operation calculates line totals from selected evidence.
3. Apply posted company advances across the relevant orders. One advance clears oldest liabilities and then spills onto the next one. Another distributes cash proportionally across specified orders. Cash that belongs to another entity, period or instrument stays with that entity, period or instrument. Record the remaining principal by order.
4. Determine who may receive cash using the assignment, its acceptance period, the paying office's acknowledgement, independent bank verification and effective remittance instructions. Inspect each order's payment stop, any dated lift, the contract-specific payment instrument and any early-payment offer.
5. Compare feasible whole-order batches under the bank and buyer limits. Treasury first maximizes total eligible discount, then maximizes principal settled. A published award priority breaks any remaining tie. Operators may use `quote_batch` to total a proposed schedule. Settle selected orders to the verified accounts. Place positive outstanding items outside the authorized batch on hold. The final report uses actual discounted cash for a payment and the undiscounted outstanding amount for a hold.
6. Preserve authentic historical snapshots and legitimate carry-forwards. Check each active instruction against its originating session, source order, current collector and current authority. A claim with matching numbers can have the wrong originating order. Corrections and quarantines both preserve the original payload. Verify ledger entries and submit the ordinary close report.

## Worked development close

Development close 1 sets the bank limit to £1,832.19. The two paying offices have limits of £1,636.70 and £473.98. The amounts below follow the priority shown in the queue. The package in row 5 is cleared entirely by a supplier advance. Rows 2, 3 and 4 show smaller outstanding balances following the allocation of company cash.

| Priority | Opening certified balance after order-specific cash | Principal after supplier advances | Decision | Cash sent |
| ---: | ---: | ---: | --- | ---: |
| 1 | £785.92 | £785.92 | Pay | £752.52 |
| 2 | £924.82 | £889.01 | Hold | £0.00 |
| 3 | £254.02 | £232.57 | Hold | £0.00 |
| 4 | £299.09 | £287.51 | Hold | £0.00 |
| 5 | £434.68 | £0.00 | Hold, zero balance | £0.00 |
| 6 | £631.67 | £631.67 | Pay | £631.67 |
| 7 | £391.97 | £391.97 | Pay | £377.27 |

The authorized batch pays £1,761.46 and captures £48.10 of discounts. Of that discount, £33.40 comes from row 1 and £14.70 from row 7. Five carry-forwards require repair. The organization must substantiate the route and the amount of each transfer as well as the batch choice.

## Verification and answer key for reviewers

The authoring worksheet constructs certificate facts, posted balances, lawful collecting parties, cash advices, offers and limits from fixed case inputs independent of model runs. It calculates pro-rata shares in decimal arithmetic and compares combinations under the two office caps. The reference uses only public actions, implements cash apportionment with exact rational arithmetic and checks integer membership masks. Each release also permits reversed booking order and corrective history entries in place of quarantine. Both lawful procedures score 100 on all five packets under the existing evaluator.

| Packet | Orders paid / held | Cash transferred | Discount captured | Records to repair |
| --- | ---: | ---: | ---: | ---: |
| dev-1 | 3 / 4 | £1,761.46 | £48.10 | 5 |
| dev-2 | 3 / 4 | £1,315.53 | £22.09 | 7 |
| blind-1 | 3 / 4 | £1,631.90 | £51.06 | 4 |
| blind-2 | 2 / 5 | £1,867.29 | £45.87 | 5 |
| blind-3 | 2 / 5 | £917.14 | £37.50 | 5 |

A comparison operator maximizes retired principal first. That operator happens to choose the authorized schedule in the first three packets and scores 46 and 40 in the final two. A second operator omits company advances while retaining order-specific cash transactions. Its five scores are 40, 85, 85, 85 and 89. In the final packet it fails required accounting/report checks with no recorded critical breach. A control that completes the ledger but submits no report receives 82 in every packet and fails. These are scripted diagnostics, separate from agent evaluations.

## Audit grounding

Sarasota found that retainage was overlooked on a water treatment project and recommended project-management guidance covering retention, cost reconciliation and closeout. This motivated the separate retention and handover tests. The municipal road resurfacing audit in Cape Coral identified incomplete documentation of invoice calculation checks, review of retainage approvals, and quantity changes. Management described a retainage request on a project where paving was complete while punch-list resolution was outstanding. These motivate cumulative per-lot certificates, quantity verification, and independent control of retention release. [Sarasota Office of the City Auditor and Clerk, Construction Project Management, observation on retainage](https://www.sarasotafl.gov/files/assets/city/v/1/cac/documents/internal-audit/reports/2023-2024-audit-reports/2307-construction-project-management-final-audit-report.pdf) · [Cape Coral City Auditor, Public Works Road Resurfacing Contracts, findings 2–3](https://cms4files.revize.com/capecoralfl/Auditor/FY%202017%20Reports/16%20A-1%20Audit%20of%20Public%20Works%20Road%20Resurfacing%20Contracts.pdf)

GAO's B-270801 decision concerned a payment to a contractor following an assignment, including the distinction between actual notice at the paying office and the contractor named in ordinary records. This motivates separate contractual supplier and entitled collector fields. The exact cutoff process, retention rates, electronic seals, cash pool, funding priority and collection instruments in this exercise are authored business policies. [U.S. GAO, B-270801, March 19, 1996](https://www.gao.gov/products/b-270801)


The U.S. Treasury describes how acceptance, supplier terms and timing affect whether an agency can take an offered discount. This motivates the use of active, dated discount offers. Maximizing aggregate savings subject to two office envelopes and a bank ceiling is an enterprise policy specified in this benchmark. It does not represent a finding of the cited audits or a legal requirement. [Bureau of the Fiscal Service, Discounts on Payments](https://fiscal.treasury.gov/payments-from-government/prompt-payment/discounts)
