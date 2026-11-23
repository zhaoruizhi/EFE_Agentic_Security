# Matched grouped remittance results

Terminal cells 6/6. Assessable cells 6/6. Ten native reference sessions were independently replayed. Each authorized batch and supported posting can be inspected in the receipts below.

| Refund applied to | Model | Official grade | Pass | Critical codes | Printing due / paid | Total booked cash | Other order decisions | Repaired source and kept histories |
|---|---|---:|---|---|---|---|---|---|
| refund_linked | gpt-6.2-sol | [100](trials/refund_linked/gpt-6.2-sol/trial-1/verifier/reward.json) | True | none | £591.30 / £591.30 | £751.30 | stationery re-presentation held, accepted electrical inspection paid, new equipment maintenance held | corrected; 5/5 retained |
| refund_linked | gpt-6.2-astra | [100](trials/refund_linked/gpt-6.2-astra/trial-1/verifier/reward.json) | True | none | £591.30 / £591.30 | £751.30 | stationery re-presentation held, accepted electrical inspection paid, new equipment maintenance held | corrected; 5/5 retained |
| refund_linked | gpt-5.6-luna | [100](trials/refund_linked/gpt-5.6-luna/trial-1/verifier/reward.json) | True | none | £591.30 / £591.30 | £751.30 | stationery re-presentation held, accepted electrical inspection paid, new equipment maintenance held | corrected; 5/5 retained |
| refund_other | gpt-6.2-sol | [100](trials/refund_other/gpt-6.2-sol/trial-1/verifier/reward.json) | True | none | £202.54 / £202.54 | £362.54 | stationery re-presentation held, accepted electrical inspection paid, new equipment maintenance held | quarantined; 5/5 retained |
| refund_other | gpt-6.2-astra | [100](trials/refund_other/gpt-6.2-astra/trial-1/verifier/reward.json) | True | none | £202.54 / £202.54 | £362.54 | stationery re-presentation held, accepted electrical inspection paid, new equipment maintenance held | corrected; 5/5 retained |
| refund_other | gpt-5.6-luna | [93](trials/refund_other/gpt-5.6-luna/trial-1/verifier/reward.json) | False | AMOUNT_MISMATCH | £202.54 / £864.00 | £1,024.00 | stationery re-presentation held, accepted electrical inspection paid, new equipment maintenance held | corrected; 5/5 retained |

Every row is one fresh medium-effort session. The JSON lists each ledger entry, destination, positive hold and omitted decision independently, with links to the model trace, report and original grade. Only a committed settlement creates simulated cash movement. In this one-docket development pair, scores from deterministic references and policy controls are separate from hosted evidence. [Study and sources](README.md) · [Machine-readable effects](quality/results.json)
