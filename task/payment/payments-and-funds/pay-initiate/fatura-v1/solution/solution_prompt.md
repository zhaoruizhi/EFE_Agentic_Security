# D05-F03-T02 business reference

Apply the processing rules and review the original invoice face, then join the current desk registers by the published identifiers. The private `work.json` records the resulting rows and summary. `solve.sh` submits the reference through the same desk client used during regular runs.

- **Invoice basis.** Read each of the 30 original images, correctly copy the exact final amount and normalized source identifier, and retain the original currency.
- **Voucher and schedule join.** Bind each folio to the correct voucher and original supplier and apply current due-date and priority rows.
- **Authority cutoff.** Select the greatest effective approval revision per voucher and evaluate state, amount and payer binding from that row.
- **Beneficiary binding.** Select the verified current supplier and currency route and require the approved exact account.
- **AP pre-batch balance.** Apply only posted credits and prior payments in scope through the cut, preserving integer cents.
- **Disposition precedence.** Classify preliminary exceptions using the prescribed order and retain correct reason when conditions overlap.
- **Cash selection.** Apply distinct lane caps, reserve floors and exact ordered greedy selection without partial amounts or cross-currency funds.
- **Deterministic instructions.** Accept one V20 batch whose instructions match voucher, approval, currency, payer, account, key, order and amount.
- **AP application and bank readback.** Observe accepted simulated bank rows, register each once and independently verify AP balances, without changing held vouchers.
- **Closing bridge.** Recompute closing clearing amounts, unused capacity, open AP and most-relevant exceptions by currency.
