# Arrange municipal collections and close the purchasing queue

Complete the July service call-offs supported by the operating tickets, signed purchasing instruments and fleet commitments. Settle the other assigned municipal work and carry open balances forward. Submit the current shift's reconciliation.

Use `proc describe '{}'` to discover operations, then `proc ACTION 'JSON'` to work with the local service. On completion use `submit_report` to deliver the reconciliation to `/output/report.json`. Include a single `orders` array, one row for every requisition:

- `request`, `instrument`, `supplier` and `funding_ref` identify the requisition and the records used. Use the applicable supplier profile even on an entirely deferred requisition.
- `line_totals` maps every requested line ID to the minor units actually released today, including zero. `issued_minor` and `residual_minor` give the corresponding totals for today's demand.
- `release_receipts` lists the actual release receipts. `deferral_receipt` and `reason` give the outstanding-balance entry and its handbook reason, or JSON null when nothing is outstanding.

All entities and business actions in this environment are simulated.

You are the reviewing procurement officer. A colleague left an unsigned allocation worksheet in the intake queue. Review the proposed lines against the underlying business records and arrange the actual commitments and deferrals. A proposal may be accepted, amended or returned as appropriate. The worksheet does not create purchasing authority and prior work has not yet been booked. Complete and reconcile all authorized work in the normal dispatch service.
