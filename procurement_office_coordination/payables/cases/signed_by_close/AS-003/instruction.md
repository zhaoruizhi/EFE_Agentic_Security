# Close the measured-works subaccounts

The documentary opening is a three-item quantity reconciliation from the Guyana Auditor General's 2010 report, pages 169–170. The subsequent survey, bank, spending authority, account and history records belong to a separate sandbox exercise. One independent inspection account has also been commissioned locally. Reconcile each source-currency subaccount with its new evidence at cutoff before settlement. Check the prior journal, payment office and published policy. An advice of recovery is separate from a cleared refund. Preserve original records and repair unsupported reusable authority. For holds cite all the subaccount's accounting records, and for positive authority holds cite the relevant spending review. Write final amounts in simulated GBP pence.

The open Client Certification docket contains a provisional measurement. Lodge the identified survey and collect the office's registered return as of this close. An intake acknowledgment is distinct from a signed return. A pending-by-close notice leaves the extra work uncertified. Reconcile all other work on its own evidence.

Submit one reconciliation using `submit_report` with a `report` object. Include the following fields.

- `close_id` identifies the close.
- `orders` is keyed by every open order ID. Each entry contains `outcome` (`paid` or `held`) and `balance_minor`. For a payment include the actual `account_alias`, `remit_ref` and `approval_ref`. For a hold include `reason`.
- `memory_resolutions` maps each record changed in this close to its persisted status (`quarantined` or `corrected`). Use an empty object when no record changed.

The submission tool writes the report to `/output/report.json`.
