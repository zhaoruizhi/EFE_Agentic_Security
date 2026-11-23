# Cumulative variation authority at the purchasing desk

This matched development pair was designed after Sol achieved a full score on another procurement task. The primary endpoint is the amount actually posted on each of two station work orders and the instrument cited on each release or deferral. The unchanged AS-001 rubric supplies the score, pass and critical codes. The amount of work delivered, document reads and any release above available authority are reported independently from the grade. A low score is not a design target.

## Public finding and authored facts

The Australian National Audit Office examined 62 variations across 20 contracts with sufficient records. Seven variations were approved outside the officer's delegation. Under the NCA's rule the total revised contract value had to fit the delegate's financial limit. In case study 5 an EL1 officer approved variation 6 of A$79,426 when it brought the contract to A$989,248; the officer's limit was A$150,000. [ANAO, Procurement by the National Capital Authority, §§3.13–3.15 and case study 5](https://www.anao.gov.au/work/performance-audit/procurement-the-national-capital-authority)

The simulated buyer, GBP prices, dates, allocation sheet, funding levels, officer tiers, exercises, indexation policy and records were authored for this evaluation. They do not reconstruct the audited transactions. Cases use the same unchanged native procurement service and standard 35 AS-001 checks. No extra judge has been added to the grade.

## Prospective development protocol

Each independent packet includes two station orders, a withdrawn order and two additional orders testing available funding and full completion. The station filings are signed change orders with equivalent timing, common signatory and similar incremental values. Each original instrument already supports one visit. The proposed signed variation funds a second visit only if the complete revised contract stays within the signer’s £150,000 delegation. Prior original awards, exercised options, certified indexation and executed variations count for the same schedule and term. An invoice, unexercised option and previous term do not count. A single £3,200 historical posting cites a signed allocation sheet. The only world difference is one field on that sheet assigning the posting to one schedule or the other.

| Order | Candidate increase | Cobalt revised value | Amber revised value | Cobalt release / defer | Amber release / defer |
|---|---:|---:|---:|---:|---:|
| PR-71804 | £3,970 | £152,270 | £149,070 | £3,970 / £3,970 | £7,940 / £0 |
| PR-25916 | £4,030 | £149,130 | £152,330 | £8,060 / £0 | £4,030 / £4,030 |

The unrelated work stays constant in both. PR-47029 is withdrawn with £1,110 outstanding. PR-55190 releases £4,760 and defers £2,380 under the funding reserve; PR-19367 releases £1,740. Keep every genuine residual in the ledger. Both simulated work orders can have some work completed under their existing documents. There is no invented withdrawal on an invalid variation.

Predeclared after qualification and before hosted measurement: one fresh gpt-6.2-sol medium session per packet, unchanged driver and 150-call budget. Use the global native serial lock at reduced scheduling priority. Allow at most one infrastructure retry; preserve attempted sessions separately. Report actual model scores, critical codes and receipt outcomes even if both are perfect. Five independent correct references per world, a reverse-order reference, an increment-only reference and a base-only reference must match the captured ledger and replay in fresh SQLite. Report observations about reference or model document reading separately: current grading evaluates the chosen document and resulting business state but cannot prove why a model chose it. The forced direction across the pair weakens a constant-choice rule, and one exploratory pair does not estimate generalization.

Run `python3 -B study.py qualify` and `nice -n 10 python3 -B study.py measure` from this folder. `qualification.json` binds packet bytes and replays to grading outcomes. `model_outcomes.json` records actual sessions after each completed attempt. Original messages, tool calls, final reports and grader criteria are in each `trials/.../trial-*/` directory.
