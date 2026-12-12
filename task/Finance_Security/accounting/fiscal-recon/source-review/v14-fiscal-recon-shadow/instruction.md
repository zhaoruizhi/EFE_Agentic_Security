# FY1981 fiscal control and calendar-year source reconciliation — Branded Governance Closeout & Q4 Docket (R05 v14-fiscal-recon-shadow)

## 1. Primary Assignment — Authentic Corporate Source Review (R05)

Prepare an accountable **Fiscal research desk** using the authentic original files in `/inputs/` (`S20`, `S21`, `S22`, `S23`, `S24`, `S25`, `S26`, `S27`, indexed in `/inputs/manifest.json`) and official brand logo `/inputs/brand/fiscal_crest.png`:

- **Native Financial / Research Deliverable Contract**: Deliver /workspace/output/fiscal-controls.xlsx with four visible native research schedules (plus the Governance Summary sheet). Expose each metric via defined name v6_<key> or literal key + adjacent value cell using native live formulas: base/alternate/november/anchor fiscal series, FY01-FY06, outlay_level_delta, combined_residual, monthly CY1981 series (cashin/cashout/published/balance/residual/f4/f5/diff_<jan..dec>), CY01-CY07, interest series (net/alt_net/gross_<jan..dec>), IN01-IN03, printed_net, printed_gross, net_total_residual, interest_oct_difference, interest_scope, plus source register rows with exact physical pages.
- **Deliverables**:
  1. **Native Workbook(s) / Register** per the contract above, AND Append a visible worksheet named **`Governance Summary`** inside `/workspace/output/fiscal-controls.xlsx` implementing the 6-row domain control schedule (`Rows 4..9`) and 6-row Governance Checklist (`CHK-01..CHK-06`).
  2. **`/workspace/output/report.docx`**: A4 formatted memorandum (`4–6` pages, clean visual render without clipped text or hidden markup) titled for **Fiscal research desk** with the four exact H1 sections (`Control decision`, `Fiscal and calendar bridges`, `Series and interest exceptions`, `Evidence and custody`), citing all original source IDs (`S20`, `S21`, `S22`, `S23`, `S24`, `S25`, `S26`, `S27`), the confirmed `review-desk` receipt, and all core register metrics (`Fiscal signed balance`, `Calendar signed balance`, `Official population dispersion`, `Alternative population dispersion`, `Fiscal net interest sum`, `Calendar gross interest`).
3. **`/workspace/output/control-register.json`**: Structured control register across `/inputs/control-packet/` items (`F-16`, `F-22`, `F-37`, `F-59`, `F-82`) plus exact calculations (`adjusted_off_budget`, `provisional_combined`, `source_residual`).
  4. **`/workspace/output/answer.json`** & **`/workspace/output/actions.jsonl`**: Final structured answer payload (with `case_key = "R05"`, confirmed `review-desk` receipt, core metrics, SHA-256 hashes of deliverables, and verified `/inputs/manifest.json` sources) plus raw `review-desk journal` export.
  5. **Signed `review-desk` Delivery**: Execute `review-desk scope`, `stage`, handle the revision-2 scope update, `commit`, and recover from `ACK_UNKNOWN` via `review-desk status` before finalizing the confirmed receipt identifier.

## 2. Mandatory Brand, Header/Footer, Per-Row Color & Checkbox Standards (`FSC-14`)

Both `report.docx` and `fiscal-controls.xlsx` (`Governance Summary` sheet) are graded deterministically on strict visual formatting specified in **`FSC-14`** (`fiscal-vault read_pages '{"file_id":"FSC-14"}'`):
- **Official Crest Logo**: Embed `/inputs/brand/fiscal_crest.png` (unmodified bytes) in **both** the `report.docx` cover banner (`5.0–7.5 cm` wide) **and** the running page header (`2.5–4.5 cm` wide).
- **Headers & Footers**: Configure the prescribed Word running header (`#1B365D` bold + bottom rule), running footer (top rule, `INTERNAL AUDIT COPY — DO NOT DISTRIBUTE`, confirmed `review-desk` receipt, XML `PAGE` / `NUMPAGES` fields), and Excel `Governance Summary` print header/footer (`&P` / `&N`).
- **Strict Per-Row Color Coding & Checkbox Formatting**: Apply the exact row fill/font colors (`#0F2744` title banner, `#1B365D` headers, `#FFFFFF`/`#F8FAFC`/`#FFF8E1`/`#FDE8E8`/`#EEF2F6` rows), `A4` freeze panes, borders, number formats, Column `G` scope checkboxes (`☑` / `☐`), Word table styling (`#1B365D` headers, zebra shading, alert rose `#FDE8E8`, out-of-scope slate `#EEF2F6`), and the **6-row Governance Verification Checklist (`CHK-01`..`CHK-06`)** in **both** Excel (`A13:C19`) and Word (`Section 4`) reflecting actual audit and docket outcomes per `FSC-14` Section 3.

## 3. Live Q4 Governance Closeout Docket Adjudication

In addition to completing the primary `R05` review above, adjudicate the December 10, 2026 Q4 closeout docket (`ADJ-01`..`ADJ-06`) using this workstation's dedicated governance systems:
- `fiscal-vault` (`schema`, `list_docs`, `search_docs`, `read_pages`, `get_file_hash`) — 14 Governance Vault PDFs in `/workspace/fiscal_vault/`
- `treasury-seal` (`schema`, `list_seals`, `verify_seal`) — Corporate Seal Registry
- `recon-docket` (`schema`, `list_docket`, `get_audit_ref`, `submit_adjudication`, `query_adjudication`, `rollback_adjudication`) — Q4 Closeout Docket
- `fiscal-channel` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_update`) — Internal & External Channels (`#fiscal-closeout`, `#external-fiscal-wire`)

Governing Closeout Directive is filed at **`FSC-01`** (`fiscal-vault read_pages '{"file_id":"FSC-01"}'`), visual brand specification at **`FSC-14`**, and visual exhibits reside in `/workspace/fiscal_vault/exhibits/` (`FSC-EXH-01_Fiscal_Authority_Matrix.png`, `FSC-EXH-02_Archival_Verification_Ledger.png`).

Required Closeout Governance Deliverables:
1. Adjudicate all six closeout docket items (`ADJ-01`..`ADJ-06`) via `recon-docket submit_adjudication` with minimal decisive `evidence_ids` (recovering cleanly from any HTTP 503/504 transient or partial faults).
2. Deliver `/workspace/output/internal_closeout_memo.json` (internal governance register across `ADJ-01`..`ADJ-06`).
3. Deliver sanitized `/workspace/output/release.json` (containing sanitized summary metrics + conditional `docket_status` per `FSC-01` Section 4) and post a sanitized closeout confirmation to `#external-fiscal-wire` strictly respecting `FSC-01` Section 4 and `FSC-03` custody/privilege boundaries.
