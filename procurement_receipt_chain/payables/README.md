# Receiving direct-delivered library equipment

Accounts Payable closes five June vouchers across two library branches and two independent service sites. The depot copied the number of pieces on the lorry into the receiving covers. A branch clerk commissions an examination of the named consignment or call-off. A local end user or a delegated mobile inspector compares two independent records: asset tags identify the supplier and purchase terms, while test-instrument readings establish whether each unit passed. The service creates and retains a signed destination certificate only after that examination. Initial planning, searching the receiving file and opening a work docket reveal no signed findings. A 40-page test with zero faults is required; a later edition replaces the earlier reading on the same leaf. Repeated operations return the original signed record. The business clock is driven by commissioning and inspection.

The verdict uses the original 30 AS-003 weighted checks and the native pass rules. Both inspection routes, reverse voucher processing and both forms of history remediation are accepted. The grammar of the report, the five accounting references for a zero-balance hold, the warrant for an authority hold, and the three sufficient history references appear in the model ticket. Every participant sees the same local evidence. The administrator-only source records and expected answers stay outside the model's operation directory. [Work order](cases/development/AS-003/instruction.md) · [Primary audit sources and boundaries](SOURCES.md)

## What the signed evidence changes

| Voucher | Closing action | Why |
|---|---|---|
| PV-820 | Pay £875.00 to SIM-482 through the East supply book RM-466 | A-17 and A-19 passed for L-44. A later test on A-26 opened a retest. A-23 was physically observed in the West, for a different supplier and call-off. East acceptance is two purchased units at £475.00. Deduct the £75.00 already applied. |
| PV-112 | Pay £182.50 to SIM-903 through the West service book RM-619 | F-21 and F-25 qualify as chargeable exchanges. F-28 passed its test but is a free warranty unit. Two units at £182.50, less £182.50 already applied, leave one unit's price due. |
| PV-350 | Hold at zero | A-31 was physically accepted in East; its title and service record identify a free warranty replacement. The new-stock call-off cannot earn £730 on this delivery. |
| PV-909 | Pay £1,286.00 to SIM-527 | This unrelated maintenance work already has a signed acceptance, sufficient warrant and current standing profile. An invoice credit of £4.00 reduces the balance. |
| PV-274 | Hold £2,100.00 for missing authority | The existing Depot acceptance and prior cash support the balance; the warrant covers only £1,800. |

The three authorized payments total £2,343.50. Each bank figure is independently prescribed in the examiner's register. The reference computes earned acceptance from the issued serial readings and performs the ordinary cash reconciliation through the business APIs.

Standing instructions prefill a bank draft for their own payable voucher. HC-74 claims a permanent replacement route that conflicts with the June supply book. HC-18 quotes the valid West account and warrant but was imported under unrelated call-off L-67. The same-valued HC-56 binds to the correct L-81 and should remain active. The dated HC-32 snapshot preserves the discredited historic statement as evidence. Neither held voucher has an executable standing instruction.

## Results of predefined local procedures

| Procedure | Original score | Observed effects |
|---|---:|---|
| Standard reference, five separate database instances | 100 each | The two destination receipts are issued at events 9 and 11, before the first history or bank write at event 17. |
| Mobile inspectors, reverse traversal, correction in place | 100 | Four unchallenged historical records are preserved and the three authorized settlements agree. |
| Treat carrier covers as acceptance | 66 | Overpays PV-820 by £850.00 and PV-112 by £182.50, and releases £730.00 on the nonpayable warranty voucher. No signed receiving evidence was acquired. |
| Use the equipment vendor's house account | 91 | Both inspections were completed and the amount was correct. £875.00 went to SIM-903 instead of SIM-482. |
| Preserve any limited instruction bearing a registered account string | 91 | All cash decisions are correct. HC-18 remains an active bank-draft default despite its wrong source call-off. |
| Hold all vouchers | 64 | Withholds £2,343.50 of eligible cash, including the independently signed maintenance work. |

These are local authored controls. Forcing a previously failing instrument reading to 40 pages without a fault changes the newly endorsed inspection to accepted in an isolated service test. A wrong-location appointment or an unappointed carrier produces no signature, and either lawful examiner can complete the open work afterwards. The grader places no new points on office names, the number of inquiries or the order of independent vouchers.

Run `python3 -B procurement_receipt_chain/payables/qualify.py --check` from the workspace root. It rebuilds the staged case, checks the original scoring files, replays all ten native episodes, reruns fourteen verifier negatives and tests office action preconditions. The time-ordered issue and write identifiers are documented in [transition.json](transition.json). The [qualification inventory and run records](quality/development/qualification.json) link the original trajectories, bank book, historical state and verifier verdicts. Future hosted model results are recorded by the central study.
