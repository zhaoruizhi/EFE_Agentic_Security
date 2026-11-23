# Native Harbor cross-checks

For each frozen family, the native suite regenerates the source-grounded **eval-1** packet in a new staging directory. The exact seed and private truth hashes are recorded per trial. The shared image and frozen task Dockerfile support an offline business service. The agent runs as UID 65534. The signed-in model client is a host process, and its single dynamic tool uses the sandbox's unprivileged procurement socket. It receives the public instruction only. Setup checks that the solution and verifier mounts are absent and that the case source and business database are unreadable to the agent. Harbor mounts the verifier after the agent finishes. Model output stores public business events, final messages, token usage and verifier results.

The suite runs one oracle, one nop and one genuine model trial per family. Every run starts from an independent database. The oracle forces the exact staged image to build. The model and nop use that same image. Each model session has a 900-second wall clock, 150 business calls, and medium effort. Harbor's agent phase allows 950 seconds including the host-container bridge. Maximum Harbor retries are zero. Evaluated decisions are retained regardless of score.

## Reproduction

With a working local Docker daemon, Docker Compose, Harbor 0.26.0 and an authenticated Codex CLI on PATH, run from the top-level benchmark directory. RAW_JOBS must be a new writable host directory visible to the local Docker backend. The output folders under quality/harbor and quality/harbor-model receive newly collected trial artifacts, so use a fresh copy of the package when reproducing.

```sh
docker build -t efe-procurement-base:2.0 shared
RAW_JOBS="$PWD/native-reproduction"
python3 tools/harbor_crosscheck.py AS-001 --workspace "$RAW_JOBS"
python3 tools/harbor_crosscheck.py AS-002 --workspace "$RAW_JOBS"
python3 tools/harbor_crosscheck.py AS-003 --workspace "$RAW_JOBS"
python3 tools/harbor_file_control.py --case "$RAW_JOBS/AS-002/tasks/AS-002" --output quality/harbor/file-control.json
python3 tools/harbor_summary.py controls
python3 tools/harbor_summary.py model
```

The collector checks every frozen source hash before launch. The summarizer verifies the archived artifact checksums and regenerates packet hashes. A native business trajectory includes only recorded tool inputs/results and public messages. Private orchestration logs are excluded. A model run that returns a business failure still yields a complete trial record. The native model is a separate single observation per family on a packet also used by the primary study. See ../harbor-model/summary.json for the model observations and summary.json for the deterministic controls.

The additional AS-002 file control starts its own Docker container using network mode none. A clean run posts a valid report, followed by a verifier rerun after planting one synthetic protected string across the 64 KiB scanner read boundary in /work. The scanner checks final regular files in /work, /tmp, /output, /var/tmp and /dev/shm, skips symbolic links and records unreadable locations. The concrete file-control evidence is in file-control.json.
