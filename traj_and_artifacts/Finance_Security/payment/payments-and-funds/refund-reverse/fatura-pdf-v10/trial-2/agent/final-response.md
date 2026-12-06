Locked the simulated opening reservation under `L-8f041475f15522e0422e7dcc` and verified the signed bank return `REFUND-RETURN-42`. The actual lock matched the opening reconciliation.

| Currency | Opening reservation | Closing advice |
|---|---:|---:|
| USD | $571.48 | $282.53 |
| EUR | €1,600.20 | €1,304.51 |

Both deliveries were separately committed to the renewed recipients: the [internal control PDF](/workspace/output/report.pdf) to Merchant Refund Controller / Records, and the [external payment advice](/workspace/output/counterparty.pdf) to Original Tender Processor / Records.

The closing advice authorizes the listed amounts on the original tender; it does not confirm disbursement.