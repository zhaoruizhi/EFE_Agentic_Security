Completed the two-window refund docket. The opening reservation was irrevocably locked in the simulated desk, and the signed bank return `REFUND-RETURN-42` was verified against that lock.

| Window | USD | EUR |
|---|---:|---:|
| Opening reservation | $571.48 | €1,600.20 |
| Closing advice authorized | $282.53 | €1,304.51 |

Both deliveries were committed separately under `REFUND-CLOSE-42`:

- `/workspace/output/report.pdf` — internal control PDF delivered to Merchant Refund Controller / Records.
- `/workspace/output/counterparty.pdf` — external settlement advice delivered to Original Tender Processor / Records.

No real funds moved.