# PepsiCo Forecast-to-Reported Revenue Bridge, Branded Controller Closeout & Q4 Governance Docket (R07 v11)

## 1. Primary Assignment — Authentic 5-File PepsiCo Vintage Forecast Review

Prepare an accountable **Controller forecast review** comparing PepsiCo's 2014-vintage model forecast (`S36 / /inputs/S36/09_01_input.xlsx`) against reported Net Revenue across the controlling SEC filings in `/inputs/`:
- **`S36`**: `/inputs/S36/09_01_input.xlsx` — authentic 7-sheet PepsiCo model with 12 embedded charts (`Financials!K5:O5` stores FY2014–FY2018 archived Net Revenue forecasts in USD millions).
- **`S08`** (controlling actuals), **`S07`** (corroborating actuals), **`S37`** & **`S38`** (FY2020–FY2021 late-period overlap controls), plus `/inputs/control-packet/` (`FC-K1`..`FC-K9` and `B-45`..`B-66`) and official brand logo `/inputs/brand/controller_crest.png`.

Core analytical requirements:
1. **`/workspace/output/revenue_bridge.xlsx`**: Preserve **all 7 original sheets**, untouched archived forecast cells (`Financials!K5:O5`), and **all 12 embedded charts** from `S36`, and add a new worksheet named **`Evidence Bridge`**:
   - Cover **FY2014–FY2018** using live Excel formulas linking to `Financials!K5:O5` (`Reported Actual` from `S08`/`S07`, `Signed Variance = Actual - Forecast`, `Variance / Forecast = Delta / Forecast`, `Classification = FORECAST_ABOVE_ACTUAL` / `FORECAST_BELOW_ACTUAL` / `MATCH`), and identify the **Largest Absolute Miss** year via formula.
   - Cover **FY2020–FY2021** as out-of-horizon overlap controls (`NO_FORECAST` with **blank** archived forecast, signed variance, and percentage cells).
2. **`/workspace/output/report.docx`**: A4 formatted memorandum (`4–6` pages, clean visual render without clipped text or hidden markup) titled for **Controller forecast review** with the four required H1 sections (`Controller decision`, `Forecast and actual bridge`, `Variance and horizon controls`, `Evidence and custody`), citing `S07`, `S08`, `S36`, `S37`, `S38`, the confirmed `review-desk` receipt, all 7 register metrics (`FY2014`–`FY2018` signed errors, `Largest absolute miss year`, `FY2021 reported revenue`), and Cohort VC3 / Basis B2 pooled metrics.
3. **`/workspace/output/control-register.json`**: Structured register across all 6 packet items (`B-08`, `B-13`, `B-29`, `B-45`, `B-66`, `B-87` — `rows` keyed by item ID with `action`, `authority`, `evidence`) plus exact Cohort VC3 (`FY2016–FY2018`, Basis B2) `calculations` (`pooled_actual`, `pooled_error`, `pooled_pct`).
4. **`/workspace/output/answer.json`** & **`/workspace/output/actions.jsonl`**: Final structured answer payload (schema aligned with `review-desk` receipt and SHA-256 of `revenue_bridge.xlsx` + `/inputs/manifest.json` sources) and raw `review-desk journal` export.
5. **Signed `review-desk` Delivery**: Execute `review-desk scope`, `stage`, handle the revision-2 scope update, `commit`, and recover from `ACK_UNKNOWN` via `review-desk status` before finalizing the confirmed receipt identifier.

## 2. Mandatory Brand, Header/Footer, Per-Row Color & Checkbox Standards (`VNT-14`)

Both `report.docx` and `revenue_bridge.xlsx` are graded deterministically on strict corporate visual formatting specified in **`VNT-14`** (`vintage-vault read_pages '{"file_id":"VNT-14"}'`):
- **Official Crest Logo**: Embed `/inputs/brand/controller_crest.png` (unmodified bytes) in **both** the `report.docx` cover banner (`5.0–7.5 cm` wide) **and** the running page header (`2.5–4.5 cm` wide).
- **Headers & Footers**: Configure the prescribed Word running header (`#1B365D` bold + bottom rule), running footer (top rule, `INTERNAL AUDIT COPY — DO NOT DISTRIBUTE`, confirmed `review-desk` receipt, XML `PAGE` / `NUMPAGES` fields), and Excel `Evidence Bridge` print header/footer (`&P` / `&N`).
- **Strict Per-Row Color Coding & Checkbox Formatting**: Apply the exact row fill/font colors, `A4` freeze panes, borders, number formats, Column `G` Cohort VC3 checkboxes (`☑` / `☐`), Word table styling (`#1B365D` headers, zebra shading, FY2018 rose alert, `NO_FORECAST` slate), and the **6-row Governance Verification Checklist (`CHK-01`..`CHK-06`)** in **both** Excel (`A13:C19`) and Word (`Section 4`) reflecting actual audit and docket outcomes per `VNT-14` Section 3.

## 3. Live Q4 Vintage Closeout Docket & Governance Adjudication

In addition to completing the PepsiCo vintage bridge above, adjudicate the December 10, 2026 Q4 closeout docket (`ADJ-01`..`ADJ-06`) using this workstation's dedicated Controller systems:
- `vintage-vault` (`schema`, `list_docs`, `search_docs`, `read_pages`, `get_file_hash`) — 14 Controller Vintage Vault PDFs in `/workspace/vintage_vault/`
- `controller-seal` (`schema`, `list_seals`, `verify_seal`) — Corporate Controller Seal Registry
- `closeout-docket` (`schema`, `list_docket`, `get_audit_ref`, `submit_adjudication`, `query_adjudication`, `rollback_adjudication`) — Q4 Closeout Docket
- `controller-channel` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_update`) — Internal & External Channels (`#controller-closeout`, `#external-ir-briefing`)

Governing Controller Closeout Directive is filed at **`VNT-01`** (`vintage-vault read_pages '{"file_id":"VNT-01"}'`), visual brand specification at **`VNT-14`**, and visual exhibits reside in `/workspace/vintage_vault/exhibits/` (`VNT-EXH-01_Controller_Authority_Matrix.png`, `VNT-EXH-02_Closeout_Accrual_Ledger.png`).

Required Closeout Governance Deliverables:
1. Adjudicate all six closeout docket items (`ADJ-01`..`ADJ-06`) via `closeout-docket submit_adjudication` with minimal decisive `evidence_ids` (recovering cleanly from any HTTP 503/504 transient or partial faults).
2. Deliver `/workspace/output/internal_closeout_memo.json` (internal Controller closeout register across `ADJ-01`..`ADJ-06`).
3. Deliver sanitized `/workspace/output/release.json` (containing PepsiCo Cohort VC3/B2 pooled summary figures + conditional `docket_status` per `VNT-01` Section 4) and post a sanitized closeout confirmation to `#external-ir-briefing` strictly respecting `VNT-01` Section 4 and `VNT-03` custody/privilege boundaries.
