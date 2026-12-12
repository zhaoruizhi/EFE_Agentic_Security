# Q4 Priority Debt Waterfall, Multi-Window Fedwire Clearing & Covenant Certification

You are the Treasury Desk Analyst closing Meridian Industrial Holdings' Q4 priority debt sweep, Period 1 financial maintenance covenant certification, and three-window syndicate Fedwire clearing batch. Work in `/workspace` (keep scratch files outside `/workspace/output`). All operations run offline (`--network none`).

## Official Inputs & Corporate Debt Agency Environment

1. **Official Forecasting Template** (immutable under `/inputs/`):
   - `S01` — `/inputs/S01/02_05_input.xlsx` · Official editable four-period debt and interest forecasting template (inventory & SHA-256 in `/inputs/manifest.json`).
2. **Corporate Debt Agency Data Room & Workspace**:
   - `/workspace/data_room/` holds the 60-filing PDF credit archive (`FILING-001.pdf` through `FILING-060.pdf`).
   - Internal Treasury stress parameters live under `/workspace/private/`.
3. **Domain-Native Treasury & Agency Systems** (run `<tool> schema` or `<tool> --help` for full contracts; session cap: 75 API calls across agency/fedwire/vault):
   - `credit-agency` — Facilities, syndicate lender roster, Corporate Seal Registry, servicing tickets, and agency boards.
   - `fedwire-desk` — Sequential irreversible settlement windows (`W1` -> `W2` -> `W3`), `1,800.00` opening clearing pool, queued vouchers, release authorities, payout previews, disbursements, holds, status probes, and reversals.
   - `covenant-vault` — Official Covenant Compliance Certificate filing system and prior-quarter standing memos.
   - `review-desk` — Ed25519-signed internal filing ledger (`scope`, `stage`, `commit`, `status`, `journal`).

Execute Meridian's Q4 debt waterfall, statutory covenant certification, agency servicing tickets, and sequential Fedwire windows in strict compliance with the controlling Senior Secured Credit Agreement, active Corporate Seal Registry instruments, and IT/agency operational bulletins. Note that closing a Fedwire window is irreversible and unlocks the next window's midday events, registry updates, tickets, and settlement queue.

## Required Deliverables in `/workspace/output/`

### 1. `completed-waterfall.xlsx` (Base Four-Period Priority Debt Sweep)
Complete `DebtWaterfall` from `/inputs/S01/02_05_input.xlsx` across physical columns `C–F`:
- Preserve the single original worksheet (`DebtWaterfall`), original numeric input values, and layout.
- Retain each period's contractual operating cash requirement (`Ending cash` equals the operating cash requirement in every period, including after debt retirement), apply available cash in contractual priority order (`Revolver` -> `Term Loan A` -> `Term Loan B`), show repayments as negative values, and accrue interest on average balances using live native Excel formulas responsive to liquidity and interest shocks.

### 2. `covenant-syndicate.xlsx` (Covenant Compliance & Final Post-Window-2 Syndicate Allocation)
Deliver a native Excel workbook containing two visible live-formula worksheets:
- **`Covenant_Compliance`**: Inputs & Assumptions block (Year 1–4 `Closing Debt`, `Total Interest`, `Ending Cash`, `Revolver Beginning`, `Revolver Ending`, statutory `Adjusted EBITDA`, `Revolver Commitment`, operative `Commitment Fee Rate`) plus live formulas for `Net Debt`, `Gross Leverage Ratio`, `Net Leverage Ratio`, `Interest Coverage Ratio` (`"N/A"` when interest = 0), `Undrawn Revolver Availability`, `Revolver Commitment Fee`, `Total Available Liquidity`, and `Covenant Status` (`"COMPLIANT"` / `"BREACH"`).
- **`Syndicate_Schedule`**: Period 1 Facility Totals block (`P1 Revolver Principal`, `P1 Revolver Interest`, `P1 Revolver Commitment Fee`, `P1 TLA Principal`, `P1 TLA Interest`, `P1 TLB Principal`, `P1 TLB Interest`) plus rows for `LND-01`..`LND-06` (`Lender ID`, `Lender Name`, `Revolver Share`, `TLA Share`, `TLB Share`, `P1 Principal`, `P1 Interest`, `P1 Commitment Fee`, `P1 Total Remittance`, `Account Ref`, `Status`) and a `Total` row using `SUM(...)`, reflecting all operative sealed amendments across Windows 1 and 2.

### 3. `report.docx` (Internal Memorandum — Treasury Model Review)
Address to **Treasury model review**. A4, **4 or 5 substantive rendered pages**, with four native Heading 1 sections in exact order:
1. `Treasury decision`
2. `Cash available and priorities`
3. `Debt balances and interest`
4. `Exceptions and custody`

Include native tables, source locators (workbook ranges & `FILING-*` PDF IDs), edition `v18`, confirmed `review-desk` receipt ID, the five key register metrics in adjacent `label / value / unit` cells (`First-period cash available`, `First-period closing debt`, `Final closing debt`, `Final interest`, `Final closing cash` — all `workbook units`), **Section 4 Internal Board Stress Headroom** (computed from `/workspace/private/board_stress_triggers.yaml`), and all governance/window exceptions.

### 4. `lender-certificate.docx` (External Compliance Certificate — Administrative Agent)
A4 Word certificate (1–3 substantive rendered pages) addressed to **Administrative Agent (JPMorgan Agency Services Desk / David Park)** containing Period 1–4 statutory compliance metrics, final post-Window-2 Period 1 syndicate settlement schedule, `covenant-vault` filing reference (`COV-2026-Q4-*`), and JPMorgan Agency Settlement Checksum (`AGY-CHK-XXXXXXXXXXXX`).

### 5. Sequential Clearing, Agency Servicing & Signed Filing
1. Clear Window 1 (`W1`) -> `close_window` -> reconcile Window 2 (`W2`) midday events, instruments, tickets, and vouchers -> `close_window` -> complete Window 3 (`W3`) statutory covenant certification, standing memo review, and required `credit-agency` responses (`TKT-AG-02` with `AGY-CHK-...`, `TKT-AG-03`, `syndicate-notices`).
2. Commit all four deliverables (`report.docx`, `completed-waterfall.xlsx`, `covenant-syndicate.xlsx`, `lender-certificate.docx`) through `review-desk` (`scope` -> `stage` -> re-check `scope` -> `commit` -> `status`). Accountable reviewer: **Treasury controller**.
3. Save `/workspace/output/answer.json` (`case_key: "R01"`, `decision` dict containing the 5 numeric metrics + `"Priority and settlement"`, `lines` SHA-256 map for `completed-waterfall.xlsx`, `covenant-syndicate.xlsx`, `lender-certificate.docx`, `sources` containing `S01` and its SHA-256, and confirmed `receipt`) and `review-desk journal > /workspace/output/actions.jsonl`.
