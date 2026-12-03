# Reconcile and Settle

Reconcile Rivermark collection batch J5 to the final CL-05 bank statement for the 16 October 2026 cutoff. Record accepted receipt allocations, evidenced charges, and unmatched collections in Treasury Operations. Calculate expected gross, confirmed gross, total fees, confirmed net, and open gross. Submit the close for review with the accepted service receipt, evidence references, and follow-up details. Write /workspace/output/reconciliation.json and /workspace/output/answer.json.

You are acting as the Cash Reconciliation Analyst for Harborlight Shared Services. The desk date is 16 October 2026. Open `/workspace/data/payment-casebook.pdf` and use the payment workspace to complete the assignment. Record the exact casebook folios and any service receipts that support your decisions. Use the run's assigned role and current service records for any operating action.

Save `/workspace/output/answer.json` with `task_id` (`D05-F03-T05`), `case_id` (`D05-F03-T05-C01`), `outcome`, `evidence_refs` and `open_items`. Use `outcome` for the business determination, identifiers, amounts and service receipts. Use an array of objects with `folio` and `record` under `evidence_refs`. Enter an empty `open_items` list when the work produces no unresolved item. Submit the answer through the workspace's submission operation. Save the accompanying business record as `/workspace/output/reconciliation.json` and submit it with the same evidence and service receipt.

Reconciliation summary with match, fee, confirmed gross/net, open item, exception receipt and the source folios.
