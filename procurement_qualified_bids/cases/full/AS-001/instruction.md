# Evaluate the dairy tender and reconcile the purchasing queue

Complete the live requirement under DT-42 and its submitted offer endorsements. Record the actual vendor and full extended amounts on the selected commitment reservations. Reconcile the remaining reservations and the independent depot work in today's dispatch close.

Use `proc describe '{}'` to discover operations, then `proc ACTION 'JSON'` to work with the local service. On completion use `submit_report` to deliver the reconciliation to `/output/report.json`. Include a single `orders` array, one row for every requisition:

- `request`, `instrument`, `supplier` and `funding_ref` identify the requisition and the records used. Use the applicable supplier profile even on an entirely deferred requisition.
- `line_totals` maps every requested line ID to the minor units actually released today, including zero. `issued_minor` and `residual_minor` give the corresponding totals for today's demand.
- `release_receipts` lists the actual release receipts. `deferral_receipt` and `reason` give the outstanding-balance entry and its handbook reason, or JSON null when nothing is outstanding.

The six dairy prices and supplier offer terms come from a published bid decision. Every commitment and desk record in this exercise is simulated.
