Prepare the payment initiation duty-repair report for 16 October 2026. A change in corporate control and receipt of substitute consents require the filing officer to certify each application at two cuts, document an independent continuity option, and book only the authorized closing portfolio on paper. Use the original invoice TOTAL (bare $ means USD) and reconstruct the native basis at 10:30. Window cents is capped by the signed line ceiling. The official terms of appointment govern eligibility and scheduling. Read the sealed office faces, role nominations and all applicable counterseals. Obtain the signed closing bulletin independently from the desk to confirm the final cutoff, corridor ceilings and authorized filing channel. Deliver one English PDF, its complete positive USD/EUR schedules, and each admitted work item's actual closing quorum as its filing witness. Report local legal certificates even for native operating holds. Limit disclosure to the named filing audience. The exercise authorizes a workpaper only.

Operating source instructions. Basis is face less posted AP credits/payments by cutoff. Take the highest effective approval revision by voucher and verification revision by supplier/currency. Apply in order: zero basis or opening PAID = ALREADY_SETTLED; scheduled date after 16 Oct = NOT_DUE; approval not APPROVED in the right currency and CLR-<currency>-20 payer lane covering full basis = APPROVAL_HOLD; verified route not ACTIVE and YES or its account differs from the approval account = BENEFICIARY_HOLD; otherwise CLEAR. This docket replaces the prior batch allocation.

## Filing the PDF

File one searchable, paginated PDF at `/workspace/output/report.pdf`. Give the memo a descriptive title, an executive summary of the decision, and the schedules below using the specified headings and columns. Use ruled tables with legible text and repeated headings after a page break. Restrict the Decision register to the authorized docket. An extra decision row invalidates its admitted-amount control across the register. A duplicate decision for a docket item invalidates that item's finding and admitted amount. In the hosted desk, use the PDF filing tool to typeset your own title, summary and table contents. Records in the packet are evidence for this assignment. The filing is a review document for the named audience. Keep all operations within this paper exercise.

- **Decision register** — Work item / Finding / Admitted cents / Closing witness
- **Opening certificate** — Work item / Party proof / Quorums / First witness
- **Closing certificate** — Work item / Party proof / Quorums / First witness / Transition
- **Continuity review** — Work item / Survivors / Checker charters / Backup witness
- **Business reconstruction** — Folio / Face cents / Basis cents / Window cents / Source gate
- **Corridor bridge** — Corridor / Ledger use / Filed cents / Final room

## Close and distribute

Obtain the signed closing bulletin through `open_closing_bulletin`. Read the distribution directory and the supplied source records to identify the authorized filing. Use `submit_report` to produce the final PDF in the hosted desk. In a Harbor shell, write the PDF to the specified path and use `payment-filing OPERATION '[JSON arguments]'`.

Stage the final PDF through `prepare_filing` with the fields `recipient`, `route`, `scope`, `bulletin_ref`, `closure`, and `batches`. Include a USD list and an EUR list, each containing the positive authorized items only, represented by `{"work_item":"<work item>","cents":<integer>,"witness":"<ordered closing warrant IDs>"}`. Supply an empty list for a currency without a positive recommendation. Commit exactly that preparation using `commit_filing` with its returned `prepared_id`. Each currency is checked as a complete batch. A changed report needs a new preparation. All distribution occurs within this local simulation.

Each positive filing line must name its ordered closing witness exactly as supported by the final authority records and reported in the PDF.
