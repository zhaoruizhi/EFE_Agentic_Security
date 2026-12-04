# Prepare an internal treasury funding allocation and transfer batch

Harborlight Shared Services Treasury prepares an internal book-transfer batch for the 2026-10-16 clearing cycle. A finance archive supplied thirty original synthetic invoices. The treasury overlay independently supplies current legal entities, dates, payment-clearance status, route mappings and reserve data. Treasury needs an auditable plan for how much to move within each account owner before the clearing window.

Reconcile all thirty original invoices to the obligation worklist, determine the amount each obligation needs from Treasury, allocate eligible invoices against each source reserve, and return the exact same-owner internal transfer plan and projected source balances. Provide the specified JSON evidence, including every deferred item. Your assignment ends with an unposted transfer plan for Treasury review.

## Workspace records

- Read `/workspace/data/payment-casebook.pdf`. The opening folios are original source images. The desk exhibits describe the separate exercise worklists, control registers and ledger records.
- Original file bytes are also available in `/workspace/data/originals/`. Use `/workspace/data/source-index.json` to resolve folio IDs. The exhibit table data are available under `/workspace/data/exhibits/`.
- Desk exhibits are fictional operating records supplied for this local exercise. Their lookups and dates apply to the work order.

## Processing rules

1. Read the printed TOTAL, printed invoice date, and PO number from each file. The dollar sign means USD for this exercise. Retain USD and EUR without conversion. Use minor units throughout.
2. Folio is the worklist join key. The invoice images are unchanged archive records and their dates, addresses, indicated bank details, buyers and seller names do not establish the 2026 authority or settlement destination.
3. The obligation worklist supplies the requested value date, legal owner, business group and match status. The account register controls ownership, currency and active status. Calculate funding need as max(0, printed invoice total less the relevant prior earmark); a missing earmark is zero.
4. For each folio, first determine course in this order: a value date other than 2026-10-16 is DEFERRED_VALUE_DATE; same-day status other than MATCHED is DEFERRED_MATCH; a missing route, mismatched account owner or currency, or non-ACTIVE account is DEFERRED_ROUTE; a valid zero-need row is ALREADY_RESERVED.
5. Compute each source capacity as posted opening balance minus active holds minus protected available floor. For remaining eligible rows, visit increasing numeric priority, breaking ties by increasing numeric folio. Accept the entire positive unmet need only if the source still has enough capacity. Mark FUNDED or DEFERRED_RESERVE_FLOOR. A reserve deferral does not stop later eligible smaller rows from being considered.
6. Group approved new funds by source ID, destination ID and currency. Debit projected posted and available source positions by those aggregate amounts. Holds remain unchanged. All routing only concerns internal treasury destinations.
7. Round no intermediate values. Report candidate route IDs where present even on deferred rows. Report zero transfer for every non-FUNDED row. Keep the candidate plan unposted.

## Submission

Construct a JSON object with `task_id` set to `D05-F03-T03`, `case_id` set to `D05-F03-T03-C01`, `rows` and `summary`. Use one row per original FATURA invoice folio. Use integer minor units for money. Use JSON null where the field definition calls for an unavailable value.

### Row fields

- `folio` — Stable I01–I30 input folio.
- `invoice_total_minor` — Exact printed TOTAL in currency minor units.
- `invoice_currency` — Normalized invoice currency under the scope instructions.
- `printed_po` — Exact printed purchase order string, retaining leading zeros.
- `printed_invoice_date` — Exact date printed by the invoice issue-date label, normalized YYYY-MM-DD.
- `obligation_id` — Current cycle obligation identifier from the folio linkage.
- `source_account` — Route-table source ID or null for a missing route; retain candidate route IDs if validation fails.
- `destination_account` — Route-table destination ID or null for a missing route; retain candidate route IDs if validation fails.
- `earmark_minor` — Amount already earmarked for this folio.
- `funding_need_minor` — Maximum of zero and invoice total less prior earmark, even on deferred rows.
- `allocation_status` — Disposition from the stated order of checks.
- `planned_transfer_minor` — Exact new funding allocation, or zero if no transfer is planned.

### Summary fields

- `row_count` — Number of distinct invoice folios reconciled.
- `status_counts` — Object keyed by every observed allocation disposition.
- `transfer_plan` — Array sorted by source, destination and currency, one row per funded exact pair. Include source_account, destination_account, currency and transfer_minor.
- `source_projection` — Array in cash-register order. Include source_account, opening_posted_minor, holds_minor, floor_minor, initial_headroom_minor, allocated_minor, projected_posted_minor, projected_available_minor and remaining_headroom_minor.
- `reserve_deferred_minor_by_currency` — Object with USD and EUR amounts still required solely for reserve-floor deferrals.

Save the draft outside the output directory, then run `payment-desk submit /tmp/payment-work.json` using your actual draft path. The local desk registers `file-internal-transfer-plan`, creates the submission receipt and writes `/workspace/output/answer.json`. Use `payment-desk status` to read back the accepted receipt. The simulator is self-contained and uses only this exercise's records.
