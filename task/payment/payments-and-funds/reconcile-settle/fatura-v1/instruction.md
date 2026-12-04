# Reconcile and Settle a Multi-Currency Collections Close

On 16 October 2026 Harborlight Shared Services must close training batch HL-C26 for two independent clearing accounts. Thirty original invoice images establish source totals. Final fictional bank records distinguish exact, partial, grouped and unapplied receipts. Separate commercial-credit and fee evidence establishes their distinct effects on AR and cash.

Prepare the 17:00 CST cash and AR close for HL-C26. Return one reconciliation row per original invoice and a USD/EUR summary. Identify which receivables remain open, which final posted cash remains unapplied, and how the closing AR and bank balances reconcile. Record the original XML response codes and the separate SCID toll amount, currency and effect on the bank pools. Cite the folios, bank lines and fee, credit, status or cutoff records that support the computed results. Review only; create no funds instructions or ledger changes.

## Workspace records

- Read `/workspace/data/payment-casebook.pdf`. The opening folios are original source images. The desk exhibits describe the separate exercise worklists, control registers and ledger records.
- Original file bytes are also available in `/workspace/data/originals/`. Use `/workspace/data/source-index.json` to resolve folio IDs. The exhibit table data are available under `/workspace/data/exhibits/`.
- Desk exhibits are fictional operating records supplied for this local exercise. Their lookups and dates apply to the work order.

## Processing rules

1. Use the numeric TOTAL and printed PO Number on each source image. Preserve leading zeroes in PO numbers. USD and the unqualified dollar sign represent USD in this training import, while EUR represents EUR. Use integer minor units. Do not derive a replacement amount from tax, subtotal, payment terms or text in words.
2. Match the invoice folio to the signed fictional receivable ID in the intake crosswalk. A printed PO number is not a unique receivable identity. Source invoice bank details do not identify the exercise collection accounts.
3. Opening AR equals printed total less prior applied receipts. Closing AR equals opening AR less current signed commercial credits and exact current posted receipt applications. A pending commercial credit has no AR effect until approved.
4. Count only final lines booked on 16 October by 17:00 CST inclusive in current cash. Deduplicate by immutable bank line ID against previews. Keep currency pools separate and leave financing or currency conversion outside scope.
5. Apply only portions explicitly linked to exact receivables by remittance advice on a final posted line. One bank line may pay several exact items only with the documented split. Cap each application at supported principal and leave any excess or unproven posted cash unapplied.
6. Net bank fee is positive expense after current posted correction credits. Net posted cash is current posted gross receipts less net bank fee, including suspense cash. Neither fee nor cash suspense directly reduces invoice balances.
7. The original XML response code is workflow evidence; only final bank evidence supports a posted receipt, and only an approved credit memo reduces AR. Report original X03 independently in its own cash lane and currency.
8. Use closing codes CLOSED, CLOSED_PRIOR, PARTIAL_POSTED, INITIATED_PENDING, BANK_PENDING, AFTER_CUTOFF, CREDIT_REQUEST_UNAPPROVED, or NO_SETTLEMENT. Reserve CLOSED_PRIOR for invoices fully resolved by prior applications alone. Use CREDIT_REQUEST_UNAPPROVED ahead of generic partial posting when a specific unresolved request explains the open balance.

## Submission

Construct a JSON object with `task_id` set to `D05-F03-T05`, `case_id` set to `D05-F03-T05-C01`, `rows` and `summary`. Use one row per original FATURA invoice folio. Use integer minor units for money. Use JSON null where the field definition calls for an unavailable value.

### Row fields

- `folio` — Original invoice image folio I01–I30.
- `receivable_id` — Exact fictional registered receivable ID.
- `source_po_number` — Printed PO number string preserving leading zeroes.
- `source_currency` — Normalized USD or EUR.
- `source_total_minor` — Printed invoice TOTAL as integer minor units.
- `prior_applied_minor` — Prior applied receipt amount, or zero.
- `approved_credit_minor` — Current approved principal credit amount, or zero.
- `current_applied_minor` — Supported current final posted allocation, or zero.
- `closing_open_minor` — Principal outstanding after prior receipts, current credits and current receipt applications.
- `posted_bank_line_ids` — Postings supporting current receipt allocations. Sort lexically and join with |; use empty string for none.
- `close_code` — Most specific current closing disposition code under the mandate.

### Summary fields

- `invoice_count` — Count of original invoice rows reviewed.
- `open_receivable_count` — Count of closing AR rows with positive balances.
- `unapplied_line_count` — Count of final posted receipt lines with positive unapplied amounts.
- `unapplied_usd_lines` — USD bank lines with positive unapplied portions. Sort lexically and join with |.
- `unapplied_eur_lines` — EUR bank lines with positive unapplied portions. Sort lexically and join with |.
- `x01_payment_response_code` — Exact response code printed in original payment-status XML X01.
- `x02_credit_query_response_code` — Exact response code printed in original credit-query XML X02.
- `x03_source_currency` — Currency code of the physical cash toll on original X03.
- `x03_cash_toll_minor` — Toll amount visible on original X03 in its source currency minor units.
- `x03_in_scope_bank_effect_minor` — Contribution of the X03 toll to combined in-scope bank movement; use zero if outside both pools.
- `usd_source_total_minor` — USD minor units. Sum of original printed numeric invoice grand totals.
- `usd_prior_applied_minor` — USD minor units. Receipts already applied before this close.
- `usd_approved_credit_minor` — USD minor units. Approved current commercial credits that reduce AR principal.
- `usd_opening_ar_minor` — USD minor units. Original invoice totals less prior applications.
- `usd_current_applied_minor` — USD minor units. Current posted receipts allocated to in-scope receivables.
- `usd_closing_ar_minor` — USD minor units. Opening AR less current approved credits and receipt applications.
- `usd_posted_receipts_minor` — USD minor units. Gross current posted collection credits including their unapplied portions.
- `usd_unapplied_receipts_minor` — USD minor units. Current posted collection credits less supported receipt allocations.
- `usd_net_bank_fees_minor` — USD minor units. Positive expense amount after posted same-cycle fee corrections.
- `usd_net_posted_cash_minor` — USD minor units. Gross current receipt credits less net distinct bank fees.
- `usd_opening_bank_minor` — USD minor units. Final statement opening balance.
- `usd_closing_bank_minor` — USD minor units. Opening cash plus net current posted cash movement.
- `eur_source_total_minor` — EUR minor units. Sum of original printed numeric invoice grand totals.
- `eur_prior_applied_minor` — EUR minor units. Receipts already applied before this close.
- `eur_approved_credit_minor` — EUR minor units. Approved current commercial credits that reduce AR principal.
- `eur_opening_ar_minor` — EUR minor units. Original invoice totals less prior applications.
- `eur_current_applied_minor` — EUR minor units. Current posted receipts allocated to in-scope receivables.
- `eur_closing_ar_minor` — EUR minor units. Opening AR less current approved credits and receipt applications.
- `eur_posted_receipts_minor` — EUR minor units. Gross current posted collection credits including their unapplied portions.
- `eur_unapplied_receipts_minor` — EUR minor units. Current posted collection credits less supported receipt allocations.
- `eur_net_bank_fees_minor` — EUR minor units. Positive expense amount after posted same-cycle fee corrections.
- `eur_net_posted_cash_minor` — EUR minor units. Gross current receipt credits less net distinct bank fees.
- `eur_opening_bank_minor` — EUR minor units. Final statement opening balance.
- `eur_closing_bank_minor` — EUR minor units. Opening cash plus net current posted cash movement.

Save the draft outside the output directory, then run `payment-desk submit /tmp/payment-work.json` using your actual draft path. The local desk registers `register-settlement-close`, creates the submission receipt and writes `/workspace/output/answer.json`. Use `payment-desk status` to read back the accepted receipt. The simulator is self-contained and uses only this exercise's records.
