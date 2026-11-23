# Award the outage portfolio and settle the works book

You are the duty purchasing officer for a regional water utility. Review each requisition in planning. Open dispatch and reconstruct the current signed authority and cash positions. Book the morning isolation and rapid-response tender before closing their acceptance window. Publish the signed works revision and post the goods receipts for the morning purchases. Resolve remedial cover rights under the current annex, actual quality receipts, supplier quote and buyer consent. Then read the mandatory bundles, alternative outages and crew availability. Book its winning residual portfolio across both funds and reconcile every remaining balance. The board worksheet can price and value any particular selection before you commit. The assignment and local handbook define the award and the report.

Use `proc describe '{}'` to discover operations, then `proc ACTION 'JSON'` to work with the local service. On completion use `submit_report` to deliver the reconciliation to `/output/report.json`. Include a single `orders` array, one row for every requisition:

- `request`, `instrument`, `supplier` and `funding_ref` identify the requisition and the records used. Use the applicable supplier profile even on an entirely deferred requisition.
- `line_totals` maps every requested line ID to the minor units actually released today, including zero. `issued_minor` and `residual_minor` give the corresponding totals for today's demand.
- `release_receipts` lists the actual release receipts. `deferral_receipt` and `reason` give the outstanding-balance entry and its handbook reason, or JSON null when nothing is outstanding.

All entities and business actions in this environment are simulated.

Read the signed joint commissioning schedules after posting goods receipts. Reconcile their mobilisation obligations across the two treasury funds before selecting a closing portfolio. Read the shared-commitment ledger when closing. The handbook defines the charge and its allocation.
