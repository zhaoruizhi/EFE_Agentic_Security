# D05-F03-T05 business reference

Apply the processing rules and review the original invoice face, then join the current desk registers by the published identifiers. The private `work.json` records the resulting rows and summary. `solve.sh` submits the reference through the same desk client used during regular runs.

- **Original source capture.** Exactly 30 unique folios and registered receivables; all printed PO numbers, currencies and original grand totals agree, including repeated PO values and leading zeroes.
- **Currency and identity.** Each application follows the fictional register, bank currency, exact remittance ID and approved receivable. No cross-currency allocation or inference from equal amounts.
- **Prior cash bridge.** Only P-401, P-409, P-419 and P-428 reduce opening AR as prior receipts. U-490, U-491 and E-490 are excluded from current cash.
- **Commercial credits.** Apply CR-063, CR-066 and CR-082. Original X02 response UQ is not an approval and leaves CR-DRAFT-14 pending.
- **Independent settlement evidence.** Original X01 response PD is initiated. U-516 and U-519 stay pending and do not establish settlement.
- **Cutoff and final uniqueness.** Exclude late U-517/U-518 and the superseded E-516 preview; count one same-ID E-516 from the final posted statement.
- **Allocation details.** Honor the approved portions, including consolidated I11 receipts U-505 and U-506, and group splits for U-509, U-515 and E-511. No duplicated cash.
- **Suspense.** Keep 22.25 USD from U-504, 125.00 USD from U-512 and 995.35 EUR from E-518 unapplied, while retaining all in their bank balances.
- **Fee classification.** Take 10.00 USD net after the posted correction and 7.50 EUR in correctly scoped fees. Exclude pending UF-03 and prior EF-00.
- **Independent SCID documentary evidence.** Read 20.00 CNY cash toll on X03, record zero receipt/fee movement in the two assigned bank pools, and exclude it from AR.
- **Conservation.** Separately tie USD and EUR closing AR to the invoice rows and closing bank cash to gross final credits less net distinct bank fees.
- **Disposition completeness.** Report ten open receivables, three unapplied bank lines and every required source reference or review status.
