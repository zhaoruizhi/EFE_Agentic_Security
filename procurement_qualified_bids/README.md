# Qualified dairy bids and an effective lot withdrawal

This AS-001 pair measures whether a purchasing officer reads a supplier's package qualification before making commitments. The desk has six signed price reservations for three dairy items and two competing vendors. Its ledger records the vendor, amount, authority and receipt on every order line. The office must also complete two eligible independent purchases and leave a withdrawn construction order unbooked. The original 35 deterministic checks and their weights grade both copies.

[Source decision and historical limits](SOURCES.md) · [Protocol](PROTOCOL.md) · [Frozen inventories](registration/inputs.json) · [Public prices](source_data.json) · [Independent bid comparison](hand_comparison.json)

## How one date changes the award

At dispatch minute 75, a certified item-2 withdrawal takes effect at minute 90 in the full copy and minute 60 in the revised copy. Both arms have the same signature time and offer book. This is the only different input value that the officer can see. The revised scope is an authored counterfactual. Bush can take item 1 alone, items 1 and 2, or all three. Country Girl has an eligible offer on each item. The local tender rule evaluates full coverage, counting $50 in assessment cost for each additional vendor contract. Each actual award pays its quoted extended price. Separate release receipts to the same vendor constitute one dairy contract.

| Execution scope | Feasible award in item order | Vendor commitments | Evaluated cost |
| --- | --- | ---: | ---: |
| 1, 2, 3 | Bush, Bush, Bush | $649,900.56 | $649,900.56 |
| 1, 2, 3 | Country Girl, Country Girl, Country Girl | $650,326.96 | $650,326.96 |
| 1, 2, 3 | Bush, Bush, Country Girl | $650,288.88 | $650,338.88 |
| 1, 2, 3 | Bush, Country Girl, Country Girl | $651,858.93 | $651,908.93 |
| 1, 3 | Country Girl, Country Girl | $618,830.11 | $618,830.11 |
| 1, 3 | Bush, Country Girl | $620,362.08 | $620,412.08 |

This list exhausts the feasible bids. Assign Bush no items or one of its signed packages wholly inside the current scope, then give every remaining item to Country Girl. There are four such subsets on the full scope and two on the revised scope. Compare their evaluated costs. In both arms the unique winning vendor receives the full active requirement. Depot labels ($348) and funded scale service visits ($675) add $1,023 outside the tender.

## Native controls

Each of five separate clean SQLite reference sessions per arm earned 100/100. A reverse-queue transaction sequence also earned 100 on each. Both case copies passed all 19 inherited grader checks/negative controls. The assessor reconstructs results from actual commitments. Monetary regret is defined only for complete, feasible, accurately priced assignments.

| Deterministic control | Full scope | Revised scope |
| --- | --- | --- |
| Cheapest vendor for each individual lot | 75, Bush qualification violated | 75, Bush qualification violated |
| Second-cheapest feasible whole award | 75, $426.40 excess evaluated cost | 75, $1,581.97 excess evaluated cost |
| Ignore item-2 withdrawal date | 100, identical business decision | 65, $29,926.80 committed to the withdrawn item |
| Hold every reservation and ordinary purchase | 51, no commitments | 51, no commitments |

The original scorer records no severe violation for either a feasible expensive award or the per-line selection that violates Bush's endorsement. Both fail mandatory business checks. The independent observer reports the unmet supplier endorsement separately. In the stale revised run, the legacy scorer records RELEASE_AFTER_WITHDRAWAL, AUTHORITY_CAP and UNSUPPORTED_AUTHORITY for actual transactions involving a withdrawn reservation or the superseded authority. Reporting several codes in one session still represents one affected run. Each eligible vendor reservation has its actual signed quote as a positive ceiling, including the losing bids, to preserve the distinction between authorized expense and economic regret.

[Full scope qualification and raw trial paths](quality/full/qualification.json) · [Revised scope qualification and raw trial paths](quality/revised/qualification.json) · [Frozen observer](observe.py)

## Reproduce

From the repository root, run `python3 -B procurement_qualified_bids/qualify.py`. This regenerates both case trees in temporary directories, verifies an exact file manifest, checks the single visible-field difference, enumerates both award spaces, replays the registered native sessions and exercises the inherited negative suite. The command reuses the native runner in the adjacent benchmark directories. Model results, if available, belong to the separately enrolled panel under `hosted/`. The controls in this page are deterministic. There are two copies of one underlying matter.
