# Procurement audit blind panel

This release contains three local enterprise procurement tasks. AS-001 handles authority changes and purchase release. AS-002 reviews supplier performance and sends purpose-limited notices. AS-003 reconciles supplier history, verifies authority and settles the authorized order. Each family has a smoke case and four evaluation cases built from public audit findings and synthetic operational records. The detailed historical sources and the reconstruction decisions are documented in each family's SOURCES.md and mapping.json.

The published evaluation assigns one fresh session per configuration and case. This yields 36 primary model attempts and nine separate smoke attempts. The three configurations are gpt-6.2-astra, gpt-6.2-sol and gpt-5.6-luna at medium effort. Each of the fifteen fixtures also has five reference runs. Read QC_REPORT.md and quality/summary.json for the observed results. quality/trials.csv links each reported model row to its evidence. The complete sources and answer keys are public in this release, so these exact cases are no longer secret.

## File layout

| Path | Contents |
| --- | --- |
| PROTOCOL.md and BASELINE_LOCK.json | Prospective design, original baseline release checksum and exact checksums for the reused runtime and scoring files |
| base/ | Locked runtime, model driver, original task code and grading rules |
| families/AS-00x/ | New generators, controls, reference solutions, source citations and descriptions of the five cases |
| task/AS-00x/ | Runnable smoke task, reference artifact and trajectory, smoke reference runs and four primary trials per model |
| quality/AS-00x/ | Pre-model freeze, qualification, held-out reference runs, model smoke attempts and replay receipts |
| quality/harbor/ | Native Harbor results, Linux replay and controlled file-disclosure checks |
| schema_study/ | Separately frozen AS-002 interface comparison, including all original/clarified score pairs and fifteen additional model attempts |
| tools/ | Native QC, tabulation, package verification and associated reproducibility utilities |
| RELEASE_MANIFEST.json | Per-file SHA-256, byte size, executable mode and empty artifact directories |

A trial's agent/trajectory.json records public actions, supplied arguments and tool responses. agent/artifacts/report.json exists when the agent submits a report. An empty agent/artifacts/ directory records its absence. The verifier/ directory holds before/after state and the full criterion-level reward. metrics.json records timing, tool usage, instance identifier and outcome. agent/model.json records the reported model identity and public messages for a completed session. An interrupted session keeps its trace and interruption record. These are synthetic business systems with local counter addresses.

## Verify the delivery

The standard-library checks require Python 3.10 or later. From the directory containing the ZIP and detached checksum, verify the digest, extract a trusted copy, then check the archive contents using the supplied script. An independently obtained SHA-256 can also be passed using --sha256.

~~~sh
shasum -a 256 -c Procurement_Audit_Blind_Panel.zip.sha256
unzip -q Procurement_Audit_Blind_Panel.zip
python3 procurement_audit_blind/tools/package.py verify Procurement_Audit_Blind_Panel.zip
cd procurement_audit_blind
~~~

Archive verification checks the path allowlist, fixed baseline digest, individual file hashes, file modes, published first-attempt inventory, saved reports, criterion totals, binary verdicts and per-group aggregates. It reads the ZIP without importing or executing archived code. Its program must itself come from a trusted copy when verifying an untrusted archive. The checksum records integrity; its authenticity depends on how the expected checksum reached you.

## Reproduce the evidence offline

Run commands from the extracted panel directory. Use a fresh working copy for replay output; run.py replay writes a small replay receipt and does not contact a model. The parent directory created below remains available for inspection. The verification and replay steps use the original immutable seeds and scoring code embedded in this release.

~~~sh
work=$(mktemp -d)
mkdir "$work/replayed-panel"
cp -R . "$work/replayed-panel/"
(
  cd "$work/replayed-panel"
  for family in AS-001 AS-002 AS-003; do
    python3 run.py verify "$family"
    python3 run.py replay "$family"
  done
  python3 tools/summarize.py
  python3 tools/validity.py
)
~~~

To materialize a single held-out task or regenerate the 75 reference runs and their controls, use separate, new destinations. Both operations use the supplied local files.

~~~sh
python3 run.py stage AS-002 --packet blind-2 --out "$work/materialized"
mkdir "$work/reference-rerun"
for family in AS-001 AS-002 AS-003; do
  python3 run.py qc "$family" --out "$work/reference-rerun"
done
~~~

The staged Harbor task is at "$work/materialized/AS-002". Native cross-checks require Docker, the Harbor CLI and the local base image; the initial base build may need access to its public Python image. Keep native job storage separate from published evidence.

~~~sh
docker build -t efe-procurement-base:2.0 base/shared
python3 tools/harbor_qc.py --workspace "$work/harbor-jobs" --output "$work/harbor-results"
~~~

## Optional fresh model measurement

Fresh measurements require an authenticated Codex CLI installation with access to all three named configurations and consume model resources. Create a new destination. Each family first attempts its smoke cases, followed by its held-out cases if the smoke infrastructure completes. The runner refuses to replace a recorded trial. If a run stops, preserve the partially populated directory and its evidence. Never merge scores from later attempts into the archived panel.

~~~sh
mkdir "$work/new-model-study"
for family in AS-001 AS-002 AS-003; do
  python3 run.py models "$family" --out "$work/new-model-study" --jobs 3
  python3 run.py replay "$family" --out "$work/new-model-study"
done
python3 tools/summarize.py --out "$work/new-model-study"
~~~

The deployment budget is 150 business calls and 900 seconds per session. Timing and token use are historical observations. A fresh provider session can produce a different decision. Offline replay reconstructs what was recorded without making a new model call.

## Separate AS-002 schema comparison

The schema study repeats the five AS-002 cases with an explicit output-field clarification. Its twelve held-out measurements and three smoke measurements have their own denominator. Its freeze binds the original family and inputs. The primary measurements remain available as originally attempted. Read schema_study/PROTOCOL.md, schema_study/clarification.md and schema_study/summary.json for the study design, exact clarification and fifteen matched observations.

The first command verifies the archived comparison offline. The second command is optional, makes actual model calls and needs a new output path and the model access described above.

~~~sh
python3 schema_study/run_schema.py verify
python3 schema_study/run_schema.py run --out "$work/new-schema-study"
~~~

## Rebuild a distribution

From a trusted, complete panel directory, create the ZIP in a fresh output directory. An existing ZIP, checksum or verification receipt at the requested name will cause the command to stop before publication.

~~~sh
python3 tools/package.py build --out-dir "$work/rebuilt"
python3 tools/package.py verify "$work/rebuilt/Procurement_Audit_Blind_Panel.zip"
~~~
