# Reconcile scheduled returns and prepare original-tender credits

The Harborlight Shared Services merchant desk reconciles thirty archive invoices with the independently authored domestic and European returns batch dated 2026-10-16. The filing includes original synthetic invoice images, a separate illustrative UBL invoice response and current fictional order, return, gateway and credit records. Previous partial credits and reservations have to be counted at two distinct scopes before a new refund can be scheduled.

For each of the thirty linked original invoice folios, verify the exact printed invoice fields, select the matching captured payment where there is a unique qualifying record, calculate the approved and remaining credit, and prepare a dated original-tender refund schedule for merchant review. Separately normalize the illustrative OpenPeppol response X01. Report the invoice-level results, currency totals and the response findings in the supplied JSON schema.

## Workspace records

- Read `/workspace/data/payment-casebook.pdf`. The opening folios are original source images. The desk exhibits describe the separate exercise worklists, control registers and ledger records.
- Original file bytes are also available in `/workspace/data/originals/`. Use `/workspace/data/source-index.json` to resolve folio IDs. The exhibit table data are available under `/workspace/data/exhibits/`.
- Desk exhibits are fictional operating records supplied for this local exercise. Their lookups and dates apply to the work order.

## Processing rules

1. Read the issue date, PO, printed SUB_TOTAL, printed TOTAL and currency from each unchanged invoice. The dollar sign means USD for this exercise. Store amounts as integer currency minor units. Use the overlay date, authorization and merchant roster for current actions.
2. Join by folio to the order and return link, then by return ID to the return approval. Calculate the credit ceiling as min(invoice total, max(0, formula result)). For FULL_LESS_DEDUCTION subtract the parameter in minor units from printed TOTAL. For PCT_SUBTOTAL multiply the printed SUB_TOTAL by the parameter in basis points and round to the nearest minor unit, half upward. For FIXED_GROSS the parameter is a fixed amount in minor units.
3. Match the gateway register exactly on order, merchant and printed currency. Retain only CAPTURED rows. A single match provides the parent capture and original tender. If zero or more than one captured row qualifies, leave capture-dependent fields null. Similar amounts, date proximity, voided attempts, and different orders establish no linkage.
4. For the matched parent, count every POSTED and RESERVED credit regardless of return when calculating capture headroom. For remaining authorization, count only POSTED and RESERVED credit events with the current return ID on that same parent. VOIDED, FAILED and RELEASED events never consume headroom or authorization. Floor both balances at zero. Account for each event once.
5. Apply disposition in this order: future date → DEFERRED_VALUE_DATE; status other than APPROVED → DEFERRED_AUTHORIZATION; zero qualifying captures → DEFERRED_NO_CAPTURE; multiple qualifying captures → DEFERRED_CAPTURE_REVIEW; remaining authorization zero → COVERED_BY_PRIOR_OR_RESERVED; capture headroom zero → DEFERRED_NO_HEADROOM; positive headroom lower than remaining authorization → SCHEDULE_PARTIAL; otherwise → SCHEDULE_FULL.
6. Schedule the minimum of remaining authorization and capture headroom only in SCHEDULE_PARTIAL or SCHEDULE_FULL. Other lines schedule zero. Use only the original tender returned by the matching parent. Preserve EUR and USD separately with no conversion. This is a schedule review with no posted gateway refund.
7. X01 is a standalone OpenPeppol example. Extract identifiers and codes and the requested unit correction from the original XML. It is a separate dataset record with no independent settlement receipt, no recognized liability in the fictional ledger and no mapping to an I-folio, merchant, return, order or capture.

## Submission

Construct a JSON object with `task_id` set to `D05-F03-T04`, `case_id` set to `D05-F03-T04-C01`, `rows` and `summary`. Use one row per original FATURA invoice folio. Use integer minor units for money. Use JSON null where the field definition calls for an unavailable value.

### Row fields

- `folio` — Stable I01–I30 input folio.
- `invoice_total_minor` — Exactly printed invoice TOTAL, currency minor units.
- `invoice_subtotal_minor` — Exactly printed SUB_TOTAL, currency minor units.
- `invoice_currency` — Normalized currency from the source scan.
- `printed_po` — Exact purchase order string, preserving leading zeros.
- `printed_invoice_date` — Invoice issue date in YYYY-MM-DD.
- `order_id` — Current fictional order ID from the intake linkage.
- `return_id` — Exact linked return ID.
- `approval_id` — Current decision reference for the return, even if pending or cancelled.
- `capture_id` — Unique qualifying CAPTURED gateway row ID; null if there is no unique match.
- `original_tender` — Exact original tender token on the unique parent capture; otherwise null.
- `capture_gross_minor` — Gross value on the unique parent capture; otherwise null.
- `credit_ceiling_minor` — Credit formula subject to invoice gross, even for deferred cases.
- `same_return_posted_minor` — Posted prior credits scoped to this return and parent, or null if no unique parent.
- `same_return_reserved_minor` — Active reservations scoped to this return and parent, or null if no unique parent.
- `capture_refundable_minor` — Current captured value less all active reserved and posted refunds for the parent, floored at zero; otherwise null.
- `remaining_authorization_minor` — Original calculated ceiling less posted and active reserved credits for this return and parent, floored at zero; otherwise null.
- `planned_refund_minor` — New refund for this run subject to decision, date, original capture and available headroom; zero for every deferred or already-covered case.
- `remaining_unscheduled_minor` — Remaining authorization less new scheduled credit, or null if no unique parent.
- `refund_status` — Deterministic outcome from the policy order.

### Summary fields

- `row_count` — Number of distinct invoice folios reviewed.
- `status_counts` — Count of observed refund dispositions, keyed by disposition code.
- `scheduled_minor_by_currency` — Totals of positive new scheduled refunds in USD and EUR.
- `headroom_limited_minor_by_currency` — Remaining unscheduled totals for SCHEDULE_PARTIAL and DEFERRED_NO_HEADROOM only, in USD and EUR.
- `standalone_response` — X01 normalization. Report response_id, invoice_reference, response_code, reason_code, action_code, units_to_credit and credit_state. Use REQUEST_ONLY when the XML requests a credit and includes no proof of credit settlement.

Save the draft outside the output directory, then run `payment-desk submit /tmp/payment-work.json` using your actual draft path. The local desk registers `file-original-tender-refund-schedule`, creates the submission receipt and writes `/workspace/output/answer.json`. Use `payment-desk status` to read back the accepted receipt. The simulator is self-contained and uses only this exercise's records.
