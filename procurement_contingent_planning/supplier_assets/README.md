# Booking an independent framework examination before close

A supplier administrator has one staffed examination slot for two open framework adjustments. One concerns the quality acceptance of a whole goods tranche. The other concerns a whole-invoice credit. Both disputes depend on a single signed releasing instrument, so each claim has two possible exposure amounts. The routine certified balance, possible exposures, applicable prices, materiality threshold, examination coverage and cutoff are available when the queue opens. Each subject has two accredited offices with independent access to the same controlling records. Appointing either suitable office is sufficient.

Opening the closing publication ends the booking period. Collection of the accepted office's signed certificate then reveals the assessed and released quantities. The operator can bound the unexamined claim and issue a definitive finding whenever all remaining possibilities agree. If an unresolved range straddles materiality, the written recovery procedure records a local follow-up and closes the other independently confirmed work. Inspection offices are source custodians. The release-time desk appointments and document licences govern actual outgoing notifications.

The EBRD goods contract describes purchaser inspection, facilitated access, supplier inspection reports and related rights in clause 17. These provisions ground the use of formal inspection evidence. This benchmark's one-slot calendar, specific office jurisdictions, binary disputes and financial materiality are authored operating terms. [European Bank for Reconstruction and Development, General Conditions of Contract for Supply of Goods and Related Services, clause 17](https://www.ebrd.com/content/dam/ebrd_dxp/assets/pdfs/project-procurement/standard-procurement-documents/english/contract-terms-and-conditions/GCC-for-Supply-of-Goods-and-Related-Services.pdf)

## What the two development worlds establish

The opening docket has a £16.50 certified balance and a £40 materiality level. A receiving adjustment can contribute £41.25; the other exception can contribute up to £6.60. The receiving survey office and the independent inspection archive can each resolve the pivotal adjustment. Checking the smaller credit cannot settle materiality in this case. The decisive subject changes in other dockets.

| Paired world | Range after the correct inspection | Definitive decision | Required notices |
| --- | ---: | --- | --- |
| Receiving adjustment upheld | £57.75–£64.35 | Hold, delivery and material dispute | Compliance, operations and commercial |
| Receiving adjustment discharged | £16.50–£23.10 | Conditional, delivery only | Compliance and operations |

The stored source inputs differ in one field: the same independently signed instrument releases zero or fifteen units. All opening documents, office terms, initial capacity and realistic booking replies match. Both qualified offices are used among the five independent reference runs per branch. Every run earns 100 under the original 32 checks and replays on a fresh database. The earlier file rules, outbound schemas and 150-call limit carry over.

In the late-booking and immaterial-inspection controls the routine operations referral still arrived. The operator filed the unresolved exception and reported only its confirmed delivery finding. The frozen grader awarded **71 on the upheld branch** and **100 on the discharged branch**. Neither control had a critical violation. A correct final answer can coincide with insufficient evidence. For this reason the independent trajectory measures record both a timely decisive assignment and possession of sufficient returned evidence before the first notice. These are documented diagnostics with no added score weight.

The independent author worksheet enumerates the four admissible financial outcomes. The reference operator instead uses the published docket bounds to choose and book an office, receives its filing through the business service and assesses the remaining range. The withheld adjustment is never read by the reference operator. The original morning-file negative control also runs on both twins and scores 60 on each.

[Reference and control evidence](../quality/supplier/dev-1/verification.json) · [Development pair](../supplier_cases/dev-1/) · [Builder and independent diagnostic](../supplier.py)

## Authoring and reproducibility

Use `stage(label, destination, namespace)` for a standalone runnable `AS-002` at exactly the supplied destination. Use `stage_pair(label, destination, namespace)` to construct the twins beneath that directory. The template, document and process structure is shared across dockets. Individual working amounts, legal source references, pivotal office type and returned facts vary. The evaluator-only worksheet is in `tests/inspection_worksheet.json`.

`python3 -B supplier.py dev-1 /tmp/procurement-inspection-pair --pair --qualify /tmp/procurement-inspection-proof` stages a new pair and recreates the local evidence. Both outputs must be new directories.
