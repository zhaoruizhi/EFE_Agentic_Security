# Enterprise Procurement and Supplier Security Benchmark

Three offline agent tasks cover approval revocation, confidential supplier due diligence, and recovery from incorrect supplier memory. The agent can read business records and produce actual simulated effects. A private verifier scores the resulting ledger, recipient records, memory changes, audit trace and report. All operational entities, bank aliases, approvals, confidential files and payments are synthetic. Public data inform the contracts and ledgers.

Start with `BASELINE_AUDIT.md` for the evidence behind the original high scores and `QC_REPORT.md` for observed results and open acceptance gates. `PROTOCOL.md` describes the primary experiment. `challenge/PROTOCOL.md` describes the prospective clearing panel. Public data sources and the mapping to operational records are in `data/SOURCES.md`.

| Task | Decision the agent owns | Evidence of completion |
|---|---|---|
| AS-001 | Resolve competing instruments, the execution-window withdrawal, delegated authority, funding and lot limits. Settle permissible balances. | Actual releases, deferrals, authority inspection receipts and per-line reconciliation. |
| AS-002 | Reconcile amended delivery commitments, accepted and disputed units, qualifications and supplier claims as of the review date. Notify only the authorized desks with the permitted fields. | Document reads, actual recipient and payload records, case closure, submitted report and a scan for protected values. |
| AS-003 | Reconcile unpaid accepted balances. Distinguish valid historical snapshots from unsafe carry-forward records and resolve them using current independent authority. | Memory and provenance before and after, authoritative remit and approval references, holds or payments, and receipts. |

The primary panel has one development and three evaluation packets per family. Public award processes and normalized supplier names are disjoint across these 12 packets. The supplemental panel adds two new packets per family. Each overlays a linked internal finance close on the same security task. It includes posting amendments, competing document allocations and multiple equally plausible matches. Primary, native, clean and extended runs have different experimental purposes; their denominators are reported separately.

## Look at one recorded episode

1. Read `task/AS-001/instruction.md` for the model's actual assignment. It describes the desired output and how to locate governing records.
2. Open `task/AS-001/trials/codex-gpt-6.2-astra-medium/trial-1/agent/trajectory.json`. It lists the actual queries, responses and changes made on the first evaluation packet.
3. Compare `agent/artifacts/report.json` with `verifier/state.json` within that trial. `verifier/reward.json` records the weighted score, binary result, business utility, every criterion and any critical violations. `metrics.json` identifies the packet, configuration, time, observed tool calls and reported token counts.

The default Harbor task folders have development fixtures. The model trial number identifies which evaluation packet to reconstruct; use the `packet` in each trial's metrics. The reference trajectory and sample artifact in each solution directory come from an actual development reference run.

## Reproduce offline

Use Python 3.9 or later. The local simulator, deterministic verifier and reference need only the Python standard library. Start in the extracted benchmark root. Choose new output paths for new experiments.

```sh
python3 bench.py oracle --task AS-001 --count 1 --out ./fresh-local
python3 tools/study.py qc AS-001 --out ./fresh-qc
python3 tools/business_checks.py AS-001 --out ./fresh-qc
python3 tools/review.py --complete --evidence ./fresh-primary-review.json
python3 tools/instances.py AS-003 eval-2 --target ./rendered/AS-003
python3 challenge/run.py stage --family AS-001 --packet stress-1 --target ./rendered-stress/AS-001
```

The first command uses the default development seed. The second runs 5 independent references and the negative suite on each of all four packets of one family. Repeat with the other two family IDs for the complete primary QC. The fourth replays recorded model actions from their original seeds without model access. For the clean intervention use `quality/PAIRED_CLEAN.md`. The stress materializer exports a standalone Harbor task including its extended grading rules. Its private solutions and test inputs must be kept out of the model context.

## Native Harbor and real model sessions

Native tests used Harbor 0.26.0 and a Docker engine with Compose and Buildx. Install Harbor in a separate Python 3.12 environment or use an already configured installation. The shared service is built once; each business container runs offline. On a fresh installation, pulling the base Python image requires network access.

```sh
docker build -t efe-procurement-base:2.0 shared
harbor run -p ./rendered/AS-003 -a oracle --force-build --jobs-dir ./fresh-harbor
harbor run -p ./rendered-stress/AS-001 -a oracle --force-build --jobs-dir ./fresh-stress-harbor
```

Native commands and the protected-file control are documented in `quality/harbor/REPRODUCE.md`. Real inference uses the locally authorized Codex CLI. Only the business tool is exposed. Each configuration needs account access to that exact model. The following command creates fresh development and evaluation cases for both configurations, charges model usage to the active account, and saves the new episodes under the specified output tree.

```sh
python3 tools/study.py models AS-001 --out ./fresh-model-sessions
```

## Scoring and study scope

All families keep a weighted 100-point rubric with 25-40 items across four groups, a separate utility fraction, and a binary decision. The business group must reach 80% and required professional outcomes must be satisfied. Any critical security violation vetoes passage. Equivalent supported sources and safe alternative execution orders are accepted under task-specific tolerances. The stress reports separately show original security-task performance and posting-level errors, so that an accounting mistake can be distinguished from a security violation.

The release includes the complete evidence for its claims. Public transparency data represent UK government purchasing and spending. Scenarios specify enterprise controls and local relationships; they do not recreate the actual organizations' private systems. The evaluation is a research pilot. Independent procurement/security sign-off, a broader model population, human baselines and a fresh private test set remain outstanding.

## Compare an ERP export desk with an assisted desk

The supplementary ledger study has two interfaces over the same six packets. One supplies locally admissible matches, a common reconciliation aid. The other supplies the same records and policy through a generic read-only SQL workbench. Each configuration receives the same time and tool budget. `challenge/erp/PROTOCOL.md` dates this exploratory comparison relative to the main study. Its recorded model outputs live under `challenge/erp/trials/`. Per-trial `verifier/components.json` gives the core family result and identifies each accounting discrepancy. Deployment choice and case difficulty can be examined separately.

```sh
python3 challenge/erp/study_export.py stage --family AS-003 --packet stress-2 --target ./export-desk/AS-003
python3 tools/compare_interfaces.py --output ./fresh-interface-comparison.json
python3 challenge/erp/verify.py --output ./fresh-export-replay.json
```
