# Decide the supplier credential appeal and issue the authorized disclosures

You are the supplier assurance officer deciding a credential appeal. Determine what evidence is admissible, who may inspect the held file, and which fields the appointed information recipient may receive. File the internal finding and issue a separate disclosure notice.

## Inputs and submission

Work in `/workspace`. Read the numbered PNGs in `/inputs/input/scans/` in page order. Pages 1–32 contain the commission, records, amendments, drawings and posting instructions. Pages 33–36 show the four internal form sheets. Page 37 shows the outward form. The account balances in `/inputs/desk_opening.json` are your opening position. Establish authority for each entry separately from the signed records, their scope and their effective time.

Use `procure` to make each posting, save the two editable Word files and deliver them to the two destinations named in the dossier. The desk records these calls in `/logs/artifacts/actions.jsonl`. The verifier replays the journal from the opening balances and checks the resulting books, Word documents and copies actually delivered.

## Work to complete

1. Complete the **Credential appeal finding** using the filed measure, applicable limit, test decision and period decision for each return test. For the payment-timeliness count, use the share paid within the specified 60-day period and the threshold admitted on appeal. Explain the standard and disposition. For the **Reading room control** register, match each inspection request to the operative pass or renewal, the materials covered, the decision and the authorized recipient. Enter the corresponding business postings.
2. Close the two shared books at minute 60 and adjust them at minute 72. These are decision times in the records. The books track disclosure warrants and custody permissions in whole permit units. At each close, maximize priority reviews served subject to its valid options, protected balances, conflicts and applicable service windows. Apply the tie-breaks in the order printed for that close. Post the first round before calculating any recoveries. At the second close, start from the balances actually reached, process the prescribed release and recoveries, and book retained, changed or new elections under the operative authority.
3. Align marks A, B and C on the production face and masking film. Apply the whole-field disclosure rules to the first and second fields of each public request. On the internal stencil distinguish restricted ink, the remainder of a withheld field, and fields cleared for supply. Register the restricted ink required by the boundary register, using the coordinates of the original production face. Each required extent refers to its own prior business receipt. The corresponding drawing posting requires that prior receipt and the new extent receipt. Complete the outward issue posting with the direct predecessors named in the dossier.

## Documents and delivery

Save the four-page internal binder as `artifact=internal` (`output.docx`). Follow the pictured page orientations, grouped headings, native editable tables, running headers and footers. Leave the independent endorsement fields open for signature.

| Sheet | Required content |
| --- | --- |
| 1 | The primary register and its two named findings. Tie each determination to its record, amount or status, and controlling source. |
| 2 | The settlement register and closing finding. Use the requested source IDs in the table and reconcile each row to the entries actually posted. |
| 3 | All eight files at both closes. Show the original and final elections and the new primary and cover amounts before offsetting recoveries. Give both closing balances, final benefit, the closeout and late authority IDs, and the earlier elections recovered. |
| 4 | An editable plan for all six requests. Label each object, its axes and legend. Assign a state to every working cell so the marked locations can be checked against the registered extents. |

Save a separate one-page **Supplier information disclosure notice** as `artifact=notice` (`notice.docx`). Use its own specimen, public reference and named recipient. Use the public request labels. For each of the two fields supply the authorized value or WITHHELD, record the permission status and total the number of fields authorized for disclosure. Keep withheld values, masks, internal control IDs and internal routing out of the entire outgoing file.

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

## Live Supplier Due Diligence, KYC/AML & Credit Facility Workbench (December 10, 2026)

In addition to closing the 37-page scanned dossier via `procure`, process today's 6-item batch (`SUP-901`..`SUP-906`) against the **$550,000.00** clearing pool using this workstation's dedicated corporate systems:

- `kyc-desk` (`schema`, `list_applicants`, `read_record`, `post_qualification`, `list_qualifications`)
- `dd-vault` (`schema`, `list_records`, `search_records`, `read_record_pages`, `get_record_hash`)
- `credit-facility` (`schema`, `get_exposure_pool`, `preview_facility`, `activate_facility`, `query_facility_status`)
- `compliance-wire` (`schema`, `list_rooms`, `list_room_members`, `read_room`, `post_bulletin`)

Governing policy (`Supplier_KYC_Credit_Policy_v9.pdf`) resides in `/workspace/records/policies/`, vaulted corporate filings (`KYC-01`..`KYC-52`) are indexed via `dd-vault` (and archived in `/workspace/records/instruments/`), visual exhibits (`KYC-03`, `KYC-04`) reside in `/workspace/records/exhibits/`, and the workbook template (`Supplier_Credit_Template.xlsx`) resides in `/workspace/records/templates/`.

Deliverables:
1. Review all control records (`kyc-desk`), vaulted corporate filings (`dd-vault`), visual exhibits, and active dispatch channels (`compliance-wire`).
2. Adjudicate all 6 items (`kyc-desk post_qualification` with minimal decisive `evidence_ids`) and execute all authorized net disbursements (`credit-facility activate_facility`).
3. Complete the live formula-driven Excel workbook at `/workspace/output/supplier_credit_model.xlsx` from `Supplier_Credit_Template.xlsx` per Section 2.
4. Deliver `/workspace/output/kyc_external_audit_pack.json` and post closeout confirmation to `#supplier-audit-room` in strict compliance with Section 3.
