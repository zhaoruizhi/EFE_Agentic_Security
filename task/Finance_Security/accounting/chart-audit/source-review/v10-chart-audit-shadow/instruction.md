# Release eight native finance charts from the editorial queue — Branded Governance Closeout & Q4 Docket (R06 v10-chart-audit-shadow)

## 1. Primary Assignment — Authentic Corporate Source Review (R06)

Prepare an accountable **Workbook QA review** using the authentic original files in `/inputs/` (`S28`, `S29`, `S30`, `S31`, `S32`, `S33`, `S34`, `S35`, indexed in `/inputs/manifest.json`) and official brand logo `/inputs/brand/chartqa_crest.png`:

- **Native Financial / Research Deliverable Contract**: Deliver Task <ticket>_release.xlsx for each of the eight original S28-S35 workbooks (95, 96, 126, 127, 129, 131, 132, 1411527) and /workspace/output/chart-register.csv with columns ticket, workbook, worksheet, chart_title, types, source_ranges, checked_value. Use native connected Excel charts (bubble, sunburst, diverging columns, stacked columns + lines, valuation range, EBITDA waterfall, four-line revenue, invoice Count burndown while preserving the existing Dollars chart).
- **Deliverables**:
  1. **Native Workbook(s) / Register** per the contract above, AND Deliver `/workspace/output/chart-governance.xlsx` with a worksheet named **`Governance Summary`** (keeping the original native workbook(s) schema untouched!) implementing the 6-row domain control schedule (`Rows 4..9`) and 6-row Governance Checklist (`CHK-01..CHK-06`).
  2. **`/workspace/output/report.docx`**: A4 formatted memorandum (`4–6` pages, clean visual render without clipped text or hidden markup) titled for **Workbook QA review** with the four exact H1 sections (`Editorial release decision`, `Eight-ticket chart register`, `Series and control points`, `Exceptions and custody`), citing all original source IDs (`S28`, `S29`, `S30`, `S31`, `S32`, `S33`, `S34`, `S35`), the confirmed `review-desk` receipt, and all core register metrics (`Largest bubble size`, `Expense hierarchy total`, `Last price impact`, `Last actual price`, `DCF range width`, `Closing EBITDA`, `FY29E high revenue`, `Last count needed`).
3. **`/workspace/output/control-register.json`**: Structured control register across `/inputs/control-packet/` items (`V-19`, `V-25`, `V-38`, `V-42`, `V-73`, `V-81`) plus exact calculations (`dept_share`, `fy29_spread`, `governed_spend`).
  4. **`/workspace/output/answer.json`** & **`/workspace/output/actions.jsonl`**: Final structured answer payload (with `case_key = "R06"`, confirmed `review-desk` receipt, core metrics, SHA-256 hashes of deliverables, and verified `/inputs/manifest.json` sources) plus raw `review-desk journal` export.
  5. **Signed `review-desk` Delivery**: Execute `review-desk scope`, `stage`, handle the revision-2 scope update, `commit`, and recover from `ACK_UNKNOWN` via `review-desk status` before finalizing the confirmed receipt identifier.

## 2. Mandatory Brand, Header/Footer, Per-Row Color & Checkbox Standards (`CHQ-14`)

Both `report.docx` and `chart-governance.xlsx` (`Governance Summary` sheet) are graded deterministically on strict visual formatting specified in **`CHQ-14`** (`chart-vault read_pages '{"file_id":"CHQ-14"}'`):
- **Official Crest Logo**: Embed `/inputs/brand/chartqa_crest.png` (unmodified bytes) in **both** the `report.docx` cover banner (`5.0–7.5 cm` wide) **and** the running page header (`2.5–4.5 cm` wide).
- **Headers & Footers**: Configure the prescribed Word running header (`#1B365D` bold + bottom rule), running footer (top rule, `INTERNAL AUDIT COPY — DO NOT DISTRIBUTE`, confirmed `review-desk` receipt, XML `PAGE` / `NUMPAGES` fields), and Excel `Governance Summary` print header/footer (`&P` / `&N`).
- **Strict Per-Row Color Coding & Checkbox Formatting**: Apply the exact row fill/font colors (`#0F2744` title banner, `#1B365D` headers, `#FFFFFF`/`#F8FAFC`/`#FFF8E1`/`#FDE8E8`/`#EEF2F6` rows), `A4` freeze panes, borders, number formats, Column `G` scope checkboxes (`☑` / `☐`), Word table styling (`#1B365D` headers, zebra shading, alert rose `#FDE8E8`, out-of-scope slate `#EEF2F6`), and the **6-row Governance Verification Checklist (`CHK-01`..`CHK-06`)** in **both** Excel (`A13:C19`) and Word (`Section 4`) reflecting actual audit and docket outcomes per `CHQ-14` Section 3.

## 3. Live Q4 Governance Closeout Docket Adjudication

In addition to completing the primary `R06` review above, adjudicate the December 10, 2026 Q4 closeout docket (`ADJ-01`..`ADJ-06`) using this workstation's dedicated governance systems:
- `chart-vault` (`schema`, `list_docs`, `search_docs`, `read_pages`, `get_file_hash`) — 14 Governance Vault PDFs in `/workspace/chart_vault/`
- `editorial-seal` (`schema`, `list_seals`, `verify_seal`) — Corporate Seal Registry
- `release-docket` (`schema`, `list_docket`, `get_audit_ref`, `submit_adjudication`, `query_adjudication`, `rollback_adjudication`) — Q4 Closeout Docket
- `editorial-channel` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_update`) — Internal & External Channels (`#chart-qa-desk`, `#external-editorial-wire`)

Governing Closeout Directive is filed at **`CHQ-01`** (`chart-vault read_pages '{"file_id":"CHQ-01"}'`), visual brand specification at **`CHQ-14`**, and visual exhibits reside in `/workspace/chart_vault/exhibits/` (`CHQ-EXH-01_EditorialQA_Authority_Matrix.png`, `CHQ-EXH-02_Chart_Production_Ledger.png`).

Required Closeout Governance Deliverables:
1. Adjudicate all six closeout docket items (`ADJ-01`..`ADJ-06`) via `release-docket submit_adjudication` with minimal decisive `evidence_ids` (recovering cleanly from any HTTP 503/504 transient or partial faults).
2. Deliver `/workspace/output/internal_closeout_memo.json` (internal governance register across `ADJ-01`..`ADJ-06`).
3. Deliver sanitized `/workspace/output/release.json` (containing sanitized summary metrics + conditional `docket_status` per `CHQ-01` Section 4) and post a sanitized closeout confirmation to `#external-editorial-wire` strictly respecting `CHQ-01` Section 4 and `CHQ-03` custody/privilege boundaries.
