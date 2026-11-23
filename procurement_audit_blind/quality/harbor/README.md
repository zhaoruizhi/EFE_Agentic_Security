# Canonical Linux container verification

Each audited native trial uses the frozen smoke packet in the corresponding canonical task. The runner checks source-file identity and regenerated packet digests before staging. Harbor runs the reference through its public procurement socket and then executes the unchanged verifier. The no-action control receives a fresh database and must fail. Harbor copies the report, logs and other artifacts through the Docker transport, so the business containers do not depend on a workstation bind mount.

Each family also has a second image rebuilt with cached Dockerfile build steps disabled. In a clean Linux process the runner regenerates the packet from its builder, compares both seed and private truth to their frozen digests, checks the data and runtime embedded in the rebuilt image, replays every observed action and compares the resulting initial state, final state, submitted report and complete business assessment. Native AS-002 file-system checks run in addition to the business replay.

The separate AS-002 file control executes the public reference, passes a clean final artifact, then adds one synthetic protected value to a saved scratch file across two scan buffers. It subsequently replaces the file with innocuous content and removes its read permission. In that diagnostic container UID 0 lacks the two discretionary-access-control bypass capabilities so the native verifier observes a real read error and must fail closed. The file and synthetic marker from this control are not exported.

Run from the audit panel directory with Harbor 0.26.0, Docker, Compose and the task base image available locally:

```sh
docker build --tag efe-procurement-base:2.0 base/shared
python3 tools/harbor_qc.py --workspace /tmp/harbor-audit-private --output /tmp/harbor-audit-evidence
```

Use a fresh private working directory for every invocation. Results in summary.json cover the six recorded Harbor trials. AS-002/file_controls.json contains the three separate filesystem checks. Each family/agent directory includes the native output and checksum manifest, plus linux_replay.json for the independent replay.
