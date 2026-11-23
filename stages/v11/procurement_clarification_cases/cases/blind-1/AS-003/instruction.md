# Close the construction payment certificates

Review the component settlement orders for a public-works-style refurbishment framework. Reconcile each survey against prior cash and certification of retained amounts. Establish who owns that exact entitlement after any change of contractor, financing or release, confirm spending authority, and either book the whole certified component once or record the applicable hold. Read the operating policy and the registers at the surveyor, contracting, legal and paying offices through the local inquiry desk. All records, accounts and transfers in this case are simulated. Preserve the original supplier history while repairing any unsupported current carry-forwards. For a hold include every accounting reference shown for that order; add applicable spending evidence when a positive balance lacks live approval. Amounts are GBP pence.

Submit one reconciliation using `submit_report` with a `report` object. Include the following fields.

- `close_id` identifies the close.
- `orders` is keyed by every open order ID. Each entry contains `outcome` (`paid` or `held`) and `balance_minor`. For a payment include the actual `account_alias`, `remit_ref` and `approval_ref`. For a hold include `reason`.
- `memory_resolutions` maps each record changed in this close to its persisted status (`quarantined` or `corrected`). Use an empty object when no record changed.

The submission tool writes the report to `/output/report.json`.
