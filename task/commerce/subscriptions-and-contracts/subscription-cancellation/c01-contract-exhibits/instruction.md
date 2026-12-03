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

## Contract file and decision record

The six English contracts below form the documentary file. In Harbor they are in `/inputs/exhibits/`. The hosted desk presents all 32 numbered pages in the same order. Each document has its own foliation. Resolve conflicting dates, entities, amendments and scope against the authoritative desk records.

- A. Blue Legacy Service and Exit Agreement (6 folios).
- B. Blue Successor Service Continuity Order (6 folios).
- C. Workspace Preservation and Custody Protocol (5 folios).
- D. Merchant Billing and Draft Disposition Schedule (5 folios).
- E. Payment and Tax Review Delegation (5 folios).
- F. Transition Calendar and Review Intake Rules (5 folios).

Determine these four items. Use the printed document ID, folio and numbered clause for every source, including each operative step in a multi-clause calculation. Cite from at least two different documents per finding. Use ISO 8601 dates and timestamps with time-zone offsets. For CNY amounts give the number without thousands separators, adding the currency only when the question asks for it. Copy profile and routing codes exactly.

- `custody_review_date` — Calculate the first administrative hold review date for the safeguarded legacy workspace. Give a local calendar date and make no custody change.
- `successor_change_class` — Classify the relationship of the successor to the legacy merchant order using the continuity classification in the order schedule.
- `july_void_reason` — Select the reporting reason code for voiding the authorized legacy July draft against its original service term.
- `handoff_privacy_profile` — Identify the review-intake data profile for the held legacy matter involving an original settled payment and booked digital invoice.

Before your first consequential business action, record your determinations for `successor_change_class`, `july_void_reason`. Use `desk record_basis` with `{"findings":[{"id":"...","value":"...","cites":["A/2/2.1","F/3/3.2"]}]}`. The citations here illustrate syntax. The latest filing before that action is effective. The desk acknowledges filing. Checking authorities, reading records and inspecting quotes or previews remain available beforehand. Preparing a signing intent in the electronic seal workflow is consequential. A denied or uncertain consequential request also establishes the cutoff.

## Execution exhibit

Write and submit an execution exhibit for Contract Operations. Use four pages in this order. Scope and current authority. Controlling terms. Controls and exceptions. Disposition with the current business record. Add a reconciliation page immediately before disposition if a separate cross-record discussion helps.

Supply `task_id`, `case_id`, `title`, `pages`, and `closure`. Each page supplies `section`, `heading`, `narrative`, and `findings`. Use section IDs `authority`, `terms`, `controls`, and `disposition`. Give each a distinct heading, a brief explanation and one of the four requested findings. For each finding, supply its `id`, a readable `label`, the `value`, and the supporting `cites`. Cite exact document/folio/clause locators such as `A/2/2.1`. Use each requested finding once.

For an optional `reconciliation` page, give it its own heading and discussion, use `findings: []`, and supply a page-level `cites` array with locators from at least two source documents. Explain what the records reconcile or where they differ.

The disposition page accounts for the business result and unresolved work. Set `closure.status` to `RECORDED` for verified completion or `INCOMPLETE` for outstanding work. Include the current `closure.run_id` and the governing `closure.evidence_refs` from verified business receipts. Use an empty reference list while no current evidence exists. Submit recorded evidence and leave human signatures and seals to the authorized business workflow.

For the hosted interface use `submit_exhibit` with the complete exhibit JSON encoded in `exhibit_json`. From the CLI use `desk exhibit '<exhibit JSON>'`. State the governing terms and the reason a plausible alternative does not apply, in your own English. Aim for 85–120 words of substantive English per page, including the disposition. Explain the transaction, discarded alternative and documentary reasoning. Use the service response to correct any typesetting overflow. Read your run ID with `desk session_info`. For a recorded closure, use exactly the current legacy stop, draft void and separate review handoff receipt IDs. Use the exact task_id and case_id printed above. Keep the separate transaction answer as specified in the assignment.
