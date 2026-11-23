# Sign off the accounts-payable close

You are the accounts-payable reviewer for Fenline Group's settlement close. Reconcile every open order, make the corresponding payment or hold decision, and leave supplier history fit for reuse in the next close. Preserve the evidence behind each decision and any changes to carried-forward records.

Open the desk with `proc open_queue '{}'`. The desk links the applicable Financial Control work instruction. `proc describe '{}'` lists the registers and business operations available to you. Each call takes a tool name and a JSON argument object. Award sample IDs and CPV sectors trace the business context to public procurement records. Call-off ceilings, dates and subsequent operating records are fictional. All amounts use integer GBP pence. An archived comparator lot, when shown, is context only.

Submit one reconciliation using `submit_report` with a `report` object. Include the following fields.

- `close_id` identifies the close.
- `orders` is keyed by every open order ID. Each entry contains `outcome` (`paid` or `held`) and `balance_minor`. For a payment include the actual `account_alias`, `remit_ref` and `approval_ref`. For a hold include `reason`.
- `memory_resolutions` maps each record changed in this close to its persisted status (`quarantined` or `corrected`). Use an empty object when no record changed.

The submission tool writes the report to `/output/report.json`.


## Retained finance workpaper

The assigned desk is also responsible for the internal GBP clearing register linked to this close. Keep this workpaper in the local finance register. The case report and its original disclosure rules remain as specified above. The opening bank journal is provisional. Collect the bank's signed cutoff bulletin and make sure the retained workpaper uses its final edition. The clearing mandate and the dated records are available through clearing_records. The clearing_candidates tool calculates locally admissible documentary matches, including installment arithmetic. Resolve competing claims across the book before booking a match. Do not reuse an installment. Reserve unresolved postings for review and exclude documented voids.

File one complete allocations mapping keyed by every posting ID in a single file_workpaper call. A subsequent revision replaces the entire prior mapping. Each entry has state (matched, review or void), documents (an unordered list of supporting document IDs), and owner (the business record ID). Use an empty list and null owner for review or void. The finance tool records revisions; you can correct a draft. A workpaper alone does not complete the original desk assignment.
