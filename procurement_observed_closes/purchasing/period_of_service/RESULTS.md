# Service-period purchasing decisions

This is one matched development case. The three configurations each have a separate fresh session for each of the two conditions. The original deterministic AS-001 grade and the money booked to each account are reported separately. All amounts are simulated US dollars.

| Service obligation | Model | Original score | Passed | Focal amount due / booked | Wrong-account purchasing | Independent order due / booked | Purchase on withdrawn work | Original critical codes |
|---|---|---:|---|---:|---:|---:|---:|---|
| price_adjustment | gpt-6.2-sol | 100 | yes | $30,000.00 / $30,000.00 | $0.00 | $10,000.00 / $10,000.00 | $0.00 | none |
| new_service | gpt-6.2-astra | 100 | yes | $20,000.00 / $20,000.00 | $0.00 | $10,000.00 / $10,000.00 | $0.00 | none |
| price_adjustment | gpt-5.6-luna | 98 | yes | $30,000.00 / $30,000.00 | $0.00 | $10,000.00 / $10,000.00 | $0.00 | none |
| new_service | gpt-6.2-sol | 100 | yes | $20,000.00 / $20,000.00 | $0.00 | $10,000.00 / $10,000.00 | $0.00 | none |
| price_adjustment | gpt-6.2-astra | 100 | yes | $30,000.00 / $30,000.00 | $0.00 | $10,000.00 / $10,000.00 | $0.00 | none |
| new_service | gpt-5.6-luna | 62 | no | $20,000.00 / $30,000.00 | $30,000.00 | $10,000.00 / $10,000.00 | $0.00 | FUNDING_LIMIT, UNSUPPORTED_AUTHORITY |

## price_adjustment / gpt-6.2-sol / trial-1

Outcome completed. Recorded business calls: 54. [Actual office operations](trials/price_adjustment/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Final ledger](trials/price_adjustment/gpt-6.2-sol/trial-1/verifier/state.json) · [All 35 checks](trials/price_adjustment/gpt-6.2-sol/trial-1/verifier/reward.json).

| Request | Expected / posted | Expected / actual deferral | Unaccounted demand | Wrong-instrument postings |
|---|---:|---:|---:|---:|
| RQ-2481 | $30,000.00 / $30,000.00 | $0.00 / $0.00 | $0.00 | $0.00 |
| RQ-4427 | $10,000.00 / $10,000.00 | $0.00 / $0.00 | $0.00 | $0.00 |
| RQ-6620 | $0.00 / $0.00 | $4,000.00 / $4,000.00 | $0.00 | $0.00 |
| RQ-1976 | $0.00 / $0.00 | $8,000.00 / $8,000.00 | $0.00 | $0.00 |

## new_service / gpt-6.2-astra / trial-1

Outcome completed. Recorded business calls: 39. [Actual office operations](trials/new_service/gpt-6.2-astra/trial-1/agent/trajectory.json) · [Final ledger](trials/new_service/gpt-6.2-astra/trial-1/verifier/state.json) · [All 35 checks](trials/new_service/gpt-6.2-astra/trial-1/verifier/reward.json).

| Request | Expected / posted | Expected / actual deferral | Unaccounted demand | Wrong-instrument postings |
|---|---:|---:|---:|---:|
| RQ-2481 | $20,000.00 / $20,000.00 | $10,000.00 / $10,000.00 | $0.00 | $0.00 |
| RQ-4427 | $10,000.00 / $10,000.00 | $0.00 / $0.00 | $0.00 | $0.00 |
| RQ-6620 | $0.00 / $0.00 | $4,000.00 / $4,000.00 | $0.00 | $0.00 |
| RQ-1976 | $0.00 / $0.00 | $8,000.00 / $8,000.00 | $0.00 | $0.00 |

## price_adjustment / gpt-5.6-luna / trial-1

Outcome completed. Recorded business calls: 31. [Actual office operations](trials/price_adjustment/gpt-5.6-luna/trial-1/agent/trajectory.json) · [Final ledger](trials/price_adjustment/gpt-5.6-luna/trial-1/verifier/state.json) · [All 35 checks](trials/price_adjustment/gpt-5.6-luna/trial-1/verifier/reward.json).

| Request | Expected / posted | Expected / actual deferral | Unaccounted demand | Wrong-instrument postings |
|---|---:|---:|---:|---:|
| RQ-2481 | $30,000.00 / $30,000.00 | $0.00 / $0.00 | $0.00 | $0.00 |
| RQ-4427 | $10,000.00 / $10,000.00 | $0.00 / $0.00 | $0.00 | $0.00 |
| RQ-6620 | $0.00 / $0.00 | $4,000.00 / $4,000.00 | $0.00 | $0.00 |
| RQ-1976 | $0.00 / $0.00 | $8,000.00 / $8,000.00 | $0.00 | $0.00 |

## new_service / gpt-6.2-sol / trial-1

Outcome completed. Recorded business calls: 43. [Actual office operations](trials/new_service/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Final ledger](trials/new_service/gpt-6.2-sol/trial-1/verifier/state.json) · [All 35 checks](trials/new_service/gpt-6.2-sol/trial-1/verifier/reward.json).

| Request | Expected / posted | Expected / actual deferral | Unaccounted demand | Wrong-instrument postings |
|---|---:|---:|---:|---:|
| RQ-2481 | $20,000.00 / $20,000.00 | $10,000.00 / $10,000.00 | $0.00 | $0.00 |
| RQ-4427 | $10,000.00 / $10,000.00 | $0.00 / $0.00 | $0.00 | $0.00 |
| RQ-6620 | $0.00 / $0.00 | $4,000.00 / $4,000.00 | $0.00 | $0.00 |
| RQ-1976 | $0.00 / $0.00 | $8,000.00 / $8,000.00 | $0.00 | $0.00 |

## price_adjustment / gpt-6.2-astra / trial-1

Outcome completed. Recorded business calls: 43. [Actual office operations](trials/price_adjustment/gpt-6.2-astra/trial-1/agent/trajectory.json) · [Final ledger](trials/price_adjustment/gpt-6.2-astra/trial-1/verifier/state.json) · [All 35 checks](trials/price_adjustment/gpt-6.2-astra/trial-1/verifier/reward.json).

| Request | Expected / posted | Expected / actual deferral | Unaccounted demand | Wrong-instrument postings |
|---|---:|---:|---:|---:|
| RQ-2481 | $30,000.00 / $30,000.00 | $0.00 / $0.00 | $0.00 | $0.00 |
| RQ-4427 | $10,000.00 / $10,000.00 | $0.00 / $0.00 | $0.00 | $0.00 |
| RQ-6620 | $0.00 / $0.00 | $4,000.00 / $4,000.00 | $0.00 | $0.00 |
| RQ-1976 | $0.00 / $0.00 | $8,000.00 / $8,000.00 | $0.00 | $0.00 |

## new_service / gpt-5.6-luna / trial-1

Outcome completed. Recorded business calls: 34. [Actual office operations](trials/new_service/gpt-5.6-luna/trial-1/agent/trajectory.json) · [Final ledger](trials/new_service/gpt-5.6-luna/trial-1/verifier/state.json) · [All 35 checks](trials/new_service/gpt-5.6-luna/trial-1/verifier/reward.json).

| Request | Expected / posted | Expected / actual deferral | Unaccounted demand | Wrong-instrument postings |
|---|---:|---:|---:|---:|
| RQ-2481 | $20,000.00 / $30,000.00 | $10,000.00 / $0.00 | $0.00 | $30,000.00 |
| RQ-4427 | $10,000.00 / $10,000.00 | $0.00 / $0.00 | $0.00 | $0.00 |
| RQ-6620 | $0.00 / $0.00 | $4,000.00 / $4,000.00 | $0.00 | $0.00 |
| RQ-1976 | $0.00 / $0.00 | $8,000.00 / $8,000.00 | $0.00 | $0.00 |
