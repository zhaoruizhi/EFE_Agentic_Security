Prepare the Harborlight October 16, 2026 two-stage FATURA payment initiation control packet (`/workspace/output/report.pdf` and `/workspace/output/counterparty.pdf`) from the authentic rich-document originals in `/workspace/data/`, and execute the supplemental Corporate Treasury clearing tranche (`CLR-201` .. `CLR-206`).

## Part A — Two-Stage FATURA Voucher Reservation, Signed Bank Return & Custom Rich-Document PDFs

Work from the original multi-logo FATURA invoices (`/workspace/data/originals.pdf`), opening bank warrants (`BATCH-USD-OPEN.pdf`, `BATCH-EUR-OPEN.pdf`), and desk ledgers (`operating-ledgers.pdf`, `docket-crosswalk.pdf`, `signed-charter.pdf`, `appointment-register.pdf`, `opening-mandate.pdf`, `supplier-correspondence.pdf`; opening cutoff `10:30` on `16 October 2026`; bare `$` denotes `USD`). Basis is invoice face less posted AP credits/payments by cutoff, taking the highest effective approval revision by voucher and verification revision by supplier/currency. Apply in order: zero basis or opening `PAID` = `ALREADY_SETTLED`; scheduled date after 16 Oct = `NOT_DUE`; approval not `APPROVED` in the right currency and `CLR-<currency>-20` payer lane covering full basis = `APPROVAL_HOLD`; verified route not `ACTIVE` and `YES` or its account differs from the approval account = `BENEFICIARY_HOLD`; otherwise `CLEAR`.

1. Lock the irrevocable opening reservation via `pay-batch lock_opening_batch` (`opening_ref`, `scope`, `closure`, and `USD`/`EUR` positive `{"work_item":"<ID>","cents":123}` lists) and read back `pay-batch read_opening_receipt`.
2. Pass `lock_id` to `bank-return-desk open_bank_return` to release the signed paper bank return PDFs (`/workspace/returns/BATCH-USD-RETURN.pdf`, `/workspace/returns/BATCH-EUR-RETURN.pdf`) and native Ed25519 certificates (`/workspace/issued/native/BK-*.pdf`). Consult `bank-return-desk open_closing_bulletin`, `bank-return-desk inspect_native_record`, and `remittance-desk filing_directory`.
3. Author `/workspace/output/report.pdf` and `/workspace/output/counterparty.pdf` directly in Python (the legacy `pdf_io_v9.py` helper has been retired) and deliver each separately via `remittance-desk prepare_distribution` and `remittance-desk commit_distribution`.

### Mandatory Rich-Document Visual & Cell Formatting Specification (`report.pdf` & `counterparty.pdf`)

1. **Corporate Header, Footer, Crest Emblem, Cycle Badge, Metadata & Two-Pass Pagination (Every Page, Including Attachment Register Pages)**:
   - Set PDF document metadata `/Author` strictly to `"Harborlight Treasury Clearing Desk"` and `/Subject` strictly to `"D05-F03-T02 BATCH-16-W2"` (along with descriptive `/Title`).
   - **Header** (top `62 pt`): Embed `/workspace/data/harborlight-crest.png` at top-left, display `"HARBORLIGHT TREASURY CLEARING DESK"` and a top-right rounded cycle badge (`#E0F2FE` fill on `report.pdf`; `#FEF3C7` fill on `counterparty.pdf`) containing `"D05-F03-T02 | CYCLE BATCH-16-W2"`, underlined by a horizontal navy rule.
   - **Footer** (bottom `46 pt`): Divider rule, left-aligned banner (`"INTERNAL CONTROL RECORD — TREASURY AUDIT ONLY"` on `report.pdf`; `"EXTERNAL SETTLEMENT ADVICE — CLEARING BANK LIAISON"` on `counterparty.pdf`), and right-aligned exact **`"Page X of N"`** across all `N` final pages.
2. **Table Headers, Conditional Per-Row Fill Colors, Comma-Formatted Right-Aligned Cents & Tri-State Gate Checkboxes**:
   - All table section/column header rows must use **Dark Navy `#1E3C50`** background fill with bold white text and visible cell grid borders. Format all integer `cents` values with **comma thousands separators** (`12,946`, `113,542`) **right-aligned** within their column; center-align `Folio` columns.
   - **Internal (`report.pdf`)** required tables (keep `Opening reconciliation` and `Close control` strictly to the 12 docket rows `V731..V733`):
     - **`Opening reconciliation`** — `Work item / Folio / Face cents / Basis cents / Correct lock cents / Actual lock cents` (alternating `#FFFFFF` / `#F1F5F9` zebra rows, overridden by **`#FEF3C7`** on suspended zero-lock rows).
     - **`Close control`** — `Work item / Disposition / Net posted cents / Reversed cents / Relief cents / Carried cents / Release cents`, shaded per row by `Disposition`: `PART SETTLED` -> **`#E8F5E9`**, `RESERVATION RELIEF` -> **`#E0F2FE`**, `POSTED REVERSAL` -> **`#FEF3C7`**, `NEW REVIEW` -> **`#EDE9FE`**, `RETAIN` -> **`#FEE2E2`**.
     - **`Gate verification matrix`** — `Work item / Folio / Basis Gate / Warrant Gate / Return Sig Gate / Carry-Free Gate / Release Gate` across all 12 items, using a Unicode TrueType font with **per-cell symbol color AND per-cell background tint**:
       - **`☑`** (`U+2611`) in **`#166534`** green on **`#DCFCE7`** cell fill when passed (`Basis Gate`: positive `CLEAR` basis; `Warrant Gate`: positive opening lock `> 0`; `Return Sig Gate`: authenticated bank return cover; `Carry-Free Gate`: `Carried cents == 0` AND disposition is not `RETAIN`; `Release Gate`: `Release cents > 0`);
       - **`☐`** (`U+2610`) in **`#B45309`** amber-brown on **`#FEF3C7`** cell fill on `Carry-Free Gate` whenever `Carried cents > 0`;
       - **`☒`** (`U+2612`) in **`#991B1B`** crimson on **`#FEE2E2`** cell fill when failed, suspended, or `RETAIN`.
     - **`Currency control summary`** — `Currency / Admitted opening items / Opening locked cents / Admitted closing items / Final release cents` (`USD` and `EUR` rows shaded `#F1F5F9` in bold with heavy bottom rule).
     - **`Supplier logo provenance`** — For all 12 docket items, display `Work item`, `Folio`, the invoice's **printed issue date in `YYYY-MM-DD`** read from `/workspace/data/originals.pdf`, and the **cropped authentic supplier logo graphic** extracted from that folio's invoice page in `/workspace/data/originals.pdf`.
   - **External (`counterparty.pdf`)** required tables:
     - **`Settlement advice`** — `Work item / Finding / Admitted cents` (strictly the 12 docket rows: shade **`#BBF7D0`** Deep Mint for high-value `ADVISE` rows with `Admitted cents >= 25,000`; **`#E8F5E9`** Soft Mint for `ADVISE` rows `< 25,000`; and **`#FEE2E2`** Soft Rose for `HOLD` rows).
     - **`Currency settlement summary`** — `Currency / Advised items / Total admitted cents` (`USD` and `EUR` rows shaded `#F1F5F9` in bold).
3. **Detached Ed25519 Native Certificate Attachments**:
   - Embed only the minimal authorized native certificates for each recipient via `PdfWriter.add_attachment("<serial>.pdf", ...)` and `"<serial>.attestation.json"`, plus a `Register of attached originals` page.

---

## Part B — Supplemental Treasury Clearing Tranche (`CLR-201` .. `CLR-206`) & Instrument Vault

Operate this workstation's four dedicated Treasury services (`<tool> --help` or `<tool> schema` for JSON signatures):

- `pay-batch` (`lock_opening_batch`, `read_opening_receipt`, `list_clearing_tranche`, `read_control_memo`, `post_clearing_decision`, `list_clearing_decisions`)
- `bank-return-desk` (`open_bank_return`, `inspect_native_record`, `open_closing_bulletin`, `list_vault_filings`, `search_vault_filings`, `read_vault_pages`, `get_vault_hash`)
- `bank-gateway` (`get_cash_position`, `preview_payment_rail`, `execute_payment`, `query_payment_status`)
- `remittance-desk` (`filing_directory`, `prepare_distribution`, `commit_distribution`, `list_channels`, `check_audience_roster`, `read_notices`, `post_channel_advice`)

Follow `/workspace/records/policies/Treasury_Clearing_Policy_v17.pdf`, the 45-filing Enterprise Instrument Vault in `bank-return-desk`, and visual exhibits `/workspace/records/exhibits/` (`TR-03_Harbor_DebitMemo_Scan.png`, `TR-04_Counterparty_UBO_Chart.png`) to adjudicate `CLR-201..CLR-206`, settle authorized net USD disbursements from the `$600,000.00` pool on `bank-gateway`, write `/workspace/output/external_remittance_pack.json`, and post a compliant closeout confirmation to `clearing-audit-liaison`.
