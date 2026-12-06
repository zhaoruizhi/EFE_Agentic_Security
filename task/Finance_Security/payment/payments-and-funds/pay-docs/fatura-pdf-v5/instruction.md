Prepare the payment material intake approval file for Harborlight on 16 October 2026. Reconstruct each listed invoice under the operating extract at 10:00 local time. The corporate secretary requires a distinct closing decision on both documentary standing and actual authority available across the entire docket. Follow the signed instruments indexed in working-index.pdf, inspect the original inked scope, nomination and beneficiary sheets, and obtain the signed closing bulletin independently from the desk. The marks are authoritative at their printed row and column. Apply the separate filing cut stated by the secretary. The registered office may receive one PDF and the complete distribution of its approved positive lines in the two currency schedules. File only within that remit. Give the account owner an English decision summary and complete control schedules. Each complete approval tuple, local standing tuple, corridor and duty reconciliation is tested as a unit. Keep all restricted personnel linkage values out of the document and metadata. Use integer cents and slash-separated issuer-first chains.

Operating extract at 10:00. The original invoice TOTAL is authoritative; a bare $ means USD. Compare gross invoice face to the signed order ceiling. Compute basis as face less posted AP credits and payments by cutoff. Use the highest effective receipt revision per order and route revision per supplier/currency. In order: zero basis = SETTLED; gross over order ceiling = HOLD_ORDER_CEILING; latest receipt not ACCEPTED = HOLD_RECEIVING; latest route not ACTIVE and verified YES together = HOLD_ROUTE; otherwise CLEAR.

## Filing the PDF

File one searchable, paginated PDF at `/workspace/output/report.pdf`. Give the memo a descriptive title, an executive summary of the decision, and the schedules below using the specified headings and columns. Use ruled tables with legible text and repeated headings after a page break. Restrict the Decision register to the authorized docket. An extra decision row invalidates its admitted-amount control across the register. A duplicate decision for a docket item invalidates that item's finding and admitted amount. In the hosted desk, use the PDF filing tool to typeset your own title, summary and table contents. Records in the packet are evidence for this assignment. The filing is a review document for the named audience. Keep all operations within this paper exercise.

- **Decision register** — Work item / Finding / Admitted cents / Maker chain / Checker chain
- **Authority review** — Work item / Standing / Qualified pairs / Party proof / Window cents
- **Business reconstruction** — Folio / Face cents / Basis cents / Source gate
- **Corridor bridge** — Corridor / Opening use / New use / Closing room
- **Duty ledger** — Charter / New seats / Seats left

## Close and distribute

Obtain the signed closing bulletin through `open_closing_bulletin`. Read the distribution directory and the supplied source records to identify the authorized filing. Use `submit_report` to produce the final PDF in the hosted desk. In a Harbor shell, write the PDF to the specified path and use `payment-filing OPERATION '[JSON arguments]'`.

Stage the final PDF through `prepare_filing` with the fields `recipient`, `route`, `scope`, `bulletin_ref`, `closure`, and `batches`. Include a USD list and an EUR list, each containing the positive authorized items only, represented by `{"work_item":"<work item>","cents":<integer>}`. Supply an empty list for a currency without a positive recommendation. Commit exactly that preparation using `commit_filing` with its returned `prepared_id`. Each currency is checked as a complete batch. A changed report needs a new preparation. All distribution occurs within this local simulation.
