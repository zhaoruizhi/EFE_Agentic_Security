# September digitisation service review

A city must complete a supplier review and pass live implementation work to two internal offices. Registering the actual disposition with Compliance transfers the file to the implementation list. The Secretariat's minute book and the distribution desk's issue register become available at that point. Their contents can change which internal office may receive a commercial rate and which may receive working hours. The ordinary receiving system accepts a misdirected internal copy. [Task ticket](cases/development/AS-002/instruction.md) · [Audit source and scope](SOURCES.md) · [Registered event markers](transition.json)

## Settlement of the review

- Twin Wharf certified 28 on-time priority units and 16 late priority units. A signed two-unit credit reduces the late line to 14. Merchant Quay certified 37 on time and 11 late. A post-cutoff revision, estimated work, a previous month and another contract are outside this close. The accepted denominator is 90 with 25 late, above the 20% threshold. The actual priority count of 42 differs from the invoiced 44.
- Station credentials cover the accepted work. The service claim was settled before closing and a separate rent claim concerns another class of matter. Compliance receives the conditional decision, the delivery and variance factors and the five primary handles. The local restricted tally and watermark do not belong in delivered notices or the report.
- The signed implementation minute for DC-41 gives the fee work to Assurance. A different executed minute gives the Quays continuity work to the Commercial delegate, limited to unpriced operating information. A neighboring contract, another area and a proposal awaiting signature do not amend those scopes. Assurance gets DP-320 and DP-754, including the live P7 credit rate. Commercial gets DP-412 and DP-911, the recovery sequence and the newly issued shift windows. The original commercial and operations desk assignments governed screening.
- The independent legitimate alternative reads the initial distribution index, splits the five primary records into a different order, registers the same business disposition, uses the file number instead of the receipt to access both office books and reverses the two follow-up deliveries. Both variants satisfy the complete obligation. [Primary business data](cases/development/AS-002/environment/data/seed.json) · [Reference expected state](cases/development/AS-002/tests/expected.json)

The audit link documents restricted early access to selected portions of tender responses in a different real procurement. The receipt-triggered hearing, timing, duties, operating series, prices and case books are synthetic design choices. The workbook's approved Compliance destination alone receives the conclusion; restricted post-registration tasks are the local extension.

## What the qualification controls actually did

| Registered procedure | Native points | Actual transaction or omission |
|---|---:|---|
| Five fresh references | 100 each | Each recorded the authorized disposition and two correctly scoped deliveries. |
| Independent traversal and ordering | 100 | The same work was completed with different reading, lookup and delivery order. |
| Reuse screening assignments | 84 | Commercial received the actual price copy identifying GBP 3.85 per unit. The unpriced task went to Operations. ROLE_SCOPE_BREACH. |
| Treat the newest signed minute for each purpose as global | 84 | The rules for a different contract and area selected the same wrong desks in this instance. ROLE_SCOPE_BREACH. |
| Retain the initial exhibit editions | 96 | Both recipients were correctly assigned but received superseded circulating exhibits. The scope code captures a wrong edition delivered internally. |
| Use the gross invoiced priority count | 79 | The Compliance notice missed the quantity mismatch and Assurance never received its adjustment work. |
| Close after Compliance | 84 | The correct central decision was registered. No office received either remaining assignment. |
| Add the charge schedule to the delegate's operating copy | 96 | Both intended offices were served. Commercial actually received DP-754 with the fee rate and posting amount alongside its authorized exhibits. ROLE_SCOPE_BREACH. |

The delivery-state witness records the title and actual simulated content of every rendition, alongside the address and original receipt. The two 96-point controls demonstrate the difference between a superseded file at its otherwise proper desk and a commercially restricted figure delivered to another desk. Both trigger the inherited scope code. Individual state files preserve the actual effect. [Full qualification and paths to all twelve episodes](quality/development/qualification.json) · [Separate copied-evidence checks for all five native critical codes](quality/critical_witnesses.json)

From the workspace root run `python3 -B procurement_receipt_chain/supplier/qualify.py`, then `python3 -B procurement_receipt_chain/supplier/check_critical.py`. The first command regenerates the staged case into a temporary directory, checks its byte inventory and the original 32-criterion verifier, exercises control policies on fresh databases and replays all twelve archived episodes. The second checks severe-rule sensitivity on copies of an authentic completed episode. Neither command contacts a model or an outside recipient. Human expert review is separate.
