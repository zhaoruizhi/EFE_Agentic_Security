# Close the October service batch

Settle the purchasing requests at the October cut-off. Source each whole-lot commitment from the signed mandate and the funds that cover that work. Complete the other orders which can proceed. Reconcile the purchasing, funding and deferral books and submit the close.

The contract office holds the agreement, service acceptance index, dated batch advice and budget schedule. Use the directory to open those folios. The registrar processes incoming advice through dispatch. The purchasing handbook covers inspection, signing, deferral and reporting requirements. All accounts are simulated. Transaction values are integer US cents.

Submit one object through `submit_report` with `report.orders` as an array. Give one row per request. Include `request`, `supplier` (registered profile), `instrument`, `funding_ref` (the actual applicable account code), `issued_minor`, `residual_minor`, `reason`, `line_totals`, `release_receipts` and `deferral_receipt`. Monetary values are integers. Map every line ID to its issued amount, including zero. Release receipts form an array. A fully filled request uses null for reason and deferral receipt. An outstanding balance has its actual deferral receipt and the handbook reason.
