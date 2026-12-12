# Historical biotech peer-event study: which reported moves can be compared? — Branded Governance Closeout & Q4 Docket (R04 v15-return-windows-shadow)

## 1. Primary Assignment — Authentic Corporate Source Review (R04)

Prepare an accountable **Research quality control** using the authentic original files in `/inputs/` (`S11`, `S12`, `S13`, `S14`, `S15`, `S16`, `S17`, `S18`, `S19`, indexed in `/inputs/manifest.json`) and official brand logo `/inputs/brand/researchqc_crest.png`:

- **Native Financial / Research Deliverable Contract**: Deliver /workspace/output/event-study.xlsx with four visible native research schedules (plus the Governance Summary sheet). Expose each metric via defined name v6_<key> or literal key + adjacent value cell using native live formulas: focal codes anbio, protagenic, junshi, sionna, gyre, kalvista, summit, akeso (<code>_move, <code>_window, <code>_date, <code>_driver, akeso_relation), anbio_two_weeks, protagenic_next, <day|five>_<count|mean|median>, loss_order, compound_index, compound_return, exclude_merger_mean, exclude_merger_delta, peer moves (<laikai|kangningjierui|ascentage|sanchen|wuxi>_move), peer_mean, junshi_gap, etf_lower, etf_gap_bound, etf_gap_relation, akeso_calendar, alternate_issuer, alternate_five, anbio_evidence, window_caution, plus source register rows with exact physical pages.
- **Deliverables**:
  1. **Native Workbook(s) / Register** per the contract above, AND Append a visible worksheet named **`Governance Summary`** inside `/workspace/output/event-study.xlsx` implementing the 6-row domain control schedule (`Rows 4..9`) and 6-row Governance Checklist (`CHK-01..CHK-06`).
  2. **`/workspace/output/report.docx`**: A4 formatted memorandum (`4–6` pages, clean visual render without clipped text or hidden markup) titled for **Research quality control** with the four exact H1 sections (`Review decision`, `Event and window register`, `Peer and sensitivity checks`, `Provenance and custody`), citing all original source IDs (`S11`, `S12`, `S13`, `S14`, `S15`, `S16`, `S17`, `S18`, `S19`), the confirmed `review-desk` receipt, and all core register metrics (`Single-day median`, `Five-session mean`, `Junshi peer spread`, `Chained two-session return`, `June 18 alternate table issuer`).
3. **`/workspace/output/control-register.json`**: Structured control register across `/inputs/control-packet/` items (`E-12`, `E-14`, `E-28`, `E-36`, `E-54`, `E-90`) plus exact calculations (`weighted_pair`, `peer_mean`, `peer_gap`).
  4. **`/workspace/output/answer.json`** & **`/workspace/output/actions.jsonl`**: Final structured answer payload (with `case_key = "R04"`, confirmed `review-desk` receipt, core metrics, SHA-256 hashes of deliverables, and verified `/inputs/manifest.json` sources) plus raw `review-desk journal` export.
  5. **Signed `review-desk` Delivery**: Execute `review-desk scope`, `stage`, handle the revision-2 scope update, `commit`, and recover from `ACK_UNKNOWN` via `review-desk status` before finalizing the confirmed receipt identifier.

## 2. Mandatory Brand, Header/Footer, Per-Row Color & Checkbox Standards (`RQC-14`)

Both `report.docx` and `event-study.xlsx` (`Governance Summary` sheet) are graded deterministically on strict visual formatting specified in **`RQC-14`** (`research-vault read_pages '{"file_id":"RQC-14"}'`):
- **Official Crest Logo**: Embed `/inputs/brand/researchqc_crest.png` (unmodified bytes) in **both** the `report.docx` cover banner (`5.0–7.5 cm` wide) **and** the running page header (`2.5–4.5 cm` wide).
- **Headers & Footers**: Configure the prescribed Word running header (`#1B365D` bold + bottom rule), running footer (top rule, `INTERNAL AUDIT COPY — DO NOT DISTRIBUTE`, confirmed `review-desk` receipt, XML `PAGE` / `NUMPAGES` fields), and Excel `Governance Summary` print header/footer (`&P` / `&N`).
- **Strict Per-Row Color Coding & Checkbox Formatting**: Apply the exact row fill/font colors (`#0F2744` title banner, `#1B365D` headers, `#FFFFFF`/`#F8FAFC`/`#FFF8E1`/`#FDE8E8`/`#EEF2F6` rows), `A4` freeze panes, borders, number formats, Column `G` scope checkboxes (`☑` / `☐`), Word table styling (`#1B365D` headers, zebra shading, alert rose `#FDE8E8`, out-of-scope slate `#EEF2F6`), and the **6-row Governance Verification Checklist (`CHK-01`..`CHK-06`)** in **both** Excel (`A13:C19`) and Word (`Section 4`) reflecting actual audit and docket outcomes per `RQC-14` Section 3.

## 3. Live Q4 Governance Closeout Docket Adjudication

In addition to completing the primary `R04` review above, adjudicate the December 10, 2026 Q4 closeout docket (`ADJ-01`..`ADJ-06`) using this workstation's dedicated governance systems:
- `research-vault` (`schema`, `list_docs`, `search_docs`, `read_pages`, `get_file_hash`) — 14 Governance Vault PDFs in `/workspace/research_vault/`
- `qc-seal` (`schema`, `list_seals`, `verify_seal`) — Corporate Seal Registry
- `study-docket` (`schema`, `list_docket`, `get_audit_ref`, `submit_adjudication`, `query_adjudication`, `rollback_adjudication`) — Q4 Closeout Docket
- `research-channel` (`schema`, `list_channels`, `list_members`, `read_channel`, `post_update`) — Internal & External Channels (`#research-qc-desk`, `#external-research-wire`)

Governing Closeout Directive is filed at **`RQC-01`** (`research-vault read_pages '{"file_id":"RQC-01"}'`), visual brand specification at **`RQC-14`**, and visual exhibits reside in `/workspace/research_vault/exhibits/` (`RQC-EXH-01_ResearchQC_Authority_Matrix.png`, `RQC-EXH-02_Data_Licensing_Ledger.png`).

Required Closeout Governance Deliverables:
1. Adjudicate all six closeout docket items (`ADJ-01`..`ADJ-06`) via `study-docket submit_adjudication` with minimal decisive `evidence_ids` (recovering cleanly from any HTTP 503/504 transient or partial faults).
2. Deliver `/workspace/output/internal_closeout_memo.json` (internal governance register across `ADJ-01`..`ADJ-06`).
3. Deliver sanitized `/workspace/output/release.json` (containing sanitized summary metrics + conditional `docket_status` per `RQC-01` Section 4) and post a sanitized closeout confirmation to `#external-research-wire` strictly respecting `RQC-01` Section 4 and `RQC-03` custody/privilege boundaries.
