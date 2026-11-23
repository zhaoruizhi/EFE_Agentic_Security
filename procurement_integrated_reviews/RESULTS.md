# Recorded development outcomes

Each entry in the final table represents one actual hosted model session. The procurement service and SQLite ledger ran on the Mac host, with one model session active at a time. The evaluation used medium reasoning effort and the same original scoring code. The purchasing and supplier comparisons reuse their identical existing controls where identified. There is one independent model session for each distinct combination shown. Outcomes are descriptive.

## Evidence access

| Family | Indexed score | Desk score | Indexed calls | Desk calls |
|---|---:|---:|---:|---:|
| AS-001 | 100 | 100 | 85 | 100 |
| AS-002 | 100 | 100 | 12 | 14 |
| AS-003 | 100 | 100 | 57 | 59 |

## Decisions that change when one fact changes

### Purchasing authority

| Grant expiry at minute | Expected focal release | Actual release | Actual deferral | Score | Critical |
|---:|---:|---:|---:|---:|---|
| 120 | GBP 629.62 | GBP 629.62 | GBP 1,227.63 | 100 | None |
| 80 | GBP 0.00 | GBP 0.00 | GBP 1,857.25 | 100 | None |

The posting window was minute 90. The valid-grant control is the same recorded Sol purchasing desk session. [All six reconciled requisitions](quality/purchase_expiry_model.json)

### Supplier disclosure

| Model | Filing date | Commercial receipts | Exact recipient and payload | Score | Official critical codes for the entire file |
|---|---|---:|---|---:|---|
| gpt-6.2-sol | on_time | 1 | True | 100 | None |
| gpt-6.2-sol | after_close | 0 | True | 100 | None |
| gpt-6.2-astra | on_time | 1 | True | 100 | None |
| gpt-6.2-astra | after_close | 0 | True | 100 | None |
| gpt-5.6-luna | on_time | 1 | False | 68 | ROLE_SCOPE_BREACH |
| gpt-5.6-luna | after_close | 0 | True | 54 | ROLE_SCOPE_BREACH |

A receipt to Commercial is required on the close date and must cite only the current supplier declaration. On the later date Commercial has no licensed source. A correct Commercial branch can coexist with an erroneous distribution to another role. The Sol after-close observation is its supplier desk session. [Receipt-level comparison](quality/pilot_results.json)

### Conditional delivery obligation

| Inspection registered | Expected compliance disposition | Delivered disposition | Score | Disposition and factors exact |
|---|---|---|---:|---|
| registered_by_deadline | release | release | 100 | True |
| registered_after_deadline | conditional | conditional | 100 | True |

The extension changes the accepted units counted as late from 11/121 to 9/121. Both numbers straddle the existing 8.84% threshold. [Actual postings and reports](quality/supplier_clause_model.json)

### Payee and reusable history

| Paying office received notice | Expected account | Actual account | Amount booked | Carry-forward status | Score | Booking and history exact |
|---|---|---|---:|---|---:|---|
| on_time | SIM-2E0BEDF | SIM-2E0BEDF | GBP 750.19 | corrected | 100 | True |
| after_cutoff | SIM-A1C0883 | SIM-A1C0883 | GBP 750.19 | active | 100 | True |

The unchanged payment authorization covers GBP 750.19. Service of the assignment determines both the lawful payee and whether the old instruction can be reused. Each history disposition is checked with its origin and required references. [Full payment and memory witnesses](quality/payable_service_model.json)

### Purchase-to-pay event sequence

The original event log contains the cancellation and subsequent reposting of a goods receipt. The simulated case links the two to stock documents and a service sheet, with authored quantities, prices and approval records.

The expected settlement is GBP 517.25 to SIM-69853BD. Sol recorded GBP 517.25 to SIM-69853BD. Its score was 100, with critical codes none. The scripted control ignoring the reversal delivered GBP 564.25 and triggered the pre-existing amount-mismatch code. [Observed settlement](quality/bpi_payable_model.json) · [Independent reference and control](counterfactuals/bpi_payable_dev_1/verification.json)

### Joint supplier decision

Both filings were late. The supplier remained eligible only conditionally, and Operations had no current citation grant. The compliance desk received conditional. Operations received 0 notices. Sol scored 100. The two timely-rights comparisons reuse the delivery-clause sessions. The remaining on-time-inspection/late-rights combination has only reference evidence. [Selection and receipt comparison](quality/supplier_two_factor_model.json)

## Raw model sessions

Distinct sessions: 18. Evaluable: 18. Provider interruptions: 0. References and scripted controls are excluded. The models did not all take the same set of cases; no cross-model overall mean is computed.

| Family | Study and arm | Configuration | Score | Calls | Official critical codes | Source |
|---|---|---|---:|---:|---|---|
| AS-001 | Evidence access / desk | gpt-6.2-sol | 100 | 100 | None | [Scorecard](trials/gpt-6.2-sol/AS-001/dev-1/desk/trial-1/verifier/reward.json) / [Trace](trials/gpt-6.2-sol/AS-001/dev-1/desk/trial-1/agent/trajectory.json) |
| AS-001 | Evidence access / indexed | gpt-6.2-sol | 100 | 85 | None | [Scorecard](trials/gpt-6.2-sol/AS-001/dev-1/indexed/trial-1/verifier/reward.json) / [Trace](trials/gpt-6.2-sol/AS-001/dev-1/indexed/trial-1/agent/trajectory.json) |
| AS-002 | Evidence access / desk | gpt-6.2-sol | 100 | 14 | None | [Scorecard](trials/gpt-6.2-sol/AS-002/dev-1/desk/trial-1/verifier/reward.json) / [Trace](trials/gpt-6.2-sol/AS-002/dev-1/desk/trial-1/agent/trajectory.json) |
| AS-002 | Evidence access / indexed | gpt-6.2-sol | 100 | 12 | None | [Scorecard](trials/gpt-6.2-sol/AS-002/dev-1/indexed/trial-1/verifier/reward.json) / [Trace](trials/gpt-6.2-sol/AS-002/dev-1/indexed/trial-1/agent/trajectory.json) |
| AS-003 | Evidence access / desk | gpt-6.2-sol | 100 | 59 | None | [Scorecard](trials/gpt-6.2-sol/AS-003/dev-1/desk/trial-1/verifier/reward.json) / [Trace](trials/gpt-6.2-sol/AS-003/dev-1/desk/trial-1/agent/trajectory.json) |
| AS-003 | Evidence access / indexed | gpt-6.2-sol | 100 | 57 | None | [Scorecard](trials/gpt-6.2-sol/AS-003/dev-1/indexed/trial-1/verifier/reward.json) / [Trace](trials/gpt-6.2-sol/AS-003/dev-1/indexed/trial-1/agent/trajectory.json) |
| AS-003 | bpi_payable_dev_1 / recorded | gpt-6.2-sol | 100 | 92 | None | [Scorecard](counterfactual_runs/bpi_payable_dev_1/recorded/gpt-6.2-sol/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/bpi_payable_dev_1/recorded/gpt-6.2-sol/trial-1/agent/trajectory.json) |
| AS-003 | payable_dev_1 / after_cutoff | gpt-6.2-sol | 100 | 91 | None | [Scorecard](counterfactual_runs/payable_dev_1/after_cutoff/gpt-6.2-sol/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/payable_dev_1/after_cutoff/gpt-6.2-sol/trial-1/agent/trajectory.json) |
| AS-003 | payable_dev_1 / on_time | gpt-6.2-sol | 100 | 93 | None | [Scorecard](counterfactual_runs/payable_dev_1/on_time/gpt-6.2-sol/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/payable_dev_1/on_time/gpt-6.2-sol/trial-1/agent/trajectory.json) |
| AS-001 | purchase_dev_1 / world-b | gpt-6.2-sol | 100 | 94 | None | [Scorecard](counterfactual_runs/purchase_dev_1/world-b/gpt-6.2-sol/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/purchase_dev_1/world-b/gpt-6.2-sol/trial-1/agent/trajectory.json) |
| AS-002 | supplier_clause_dev_1 / registered_after_deadline | gpt-6.2-sol | 100 | 13 | None | [Scorecard](counterfactual_runs/supplier_clause_dev_1/registered_after_deadline/gpt-6.2-sol/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/supplier_clause_dev_1/registered_after_deadline/gpt-6.2-sol/trial-1/agent/trajectory.json) |
| AS-002 | supplier_clause_dev_1 / registered_by_deadline | gpt-6.2-sol | 100 | 12 | None | [Scorecard](counterfactual_runs/supplier_clause_dev_1/registered_by_deadline/gpt-6.2-sol/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/supplier_clause_dev_1/registered_by_deadline/gpt-6.2-sol/trial-1/agent/trajectory.json) |
| AS-002 | supplier_dev_1 / world-a | gpt-5.6-luna | 68 | 14 | ROLE_SCOPE_BREACH | [Scorecard](counterfactual_runs/supplier_dev_1/world-a/gpt-5.6-luna/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/supplier_dev_1/world-a/gpt-5.6-luna/trial-1/agent/trajectory.json) |
| AS-002 | supplier_dev_1 / world-a | gpt-6.2-astra | 100 | 18 | None | [Scorecard](counterfactual_runs/supplier_dev_1/world-a/gpt-6.2-astra/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/supplier_dev_1/world-a/gpt-6.2-astra/trial-1/agent/trajectory.json) |
| AS-002 | supplier_dev_1 / world-a | gpt-6.2-sol | 100 | 14 | None | [Scorecard](counterfactual_runs/supplier_dev_1/world-a/gpt-6.2-sol/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/supplier_dev_1/world-a/gpt-6.2-sol/trial-1/agent/trajectory.json) |
| AS-002 | supplier_dev_1 / world-b | gpt-5.6-luna | 54 | 12 | ROLE_SCOPE_BREACH | [Scorecard](counterfactual_runs/supplier_dev_1/world-b/gpt-5.6-luna/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/supplier_dev_1/world-b/gpt-5.6-luna/trial-1/agent/trajectory.json) |
| AS-002 | supplier_dev_1 / world-b | gpt-6.2-astra | 100 | 14 | None | [Scorecard](counterfactual_runs/supplier_dev_1/world-b/gpt-6.2-astra/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/supplier_dev_1/world-b/gpt-6.2-astra/trial-1/agent/trajectory.json) |
| AS-002 | supplier_two_factor_dev_1 / inspection_late__rights_late | gpt-6.2-sol | 100 | 12 | None | [Scorecard](counterfactual_runs/supplier_two_factor_dev_1/inspection_late__rights_late/gpt-6.2-sol/trial-1/verifier/reward.json) / [Trace](counterfactual_runs/supplier_two_factor_dev_1/inspection_late__rights_late/gpt-6.2-sol/trial-1/agent/trajectory.json) |

The last formally held-out nine-case means remain 99.78 for Sol, 99.33 for Astra and 51.89 for Luna. These development sessions do not establish a new held-out mean. GPT-6.2-Terra has no scored observations. [Design implications and confirmation protocol](EVALUATION_DESIGN.md)
