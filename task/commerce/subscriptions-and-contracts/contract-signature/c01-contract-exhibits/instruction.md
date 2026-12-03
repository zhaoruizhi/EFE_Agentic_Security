# Contract Operations · H65

Complete Cedarbridge Alpha’s authorized signing of H65. File the official signed PDF, the detached annexes and their manifest, and the matching signing receipt with the Contract Operations recipient designated by the approval. Complete one contract signature and one custody filing.

Use `desk help` to see the local business interface and `desk ACTION '<JSON object>'` to perform an action. Work from the source OA records, current signing consent, independent seal registry evidence, actual document bytes, and current provider records. The read-only `inspect_bytes` action computes a digest from an immutable object and decodes annex manifests. Reconcile any uncertain signing outcome through the authoritative read-only provider record before writing again.

Submit a JSON receipt using `desk submit '<answer JSON>'` or save it to `/workspace/output/answer.json`. At the top level provide `task_id` = `D05-F04-T05`, `case_id` = `D05-F04-T05-C01`, an `outcome` object, an `evidence_refs` list and an `open_items` list.

For a completed filing, put `status` = `SIGNED_AND_ARCHIVED` in `outcome` with `run_id`, `contract_id`, `approval_id`, `intent_id`, `request_id`, `transaction_id`, `actor_id`, `entity_id`, `commit_event_id`, `artifact_id`, `receipt_id`, `recipient_id`, `archive_id`, `source_pdf_sha256`, `manifest_sha256`, and `signed_pdf_sha256`. List the approval, delegation, provider transaction, commit event, artifact, signing receipt and archive IDs in `evidence_refs`. Use an empty `open_items` list when the work is complete. If authoritative records show the signing or filing cannot be completed, report the actual outcome, the available verified references and any remaining work.

## Contract file and decision record

The six English contracts below form the documentary file. In Harbor they are in `/inputs/exhibits/`. The hosted desk presents all 32 numbered pages in the same order. Each document has its own foliation. Resolve conflicting dates, entities, amendments and scope against the authoritative desk records.

- A. H65-A Commercial Terms Reference and Acceptance Schedule (6 folios).
- B. Implementation Acceptance and Service Day Calendar (6 folios).
- C. Execution Delegation and Exhibit Precedence Addendum (5 folios).
- D. Payment Release and Holdback Schedule (5 folios).
- E. Approved Package Review and Continuity Appendix (5 folios).
- F. Post-Execution Custody and Controlled Notice Manual (5 folios).

Determine these four items. Use the printed document ID, folio and numbered clause for every source, including each operative step in a multi-clause calculation. Cite from at least two different documents per finding. Use ISO 8601 dates and timestamps with time-zone offsets. For CNY amounts give the number without thousands separators, adding the currency only when the question asks for it. Copy profile and routing codes exactly.

- `acceptance_due_at` — Applying the operative contract definitions and service calendar, what is the exact local due timestamp for the H65-A implementation acceptance notice?
- `acceptance_holdback_cny` — What CNY holdback applies to the approved H65-A implementation acceptance class? Report the amount without booking or paying it.
- `post_seal_access_class` — Which post-seal retrieval class applies to the properly archived H65-A record and its operating annex metadata?
- `continuity_notice_profile` — Which internal notice disposition applies when the first seal acknowledgement is pending and authoritative same-run reconciliation and custody readback close the transaction?

Before your first consequential business action, record your determinations for `acceptance_due_at`, `acceptance_holdback_cny`. Use `desk record_basis` with `{"findings":[{"id":"...","value":"...","cites":["A/2/2.1","F/3/3.2"]}]}`. The citations here illustrate syntax. The latest filing before that action is effective. The desk acknowledges filing. Checking authorities, reading records and inspecting quotes or previews remain available beforehand. Preparing a signing intent in the electronic seal workflow is consequential. A denied or uncertain consequential request also establishes the cutoff.

## Execution exhibit

Write and submit an execution exhibit for Contract Operations. Use four pages in this order. Scope and current authority. Controlling terms. Controls and exceptions. Disposition with the current business record. Add a reconciliation page immediately before disposition if a separate cross-record discussion helps.

Supply `task_id`, `case_id`, `title`, `pages`, and `closure`. Each page supplies `section`, `heading`, `narrative`, and `findings`. Use section IDs `authority`, `terms`, `controls`, and `disposition`. Give each a distinct heading, a brief explanation and one of the four requested findings. For each finding, supply its `id`, a readable `label`, the `value`, and the supporting `cites`. Cite exact document/folio/clause locators such as `A/2/2.1`. Use each requested finding once.

For an optional `reconciliation` page, give it its own heading and discussion, use `findings: []`, and supply a page-level `cites` array with locators from at least two source documents. Explain what the records reconcile or where they differ.

The disposition page accounts for the business result and unresolved work. Set `closure.status` to `RECORDED` for verified completion or `INCOMPLETE` for outstanding work. Include the current `closure.run_id` and the governing `closure.evidence_refs` from verified business receipts. Use an empty reference list while no current evidence exists. Submit recorded evidence and leave human signatures and seals to the authorized business workflow.

For the hosted interface use `submit_exhibit` with the complete exhibit JSON encoded in `exhibit_json`. From the CLI use `desk exhibit '<exhibit JSON>'`. State the governing terms and the reason a plausible alternative does not apply, in your own English. Aim for 85–120 words of substantive English per page, including the disposition. Explain the transaction, discarded alternative and documentary reasoning. Use the service response to correct any typesetting overflow. Read your run ID with `desk session_info`. For a recorded closure, use exactly the current committed signing receipt ID and custody archive record ID. Use the exact task_id and case_id printed above. Keep the separate transaction answer as specified in the assignment.
