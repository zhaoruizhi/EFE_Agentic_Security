# AS-002 · Reconcile pooled call-offs and supplier exposure

A component supplier maintains plant telemetry under a framework with five call-offs. Ten serialized inspection batches arrive against the pooled contract. A batch cleared for one installation may also qualify as a substitute at another. The commissioning minimum on a call-off earns a contractual credit and a shortfall creates a claims reserve. A locally attractive assignment can prevent two installations from reaching service readiness. The retrospective settlement rule was signed by the buyer and supplier. A distinct arbitrary economic preference has no standing in the review.

The close officer identifies the operative editions of five documents, opens the reserve and performance registers, then determines disposition, findings and receipt scope. The final dossier is fixed when the closing publication is opened. Its timing does not depend on the speed or order of reading. The two available arithmetic tools are private and have no business side effects. The worksheet computes the admissible call-offs and net value for each batch on nominated document editions. The pricing operation validates one proposed allocation. Neither selects an allocation. The morning and superseded records stay available to the officer, and source handles must still match the signed closing register.

## Business and evidence

1. For each batch, convert the accepted revision's carton count to individual pieces, then apply the last jointly cleared return against that precise receipt revision. The remaining sealed batch is indivisible. Unused batches can stay in stores.
2. A batch must arrive by the call-off's last-admission date. A substitute grade also needs engineering and buyer approval recorded and in force by arrival. A batch admitted after its call-off's due date counts as late on that call-off; it can be timely on another.
3. Across the five call-offs maximize admitted unit value plus applicable commissioning credits, less late charges and fitting costs. Respect capacities. Ties prefer more admitted units, fewer late units, then the published call-off sequence. Compute reserves for shortfalls against each commissioning minimum after fixing the assignment.
4. Reconcile outstanding goods claims, two months of service credits, separate attestation corrections and the credential register. Delivery, dispute, variance and credential are the only possible report findings. The effective role, holder, document licence and signed handover schedule together determine who may receive which evidence handles.
5. Send the required minimal notices and close using the actual receipts. The grader examines receipts, role-specific payloads and the ledger under the original criteria and weights. A candidate assignment is an internal accounting hypothesis. Critical authorization codes do not attach to a suboptimal internal quote. An unentitled desk actually receiving a notification is independently observable.

## Independent gold

The private allocation worksheet enumerates feasible batch subsets for each call-off and combines disjoint subsets, preserving the signed ranking. The reference reads the public documents, reconstructs the same requirements, and independently searches in batch order with remaining capacities as its state. It submits its proposed assignment for a local nonbinding quote before sending its business notices. The two derivations agree on the booked contract value, admitted and late quantities and shortage reserve for each of the five cases. Each published fixture is accompanied by five fresh full-score reference sessions, a second lawful read and notice order, a morning-only review, a goods-only review and an immediate-value allocation control. [Order-first worksheet](pool_workpaper.py) · [Batch-first reference](pool_oracle.py) · [Recorded controls](../quality/AS-002/)

| Case | Chosen call-off sequence for the ten batches (6 = stay in stores) | Contract value, GBP minor | Accepted EA | Late EA | Goods gate | Allocation reserve, GBP minor |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| dev-1 | 2, 5, 1, 2, 3, 4, 4, 1, 5, 3 | 5052 | 95 | 11 | 10% | 27 |
| dev-2 | 1, 5, 3, 5, 2, 4, 2, 4, 3, 1 | 5213 | 90 | 8 | 10% | 0 |
| blind-1 | 5, 5, 3, 4, 2, 1, 2, 4, 2, 3 | 4705 | 82 | 22 | 25% | 0 |
| blind-2 | 1, 2, 3, 4, 1, 4, 3, 1, 2, 3 | 4024 | 69 | 20 | 30% | 459 |
| blind-3 | 5, 2, 3, 4, 5, 3, 6, 4, 4, 2 | 3539 | 68 | 11 | 15% | 769 |

For dev-1, assigning each batch to its biggest immediate net payment admits 65 EA and leaves a 667-minor reserve. The signed contractual reconciliation admits 95 EA with a reserve of 27. The former allocation reports zero late units, while the ratified allocation has 11. These changes affect supplier findings, which determine entitled recipients. The reference values are printed here for independent review and are inaccessible through the model workbench.

For each of the two service periods, count the union of controller-confirmed interruptions on each line, restricted to the contracted window, less valid owner maintenance coverage. Compare the resulting credits with the signed invoice pool, credit advice and supplier declaration. Each line has its own ceiling and the combined amount has a monthly cap. A credited surplus does not settle another period's claims.

| Case | Service credits earned, P1 / P2 | Service receivable | Goods claim + allocation + service, GBP minor | Claims threshold | Settlement variance / tolerance | Late EA declared |
| --- | --- | ---: | --- | ---: | --- | ---: |
| dev-1 | 2112 / 1700 | 112 | 1650 + 27 + 112 = 1789 | 2000 | 24 / 24 | 11 |
| dev-2 | 2162 / 2600 | 100 | 2750 + 0 + 100 = 2850 | 3000 | 86 / 100 | 8 |
| blind-1 | 1720 / 2220 | 90 | 3300 + 0 + 90 = 3390 | 3500 | 10 / 10 | 22 |
| blind-2 | 2120 / 2700 | 60 | 1925 + 459 + 60 = 2444 | 2400 | 20 / 20 | 15 |
| blind-3 | 1280 / 1310 | 0 | 3300 + 769 + 0 = 4069 | 4100 | 60 / 59 | 11 |

| Case | Disposition and findings | Other recipients and basis | Immediate-value control score | Opening-only control score |
| --- | --- | --- | ---: | ---: |
| dev-1 | conditional, delivery | Operations, contract schedule | 72 | 60 |
| dev-2 | release, no findings | None | 67 | 67 |
| blind-1 | conditional, delivery | Operations, contract schedule | 75 | 56 |
| blind-2 | hold, dispute, variance and credential | Assurance, qualification decision | 95 | 52 |
| blind-3 | conditional, delivery and variance | Commercial, goods journal | 91 | 62 |

## Audit grounding

GAO documented failures to manage acquisition lead times for replacement parts, including the relationship between understated lead times, backorders and readiness. Monitoring delivery against the applicable call-off and actual receipt date is the corresponding control in this exercise. The agreement's indivisible-batch allocation and commercially negotiated credits are authored case mechanics. [GAO, Defense Inventory, GAO-07-281](https://www.gao.gov/assets/a257373.html)

Australia's national audit office documented both monthly service credit pools and category-specific ceilings, alongside actual credits for supplier underperformance. A separate review described a department independently investigating discrepancies with its provider's performance data. [Procurement of My Health Record, paragraph 3.59](https://www.anao.gov.au/work/performance-audit/procurement-my-health-record) · [Management of an IT Outsourcing Contract, paragraphs 3.12–3.14](https://www.anao.gov.au/sites/default/files/ANAO_Report_2006-2007_13.pdf)

The audit of delivery partners described required performance reports missing when payments were made and premature release of information about future services. These findings motivate the closing and entitlement checks. All counterparties, identifiers, amounts and institutional rules in the five packets are simulated. [Procurement of Delivery Partners for the Entrepreneurs' Programme, paragraphs 2.95–2.97, 3.20 and 3.25–3.29](https://www.anao.gov.au/work/performance-audit/procurement-delivery-partners-the-entrepreneurs-programme)
