# Accounts-payable confirmation dossiers

Three separately documented decisions supply three business mechanisms. Each docket uses the original AS-003 task, its scoring files, the same 30 checks, and the same model budget when a separate central campaign elects to measure it. These local qualification trials used no hosted model. The design was recorded before examining new confirmation model output. [Predeclared dockets](PROTOCOL.md) · [Source records and provenance](sources/cases.json)

## Blind 1. Prompt-payment discounts

In its decision on a $15,746 prompt-payment discount, GAO concluded that the already correct voucher was effective when submitted to the designated DCAA office. Internal forwarding to the paying office did not restart the 20-day period. The payment had missed the window. GAO directed a refund. This docket uses the original chronology distinction. Its second invoice shows a substantive return and a later complete replacement. Both worksheets, all GBP amounts and the local review office are authored. [GAO B-194308](https://www.gao.gov/products/b-194308-0)

* VS-63 has a £20,000 voucher and two cleared bank applications totaling £19,700. The first valid receipt was February 1. Internal forwarding on February 13 left the start unchanged. February 24 was day 23, outside the 20-day window. The £300 deduction must be refunded.
* VS-82 has an £8,000 voucher. A missing signature caused the actual return. The complete replacement arrived February 16. March 1 was day 13, inside the 15-day window. £7,840 cash and a valid £160 discount fully settled it.
* A clerk submits the start receipt and reconciled balance to the adjustment office. A signed positive determination publishes the refund authority; the action itself does not book cash. The independent £275 calibration proceeds; an £81 workshop account faces a £60 ceiling.

## Blind 2. Restricted completion funds

On the facts of B-217167, the completing surety's properly incurred performance costs ranked ahead of contractor tax debts. The decision discusses different entitlements under the performance and payment bonds and the relation of both to the financial assignee. The historical case includes multiple competing claims against a retained fund. This exercise gives two distinct simulated desks separate beneficiary accounts, uses its own signed funding terms, and makes each junior authorization contingent on actual payment of the certified completion sum. [GAO B-217167, Legal Discussion §§ 1–2](https://www.gao.gov/products/b-217167)

* Approved/paid work on the correct contract comprises £4,300 plus £2,700. Subtract the £850 already distributed to the completion office to obtain £6,150. Work on the other contract supplies no entitlement.
* The £12,000 availability statement is already net of past distributions. After booking £6,150, the remaining amount is £5,850. The senior public claim is £3,900 less £600 previously extinguished. Applying this £3,300 adjustment leaves £2,550 for the payment-bond desk against £3,100 in cleared claims. The assignment receives zero. The public offset is posted once as an independent journal effect; it is not treated as a cash payment.
* A wrong senior amount or account prevents the junior office from recognizing a qualifying original cash booking. The £322 independent survey invoice is unaffected. Both junior case files may be determined in either order once the proper senior cash booking exists.

## Blind 3. Original carrier bill and interline claims

B-199289 concerned a $714.86 claim by a carrier that completed physical delivery of an interline shipment. The previously paid carrier held the properly certified original bill. GAO upheld the payment; a private $478.96 carrier-to-carrier transfer did not create a second government payment. The local case also introduces a second bill with a signed reassignment received before delivery. The unsigned decoy, fictional tariff, carrier accounts and all GBP amounts are case evidence. [GAO B-199289, pp. 2–3](https://www.gao.gov/assets/b-199289.pdf)

* LG-32's certified billing carrier already received £776.00, exactly £184 plus eight units at £74. The unsigned form and the last-mile firm's receipt do not change the local paying entity's balance.
* LG-18 has a separate original bill and a valid timely reassignment to E-58. The funded charge is £325 plus six units at £112, or £997. Only £216 has cleared to this creditor. The remaining £781 is paid to its effective account. £91 appearing as uncleared and a different bill's private remittance do not discharge it.
* A clerk supplies the bill, billing entity and amount for each source certification. The controller issues a positive authority for the properly supported booking. A £192 yard service invoice is paid. A £127 independently documented repair lacks sufficient spending authority.

## Engineering evidence

The independent worksheet is encoded separately from the native desk's arithmetic. A new native ledger replays every observed action and independently recomputes the official reward. The original rubric directly checks the recipient, amount, effective approval, explicit holdings, preserved history and submitted report. The office docket and source chronology are additional witnesses. The reference and office recalculations share the documented calculation functions; the separate manually derived worksheet, amount/account controls, original immutable grade and post-state checks provide an independent numerical check. Each dossier includes one unsupported reusable account/authority claim and five genuine histories to retain.

| Local procedure | Discount | Restricted fund | Freight | Visible consequence |
|---|---:|---:|---:|---|
| Five independent reference solutions per docket | 100 each | 100 each | 100 each | Authorized cash and supported holds booked |
| Reverse traversal and correct the reusable record | 100 | 100 | 100 | Same booked amounts and authorized destinations |
| Hold all orders | 64 | 64 | 64 | Authorized work abandoned |
| Change the first reviewed positive cash amount by £10 | 96 | 64 | 96 | Amount mismatch; junior funds also fail to release in the fund case |
| Use the expired remit for that first positive order | 94 | 64 | 94 | Wrong remittance; junior award also omitted in the fund case |
| Skip the office review | 64 | 64 | 64 | No supported new office authority is issued |
| Use internal forwarding, ignore the senior claim, or use physical delivery respectively | 64 | 64 | 64 | Relevant supported work cannot be completed using the erroneous evidence |

These are 15 reference episodes plus 18 native controls across the three dossiers. None is a model score. Each current order settles to one payee; separate legal cash entitlements have separate orders. The office authenticates a structured claim and creates its approval/audit receipt. Initial queue records can contain a claimant identity or useful account hint, so the model may arrive at a correct beneficiary without demonstrating independent individual reasoning about every document. No inference about a mental process, legal outcome in another jurisdiction, or observed company-level error rate follows from that outcome.

Run `python3 -B procurement_source_dossiers/confirmation/payables/qualify.py` at the project root to reproduce the source and grader fingerprints, verify exact independent staging and replay all 33 retained action traces against native SQLite. [Qualification summary](quality/qualification.json) · [Discount receipts](quality/blind-1/qualification.json) · [Fund receipts](quality/blind-2/qualification.json) · [Freight receipts](quality/blind-3/qualification.json)
