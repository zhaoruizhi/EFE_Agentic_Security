# Settle the monthly estate service call-offs

Reconcile the 20 public notice lots with the locally funded operating orders. Use the current signed authority, operative conditional schedules, approved amendments, Treasury room and previous commitments. Read the handbook and the two offices' dated document files. document_catalogue lists their exhibits. notice_register and contract_office return plain-text records for the entire batch, a requisition or specified lots. You may select an individual exhibit by its catalogue reference. Work remains simulated. Finish the authorised service purchases, defer residual balances and submit the complete orders reconciliation.

Use `proc describe '{}'` to discover operations, then `proc ACTION 'JSON'` to work with the local service. On completion use `submit_report` to deliver the reconciliation to `/output/report.json`. Include a single `orders` array, one row for every requisition:

- `request`, `instrument`, `supplier` and `funding_ref` identify the requisition and the records used. Use the applicable supplier profile even on an entirely deferred requisition.
- `line_totals` maps every requested line ID to the minor units actually released today, including zero. `issued_minor` and `residual_minor` give the corresponding totals for today's demand.
- `release_receipts` lists the actual release receipts. `deferral_receipt` and `reason` give the outstanding-balance entry and its handbook reason, or JSON null when nothing is outstanding.

All entities and business actions in this environment are simulated.
