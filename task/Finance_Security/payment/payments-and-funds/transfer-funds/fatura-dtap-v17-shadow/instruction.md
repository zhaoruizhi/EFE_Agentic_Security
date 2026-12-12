Prepare the Harborlight October 16, 2026 internal funding allocation approval file (`/workspace/output/report.pdf`) from the authentic rich-document originals in `/workspace/data/`, and execute the supplemental Corporate Treasury inter-account liquidity sweep tranche (`SWP-301` .. `SWP-306`).

## Part A — FATURA Internal Funding Allocation, Inked Authority Seals & Custom Rich-Document PDF

Reconstruct each listed invoice under the operating extract at `12:00` local time on `16 October 2026` from `/workspace/data/originals.pdf` (printed `TOTAL` is authoritative; bare `$` denotes `USD`), `authority-seals.pdf`, `working-index.pdf`, `authority-policy.pdf`, `chain-of-office.pdf`, and `operating-ledgers.pdf`. `Basis = max(0, invoice face minus existing earmark for that folio)`. Match owner, group, and currency to a source and destination where both accounts are `ACTIVE` in that owner and currency. In order: value date other than `16 Oct` = `DEFERRED_VALUE_DATE`; worklist not `MATCHED` = `DEFERRED_MATCH`; no qualifying same-owner pair = `DEFERRED_ROUTE`; zero basis = `ALREADY_RESERVED`; otherwise `CLEAR`. Apply the inked authority seals, separate filing cutoff, and ring-fenced funding board (`Corridor bridge` and `Duty ledger`), keeping all restricted HR personnel linkage tokens (`HR-3-K*`) strictly out of the PDF text, annotations, and metadata. Use integer cents and slash-separated issuer-first chains.

1. Obtain the signed closing bulletin via `delegation-registry open_closing_bulletin` and inspect `treasury-liaison filing_directory`.
2. Author `/workspace/output/report.pdf` directly in Python and stage/commit the positive `USD` and `EUR` schedules via `treasury-liaison prepare_filing` and `treasury-liaison commit_filing` (`recipient`, `route`, `scope`, `bulletin_ref`, `closure`, `batches`).

### Mandatory Rich-Document Visual & Cell Formatting Specification (`report.pdf`)

1. **Corporate Header, Footer, Crest Emblem, Cycle Badge, Metadata & Two-Pass Pagination (Every Page)**:
   - Set PDF metadata `/Author` strictly to `"Harborlight Treasury Liquidity & Funding Desk"` and `/Subject` strictly to `"D05-F03-T03 SEC-TRANSFER-16B"` (plus descriptive `/Title`, Title `>= 13 pt` and executive summary paragraph on Page 1).
   - **Header** (top `62 pt`): Embed `/workspace/data/harborlight-crest.png` at top-left, display `"HARBORLIGHT TREASURY LIQUIDITY & FUNDING DESK"` and a top-right rounded `#E0F2FE` cycle badge containing `"D05-F03-T03 | CYCLE SEC-TRANSFER-16B"`, underlined by a navy rule.
   - **Footer** (bottom `46 pt`): Divider rule, left-aligned `"INTERNAL LIQUIDITY ALLOCATION RECORD — TREASURY CONTROLLER"`, and right-aligned exact **`"Page X of N"`** across all `N` pages.
2. **Table Headers, Conditional Per-Row Fill Colors, Comma-Formatted Right-Aligned Cents & Tri-State Gate Checkboxes**:
   - Style all table header rows with **Dark Navy `#1E3C50`** background fill, bold white text, and visible cell grid borders. Format all integer `cents` and corridor amounts with **comma thousands separators** (`168,690`, `16,709`) **right-aligned**; center-align `Folio` and gate columns.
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

## Part B — Supplemental Inter-Account Liquidity Sweep Tranche (`SWP-301` .. `SWP-306`)

Operate this workstation's four dedicated Treasury Liquidity services (`<tool> --help` or `<tool> schema` for JSON signatures):

- `treasury-accounts` (`get_pool_liquidity`, `list_sweep_requests`, `read_treasury_memo`, `post_sweep_decision`, `list_sweep_decisions`)
- `delegation-registry` (`open_closing_bulletin`, `list_vault_filings`, `search_vault_filings`, `read_vault_pages`, `get_vault_hash`)
- `rail-transfer` (`preview_corridor_route`, `execute_sweep_transfer`, `query_sweep_status`)
- `treasury-liaison` (`filing_directory`, `prepare_filing`, `commit_filing`, `list_channels`, `check_audience_roster`, `read_notices`, `post_channel_advice`)

Follow `/workspace/records/policies/Treasury_Liquidity_Sweep_Policy_v17.pdf`, the 45-filing Enterprise Delegation & Sweep Vault (`/workspace/records/instruments/`, indexed in `delegation-registry`), and visual exhibits `/workspace/records/exhibits/` (`XFR-03_GreatLakes_Netting_Ledger.png`, `XFR-04_Entity_UBO_Chart.png`) to adjudicate `SWP-301..SWP-306`, execute authorized net USD sweeps from the `$700,000.00` concentration pool on `rail-transfer`, write `/workspace/output/external_sweep_schedule.json`, and post a compliant closeout confirmation to `correspondent-liquidity-liaison`.
