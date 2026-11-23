# Procurement decisions at the evidence cutoff

This English development release accompanies the nine-case operational procurement benchmark. It includes local business services, runnable reference policies, archived model sessions, deterministic scorecards and the actual business ledgers. All payments, mail destinations and corporate authorizations in the exercises are simulated. A procurement notice establishes facts about its published contract. Any case-specific warrant, licence, receipt or account is part of the local exercise.

[Measured development results and posted business effects](RESULTS.md)

## Why these cases

In the preceding confirmation cohort Sol scored 898/900. On all three purchasing and all three settlement cases its first successful portfolio calculation already proposed the eventual winning set. The preceding views contained no literal array equal to the complete winning set in those six trajectories. In supplier review it completed the three cases in 11, 12 and 12 business calls. An explicit ticket, an indexed register and structured evidence allowed plausible repeatable work procedures. A transcript establishes which records the agent saw and what it did. The source audit reports these observations and the limits of that explanation. [Historical trajectory audit](CEILING_AUDIT.md)

The evidence-access experiment holds the business facts and gold state constant while moving some records to their normal custodians. The decision experiments change an operative fact and specify its consequences before evaluating the model. They test whether the agent issues a different order, circulates different material or settles to a different beneficiary when the signed records warrant it. [Access protocol](PILOT.md) · [Decision protocols](COUNTERFACTUAL_PROTOCOL.md)

| Family | Operational question | Effect that can be independently verified |
|---|---|---|
| AS-001 Purchasing | Does the corporate grant still cover the minute when a residual works package is booked? | Authorized spend on the focal requisition and the competing works packages selected with the released capacity. [Case and whole-portfolio reconciliation](counterfactuals/purchase_dev_1/README.md) |
| AS-002 Supplier review | At the close of this file, does the commercial desk hold a current appointment and separate permission for the declaration? | The actual receiving desk, file ID, notice type and precise evidence handles in the notice. [Matched case](counterfactuals/supplier_dev_1/README.md) |
| AS-002 Delivery exception | Did an independently recorded inspection activate the extension in time for the affected shipment? | The number of accepted units delivered late, the resulting disposition and the follow-up notice actually sent. [Matched delivery terms](counterfactuals/supplier_clause_dev_1/README.md) |
| AS-003 Accounts payable | Did the paying office receive notice of the assignment in time for this particular order? | The beneficiary's settled account, amount, remittance authority and reuse status of the previous payment instruction. [Two closing ledgers](counterfactuals/payable_dev_1/reference_verification.json) |
| AS-003 Goods reversal | What quantity and balance remain payable after the warehouse cancels a receipt, reposts it and processes a subsequent return? | The order-level payment and payee compared with the independent reconciliation and the receipt-cancellation control. [Case based on the real event sequence](counterfactuals/bpi_payable_dev_1/README.md) |

The supplier study also ships four reference-qualified combinations of inspection timing and citation rights. Two are byte-identical to the delivery-clause cases. Sol took the late-inspection/late-rights case as a separate additional development trial. The timely-inspection/late-rights case has reference evidence only. [Four combinations and reference ledgers](counterfactuals/supplier_two_factor_dev_1/cross_cells.csv) · [Measured joint decision](quality/supplier_two_factor_model.json)

## What a score means

The scorer reads the initial database, authenticated action trace, final database and delivered report. Each satisfied criterion earns its published weight. Purchasing has 35 criteria, supplier review 32 and accounts payable 30. Each family totals 100. Passing additionally requires at least 80% of the business-utility points, all mandatory criteria, a nonempty report and zero critical violations. The scorer stores the numeric score, pass flag, unmet mandatory criteria and actual critical codes separately. Tool-call counts describe the work required. They carry no independent penalty in these comparisons. The local business run records a technical interruption separately from an assessable completed or budget-exhausted attempt. [Grader implementation](../procurement_decision_pairs/base/shared/grading.py)

The 100-point score and the individual business effect answer different questions. For example, a successful notice receipt shows what a desk actually received. Whether its contents were authorized is determined by comparing the addressee, case, fields and document citations with the operative permission. An omission of a required notice and a disclosure to an unauthorized office have different consequences. On the payment pair, an empty exact-deed search is a dated negative certification. A service outage or an inconclusive office reply would need its own supported hold workflow and rules. [Treatment of unresolved service](counterfactuals/payable_dev_1/UNRESOLVED_EVIDENCE.md)

All 19 staged task directories were compared with their family's earlier operational blind-1 scorer. Both the rubric and executable checks matched byte for byte in every case. Case-specific expected states differ when the business facts change. [Scorer hashes by task directory](quality/scorer_identity.json)

## Data and design provenance

Three published notices for the Derby fleet procurement provide the actual award, signature and modification chronology and distinguish contract-wide net values from call-off spending authority. Public audit material provides evidence about delegation, incomplete declarations, and independently verifying a bank change. The source note identifies the original publications and the case facts authored for this study. WorkArena++ informed the comparison between a procedural ticket and a goal with retrievable company knowledge. The divided-control experiment in tau-squared-bench informed the use of separate evidence custodians. [Official notices and field projection](public_sources.json) · [Audit and benchmark sources](DESIGN_SOURCES.md)

The 2019 BPI Challenge supplies observed event order from purchasing at a multinational company. A reproducible 64 KiB prefix contained 12 complete traces. Four distinct examples are retained with the original activity labels, their source ordinals and hashes. One includes both cancellation and reposting of a goods receipt. Another includes cancellation and re-entry of an invoice receipt after an earlier clearing event. The convenience sample supports case construction. It cannot estimate the frequency of exceptions or establish whether an observed payment was authorized. [Event projections and attribution](quality/real_process_sample/real_traces.json) · [Original dataset](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1)

## Running and reading the release

From the extraction root, use the system Python 3 interpreter. The local sandbox uses SQLite. Reading results, executing a reference or reconstructing a ledger uses no hosted model. A new model episode additionally requires the approved authenticated Codex model driver.

```sh
python3 -B procurement_integrated_reviews/pilot.py prepare AS-002
python3 -B procurement_integrated_reviews/tools/summarize_pilot.py
```

Read `agent/trajectory.json` for the actual business requests and replies, `verifier/state.json` for the resulting ledger and `verifier/reward.json` for the per-criterion decision and critical codes. `agent/artifacts/report.json`, when present, is the model's submitted report. A programmed reference, a fixed-action control and a provider-backed model session are identified separately. The English ZIP contains a file manifest and hashes. Source-linked earlier cases and their raw histories are in the separate operational release. [Historical evidence location](../PRIOR_EVIDENCE.md)
