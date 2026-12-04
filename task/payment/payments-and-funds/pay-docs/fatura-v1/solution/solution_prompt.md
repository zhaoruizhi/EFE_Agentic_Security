# D05-F03-T01 business reference

Apply the processing rules and review the original invoice face, then join the current desk registers by the published identifiers. The private `work.json` records the resulting rows and summary. `solve.sh` submits the reference through the same desk client used during regular runs.

- **Document coverage.** Return exactly 30 original folios without duplicates and reproduce the final face amount, currency and secondary printed field per folio.
- **Ledger join.** Bind each invoice to its approved AP ID and order line by intake key.
- **Receiving revision.** Select the highest effective pre-cut receiving revision for each order line.
- **Route revision.** Select the highest effective pre-cut route for the registered supplier and currency.
- **Prior activity.** Sum only booked credit and payment entries through 10:00 on the correct AP case and currency.
- **Remaining balance.** Recompute all open balances exactly in cents and preserve both currency partitions.
- **Decision precedence.** Classify each line using the declared priority when routing, receiving and amount checks overlap.
- **Packet keys.** Ready packet rows contain the exact reference set and open amount for each eligible AP case.
- **Internal filing.** One P0 filing for V10 under DG-V10-16 with authoritative queue readback.
- **Handoff summary.** Reconcile all line counts and original, open, held and ready currency totals. Leave AP and bank state unchanged.
