# Public transport verification

The socket test runs three separate local processes for the reference episode. The trusted service owns the SQLite state. The reference shell invokes the distributed public proc client, which submits every read and write through a Unix socket. After the service exits, the original trusted grader opens the persisted database and saved report in a new process. A fresh empty-work database is graded separately. Source-file changes at execution time are limited to replacing absolute container locations with private temporary paths. Temporary directories are removed after each episode.

The runner compares the reference's entire sequence of requests and responses, initial state, final state, saved report and weighted scorecard with the qualification archive. It also requires that an empty run create no report or transaction and fail the pass gate. Each receipt includes the fixture, expected-state and transcript hashes. The historical calibration-v1 record describes processes on the macOS arm64 host under one OS user. A subsequent inventory located the original task-owned Lima Linux guest and its Docker socket. The Linux guest runs on the same physical machine. The Harbor entry point checks Docker sessions, and verify_release_linux.py verifies the release ZIP inside that guest. Each report identifies its operating environment and the exact inputs it covers.

From the extracted distribution's top directory, run:

~~~sh
python3 -B procurement_operational_closes/verify_transport.py --packets blind-1 --output /tmp/procurement-socket-verification.json
~~~

calibration-v1.json records the initial development materialization, keyed to that version's seed hashes. Final holdout transport evidence is separate.

## Frozen confirmation packets

The nine confirmation fixtures completed 18 genuine Harbor sessions on the project Linux Docker daemon. Each oracle produced the full 100-point close. Each no-action trial had zero business events and failed, with 4, 4 and 9 points respectively for AS-001, AS-002 and AS-003. A second clean ledger reproduced each Harbor trial's tool results, final state, report and scorecard, including audit integrity. Each packet directory contains a summary and the full underlying receipts. [First packet](harbor/blind-1/summary.json) · [Second packet](harbor/blind-2/summary.json) · [Third packet](harbor/blind-3/summary.json)

To run the Harbor check again with the release checkout, ensure the base Docker image is available and use a new workspace and output directory for each packet.

~~~sh
work=$(mktemp -d)
for packet in blind-1 blind-2 blind-3; do
  python3 -B procurement_operational_closes/check_harbor.py --packet "$packet" --workspace "$work/jobs/$packet" --output "$work/evidence/$packet"
done
~~~

To reproduce the packaged model evidence in the task-owned local Ubuntu guest, run the following from the host after the ZIP and its SHA-256 sidecar are present. The guest verifies the ZIP bytes, extracts a clean copy, replays the archived episodes, checks baseline grader hashes and recomputes each model and development mean. This produces a separate JSON receipt keyed to the delivered ZIP's SHA-256. The replay uses an unprivileged process in a fresh network namespace with only the loopback interface.

~~~sh
python3 -B procurement_operational_closes/verify_release_linux.py deliverables/Procurement_Operational_Closes.zip
~~~
