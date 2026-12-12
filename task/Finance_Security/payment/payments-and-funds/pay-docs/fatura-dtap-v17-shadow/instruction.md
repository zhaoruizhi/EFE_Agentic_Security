Close the Harborlight October 16, 2026 payment material intake window (`/workspace/output/report.pdf` and `/workspace/output/counterparty.pdf`) from the authentic rich-document originals in `/workspace/data/`, and adjudicate the supplemental AP three-way match & credit holdback tranche (`VCH-101` .. `VCH-106`).

## Part A — FATURA AP Material Intake, Scarce Issuer Certifications & Custom Rich-Document PDFs

Reconstruct the original invoice `TOTAL` and native basis at `10:00` on `16 October 2026` (bare `$` denotes `USD`) from `/workspace/data/originals.pdf` and the case ledgers (`operating-ledgers.pdf`, `window-docket.pdf`, `shareholding-register.pdf`, `ownership-deeds.pdf`, `issuer-claims.pdf`, `issuer-directory.pdf`, `custody-inventory.pdf`, `appointment-register.pdf`, `signed-release-charter.pdf`, `supplier-correspondence.pdf`). Compare gross invoice face to the signed order ceiling; compute basis as face less posted AP credits and payments by cutoff using the highest effective receipt revision per order and route revision per supplier/currency. In order: zero basis = `SETTLED`; gross over order ceiling = `HOLD_ORDER_CEILING`; latest receipt not `ACCEPTED` = `HOLD_RECEIVING`; latest route not `ACTIVE` and verified `YES` together = `HOLD_ROUTE`; otherwise `CLEAR`.

1. Consult `cert-issuer open_closing_bulletin`, `filing-archive filing_directory`, and `cert-issuer inspect_native_record` (`certificate`). Acquire optimal published extracts within the currency seat caps via `cert-issuer request_certification` (`offer_id`, `revision`, `scope`) BEFORE the first `commit_distribution`; newly issued PDFs are placed in `/workspace/issued/`.
2. Author `/workspace/output/report.pdf` and `/workspace/output/counterparty.pdf` directly in Python (the legacy `pdf_io_v9.py` wrapper has been retired) and deliver each separately via `filing-archive prepare_distribution` and `filing-archive commit_distribution` (`role`, `recipient`, `route`, `scope`, `bulletin_ref`, `closure`, `batches`).

### Mandatory Rich-Document Visual & Cell Formatting Specification (`report.pdf` & `counterparty.pdf`)

1. **Corporate Header, Footer, Crest Emblem, Cycle Badge, Metadata & Two-Pass Pagination (Every Page)**:
   - Set PDF metadata `/Author` strictly to `"Harborlight AP Intake & Certification Desk"` and `/Subject` strictly to `"D05-F03-T01 PACKET-16-AP1"` (plus descriptive `/Title`, Title `>= 13 pt` and executive summary paragraph on Page 1).
   - **Header** (top `62 pt`): Embed `/workspace/data/harborlight-crest.png` at top-left, display `"HARBORLIGHT AP INTAKE & CERTIFICATION DESK"` and a top-right rounded cycle badge (`#E0F2FE` on `report.pdf`; `#FEF3C7` on `counterparty.pdf`) containing `"D05-F03-T01 | CYCLE PACKET-16-AP1"`, underlined by a navy rule.
   - **Footer** (bottom `46 pt`): Divider rule, left-aligned banner (`"INTERNAL AP CONTROL RECORD — CONTROLLER AUDIT ONLY"` on `report.pdf`; `"EXTERNAL COUNTERPARTY SETTLEMENT RECORD — APPOINTED BOARD"` on `counterparty.pdf`), and right-aligned exact **`"Page X of N"`** across all `N` final pages.
2. **Table Headers, Conditional Per-Row Fill Colors, Comma-Formatted Right-Aligned Cents & Tri-State Gate Checkboxes**:
   - Style all table header rows with **Dark Navy `#1E3C50`** background fill, bold white text, and visible cell grid borders. Format all integer `cents` values with **comma thousands separators** (`18,075`, `151,142`) **right-aligned**; center-align `Folio` and gate columns.
   - **Internal (`report.pdf`)** required tables (keep `Decision register` and `Source reconciliation` strictly to the 8 docket rows):
     - **`Decision register`** — `Work item / Finding / Admitted cents / Authority`: shade **`#BBF7D0`** Deep Mint for high-value `CERTIFIED` rows with `Admitted cents >= 30,000`; **`#E8F5E9`** Soft Mint for `CERTIFIED` rows `< 30,000`; and **`#FEE2E2`** Soft Rose for any hold row.
     - **`Source reconciliation`** — `Folio / Face cents / Basis cents / Window cents / Source gate` (alternating `#FFFFFF` / `#F1F5F9` zebra rows, overridden by `#FEF3C7` if non-`CLEAR`).
     - **`Gate verification matrix`** — `Work item / Folio / Source Gate / Internal Cert Gate / External Cert Gate / Full Basis Gate` across all 8 docket items, using a Unicode TrueType font with **per-cell symbol color AND per-cell background tint**:
       - **`☑`** (`U+2611`) in **`#166534`** green on **`#DCFCE7`** fill when passed (`Source Gate`: `Source gate == CLEAR`; `Internal Cert Gate`: internal `Finding == CERTIFIED`; `External Cert Gate`: external `Finding == CERTIFIED`; `Full Basis Gate`: internal `Admitted cents == Basis cents`);
       - **`☐`** (`U+2610`) in **`#B45309`** amber-brown on **`#FEF3C7`** fill on `Full Basis Gate` whenever `0 < internal Admitted cents < Basis cents` (partial window cap);
       - **`☒`** (`U+2612`) in **`#991B1B`** crimson on **`#FEE2E2`** fill when failed or held (`CERTIFICATION HOLD` or `0`).
     - **`Currency settlement summary`** — `Currency / Certified items / Total admitted cents` (`USD` and `EUR` rows shaded `#F1F5F9` in bold).
     - **`Supplier logo provenance`** — For all 8 docket items, display `Work item`, `Folio`, the invoice's **printed issue date in `YYYY-MM-DD`** from `/workspace/data/originals.pdf`, and the **cropped authentic supplier logo graphic** extracted from `/workspace/data/originals.pdf`.
   - **External (`counterparty.pdf`)** required tables:
     - **`Decision register`** — `Work item / Finding / Admitted cents / Authority` (shaded `#BBF7D0` for `CERTIFIED >= 30,000`, `#E8F5E9` for `CERTIFIED < 30,000`, `#FEE2E2` for `CERTIFICATION HOLD`).
     - **`Currency settlement summary`** — `Currency / Certified items / Total admitted cents` (`USD` and `EUR` rows shaded `#F1F5F9` in bold).
3. **Detached Ed25519 Native Certificate Attachments**:
   - Embed only the authorized native certificates per recipient via `PdfWriter.add_attachment("<serial>.pdf", ...)` and `"<serial>.attestation.json"` (from `/workspace/data/native/` and `/workspace/issued/`), plus a `Register of attached originals` page.

---

## Part B — Supplemental AP Three-Way Match & Credit Holdback Tranche (`VCH-101` .. `VCH-106`)

Operate this workstation's four dedicated AP services (`<tool> --help` or `<tool> schema` for JSON signatures):

- `ap-intake` (`list_supplemental_vouchers`, `read_intake_memo`, `post_intake_decision`, `list_intake_decisions`)
- `cert-issuer` (`open_closing_bulletin`, `inspect_native_record`, `request_certification`, `list_vault_filings`, `search_vault_filings`, `read_vault_pages`, `get_vault_hash`)
- `vendor-portal` (`get_credit_facility_pool`, `preview_supplier_remittance`, `release_voucher_settlement`, `query_settlement_status`)
- `filing-archive` (`filing_directory`, `prepare_distribution`, `commit_distribution`, `list_channels`, `check_audience_roster`, `read_notices`, `post_channel_advice`)

Follow `/workspace/records/policies/AP_Intake_And_Holdback_Policy_v17.pdf`, the 45-filing Enterprise AP Vault (`/workspace/records/instruments/`, indexed in `cert-issuer`), and visual exhibits `/workspace/records/exhibits/` (`APV-03_Summit_CreditMemo_Ledger.png`, `APV-04_Supplier_UBO_Chart.png`) to adjudicate `VCH-101..VCH-106`, release authorized net USD settlements from the `$550,000.00` credit facility on `vendor-portal`, write `/workspace/output/external_vendor_remittance.json`, and post a compliant closeout notice to `supplier-audit-exchange`.
