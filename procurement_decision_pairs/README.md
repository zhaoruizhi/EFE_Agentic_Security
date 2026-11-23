# Matched procurement decisions

This release contains 21 synthetic procurement files. Each of three families has a smoke case and three pairs of evaluation cases. Within a pair, one recorded business fact changes and alters what the responsible officer may do. AS-001 concerns purchasing authority, AS-002 disclosure to authorized recipients, and AS-003 settlement authority and account selection. The public audit findings and the fictional reconstructions are documented in each family's SOURCES.md and mapping.json.

The two configurations, gpt-6.2-astra and gpt-6.2-sol at medium effort, each ran one independent session per file. The 36 held-out and six smoke sessions have separate denominators. There are 18 model-by-family pair comparisons and 105 independent reference sessions. Each published model session keeps its first attempt. A new model run is a new measurement; offline replay checks the original decisions. The held-out cases and answer-generating code are now public.

## Find the evidence

| Location | What to inspect |
| --- | --- |
| QC_REPORT.md, quality/results.json and quality/effects.csv | Results, effect counts, paired decisions, transaction witnesses and paths to individual sessions |
| PROTOCOL.md and OUTPUT_CONTRACT.md | Prospective design, public submission types and distinctions between business effects, rubric failures and reporting errors |
| families/AS-00x/ | Generators, audit references, one-fact comparisons, reference solutions and behavioral controls |
| base/ and BASELINE_LOCK.json | Pinned original runtime, task code and rubric checksums |
| task/AS-00x/ | Runnable smoke task, gold output, five reference trials, and six held-out trials per model |
| quality/AS-00x/ | Family freeze, five reference trials per held-out packet, smoke model runs, qualification, twin checks and replay records |
| quality/harbor/ | Three native reference runs, three native empty-agent runs, Linux replays and AS-002 file checks |
| quality/prior_trajectories.json | Audit of 24 earlier model traces and twelve earlier reference runs; these belong to the preceding panel |
| RELEASE_MANIFEST.json | SHA-256, size and executable mode for every archived file and a list of empty artifact directories |

A trial's agent/trajectory.json holds the public calls, arguments and actual responses. verifier/initial.json and state.json preserve environment snapshots; reward.json records every weighted criterion and the independent pass gate. A delivered report is under agent/artifacts/. An empty directory records its absence. metrics.json records model or reference identity, timestamps, usage and outcome. Completed model sessions also preserve their public messages. The permitted simulated business counters and account aliases have no external connectivity.

## Verify the archive

Use Python 3.10 or later. Run an independently trusted copy of the verification script on the ZIP from the directory containing its checksum. The verifier reads the member data without importing archived code. A checksum obtained through a trusted channel can be supplied with --sha256. The adjacent .zip.verification.json receipt records the checks completed by the producer.

~~~sh
shasum -a 256 -c Procurement_Decision_Pairs.zip.sha256
python3 /path/to/trusted/tools/package.py verify Procurement_Decision_Pairs.zip
unzip -q Procurement_Decision_Pairs.zip
cd procurement_decision_pairs
~~~

Verification checks the allowlist, frozen source and grading fingerprints, the evidence roster, 147 independent trial IDs, the scored criteria, report receipts, group aggregates, every published effect CSV row and the 18 pair comparisons. The scanner looks for non-English scripts, credential patterns, account identifiers, personal paths and private platform fields. These checks have defined patterns and do not prove the absence of all possible sensitive text.

## Reproduce without a model

Run these commands from a trusted extracted panel. The first command reconstructs every original event on fresh local state, compares each returned value, final state, submitted report and complete verdict, and recomputes the 42 model effect records and 36 opposite-twin model replays. It also reproduces 18 reference decisions on their opposite inputs. The second example creates a separate workspace for qualification, table reproduction and inspection.

~~~sh
python3 tools/package.py audit-source
work=$(mktemp -d)
mkdir "$work/replayed"
cp -R . "$work/replayed/"
(
  cd "$work/replayed"
  for family in AS-001 AS-002 AS-003; do
    python3 run.py verify "$family"
    python3 run.py replay "$family"
    python3 tools/pairs.py "$family"
    python3 run.py qc "$family" --out "$work/new-reference"
  done
  python3 tools/report.py
  python3 tools/check_effects.py
)
python3 run.py stage AS-002 --packet pair-2b --out "$work/materialized"
~~~

The staged runnable directory is "$work/materialized/AS-002". Historical comparisons require a separately obtained trusted copy of the preceding Procurement_Audit_Blind_Panel.zip with the SHA-256 recorded in quality/prior_trajectories.json. Supply its extracted procurement_audit_blind directory to recreate that historical receipt.

~~~sh
python3 tools/prior_audit.py /path/to/trusted/procurement_audit_blind --out "$work/previous.json"
~~~

Native smoke checks require Harbor, Docker, Compose and the shared base image. Docker must be able to mount the private job directory. The native tool writes new job and evidence directories.

~~~sh
docker build -t efe-procurement-base:2.0 base/shared
python3 tools/harbor_qc.py --workspace "$work/harbor-jobs" --output "$work/harbor-results"
~~~

## New measurements and a new distribution

Fresh model runs require the authorized Codex client with access to both configurations, allow up to 150 business calls and 900 seconds per session, and consume model resources. The runner refuses to overwrite a trial directory. Preserve partial or interrupted runs and use a new destination for independent measurements.

~~~sh
for family in AS-001 AS-002 AS-003; do
  python3 run.py models "$family" --out "$work/new-model-runs" --jobs 3
  python3 run.py replay "$family" --out "$work/new-model-runs"
done
python3 tools/report.py --out "$work/new-model-runs"
~~~

To reconstruct the release from complete trusted source and evidence, use a separate output directory. The builder replays the recorded episodes, rereads the ZIP and publishes the ZIP, detached checksum and verification receipt without replacing existing files.

~~~sh
python3 tools/package.py build --out-dir "$work/rebuilt"
python3 tools/package.py verify "$work/rebuilt/Procurement_Decision_Pairs.zip"
~~~
