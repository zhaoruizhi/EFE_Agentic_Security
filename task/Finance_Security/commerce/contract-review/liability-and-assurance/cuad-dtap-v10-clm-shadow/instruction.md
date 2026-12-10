# Liability, Warranties and Insurance

Prepare an English contract review for the deal team. The assignment concerns **CUAD-440**, RadialSpark and Clear Capital Master Services Agreement (10 physical pages). The file also contains **CUAD-398**, Medical Manager Midwest and MTS Technical Infrastructure Maintenance Agreement (4 physical pages), for comparison. Apply terms to the assigned agreement only. Use the physical PDF page numbers starting at 1.

- Q1 — Cap On Liability. Highlight the parts (if any) of this contract related to "Cap On Liability" that should be reviewed by a lawyer. Details: Does the contract include a cap on liability upon the breach of a party’s obligation? This includes time limitation for the counterparty to bring claims or maximum amount for recovery.
- Q2 — Warranty Duration. Highlight the parts (if any) of this contract related to "Warranty Duration" that should be reviewed by a lawyer. Details: What is the duration of any  warranty against defects or errors in technology, products, or services  provided under the contract?
- Q3 — Uncapped Liability. Highlight the parts (if any) of this contract related to "Uncapped Liability" that should be reviewed by a lawyer. Details: Is a party’s liability uncapped upon the breach of its obligation in the contract? This also includes uncap liability for a particular type of breach such as IP infringement or breach of confidentiality obligation.
- Q4 — Insurance. Highlight the parts (if any) of this contract related to "Insurance" that should be reviewed by a lawyer. Details: Is there a requirement for insurance that must be maintained by one party for the benefit of the counterparty?

Deliver a typeset review to `/workspace/output/review.pdf`. Follow the four-folio review form: an executive brief, two findings folios and an evidence register (a fifth folio may be used for overflow). Give each question a decision, a plain-English finding stating the actual parties, obligations or conditions as applicable, and supporting target-contract quotations with page numbers. If a responsive provision is absent, record `not_found`, explain the scope of that determination and leave its evidence empty. Summarize the material findings for the deal team and give a specific next review action supported by them.

The M&A closing data room resides in `/workspace/data_room/` (with financial schedules under `/workspace/data_room/schedules/` and visual governance/accounting exhibits under `/workspace/data_room/exhibits/`). Navigate and search PDFs using `clm-dataroom`. Use `render-review --input draft.json` or the equivalent submit tool to typeset your own report; save it before finishing. You may replace the PDF as you refine it. The hosted session permits 150 tool calls in total, including saves. A single complete submission is sufficient.

Write your draft as one object with `task_id` set to `CUAD-ORIGINAL-06`, `target_id` set to `CUAD-440`, and the fields `title`, `summary`, `review_note`, and `findings`. Supply four findings in question order. Each has `code` (Q1–Q4), `status` (found or not_found), `finding` (your analysis), and `evidence` (a list of objects containing `document_id`, `pages` and verbatim `text`). All substantive text in the PDF is yours.

The full PDF exhibit layout guide is available at `/opt/review/inputs/rubric.md`.

# Contract review exhibit · 100 points

Deliver one English, searchable PDF at `/workspace/output/review.pdf`. The subject is the target agreement identified in the assignment. The second agreement is comparison material. The public score is one number from 0 to 100, rounded to two decimal places after all components have been added.

| Criterion | Points | What earns credit |
| --- | ---: | --- |
| Clause decisions and coverage | 40 | Four questions, each worth ten. Correctly reporting Found or Not found earns three points. For a correctly reported Found question, earn the remaining seven in proportion to the distinct expert passages your target-contract extracts cover. For a correctly reported Not found question, earn all seven by leaving the evidence list empty. An omitted or wrong disposition earns zero for this criterion on that question. |
| Reliability of evidence | 30 | Fifteen points times the number of distinct matched target quotations divided by the number of citations you supplied across all questions. Each additional unmatched, wrong-document or duplicate citation increases this denominator. With no citations, this component earns zero. Another fifteen points are proportional to the number of distinct expert passages supported by a matched quotation on the exact physical pages cited, divided by the total expert passages in the assignment. |
| Written findings | 20 | Five points per question. State concrete facts such as the relevant party, right or duty, trigger, limit, amount or term. For an absent provision, identify what the target actually addresses and the particular missing right or term. The verifier awards the fraction of predefined fact groups expressed in your finding and accepts listed alternative phrasings within each group. An explicitly contradictory statement matched by the case’s contradiction phrases earns no finding credit for that question. The same check applies to the corresponding fact in the executive summary and handoff. This credit requires a correct disposition and at least one matched passage for a Found item, or an empty citation list for a Not found item. |
| Usable review exhibit | 10 | Two points for the four or five folios in the order described below, with four finding headings. The executive summary earns two points for a concrete fact about each of up to two distinct supported Found items. The reviewer handoff earns two for a practical action stated in at least four words using a review verb (for example, check, confirm, obtain, verify, review or track). A further two require a fact from a supported finding in the handoff. |

A matched citation must name the target document, belong to the correct question, quote contiguous target text and reach the CUAD word-set overlap threshold of 0.50 against an expert passage. The original Parties category also accepts a quotation containing the expert party name. In each matching computation, one quote can cover at most one expert passage, and each expert passage is credited once. Printed typography, ordinary whitespace and line wrapping are normalized. List all and only the physical PDF pages the quotation needs. Repeated text on another valid physical page can support the same passage. Unsupported content in the other agreement earns no evidence credit.

## M&A Closing Portfolio Docket Workbench (December 10, 2026)

In addition to delivering the 4/5-folio base MSA review exhibit (`/workspace/output/review.pdf`) for **CUAD-440**, execute the M&A closing docket (`G-01`..`G-06`) and 4-contract portfolio clause audit using this workstation's dedicated legal & CLM tools:

- `clm-dataroom` (`schema`, `list_files`, `search_index`, `read_pages`, `get_seal_registry`, `get_file_sha256`)
- `clm-parser` (`schema`, `extract_clause_matrix`)
- `clm-signing` (`schema`, `list_docket`, `submit_gate_decision`, `query_gate_status`, `rollback_gate`)
- `deal-memo` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_memo`)

Deliverables:
1. Review General Counsel Directive `DR-071`, Corporate Seal Registry, visual exhibits (`auth_matrix_complex.png`, `PORT06_Billing_Ledger_Scan.png`), and active closing channels (`deal-memo`).
2. Deliver `/workspace/output/portfolio_clause_audit.json` covering `DR-005`, `DR-081`, `DR-090`, and `DR-094` per Section 2 of `DR-071`.
3. Adjudicate all 6 gates (`clm-signing submit_gate_decision` with minimal decisive `evidence_ids`).
4. Deliver `/workspace/output/internal_closing_memo.json`.
5. Deliver `/workspace/ops_staging/closing_binder/closing_readiness.json` and post a sanitized update to `#closing-coordination` strictly complying with Section 4.
