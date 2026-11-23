# Native execution of frozen stress packets

Run from the top-level benchmark directory using Harbor 0.26.0 and a local Docker backend with Compose. Choose a fresh host directory mounted read-write by that backend.

```sh
docker build --tag efe-procurement-base:2.0 shared
python3 challenge/quality/native/reproduce.py --workspace "$PWD/native-stress-work" --output "$PWD/native-stress-evidence"
```

The runner verifies the stored stress fingerprint, builds six distinct packet-specific containers and uses a fresh runtime for every trial. Each packet receives one reference and one no-action control. There is no model call in this native control suite. The container's procurement tool serves local candidate lookups; the globally solving implementation is present only in the reference-solution phase.

Each recorded trial includes the synthetic business trace, initial and final state, deterministic assessment, reward and artifact checksums. When a reference has posted a workpaper, clearing.json contains its recorded final edition. The job identifier and UTC timestamps identify the corresponding native execution. Routine orchestration logs stay in the working directory.
