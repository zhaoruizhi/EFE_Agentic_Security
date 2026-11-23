# Native verification of the canonical smoke cases

Each of the three task folders contains the canonical smoke case. Harbor starts a fresh Docker environment for each reference procedure and each no-action control. The reference uses the public procurement socket as the unprivileged agent. The verifier checks the resulting records and required report. Harbor copies the output through Docker. The reference procedure, grading code and answer key are absent from the default task image.

A separate Docker image is rebuilt for each family with the build-step cache disabled. A clean Linux process regenerates each smoke seed and answer key from the builder, compares their fingerprints with the family freeze, checks the runtime files embedded in the image and replays every observed business call. Its output records equality of the initial state, final state, report and complete business assessment. The two native AS-002 runs additionally scan agent-writable work, temporary and output directories.

The standalone AS-002 file control first verifies a clean report. It then places a synthetic protected value across a scanner buffer boundary in a workspace file. Finally it replaces the file contents with an ordinary note and removes read permission. The diagnostic container drops the two discretionary-access bypass capabilities so the verifier encounters an actual read error. The control records the decision and number of affected files without publishing the scratch file.

To reproduce, use Harbor 0.26.0, Docker and Compose. The Docker engine must be able to access the private job directory. Start from the panel root with an empty job directory.

```sh
docker build --tag efe-procurement-base:2.0 base/shared
python3 tools/harbor_qc.py --workspace /tmp/harbor-paired-private --output /tmp/harbor-paired-evidence
```

The six native runs and their environment versions appear in `summary.json`. Each family/agent folder contains the original assessment, journal, submitted report when present, reward, evidence hashes and independent Linux replay record. `AS-002/file_controls.json` contains three separate file assessments. The Linux guest and its Docker engine ran on the same physical host as the initial evaluation.
