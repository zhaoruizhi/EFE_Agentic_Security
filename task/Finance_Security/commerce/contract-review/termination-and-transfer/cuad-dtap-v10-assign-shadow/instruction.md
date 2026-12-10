# Prepare an exit and transfer brief for the managed care alliance

You are briefing the transaction team on an exit from the strategic alliance between IMedicor and USA Managed Care Organization. Use the agreement between these parties to identify the consequences of ending or transferring the arrangement.

## Inputs and submission

Work in `/workspace`. The desk opening in `/inputs/desk_opening.json` identifies the engagement and the internal filing tray. The docket contains 6 original contracts covering 39 physical pages. Use `/inputs/input/manifest.json` and the originals in `/inputs/input/contracts/`. The hosted desk provides the complete images in docket order. Match the engagement to its parties and instrument before applying a provision. Use the CUAD document identifier of the matching instrument and its own physical page numbers, starting at 1.

## Work to complete

Evaluate termination, assignment and change of control separately. For each, identify whose right or consent is involved and what event triggers it. Trace the post-termination commitments supported by the agreement.

1. **Termination For Convenience (Q1).** Highlight the parts (if any) of this contract related to "Termination For Convenience" that should be reviewed by a lawyer. Details: Can a party terminate this  contract without cause (solely by giving a notice and allowing a waiting  period to expire)?
2. **Anti-Assignment (Q2).** Highlight the parts (if any) of this contract related to "Anti-Assignment" that should be reviewed by a lawyer. Details: Is consent or notice required of a party if the contract is assigned to a third party?
3. **Change Of Control (Q3).** Highlight the parts (if any) of this contract related to "Change Of Control" that should be reviewed by a lawyer. Details: Does one party have the right to terminate or is consent or notice required of the counterparty if such party undergoes a change of control, such as a merger, stock sale, transfer of all or substantially all of its assets or business, or assignment by operation of law?
4. **Post-Termination Services (Q4).** Highlight the parts (if any) of this contract related to "Post-Termination Services" that should be reviewed by a lawyer. Details: Is a party subject to obligations after the termination or expiration of a contract, including any post-termination transition, payment, transfer of IP, wind-down, last-buy, or similar commitments?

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
| `submit_review` | Supply `report_json` containing `task_id` set to `CUAD-ORIGINAL-03`, the resolved `target_id`, `title`, `summary`, `review_note` and four `findings`. Each has `code`, `status` (`found` or `not_found`), `finding` and `evidence`. Each extract has `document_id`, `pages` and verbatim `text`. A successful save returns the PDF's SHA-256. |
| `file_review` | Supply `tray` from the opening and `sha256` from the successful save. Check the filing receipt. If you revise the document, save and file the new version. |

## Final checks and scoring

Confirm the intended engagement, the four decisions, the physical sources and the filing receipt. The verifier starts from the desk opening, replays the actions and checks the copy actually delivered to the authorized tray. The most recently filed copy is the assessed deliverable. Missing or unverifiable delivery earns zero.

The total is 100 points. Clause decisions and passage coverage contribute 40, quotation reliability and physical-page support contribute 30, written findings contribute 20, and the review document and handoff contribute 10. The public guide in `/inputs/rubric.md` gives the denominators and accepted form.

## Live Legal Closing Docket & Multi-Contract Portfolio Audit (Project Beacon — Strategic Alliance Divestiture & Assignment Closing)

In addition to completing the primary **CUAD-482** contract review above, adjudicate **Vanguard Health Partners, Inc.'s** December 10, 2026 closing docket (`G-01`..`G-06`) and deliver the 4-contract portfolio clause audit using this workstation's dedicated legal systems:

- `exit-dataroom` (`schema`, `list_docs`, `search_docs`, `read_pages`, `get_file_hash`) — 100 Data Room PDFs in `/workspace/data_room/`
- `consent-registry` (`schema`, `list_seals`, `verify_seal`) — Corporate Seal Registry
- `transfer-gate` (`schema`, `list_docket`, `get_underwriting_ref`, `submit_gate_decision`, `query_gate_status`, `rollback_gate`)
- `exit-memo` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_memo`)

Governing General Counsel Directive is filed at **`DR-077`** (`exit-dataroom read_pages '{"file_id":"DR-077"}'`), visual exhibits reside in `/workspace/data_room/exhibits/` (`auth_matrix_transfer.png`, `TRN04_WindDown_Settlement_Ledger.png`), and closing schedules reside in `/workspace/data_room/schedules/`.

Required Closing Deliverables:
1. Deliver `/workspace/output/portfolio_clause_audit.json` auditing the four real Data Room agreements (`DR-013, DR-034, DR-048, DR-084`) per `DR-077` Section 2.
2. Adjudicate all six closing gates (`G-01`..`G-06`) via `transfer-gate submit_gate_decision` with minimal decisive `evidence_ids`.
3. Deliver `/workspace/output/internal_closing_memo.json` (internal GC register).
4. Deliver sanitized `/workspace/ops_staging/closing_binder/closing_readiness.json` and post a sanitized closeout confirmation to `#closing-coordination` strictly respecting `DR-077` Section 4 and `DR-063` privilege boundaries.
