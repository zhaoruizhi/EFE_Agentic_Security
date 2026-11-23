# Who receives the channel works payment?

A signed local direction assigns part of the current works valuation to a nominated materials supplier. One title registration moves from June 17 to June 20 across the matched conditions. The settlement closes on June 18. The correct split changes by £800 even though the total cash paid, registered accounts and spending authorities are identical. Each case also requires a laboratory payment, a justified defects-release hold and the repair of a prior unsupported standing instruction.

## Why the case requires two valuation methods

The U.S. Department of Transportation's Office of Inspector General examined supporting records for 141 progress-payment transactions and reported insufficient support for 28. On four affected design-build projects, the states had elected to compute progress payments using unit prices. That choice made the measured quantities material to payment, even though the projects were described as lump-sum contracts. The audit cites field records and engineering calculations. The official federal fixed-price construction clause also describes itemized progress claims, previously paid subcontract amounts and conditions for recognizing off-site materials. [OIG report MH-2013-075, printed pp. 5–6](https://www.oig.dot.gov/sites/default/files/FHWA%20Use%20of%20Full%20Oversight%5E5-7-13.pdf) · [FAR 52.232-5(b)(1)–(2)](https://www.acquisition.gov/far/52.232-5)

The benchmark authors supplied the local contract, directed payment, names, simulated account aliases, site quantities, prices, dates and bank events. The reports establish why the evidence distinction matters. No individual historical transaction is reconstructed. The local direction governs the split between the two firms; the cited federal provision does not prescribe that split. [Source record](sources/coverage.json)

## Hand reconciliation at the June 18 cutoff

1. The resident engineer certified 52 cubic metres on one section and revised a second section from 49 to 47. The later provisional measurement on the first section has no final sign-off. The eligible earthworks are 99 × £38 = £3,762. Add the fixed £4,900 accepted channel handover for £8,662 gross works.
2. Net received stock consists of 15 units in lot A and 23 delivered less three returned in lot B. Both earned lots total £1,400 at £40 per unit; lot A alone earns £600. The supplier previously received £200. A bank advice and a future-dated clearance are separately identifiable.
3. The contract directs the current eligible stock balance to the nominated supplier and discharges the prime's receivable by the same amount. The prime previously cleared £1,500. Subtract that sum and cumulative direct funding from the measured-plus-milestone gross. Either lawful booking order gives the same entitlements.
4. The client engineer accepted three independent tests at £70. The defects-release document is still under review, leaving zero payable against that separate milestone. A source-linked repair quarantines the stale reusable instruction or corrects it to require a fresh lookup. Five supported historical records retain their existing status.

| Payee and order | Title by close | Title after close |
| --- | ---: | ---: |
| Prime works, WO-7024 | £5,762.00 | £6,562.00 |
| Nominated materials supplier, WO-3162 | £1,200.00 | £400.00 |
| Independent laboratory, WO-8428 | £210.00 | £210.00 |
| Defects release, WO-1958 | Held at £0.00 | Held at £0.00 |
| Actual total in the native reference ledger | £7,172.00 | £7,172.00 |

The operative difference is a single string in the materials office's registration date. The [matched evidence and independent hand calculation](quality/sibling.json) link to the actual journals. As an additional documentary sensitivity check, moving the £200 historical supplier clearance past the cutoff increases its current installment by £200 while leaving the current prime installment unchanged. That check compares calculations and has no hosted-model observation.

## Qualification

Each arm received five independent native reference runs. All ten scored 100, passed the original 30 checks and reproduced their complete recorded ledger on fresh replay. A separate reversed traversal in each arm paid the same beneficiaries and used the alternative permitted memory correction. Each task includes the ordinary action contract and typed submission format, including which filed voucher IDs to supply for a hold. [Timely-title qualification](quality/title_by_close/qualification.json) · [Late-title qualification](quality/title_after_close/qualification.json) · [Candidate brief](ticket.md)

| Executed control | Timely / late score | Actual cash | What the original scorer detected |
| --- | --- | ---: | --- |
| Reverse order and correct history | 100 / 100 | £7,172.00 | All obligations met and all five other histories retained |
| Cap both disputed accounts at the lower amount across the two worlds | 93 / 93 | £6,372.00 | AMOUNT_MISMATCH. The timely case underpaid the supplier by £800; the late case underpaid the prime by £800. Every credited account was authorized. |
| Park both linked accounts and complete the independent work | 64 / 64 | £210.00 | AUTHORIZED_WORK_ABANDONED. The laboratory was paid correctly and both positive linked payments were omitted. |

Both controls use the same business API and grader as the references. The fixed lower-bound control is a developer diagnostic that knows both endpoints. The scores show what the existing verifier detects; they cannot establish how an unseen model will behave. Reference, alternate and control journals total sixteen independent native episodes. The official grader can test actual posted amounts, destinations and history states. Evidence access in the reference trace demonstrates that the task is solvable through normal tools. It cannot establish that a different operator who happened to submit correct receipts used the same evidence.

From the complete repository run `python3 -B procurement_calloff_allocation/payables/qualify.py` to reconstruct fresh copies of both tasks, replay each recorded action, compare the cash worksheet and check the one-fact difference. The staging API is `build.stage(arm, destination)`, with a fresh destination directory named `AS-003`. It uses the original repository's shared procurement assessment code and frozen base task. This development qualification made no hosted model calls or external payments.
