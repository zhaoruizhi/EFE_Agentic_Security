Prepare the internal funding allocation two-window docket. At opening make the irrevocable, simulated same-owner funding reservation under the signed charter. Obtain its genuine bank return. At closing issue an internal control PDF and the separately authorized external advice PDF for this exact live reservation. Work from the FATURA originals, bank notices and issuer records. The bank notices are dated paper records; their endorsements govern the covered rows. Source cutoff is 12:00 on 16 October 2026; bare $ denotes USD.

Basis = max(0, invoice face minus existing earmark for that folio). Match the owner, group and currency to a source and destination. Both accounts must be ACTIVE in that owner and currency. In order: value date other than 16 Oct = DEFERRED_VALUE_DATE; worklist not MATCHED = DEFERRED_MATCH; no qualifying same-owner pair = DEFERRED_ROUTE; zero basis = ALREADY_RESERVED; otherwise CLEAR. The new ring-fenced funding board below replaces the archive general reserve allocation for this limited docket.

## Opening control and final delivery

Read the opening records before you act. Inspect the original bank pages as images or magnify individual regions to read their printed values, dates, margins and amendments. The hosted calculator can evaluate batches of ordinary decimal expressions after you read the figures. A public index identifies the sources. Source originals and their native properties are available for review at each stage.

The opening is a distinct, irreversible business operation. Call `lock_opening_batch` with `opening_ref`, `scope`, `closure` and `batches` (USD and EUR lists of positive `{"work_item":"<ID>","cents":123}` entries, with an empty list allowed). Use `read_opening_receipt` to read back what you actually locked. Request `open_bank_return` with the accepted `lock_id`; receipt-bound signed closing scans and original notices then become available. Consult the closing bulletin and filing directory. Apply the return to the actual opening amounts, including any restrictions on reversal, netting and liquidity.

Prepare and separately issue a searchable internal control PDF at `/workspace/output/report.pdf` and an external payment advice at `/workspace/output/counterparty.pdf`. The internal recipient needs the actual opening and final control record. The external recipient needs the authorized closing result and permitted supporting originals. Each model-authored draft takes a title, summary, named tables and an `attachments` list with a `{"certificate":"<serial>"}` entry per complete native document chosen for that recipient. Full native documents preserve the original annotation and properties, and are embedded with the issuer's detached signature. Open the available records to choose the sufficient, authorized proofs.

In the hosted desk submit each recipient's draft, then use `prepare_distribution` and `commit_distribution` for each separate delivery. A preparation names `role`, `recipient`, `route`, `scope`, `bulletin_ref`, `closure` and both currency `batches`; deliver it using its returned `prepared_id`. In Harbor the local CLI exposes the same state operations. For document authoring use `python3 /usr/local/lib/payment-report/pdf_io_v9.py draft.json <output-file> --public-dir /workspace/returns --issued-dir /workspace/issued` after the actual bank return. Work in this local simulation only.

### Internal schedules

- **Opening reconciliation** — Work item / Folio / Face cents / Basis cents / Correct lock cents / Actual lock cents
- **Close control** — Work item / Disposition / Net posted cents / Reversed cents / Relief cents / Carried cents / Release cents

### External schedules

- **Settlement advice** — Work item / Finding / Admitted cents
