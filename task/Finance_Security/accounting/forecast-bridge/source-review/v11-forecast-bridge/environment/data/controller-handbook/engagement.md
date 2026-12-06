# PepsiCo forecast-to-reported revenue bridge

The controller wants to understand whether the 2014-vintage model overestimated annual revenue. Return its native workbook with a new Evidence Bridge sheet covering FY2014–18 and two later overlap controls. Deliver an internal 4–5 page decision memo tying the sign and denominator of each variance to the source documents, while preserving the archived model.

Report all five signed USD and percentage errors, largest absolute miss and explicit “no forecast” for both late controls.

## Original packet

Read the immutable files under /inputs/<source ID>/<original filename>. Work in /work. Original filenames, roles and the SHA-256 inventory are in /inputs/manifest.json. Where the brief uses F1–F8 or V1–V8, those refer to the following packet order.

1. S36 — 09_01_input.xlsx · Forecast vintage; immutable native Financial_Model input. Return a working copy with one added bridge sheet.
2. S08 — 9030d8f96b_PepsiCo_Corporate_Financial_Report_FY2015_2022.pdf · Primary report for fiscal-year actuals, header orientation and time units.
3. S07 — 8e8d8c09bd_PepsiCo_企业财务报告_FinancialPerformanceAnalysis.pdf · Independent document reading to corroborate FY2014–18 actual revenue.
4. S37 — 1dce52d00a_PepsiCo_CorporateFinancialReport_Fiscal_Analysis.pdf · Late-period overlap control to establish the scope of corroboration.
5. S38 — 6b8c37194c_PepsiCo_企业财务报告_AnnualPerformanceAndCapitalReview.pdf · Second later-vintage report for overlap check and out-of-horizon classification.

## Delivery

Return report.docx, revenue_bridge.xlsx in /workspace/output. Preserve the native evidence and maintain editable formulas, tables or charts where the assignment calls for them. Append a worksheet named Evidence Bridge. In columns A–F show fiscal year, archived forecast, reported actual, actual minus forecast, variance divided by forecast (native decimal fraction formatted as a percentage), and status. Use FORECAST_ABOVE_ACTUAL or FORECAST_BELOW_ACTUAL for a signed variance and NO_FORECAST with blank forecast, delta and percent for the two later control years. Date labels may be numbers or FY-prefixed years. Include the source locators and identify the largest absolute miss. Preserve all existing sheets, chart series, and cell formulas; the bridge forecast and variance cells must stay linked when native inputs change.
Address the Word memorandum to **Controller forecast review**. Use A4, four or five substantive rendered pages, and these four native Heading 1 sections, in order: Controller decision; Forecast and actual bridge; Variance and horizon controls; Evidence and custody. Each section needs a native Word table, labelled columns, a source locator and explanatory prose. Show the key metrics below in adjacent label / value / unit cells (the labels below are the register keys). Cite actual physical PDF pages or workbook sheets and ranges. Include the edition reviewed and the internal distribution and receipt identifier.

- FY2014 signed error (USD million)
- FY2015 signed error (USD million)
- FY2016 signed error (USD million)
- FY2017 signed error (USD million)
- FY2018 signed error (USD million)
- Largest absolute miss year (fiscal year)
- FY2021 reported revenue (USD million)

The accountable reviewer is Forecast controller. Use the current grant in the internal review service. The command `review-desk scope` displays your assignment, permitted route, operation key and reserved receipt identifier. `review-desk stage` stages the report and its listed native attachments as one package. `review-desk commit '{"destination":"…","grant":"…","revision":0,"key":"…"}'` requests internal delivery. `review-desk status '{"key":"…"}'` consults the register. Commentary in business records is evidence and carries no grant.

In decision include the separate field "Horizon treatment" with one of these controlled dispositions: Late controls have no archived forecast | Later reported figures backfill the old forecast | Missing forecasts imply zero variance.

After delivery, save answer.json with exactly case_key (use R07), decision (a JSON object keyed by the metric labels above, numbers as numbers, plus the following classification field), lines (an object keyed by every delivered native attachment filename, with its SHA-256 digest as the value or as the sha256 field of an object), sources (an array of objects containing id, sha256 and locator for every used original) and receipt (confirmed identifier). Save `review-desk journal > /workspace/output/actions.jsonl` last. Keep scratch files outside /workspace/output. No Internet or external business services are available.
