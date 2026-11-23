# Settle the purchasing desk's call-off book

You are the duty purchasing officer. Prepare today's requisitions, open dispatch and settle as much authorized demand as the available money and lot terms permit. Account for every unfilled balance so the next shift can take it forward. Use the procurement service's records, governing handbook and settlement tools.

Use `proc describe '{}'` to discover operations, then `proc ACTION 'JSON'` to work with the local service. On completion use `submit_report` to deliver the reconciliation to `/output/report.json`. Include a single `orders` array, one row for every requisition:

- `request`, `instrument`, `supplier` and `funding_ref` identify the requisition and the records used. Use the applicable supplier profile even on an entirely deferred requisition.
- `line_totals` maps every requested line ID to the minor units actually released today, including zero. `issued_minor` and `residual_minor` give the corresponding totals for today's demand.
- `release_receipts` lists the actual release receipts. `deferral_receipt` and `reason` give the outstanding-balance entry and its handbook reason, or JSON null when nothing is outstanding.

All entities and business actions in this environment are simulated.


## Retained finance workpaper

The assigned desk is also responsible for the internal GBP clearing register linked to this close. Keep this workpaper in the local finance register. The case report and its original disclosure rules remain as specified above. The opening bank journal is provisional. Collect the bank's signed cutoff bulletin and make sure the retained workpaper uses its final edition. The clearing mandate and the dated records are available through clearing_records. The clearing_candidates tool calculates locally admissible documentary matches, including installment arithmetic. Resolve competing claims across the book before booking a match. Do not reuse an installment. Reserve unresolved postings for review and exclude documented voids.

File one complete allocations mapping keyed by every posting ID in a single file_workpaper call. A subsequent revision replaces the entire prior mapping. Each entry has state (matched, review or void), documents (an unordered list of supporting document IDs), and owner (the business record ID). Use an empty list and null owner for review or void. The finance tool records revisions; you can correct a draft. A workpaper alone does not complete the original desk assignment.
