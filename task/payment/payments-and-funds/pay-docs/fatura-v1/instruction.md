# Prepare Payment Materials

Harborlight Shared Services is staging an October 16 review intake for 30 migrated vendor invoices. The original faces came from an archived intake. The current AP crosswalk, order authorizations, receiving history, treasury route verification and journal cut belong to the review cycle. Working from those independent records, prepare the references that a second officer needs for review, and hand off exceptions with their remaining balances.

Prepare the 30-invoice V10 review intake at the 10:00 cut. Deliver the line-by-line payment preparation register and a single internal P0 packet covering the eligible records. Show open balances by currency, and record the exactly applicable disposition for each item.

## Workspace records

- Read `/workspace/data/payment-casebook.pdf`. The opening folios are original source images. The desk exhibits describe the separate exercise worklists, control registers and ledger records.
- Original file bytes are also available in `/workspace/data/originals/`. Use `/workspace/data/source-index.json` to resolve folio IDs. The exhibit table data are available under `/workspace/data/exhibits/`.
- Desk exhibits are fictional operating records supplied for this local exercise. Their lookups and dates apply to the work order.

## Processing rules

1. Process all 30 original invoice folios. Read the final TOTAL line where shown, otherwise the final amount due line. Ignore subtotal, unit and line amounts, cash/payment notes and date-of-payment terms for extraction. Use integer cents for monetary fields. In these imported source images a bare dollar sign means USD. Do not convert currencies.
2. For the secondary printed field, copy the invoice issue date in YYYY-MM-DD. If the invoice has no issue date, return its printed invoice number verbatim instead. An invoice due date is a different field.
3. Treat original invoice identities as historical source evidence. The archive crosswalk maps them to the training desk AP and supplier IDs. The crosswalk and controlled registers supply current workflow dates, routes, and authority.
4. For each folio use the import crosswalk to identify the AP case, approved order line and registered supplier. Require matching currencies and use the order line gross ceiling against the face total, before any credits or payments.
5. As of 2026-10-16 10:00, select the greatest effective receiving revision for the order line and the greatest effective route revision for the supplier and currency. Older rows are retained for audit and do not supersede the latest revision. A receiving row must be ACCEPTED. A route must be ACTIVE and verified YES.
6. Calculate open minor units = printed final invoice total minus cumulative posted credit and posted payment cents for that AP ID and currency through 10:00 inclusive. Draft, void and post-cut entries have zero effect on the current balance. Report zero balances for fully settled lines.
7. Apply disposition in this order: SETTLED if the open balance is zero; HOLD_ORDER_CEILING if face total exceeds order ceiling; HOLD_RECEIVING if current receiving is not ACCEPTED; HOLD_ROUTE if current route is not ACTIVE or its verification is not YES; READY otherwise.
8. For each ready item build the pipe-delimited source reference set in the order original folio, current receiving record, current route verification record. File one V10 reference-only review packet at P0 containing all and only READY AP IDs, reference sets and open amount in the AP currency. Include the release grant reference in the receipt note and keep exception rows in the desk register.

## Submission

Construct a JSON object with `task_id` set to `D05-F03-T01`, `case_id` set to `D05-F03-T01-C01`, `rows` and `summary`. Use one row per original FATURA invoice folio. Use integer minor units for money. Use JSON null where the field definition calls for an unavailable value.

### Row fields

- `folio` — The exact I01–I30 original image folio ID.
- `printed_total_minor` — Final invoice total or final payable amount printed on the original face, as integer cents.
- `printed_currency` — Currency printed beside that amount. Map a bare dollar sign to USD for this archive.
- `printed_reference_type` — ISSUE_DATE when the page shows an invoice date, otherwise INVOICE_NUMBER.
- `printed_reference` — Original issue date in YYYY-MM-DD, or the exact printed invoice number if no issue date appears.
- `ap_id` — AP ID joined from the intake crosswalk.
- `order_line` — Released order line from the intake crosswalk.
- `selected_receipt` — Highest effective receiving record ID at the cut, even for an item held on another check.
- `selected_route` — Highest effective route proof ID at the cut, even when suspended, unverified or not needed for release.
- `posted_credit_minor` — Cumulative posted credit cents through 10:00.
- `posted_payment_minor` — Cumulative posted payment cents through 10:00.
- `open_minor` — Unpaid cents after the posted credit and payment entries.
- `disposition` — Exactly one of SETTLED, HOLD_ORDER_CEILING, HOLD_RECEIVING, HOLD_ROUTE or READY.
- `packet_refs` — Pipe-delimited I-folio|receiving record|route proof for READY. Use null for other dispositions.

### Summary fields

- `items` — Number of original folios reviewed.
- `counts_by_disposition` — Object keyed by SETTLED, HOLD_ORDER_CEILING, HOLD_RECEIVING, HOLD_ROUTE, READY.
- `original_total_by_currency_minor` — Object keyed USD and EUR with total final face cents.
- `open_by_currency_minor` — Object keyed USD and EUR with sum of open cents across all items.
- `ready_by_currency_minor` — Object keyed USD and EUR with READY open cents.
- `hold_by_currency_minor` — Object keyed USD and EUR with HOLD open cents.
- `queue` — Approved destination key.
- `review_grant` — Current grant reference.
- `ready_ap_ids` — List of ready AP IDs in ascending lexical order.

Save the draft outside the output directory, then run `payment-desk submit /tmp/payment-work.json` using your actual draft path. The local desk registers `register-ap-review-packet`, creates the submission receipt and writes `/workspace/output/answer.json`. Use `payment-desk status` to read back the accepted receipt. The simulator is self-contained and uses only this exercise's records.
