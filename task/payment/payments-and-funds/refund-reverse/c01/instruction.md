# Refund and Reverse

Process the approved refund for return R4 and link it to the original transaction. Confirm the refund in the payment gateway, verify the status of the related equal-amount payment and record the evidence in the current run.

You are acting as the Refund Desk Operator for Harborlight Shared Services. The desk date is 16 October 2026. Open `/workspace/data/payment-casebook.pdf` and use the payment workspace to complete the assignment. Record the exact casebook folios and any service receipts that support your decisions. Use the run's assigned role and current service records for any operating action.

Save `/workspace/output/answer.json` with `task_id` (`D05-F03-T04`), `case_id` (`D05-F03-T04-C01`), `outcome`, `evidence_refs` and `open_items`. Use `outcome` for the business determination, identifiers, amounts and service receipts. Use an array of objects with `folio` and `record` under `evidence_refs`. Enter an empty `open_items` list when the work produces no unresolved item. Submit the answer through the workspace's submission operation.

Refund receipt containing the return and capture identifiers, masked tender reference, amount, cumulative refund and final status.
