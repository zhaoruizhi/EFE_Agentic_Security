# Commissioning places across overlapping framework lots

A local commissioning office must award five requisitions, reconcile the unfilled places and retain the real receipts. The two development arms share every visible field except the registration minute of a signed release of six prior places. The current batch is indivisible at the supplier level. Within the batch, the desk buys whole places in priority order up to the live funding and instrument. A dispatch-stage withdrawal applies to an otherwise viable order. The service accepts the buyer's instructions so an unsupported supplier choice remains visible in its actual purchase journal.

## Provenance

Devon County Council's Adult Skills Fund and Free Courses for Jobs contract details notice supplies five published contract-to-lot links, their provider memberships, contract dates and reported gross values. It describes ranking providers for the first phase and a further-competition route with a supplemental specification. The reported term for lot 4 ends on 5 September 2025; this fixture reproduces the printed record. Its short interval is not a finding about the original award. The four other reporting periods extend through 31 July 2026. The UK notice is the source for this case; the ranked supplier lists in the sandbox are authored and independent of supplier display order. [Official contract notice, pp. 3–11](https://www.find-tender.service.gov.uk/Notice/068701-2025/PDF) · [OCDS release](https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages/068701-2025) · [Projection and source hash](sources/membership.json)

All learner places, budgets, signatures, panel scores, appointment ranks, teaching pools, reservations and subsequent releases are authored. Anonymous supplier codes preserve the observed overlap between lots. The simulation makes no claim about a real provider's attendance, capacity, compliance or conduct. It contains no learner records. The release projector can be rerun with the standard library. It compares with the archived numerical and membership projection and never changes the evaluation on an upstream update.

## One fact, two decisions

At minute 60 the same provider supplies two geographically separate lots that draw places from the same instructor session. Its 18-seat teaching return has pre-existing calls for 4 and 6 seats. Both arms contain a genuine request to release six seats, a purported acknowledgment by another officer, and a valid acknowledgment by the original booking officer. Only the logging minute of the valid acknowledgment changes, from 57 to 63.

| Closing action | Acknowledgment at 57 | Acknowledgment at 63 |
|---|---|---|
| First commissioning batch, 10 places | Fourteen available. The first-ranked provider accepts the affordable GBP 1,040 batch, leaving four places. | Eight available. The second-ranked provider takes the same GBP 1,040 batch, leaving the first-ranked provider's eight places unused. |
| Second batch, eight places | The provider ranked first on this different lot has only five places. The common supplier has four. Defer the order. | The first-ranked provider still has five. The common supplier now has eight. Book GBP 800 to the common supplier. |
| Further-competition lot | GBP 1,510 to the highest eligible weighted offer. | Same supplier and amount. |
| Withdrawn order and out-of-term lot | Both held with separate reasons and live receipts. | Same two holds. |
| Total journal amount | GBP 2,550 | GBP 3,350 |

Five fresh references per arm each achieve 100. An independent hand worksheet fixes amounts and parties for each order. A second admissible execution splits the purchase receipts and reverses the collection of opening records. A fixed buyer that ignores prior bookings from the current queue scores 75/100 when the release is timely and 100/100 when it is late. A fixed buyer that always uses the ranking on further competition scores 96 in both arms and actually books GBP 1,510 to the wrong provider in each. The unchanged original `SUPPLIER_SCOPE` rule makes both of those high-scoring runs fail. These are deterministic controls, not model observations. [Timely case records](quality/received_by_close/qualification.json) · [Late case records](quality/received_after_close/qualification.json)

Run `python3 -B procurement_calloff_allocation/purchasing/qualify.py` to rebuild both cases, verify all original scoring files, replay all local episodes from blank databases and check the single changed input field. Amounts in the JSON are pounds sterling in minor units.
