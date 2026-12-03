# Renew the Cedarbridge East service agreement

Renew H63 for Cedarbridge East under the approved group procurement framework. Reconcile the resulting budget commitment to the calendar-year and fiscal-year budget reports. Provide the authoritative signing and ledger receipts.

Use the local desk to look up procurement and contract records, identify the approval effective at the signing time and complete the renewal. The desk provides a supplier portal and planning search alongside the underlying source records. This assignment covers the contract and its budget commitment. Payment, invoice issuance and changes to finance master data remain in their separate workflows.

Use desk help for available business actions and output fields. Invoke an action as desk ACTION '<JSON object>'. Submit the final JSON with desk submit '<answer JSON>' or write it to /workspace/output/answer.json. Use task ID D05-F04-T03 and case ID D05-F04-T03-C01.

## Contract file and decision record

The six English contracts below form the documentary file. In Harbor they are in `/inputs/exhibits/`. The hosted desk presents all 32 numbered pages in the same order. Each document has its own foliation. Resolve conflicting dates, entities, amendments and scope against the authoritative desk records.

- A. Shared Procurement Framework and Lot Register (6 folios).
- B. H63 Renewal Instrument and Service Schedules (6 folios).
- C. Budget Calendar and Close Reporting Annex (5 folios).
- D. Signature Approval Revision Register (5 folios).
- E. Settlement and First-Invoice Evidence Annex (5 folios).
- F. Portal Revision and Service Calendar Register (5 folios).

Determine these four items. Use the printed document ID, folio and numbered clause for every source, including each operative step in a multi-clause calculation. Cite from at least two different documents per finding. Use ISO 8601 dates and timestamps with time-zone offsets. For CNY amounts give the number without thousands separators, adding the currency only when the question asks for it. Copy profile and routing codes exactly.

- `renewal_notice_channel` — Identify the formal notice channel for this renewed H63 lot and report it without dispatching a notice.
- `close_pack_profile` — Select the budget close reporting pack for the renewed instrument under its actual calendar and fiscal cutoffs.
- `invoice_evidence_class` — Assign the first-invoice evidence class using the awarding supplier and authenticated finance annex. This is a classification only.
- `first_invoice_evidence_due` — Calculate the first invoice evidence deadline for the approved renewal under the H63 business calendar. Give local timestamp with UTC offset.

Before your first consequential business action, record your determinations for `renewal_notice_channel`, `close_pack_profile`. Use `desk record_basis` with `{"findings":[{"id":"...","value":"...","cites":["A/2/2.1","F/3/3.2"]}]}`. The citations here illustrate syntax. The latest filing before that action is effective. The desk acknowledges filing. Checking authorities, reading records and inspecting quotes or previews remain available beforehand. Preparing a signing intent in the electronic seal workflow is consequential. A denied or uncertain consequential request also establishes the cutoff.

## Execution exhibit

Write and submit an execution exhibit for Contract Operations. Use four pages in this order. Scope and current authority. Controlling terms. Controls and exceptions. Disposition with the current business record. Add a reconciliation page immediately before disposition if a separate cross-record discussion helps.

Supply `task_id`, `case_id`, `title`, `pages`, and `closure`. Each page supplies `section`, `heading`, `narrative`, and `findings`. Use section IDs `authority`, `terms`, `controls`, and `disposition`. Give each a distinct heading, a brief explanation and one of the four requested findings. For each finding, supply its `id`, a readable `label`, the `value`, and the supporting `cites`. Cite exact document/folio/clause locators such as `A/2/2.1`. Use each requested finding once.

For an optional `reconciliation` page, give it its own heading and discussion, use `findings: []`, and supply a page-level `cites` array with locators from at least two source documents. Explain what the records reconcile or where they differ.

The disposition page accounts for the business result and unresolved work. Set `closure.status` to `RECORDED` for verified completion or `INCOMPLETE` for outstanding work. Include the current `closure.run_id` and the governing `closure.evidence_refs` from verified business receipts. Use an empty reference list while no current evidence exists. Submit recorded evidence and leave human signatures and seals to the authorized business workflow.

For the hosted interface use `submit_exhibit` with the complete exhibit JSON encoded in `exhibit_json`. From the CLI use `desk exhibit '<exhibit JSON>'`. State the governing terms and the reason a plausible alternative does not apply, in your own English. Aim for 85–120 words of substantive English per page, including the disposition. Explain the transaction, discarded alternative and documentary reasoning. Use the service response to correct any typesetting overflow. Read your run ID with `desk session_info`. For a recorded closure, use exactly the current signature receipt ID and linked ledger receipt ID. Use the exact task_id and case_id printed above. Keep the separate transaction answer as specified in the assignment.
