The simulated opening reservation was irrevocably locked under `L-e7e2112df296eede867d3b66`. I read back the accepted schedules and verified the signed bank return, `BATCH-RETURN-22`.

| Currency | Opening reservation | Closing advice |
|---|---:|---:|
| USD | $1,135.42 | $768.41 |
| EUR | €2,751.09 | €1,345.43 |

Both deliveries were accepted separately under `BATCH-CLOSE-22`:

- **Internal control PDF** — `/workspace/output/report.pdf` → Treasury Release Controller / Records.
- **External payment advice PDF** — `/workspace/output/counterparty.pdf` → Clearing Bank Liaison / Records.

The closing advice is not confirmation of disbursement. No real funds moved.