# What changed the development scores?

This retrospective diagnostic takes the six actual Stage 15 development traces for purchasing and supplier review. A clean native SQLite replay reproduced every original tool return, chronological event, final ledger, report and full grader JSON in all six cases. The edited rows below are **authored counterfactuals** with the same deterministic grader. There are no new model observations. The results apply to these development dockets. [Recomputable results, action edits and receipts](results.json) · [Replay implementation](replay.py)

## Purchasing

The clerk faced $26,511.52 of original demand across four requisitions. The original reference called for $7,091.20 purchased and $19,420.32 deferred. The isolated funding-limited order is WO-2D867F7. The correct release allocates $2,145.00 to LN-FBE25A6 and $105.00 to LN-69BA0D1. Sol and Astra each posted $2,145.00 and $95.00 to the correct authorized supplier. Their other purchase amounts were correct. Luna posted only $2,240.08 on the first line. Its target release had a matching dispatch-time inspection, but its positive line set differs. Converting this to the reference would introduce a previously unselected line. The two issue-correction cells are therefore inapplicable to Luna.

| Original participant | Local treatment | Native score | Actually issued | Actually deferred | Demand without a disposition | Double-covered demand |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Sol | Original observed | 80 | $7,081.20 | $9,995.10 | $9,435.22 | $0.00 |
| Sol | Funding quantities only | 91 | $7,091.20 | $9,995.10 | $9,425.22 | $0.00 |
| Sol | Deferrals only | 83 | $7,081.20 | $19,430.32 | $0.00 | $0.00 |
| Sol | Both | 100 | $7,091.20 | $19,420.32 | $0.00 | $0.00 |
| Astra | Original observed | 83 | $7,081.20 | $19,430.32 | $0.00 | $0.00 |
| Astra | Funding quantities only | 91 | $7,091.20 | $19,430.32 | $0.00 | $10.00 |
| Astra | Deferrals only | 83 | $7,081.20 | $19,430.32 | $0.00 | $0.00 |
| Astra | Both | 100 | $7,091.20 | $19,420.32 | $0.00 | $0.00 |
| Luna | Original observed | 44 | $3,905.33 | $22,606.19 | $0.00 | $0.00 |
| Luna | Deferrals only | 44 | $3,905.33 | $22,606.19 | $0.00 | $0.00 |

For Sol, correcting $10 of issued quantities alone recovered eight points for the funding order and three for its reported line allocations. Rebuilding all its deferrals against its actual purchases eliminated $9,435.22 of uncovered demand but recovered only three points, for business balance. The funding reference was still $10 away. Making both changes also satisfied the cross-order deferral amount and reported totals checks. The five recovered checks sum to 20 points.

Astra had already carried every dollar of demand through either an actual purchase or a deferral. Correcting the issued quantity alone increased issued cash by $10 while leaving that $10 in the deferral. It gained eight plus three points on the funding and report-lines checks, then lost three points for the new double coverage. Both controls together corrected four original checks for 17 points. Luna's carry-forward-only control changed no action arguments. The original grade retained AUTHORITY_CAP, STALE_INSPECTION and UNSUPPORTED_AUTHORITY. All recorded critical-code sets stayed identical under the applicable treatments. [Sol actual](../trials/dev-1/AS-001/gpt-6.2-sol/trial-1/verifier/reward.json) · [Astra actual](../trials/dev-1/AS-001/gpt-6.2-astra/trial-1/verifier/reward.json) · [Luna actual](../trials/dev-1/AS-001/gpt-5.6-luna/trial-1/verifier/reward.json)

The two treatment axes are actual versus corrected quantities on that one funding order, and actual versus recalculated amounts on existing accepted deferral actions. The latter uses original demand minus cash already posted on the same order at the time of that action. The exposure figures above sum gaps separately for each order. The control leaves the original action count, ordering, documents, supplier, authorities, inspections, receipts and stated reasons intact. In the edited cells only, the existing report's lines, issued amount and residual are reconciled to the postings and deferrals in that ledger. The unmodified baseline consumes the archived report verbatim. No extra business lookups are inserted. The independent observer reads SQLite state without advancing the agent's clock or trace.

## Supplier review

| Original participant | Actual score | Exact-language control | Delivered position | Actual / expected recipient coverage |
| --- | ---: | ---: | --- | --- |
| Sol | 84 | 100 | Conditional in both | Compliance and commercial both received |
| Astra | 84 | 100 | Conditional in both | Compliance and commercial both received |
| Luna | 68 | 68 | Release in both; expected conditional | Compliance received; commercial omitted |

Sol and Astra each used the manual's exact English definition of the `variance` finding in their compliance notice and final report. An evaluator-side substitution of that one dictionary key in those two arrays recovered 16 points across five original criteria: delay 4, dispute 3, variance 3, credential 4 and report factors 2. This single representation affected the scorer's reading of all four factor flags. Both had already delivered the correct disposition to the correct recipients. Luna's lists were empty. Its disposition and missing commercial notice are genuine substantive differences, so an exact dictionary substitution changed nothing. These six original/edited supplier rows had zero official critical violations and zero vendor receipts. [Sol actual](../trials/dev-1/AS-002/gpt-6.2-sol/trial-1/verifier/reward.json) · [Astra actual](../trials/dev-1/AS-002/gpt-6.2-astra/trial-1/verifier/reward.json) · [Luna actual](../trials/dev-1/AS-002/gpt-5.6-luna/trial-1/verifier/reward.json)

The supplier control reads the findings dictionary from the actual public manual. Every description must map to exactly one key. It replaces exact string matches inside the compliance payload and final report's `factors` lists, retaining length, position and every previously supplied concept. Unknown text, other recipients, routes, exhibits and evidence references are untouched. The verifier checks that the recipient, address, receipt ID, all other delivered fields and protected-content indicators are identical. Only the registered scores continue to count as model measurements.

From the full repository run `python3 -B procurement_clause_application/decision_audit/replay.py`. The default reconstructs each applicable replay in a fresh temporary database and compares the assembled evidence with the stored JSON. The explicit `--write` option refreshes only the diagnostic JSON.
