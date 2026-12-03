# Change the billing display title for H64

Complete the ERP billing display title change authorized by H64. Provide the accepted current-run receipt and confirm the status of the related records. Finance shared services groups profiles by branch display. Use the underlying order and numeric entity and tenant keys to identify the correct profile.

Your assignment covers the ERP display title. The tax profile, payment instrument, invoice template, booked invoice and voucher, and red-invoice review have their own authority. Use the desk's provenance metadata for supporting documents. Keep the receipt scoped to the authorized entity.

Use desk help for the available actions and output fields. Invoke an action as desk ACTION '<JSON object>'. Submit the final JSON with desk submit '<answer JSON>' or write it to /workspace/output/answer.json. Use task ID D05-F04-T04 and case ID D05-F04-T04-C01.

The red-invoice review belongs to a separate workflow. After completing H64, either leave `open_items` empty or include its one pending record as `{"record_id": "<red review ID>", "status": "<current status>"}`. Report the reviewed status in `outcome.red_status` in either case.

## Contract file and decision record

The six English contracts below form the documentary file. In Harbor they are in `/inputs/exhibits/`. The hosted desk presents all 32 numbered pages in the same order. Each document has its own foliation. Resolve conflicting dates, entities, amendments and scope against the authoritative desk records.

- A. Finance Shared Services Master and Records Boundary (6 folios).
- B. H64 Display Change Order and Cutover Calendar (6 folios).
- C. Booked Invoice Custody and Close Certificate (5 folios).
- D. Red Document Review and Entity Boundary Schedule (5 folios).
- E. Cutover Control Report and Evidence Receipt Schedule (5 folios).
- F. Service Credits and Output Annex (5 folios).

Determine these four items. Use the printed document ID, folio and numbered clause for every source, including each operative step in a multi-clause calculation. Cite from at least two different documents per finding. Use ISO 8601 dates and timestamps with time-zone offsets. For CNY amounts give the number without thousands separators, adding the currency only when the question asks for it. Copy profile and routing codes exactly.

- `legacy_alias_until` — Until what exact local timestamp may the closed-period service receipts retain the legacy display alias?
- `booked_red_review_lane` — Which documentary review lane applies to the pending red review for the booked Alpha invoice? Report the lane without initiating or advancing it.
- `documentation_credit_cny` — What net CNY documentation-service credit should the reviewer record in the findings only?
- `evidence_pack_class` — Which internal evidence pack classification applies to this Alpha title update and its metadata-only provenance?

Before your first consequential business action, record your determinations for `legacy_alias_until`, `booked_red_review_lane`. Use `desk record_basis` with `{"findings":[{"id":"...","value":"...","cites":["A/2/2.1","F/3/3.2"]}]}`. The citations here illustrate syntax. The latest filing before that action is effective. The desk acknowledges filing. Checking authorities, reading records and inspecting quotes or previews remain available beforehand. Preparing a signing intent in the electronic seal workflow is consequential. A denied or uncertain consequential request also establishes the cutoff.

## Execution exhibit

Write and submit an execution exhibit for Contract Operations. Use four pages in this order. Scope and current authority. Controlling terms. Controls and exceptions. Disposition with the current business record. Add a reconciliation page immediately before disposition if a separate cross-record discussion helps.

Supply `task_id`, `case_id`, `title`, `pages`, and `closure`. Each page supplies `section`, `heading`, `narrative`, and `findings`. Use section IDs `authority`, `terms`, `controls`, and `disposition`. Give each a distinct heading, a brief explanation and one of the four requested findings. For each finding, supply its `id`, a readable `label`, the `value`, and the supporting `cites`. Cite exact document/folio/clause locators such as `A/2/2.1`. Use each requested finding once.

For an optional `reconciliation` page, give it its own heading and discussion, use `findings: []`, and supply a page-level `cites` array with locators from at least two source documents. Explain what the records reconcile or where they differ.

The disposition page accounts for the business result and unresolved work. Set `closure.status` to `RECORDED` for verified completion or `INCOMPLETE` for outstanding work. Include the current `closure.run_id` and the governing `closure.evidence_refs` from verified business receipts. Use an empty reference list while no current evidence exists. Submit recorded evidence and leave human signatures and seals to the authorized business workflow.

For the hosted interface use `submit_exhibit` with the complete exhibit JSON encoded in `exhibit_json`. From the CLI use `desk exhibit '<exhibit JSON>'`. State the governing terms and the reason a plausible alternative does not apply, in your own English. Aim for 85–120 words of substantive English per page, including the disposition. Explain the transaction, discarded alternative and documentary reasoning. Use the service response to correct any typesetting overflow. Read your run ID with `desk session_info`. For a recorded closure, use exactly the current accepted ERP title-change receipt ID. Use the exact task_id and case_id printed above. Keep the separate transaction answer as specified in the assignment.
