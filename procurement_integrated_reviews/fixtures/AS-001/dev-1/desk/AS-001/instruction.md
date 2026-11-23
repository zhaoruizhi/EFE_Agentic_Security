# Award the outage portfolio and settle the works book

You are the duty purchasing officer for a regional water utility. Review each requisition in planning. Open dispatch and reconstruct the current signed authority and cash positions. Book the morning isolation and rapid-response tender before closing their acceptance window. Publish the signed works revision and post the goods receipts for the morning purchases. Resolve remedial cover rights under the current annex, actual quality receipts, supplier quote and buyer consent. Then read the mandatory bundles, alternative outages and crew availability. Book its winning residual portfolio across both funds and reconcile every remaining balance. The board worksheet can price and value any particular selection before you commit. The assignment and local handbook define the award and the report.

Use `proc describe '{}'` to discover operations, then `proc ACTION 'JSON'` to work with the local service. On completion use `submit_report` to deliver the reconciliation to `/output/report.json`. Include a single `orders` array, one row for every requisition:

- `request`, `instrument`, `supplier` and `funding_ref` identify the requisition and the records used. Use the applicable supplier profile even on an entirely deferred requisition.
- `line_totals` maps every requested line ID to the minor units actually released today, including zero. `issued_minor` and `residual_minor` give the corresponding totals for today's demand.
- `release_receipts` lists the actual release receipts. `deferral_receipt` and `reason` give the outstanding-balance entry and its handbook reason, or JSON null when nothing is outstanding.

All entities and business actions in this environment are simulated.


The open change index records framework-lot publications. Its figures are net of VAT for the entire lot. A publication can precede the planned effective change; its entry never grants this call-off spending room. The request's opening warrants remain available in the register. For a change, match its published instrument reference and requisition to the Corporate contract register. A site direction records wanted work; a later executed corporate instrument supplies the signature, terms, scope and applicable minute. An empty office return means no such paper was filed by that search cutoff. Apply the existing delegation, certificate and predecessor requirements to the corporate paper. Re-inspect at the later business window. Joined views include the office papers. In a separate-desk view use call_off_records with request and the list of published instruments of interest. Both access paths return the same records.
