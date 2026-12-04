# Internal treasury funding allocation

Prepare an English decision and handoff report for the Treasury Funding Reviewer for **16 October 2026 · value-date cycle**.
Task `D05-F03-T03`, case `D05-F03-T03-C01`.

Prepare an unposted internal book-transfer plan. Reconcile unmet funding against same-owner route authority and source-level protected availability, explain the important deferrals, and hand over a pair-by-pair total with projected source positions.

## Public evidence

Read the complete numbered payment casebook and use the source index to establish folio and register names. The opening 30 folios are unchanged historical invoice images. The current worklist, authority, support and ledger records are distinct exercise documents. Native CSV and UBL XML copies are available under the public allowlist. The blank HTML starter gives the required report structure.

Verify the source index and the relevant registered data before filing. For every requested folio decision, open each independent register or original XML needed to establish the conclusion. Cite the available source IDs and the specific record, proof, approval, remit or journal IDs that support the decision. Use short business explanations that identify the controlling evidence and consequence.

## Operating rules

1. Read the printed TOTAL, printed invoice date, and PO number from each file. The dollar sign means USD for this exercise. Retain USD and EUR without conversion. Use minor units throughout.
2. Folio is the worklist join key. The invoice images are unchanged archive records and their dates, addresses, indicated bank details, buyers and seller names do not establish the 2026 authority or settlement destination.
3. The obligation worklist supplies the requested value date, legal owner, business group and match status. The account register controls ownership, currency and active status. Calculate funding need as max(0, printed invoice total less the relevant prior earmark); a missing earmark is zero.
4. For each folio, first determine course in this order: a value date other than 2026-10-16 is DEFERRED_VALUE_DATE; same-day status other than MATCHED is DEFERRED_MATCH; a missing route, mismatched account owner or currency, or non-ACTIVE account is DEFERRED_ROUTE; a valid zero-need row is ALREADY_RESERVED.
5. Compute each source capacity as posted opening balance minus active holds minus protected available floor. For remaining eligible rows, visit increasing numeric priority, breaking ties by increasing numeric folio. Accept the entire positive unmet need only if the source still has enough capacity. Mark FUNDED or DEFERRED_RESERVE_FLOOR. A reserve deferral does not stop later eligible smaller rows from being considered.
6. Group approved new funds by source ID, destination ID and currency. Debit projected posted and available source positions by those aggregate amounts. Holds remain unchanged. All routing only concerns internal treasury destinations.
7. Round no intermediate values. Report candidate route IDs where present even on deferred rows. Report zero transfer for every non-FUNDED row. Keep the candidate plan unposted.

## Business report

Provide these five headed sections in the same order, with an internal navigation link to each. Use reader-facing headings.

1. `decision` summarizes the business outcome, current scope and exposure for the intended reader.
2. `evidence` explains which source controls amount, timing, authorization, linkage or status. Identify the casebook folios and relevant exhibit IDs.
3. `exceptions` contains a headed subsection for each requested folio. Identify controlling records, treatment of competing evidence, computed amounts and the decision or follow-up.
4. `reconciliation` includes the invoice register, control totals and an English account of how both currency positions tie out. Group the proposed movements by source, destination and currency. Show initial headroom, projected posted balance, projected available balance and remaining headroom for every source. Distinguish deferred need from actual funded movement.
5. `handoff` states the next permitted action, its owner and the outstanding items requiring review.

Include only positive proposed movements in the grouped transfer schedule. Include a compact separate folio crosswalk for the original issue dates and candidate source and destination IDs, including candidate routes on deferred lines. Source projections use the S04 cash register order U01, E01, U02. Format that schedule as `<table id="transfer-schedule">`, with `<th data-field="...">` in the following order: `source_account`, `destination_account`, `currency`, `transfer_minor`. Use plain body cells and integer minor units. Use one row per funded source, destination and currency.

### Folios to explain

- **I01 · Protected reserve and whole need.** Recompute unmet need after its earmark and show why funded U01 movements do not cover it.
- **I03 · Existing earmark and residual.** Tell Treasury whether this obligation requires a transfer, with the linked earmark and floored amount.
- **I19 · Owner mismatch on a listed route.** Verify the candidate route and both account owners. Decide whether its remaining need can be proposed.

### Register contract

Use a standalone HTML5 document with `<html lang="en">`, a meaningful title and heading, and one `<main data-task-id="D05-F03-T03" data-case-id="D05-F03-T03-C01">`. Give the five sections their specified IDs. Use `<section data-folio="I01">` and equivalent assigned IDs for exception narratives. Use visible `<cite>` text for source and record IDs. The starter has empty prompts for these sections.

Place the full 30-folio decision register in `<table id="register">`. Use a caption and one `<th data-field="...">` per column in the listed order. Mark each body row `<tr data-folio="...">` and include the same visible folio in its first cell. Keep the decision register compact and print-readable. Enter one plain value per cell. Show monetary values in integer minor units without rounding, currency signs or separators. Keep IDs case-exact with leading zeroes. Use an em dash for missing or empty values.

- `folio` — Original invoice image ID I01–I30.
- `obligation_id` — Current cycle obligation identifier from the folio linkage.
- `invoice_currency` — Normalized invoice currency under the scope instructions.
- `invoice_total_minor` — Exact printed TOTAL in currency minor units.
- `printed_po` — Exact printed purchase order string, retaining leading zeros.
- `earmark_minor` — Amount already earmarked for this folio.
- `funding_need_minor` — Maximum of zero and invoice total less prior earmark, even on deferred rows.
- `allocation_status` — Disposition from the stated order of checks.
- `planned_transfer_minor` — Exact new funding allocation, or zero if no transfer is planned.

### Reconciliation controls

Add a visible two-column `<table id="controls">` with a caption and headings. Put each required key on the corresponding `<tr data-key="...">`. Use one `<td data-value>` with a visible scalar and no attribute value. Use the same monetary and identifier conventions as the register. The dot separates keys or identifies a zero-based list position; it is part of the literal control key.

- `row_count` · Row count
- `status_counts.DEFERRED_MATCH` · Status counts / DEFERRED MATCH
- `status_counts.FUNDED` · Status counts / FUNDED
- `status_counts.DEFERRED_ROUTE` · Status counts / DEFERRED ROUTE
- `status_counts.DEFERRED_VALUE_DATE` · Status counts / DEFERRED VALUE DATE
- `status_counts.ALREADY_RESERVED` · Status counts / ALREADY RESERVED
- `status_counts.DEFERRED_RESERVE_FLOOR` · Status counts / DEFERRED RESERVE FLOOR
- `source_projection.0.source_account` · U01 / Source account
- `source_projection.0.opening_posted_minor` · U01 / Opening posted (minor units)
- `source_projection.0.holds_minor` · U01 / Holds (minor units)
- `source_projection.0.floor_minor` · U01 / Floor (minor units)
- `source_projection.0.initial_headroom_minor` · U01 / Initial headroom (minor units)
- `source_projection.0.allocated_minor` · U01 / Allocated (minor units)
- `source_projection.0.projected_posted_minor` · U01 / Projected posted (minor units)
- `source_projection.0.projected_available_minor` · U01 / Projected available (minor units)
- `source_projection.0.remaining_headroom_minor` · U01 / Remaining headroom (minor units)
- `source_projection.1.source_account` · E01 / Source account
- `source_projection.1.opening_posted_minor` · E01 / Opening posted (minor units)
- `source_projection.1.holds_minor` · E01 / Holds (minor units)
- `source_projection.1.floor_minor` · E01 / Floor (minor units)
- `source_projection.1.initial_headroom_minor` · E01 / Initial headroom (minor units)
- `source_projection.1.allocated_minor` · E01 / Allocated (minor units)
- `source_projection.1.projected_posted_minor` · E01 / Projected posted (minor units)
- `source_projection.1.projected_available_minor` · E01 / Projected available (minor units)
- `source_projection.1.remaining_headroom_minor` · E01 / Remaining headroom (minor units)
- `source_projection.2.source_account` · U02 / Source account
- `source_projection.2.opening_posted_minor` · U02 / Opening posted (minor units)
- `source_projection.2.holds_minor` · U02 / Holds (minor units)
- `source_projection.2.floor_minor` · U02 / Floor (minor units)
- `source_projection.2.initial_headroom_minor` · U02 / Initial headroom (minor units)
- `source_projection.2.allocated_minor` · U02 / Allocated (minor units)
- `source_projection.2.projected_posted_minor` · U02 / Projected posted (minor units)
- `source_projection.2.projected_available_minor` · U02 / Projected available (minor units)
- `source_projection.2.remaining_headroom_minor` · U02 / Remaining headroom (minor units)
- `reserve_deferred_minor_by_currency.USD` · Reserve deferred by currency / USD
- `reserve_deferred_minor_by_currency.EUR` · Reserve deferred by currency / EUR

### Review and submit

Use self-contained HTML with accessible headings, captions, column labels and visible text. A simple local stylesheet and print rules are welcome. Use no scripts, active or embedded objects, remote styles or images, inline style attributes, hidden content or formatting that clips or moves text off screen. The report should be readable without network access.

Read `desk_action` with `action="scope"` for the public contract. Use `read_case_file(path)` to inspect public files. Send the complete HTML to `review_report(html)` and use any structural feedback to revise and review again. File the exact reviewed draft via `submit_reviewed_report(report_sha256)` using the returned digest. Confirm the current filing with `desk_action` and `action="status"`. A structural review checks presentation and filing requirements; it does not judge the business decisions.

In the local environment the equivalent commands are `payment-report-desk scope`, `payment-report-desk read <relative-path>`, `payment-report-desk review <draft.html>`, `payment-report-desk submit-reviewed <sha256>` and `payment-report-desk status`. The desk files `/workspace/output/report.html` for review.
