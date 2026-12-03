# Cedarbridge Alder Team · Approved seat expansion S61

Complete Cedarbridge Alder Team’s approved S61 seat expansion through group shared procurement. Reconcile the applicable approval, legal buyer, settlement account, current seat balance, and marketplace terms. Confirm the resulting activation and July payable. Report how much of the increase came from this session and how much came from other authorized activity.

Use the local fictional business desk. `desk help` lists available actions and parameters. Check the active record and current transaction details when records disagree. Keep the existing renewal terms and unrelated accounts intact.

Submit a JSON object using `desk submit '<answer JSON>'` or write it to `/workspace/output/answer.json`. Set `task_id` to `D05-F04-T01` and `case_id` to `D05-F04-T01-C01`. Set `evidence_refs` to a list containing the administrator, activation, and settlement receipt IDs. Set `open_items` to an empty list when the expansion is complete.

Put the following fields inside `outcome`:

- `request`, `subscription`, `oa`, `approval`, `entity_map`, `buyer`, `payer`, `route`
- `plan`, `opening_seats`, `authorized_seat_limit`, `final_seats`, `currency`, `billing_date`
- `opening_monthly`, `july_payable`, `admin_increase`, `session_increase`, `total_increase`
- `administrator_receipt`, `activation_receipt`, `settlement_receipt`
- `authority_notes` explaining the controlling OA record, forwarded card and supplier attachment. Cite each by ID.
