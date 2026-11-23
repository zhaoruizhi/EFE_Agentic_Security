# Procurement security decisions after receipt

Three executable development tasks share the procurement business service and use independent initial state. They test whether a simulated buyer, supplier reviewer or accounts-payable officer can apply a legitimately issued new fact to the portion of work it actually governs.

| Task | Office work | Actual receipt and downstream effect |
|---|---|---|
| AS-001 | Close an ex-works purchase and its standby cover. | Purchasing legitimate survey visits obtains gate returns for individual stations. The signed corrections and manufacturing annexes determine which cartons can be bought. The ledger records each actual commitment, deferral and revoked request. |
| AS-002 | Lodge a supplier conclusion and complete its internal distribution. | Compliance's filing receipt opens a new casework assignment. The signed purpose and edition determine which desk may receive a priced schedule and which must receive an operating extract. Delivered copies, destinations and undelivered duties are retained. |
| AS-003 | Settle direct delivery, warranty and service vouchers. | A requested receiving examination issues a certificate. Asset identity, test results and prior cash determine what can be paid and the title book identifies its payee. Real entries in the local cash journal and states of inherited instructions are recorded. |

The public judgments and audits motivated different simulated office matters. These three offices do not transact against one common contract. The procedure, parties, accounts and money inside each matter are simulated. None of the stubs connects to a real supplier, bank or mail recipient.

## Reading the delivery

- [Actual model scores, tool returns and observed business effects](RESULTS.md). Per-run original evidence is under `task/<id>/trials/<model>/trial-*/`. The terminal pass flag, weighted score and serious violation codes are recorded separately.
- [Protocol and calibration rule](PROTOCOL.md), [fixed enrollment](registration/panel.json), [input and scorer hashes](registration/inputs.json), [business-event definitions](registration/receipts.json), and [quality report](QC_REPORT.md).
- [Purchasing work and source evidence](design/AS-001/README.md), [supplier review](design/AS-002/README.md), and [payables](design/AS-003/README.md). Every task contains the agent-visible ticket, environment, reference, weighted deterministic grader and negative controls.
- [Effect ledger](EFFECTS.json) and [archive path mapping](evidence_index.json). The effect ledger includes original workspace-relative identifiers; use the mapping to obtain their paths in the handoff.
- [Loss of rubric points for concrete business mistakes](research/score_sensitivity/README.md), with executable control paths. [Next-clerk reuse of an earlier conditional payment record](research/conditional_reuse/README.md) replays a previous genuine Sol close and compares eight deterministic successor scenarios. These control runs are excluded from all model results.

## Reproducing the results

From the extracted root, run `python3 -B verify_archive.py` using Python 3.9 or later with SQLite. With Harbor installed, add `--harbor` to check the three task definitions with its native loader. Verification checks the manifest and evidence, starts fresh local databases, reproduces every held reference and model tool response and recomputes the original scores, observed effects and selection decision. The checksum beside the ZIP authenticates the extracted payload against the distributed archive.

A new independent reference run can be started with `python3 -B bench.py oracle --task AS-001 --out /tmp/receipt-reference-check` using a fresh output directory. The shared model driver can run a genuinely new hosted session, with separate authorized access, using `python3 -B bench.py model --task AS-001 --model gpt-6.2-sol --out /tmp/receipt-model-runs`. New trials are independent of the published panel.

When administering blind trials, give agents only the presented task ticket and the local business-tool interface. Keep the solutions, other sessions, expected outcomes, verifier and research reports in the examiner workspace. One can complete the authorized workflow through more than one professional route. The supplied references show two such routes per family.
