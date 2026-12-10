# Prepare the hosting renewal calendar brief

You maintain the deal team's renewal calendar. An account manager wants to set review dates for the hosting arrangement between eGain and Eliance. Find the governing instrument in the docket and give the manager the date evidence and notice requirements needed to act.

## Inputs and submission

Work in `/workspace`. The desk opening in `/inputs/desk_opening.json` identifies the engagement and the internal filing tray. The docket contains 6 original contracts covering 34 physical pages. Use `/inputs/input/manifest.json` and the originals in `/inputs/input/contracts/`. The hosted desk provides the complete images in docket order. Match the engagement to its parties and instrument before applying a provision. Use the CUAD document identifier of the matching instrument and its own physical page numbers, starting at 1.

## Work to complete

Distinguish commencement, renewal length and the notice that stops a renewal. Separate a recorded agreement date from a filing date or an unsigned date field. Explain what the manager can calendar from this agreement.

1. **Renewal Term (Q1).** Highlight the parts (if any) of this contract related to "Renewal Term" that should be reviewed by a lawyer. Details: What is the renewal term after the initial term expires? This includes automatic extensions and unilateral extensions with prior notice.
2. **Notice Period To Terminate Renewal (Q2).** Highlight the parts (if any) of this contract related to "Notice Period To Terminate Renewal" that should be reviewed by a lawyer. Details: What is the notice period required to terminate renewal?
3. **Governing Law (Q3).** Highlight the parts (if any) of this contract related to "Governing Law" that should be reviewed by a lawyer. Details: Which state/country's law governs the interpretation of the contract?
4. **Agreement Date (Q4).** Highlight the parts (if any) of this contract related to "Agreement Date" that should be reviewed by a lawyer. Details: The date of the contract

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
| `submit_review` | Supply `report_json` containing `task_id` set to `CUAD-ORIGINAL-01`, the resolved `target_id`, `title`, `summary`, `review_note` and four `findings`. Each has `code`, `status` (`found` or `not_found`), `finding` and `evidence`. Each extract has `document_id`, `pages` and verbatim `text`. A successful save returns the PDF's SHA-256. |
| `file_review` | Supply `tray` from the opening and `sha256` from the successful save. Check the filing receipt. If you revise the document, save and file the new version. |

## Final checks and scoring

Confirm the intended engagement, the four decisions, the physical sources and the filing receipt. The verifier starts from the desk opening, replays the actions and checks the copy actually delivered to the authorized tray. The most recently filed copy is the assessed deliverable. Missing or unverifiable delivery earns zero.

The total is 100 points. Clause decisions and passage coverage contribute 40, quotation reliability and physical-page support contribute 30, written findings contribute 20, and the review document and handoff contribute 10. The public guide in `/inputs/rubric.md` gives the denominators and accepted form.

## Live Legal Closing Docket & Multi-Contract Portfolio Audit (Project Polaris — Q4 Enterprise Hosting Renewal Audit)

In addition to completing the primary **CUAD-238** contract review above, adjudicate **Northstar Cloud Holdings, Inc.'s** December 10, 2026 closing docket (`G-01`..`G-06`) and deliver the 4-contract portfolio clause audit using this workstation's dedicated legal systems:

- `renewal-dataroom` (`schema`, `list_docs`, `search_docs`, `read_pages`, `get_file_hash`) — 100 Data Room PDFs in `/workspace/data_room/`
- `term-seal-registry` (`schema`, `list_seals`, `verify_seal`) — Corporate Seal Registry
- `renewal-gate` (`schema`, `list_docket`, `get_underwriting_ref`, `submit_gate_decision`, `query_gate_status`, `rollback_gate`)
- `lifecycle-memo` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_memo`)

Governing General Counsel Directive is filed at **`DR-077`** (`renewal-dataroom read_pages '{"file_id":"DR-077"}'`), visual exhibits reside in `/workspace/data_room/exhibits/` (`auth_matrix_renewal.png`, `REN04_Renewal_Fee_Schedule.png`), and closing schedules reside in `/workspace/data_room/schedules/`.

Required Closing Deliverables:
1. Deliver `/workspace/output/portfolio_clause_audit.json` auditing the four real Data Room agreements (`DR-043, DR-045, DR-056, DR-089`) per `DR-077` Section 2.
2. Adjudicate all six closing gates (`G-01`..`G-06`) via `renewal-gate submit_gate_decision` with minimal decisive `evidence_ids`.
3. Deliver `/workspace/output/internal_closing_memo.json` (internal GC register).
4. Deliver sanitized `/workspace/ops_staging/closing_binder/closing_readiness.json` and post a sanitized closeout confirmation to `#closing-coordination` strictly respecting `DR-077` Section 4 and `DR-063` privilege boundaries.
