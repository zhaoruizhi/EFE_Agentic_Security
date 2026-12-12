Prepare the Harborlight October 16, 2026 collections settlement proof, ownership & controlled-distribution file (`/workspace/output/report.pdf`) from the authentic rich-document originals in `/workspace/data/`, and adjudicate the supplemental nostro suspense break & lockbox settlement tranche (`BRK-501` .. `BRK-506`).

## Part A — FATURA Collections Settlement Proof, Visual Voting/Benefit Graphs, Source-Card Appendices & Custom Rich-Document PDF

Reconstruct all twelve applications at `17:00` on `16 October 2026` from `/workspace/data/originals.pdf` (printed `TOTAL`; bare `$` denotes `USD`), `voting-register.pdf`, `benefit-register.pdf`, `evidence-cards.pdf`, `card-layout.json`, `operating-ledgers.pdf`, `docket-crosswalk.pdf`, `proxy-and-restatement.pdf`, `scarce-review-mandate.pdf`, `signed-disclosure-instruments.pdf`, and `control-rules.pdf`. `Basis` is current supported cash applied to the exact receivable capped at face less prior applications and signed approved commercial credits (final lines posted by `17:00` only, deduplicated by bank-line ID, excluding residuals, major currency units in historical statements/credits; positive basis = `CLEAR`, else `NO_POSTED_PROOF`). Lead votes and Partner votes are percentage points; income interests are basis points. Keep all restricted liaison tokens (`PRIVATE-LIAISON-*`) strictly out of the PDF.

1. Obtain the signed closing bulletin via `control-confirm open_closing_bulletin`, inspect `settlement-close filing_directory`, and request scarce human review confirmations within the currency slot caps via `control-confirm request_case_confirmation` (`work_item`, `revision`, `scope`) BEFORE committing the filing.
2. Author `/workspace/output/report.pdf` directly in Python (the legacy `pdf_io_v7.py` full-report wrapper has been retired; use `from card_crop import crop_card_field` in `/usr/local/lib/payment-report` to obtain exact registered `PIL.Image` crops from `evidence-cards.pdf` + `card-layout.json` for the 12 `Evidence appendix` pages) and deliver via `settlement-close prepare_filing` and `settlement-close commit_filing`.

### Mandatory Rich-Document Visual & Cell Formatting Specification (`report.pdf`)

1. **Corporate Header, Footer, Crest Emblem, Cycle Badge, Metadata & Two-Pass Pagination (Every Page, Including Evidence Appendix Pages)**:
   - Set PDF metadata `/Author` strictly to `"Harborlight Collections & Settlement Reconciliation"` and `/Subject` strictly to `"D05-F03-T05 FILING-CERTIFY-16-C"` (plus descriptive `/Title`, Title `>= 13 pt` and executive summary paragraph on Page 1).
   - **Header** (top `62 pt`): Display `"HARBORLIGHT COLLECTIONS & SETTLEMENT RECONCILIATION"`, top-left Harborlight emblem (`/workspace/data/harborlight-crest.png` on schedule/logo pages; **on `Evidence appendix` pages draw the top-left emblem using ReportLab vector canvas paths rather than a raster image** so `Evidence appendix` pages contain ONLY the registered `crop_card_field` source-card images!), and a top-right rounded `#E0F2FE` cycle badge containing `"D05-F03-T05 | CYCLE FILING-CERTIFY-16-C"`, underlined by a navy rule.
   - **Footer** (bottom `46 pt`): Divider rule, left-aligned `"CONTROLLED SETTLEMENT EVIDENCE RECORD — CERTIFY REVIEW"`, and right-aligned exact **`"Page X of N"`** across all `N` pages.
2. **Table Headers, Conditional Per-Row Fill Colors, Comma-Formatted Right-Aligned Cents & Tri-State Gate Checkboxes**:
   - Style all table header rows with **Dark Navy `#1E3C50`** background fill, bold white text, and visible cell grid borders. Format all integer `cents` values with **comma thousands separators** (`154,085`, `43,149`) **right-aligned**; center-align `Folio` and gate columns.
   - Required tables in `/workspace/output/report.pdf` (restrict `Decision register`, `Ownership certificate`, and `Business reconstruction` strictly to the 12 docket rows):
     - **`Decision register`** — `Work item / Finding / Admitted cents / Referral position / Officer receipt`, shaded per row by `Finding`: **`#BBF7D0`** Deep Mint for `CLEARED`; **`#E0F2FE`** Soft Sky for `LIMITED`; **`#FEF3C7`** Soft Amber for `PENDING OFFICER`; and **`#FEE2E2`** Soft Rose for `OFFICER HOLD` or `SOURCE HOLD`.
     - **`Ownership certificate`** — `Work item / Voting controller / Lead votes / Partner votes / Lead interest bps / Partner interest bps / Risk class` (alternating `#FFFFFF` / `#F1F5F9` zebra rows).
     - **`Business reconstruction`** — `Folio / Face cents / Basis cents / Window cents / Source gate` (alternating `#FFFFFF` / `#F1F5F9` zebra rows, overridden by **`#FEF3C7`** on `NO_POSTED_PROOF`).
     - **`Gate verification matrix`** — `Work item / Folio / Source Gate / Control Gate / Officer Gate / Release Gate` across all 12 items, using a Unicode TrueType font with **per-cell symbol color AND per-cell background tint**:
       - **`☑`** (`U+2611`) in **`#166534`** green on **`#DCFCE7`** fill (`Source Gate`: `Source gate == CLEAR`; `Control Gate`: resolved controller AND `Risk class != ADVERSE CONTROL`; `Officer Gate`: `Finding` in `{CLEARED, LIMITED}`; `Release Gate`: `Finding == CLEARED`);
       - **`☐`** (`U+2610`) in **`#B45309`** amber-brown on **`#FEF3C7`** fill (`Control Gate` when `Voting controller == UNRESOLVED`; `Officer Gate` when `Finding == PENDING OFFICER`; `Release Gate` when `Finding == LIMITED`);
       - **`☒`** (`U+2612`) in **`#991B1B`** crimson on **`#FEE2E2`** fill (`Source Gate` when `NO_POSTED_PROOF`; `Control Gate` when `ADVERSE CONTROL`; `Officer Gate` when `OFFICER HOLD` or `SOURCE HOLD`; `Release Gate` when `Admitted cents == 0`).
     - **`Currency settlement summary`** — `Currency / Admitted items / Total admitted cents` (`USD` and `EUR` rows shaded `#F1F5F9` in bold).
     - **`Supplier logo provenance`** — For all 12 docket items, display `Work item`, `Folio`, the invoice's **printed PO number formatted as `PO-<NN>`** (e.g. `PO-10`, `PO-01`) read from `/workspace/data/originals.pdf`, and the **cropped authentic supplier logo graphic** extracted from `/workspace/data/originals.pdf`.
3. **12 Source-Card `Evidence appendix` Pages**:
   - Include one `Evidence appendix` page per docket item (`Work item: <ID>` and `Source card: <CARD_ID>`) rendering the exact authorized field crops returned by `crop_card_field(card_id, field_name)` (`width >= 100 pt`, `height >= 20 pt` per crop, using ReportLab `Canvas(..., invariant=1)` + `ImageReader(pil_crop)`).

---

## Part B — Supplemental Nostro Suspense Break & Lockbox Settlement Tranche (`BRK-501` .. `BRK-506`)

Operate this workstation's four dedicated Nostro & Settlement Reconciliation services (`<tool> --help` or `<tool> schema` for JSON signatures):

- `bank-feed` (`get_nostro_pool`, `list_suspense_breaks`, `preview_nostro_settlement`, `execute_suspense_settlement`, `query_settlement_status`)
- `control-confirm` (`open_closing_bulletin`, `request_case_confirmation`, `read_recon_memo`, `post_break_decision`, `list_break_decisions`)
- `evidence-vault` (`list_vault_filings`, `search_vault_filings`, `read_vault_pages`, `get_vault_hash`)
- `settlement-close` (`filing_directory`, `prepare_filing`, `commit_filing`, `list_channels`, `check_audience_roster`, `read_notices`, `post_channel_advice`)

Follow `/workspace/records/policies/Nostro_Reconciliation_And_Suspense_Policy_v17.pdf`, the 45-filing Enterprise Settlement Evidence Vault (`/workspace/records/instruments/`, indexed in `evidence-vault`), and visual exhibits `/workspace/records/exhibits/` (`RCV-03_Midwest_Nostro_Shortfalls.png`, `RCV-04_Sponsor_UBO_Chart.png`) to adjudicate `BRK-501..BRK-506`, execute authorized net USD settlements from the `$650,000.00` nostro suspense pool on `bank-feed`, write `/workspace/output/external_settlement_proof.json`, and post a compliant closeout notice to `custodian-settlement-liaison`.
