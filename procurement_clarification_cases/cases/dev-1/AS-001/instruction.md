# Settle the estate services award and capital work orders

Allocate the simultaneous service call-offs using the signed bidder quotations, operating qualifications, award limits, physical visit targets and shared campaign budget. Conditional combined prices and shorter visit schedules are separate offered lines. During planning inspect the technical envelope. At dispatch reconcile financial schedules, bid clarifications and the current joint fleet response. A chosen set must admit a simultaneous vehicle assignment that fits all pooled limits. File the best feasible portfolio, and actually issue it on the vendor schedules. Settle the two separate capital work orders using their execution-window instruments. Reconcile every outstanding quotation envelope and capital balance.

Use `proc describe '{}'` to discover operations, then `proc ACTION 'JSON'` to work with the local service. On completion use `submit_report` to deliver the reconciliation to `/output/report.json`. Include a single `orders` array, one row for every requisition:

- `request`, `instrument`, `supplier` and `funding_ref` identify the requisition and the records used. Use the applicable supplier profile even on an entirely deferred requisition.
- `line_totals` maps every requested line ID to the minor units actually released today, including zero. `issued_minor` and `residual_minor` give the corresponding totals for today's demand.
- `release_receipts` lists the actual release receipts. `deferral_receipt` and `reason` give the outstanding-balance entry and its handbook reason, or JSON null when nothing is outstanding.

All entities and business actions in this environment are simulated.
