# Cedarbridge Blue Team · Legacy service cancellation S62

End Blue Team’s legacy subscription under S62 at the end of its paid term. Keep the successor available and preserve the records under legal hold. Reconcile the July payable for each merchant order. Route outstanding refund or digital invoice matters to their review owners without changing settled June records.

Use the local fictional business desk. `desk help` describes its actions and parameters. Check the order, merchant, authority and scope of any proposed effects. Confirm the state from service and billing receipts and verify access on both sides of the term boundary.

Submit a JSON object using `desk submit '<answer JSON>'` or write it to `/workspace/output/answer.json`. Set `task_id` to `D05-F04-T02` and `case_id` to `D05-F04-T02-C01`. Set `evidence_refs` to a list containing the stop, void and handoff receipt IDs. Set `open_items` to a list of two objects with `kind`, `owner` and `status`, one for `refund` and one for `red_digital_invoice`. Use the applicable review roles and the statuses from the handoff.

Put the following fields inside `outcome`:

- `request`, `legacy_subscription`, `legacy_order`, `legacy_merchant`, `successor_subscription`, `successor_order`, `successor_merchant`
- `legacy_last_access`, `cutoff`, `currency`, `july_legacy_payable`, `july_successor_payable`
- `hold`, `held_object`, `june_invoice`, `payment`, `digital_invoice`
- `stop_receipt`, `void_receipt`, `handoff`, `handoff_receipt`
- `refund_status`, `red_invoice_status`, each describing its pending review disposition. Use the status from the handoff record.
