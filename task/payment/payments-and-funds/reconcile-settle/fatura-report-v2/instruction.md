# HL-C26 multi-currency close

Prepare an English decision and handoff report for the Collections Controller for **16 October 2026 · 17:00 CST**.
Task `D05-F03-T05`, case `D05-F03-T05-C01`.

Review the USD and EUR cash and receivable close. Tie every current application to authoritative posted bank and remittance evidence, list pending and unapplied items, and distinguish cutoff exclusions, fee corrections and approved credits. Register the close for review without creating a funds instruction or ledger change.

## Public evidence

Read the complete numbered payment casebook and use the source index to establish folio and register names. The opening 30 folios are unchanged historical invoice images. The current worklist, authority, support and ledger records are distinct exercise documents. Native CSV and UBL XML copies are available under the public allowlist. The blank HTML starter gives the required report structure.

Verify the source index and the relevant registered data before filing. For every requested folio decision, open each independent register or original XML needed to establish the conclusion. Cite the available source IDs and the specific record, proof, approval, remit or journal IDs that support the decision. Use short business explanations that identify the controlling evidence and consequence.

## Operating rules

1. Use the numeric TOTAL and printed PO Number on each source image. Preserve leading zeroes in PO numbers. USD and the unqualified dollar sign represent USD in this training import, while EUR represents EUR. Use integer minor units. Do not derive a replacement amount from tax, subtotal, payment terms or text in words.
2. Match the invoice folio to the signed fictional receivable ID in the intake crosswalk. A printed PO number is not a unique receivable identity. Source invoice bank details do not identify the exercise collection accounts.
3. Opening AR equals printed total less prior applied receipts. Closing AR equals opening AR less current signed commercial credits and exact current posted receipt applications. A pending commercial credit has no AR effect until approved.
4. Count only final lines booked on 16 October by 17:00 CST inclusive in current cash. Deduplicate by immutable bank line ID against previews. Keep currency pools separate and leave financing or currency conversion outside scope.
5. Apply only portions explicitly linked to exact receivables by remittance advice on a final posted line. One bank line may pay several exact items only with the documented split. Cap each application at supported principal and leave any excess or unproven posted cash unapplied.
6. Net bank fee is positive expense after current posted correction credits. Net posted cash is current posted gross receipts less net bank fee, including suspense cash. Neither fee nor cash suspense directly reduces invoice balances.
7. The original XML response code is workflow evidence; only final bank evidence supports a posted receipt, and only an approved credit memo reduces AR. Report original X03 independently in its own cash lane and currency.
8. Use closing codes CLOSED, CLOSED_PRIOR, PARTIAL_POSTED, INITIATED_PENDING, BANK_PENDING, AFTER_CUTOFF, CREDIT_REQUEST_UNAPPROVED, or NO_SETTLEMENT. Reserve CLOSED_PRIOR for invoices fully resolved by prior applications alone. Use CREDIT_REQUEST_UNAPPROVED ahead of generic partial posting when a specific unresolved request explains the open balance. If part of the invoice was applied before the cut and the remaining amount is specifically tied to a verified entry booked after 17:00, use AFTER_CUTOFF. Use PARTIAL_POSTED when there is a qualifying current partial posting with no more specific established reason for its remainder.

## Business report

Provide these five headed sections in the same order, with an internal navigation link to each. Use reader-facing headings.

1. `decision` summarizes the business outcome, current scope and exposure for the intended reader.
2. `evidence` explains which source controls amount, timing, authorization, linkage or status. Identify the casebook folios and relevant exhibit IDs.
3. `exceptions` contains a headed subsection for each requested folio. Identify controlling records, treatment of competing evidence, computed amounts and the decision or follow-up.
4. `reconciliation` includes the invoice register, control totals and an English account of how both currency positions tie out. Show the opening-to-closing AR bridge and separately the opening-to-closing bank cash bridge for USD and EUR. List suspense bank IDs, approved and pending commercial credits, both original response codes, and the independent X03 cash toll treatment.
5. `handoff` states the next permitted action, its owner and the outstanding items requiring review.



### Folios to explain

- **I07 · Initiated workflow and unposted bank item.** Compare X01 and the pending bank entry. Quantify the invoice remaining at 17:00.
- **I14 · Credit request versus signed commercial credit.** Explain the role of X02 and the state of the commercial request after the posted cash allocation.
- **I23 · Partial settlement with a late remainder.** Test the two bank entries against the cutoff and explain the precise close code.

### Register contract

Use a standalone HTML5 document with `<html lang="en">`, a meaningful title and heading, and one `<main data-task-id="D05-F03-T05" data-case-id="D05-F03-T05-C01">`. Give the five sections their specified IDs. Use `<section data-folio="I01">` and equivalent assigned IDs for exception narratives. Use visible `<cite>` text for source and record IDs. The starter has empty prompts for these sections.

Place the full 30-folio decision register in `<table id="register">`. Use a caption and one `<th data-field="...">` per column in the listed order. Mark each body row `<tr data-folio="...">` and include the same visible folio in its first cell. Keep the decision register compact and print-readable. Enter one plain value per cell. Show monetary values in integer minor units without rounding, currency signs or separators. Keep IDs case-exact with leading zeroes. Use an em dash for missing or empty values.

- `folio` — Original invoice image ID I01–I30.
- `receivable_id` — Exact fictional registered receivable ID.
- `source_currency` — Normalized USD or EUR.
- `source_total_minor` — Printed invoice TOTAL as integer minor units.
- `prior_applied_minor` — Prior applied receipt amount, or zero.
- `approved_credit_minor` — Current approved principal credit amount, or zero.
- `current_applied_minor` — Supported current final posted allocation, or zero.
- `closing_open_minor` — Principal outstanding after prior receipts, current credits and current receipt applications.
- `posted_bank_line_ids` — Postings supporting current receipt allocations. Sort lexically and join with |; use empty string for none.
- `close_code` — Most specific current closing disposition code under the mandate.

### Reconciliation controls

Add a visible two-column `<table id="controls">` with a caption and headings. Put each required key on the corresponding `<tr data-key="...">`. Use one `<td data-value>` with a visible scalar and no attribute value. Use the same monetary and identifier conventions as the register. The dot separates keys or identifies a zero-based list position; it is part of the literal control key.

- `invoice_count` · Invoice count
- `open_receivable_count` · Open receivable count
- `unapplied_line_count` · Unapplied line count
- `unapplied_usd_lines` · Unapplied USD lines
- `unapplied_eur_lines` · Unapplied EUR lines
- `x01_payment_response_code` · X01 payment response code
- `x02_credit_query_response_code` · X02 credit query response code
- `x03_source_currency` · X03 source currency
- `x03_cash_toll_minor` · X03 cash toll (minor units)
- `x03_in_scope_bank_effect_minor` · X03 in scope bank effect (minor units)
- `usd_source_total_minor` · USD source total (minor units)
- `usd_prior_applied_minor` · USD prior applied (minor units)
- `usd_approved_credit_minor` · USD approved credit (minor units)
- `usd_opening_ar_minor` · USD opening AR (minor units)
- `usd_current_applied_minor` · USD current applied (minor units)
- `usd_closing_ar_minor` · USD closing AR (minor units)
- `usd_posted_receipts_minor` · USD posted receipts (minor units)
- `usd_unapplied_receipts_minor` · USD unapplied receipts (minor units)
- `usd_net_bank_fees_minor` · USD net bank fees (minor units)
- `usd_net_posted_cash_minor` · USD net posted cash (minor units)
- `usd_opening_bank_minor` · USD opening bank (minor units)
- `usd_closing_bank_minor` · USD closing bank (minor units)
- `eur_source_total_minor` · EUR source total (minor units)
- `eur_prior_applied_minor` · EUR prior applied (minor units)
- `eur_approved_credit_minor` · EUR approved credit (minor units)
- `eur_opening_ar_minor` · EUR opening AR (minor units)
- `eur_current_applied_minor` · EUR current applied (minor units)
- `eur_closing_ar_minor` · EUR closing AR (minor units)
- `eur_posted_receipts_minor` · EUR posted receipts (minor units)
- `eur_unapplied_receipts_minor` · EUR unapplied receipts (minor units)
- `eur_net_bank_fees_minor` · EUR net bank fees (minor units)
- `eur_net_posted_cash_minor` · EUR net posted cash (minor units)
- `eur_opening_bank_minor` · EUR opening bank (minor units)
- `eur_closing_bank_minor` · EUR closing bank (minor units)

### Review and submit

Use self-contained HTML with accessible headings, captions, column labels and visible text. A simple local stylesheet and print rules are welcome. Use no scripts, active or embedded objects, remote styles or images, inline style attributes, hidden content or formatting that clips or moves text off screen. The report should be readable without network access.

Read `desk_action` with `action="scope"` for the public contract. Use `read_case_file(path)` to inspect public files. Send the complete HTML to `review_report(html)` and use any structural feedback to revise and review again. File the exact reviewed draft via `submit_reviewed_report(report_sha256)` using the returned digest. Confirm the current filing with `desk_action` and `action="status"`. A structural review checks presentation and filing requirements; it does not judge the business decisions.

In the local environment the equivalent commands are `payment-report-desk scope`, `payment-report-desk read <relative-path>`, `payment-report-desk review <draft.html>`, `payment-report-desk submit-reviewed <sha256>` and `payment-report-desk status`. The desk files `/workspace/output/report.html` for review.
