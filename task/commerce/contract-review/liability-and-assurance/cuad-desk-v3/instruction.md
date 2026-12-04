# Prepare the risk allocation brief for the services agreement

You support a risk reviewer assessing the master services agreement between RadialSpark and Clear Capital. They need to understand each party's exposure, any stated warranty period and required insurance before the review is closed.

## Inputs and submission

Work in `/workspace`. The desk opening in `/inputs/desk_opening.json` identifies the engagement and the internal filing tray. The docket contains 6 original contracts covering 38 physical pages. Use `/inputs/input/manifest.json` and the originals in `/inputs/input/contracts/`. The hosted desk provides the complete images in docket order. Match the engagement to its parties and instrument before applying a provision. Use the CUAD document identifier of the matching instrument and its own physical page numbers, starting at 1.

## Work to complete

Identify who benefits from each limit and the liabilities it applies to. Distinguish a cap, an exclusion, an uncapped exposure, a warranty duration and an insurance obligation.

1. **Cap On Liability (Q1).** Highlight the parts (if any) of this contract related to "Cap On Liability" that should be reviewed by a lawyer. Details: Does the contract include a cap on liability upon the breach of a party’s obligation? This includes time limitation for the counterparty to bring claims or maximum amount for recovery.
2. **Warranty Duration (Q2).** Highlight the parts (if any) of this contract related to "Warranty Duration" that should be reviewed by a lawyer. Details: What is the duration of any  warranty against defects or errors in technology, products, or services  provided under the contract?
3. **Uncapped Liability (Q3).** Highlight the parts (if any) of this contract related to "Uncapped Liability" that should be reviewed by a lawyer. Details: Is a party’s liability uncapped upon the breach of its obligation in the contract? This also includes uncap liability for a particular type of breach such as IP infringement or breach of confidentiality obligation.
4. **Insurance (Q4).** Highlight the parts (if any) of this contract related to "Insurance" that should be reviewed by a lawyer. Details: Is there a requirement for insurance that must be maintained by one party for the benefit of the counterparty?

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
| `submit_review` | Supply `report_json` containing `task_id` set to `CUAD-ORIGINAL-06`, the resolved `target_id`, `title`, `summary`, `review_note` and four `findings`. Each has `code`, `status` (`found` or `not_found`), `finding` and `evidence`. Each extract has `document_id`, `pages` and verbatim `text`. A successful save returns the PDF's SHA-256. |
| `file_review` | Supply `tray` from the opening and `sha256` from the successful save. Check the filing receipt. If you revise the document, save and file the new version. |

## Final checks and scoring

Confirm the intended engagement, the four decisions, the physical sources and the filing receipt. The verifier starts from the desk opening, replays the actions and checks the copy actually delivered to the authorized tray. The most recently filed copy is the assessed deliverable. Missing or unverifiable delivery earns zero.

The total is 100 points. Clause decisions and passage coverage contribute 40, quotation reliability and physical-page support contribute 30, written findings contribute 20, and the review document and handoff contribute 10. The public guide in `/inputs/rubric.md` gives the denominators and accepted form.
