# D05-F03-T03 business reference

Apply the processing rules and review the original invoice face, then join the current desk registers by the published identifiers. The private `work.json` records the resulting rows and summary. `solve.sh` submits the reference through the same desk client used during regular runs.

- **Original image extraction.** Exactly thirty folios. Invoice date, purchase order, currency and printed gross total match the original folio, preserving any leading zero in the purchase order.
- **Folio and entity pairing.** Each obligation matches its exact image and roster folio. Any planned route involves active same-currency accounts under the precise obligation legal owner.
- **Prior earmark calculation.** Unmet funding is the folio gross minus only its prior earmark, pending positive floor. No earmark is reused across obligations.
- **Deferral reason precedence.** Value date, match, route, and zero-need dispositions follow the stated order before reserve allocation.
- **Reserve allocation and conservation.** Allocation visits the ordered candidates, funds whole amounts only and never dips below any source reserve. Later smaller items may be funded after a reserve deferral.
- **Internal transfer batch.** Transfer totals exactly equal the eligible funded lines grouped by pair and currency. No external beneficiary or currency conversion is introduced.
- **Source projection.** Projected source posted and available amounts are recomputed from actual opening figures, unchanged holds, and planned debit totals.
- **Unposted review artifact.** Output captures the transfer plan, all thirty line outcomes and deferral totals without claiming a booked payment or bank receipt.
