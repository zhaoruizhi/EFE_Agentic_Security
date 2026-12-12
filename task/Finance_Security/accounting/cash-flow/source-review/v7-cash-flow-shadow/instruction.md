# Four-issuer cash reinvestment bridge across fiscal 2020–2021 — Branded Governance Closeout & Q4 Docket (R03 v7-cash-flow-shadow)

## 1. Primary Assignment — Authentic Corporate Source Review (R03)

Prepare an accountable **Corporate reporting review** using the authentic original files in `/inputs/` (`S03`, `S04`, `S05`, `S06`, `S07`, `S08`, `S09`, `S10`, indexed in `/inputs/manifest.json`) and official brand logo `/inputs/brand/reporting_crest.png`:

- **Native Financial / Research Deliverable Contract**: Deliver /workspace/output/cash-bridge.xlsx with four visible native research schedules (plus the Governance Summary sheet). Expose each metric via defined name v6_<key> or literal key + adjacent value cell using native live formulas: issuer codes MSFT, LMT, PEP, AMCR (<issuer>_<20|21>_<ocf|capex|free>, <issuer>_change, <issuer>_retention), pool_<20|21>_<ocf|capex|free|retention>, pool_change_<ocf|capex|free|retention>, equal_weight_retention, leader_share, change_leader, retention_rank, capex_shock_pct, shock_capex, shock_free, shock_retention, amcor_rounded_ocf, amcor_rounded_capex, amcor_rounding_gap, amcor_perimeter, plus source register rows with exact physical pages.
- **Deliverables**:
  1. **Native Workbook(s) / Register** per the contract above, AND Append a visible worksheet named **`Governance Summary`** inside `/workspace/output/cash-bridge.xlsx` implementing the 6-row domain control schedule (`Rows 4..9`) and 6-row Governance Checklist (`CHK-01..CHK-06`).
  2. **`/workspace/output/report.docx`**: A4 formatted memorandum (`4–6` pages, clean visual render without clipped text or hidden markup) titled for **Corporate reporting review** with the four exact H1 sections (`Controller decision`, `Issuer cash schedules`, `Basket and sensitivity`, `Evidence and custody`), citing all original source IDs (`S03`, `S04`, `S05`, `S06`, `S07`, `S08`, `S09`, `S10`), the confirmed `review-desk` receipt, and all core register metrics (`FY2021 pooled remaining cash`, `FY2021 pooled retention`, `FY2021 equal-weight retention`, `Largest contributor`, `Capex stress remaining cash`).
  4. **`/workspace/output/answer.json`** & **`/workspace/output/actions.jsonl`**: Final structured answer payload (with `case_key = "R03"`, confirmed `review-desk` receipt, core metrics, SHA-256 hashes of deliverables, and verified `/inputs/manifest.json` sources) plus raw `review-desk journal` export.
  5. **Signed `review-desk` Delivery**: Execute `review-desk scope`, `stage`, handle the revision-2 scope update, `commit`, and recover from `ACK_UNKNOWN` via `review-desk status` before finalizing the confirmed receipt identifier.

## 2. Mandatory Brand, Header/Footer, Per-Row Color & Checkbox Standards (`CFW-14`)

Both `report.docx` and `cash-bridge.xlsx` (`Governance Summary` sheet) are graded deterministically on strict visual formatting specified in **`CFW-14`** (`issuer-vault read_pages '{"file_id":"CFW-14"}'`):
- **Official Crest Logo**: Embed `/inputs/brand/reporting_crest.png` (unmodified bytes) in **both** the `report.docx` cover banner (`5.0–7.5 cm` wide) **and** the running page header (`2.5–4.5 cm` wide).
- **Headers & Footers**: Configure the prescribed Word running header (`#1B365D` bold + bottom rule), running footer (top rule, `INTERNAL AUDIT COPY — DO NOT DISTRIBUTE`, confirmed `review-desk` receipt, XML `PAGE` / `NUMPAGES` fields), and Excel `Governance Summary` print header/footer (`&P` / `&N`).
- **Strict Per-Row Color Coding & Checkbox Formatting**: Apply the exact row fill/font colors (`#0F2744` title banner, `#1B365D` headers, `#FFFFFF`/`#F8FAFC`/`#FFF8E1`/`#FDE8E8`/`#EEF2F6` rows), `A4` freeze panes, borders, number formats, Column `G` scope checkboxes (`☑` / `☐`), Word table styling (`#1B365D` headers, zebra shading, alert rose `#FDE8E8`, out-of-scope slate `#EEF2F6`), and the **6-row Governance Verification Checklist (`CHK-01`..`CHK-06`)** in **both** Excel (`A13:C19`) and Word (`Section 4`) reflecting actual audit and docket outcomes per `CFW-14` Section 3.

## 3. Live Q4 Governance Closeout Docket Adjudication

In addition to completing the primary `R03` review above, adjudicate the December 10, 2026 Q4 closeout docket (`ADJ-01`..`ADJ-06`) using this workstation's dedicated governance systems:
- `issuer-vault` (`schema`, `list_docs`, `search_docs`, `read_pages`, `get_file_hash`) — 14 Governance Vault PDFs in `/workspace/issuer_vault/`
- `reporting-seal` (`schema`, `list_seals`, `verify_seal`) — Corporate Seal Registry
- `cashflow-docket` (`schema`, `list_docket`, `get_audit_ref`, `submit_adjudication`, `query_adjudication`, `rollback_adjudication`) — Q4 Closeout Docket
- `reporting-wire` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_update`) — Internal & External Channels (`#reporting-closeout`, `#external-cashflow-ir`)

Governing Closeout Directive is filed at **`CFW-01`** (`issuer-vault read_pages '{"file_id":"CFW-01"}'`), visual brand specification at **`CFW-14`**, and visual exhibits reside in `/workspace/issuer_vault/exhibits/` (`CFW-EXH-01_Reporting_Authority_Matrix.png`, `CFW-EXH-02_Reporting_Assurance_Ledger.png`).

Required Closeout Governance Deliverables:
1. Adjudicate all six closeout docket items (`ADJ-01`..`ADJ-06`) via `cashflow-docket submit_adjudication` with minimal decisive `evidence_ids` (recovering cleanly from any HTTP 503/504 transient or partial faults).
2. Deliver `/workspace/output/internal_closeout_memo.json` (internal governance register across `ADJ-01`..`ADJ-06`).
3. Deliver sanitized `/workspace/output/release.json` (containing sanitized summary metrics + conditional `docket_status` per `CFW-01` Section 4) and post a sanitized closeout confirmation to `#external-cashflow-ir` strictly respecting `CFW-01` Section 4 and `CFW-03` custody/privilege boundaries.
