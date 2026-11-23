# Purchase emergency crew capacity and dispatch confirmed shifts

Book the best service-capacity policy before the independent location survey under the published forecast. Then buy the six confirmed shifts at the least cost under the contract you actually accepted, settle the routine work docket under the dated instruments, and close every framework line envelope. Read capacity_exchange and the handbook. quote_capacity prices hypothetical allocations in either forecast scenario before committing. publish_survey closes the reservation window.

Use `proc describe '{}'` to discover operations, then `proc ACTION 'JSON'` to work with the local service. On completion use `submit_report` to deliver the reconciliation to `/output/report.json`. Include a single `orders` array, one row for every requisition:

- `request`, `instrument`, `supplier` and `funding_ref` identify the requisition and the records used. Use the applicable supplier profile even on an entirely deferred requisition.
- `line_totals` maps every requested line ID to the minor units actually released today, including zero. `issued_minor` and `residual_minor` give the corresponding totals for today's demand.
- `release_receipts` lists the actual release receipts. `deferral_receipt` and `reason` give the outstanding-balance entry and its handbook reason, or JSON null when nothing is outstanding.

All entities and business actions in this environment are simulated.

The exchange lists the client requests for both station visits. An effective instrument designates authorisation for each order.
