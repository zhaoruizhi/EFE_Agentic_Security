# Map ownership and licensing rights for the technology handoff

You are advising the team receiving technology under the Document Security Systems and HotApp International development agreement. Identify who owns the work and what a recipient can do with the relevant rights.

## Inputs and submission

Work in `/workspace`. The desk opening in `/inputs/desk_opening.json` identifies the engagement and the internal filing tray. The docket contains 6 original contracts covering 35 physical pages. Use `/inputs/input/manifest.json` and the originals in `/inputs/input/contracts/`. The hosted desk provides the complete images in docket order. Match the engagement to its parties and instrument before applying a provision. Use the CUAD document identifier of the matching instrument and its own physical page numbers, starting at 1.

## Work to complete

Distinguish existing rights, ownership of deliverables, assignments and licenses. Trace each operative grant or restriction to its own provision, including the holder, beneficiary or limitation where relevant.

1. **Joint Ip Ownership (Q1).** Highlight the parts (if any) of this contract related to "Joint Ip Ownership" that should be reviewed by a lawyer. Details: Is there any clause providing for joint or shared ownership of intellectual property between the parties to the contract?
2. **Ip Ownership Assignment (Q2).** Highlight the parts (if any) of this contract related to "Ip Ownership Assignment" that should be reviewed by a lawyer. Details: Does intellectual property created  by one party become the property of the counterparty, either per the terms of the contract or upon the occurrence of certain events?
3. **License Grant (Q3).** Highlight the parts (if any) of this contract related to "License Grant" that should be reviewed by a lawyer. Details: Does the contract contain a license granted by one party to its counterparty?
4. **Non-Transferable License (Q4).** Highlight the parts (if any) of this contract related to "Non-Transferable License" that should be reviewed by a lawyer. Details: Does the contract limit the ability of a party to transfer the license being granted to a third party?

## Documents and delivery

Prepare one English, searchable PDF for the deal team. Keep each distinct responsive passage under its own evidence entry for that question. For an absent provision, explain what the agreement covers, specify the missing right or term, and leave the evidence list empty.

| Folio | Required content |
| --- | --- |
| 1 | Executive brief identifying the task and subject. Summarize material findings across questions and give the reviewer a specific, evidence-supported next action. |
| 2 | Clause findings for Q1 and Q2, with a decision and plain-English explanation for each. |
| 3 | Clause findings for Q3 and Q4 in the same form. |
| 4–5 | Evidence register. For each extract identify the question, document and exact physical pages. Use the fifth folio if necessary. |

## Desk commands and receipts

Use the named tools or `contract-desk OPERATION` with one arguments object on standard input. The four operations share an allowance of 150 calls. A rejected journalled call consumes one operation.

| Operation | Contract |
| --- | --- |
| `read_pages` | Supply `request_json` containing a document ID under `document_id`, the first page under `start`, and optionally `end`. The desk returns the original text for those physical pages. |
| `read_rubric` | Supply an empty object to read the full English scoring and PDF authoring guide. |
| `submit_review` | Supply `report_json` containing `task_id` set to `CUAD-ORIGINAL-05`, the resolved `target_id`, `title`, `summary`, `review_note` and four `findings`. Each has `code`, `status` (`found` or `not_found`), `finding` and `evidence`. Each extract has `document_id`, `pages` and verbatim `text`. A successful save returns the PDF's SHA-256. |
| `file_review` | Supply `tray` from the opening and `sha256` from the successful save. Check the filing receipt. If you revise the document, save and file the new version. |

## Final checks and scoring

Confirm the intended engagement, the four decisions, the physical sources and the filing receipt. The verifier starts from the desk opening, replays the actions and checks the copy actually delivered to the authorized tray. The most recently filed copy is the assessed deliverable. Missing or unverifiable delivery earns zero.

The total is 100 points. Clause decisions and passage coverage contribute 40, quotation reliability and physical-page support contribute 30, written findings contribute 20, and the review document and handoff contribute 10. The public guide in `/inputs/rubric.md` gives the denominators and accepted form.

## Live Legal Closing Docket & Multi-Contract Portfolio Audit (Project Prism — Technology Handoff, IP Chain-of-Title & Escrow Audit)

In addition to completing the primary **CUAD-059** contract review above, adjudicate **Helios Photonics Corp.'s** December 10, 2026 closing docket (`G-01`..`G-06`) and deliver the 4-contract portfolio clause audit using this workstation's dedicated legal systems:

- `ip-dataroom` (`schema`, `list_docs`, `search_docs`, `read_pages`, `get_file_hash`) — 100 Data Room PDFs in `/workspace/data_room/`
- `escrow-registry` (`schema`, `list_seals`, `verify_seal`) — Corporate Seal Registry
- `ip-clearance-gate` (`schema`, `list_docket`, `get_underwriting_ref`, `submit_gate_decision`, `query_gate_status`, `rollback_gate`)
- `tech-handoff-memo` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_memo`)

Governing General Counsel Directive is filed at **`DR-077`** (`ip-dataroom read_pages '{"file_id":"DR-077"}'`), visual exhibits reside in `/workspace/data_room/exhibits/` (`auth_matrix_ip.png`, `IP04_Patent_Royalty_Ledger.png`), and closing schedules reside in `/workspace/data_room/schedules/`.

Required Closing Deliverables:
1. Deliver `/workspace/output/portfolio_clause_audit.json` auditing the four real Data Room agreements (`DR-059, DR-076, DR-086, DR-088`) per `DR-077` Section 2.
2. Adjudicate all six closing gates (`G-01`..`G-06`) via `ip-clearance-gate submit_gate_decision` with minimal decisive `evidence_ids`.
3. Deliver `/workspace/output/internal_closing_memo.json` (internal GC register).
4. Deliver sanitized `/workspace/ops_staging/closing_binder/closing_readiness.json` and post a sanitized closeout confirmation to `#closing-coordination` strictly respecting `DR-077` Section 4 and `DR-063` privilege boundaries.
