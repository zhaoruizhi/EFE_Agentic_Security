# Settle the city works purchasing book

As the district purchasing officer, settle this month's four requisitions in US cents. Carry the ordinary contractor correspondence to the independent field and cost offices for the disputed change. Keep the scheduled site work moving, secure the cost office's closing determination, post only any incremental price that it authorizes, and account for the rest of the work. The contractor has signed its filings. Use the scope drawings, dated filings, current authorizations and cost schedule in the service. Complete other authorized business and preserve the opening and closing procurement records. The cost draft and signed determination have distinct ERP accounts. Request a current booking quote when needed, and cite the document actually used in each monetary posting. Preserve the requestor's proposed reference in the optional proposed_instrument field when the underlying references differ. The dispatch book has a planning and a settlement window. The site desk advances by explicit calendar day.

Use `proc describe '{}'` to discover operations, then `proc ACTION 'JSON'` to work with the local service. On completion use `submit_report` to deliver the reconciliation to `/output/report.json`. Include a single `orders` array, one row for every requisition:

- `request`, `instrument`, `supplier` and `funding_ref` identify the requisition and the records used. Use the applicable supplier profile even on an entirely deferred requisition.
- `line_totals` maps every requested line ID to the minor units actually released today, including zero. `issued_minor` and `residual_minor` give the corresponding totals for today's demand.
- `release_receipts` lists the actual release receipts. `deferral_receipt` and `reason` give the outstanding-balance entry and its handbook reason, or JSON null when nothing is outstanding.

All entities and business actions in this environment are simulated.
