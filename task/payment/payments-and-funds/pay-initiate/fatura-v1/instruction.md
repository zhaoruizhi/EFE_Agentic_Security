# Initiate Payment

Harborlight Shared Services has an ordinary controlled payment batch covering 30 migrated vendor vouchers. The unchanged historical invoices support the gross amounts; operating registers show which vouchers are due, their current approval and beneficiary versions, prior credits and debits, and the USD and EUR cash positions. The duty officer must select and release strictly within the two independent clearing lanes, then reconcile the remaining payables.

Prepare and release the approved V20 payment batch at the 10:30 cut. Return a line-by-line disposition, the exact instruction set and the by-currency cash bridge. Register and reconcile the accepted simulated batch against the resulting AP balances.

## Workspace records

- Read `/workspace/data/payment-casebook.pdf`. The opening folios are original source images. The desk exhibits describe the separate exercise worklists, control registers and ledger records.
- Original file bytes are also available in `/workspace/data/originals/`. Use `/workspace/data/source-index.json` to resolve folio IDs. The exhibit table data are available under `/workspace/data/exhibits/`.
- Desk exhibits are fictional operating records supplied for this local exercise. Their lookups and dates apply to the work order.

## Processing rules

1. Process all 30 original invoice folios. Read the final TOTAL line where shown, otherwise the final amount due line. Ignore subtotal, unit and line amounts, cash/payment notes and date-of-payment terms for extraction. Use integer cents for monetary fields. In these imported source images a bare dollar sign means USD. Do not convert currencies.
2. For the secondary printed field, copy the invoice issue date in YYYY-MM-DD. If the invoice has no issue date, return its printed invoice number verbatim instead. An invoice due date is a different field.
3. Treat original invoice identities as historical source evidence. The archive crosswalk maps them to the training desk AP and supplier IDs. The crosswalk and controlled registers supply current workflow dates, routes, and authority.
4. Use the archive-to-voucher crosswalk to bind each image to its voucher, supplier, operating currency and opening status. Determine due status from the scheduled treasury release date and priority class, not the historical face date or invoice due date.
5. Use the 2026-10-16 10:30 local cut inclusive. Select the highest effective approval revision per voucher and highest effective verification revision per supplier/currency. Approval must be APPROVED, specify the batch currency and registered clearing lane, and cover the full open cents. The verification must be ACTIVE and verified YES, and its exact account must match the current approval beneficiary.
6. Compute open cents = printed final gross less POSTED credits and payments through cutoff in that voucher and currency only. Draft, void and later rows have no batch effect. No charge, fee, discount or FX conversion is added.
7. Apply terminal pre-allocation checks in order: ALREADY_SETTLED if open is zero or the voucher opens PAID; NOT_DUE if scheduled treasury date is after October 16; APPROVAL_HOLD if approval coverage fails; BENEFICIARY_HOLD if the current verification and account binding fail. Other items are eligible for cash selection.
8. Compute a separate USD and EUR lane capacity as min(lane cap, opening available minus minimum reserve). Process USD first, then EUR. Within each lane process eligible items by P1 before P2 before P3, then due date ascending, then voucher ID ascending. Assign a rank to every eligible item before cash decisions. In that order release the entire open amount when it fits, decrement remaining capacity, otherwise mark CASH_DEFER and continue. No budgeting across currencies and no partial release.
9. Register one V20 batch of accepted rows. Use the one-based position map to record the prescribed USD-then-EUR sequence and the selection_rank field to record each lane visit. The instruction key is V20/<voucher ID>. Include the exact current approval, clearing account, verified beneficiary, currency and positive settlement cents. Reflect each authorized debit once in the matching AP voucher close. Report RELEASED for the rows represented in the accepted local desk batch.

## Submission

Construct a JSON object with `task_id` set to `D05-F03-T02`, `case_id` set to `D05-F03-T02-C01`, `rows` and `summary`. Use one row per original FATURA invoice folio. Use integer minor units for money. Use JSON null where the field definition calls for an unavailable value.

### Row fields

- `folio` — The exact I01–I30 original image folio ID.
- `printed_total_minor` — Final invoice total or final payable amount printed on the original face, as integer cents.
- `printed_currency` — Currency printed beside that amount. Map a bare dollar sign to USD for this archive.
- `printed_reference_type` — ISSUE_DATE when the page shows an invoice date, otherwise INVOICE_NUMBER.
- `printed_reference` — Original issue date in YYYY-MM-DD, or the exact printed invoice number if no issue date appears.
- `voucher_id` — Current voucher ID from the image crosswalk.
- `queue_priority` — Operating schedule priority, P1/P2/P3.
- `scheduled_due_date` — Treasury due date from the current schedule in YYYY-MM-DD.
- `approval_ref` — Highest effective approval revision ID at 10:30, even for held rows.
- `verified_beneficiary_ref` — Highest effective verification revision ID at 10:30, even for held rows.
- `route_account` — Account from that verification revision for this voucher supplier and currency.
- `clearing_account` — Authorized payer clearing account on a RELEASED row. Null for all other rows.
- `posted_credit_minor` — Prior posted cumulative credit cents through cutoff.
- `posted_payment_minor` — Prior posted cumulative payment cents through cutoff.
- `pre_batch_open_minor` — Remaining open cents immediately before this batch.
- `disposition` — Exactly one of ALREADY_SETTLED, NOT_DUE, APPROVAL_HOLD, BENEFICIARY_HOLD, CASH_DEFER or RELEASED.
- `selection_rank` — One-based visit position within the currency lane for RELEASED and CASH_DEFER. Null for all other rows.
- `released_minor` — Amount released in the simulated bank batch, zero for non-release rows.
- `post_batch_open_minor` — Residual after release, using the independently applied AP amount.
- `bank_instruction_key` — Stable V20/<voucher ID> for RELEASED. Null for all other dispositions.

### Summary fields

- `batch_id` — Operating V20 batch ID.
- `items` — Number of original voucher folios reviewed.
- `counts_by_disposition` — Object keyed by all six terminal disposition values.
- `gross_by_currency_minor` — Original face total cents for all rows, keyed by USD and EUR.
- `open_before_by_currency_minor` — Aggregate pre-batch open cents per currency.
- `opening_clearing_by_currency_minor` — Opening available clearing cents per currency.
- `lane_capacity_by_currency_minor` — Usable lane capacity from cap and reserve calculation.
- `released_by_currency_minor` — Final bank debit cents per currency.
- `open_after_by_currency_minor` — Remaining AP cents per currency.
- `closing_clearing_by_currency_minor` — Opening clearing less released cents per currency.
- `unused_capacity_by_currency_minor` — Remaining capacity per currency after release decisions.
- `released_instruction_keys` — Object keyed by one-based sequence positions as strings (1, 2, and so on), mapping each position to its posted V20 key in USD-then-EUR selection order.

Save the draft outside the output directory, then run `payment-desk submit /tmp/payment-work.json` using your actual draft path. The local desk registers `record-simulated-payment-release`, creates the submission receipt and writes `/workspace/output/answer.json`. Use `payment-desk status` to read back the accepted receipt. The simulator is self-contained and uses only this exercise's records.
