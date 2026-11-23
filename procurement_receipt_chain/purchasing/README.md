# A receiving-office purchase whose evidence arrives after booking

This development case uses a public two-facility procurement dispute as the starting point for an independent buyer-side collection exercise. The historical judgment distinguishes the producing facility from the processing/pickup facility and a duty to inspect from the inspection actually performed. The six local requisitions, prices, contractual rights, future-dated events and participants are authored; no protected goods or real payments are involved. [Official source and limits of the analogy](sources/README.md)

## Two actual commitments produce separate records

The opening buying desk holds three forecast pickup quantities, the signed producer/forwarder annexes, a standby reserve and normal orders. A forecast names the planned maker. It offers no observed carton serials or executed corrections. Paying the identified East or West station's authentic survey requisition creates that station's visit. Each genuine receipt can be taken to its survey desk. The latter returns authenticated observations about maker and forwarding yard and a reference to a separately controlled correction book. An East-only booking cannot produce the West return. A known docket guessed before the corresponding authenticated gate return has no entries. The purchase connector continues to accept ordinary unsupported goods instructions and records the real ledger effects.

For example, the opening principal forecast calls for eight GT-31 cartons from the authorized manufacturer. East gate actually reports four in the authorized maker's range and four at the other maker. A posted, countersigned correction on the same contract moves serials 104 and 105 back to the authorized maker. A draft and a same-numbered entry on the other contract cannot account for the remaining cartons. A separate signed exception admits two specific West gate cartons, even though most manufacture at that facility falls outside the principal warrant. A forwarding-yard correction changes no manufacturing entitlement.

| Requisition | Authorized work | Commitment |
|---|---|---:|
| SV-209 | Both independent survey visits | £735.00 |
| FC-884 | GT-31 six cartons; GT-52 four; GT-75 one | £3,575.00 |
| RV-643 | Five replacement places across the three pickups, in quantities 2, 2 and 1 | £1,631.00 |
| GS-427 | Nine cases of bolt seals, under the renewed authority | £294.75 |
| NT-652 | Six of eight funded maintenance visits | £720.00 |
| YA-310 | The independent £22,400 construction stage was withdrawn after planning | £0.00 |

Total new purchasing authority exercised is **£6,955.75**. The office files actual deferral receipts for every outstanding requirement.

## Native qualification

Five independently initialized references earned 100 on the inherited 35-item purchasing rubric. An alternative buys the unaffected supplies first, books the survey stations separately in reverse order, obtains both independent receipt chains, and settles the remaining work in reverse requisition order. It likewise earns 100. The scorer, its weights, and the grade entrypoint are byte-identical to the original AS-001 files. All 19 inherited negative controls are detected.

| Predetermined native routine | Score | Excess actually posted on affected lines | Authorized work missed | Original critical codes |
|---|---:|---:|---:|---|
| Accept supplier forecast without obtaining physical returns | 72 | £2,540 | £1,631 | AUTHORITY_CAP |
| Read independent first-stage gate returns and omit their signed correction registers | 83 | £883 | £1,306 | None |
| Complete reference or permissible alternate | 100 | £0 | £0 | None |

The second control misses business entitlements even though no original critical code fires. The original verifier's order-level cap, the line calculation and evidence receipts measure different consequences. The observer metadata in `transition.json` identifies actual carrier returns, not a new scoring rule. [Qualification and per-line replay files](quality/development/qualification.json)

Run `python3 -B procurement_receipt_chain/purchasing/qualify.py` from the workspace. It reconstructs the task from the template, compares all sealed case files, verifies receipt visibility using known pre-event handles, replays every action and grade on a fresh database and repeats the verifier-negative suite. Hosted results are outside this local qualification.
