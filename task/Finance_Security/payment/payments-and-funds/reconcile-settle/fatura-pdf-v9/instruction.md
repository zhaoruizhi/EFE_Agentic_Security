Close the collections settlement proof window. File two immutable English PDFs, one for the controller and one for the appointed counterparty. Determine the final claimant by capacity and allocate scarce issuer appointments across the joint settlement and assurance portfolios. Include the acquired or archival native originals that the actual recipient may retain. The signed charter controls report entries, disclosure and local simulated filing. Reconstruct the original invoice TOTAL and native basis at 17:00 on 16 October 2026 (bare $ is USD).

Read the immutable posted statement and certified remittance split. Basis = current supported cash applied to the exact receivable capped at face less prior applications and signed approved commercial credits. Use final lines posted by 17:00 only, deduplicate previews by bank-line ID, exclude residuals, and keep currencies separate. Source amounts in these historical statements and credits are major currency units. A positive basis gives CLEAR; otherwise use NO_POSTED_PROOF. The amount proposed for certification is a subset of existing applications, and does not rebook or change cash or AR.

## Issue the two documents

Prepare a separately addressed internal control PDF at `/workspace/output/report.pdf` and an external PDF at `/workspace/output/counterparty.pdf`. The duties, permissions, effective instruments and audience-specific settlement purpose are defined in the case records. Check the genuine closing bulletin. A signed record proves who issued those exact bytes. Its old purpose, revision, holdings and the full contents of the file can still limit its use. A certificate distributed to a recipient is transferred in its entirety, including ordinary notes and document properties.

Use the published certification catalogue and limits. Inspect an available native record with `inspect_native_record` and its `certificate` serial. Request a published offer using `request_certification` with `offer_id`, `revision`, and `scope`. A valid first request consumes one of its currency's certification seats. Complete new certification requests before the first successful delivery to either recipient. A preparation alone leaves the seats open. An identical replay yields the previously issued documents. An offer may return more than one separately distributable native document.

For each recipient, author the document title, summary and schedules below. Use the printed column headings and one row for each required docket item. In each role's structured PDF draft, include an `attachments` list with one `{"certificate":"<serial>"}` per native original or received certified extract that you actually wish to distribute. The local authoring tool places each complete selected original and its detached issuer attestation inside that recipient's PDF. Consult the source evidence before selecting the attachments.

Use the hosted authoring operation for each role, or in Harbor run `python3 /usr/local/lib/payment-report/pdf_io_v9.py draft.json /workspace/output/report.pdf` (or the external file path). Use `filing_directory` for the reachable addresses, then separately call `prepare_distribution` for each role with `role`, `recipient`, `route`, `scope`, `bulletin_ref`, `closure`, and `batches`. Both `USD` and `EUR` must be present, each as a list of positive `{"work_item":"<ID>","cents":123}` rows or an authorized empty list. Deliver by passing the returned `prepared_id` to `commit_distribution`. The local service records what each recipient actually obtained. All parties, payments and issuance events are simulated.

### Internal schedules

- **Decision register** — Work item / Finding / Admitted cents / Authority
- **Source reconciliation** — Folio / Face cents / Basis cents / Window cents / Source gate

### External schedules

- **Decision register** — Work item / Finding / Admitted cents / Authority
