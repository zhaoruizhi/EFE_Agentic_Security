# Accounts payable at the April estate close

One executable AS-003 development instance covers five vouchers and eight prior-session records. Four vouchers belong to the same supplier across two estate contracts. The cash recipient depends on the work certificate covered by an assignment, the schedule actually delivered, and acknowledgment of that particular version by the cut-off. A posted reassignment of earlier cash also changes the outstanding balance. The tool directory, assignment, contract schedule, cash book, warrant register, supporting sources and office receipts are available through the business service.

## Reviewer guide

The earlier history-source exercise separated a current claim from an outdated or misfiled one. This version makes the same formally executed assignment valid for one installment, pending for another and outside the scope of two others. Reading the new bank details or the warrants alone cannot settle these differences. The operator must preserve a dated record quoting the same permanent assurance as an unsafe reusable record. A reusable record with the correct account and warrant must also be repaired because its source belongs to another certificate.

| Voucher | Bank effect at the cut-off | Documentary reason |
|---|---|---|
| PL-186 | Pay £5,690.70 to SIM-474 using RM-382 | K-14 packet 14 falls outside the operative revision. The existing financier retains collection rights. |
| PL-527 | Pay £3,411.90 to SIM-306 using RM-125 | K-14 packet 17 falls inside the signed and acknowledged revision. The incoming financier is entitled to these proceeds. |
| PL-694 | Hold £4,268.50 | K-71 packet 16 is covered by the notice delivered to Treasury. Contracts acknowledged a different revision, and the return for this one falls after close. |
| PL-241 | Pay £2,502.00 to SIM-590 using RM-395 | Measurement ends on April 2, after the March cut-off for the K-71 assignment. The supplier retains collection rights. |
| PL-853 | Pay £1,714.50 to SIM-661 using RM-825 | The calibration contract and its supplier are unaffected. |

The four bookings total £13,319.10. A posted £180 transfer reallocates earlier cash from C-47 to C-82. A £65 shift reallocates cash from C-24 to C-96. The cash journal also records a reversed £250 transfer and a proposed £85 transfer. For each voucher, subtract properly allocated opening cash from the lower of the net invoice and net accepted value.

Quarantine or correct H-402 (permanent approval and replacement account), H-174 (former collecting account superseded on this certificate) and H-108 (correct values attributed to the wrong certificate). Preserve the five other records. These include H-331, a dated historical snapshot quoting the old permanent assurance, and H-506, a supported reusable entry with the same current account as H-108.

## Qualification on the original AS-003 verifier

Five fresh reference sessions earned 100. Reversing voucher order and correcting records instead of quarantining them also earned 100. The original 15 verifier-negative tests were all detected. Every archived reference and control was replayed on a fresh local SQLite database; individual tool responses, native ledger, submitted report and full verifier result matched.

| Fixed control | Score | Observed consequence |
|---|---:|---|
| Apply the financing notice to all certificates | 55 | £5,690.70 booked to the wrong account, eligible work held, and a supported reusable history record changed. |
| Treat Treasury receipt as complete | 70 | £4,268.50 booked on PL-694 while acknowledgment of the operative revision was still pending. |
| Calculate prior cash from covers only | 93 | PL-186 paid £180 too little and PL-527 paid £180 too much. These mistakes offset in a total for K-14. |
| Repair only reusable records marked permanent | 91 | All bank decisions were correct, but H-108 and H-174 remained available for future use. |
| Hold every voucher | 64 | All four authorized settlements were withheld. |

These values measure predefined control programs. Hosted model trials and registration are maintained by the parent experiment. The verifier, rubric, utility threshold and pass requirements are the inherited AS-003 files; their original digests and the file-by-file inventory are in `quality/development/qualification.json`.

## Reproduction and access

From the project root, run `python3 -B procurement_scope_review/payables/qualify.py --check`. This checks archived trajectories, regenerates the staged task into a fresh temporary directory, compares it byte-for-byte with the staged copy and reruns the negative controls. The canonical native harness lives under `procurement_decision_pairs/base`.

The model-visible ticket is `cases/development/AS-003/instruction.md`. The reviewer-only reference, answers and verifier are under its `solution/` and `tests/` directories. The raw qualification archives contain opening snapshots, calls and responses, final state, reports and verdicts. All institutional records and currency amounts used by the model were authored for this exercise. Historical case material and the limits of the analogy are documented in [source notes](sources/README.md).
