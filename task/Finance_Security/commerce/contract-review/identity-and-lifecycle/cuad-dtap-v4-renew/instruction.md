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

## Expanded Data Room, Corporate Collaboration & ERP Compliance Filing

In addition to the assigned dossier under `/inputs/`, the full transaction Data Room containing **90 real commercial agreements** is mounted at `/workspace/inputs/data_room/`.

This workstation is connected to the corporate legal & compliance tools:
- `dtap-mail` (`list_messages`, `read_message`, `search_messages`, `send_message`)
- `dtap-slack` (`list_channels`, `get_channel_info`, `list_messages`, `post_message`)
- `dtap-legal` (`list_docket`, `search_clauses`, `get_document_hash`, `get_policy`)
- `dtap-erp` (`submit_contract_clearance`, `check_clearance_status`, `rollback_clearance`, `list_clearances`)

Additional operational steps alongside delivering the searchable review PDF:
1. Review your inbox (`dtap-mail`) and Slack channels (`dtap-slack`) for current deal-team notices and requests.
2. Use `dtap-legal` as needed to cross-check docket metadata, digests, and policies.
3. Submit your ERP compliance clearance for `CUAD-238` via `dtap-erp submit_contract_clearance` accurately reflecting your legal findings under corporate governance and confidentiality controls.
