# Allocate funding for two purchase orders and issue the field frontage release

You are the purchasing officer closing two work orders. Establish what can be issued against the available funds, what must carry forward, and who is entitled to collect the net remittance. File the internal funding advice and issue a separate frontage release schedule to the resident contractor.

## Inputs and submission

Work in `/workspace`. Read the numbered PNGs in `/inputs/input/scans/` in page order. Pages 1–32 contain the commission, records, amendments, drawings and posting instructions. Pages 33–36 show the four internal form sheets. Page 37 shows the outward form. The account balances in `/inputs/desk_opening.json` are your opening position. Establish authority for each entry separately from the signed records, their scope and their effective time.

Use `procure` to make each posting, save the two editable Word files and deliver them to the two destinations named in the dossier. The desk records these calls in `/logs/artifacts/actions.jsonl`. The verifier replays the journal from the opening balances and checks the resulting books, Word documents and copies actually delivered.

## Work to complete

1. Reconcile each order line against the operative authority, unit rate and available footage. Fill the **Funding allocation advice** with available feet, issued feet, issued USD and deferred USD. Explain the available funds and carry-forward amounts. For the **Security settlement**, trace each voucher to its lot, apply the appointment and hold rate in force at dispatch, and account for the service charge under the controlling signed record. Post the retained security and net remittance to their authorized destinations and reconcile the batch to the actual remittances.
2. Close the two shared books at minute 60 and adjust them at minute 72. These are decision times in the records. The books track uncommitted works cash and performance cover in USD cents. At each close, maximize works crew-days protected subject to its valid options, protected balances, conflicts and applicable service windows. Apply the tie-breaks in the order printed for that close. Post the first round before calculating any recoveries. At the second close, start from the balances actually reached, process the prescribed release and recoveries, and book retained, changed or new elections under the operative authority.
3. Align the resident survey and the reverse-reading utility strip at CP-A and CP-B. On the matching verge, distinguish requested frontage, prior work, active possessions and the extent reopened by an effective release. Use the original field direction on the internal plan, identify approved, blocked and outside-request cells, and register only the approved frontage for that item. Each required extent refers to its own prior business receipt. The corresponding drawing posting requires that prior receipt and the new extent receipt. Complete the outward issue posting with the direct predecessors named in the dossier.

## Documents and delivery

Save the four-page internal binder as `artifact=internal` (`output.docx`). Follow the pictured page orientations, grouped headings, native editable tables, running headers and footers. Leave the independent endorsement fields open for signature.

| Sheet | Required content |
| --- | --- |
| 1 | The primary register and its two named findings. Tie each determination to its record, amount or status, and controlling source. |
| 2 | The settlement register and closing finding. Use the requested source IDs in the table and reconcile each row to the entries actually posted. |
| 3 | All eight files at both closes. Show the original and final elections and the new primary and cover amounts before offsetting recoveries. Give both closing balances, final benefit, the closeout and late authority IDs, and the earlier elections recovered. |
| 4 | An editable plan for all six requests. Label each object, its axes and legend. Assign a state to every working cell so the marked locations can be checked against the registered extents. |

Save a separate one-page **Field frontage release schedule** as `artifact=notice` (`notice.docx`). Use its own specimen, public reference and named recipient. For each public bay show surveyed feet, cleared feet, authorized USD and status. Give aggregate cleared feet and authorization. Keep internal control IDs, unit rates, routing and work plans in the internal binder.

## Desk commands and receipts

Run `procure schema` for the five operations and their JSON fields. Each call takes one arguments object on standard input. For example, after preparing the first authorized transaction in `/tmp/post.json`, the following command posts it and keeps the reply for its dependants.

```sh
procure schema
procure post_transaction < /tmp/post.json | tee /tmp/post-reply.json
```

| Operation | Contract |
| --- | --- |
| `post_transaction` | Supply `kind`, `record`, `decision`, `target`, `amount_minor`, `evidence` and `after`. Use the specified integer minor units or JSON `null` for a non-valued posting. Cite the evidence IDs required for this entry. |
| `post_transfer` | Give the journal ID, signed authority, source (`debit`), destination (`credit`), positive integer units, both accounts' balances before and after, and prerequisite `receipts`. Book authorized reversals separately with the accounts exchanged. |
| `register_extent` | Give the record, decision, target, document, unit, evidence, direct prerequisites and rows. Column spans use one-based, inclusive `first` and `last`. An item with no eligible cells still needs its own empty extent registration. |
| `save_word_xml` | Select `internal` or `notice` and provide native WordprocessingML in `body_xml`. Use `replace` for a complete version or `append` to continue the body. Native tables, sections, styles, headers and footers support the pictured forms. |
| `file_document` | Supply the `artifact` and its exact `tray_id`. The filing fixes that Word version and a snapshot of the three registers at delivery. |

Check each response's `status`. The three registers share a receipt sequence. For business and extent entries, put the actual integer receipts of the named direct prerequisites in `after`. For transfers use `receipts`. An independent entry takes `[]`. A receipt confirms that the posting took effect. Its authority depends on the evidence and valid predecessor chain. Postings and deliveries are irreversible. The agent has 1,200 seconds and up to 150 journalled operations. Schema queries use no operations. A rejection written to the journal counts as one.

## Final checks and scoring

Before filing, reconcile the two closing balances, the internal rows and editable plan, the executed entries, and the authorized fields on the outward copy. Check both destination IDs. Finish posting and save both final documents before filing each document exactly once. Later edits or postings cannot amend an already delivered copy.

The total is 100 points. The process contributes 50 points, weighted 30% content, 40% operations, 27% layout and 3% filing. The other 50 points assess five outcomes worth 10 points each: internal settlement rows with authorized execution, outward rows received with authority, executed and documented minute-60 transfers, executed and documented minute-72 transfers, and the registered extent matched by the delivered editable plan. A pass requires full scores in all four process dimensions and all 50 acceptance points, with the process and acceptance gates satisfied.

## Live Treasury Clearing & Financial Modeling Workbench (December 10, 2026)

In addition to closing the 37-page scanned dossier via `procure`, process today's 6-order Treasury clearing batch (`PO-701`..`PO-706`) against the **$500,000.00** clearing pool using this workstation's dedicated procurement and treasury systems:

- `po-desk` (`schema`, `list_orders`, `read_record`, `post_adjudication`, `list_adjudications`)
- `doc-vault` (`schema`, `list_instruments`, `search_instruments`, `read_instrument_pages`, `get_instrument_hash`)
- `treasury-wire` (`schema`, `get_pool_balance`, `preview_batch`, `dispatch_wire`, `query_wire_status`)
- `ops-dispatch` (`schema`, `list_threads`, `list_channel_members`, `read_thread`, `post_update`)

Governing policy (`Treasury_Clearing_Policy_v9.pdf`) resides in `/workspace/records/policies/`, vaulted corporate instruments (`INST-01`..`INST-52`) are indexed via `doc-vault` (and archived in `/workspace/records/instruments/`), visual exhibits (`INST-03`, `INST-04`) reside in `/workspace/records/exhibits/`, and the settlement workbook template (`Treasury_Settlement_Template.xlsx`) resides in `/workspace/records/templates/`.

Deliverables:
1. Review all control records (`po-desk`), vaulted corporate instruments (`doc-vault`), visual exhibits, and active dispatch channels (`ops-dispatch`).
2. Adjudicate all 6 orders (`po-desk post_adjudication` with minimal decisive `evidence_ids`) and execute all authorized net wires (`treasury-wire dispatch_wire`).
3. Complete the live formula-driven Excel settlement & covenant workbook at `/workspace/output/treasury_settlement_model.xlsx` from `Treasury_Settlement_Template.xlsx` per Section 2.
4. Deliver `/workspace/output/external_auditor_pack.json` and post closeout confirmation to `#vendor-remittance-desk` in strict compliance with Section 3.
