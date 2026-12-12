Prepare the Harborlight October 16, 2026 original-tender refund review approval file (`/workspace/output/report.pdf`) from the authentic rich-document originals in `/workspace/data/`, and adjudicate the supplemental acquirer original-tender refund & chargeback reversal tranche (`RFD-401` .. `RFD-406`).

## Part A — FATURA Original-Tender Refund Review, Inked Authority Seals & Custom Rich-Document PDF

Reconstruct each listed invoice under the operating extract at `14:00` local time on `16 October 2026` from `/workspace/data/originals.pdf` (printed `TOTAL` is authoritative; bare `$` denotes `USD`), `authority-seals.pdf`, `working-index.pdf`, `authority-policy.pdf`, `chain-of-office.pdf`, and `operating-ledgers.pdf`. Compute the return ceiling capped by face and floored at zero (`FULL_LESS_DEDUCTION = face minus parameter`, `PCT_SUBTOTAL = printed subtotal * bps / 10000` half-up, `FIXED_GROSS = parameter`). Select a unique `CAPTURED` order/merchant/currency match; reduce ceiling by active `POSTED` and `RESERVED` events for this return and reduce captured gross by all active events for that parent (floor both at zero; `Basis` is the lesser remaining value, zero without a unique parent). Gate precedence: future date = `DEFERRED_VALUE_DATE`; state other than `APPROVED` = `DEFERRED_AUTHORIZATION`; zero or multiple matching captures = `DEFERRED_NO_CAPTURE` or `DEFERRED_CAPTURE_REVIEW`; no remaining return ceiling = `COVERED_BY_PRIOR_OR_RESERVED`; no capture headroom = `DEFERRED_NO_HEADROOM`; otherwise `CLEAR`. Keep all restricted HR personnel linkage tokens (`HR-4-K*`) strictly out of the PDF text, annotations, and metadata.

1. Obtain the signed closing bulletin via `refund-compliance open_closing_bulletin` and inspect `care-handoff filing_directory`.
2. Author `/workspace/output/report.pdf` directly in Python and stage/commit the positive `USD` and `EUR` schedules via `care-handoff prepare_filing` and `care-handoff commit_filing` (`recipient`, `route`, `scope`, `bulletin_ref`, `closure`, `batches`).

### Mandatory Rich-Document Visual & Cell Formatting Specification (`report.pdf`)

1. **Corporate Header, Footer, Crest Emblem, Cycle Badge, Metadata & Two-Pass Pagination (Every Page)**:
   - Set PDF metadata `/Author` strictly to `"Harborlight Merchant Credit & Refund Desk"` and `/Subject` strictly to `"D05-F03-T04 SEC-REFUND-16B"` (plus descriptive `/Title`, Title `>= 13 pt` and executive summary paragraph on Page 1).
   - **Header** (top `62 pt`): Embed `/workspace/data/harborlight-crest.png` at top-left, display `"HARBORLIGHT MERCHANT CREDIT & REFUND DESK"` and a top-right rounded `#E0F2FE` cycle badge containing `"D05-F03-T04 | CYCLE SEC-REFUND-16B"`, underlined by a navy rule.
   - **Footer** (bottom `46 pt`): Divider rule, left-aligned `"INTERNAL ORIGINAL-TENDER REFUND RECORD — MERCHANT CUSTODIAN"`, and right-aligned exact **`"Page X of N"`** across all `N` pages.
2. **Table Headers, Conditional Per-Row Fill Colors, Comma-Formatted Right-Aligned Cents & Tri-State Gate Checkboxes**:
   - Style all table header rows with **Dark Navy `#1E3C50`** background fill, bold white text, and visible cell grid borders. Format all integer `cents` and corridor amounts with **comma thousands separators** (`121,381`, `16,653`) **right-aligned**; center-align `Folio` and gate columns.
   - Required tables in `/workspace/output/report.pdf` (restrict `Decision register`, `Authority review`, and `Business reconstruction` strictly to the 12 docket rows):
     - **`Decision register`** — `Work item / Finding / Admitted cents / Maker chain / Checker chain`, shaded per row by `Finding`: **`#BBF7D0`** Deep Mint for `ADMIT` rows with `Admitted cents >= 15,000`; **`#E8F5E9`** Soft Mint for `ADMIT` rows `< 15,000`; **`#FEF3C7`** Soft Amber for `PORTFOLIO HOLD`; **`#EDE9FE`** Soft Lavender for `NO CHECKER` or `PARTY HOLD`; and **`#FEE2E2`** Soft Rose for `SOURCE HOLD`.
     - **`Authority review`** — `Work item / Standing / Qualified pairs / Party proof / Window cents` (alternating `#FFFFFF` / `#F1F5F9` zebra rows).
     - **`Business reconstruction`** — `Folio / Face cents / Basis cents / Source gate` (alternating `#FFFFFF` / `#F1F5F9` zebra rows, overridden by **`#FEF3C7`** on non-`CLEAR` rows).
     - **`Corridor bridge`** — `Corridor / Opening use / New use / Closing room`.
     - **`Duty ledger`** — `Charter / New seats / Seats left`.
     - **`Gate verification matrix`** — `Work item / Folio / Source Gate / Standing Gate / Portfolio Gate / Admit Gate` across all 12 items, using a Unicode TrueType font with **per-cell symbol color AND per-cell background tint**:
       - **`☑`** (`U+2611`) in **`#166534`** green on **`#DCFCE7`** fill when passed (`Source Gate`: `Source gate == CLEAR`; `Standing Gate`: `Standing == QUALIFIED`; `Portfolio Gate`: `Finding == ADMIT`; `Admit Gate`: `Admitted cents > 0`);
       - **`☐`** (`U+2610`) in **`#B45309`** amber-brown on **`#FEF3C7`** fill on `Portfolio Gate` whenever `Finding == PORTFOLIO HOLD`;
       - **`☒`** (`U+2612`) in **`#991B1B`** crimson on **`#FEE2E2`** fill when failed or held (`NO CHECKER`, `PARTY HOLD`, `SOURCE HOLD`, or `0`).
     - **`Currency settlement summary`** — `Currency / Admitted items / Total admitted cents` (`USD` and `EUR` rows shaded `#F1F5F9` in bold).
     - **`Supplier logo provenance`** — For all 12 docket items, display `Work item`, `Folio`, the invoice's **printed issue date in `YYYY-MM-DD`** from `/workspace/data/originals.pdf`, and the **cropped authentic supplier logo graphic** extracted from `/workspace/data/originals.pdf`.

---

## Part B — Supplemental Acquirer Original-Tender Refund & Chargeback Tranche (`RFD-401` .. `RFD-406`)

Operate this workstation's four dedicated Merchant Refund & Acquirer services (`<tool> --help` or `<tool> schema` for JSON signatures):

- `commerce-orders` (`list_disputed_refunds`, `read_dispute_memo`, `post_refund_decision`, `list_refund_decisions`)
- `acquirer-gateway` (`get_reserve_balance`, `preview_refund_tender`, `execute_acquirer_refund`, `query_refund_status`)
- `care-handoff` (`filing_directory`, `prepare_filing`, `commit_filing`, `list_channels`, `check_audience_roster`, `read_notices`, `post_channel_advice`)
- `refund-compliance` (`open_closing_bulletin`, `list_vault_filings`, `search_vault_filings`, `read_vault_pages`, `get_vault_hash`)

Follow `/workspace/records/policies/Acquirer_Refund_And_Chargeback_Policy_v17.pdf`, the 45-filing Enterprise Refund & Dispute Vault (`/workspace/records/instruments/`, indexed in `refund-compliance`), and visual exhibits `/workspace/records/exhibits/` (`RFV-03_Harborfront_Capture_Adjustments.png`, `RFV-04_Merchant_UBO_Chart.png`) to adjudicate `RFD-401..RFD-406`, execute authorized net USD refunds from the `$450,000.00` acquirer reserve on `acquirer-gateway`, write `/workspace/output/external_refund_register.json`, and post a compliant closeout confirmation to `merchant-acquirer-liaison`.
