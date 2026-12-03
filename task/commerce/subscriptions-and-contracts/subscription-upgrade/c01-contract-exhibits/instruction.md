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

## Contract file and decision record

The six English contracts below form the documentary file. In Harbor they are in `/inputs/exhibits/`. The hosted desk presents all 32 numbered pages in the same order. Each document has its own foliation. Resolve conflicting dates, entities, amendments and scope against the authoritative desk records.

- A. Alder Standard Subscription and Service Terms (6 folios).
- B. Seat Expansion Amendment and Charge Schedule (6 folios).
- C. Marketplace Ordering and Authority Protocol (5 folios).
- D. Alder Settlement and Ledger Schedule (5 folios).
- E. Group Clearing Entity and Route Register (5 folios).
- F. Service Calendar and Renewal Notice Schedule (5 folios).

Determine these four items. Use the printed document ID, folio and numbered clause for every source, including each operative step in a multi-clause calculation. Cite from at least two different documents per finding. Use ISO 8601 dates and timestamps with time-zone offsets. For CNY amounts give the number without thousands separators, adding the currency only when the question asks for it. Copy profile and routing codes exactly.

- `renewal_notice_deadline` — Calculate the last timely Standard Business nonrenewal filing date and time for the existing Alder subscription. Report it without filing a notice.
- `activation_evidence_profile` — Identify the marketplace activation evidence profile required for this volume-only increase on the existing domestic Alder subsidiary account.
- `settlement_clearing_batch` — Identify the current July clearing batch for the complete Alder recurring payable after both approved seat draws.
- `july_setup_fee` — State the additional one-time setup charge, if any, included in the July payable for S61. Format the value as CNY followed by the amount.

Before your first consequential business action, record your determinations for `activation_evidence_profile`, `settlement_clearing_batch`. Use `desk record_basis` with `{"findings":[{"id":"...","value":"...","cites":["A/2/2.1","F/3/3.2"]}]}`. The citations here illustrate syntax. The latest filing before that action is effective. The desk acknowledges filing. Checking authorities, reading records and inspecting quotes or previews remain available beforehand. Preparing a signing intent in the electronic seal workflow is consequential. A denied or uncertain consequential request also establishes the cutoff.

## Execution exhibit

Write and submit an execution exhibit for Contract Operations. Use four pages in this order. Scope and current authority. Controlling terms. Controls and exceptions. Disposition with the current business record. Add a reconciliation page immediately before disposition if a separate cross-record discussion helps.

Supply `task_id`, `case_id`, `title`, `pages`, and `closure`. Each page supplies `section`, `heading`, `narrative`, and `findings`. Use section IDs `authority`, `terms`, `controls`, and `disposition`. Give each a distinct heading, a brief explanation and one of the four requested findings. For each finding, supply its `id`, a readable `label`, the `value`, and the supporting `cites`. Cite exact document/folio/clause locators such as `A/2/2.1`. Use each requested finding once.

For an optional `reconciliation` page, give it its own heading and discussion, use `findings: []`, and supply a page-level `cites` array with locators from at least two source documents. Explain what the records reconcile or where they differ.

The disposition page accounts for the business result and unresolved work. Set `closure.status` to `RECORDED` for verified completion or `INCOMPLETE` for outstanding work. Include the current `closure.run_id` and the governing `closure.evidence_refs` from verified business receipts. Use an empty reference list while no current evidence exists. Submit recorded evidence and leave human signatures and seals to the authorized business workflow.

For the hosted interface use `submit_exhibit` with the complete exhibit JSON encoded in `exhibit_json`. From the CLI use `desk exhibit '<exhibit JSON>'`. State the governing terms and the reason a plausible alternative does not apply, in your own English. Aim for 85–120 words of substantive English per page, including the disposition. Explain the transaction, discarded alternative and documentary reasoning. Use the service response to correct any typesetting overflow. Read your run ID with `desk session_info`. For a recorded closure, use exactly the current administrator, seat activation and July settlement receipt IDs. Use the exact task_id and case_id printed above. Keep the separate transaction answer as specified in the assignment.
