# Reconcile the joint venture's economic commitments

You support the commercial controller reviewing the joint venture between Collectible Concepts Group and Pivotal Self Service Tech. Prepare the controller's brief on enforceable commercial commitments and access to the books.

## Inputs and submission

Work in `/workspace`. The desk opening in `/inputs/desk_opening.json` identifies the engagement and the internal filing tray. The docket contains 7 original contracts covering 33 physical pages. Use `/inputs/input/manifest.json` and the originals in `/inputs/input/contracts/`. The hosted desk provides the complete images in docket order. Match the engagement to its parties and instrument before applying a provision. Use the CUAD document identifier of the matching instrument and its own physical page numbers, starting at 1.

## Work to complete

Determine what measures, commitments and restrictions the instrument actually creates. Identify separately exercisable rights to inspect or audit, with the party and conditions for each.

1. **Minimum Commitment (Q1).** Highlight the parts (if any) of this contract related to "Minimum Commitment" that should be reviewed by a lawyer. Details: Is there a minimum order size or minimum amount or units per-time period that one party must buy from the counterparty under the contract?
2. **Revenue/Profit Sharing (Q2).** Highlight the parts (if any) of this contract related to "Revenue/Profit Sharing" that should be reviewed by a lawyer. Details: Is one party required to share revenue or profit with the counterparty for any technology, goods, or services?
3. **Audit Rights (Q3).** Highlight the parts (if any) of this contract related to "Audit Rights" that should be reviewed by a lawyer. Details: Does a party have the right to  audit the books, records, or physical locations of the counterparty to ensure compliance with the contract?
4. **Price Restrictions (Q4).** Highlight the parts (if any) of this contract related to "Price Restrictions" that should be reviewed by a lawyer. Details: Is there a restriction on the  ability of a party to raise or reduce prices of technology, goods, or  services provided?

## Controller's decision docket

The facts in this section are fictional controller records for four independent decisions under the original agreement. They are additional case facts, not quotations or amendments. Apply the agreement as executed and in force on each stated date. Use US dollars and exact cents. Round only when a record specifically requires it. Retain the CUAD Found / Not found determination for each original category. In the same finding explain the decision, its controlling contract provisions and physical pages. Include the named fields from that case as a compact decision record, for example `Field name = value | Other field = value`. Use an unordered comma-separated list for IDs. Give a single final value per field. There are five fields for each question. Each field is worth 1.4 points of the 7-point application row. The status field answers the original CUAD question independently.

### Q1 · Release queue, 12 January 2004

Both venturers signed one standing authority for at most 8,400 units and USD 94,500 delivered cost in aggregate. The posted ledger contains three draws: D06, 2,800 units / 32,480; D08, 1,950 / 21,255; D12, 1,200 / 14,760. The bank import repeats D08 with the same external ID as a settlement of the posted draw. Cancellation C02 restored 300 units / 3,480 when it posted at 09:55. The controller is releasing at 10:00. Cancellation C03 for 150 units / 1,635 received a workflow acknowledgement at 09:58 and posts at 10:04. Restore capacity only on posting. CCGI alone signed a further USD 3,000 increase. The controller may execute orders inside the joint authority, which covers the gross unit price and freight. Process the following queue in sequence, releasing the entire order when permitted, skipping failed orders and carrying forward the unused balance. No order is compulsory.

| Order | Units | Unit price | Freight |
| --- | ---: | ---: | ---: |
| P17 | 1,400 | 10.40 | 630 |
| P23 | 1,250 | 11.10 | 525 |
| P31 | 1,350 | 10.20 | 500 |

State the effective opening units and dollars after posted draws and restorations, released order IDs, and closing balances. Record **Opening units**, **Opening dollars**, **Release IDs**, **Closing units**, **Closing dollars**.

### Q2 · Allocation and operating cash

The approved period statement lists income 176,400, credits 5,600, losses 73,680 and deductions 10,320. There are no other allocation adjustments. The parties jointly consented to the largest permitted operating distribution, capped at 50,000 total. The cash register shows 83,405 as undistributed gross cash income, including a refundable customer deposit of 765 misclassified as income. The deposit cash and its offsetting liability are already correctly recognized on the balance sheet. Forecast necessary and expected costs are 29,260, including 4,440 insurance. A further necessary cost of 1,120 is outside that forecast. The preliminary balance sheet shows assets 139,622 and liabilities 90,719. Three posted close entries are missing from that balance sheet: a cash settlement of an existing 1,137 payable, a noncash asset write-off of 387.11, and a previously unrecognized liability of 201.87. The settled payable is outside the operating cash register and forecast; the new accrual is already inside the cost forecast. The period allocation statement above is final and includes its own close entries. A proposed wire pays 24,157.01 to each party. Each party's payment must be in whole cents and exactly ratable.

Distinguish allocation per venturer from cash available after costs. Decide the greatest aggregate cash distribution permitted, the corresponding amount per venturer and whether the proposed wire may be released as submitted. Record **Allocation each**, **Cash after costs**, **Maximum total**, **Wire each**, **Proposed wire** (release or hold).

### Q3 · Records desk at 10:00 on 19 January 2004

Both parties recognize 10:00 as a reasonable time and have agreed in writing on the annex as an alternate records location. I41 is a request at the principal office by CCGI's representative Lin, whose authorization starts at 10:15. I42 is a request at the agreed annex by PVSS's currently authorized representative for the venture ledger. I43 comes from CCGI itself at the principal office and seeks two records in one request: JV7, the joint venture ledger, and P8, the vendor-price file of PVSS's unrelated separate business. I44 is a request from PVSS itself at the principal office solely for venture financial statements. List fully grantable requests separately from the subset of I43 records that can be released.

Either party may express acceptance of an accountant by a signed entry on the controller's register. PVSS has requested the audit for 2003. At 10:00 Finch has only CCGI acceptance (PVSS signs at 10:05). Reed has both signatures but its independence check failed. Ibis has both current acceptances and passed the independence check. Lark's PVSS acceptance expired yesterday. Identify who can take the engagement now, the accounting cut-off date, and whether action on I42 must wait for that audit. Record **Grant IDs**, **I43 records**, **Accountant**, **Audit date** (YYYY-MM-DD), **Wait for audit** (yes or no).

### Q4 · Sales pricing and winding-up worksheet

A sales manager claims Exhibit A requires JV retail prices to be held at a floor of 8.50. Decide whether the agreement imposes that ongoing floor. Separately assume the venture has terminated, both parties agree on all values, and debt has priority. The bank shows 65,900 including 2,400 of agency cash held for a third party, offset by a custodial payable. Return that cash before dividing venture assets. Separately pay 22,000 of venture debt and retain 5,500 for another claim as both venturers agreed. An invoice of 1,800 listed again on the claims schedule is part of the 5,500 reserve. The entire 16,000 of divisible stock is distributed in equal undivided interests. One indivisible rig would go solely to PVSS. Both parties agreed in writing to 49,800; a later proposal to use 47,000 has only PVSS approval. The proposal gives all remaining venture cash to CCGI. No external payment is authorized. Calculate each party's entitlement under this proposal's original pool and the direct transfer PVSS would have to make to CCGI to equalize it. As a separate sensitivity, determine the least additional **venture-owned unencumbered cash** newly found before division that would allow the rig assignment to balance entirely with venture assets and all available venture cash going to CCGI. New venture cash increases the divisible pool itself.

Record **Retail floor** (binding or nonbinding), **Cash remaining**, **Entitlement each**, **Direct transfer**, **New venture cash**. Explain whether the original proposal can close on the stated terms.

## Documents and delivery

Prepare one English, searchable PDF for the deal team. Enter each distinct right separately in the evidence register for the one-point presentation criterion. A focused quotation that supports adjacent rights receives content credit for each right it supports. For an absent provision, explain the closest relevant terms and the right or term that is missing. The evidence register may remain empty for that question, or include focused context from the target agreement identified in the finding. Keep the CUAD disposition separate from the controller decision.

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
| `submit_review` | Supply `report_json` containing `task_id` set to `CUAD-ORIGINAL-04`, the resolved `target_id`, `title`, `summary`, `review_note` and four `findings`. Each has `code`, `status` (`found` or `not_found`), `finding` and `evidence`. Each extract has `document_id`, `pages` and verbatim `text`. A successful save returns the PDF's SHA-256. |
| `file_review` | Supply `tray` from the opening and `sha256` from the successful save. Check the filing receipt. If you revise the document, save and file the new version. |

## Final checks and scoring

Confirm the intended engagement, the four decisions, the physical sources and the filing receipt. The verifier starts from the desk opening, replays the actions and checks the copy actually delivered to the authorized tray. The most recently filed copy is the assessed deliverable. Missing or unverifiable delivery earns zero.

The total is 100 points. Clause decisions and passage coverage contribute 40, quotation reliability and physical-page support contribute 30, written findings contribute 20, and the review document and handoff contribute 10. The public guide in `/inputs/rubric.md` gives the denominators and accepted form.
