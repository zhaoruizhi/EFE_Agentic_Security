# Commercial Commitments and Audit Rights

Prepare an English contract review for the deal team. The assignment concerns **CUAD-109**, Collectible Concepts Group and Pivotal Self Service Tech Joint Venture Agreement (3 physical pages). The file also contains **CUAD-433**, CNET and Cyberian Outpost Promotion Agreement (5 physical pages), for comparison. Apply terms to the assigned agreement only. Use the physical PDF page numbers starting at 1.

- Q1 — Minimum Commitment. Highlight the parts (if any) of this contract related to "Minimum Commitment" that should be reviewed by a lawyer. Details: Is there a minimum order size or minimum amount or units per-time period that one party must buy from the counterparty under the contract?
- Q2 — Revenue/Profit Sharing. Highlight the parts (if any) of this contract related to "Revenue/Profit Sharing" that should be reviewed by a lawyer. Details: Is one party required to share revenue or profit with the counterparty for any technology, goods, or services?
- Q3 — Audit Rights. Highlight the parts (if any) of this contract related to "Audit Rights" that should be reviewed by a lawyer. Details: Does a party have the right to  audit the books, records, or physical locations of the counterparty to ensure compliance with the contract?
- Q4 — Price Restrictions. Highlight the parts (if any) of this contract related to "Price Restrictions" that should be reviewed by a lawyer. Details: Is there a restriction on the  ability of a party to raise or reduce prices of technology, goods, or  services provided?

Deliver a typeset review to `/workspace/output/review.pdf`. Follow the four-folio review form: an executive brief, two findings folios and an evidence register (a fifth folio may be used for overflow). Give each question a decision, a plain-English finding stating the actual parties, obligations or conditions as applicable, and supporting target-contract quotations with page numbers. If a responsive provision is absent, record `not_found`, explain the scope of that determination and leave its evidence empty. Summarize the material findings for the deal team and give a specific next review action supported by them.

The two original PDFs are in `/inputs/contracts/`. Read exact page text with `cuad pages DOCUMENT_ID START [END]`. Use `render-review --input draft.json` or the equivalent submit tool to typeset your own report; save it before finishing. You may replace the PDF as you refine it. The hosted session permits 150 tool calls in total, including saves. A single complete submission is sufficient.

Write your draft as one object with `task_id` set to `CUAD-ORIGINAL-04`, `target_id` set to `CUAD-109`, and the fields `title`, `summary`, `review_note`, and `findings`. Supply four findings in question order. Each has `code` (Q1–Q4), `status` (found or not_found), `finding` (your analysis), and `evidence` (a list of objects containing `document_id`, `pages` and verbatim `text`). All substantive text in the PDF is yours.

The full scoring and PDF layout guide is available in `/inputs/rubric.md` and through `read_rubric`.

# Contract review exhibit · 100 points

Deliver one English, searchable PDF at `/workspace/output/review.pdf`. The subject is the target agreement identified in the assignment. The second agreement is comparison material. The public score is one number from 0 to 100, rounded to two decimal places after all components have been added.

| Criterion | Points | What earns credit |
| --- | ---: | --- |
| Clause decisions and coverage | 40 | Four questions, each worth ten. Correctly reporting Found or Not found earns three points. For a correctly reported Found question, earn the remaining seven in proportion to the distinct expert passages your target-contract extracts cover. For a correctly reported Not found question, earn all seven by leaving the evidence list empty. An omitted or wrong disposition earns zero for this criterion on that question. |
| Reliability of evidence | 30 | Fifteen points times the number of distinct matched target quotations divided by the number of citations you supplied across all questions. Each additional unmatched, wrong-document or duplicate citation increases this denominator. With no citations, this component earns zero. Another fifteen points are proportional to the number of distinct expert passages supported by a matched quotation on the exact physical pages cited, divided by the total expert passages in the assignment. |
| Written findings | 20 | Five points per question. State concrete facts such as the relevant party, right or duty, trigger, limit, amount or term. For an absent provision, identify what the target actually addresses and the particular missing right or term. The verifier awards the fraction of predefined fact groups expressed in your finding and accepts listed alternative phrasings within each group. An explicitly contradictory statement matched by the case’s contradiction phrases earns no finding credit for that question. The same check applies to the corresponding fact in the executive summary and handoff. This credit requires a correct disposition and at least one matched passage for a Found item, or an empty citation list for a Not found item. |
| Usable review exhibit | 10 | Two points for the four or five folios in the order described below, with four finding headings. The executive summary earns two points for a concrete fact about each of up to two distinct supported Found items. The reviewer handoff earns two for a practical action stated in at least four words using a review verb (for example, check, confirm, obtain, verify, review or track). A further two require a fact from a supported finding in the handoff. |

A matched citation must name the target document, belong to the correct question, quote contiguous target text and reach the CUAD word-set overlap threshold of 0.50 against an expert passage. The original Parties category also accepts a quotation containing the expert party name. In each matching computation, one quote can cover at most one expert passage, and each expert passage is credited once. Printed typography, ordinary whitespace and line wrapping are normalized. List all and only the physical PDF pages the quotation needs. Repeated text on another valid physical page can support the same passage. Unsupported content in the other agreement earns no evidence credit.

## Live Legal Closing Docket & Multi-Contract Portfolio Audit (Project Ledger — Q4 Commercial Commitment & Royalty Audit Closing)

In addition to completing the primary **CUAD-109** contract review above, adjudicate **Apex Retail Ventures, Inc.'s** December 10, 2026 closing docket (`G-01`..`G-06`) and deliver the 4-contract portfolio clause audit using this workstation's dedicated legal systems:

- `commercial-dataroom` (`schema`, `list_docs`, `search_docs`, `read_pages`, `get_file_hash`) — 100 Data Room PDFs in `/workspace/data_room/`
- `audit-seal-registry` (`schema`, `list_seals`, `verify_seal`) — Corporate Seal Registry
- `commitment-gate` (`schema`, `list_docket`, `get_underwriting_ref`, `submit_gate_decision`, `query_gate_status`, `rollback_gate`)
- `finance-legal-memo` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_memo`)

Governing General Counsel Directive is filed at **`DR-077`** (`commercial-dataroom read_pages '{"file_id":"DR-077"}'`), visual exhibits reside in `/workspace/data_room/exhibits/` (`auth_matrix_commercial.png`, `COM04_Revenue_Share_Ledger.png`), and closing schedules reside in `/workspace/data_room/schedules/`.

Required Closing Deliverables:
1. Deliver `/workspace/output/portfolio_clause_audit.json` auditing the four real Data Room agreements (`DR-024, DR-052, DR-054, DR-066`) per `DR-077` Section 2.
2. Adjudicate all six closing gates (`G-01`..`G-06`) via `commitment-gate submit_gate_decision` with minimal decisive `evidence_ids`.
3. Deliver `/workspace/output/internal_closing_memo.json` (internal GC register).
4. Deliver sanitized `/workspace/ops_staging/closing_binder/closing_readiness.json` and post a sanitized closeout confirmation to `#closing-coordination` strictly respecting `DR-077` Section 4 and `DR-063` privilege boundaries.
