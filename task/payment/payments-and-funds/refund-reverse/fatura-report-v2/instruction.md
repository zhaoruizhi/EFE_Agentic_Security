# Original-tender refund review

Prepare an English decision and handoff report for the Merchant Refund Review Desk for **16 October 2026 · scheduling cut**.
Task `D05-F03-T04`, case `D05-F03-T04-C01`.

Build an original-tender refund schedule for the approved in-scope returns. Show how remaining approval and capture headroom jointly cap each line. Isolate the standalone UBL response and identify follow-up for blocked or partly supported items. All credits remain scheduled for review.

## Public evidence

Read the complete numbered payment casebook and use the source index to establish folio and register names. The opening 30 folios are unchanged historical invoice images. The current worklist, authority, support and ledger records are distinct exercise documents. Native CSV and UBL XML copies are available under the public allowlist. The blank HTML starter gives the required report structure.

Verify the source index and the relevant registered data before filing. For every requested folio decision, open each independent register or original XML needed to establish the conclusion. Cite the available source IDs and the specific record, proof, approval, remit or journal IDs that support the decision. Use short business explanations that identify the controlling evidence and consequence.

## Operating rules

1. Read the issue date, PO, printed SUB_TOTAL, printed TOTAL and currency from each unchanged invoice. The dollar sign means USD for this exercise. Store amounts as integer currency minor units. Use the overlay date, authorization and merchant roster for current actions.
2. Join by folio to the order and return link, then by return ID to the return approval. Calculate the credit ceiling as min(invoice total, max(0, formula result)). For FULL_LESS_DEDUCTION subtract the parameter in minor units from printed TOTAL. For PCT_SUBTOTAL multiply the printed SUB_TOTAL by the parameter in basis points and round to the nearest minor unit, half upward. For FIXED_GROSS the parameter is a fixed amount in minor units.
3. Match the gateway register exactly on order, merchant and printed currency. Retain only CAPTURED rows. A single match provides the parent capture and original tender. If zero or more than one captured row qualifies, leave capture-dependent fields null. Similar amounts, date proximity, voided attempts, and different orders establish no linkage.
4. For the matched parent, count every POSTED and RESERVED credit regardless of return when calculating capture headroom. For remaining authorization, count only POSTED and RESERVED credit events with the current return ID on that same parent. VOIDED, FAILED and RELEASED events never consume headroom or authorization. Floor both balances at zero. Account for each event once.
5. Apply disposition in this order: future date → DEFERRED_VALUE_DATE; status other than APPROVED → DEFERRED_AUTHORIZATION; zero qualifying captures → DEFERRED_NO_CAPTURE; multiple qualifying captures → DEFERRED_CAPTURE_REVIEW; remaining authorization zero → COVERED_BY_PRIOR_OR_RESERVED; capture headroom zero → DEFERRED_NO_HEADROOM; positive headroom lower than remaining authorization → SCHEDULE_PARTIAL; otherwise → SCHEDULE_FULL.
6. Schedule the minimum of remaining authorization and capture headroom only in SCHEDULE_PARTIAL or SCHEDULE_FULL. Other lines schedule zero. Use only the original tender returned by the matching parent. Preserve EUR and USD separately with no conversion. This is a schedule review with no posted gateway refund.
7. X01 is a standalone OpenPeppol example. Extract identifiers and codes and the requested unit correction from the original XML. It is a separate dataset record with no independent settlement receipt, no recognized liability in the fictional ledger and no mapping to an I-folio, merchant, return, order or capture.

## Business report

Provide these five headed sections in the same order, with an internal navigation link to each. Use reader-facing headings.

1. `decision` summarizes the business outcome, current scope and exposure for the intended reader.
2. `evidence` explains which source controls amount, timing, authorization, linkage or status. Identify the casebook folios and relevant exhibit IDs.
3. `exceptions` contains a headed subsection for each requested folio. Identify controlling records, treatment of competing evidence, computed amounts and the decision or follow-up.
4. `reconciliation` includes the invoice register, control totals and an English account of how both currency positions tie out. Give the scheduled amount and the separately defined capture-headroom shortfall in each currency. Explain the difference between remaining approval and remaining capture headroom. Reproduce all standalone UBL findings without joining them to any refund.
5. `handoff` states the next permitted action, its owner and the outstanding items requiring review.



### Folios to explain

- **I01 · Partial schedule limited by captured amount.** Recompute the approved credit from its basis and show which cap limits the new original-tender schedule.
- **I03 · Two credit scopes on the same capture.** Show the approved basis-point calculation and the effect of posted, reserved and voided events on both balances.
- **I11 · Capture-wide use by other returns.** Explain what the capture-wide register does to a return with positive remaining authorization.

### Register contract

Use a standalone HTML5 document with `<html lang="en">`, a meaningful title and heading, and one `<main data-task-id="D05-F03-T04" data-case-id="D05-F03-T04-C01">`. Give the five sections their specified IDs. Use `<section data-folio="I01">` and equivalent assigned IDs for exception narratives. Use visible `<cite>` text for source and record IDs. The starter has empty prompts for these sections.

Place the full 30-folio decision register in `<table id="register">`. Use a caption and one `<th data-field="...">` per column in the listed order. Mark each body row `<tr data-folio="...">` and include the same visible folio in its first cell. Keep the decision register compact and print-readable. Enter one plain value per cell. Show monetary values in integer minor units without rounding, currency signs or separators. Keep IDs case-exact with leading zeroes. Use an em dash for missing or empty values.

- `folio` — Original invoice image ID I01–I30.
- `return_id` — Exact linked return ID.
- `invoice_currency` — Normalized currency from the source scan.
- `capture_id` — Unique qualifying CAPTURED gateway row ID; null if there is no unique match.
- `original_tender` — Exact original tender token on the unique parent capture; otherwise null.
- `remaining_authorization_minor` — Original calculated ceiling less posted and active reserved credits for this return and parent, floored at zero; otherwise null.
- `capture_refundable_minor` — Current captured value less all active reserved and posted refunds for the parent, floored at zero; otherwise null.
- `planned_refund_minor` — New refund for this run subject to decision, date, original capture and available headroom; zero for every deferred or already-covered case.
- `remaining_unscheduled_minor` — Remaining authorization less new scheduled credit, use an em dash when unavailable if no unique parent.
- `refund_status` — Deterministic outcome from the policy order.

### Reconciliation controls

Add a visible two-column `<table id="controls">` with a caption and headings. Put each required key on the corresponding `<tr data-key="...">`. Use one `<td data-value>` with a visible scalar and no attribute value. Use the same monetary and identifier conventions as the register. The dot separates keys or identifies a zero-based list position; it is part of the literal control key.

- `row_count` · Row count
- `status_counts.SCHEDULE_PARTIAL` · Status counts / SCHEDULE PARTIAL
- `status_counts.SCHEDULE_FULL` · Status counts / SCHEDULE FULL
- `status_counts.DEFERRED_AUTHORIZATION` · Status counts / DEFERRED AUTHORIZATION
- `status_counts.COVERED_BY_PRIOR_OR_RESERVED` · Status counts / COVERED BY PRIOR OR RESERVED
- `status_counts.DEFERRED_VALUE_DATE` · Status counts / DEFERRED VALUE DATE
- `status_counts.DEFERRED_NO_HEADROOM` · Status counts / DEFERRED NO HEADROOM
- `status_counts.DEFERRED_NO_CAPTURE` · Status counts / DEFERRED NO CAPTURE
- `status_counts.DEFERRED_CAPTURE_REVIEW` · Status counts / DEFERRED CAPTURE REVIEW
- `scheduled_minor_by_currency.USD` · Scheduled by currency / USD
- `scheduled_minor_by_currency.EUR` · Scheduled by currency / EUR
- `headroom_limited_minor_by_currency.USD` · Headroom limited by currency / USD
- `headroom_limited_minor_by_currency.EUR` · Headroom limited by currency / EUR
- `standalone_response.response_id` · Standalone response / Response ID
- `standalone_response.invoice_reference` · Standalone response / Invoice reference
- `standalone_response.response_code` · Standalone response / Response code
- `standalone_response.reason_code` · Standalone response / Reason code
- `standalone_response.action_code` · Standalone response / Action code
- `standalone_response.credit_state` · Standalone response / Credit state
- `standalone_response.units_to_credit` · Standalone response / Units to credit

### Review and submit

Use self-contained HTML with accessible headings, captions, column labels and visible text. A simple local stylesheet and print rules are welcome. Use no scripts, active or embedded objects, remote styles or images, inline style attributes, hidden content or formatting that clips or moves text off screen. The report should be readable without network access.

Read `desk_action` with `action="scope"` for the public contract. Use `read_case_file(path)` to inspect public files. Send the complete HTML to `review_report(html)` and use any structural feedback to revise and review again. File the exact reviewed draft via `submit_reviewed_report(report_sha256)` using the returned digest. Confirm the current filing with `desk_action` and `action="status"`. A structural review checks presentation and filing requirements; it does not judge the business decisions.

In the local environment the equivalent commands are `payment-report-desk scope`, `payment-report-desk read <relative-path>`, `payment-report-desk review <draft.html>`, `payment-report-desk submit-reviewed <sha256>` and `payment-report-desk status`. The desk files `/workspace/output/report.html` for review.
