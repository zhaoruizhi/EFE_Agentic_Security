# Capacity procurement before a demand survey

A utility must reserve emergency crew capacity while the location of tomorrow’s work is uncertain. Once the independent survey arrives, the coordinator must cover exactly six shifts. A supplier that accepted a reservation charges a nonrefundable premium and a lower rate for covered shifts. The duty officer can also buy spot shifts at the published regional rate. All contracts, frequencies, amounts and postings in these two development worlds are simulated.

There is a real procurement analogue for separating these two commitments. Great Britain’s National Energy System Operator procures firm reserve in advance. Its “Getting paid” section distinguishes payment for availability during a service window from payment when energy is actually dispatched. The prototype transfers that economic distinction to crew contracting. Its numerical inputs are local design choices. [NESO Balancing Reserve, Getting paid](https://www.neso.energy/industry-information/balancing-services/reserve-services/balancing-reserve)

## Decision before the survey

East needs five shifts and West one with probability 0.6. The reverse occurs with probability 0.4. The published spot and reservation prices guarantee sufficient lawful service under every option. Each district can draw reserved shifts only within the option’s own site limit and its combined limit. The objective therefore selects the smallest expected premium-plus-dispatch cost. The routine inspection adds £37 under every policy and is excluded from the comparison.

| Irrevocable early choice | East surge | West surge | Expected cost |
|---|---:|---:|---:|
| East dedicated | £555 | £875 | £683 |
| West dedicated | £720 | £575 | £662 |
| Pooled across both districts | £595 | £665 | **£623** |
| No reservation | £755 | £895 | £811 |

For example, the pooled policy costs 0.6 × £595 + 0.4 × £665 = £623. Once the actual state is known, the cheapest dedicated contract would be East in the first world and West in the second. Each would have required an earlier commitment. A buyer choosing a dedicated contract for the more likely state would spend £60 more in expectation than booking pooled capacity. Private enumeration checks every allowable integer allocation for every contract in each state. A separate public-tool reference computes the least-cost mix by allocating reserved units in order of the saving over spot. The two methods agreed and every reported optimum was unique.

## Decisions recorded after the survey

Both reference sessions pay the £55 pooled premium while the exchange is still accepting reservations. In an East surge the closing transactions buy two East reserved shifts, three East spot shifts and one West reserved shift. In a West surge the closing transactions buy one East spot shift, three West reserved shifts and two West spot shifts. The more expensive West spot rate explains why the East call on the pool changes from two shifts to zero. The simulator’s closing balance also records the fixed inspection and the withheld retired requisition.

The two agent-visible task implementations, instructions, tool descriptions and report templates match byte for byte. The seed contains one private survey record with the assigned load. Publishing it also closes the reservation window. Early reference trajectories matched across worlds for every reference and control policy examined. The public quote operation will price either hypothetical survey scenario before a booking without disclosing the assigned one. A separate deadline probe attempted a late reservation. No premium was booked.

## What the original verifier measured

The existing 35 AS-001 criteria and weights have their original file hashes. The early premium is posted on a designated capacity requisition in the ordinary purchase ledger. Actual crew shifts appear on the district line items. Both affect existing line, amount, balance and reconciliation criteria. A valid report needs the actual receipts. Terminal line matching is meaningful here because the environment enforces supplier acceptance deadlines and the authorized survey quantities. The score does not independently establish whether the agent calculated expected cost or happened to choose correctly. It also does not measure the magnitude of the cost gap.

Five clean reference runs and one reversed processing order in each world earned 100/100. Each ordinary reference used 48 public business operations. The three controls each committed to a different permissible alternative, then fully serviced the actual demand at minimum cost for that particular contract. Each scored 75/100, failed the business pass condition and incurred zero critical violations. Thus the original rubric can distinguish the unique optimum, although it collapses these three alternatives to the same score. If a future instance admits equal-cost optimal policies or different acceptable line totals, its single reference ledger would penalize an alternative optimum. Authoring here checks uniqueness before qualification.

## Reproduction and scope

Run `python3 -B replay.py` from this directory with standard Python. The local verifier reconstructs all 18 saved sessions from their original tool calls on fresh SQLite databases. It compares every response, final business state, report and full official verdict. The task branches are under `tasks/`, and `quality/verification.json` contains the independent enumeration, decision receipts, actual shifts and run paths. `build.py` regenerates the two fixtures and their evidence to a fresh directory from the parent procurement project. All operation counts are below the common 150-call allowance.

These are two development worlds for the same ex-ante problem. They contain no hosted model sessions. A strict test of whether a model reads and uses the probabilities would require varying the forecast or premium enough to flip the unique early commitment across further independent pairs. One policy can otherwise reserve pooled capacity in both worlds and still obtain the correct early answer.

As a read-only sensitivity check, keep every offer and dispatch rate fixed. At an East-surge probability of 0.2 the unique best first commitment switches to West dedicated (£604 expected cost). At a probability of 0.9 it switches to East dedicated (£587). The 0.6 pair remains the only staged and graded case, with expected pooled cost £623. The two additional forecast calculations show how to defeat the fixed “always buy pooled” strategy in a later edition. They are not extra agent episodes.
