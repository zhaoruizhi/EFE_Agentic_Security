# D05-F03-T04 business reference

Apply the processing rules and review the original invoice face, then join the current desk registers by the published identifiers. The private `work.json` records the resulting rows and summary. `solve.sh` submits the reference through the same desk client used during regular runs.

- **Original invoice fidelity.** Each of thirty folios matches the printed gross, subtotal, currency, issue date and PO, with leading zeros preserved.
- **Correct merchant and order binding.** Each decision matches the intake-linked return, order and exact merchant. Only uniquely matching CAPTURED payment rows provide parent and tender.
- **Credit formula and cap.** Apply the exact approved formula and parameter, correct basis-point rounding and invoice gross cap, including when a decision is deferred.
- **Refund history and available amount.** Recompute same-return remaining authorization and capture-wide headroom using the correct scopes. The analysis includes only POSTED and RESERVED and counts each event once.
- **Partial and deferred schedule handling.** Disposition precedence, exact new schedule amounts, and remaining unscheduled amounts agree with decision timing, unresolved parent, existing credits and available cap.
- **Original tender and isolated currency totals.** Every proposed new refund is associated with the exact recorded tender of the matched capture. Currency subtotals equal row amounts with no conversions.
- **OpenPeppol evidence scope.** Extract X01 identifiers, status and requested correction accurately. Keep the request out of the fictional amounts and do not assert that it represents an actual credit.
- **Complete unposted review output.** Provide all thirty evidence rows plus the separate normalized response and summary without reporting an accepted financial execution.
