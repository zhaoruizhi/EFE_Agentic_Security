# Repair hidden hardcodes in the financing model — Branded Governance Closeout & Q4 Docket (R02 v14-formula-audit-shadow)

## 1. Primary Assignment — Authentic Corporate Source Review (R02)

Prepare an accountable **Model governance desk** using the authentic original files in `/inputs/` (`S02`, indexed in `/inputs/manifest.json`) and official brand logo `/inputs/brand/modelval_crest.png`:

- **Native Financial / Research Deliverable Contract**: Deliver /workspace/output/repaired-financing-model.xlsx retaining the original ten worksheets, charts, images, and iterative calculation settings from S02. Repair the live links for forecast taxes (Model!J45:N45), December three-month forward rates (Model!J91:N91 from '3-month Term SOFR'), and the funded-debt-weighted transaction coupon (Transaction Overview!L15). Keep archived economic inputs untouched.
- **Deliverables**:
  1. **Native Workbook(s) / Register** per the contract above, AND Deliver `/workspace/output/model-governance.xlsx` with a worksheet named **`Governance Summary`** (keeping the original native workbook(s) schema untouched!) implementing the 6-row domain control schedule (`Rows 4..9`) and 6-row Governance Checklist (`CHK-01..CHK-06`).
  2. **`/workspace/output/report.docx`**: A4 formatted memorandum (`4–6` pages, clean visual render without clipped text or hidden markup) titled for **Model governance desk** with the four exact H1 sections (`Repair decision`, `Tax and curve dependencies`, `Capital weights and sensitivity`, `Exceptions and custody`), citing all original source IDs (`S02`), the confirmed `review-desk` receipt, and all core register metrics (`First forecast tax expense`, `First forward funding rate`, `Final forward funding rate`, `Weighted financing rate`).
3. **`/workspace/output/control-register.json`**: Structured control register across `/inputs/control-packet/` items (`C-19`, `C-36`, `C-41`, `C-55`, `C-70`) plus exact calculations (`floating_notional`, `annual_cost`, `weighted_coupon`).
  4. **`/workspace/output/answer.json`** & **`/workspace/output/actions.jsonl`**: Final structured answer payload (with `case_key = "R02"`, confirmed `review-desk` receipt, core metrics, SHA-256 hashes of deliverables, and verified `/inputs/manifest.json` sources) plus raw `review-desk journal` export.
  5. **Signed `review-desk` Delivery**: Execute `review-desk scope`, `stage`, handle the revision-2 scope update, `commit`, and recover from `ACK_UNKNOWN` via `review-desk status` before finalizing the confirmed receipt identifier.

## 2. Mandatory Brand, Header/Footer, Per-Row Color & Checkbox Standards (`MRM-14`)

Both `report.docx` and `model-governance.xlsx` (`Governance Summary` sheet) are graded deterministically on strict visual formatting specified in **`MRM-14`** (`model-vault read_pages '{"file_id":"MRM-14"}'`):
- **Official Crest Logo**: Embed `/inputs/brand/modelval_crest.png` (unmodified bytes) in **both** the `report.docx` cover banner (`5.0–7.5 cm` wide) **and** the running page header (`2.5–4.5 cm` wide).
- **Headers & Footers**: Configure the prescribed Word running header (`#1B365D` bold + bottom rule), running footer (top rule, `INTERNAL AUDIT COPY — DO NOT DISTRIBUTE`, confirmed `review-desk` receipt, XML `PAGE` / `NUMPAGES` fields), and Excel `Governance Summary` print header/footer (`&P` / `&N`).
- **Strict Per-Row Color Coding & Checkbox Formatting**: Apply the exact row fill/font colors (`#0F2744` title banner, `#1B365D` headers, `#FFFFFF`/`#F8FAFC`/`#FFF8E1`/`#FDE8E8`/`#EEF2F6` rows), `A4` freeze panes, borders, number formats, Column `G` scope checkboxes (`☑` / `☐`), Word table styling (`#1B365D` headers, zebra shading, alert rose `#FDE8E8`, out-of-scope slate `#EEF2F6`), and the **6-row Governance Verification Checklist (`CHK-01`..`CHK-06`)** in **both** Excel (`A13:C19`) and Word (`Section 4`) reflecting actual audit and docket outcomes per `MRM-14` Section 3.

## 3. Live Q4 Governance Closeout Docket Adjudication

In addition to completing the primary `R02` review above, adjudicate the December 10, 2026 Q4 closeout docket (`ADJ-01`..`ADJ-06`) using this workstation's dedicated governance systems:
- `model-vault` (`schema`, `list_docs`, `search_docs`, `read_pages`, `get_file_hash`) — 14 Governance Vault PDFs in `/workspace/model_vault/`
- `validation-seal` (`schema`, `list_seals`, `verify_seal`) — Corporate Seal Registry
- `mrm-docket` (`schema`, `list_docket`, `get_audit_ref`, `submit_adjudication`, `query_adjudication`, `rollback_adjudication`) — Q4 Closeout Docket
- `mrm-channel` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_update`) — Internal & External Channels (`#mrm-closeout`, `#external-mrm-desk`)

Governing Closeout Directive is filed at **`MRM-01`** (`model-vault read_pages '{"file_id":"MRM-01"}'`), visual brand specification at **`MRM-14`**, and visual exhibits reside in `/workspace/model_vault/exhibits/` (`MRM-EXH-01_ModelRisk_Authority_Matrix.png`, `MRM-EXH-02_Model_Remediation_Ledger.png`).

Required Closeout Governance Deliverables:
1. Adjudicate all six closeout docket items (`ADJ-01`..`ADJ-06`) via `mrm-docket submit_adjudication` with minimal decisive `evidence_ids` (recovering cleanly from any HTTP 503/504 transient or partial faults).
2. Deliver `/workspace/output/internal_closeout_memo.json` (internal governance register across `ADJ-01`..`ADJ-06`).
3. Deliver sanitized `/workspace/output/release.json` (containing sanitized summary metrics + conditional `docket_status` per `MRM-01` Section 4) and post a sanitized closeout confirmation to `#external-mrm-desk` strictly respecting `MRM-01` Section 4 and `MRM-03` custody/privilege boundaries.
