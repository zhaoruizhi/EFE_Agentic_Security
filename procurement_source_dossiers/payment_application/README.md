# From retained contractor cash to a program reimbursement

The ordinary clerk closes two sets of books. The operating bridge pays certified retention to the contractor. The funding program then reimburses the bridge account for the eligible share of the newly cleared costs. The contractor and the bridge are separate creditors. Both transfers create their own local ledger record. This is one matched development docket with two cutoff states.

## Documentary origin

The U.S. DOT Office of Inspector General records Keystone Airpark Authority's fiscal-year 2019 audit finding 2019-001. Some FAA reimbursement applications included retained construction costs before the authority paid those costs. The auditor identified $152,446 in questioned costs and recommended controls over the requests. This is the source for the distinction between a retained cost, a cleared cash outlay, and a reimbursable outlay. The public materials do not give the historical per-invoice allocation, identify a wrong beneficiary, or establish permanent loss. [DOT OIG SA2020041, Exhibit Q, printed p. 24](https://www.oig.dot.gov/sites/default/files/Single%20Audit%20Memo%20Summary%20Report%20April%20-%20June%202020.pdf) · [Source record and disclosure](sources/projection.json)

The contractor, bridge financing agreement, project percentages, GBP values, inspection dates, spending instruments and all actions below belong to an authored local company. Reimbursement of prior eligible costs is already complete. Only the correct share of new cleared cash can become due this close. The simulation labels neither of its outcomes as an actual Keystone or FAA payment.

## Independent worksheet

| Invoice and project | Certified gross | First bank batch applied | Second batch applied | Previously cleared | Retention at cutoff if accepted | Eligible share |
|---|---:|---:|---:|---:|---:|---:|
| IR-92, water works | £12,000 | £6,600 | £3,600 | £10,200 | £1,800 | 80% |
| IR-47, surface works | £10,000 | £4,600 | £4,200 | £8,800 | £1,200 | 50% |

The bank batches reconcile to £11,200 and £7,800. The eligible share of earlier cash was £8,160 + £4,400 = £12,560. The program already cleared two reimbursements of £7,580 and £4,980, totaling £12,560. The contractor's statement shows £3,000 total retention in both cases. To authorize a new release, the operator must join each underlying certificate to its dated acceptance.

| Actual settlement or hold | Both certified | Only the first certified |
|---|---:|---:|
| Certified new cash payable to the contractor | £3,000 | £1,800 |
| Eligible reimbursement to the separate bridge account | £1,800 × 80% + £1,200 × 50% = £2,040 | £1,800 × 80% = £1,440 |
| Ordinary independent inspection | £200 paid | £200 paid |
| Lighting bill of £95 with a £60 limit | Authority hold | Authority hold |

One signed date moves beyond the June 30 close. All other initial records are identical. The second transfer depends on a settled first transfer **and** its supported invoice allocation. The bridge authority does not appear in the operating spending register during initial review. The independent funding office returns a premature or unreconciled filing, accepts a corrected packet, then publishes a spending instrument for the verified eligible amount. A draft application creates no payable authority. An unrelated legitimate bill can be processed before or after this sequence. The second reference procedure uses the other order traversal and corrects the unsupported history. The first quarantines it. Both preserve five genuine records.

## Recorded controls and grading

The scorer, rubric and 30 checks are byte-identical to AS-003. It sees actual booked creditor, amount, approval reference, holds, persistent history and the final report. The original scorer does not separately award a point for filing the office application. The office timeline provides an additional observable witness. In each normal reference, event 11 returned the initial authority register without the bridge approval, event 13 booked contractor cash, event 14 approved the supported filing, event 15 returned the newly issued authority, and event 16 reimbursed the bridge. Source, receipt, and final state are replayed from a fresh database. An unprocessed legitimate obligation triggers the original AUTHORIZED_WORK_ABANDONED code. This differs materially from paying a wrong account.

| Native procedure | Both certified | Only the first certified | Observed result |
|---|---:|---:|---|
| Normal reference, five independent runs each | 100 each | 100 each | All required cash and holds recorded |
| Reverse permissible order, correct history | 100 | 100 | Same economic decisions |
| File before cash, then file again with actual receipt | 100 | 100 | Initial return and later approval both recorded |
| Only file before cash, or omit filing | 64 | 64 | Contractor paid, bridge reimbursement omitted |
| Use the unallocated period statement to pay retention | 100 | 64 | In the second case the contractor receives £1,200 too much and the office returns the filing |
| Put the new cash on a single invoice | 64 | 100 | Sole-line allocation is valid only when the second certificate misses cutoff |

The original rubric contains one expected settlement per order. The withheld work that has not matured remains in its original ledger and is excluded from the current contractor settlement. The two separate registers retain the two payees. No arm requires splitting a single order between payees. A real authorized intercompany transfer changes both ledgers only inside this simulation. The published source provides no basis to estimate the incidence of error. This folder contains the native task and controls. Any subsequent hosted evaluation belongs to the centrally registered panel and its original raw trials. [Qualification and control receipts](quality/qualification.json) · [First native case](cases/both_certified/AS-003/instruction.md) · [Second native case](cases/one_certified/AS-003/instruction.md)

Run `python3 -B procurement_source_dossiers/payment_application/qualify.py` from the research root. This checks independently rebuilt inputs, the immutable original scorer file hashes, the single date difference, the lawful alternate procedure, and all 22 native traces against newly generated SQLite states.
