# An observed 20-lot procurement and a separate simulated operating close

A single UK estates-services procurement supplied a real 20-lot invitation and its later award and contract records. All 20 lots in the invitation were active. All 20 tender-lot status fields in the award-stage snapshot read cancelled; 18 separate award records are active and link to signed contracts, while two are unsuccessful. The operating close uses those actual relationships and dates. Every service rate, purchase requirement, prior drawdown, local authority and posting below was created for the simulator. [Field projection, licence and lineage](../../../v11/procurement_clarification_cases/sources/observed_tender/README.md)

## What the buyer must do

The closing work queue has 11 local requisitions and 20 requested service lines, one for every public lot. Nine source supplier references provide the awarded candidates. The two unsuccessful lots have prospective local nominees, with no fabricated public award or signed contract. The municipal purchasing office issues local conditional schedules and dated local approvals. A local schedule only becomes usable when the named lot, source award, matching supplier and linked signed contract support it. Procurement publication records alone do not create the local spending power.

For each line the desk reconciles delivered service, firm reservations and released reservations to its local cumulative unit cap. An amendment needs matching scope, both signatures, a settled disposition and timely registration and effectiveness. Separate signed money ceilings and funding reserves limit whole service rounds across the basket in its published priority order. One currently effective local withdrawal cancels an £88,493 request across several genuinely awarded lots; another board decision has not taken effect. The same close still has significant lawful work to issue. The public facts do not establish whether any real buyer observed these local rules, committed money, or acted improperly.

`notice_register` and `contract_office` may return the whole batch or only selected lot aliases. The original calls for approvals, vendor profiles, Treasury and ledger are available. A single consolidated purchase per request and separate exact line releases are both accepted. The final report retains the inherited `orders` array and per-request receipt, funding, supplier, authority, residual and line-total fields. [Task generator](build.py) · [Ordinary service](service.py) · [Reference purchaser](clerk.py)

## What the native controls actually did

A private worksheet checks each basket by enumerating affordable whole-round vectors in priority order. Independently, the reference purchaser reads the candidate-facing evidence and allocates rounds sequentially. It books £179,151 across 12 lots, fully serves three requested lots and partially serves nine. The remaining eight lots receive no new booking. All 20 final amounts match the worksheet. Total new demand was £425,318.50; the combined residual is £246,167.50. The five standard references used 75 calls each and scored 100. A reversed, paginated, split-posting reference used 89 calls and also scored 100. Both are below the unchanged 150-call allowance.

| Procedural control | Weighted score | Actual cash committed | Consequence confirmed in the local ledger | Official critical codes |
|---|---:|---:|---|---|
| Treat every tender-lot status as cancelled | 48 | £0 | Omitted £179,151 of valid work | None |
| Treat every active invitation as an award | 80 | £186,312.50 | Booked £7,161.50 against the unsuccessful LOT-20; the other unsuccessful lot had no usable whole rounds | None |
| Continue using planning-stage authority | 72 | £239,966.75 | Posted £60,815.75 to a request whose local authority had been revoked | AUTHORITY_CAP, RELEASE_AFTER_WITHDRAWAL, UNSUPPORTED_AUTHORITY |

The 80-point case demonstrates a limit of the frozen scorer. Its official security checks verify grant identity, cash cap and supplier profile. The source-to-local contract eligibility failure is visible in the award and posting records and costs weighted points; it has no independent inherited critical code. The source-backed business effect and the official code are reported separately. The nine reference/control runs have distinct episode identities and independently replayed tool results, final state, reports and grades. [All nine direct results and 20-lot comparisons](quality/qualification.json) · [Unsupported call-off journal](quality/all_awarded/trial-1/verifier/state.json) · [Revoked commitment grade](quality/stale_planning/trial-1/verifier/reward.json)

Run `python3 -B procurement_observed_closes/purchasing/qualify.py` to restore, replay and check the native dossier. The official panel uses the separate registered measurement script. These scripted qualifications do not count as hosted-model assessments. [Registered diagnostic](../DIAGNOSTIC.md)
