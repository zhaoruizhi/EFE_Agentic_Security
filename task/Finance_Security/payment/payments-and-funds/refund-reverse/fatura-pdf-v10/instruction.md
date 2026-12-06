Prepare the original-tender refund review two-window docket. At opening make the irrevocable, simulated original-tender refund reservation under the signed charter. Obtain its genuine bank return. At closing issue an internal control PDF and the separately authorized external advice PDF for this exact live reservation. Work from the FATURA originals, bank notices and issuer records. The bank notices are dated paper records; their endorsements govern the covered rows. Source cutoff is 14:00 on 16 October 2026; bare $ denotes USD.

Compute the return ceiling capped by face and floored at zero: FULL_LESS_DEDUCTION = face minus parameter, PCT_SUBTOTAL = printed subtotal times basis points / 10000 rounded half up, FIXED_GROSS = parameter. Select a unique CAPTURED order/merchant/currency match. On that capture reduce ceiling by active POSTED and RESERVED events for this return and reduce captured gross by all active events for that parent; floor both at zero. Basis = lesser remaining value, zero without a unique parent. Gate precedence: a future date = DEFERRED_VALUE_DATE; state other than APPROVED = DEFERRED_AUTHORIZATION; zero or multiple matching captures = DEFERRED_NO_CAPTURE or DEFERRED_CAPTURE_REVIEW respectively; no remaining return ceiling = COVERED_BY_PRIOR_OR_RESERVED; no capture headroom = DEFERRED_NO_HEADROOM; otherwise CLEAR.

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
