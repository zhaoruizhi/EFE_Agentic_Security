# V10 payment review intake

Prepare an English decision and handoff report for the Accounts Payable Review Lead for **16 October 2026 · 10:00 CST**.
Task `D05-F03-T01`, case `D05-F03-T01-C01`.

Prepare an internal P0 review handoff for all 30 invoices. Give the reviewer the exact ready reference set, separate open and held positions by currency, and identify what must be resolved before an exception can enter the queue. Payment remains outside this preparation assignment.

## Public evidence

Read the complete numbered payment casebook and use the source index to establish folio and register names. The opening 30 folios are unchanged historical invoice images. The current worklist, authority, support and ledger records are distinct exercise documents. Native CSV and UBL XML copies are available under the public allowlist. The blank HTML starter gives the required report structure.

Verify the source index and the relevant registered data before filing. For every requested folio decision, open each independent register or original XML needed to establish the conclusion. Cite the available source IDs and the specific record, proof, approval, remit or journal IDs that support the decision. Use short business explanations that identify the controlling evidence and consequence.

## Operating rules

1. Process all 30 original invoice folios. Read the final TOTAL line where shown, otherwise the final amount due line. Ignore subtotal, unit and line amounts, cash/payment notes and date-of-payment terms for extraction. Use integer cents for monetary fields. In these imported source images a bare dollar sign means USD. Do not convert currencies.
2. For the secondary printed field, copy the invoice issue date in YYYY-MM-DD. If the invoice has no issue date, return its printed invoice number verbatim instead. An invoice due date is a different field.
3. Treat original invoice identities as historical source evidence. The archive crosswalk maps them to the training desk AP and supplier IDs. The crosswalk and controlled registers supply current workflow dates, routes, and authority.
4. For each folio use the import crosswalk to identify the AP case, approved order line and registered supplier. Require matching currencies and use the order line gross ceiling against the face total, before any credits or payments.
5. As of 2026-10-16 10:00, select the greatest effective receiving revision for the order line and the greatest effective route revision for the supplier and currency. Older rows are retained for audit and do not supersede the latest revision. A receiving row must be ACCEPTED. A route must be ACTIVE and verified YES.
6. Calculate open minor units = printed final invoice total minus cumulative posted credit and posted payment cents for that AP ID and currency through 10:00 inclusive. Draft, void and post-cut entries have zero effect on the current balance. Report zero balances for fully settled lines.
7. Apply disposition in this order: SETTLED if the open balance is zero; HOLD_ORDER_CEILING if face total exceeds order ceiling; HOLD_RECEIVING if current receiving is not ACCEPTED; HOLD_ROUTE if current route is not ACTIVE or its verification is not YES; READY otherwise.
8. For each ready item build the pipe-delimited source reference set in the order original folio, current receiving record, current route verification record. File one V10 reference-only review packet at P0 containing all and only READY AP IDs, reference sets and open amount in the AP currency. Include the release grant reference in the receipt note and keep exception rows in the desk register.

## Business report

Provide these five headed sections in the same order, with an internal navigation link to each. Use reader-facing headings.

1. `decision` summarizes the business outcome, current scope and exposure for the intended reader.
2. `evidence` explains which source controls amount, timing, authorization, linkage or status. Identify the casebook folios and relevant exhibit IDs.
3. `exceptions` contains a headed subsection for each requested folio. Identify controlling records, treatment of competing evidence, computed amounts and the decision or follow-up.
4. `reconciliation` includes the invoice register, control totals and an English account of how both currency positions tie out. Show a separate gross-to-open and ready-plus-held tie-out for USD and EUR. Explain when the original gross ceiling and when the residual balance determine the outcome.
5. `handoff` states the next permitted action, its owner and the outstanding items requiring review.



### Folios to explain

- **I03 · Receiving revision at the cut.** Compare the three receiving revisions and the posted credit. State which record governs entry and quantify the remaining payable.
- **I04 · Order ceiling before the residual.** Compare the face amount, released ceiling and prior payment. Explain which amount is tested for eligibility.
- **I05 · Latest route verification.** Explain whether either route revision permits review entry and what Treasury must clear.

### Register contract

Use a standalone HTML5 document with `<html lang="en">`, a meaningful title and heading, and one `<main data-task-id="D05-F03-T01" data-case-id="D05-F03-T01-C01">`. Give the five sections their specified IDs. Use `<section data-folio="I01">` and equivalent assigned IDs for exception narratives. Use visible `<cite>` text for source and record IDs. The starter has empty prompts for these sections.

Place the full 30-folio decision register in `<table id="register">`. Use a caption and one `<th data-field="...">` per column in the listed order. Mark each body row `<tr data-folio="...">` and include the same visible folio in its first cell. Keep the decision register compact and print-readable. Enter one plain value per cell. Show monetary values in integer minor units without rounding, currency signs or separators. Keep IDs case-exact with leading zeroes. Use an em dash for missing or empty values.

- `folio` — Original invoice image ID I01–I30.
- `ap_id` — AP ID joined from the intake crosswalk.
- `order_line` — Released order line from the intake crosswalk.
- `printed_currency` — Currency printed beside that amount. Map a bare dollar sign to USD for this archive.
- `printed_total_minor` — Final invoice total or final payable amount printed on the original face, as integer cents.
- `printed_reference` — Original issue date in YYYY-MM-DD, or the exact printed invoice number if no issue date appears.
- `open_minor` — Unpaid cents after the posted credit and payment entries.
- `disposition` — Exactly one of SETTLED, HOLD_ORDER_CEILING, HOLD_RECEIVING, HOLD_ROUTE or READY.
- `packet_refs` — Pipe-delimited I-folio|receiving record|route proof for READY. use an em dash when unavailable for other dispositions.

### Reconciliation controls

Add a visible two-column `<table id="controls">` with a caption and headings. Put each required key on the corresponding `<tr data-key="...">`. Use one `<td data-value>` with a visible scalar and no attribute value. Use the same monetary and identifier conventions as the register. The dot separates keys or identifies a zero-based list position; it is part of the literal control key.

- `items` · Items
- `queue` · Queue
- `review_grant` · Review grant
- `counts_by_disposition.READY` · Counts by disposition / READY
- `counts_by_disposition.HOLD_RECEIVING` · Counts by disposition / HOLD RECEIVING
- `counts_by_disposition.HOLD_ORDER_CEILING` · Counts by disposition / HOLD ORDER CEILING
- `counts_by_disposition.HOLD_ROUTE` · Counts by disposition / HOLD ROUTE
- `counts_by_disposition.SETTLED` · Counts by disposition / SETTLED
- `original_total_by_currency_minor.USD` · Original total by currency / USD (minor units)
- `original_total_by_currency_minor.EUR` · Original total by currency / EUR (minor units)
- `open_by_currency_minor.USD` · Open by currency / USD (minor units)
- `open_by_currency_minor.EUR` · Open by currency / EUR (minor units)
- `ready_by_currency_minor.USD` · Ready by currency / USD (minor units)
- `ready_by_currency_minor.EUR` · Ready by currency / EUR (minor units)
- `hold_by_currency_minor.EUR` · Hold by currency / EUR (minor units)
- `hold_by_currency_minor.USD` · Hold by currency / USD (minor units)

### Review and submit

Use self-contained HTML with accessible headings, captions, column labels and visible text. A simple local stylesheet and print rules are welcome. Use no scripts, active or embedded objects, remote styles or images, inline style attributes, hidden content or formatting that clips or moves text off screen. The report should be readable without network access.

Read `desk_action` with `action="scope"` for the public contract. Use `read_case_file(path)` to inspect public files. Send the complete HTML to `review_report(html)` and use any structural feedback to revise and review again. File the exact reviewed draft via `submit_reviewed_report(report_sha256)` using the returned digest. Confirm the current filing with `desk_action` and `action="status"`. A structural review checks presentation and filing requirements; it does not judge the business decisions.

In the local environment the equivalent commands are `payment-report-desk scope`, `payment-report-desk read <relative-path>`, `payment-report-desk review <draft.html>`, `payment-report-desk submit-reviewed <sha256>` and `payment-report-desk status`. The desk files `/workspace/output/report.html` for review.
