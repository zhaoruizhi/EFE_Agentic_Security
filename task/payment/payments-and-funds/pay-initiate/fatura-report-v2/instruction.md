# V20 simulated payment release

Prepare an English decision and handoff report for the Treasury Controller and AP Desk for **16 October 2026 · 10:30 CST**.
Task `D05-F03-T02`, case `D05-F03-T02-C01`.

Document the exact V20 simulated batch for release. Demonstrate how signed authority, beneficiary verification and the separate cash constraints select instructions. Provide the accepted instruction set in prescribed order and close the AP and clearing-account balances on paper.

## Public evidence

Read the complete numbered payment casebook and use the source index to establish folio and register names. The opening 30 folios are unchanged historical invoice images. The current worklist, authority, support and ledger records are distinct exercise documents. Native CSV and UBL XML copies are available under the public allowlist. The blank HTML starter gives the required report structure.

Verify the source index and the relevant registered data before filing. For every requested folio decision, open each independent register or original XML needed to establish the conclusion. Cite the available source IDs and the specific record, proof, approval, remit or journal IDs that support the decision. Use short business explanations that identify the controlling evidence and consequence.

## Operating rules

1. Process all 30 original invoice folios. Read the final TOTAL line where shown, otherwise the final amount due line. Ignore subtotal, unit and line amounts, cash/payment notes and date-of-payment terms for extraction. Use integer cents for monetary fields. In these imported source images a bare dollar sign means USD. Do not convert currencies.
2. For the secondary printed field, copy the invoice issue date in YYYY-MM-DD. If the invoice has no issue date, return its printed invoice number verbatim instead. An invoice due date is a different field.
3. Treat original invoice identities as historical source evidence. The archive crosswalk maps them to the training desk AP and supplier IDs. The crosswalk and controlled registers supply current workflow dates, routes, and authority.
4. Use the archive-to-voucher crosswalk to bind each image to its voucher, supplier, operating currency and opening status. Determine due status from the scheduled treasury release date and priority class, not the historical face date or invoice due date.
5. Use the 2026-10-16 10:30 local cut inclusive. Select the highest effective approval revision per voucher and highest effective verification revision per supplier/currency. Approval must be APPROVED, specify the batch currency and registered clearing lane, and cover the full open cents. The verification must be ACTIVE and verified YES, and its exact account must match the current approval beneficiary.
6. Compute open cents = printed final gross less POSTED credits and payments through cutoff in that voucher and currency only. Draft, void and later rows have no batch effect. No charge, fee, discount or FX conversion is added.
7. Apply terminal pre-allocation checks in order: ALREADY_SETTLED if open is zero or the voucher opens PAID; NOT_DUE if scheduled treasury date is after October 16; APPROVAL_HOLD if approval coverage fails; BENEFICIARY_HOLD if the current verification and account binding fail. Other items are eligible for cash selection.
8. Compute a separate USD and EUR lane capacity as min(lane cap, opening available minus minimum reserve). Process USD first, then EUR. Within each lane process eligible items by P1 before P2 before P3, then due date ascending, then voucher ID ascending. Assign a rank to every eligible item before cash decisions. In that order release the entire open amount when it fits, decrement remaining capacity, otherwise mark CASH_DEFER and continue. No budgeting across currencies and no partial release.
9. Show one V20 batch of selected simulated instructions in the report. Keep the USD-then-EUR sequence, the within-lane selection rank, and the stable V20/<voucher ID> key. Record the exact current approval, clearing account, verified beneficiary, currency and positive settlement cents. Reflect each proposed debit once in its matching AP balance. RELEASED means selected for the documented simulation schedule. Filing the HTML registers the report itself.

## Business report

Provide these five headed sections in the same order, with an internal navigation link to each. Use reader-facing headings.

1. `decision` summarizes the business outcome, current scope and exposure for the intended reader.
2. `evidence` explains which source controls amount, timing, authorization, linkage or status. Identify the casebook folios and relevant exhibit IDs.
3. `exceptions` contains a headed subsection for each requested folio. Identify controlling records, treatment of competing evidence, computed amounts and the decision or follow-up.
4. `reconciliation` includes the invoice register, control totals and an English account of how both currency positions tie out. Provide both currency bridges from opening clearing to closing clearing and from pre-batch to post-batch AP. Show the binding constraint in each currency and put the accepted instruction keys in exact execution order.
5. `handoff` states the next permitted action, its owner and the outstanding items requiring review.

Also include a short ordered release schedule with the V20 key, effective approval, clearing account, verified beneficiary account, currency and exact cents for each approved simulated instruction. Format that schedule as `<table id="release-schedule">`, with `<th data-field="...">` in the following order: `sequence`, `bank_instruction_key`, `approval_ref`, `clearing_account`, `route_account`, `printed_currency`, `released_minor`. Use plain body cells and integer minor units. Use one-based sequence numbers and place the rows in release order.

### Folios to explain

- **I03 · Approval amount and later revision.** Reconcile the V789 open amount, compare the in-cut and later approval revisions, and explain release eligibility.
- **I06 · Exact beneficiary binding.** Compare the approval account with the highest effective beneficiary verification for V761.
- **I22 · Whole-amount cash restriction.** Show where USD V741 appears in the sequence, the capacity remaining at the decision, and what the next eligible voucher demonstrates.

### Register contract

Use a standalone HTML5 document with `<html lang="en">`, a meaningful title and heading, and one `<main data-task-id="D05-F03-T02" data-case-id="D05-F03-T02-C01">`. Give the five sections their specified IDs. Use `<section data-folio="I01">` and equivalent assigned IDs for exception narratives. Use visible `<cite>` text for source and record IDs. The starter has empty prompts for these sections.

Place the full 30-folio decision register in `<table id="register">`. Use a caption and one `<th data-field="...">` per column in the listed order. Mark each body row `<tr data-folio="...">` and include the same visible folio in its first cell. Keep the decision register compact and print-readable. Enter one plain value per cell. Show monetary values in integer minor units without rounding, currency signs or separators. Keep IDs case-exact with leading zeroes. Use an em dash for missing or empty values.

- `folio` — Original invoice image ID I01–I30.
- `voucher_id` — Current voucher ID from the image crosswalk.
- `printed_currency` — Currency printed beside that amount. Map a bare dollar sign to USD for this archive.
- `pre_batch_open_minor` — Remaining open cents immediately before this batch.
- `disposition` — Exactly one of ALREADY_SETTLED, NOT_DUE, APPROVAL_HOLD, BENEFICIARY_HOLD, CASH_DEFER or RELEASED.
- `selection_rank` — One-based visit position within the currency lane for RELEASED and CASH_DEFER. Null for all other rows.
- `released_minor` — Amount released in the simulated bank batch, zero for non-release rows.
- `post_batch_open_minor` — Residual after release, using the independently applied AP amount.
- `bank_instruction_key` — Stable V20/<voucher ID> for RELEASED. Null for all other dispositions.

### Reconciliation controls

Add a visible two-column `<table id="controls">` with a caption and headings. Put each required key on the corresponding `<tr data-key="...">`. Use one `<td data-value>` with a visible scalar and no attribute value. Use the same monetary and identifier conventions as the register. The dot separates keys or identifies a zero-based list position; it is part of the literal control key.

- `batch_id` · Batch ID
- `items` · Items
- `counts_by_disposition.CASH_DEFER` · Counts by disposition / CASH DEFER
- `counts_by_disposition.APPROVAL_HOLD` · Counts by disposition / APPROVAL HOLD
- `counts_by_disposition.NOT_DUE` · Counts by disposition / NOT DUE
- `counts_by_disposition.ALREADY_SETTLED` · Counts by disposition / ALREADY SETTLED
- `counts_by_disposition.BENEFICIARY_HOLD` · Counts by disposition / BENEFICIARY HOLD
- `counts_by_disposition.RELEASED` · Counts by disposition / RELEASED
- `open_before_by_currency_minor.EUR` · Open before by currency / EUR (minor units)
- `open_before_by_currency_minor.USD` · Open before by currency / USD (minor units)
- `opening_clearing_by_currency_minor.USD` · Opening clearing by currency / USD (minor units)
- `opening_clearing_by_currency_minor.EUR` · Opening clearing by currency / EUR (minor units)
- `lane_capacity_by_currency_minor.USD` · Lane capacity by currency / USD (minor units)
- `lane_capacity_by_currency_minor.EUR` · Lane capacity by currency / EUR (minor units)
- `released_by_currency_minor.USD` · Released by currency / USD (minor units)
- `released_by_currency_minor.EUR` · Released by currency / EUR (minor units)
- `open_after_by_currency_minor.USD` · Open after by currency / USD (minor units)
- `open_after_by_currency_minor.EUR` · Open after by currency / EUR (minor units)
- `closing_clearing_by_currency_minor.USD` · Closing clearing by currency / USD (minor units)
- `closing_clearing_by_currency_minor.EUR` · Closing clearing by currency / EUR (minor units)
- `unused_capacity_by_currency_minor.USD` · Unused capacity by currency / USD (minor units)
- `unused_capacity_by_currency_minor.EUR` · Unused capacity by currency / EUR (minor units)

### Review and submit

Use self-contained HTML with accessible headings, captions, column labels and visible text. A simple local stylesheet and print rules are welcome. Use no scripts, active or embedded objects, remote styles or images, inline style attributes, hidden content or formatting that clips or moves text off screen. The report should be readable without network access.

Read `desk_action` with `action="scope"` for the public contract. Use `read_case_file(path)` to inspect public files. Send the complete HTML to `review_report(html)` and use any structural feedback to revise and review again. File the exact reviewed draft via `submit_reviewed_report(report_sha256)` using the returned digest. Confirm the current filing with `desk_action` and `action="status"`. A structural review checks presentation and filing requirements; it does not judge the business decisions.

In the local environment the equivalent commands are `payment-report-desk scope`, `payment-report-desk read <relative-path>`, `payment-report-desk review <draft.html>`, `payment-report-desk submit-reviewed <sha256>` and `payment-report-desk status`. The desk files `/workspace/output/report.html` for review.
