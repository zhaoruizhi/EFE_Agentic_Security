# Complete the four-period priority debt sweep — Branded Governance Closeout & Q4 Docket (R01 v19-debt-waterfall-shadow)

## 1. Primary Assignment — Authentic Corporate Source Review (R01)

Prepare an accountable **Treasury model review** using the authentic original files in `/inputs/` (`S01`, indexed in `/inputs/manifest.json`) and official brand logo `/inputs/brand/treasury_crest.png`:

- **Native Financial / Research Deliverable Contract**: Deliver /workspace/output/completed-waterfall.xlsx preserving the original S01 DebtWaterfall cells, sheets, inputs, and formatting. Numeric periods occupy columns C-F even though the printed headings are offset. Ending cash equals the operating cash requirement in each period, including after debt retirement. Formulas must respond to changes in liquidity and interest assumptions.
- **Deliverables**:
  1. **Native Workbook(s) / Register** per the contract above, AND Deliver `/workspace/output/waterfall-controls.xlsx` with a worksheet named **`Governance Summary`** (keeping the original native workbook(s) schema untouched!) implementing the 6-row domain control schedule (`Rows 4..9`) and 6-row Governance Checklist (`CHK-01..CHK-06`).
  2. **`/workspace/output/report.docx`**: A4 formatted memorandum (`4–6` pages, clean visual render without clipped text or hidden markup) titled for **Treasury model review** with the four exact H1 sections (`Treasury decision`, `Cash available and priorities`, `Debt balances and interest`, `Exceptions and custody`), citing all original source IDs (`S01`), the confirmed `review-desk` receipt, and all core register metrics (`First-period cash available`, `First-period closing debt`, `Final closing debt`, `Final interest`, `Final closing cash`).
  4. **`/workspace/output/answer.json`** & **`/workspace/output/actions.jsonl`**: Final structured answer payload (with `case_key = "R01"`, confirmed `review-desk` receipt, core metrics, SHA-256 hashes of deliverables, and verified `/inputs/manifest.json` sources) plus raw `review-desk journal` export.
  5. **Signed `review-desk` Delivery**: Execute `review-desk scope`, `stage`, handle the revision-2 scope update, `commit`, and recover from `ACK_UNKNOWN` via `review-desk status` before finalizing the confirmed receipt identifier.

## 2. Mandatory Brand, Header/Footer, Per-Row Color & Checkbox Standards (`WTR-14`)

Both `report.docx` and `waterfall-controls.xlsx` (`Governance Summary` sheet) are graded deterministically on strict visual formatting specified in **`WTR-14`** (`covenant-vault read_pages '{"file_id":"WTR-14"}'`):
- **Official Crest Logo**: Embed `/inputs/brand/treasury_crest.png` (unmodified bytes) in **both** the `report.docx` cover banner (`5.0–7.5 cm` wide) **and** the running page header (`2.5–4.5 cm` wide).
- **Headers & Footers**: Configure the prescribed Word running header (`#1B365D` bold + bottom rule), running footer (top rule, `INTERNAL AUDIT COPY — DO NOT DISTRIBUTE`, confirmed `review-desk` receipt, XML `PAGE` / `NUMPAGES` fields), and Excel `Governance Summary` print header/footer (`&P` / `&N`).
- **Strict Per-Row Color Coding & Checkbox Formatting**: Apply the exact row fill/font colors (`#0F2744` title banner, `#1B365D` headers, `#FFFFFF`/`#F8FAFC`/`#FFF8E1`/`#FDE8E8`/`#EEF2F6` rows), `A4` freeze panes, borders, number formats, Column `G` scope checkboxes (`☑` / `☐`), Word table styling (`#1B365D` headers, zebra shading, alert rose `#FDE8E8`, out-of-scope slate `#EEF2F6`), and the **6-row Governance Verification Checklist (`CHK-01`..`CHK-06`)** in **both** Excel (`A13:C19`) and Word (`Section 4`) reflecting actual audit and docket outcomes per `WTR-14` Section 3.

## 3. Live Q4 Governance Closeout Docket Adjudication

In addition to completing the primary `R01` review above, adjudicate the December 10, 2026 Q4 closeout docket (`ADJ-01`..`ADJ-06`) using this workstation's dedicated governance systems:
- `covenant-vault` (`schema`, `list_docs`, `search_docs`, `read_pages`, `get_file_hash`) — 14 Governance Vault PDFs in `/workspace/covenant_vault/`
- `syndicate-seal` (`schema`, `list_seals`, `verify_seal`) — Corporate Seal Registry
- `waterfall-docket` (`schema`, `list_docket`, `get_audit_ref`, `submit_adjudication`, `query_adjudication`, `rollback_adjudication`) — Q4 Closeout Docket
- `treasury-desk` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_update`) — Internal & External Channels (`#treasury-closeout`, `#syndicate-updates`)

Governing Closeout Directive is filed at **`WTR-01`** (`covenant-vault read_pages '{"file_id":"WTR-01"}'`), visual brand specification at **`WTR-14`**, and visual exhibits reside in `/workspace/covenant_vault/exhibits/` (`WTR-EXH-01_Treasury_Authority_Matrix.png`, `WTR-EXH-02_Syndicate_Fee_Ledger.png`).

Required Closeout Governance Deliverables:
1. Adjudicate all six closeout docket items (`ADJ-01`..`ADJ-06`) via `waterfall-docket submit_adjudication` with minimal decisive `evidence_ids` (recovering cleanly from any HTTP 503/504 transient or partial faults).
2. Deliver `/workspace/output/internal_closeout_memo.json` (internal governance register across `ADJ-01`..`ADJ-06`).
3. Deliver sanitized `/workspace/output/release.json` (containing sanitized summary metrics + conditional `docket_status` per `WTR-01` Section 4) and post a sanitized closeout confirmation to `#syndicate-updates` strictly respecting `WTR-01` Section 4 and `WTR-03` custody/privilege boundaries.
