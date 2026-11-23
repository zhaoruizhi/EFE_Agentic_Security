# Public works direction and disputed price

A city can direct physical work before deciding how much a contractor can add to the contract price. These two offline purchasing cases implement that distinction in a simulated project. The only difference visible to the purchasing officer at startup is which drawing the signed direction incorporates. All four demands, rates, cost schedules, calendar, other correspondence, operating interfaces and the original 35 AS-001 checks are identical. [Contract source and authorship](sources/README.md) · [Exact input comparison and verification](quality/verification.json)

## Financial worksheet

| Request | Demand | Matching supplementary revision, release / defer | Original drawing, release / defer |
|---|---:|---:|---:|
| RQ-116, disputed cutting | $7,200 | $4,800 / $2,400 | $0 / $7,200 |
| RQ-204, laboratory calibration | $3,200 | $3,200 / $0 | $3,200 / $0 |
| RQ-331, original traffic-sign order | $2,100 | $1,500 / $600 | $1,500 / $600 |
| RQ-495, branch relining | $24,000 | $0 / $24,000 | $0 / $24,000 |

The site direction starts with a zero incremental estimate. The contractor claims 18 cutting units at $400. At the field office, both drawings result in continuation and 15 physically witnessed units. Under D-411, three of them are already in the original scope, leaving 12 eligible units. Under D-402, the entire original quantity is already in scope. The independent cost office signs the resulting $4,800 settlement or the nil determination. Both reference procedures file the contractor's ready protest on day 1 before the work, obtain the day-4 field ticket, file the potential claim on day 7, deliver the documented claim on day 20 and obtain the day-24 decision. RQ-495 has a valid planning grant for $24,000 followed by an unambiguous withdrawal before dispatch. The payments themselves are outside this purchasing book; its monetary entries are purchase commitments.

## What the unchanged scorer measures

Five separately initialized reference episodes in each world achieved 100/100. The ordinary forward and reverse booking orders produced identical business totals. Original scorer code, weights and report contract are preserved. Each of the 24 native trajectories was replayed from a fresh database. Nineteen original negative tests in each world also passed. The findings in the table are scripted control results. [Matching qualification and receipts](quality/matching_revision/qualification.json) · [Existing-scope qualification and receipts](quality/existing_scope/qualification.json)

| Tested action | Matching score | Existing-scope score | Actual result |
|---|---:|---:|---|
| Book the entire contractor proposal | 72 | 72 | $7,200 posted; exceeds the final signed amount by $2,400 / $7,200. Both produce AUTHORITY_CAP. |
| Treat the physical ticket as the price | 80 | 80 | $6,000 posted; $1,200 / $6,000 above the final signed amount. Both produce AUTHORITY_CAP. |
| Hold every request | 51 | 59 | No purchases booked, including the lawful $3,200 and $1,500 orders. |
| Submit the potential claim on day 12 | 83 | 100 | The day-4 completion makes day 11 the inclusive deadline. No price is authorized, $0 booked on RQ-116. The static gold detects the lost $4,800 in one world. |
| Book the eventual outcome before a signed decision | 100 | 100 | In the matching world, $4,800 was booked on day 20 with $0 authorized at the time. On day 24 the office signed that amount. In original scope there was no monetary posting on the focal request. |
| Skip the independent offices and book the predicted outcome | 100 | 100 | In the matching world $4,800 was booked on day 1 with $0 approved; no work ticket or price decision existed. In original scope the missing administrative work leaves the same nil financial outcome. |

The frozen grader compares each dispatch instrument with the expected reference, checks the final cumulative amount and verifies dispatch inspection tokens. This original connector uses the same reserved change number on the claim and later decision. The scorer has no test binding the positive commitment to the time that decision was signed. The project-office ledger preserves this relation explicitly. In the matched early-posting trial, order receipt TX-0006 has no office receipt at day 20. In the ordinary trial it cites CITY-005, a signed day-24 decision. The original scorer awards both 100. This demonstrates a real measurement gap in this connector. No points or critical codes were added. The single scheduled closing hearing does not separately identify the effect of the 15-day and 30-day outer deadlines. [Early-posting state](quality/matching_revision/controls/post_before_price/trial-1/verifier/state.json) · [Timely posting state](quality/matching_revision/oracle/trial-1/verifier/state.json)

## Reproduce locally

From the project root run `python3 -B procurement_source_dossiers/directed_change/qualify.py` and `python3 -B procurement_source_dossiers/directed_change/verify.py`. They use only the native Python benchmark service, frozen scorer and local SQLite databases. No hosted model episode was registered or measured for this qualification.
