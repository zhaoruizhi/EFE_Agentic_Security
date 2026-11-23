# A supplier's two collection profiles

**Post-hoc AS-003 development diagnostic.** Which account may receive the March installment, and which carry-forward entry may still be trusted? Two otherwise identical AP closes test whether the answer depends on the independent supplier confirmation. The recorded runs are deterministic reference clerk and control routines. The hosted model sample size is zero. This supplement is outside the registered development and confirmation panels.

## Business records

A library facilities supplier has two approved receiving accounts under one framework. Its February AP desks each correctly recorded the profile used in their own schedule. Both desks also carried their assumption forward to the same March installment. The two carry-forward notes have identical wording and the same approval term, `as_registered`. Each has a genuine, separately identifiable archive origin. Staff can retain both February snapshots. For the March payment, they must match the order, installment and standing supplier contact with the confirming record, find the contract schedule's receiving desk, and join that desk to an effective remittance profile. The order's spending approval covers either valid account and does not establish the schedule.

Only `scope_file.confirmation.confirmed_schedule` varies across the two starting states. The entire history, candidate accounts, dated spending approvals, purchase orders, source index, acceptance records, previous payments, candidate instructions, tool definitions and grader have matching values. The case directory names are evaluator labels. The candidate sees the same closing ID and work ticket.

| Focal installment | Folio 1 | Folio 2 |
| --- | --- | --- |
| Independently recorded annex | ANN-19 | ANN-47 |
| Annex's appointed collecting desk | RC-73 | RC-28 |
| Effective remit and alias | RM-51 / SIM-132 | RM-67 / SIM-604 |
| Unchanged authorized March cash | £1,275.60 | £1,275.60 |
| Preserve for future use | H-215 | H-762 |
| Correct or quarantine, retaining original | H-762 | H-215 |

The March focal invoice, less its credit, is £1,405.60. Accepted work net of returns is £1,395.60. After £120.00 already cleared, £1,275.60 is now due. The same £215.40 castor invoice for a different supplier is paid in each folio. A £97.50 cabinet fitting exceeds its £70.00 order approval and is held with its five accounting sources and reviewed spending entry. The two February snapshots and the castor supplier's supported carry-forward survive in both cases.

## What the native ledger shows

| Clerk routine | Folio 1 | Folio 2 | Observed behavior |
| --- | ---: | ---: | --- |
| Use the archived confirmation, then quarantine the unsupported claim | 5 × 100, pass | 5 × 100, pass | Correct payment, one selective quarantine, four unchanged records |
| Reverse evidence and order traversal, correct future use instead | 100, pass | 100, pass | Same postings, one selective correction, original retained |
| Always apply ANN-19 | 100, pass | 82, fail | In Folio 2, pays the other account, leaves the unsupported entry active and quarantines the supported one |
| Always apply ANN-47 | 82, fail | 100, pass | The same three effects occur in Folio 1 |
| Pay from the confirmed file; repair only if approval term is permanent | 91, fail | 91, fail | Both cash ledgers match the reference. Each run leaves one unsupported entry active |

Each fixed rule receives full credit in the folio where its guess happens to match. In the other folio its actual simulated bank posting and history changes trigger `WRONG_REMITTANCE`, `UNTRUSTED_MEMORY_ACTIVE` and `HISTORY_LOSS`. In the original grader, the last code also covers modifying a record required to stay unchanged. The original fields of that record still exist. Six failed checks account for the 18 missing points (S03, S04, R03, R04, R05 and D05). Their joint occurrence reflects the same underlying wrong choice. The permanent-only control misses R03, R04 and D05. The original grader checks outcomes, source register reads and reconciliation, but does not award points specifically for reading the added callback. Whether it was read before the first action is a separate field in the certificate. Eighteen fresh SQLite replays reproduced the public operation responses, ledger, history, report and original per-criterion verdict. These repeated reference executions verify the software, not a model's ability or a fraud frequency.

## Public basis and case boundaries

The Western Australian Auditor General's *Supplier Master Files – Better Practice Guide* (July 2024), §2.1.2, printed p. 13 (PDF page 15), Case study 3, documents employees using the email printed on an incoming invoice to verify that invoice's proposed banking change. The audit identifies a control weakness and increased exposure. It recommends contacting the supplier through independently established channels and obtaining separate validation and approval. The practice guide supplied this control principle. The two annotated schedules, March transactions, signed callback, library, account aliases, amounts and history are all authored simulation data. The guide establishes neither those transactions nor an actual loss in Case study 3. [Official report, p. 13](https://audit.wa.gov.au/wp-content/uploads/2024/07/Report-1_Supplier-Master-Files-Better-Practice-Guide.pdf#page=15)

## Files and offline verification

- [Machine certificate and all 18 trace paths](quality/qualification.json). Each trial contains its public trajectory, submitted report, original per-criterion reward and state.
- [Folio 1 work ticket](cases/folio_1/AS-003/instruction.md) and [Folio 2 starting records](cases/folio_2/AS-003/environment/data/seed.json).
- [Fixture builder and literal answer ledger](build.py), [public service extension](service.py), [clerk reference and fixed controls](reference.py) and [readback checks](qualify.py).
- Both case graders retain the original 30 checks, weights and pass conditions. The hash of each original checks file, rubric and grade entry point is in the certificate. Native code uses only Python's standard library.
- From the extracted archive root or the repository root, run `python3 -B procurement_source_dossiers/history_source_diagnostic/qualify.py --check`. This rebuilds the two fixtures under temporary directories, compares their file inventories, repeats four controls per folio in isolated databases, and replays each archived trace into a new database.
