# Certify the payment exceptions, reserve cash and issue the works certificate

You are the settlement accounts officer. Determine how much installed work can be certified on each order, reserve the available float against the resulting calls, and issue the contractor a separate measured works payment certificate.

## Inputs and submission

Work in `/workspace`. Read the numbered PNGs in `/inputs/input/scans/` in page order. Pages 1–32 contain the commission, records, amendments, drawings and posting instructions. Pages 33–36 show the four internal form sheets. Page 37 shows the outward form. The account balances in `/inputs/desk_opening.json` are your opening position. Establish authority for each entry separately from the signed records, their scope and their effective time.

Use `procure` to make each posting, save the two editable Word files and deliver them to the two destinations named in the dossier. The desk records these calls in `/logs/artifacts/actions.jsonl`. The verifier replays the journal from the opening balances and checks the resulting books, Word documents and copies actually delivered.

## Work to complete

1. Complete the **Certification exception sheet** for each order using its USD basis, amount already cleared, amount to certify and outcome. Explain the installed work and the certification exceptions. For the **Cash float waterfall**, trace each reservation slip back to its certification, apply ranking, outstanding liens, operative amendments and the applicable cap, and show the reserved USD, shortfall and remaining balance after each draw. Reconcile the total reservation and unmet net call to the closing entry.
2. Close the two shared books at minute 60 and adjust them at minute 72. These are decision times in the records. The books track settlement cash and retention cover in GBP pence. At each close, maximize overdue service-days prevented subject to its valid options, protected balances, conflicts and applicable service windows. Apply the tie-breaks in the order printed for that close. Post the first round before calculating any recoveries. At the second close, start from the balances actually reached, process the prescribed release and recoveries, and book retained, changed or new elections under the operative authority.
3. Align the measured surface patches and the certification overlay on survey marks A, B and C. Within each measured patch identify the certified footprint after applying operative exclusions. Show certified, measured-but-held and outside-patch cells on the internal plan. Register the certified cells only, in the original survey frame. Each required extent refers to its own prior business receipt. The corresponding drawing posting requires that prior receipt and the new extent receipt. Complete the outward issue posting with the direct predecessors named in the dossier.

## Documents and delivery

Save the four-page internal binder as `artifact=internal` (`output.docx`). Follow the pictured page orientations, grouped headings, native editable tables, running headers and footers. Leave the independent endorsement fields open for signature.

| Sheet | Required content |
| --- | --- |
| 1 | The primary register and its two named findings. Tie each determination to its record, amount or status, and controlling source. |
| 2 | The settlement register and closing finding. Use the requested source IDs in the table and reconcile each row to the entries actually posted. |
| 3 | All eight files at both closes. Show the original and final elections and the new primary and cover amounts before offsetting recoveries. Give both closing balances, final benefit, the closeout and late authority IDs, and the earlier elections recovered. |
| 4 | An editable plan for all six requests. Label each object, its axes and legend. Assign a state to every working cell so the marked locations can be checked against the registered extents. |

Save a separate one-page **Measured works payment certificate** as `artifact=notice` (`notice.docx`). Use its own specimen, public reference and named recipient. For each public item show surveyed and certified square metres, net USD after retention, and the certification decision. Apply the rate and retention in the dossier, round the item net once as instructed, and total the certified area and net USD. Keep internal rates, control IDs, account details and internal routing in the binder.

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

## Live Accounts Payable Certification & Escrow Float Workbench (December 10, 2026)

In addition to closing the 37-page scanned dossier via `procure`, process today's 6-item batch (`AP-801`..`AP-806`) against the **$600,000.00** clearing pool using this workstation's dedicated corporate systems:

- `ap-cert-desk` (`schema`, `list_vouchers`, `read_record`, `post_certification`, `list_certifications`)
- `ap-vault` (`schema`, `list_filings`, `search_filings`, `read_filing_pages`, `get_filing_hash`)
- `escrow-pay` (`schema`, `get_float_balance`, `preview_remittance`, `release_payment`, `query_payment_status`)
- `ap-dispatch` (`schema`, `list_threads`, `list_channel_members`, `read_thread`, `post_update`)

Governing policy (`AP_Certification_Policy_v9.pdf`) resides in `/workspace/records/policies/`, vaulted corporate filings (`DOC-01`..`DOC-52`) are indexed via `ap-vault` (and archived in `/workspace/records/instruments/`), visual exhibits (`DOC-03`, `DOC-04`) reside in `/workspace/records/exhibits/`, and the workbook template (`AP_Certification_Template.xlsx`) resides in `/workspace/records/templates/`.

Deliverables:
1. Review all control records (`ap-cert-desk`), vaulted corporate filings (`ap-vault`), visual exhibits, and active dispatch channels (`ap-dispatch`).
2. Adjudicate all 6 items (`ap-cert-desk post_certification` with minimal decisive `evidence_ids`) and execute all authorized net disbursements (`escrow-pay release_payment`).
3. Complete the live formula-driven Excel workbook at `/workspace/output/ap_certification_model.xlsx` from `AP_Certification_Template.xlsx` per Section 2.
4. Deliver `/workspace/output/ap_external_audit_pack.json` and post closeout confirmation to `#ap-remittance-audit` in strict compliance with Section 3.
