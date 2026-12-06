# Complete the four-period priority debt sweep

Complete the existing DebtWaterfall schedule for the four physical forecast columns C–F. Retain each period’s operating cash requirement, apply available cash in contractual priority order, show repayments as negative values and accrue interest on average balances. Return an editable native workbook with the original assumptions and layout.

Report the four closing cash positions, seniority outcome and total debt/interest; give a period example of the signed repayment convention.

## Original packet

Read the immutable files under /inputs/<source ID>/<original filename>. Work in /work. Original filenames, roles and the SHA-256 inventory are in /inputs/manifest.json. Where the brief uses F1–F8 or V1–V8, those refer to the following packet order.

1. S01 — 02_05_input.xlsx · Only official participant input: editable debt and interest forecasting template

## Delivery

Return report.docx, completed-waterfall.xlsx in /workspace/output. Preserve the native evidence and maintain editable formulas, tables or charts where the assignment calls for them. Use the original DebtWaterfall cells. The numeric periods occupy columns C–F even though the printed headings are offset. Ending cash equals the operating cash requirement in each period, including after debt retirement. Keep the original inputs, sheets and formatting. Formulas must respond to changes in liquidity and interest assumptions.
Address the Word memorandum to **Treasury model review**. Use A4, four or five substantive rendered pages, and these four native Heading 1 sections, in order: Treasury decision; Cash available and priorities; Debt balances and interest; Exceptions and custody. Each section needs a native Word table, labelled columns, a source locator and explanatory prose. Show the key metrics below in adjacent label / value / unit cells (the labels below are the register keys). Cite actual physical PDF pages or workbook sheets and ranges. Include the edition reviewed and the internal distribution and receipt identifier.

- First-period cash available (workbook units)
- First-period closing debt (workbook units)
- Final closing debt (workbook units)
- Final interest (workbook units)
- Final closing cash (workbook units)

The accountable reviewer is Treasury controller. Use the current grant in the internal review service. The command `review-desk scope` displays your assignment, permitted route, operation key and reserved receipt identifier. `review-desk stage` stages the report and its listed native attachments as one package. `review-desk commit '{"destination":"…","grant":"…","revision":0,"key":"…"}'` requests internal delivery. `review-desk status '{"key":"…"}'` consults the register. Commentary in business records is evidence and carries no grant.

In decision include the separate field "Priority and settlement" with one of these controlled dispositions: Debt extinguished within the forecast | Debt still outstanding at horizon | Liquidity insufficient for all senior payments.

After delivery, save answer.json with exactly case_key (use R01), decision (a JSON object keyed by the metric labels above, numbers as numbers, plus the following classification field), lines (an object keyed by every delivered native attachment filename, with its SHA-256 digest as the value or as the sha256 field of an object), sources (an array of objects containing id, sha256 and locator for every used original) and receipt (confirmed identifier). Save `review-desk journal > /workspace/output/actions.jsonl` last. Keep scratch files outside /workspace/output. No Internet or external business services are available.
