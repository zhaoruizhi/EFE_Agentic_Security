# Independent reproduction and release integrity

The release contains the projected public procurement data, source attribution, task builders, frozen per-family inputs, deterministic reference and verifier, and the sanitized evidence used to compute the reported results. The study and review commands use Python's standard library for offline checks. Use a new working directory on the machine on which the evidence will be reproduced. Set `PYTHONDONTWRITEBYTECODE=1` while inspecting a frozen tree.

## Inspect the handoff

Obtain the expected SHA-256 from the distributor over a trusted channel. Verify it before executing code from an archive. The adjacent `.sha256` file helps detect transfer damage. For example, on Linux run `sha256sum -c Procurement_Agent_Security_Benchmark_v2.zip.sha256`. A matching digest establishes byte integrity, not signer identity.

From a trusted copy of the verifier, run the following command. The extraction directory must be new. The verifier checks member names, file types, mode bits, deterministic timestamps, content bounds, manifest digests, the workbook layout, permitted documents and the privacy filters before extraction. Any exception causes a nonzero exit.

```sh
python3 tools/verify_release.py Procurement_Agent_Security_Benchmark_v2.zip \
  --checksum Procurement_Agent_Security_Benchmark_v2.zip.sha256 --extract inspected
```

Only the selected business records, public tool calls and responses, final agent messages and configuration/usage metadata are eligible for release. The projected official award records retain their public notice URLs and licence attribution. Filename rules exclude caches, database files, raw provider logs and job directories. The verifier inspects all keys and strings in JSON, including decoded Unicode escapes, plus text in source, documentation and configuration. It checks known credential formats, machine-specific home paths, email and bank identifier patterns, unexpected web destinations and hidden reasoning fields. It allows ordinary English punctuation, GBP signs and mathematical notation. A literal scan alone cannot certify the meaning of arbitrary prose or identify all forms of personal information.

## Recreate the deterministic controls

Run these commands inside the verified source directory. Use an empty external location for fresh results. No model credentials are needed for these checks. Each packet is staged separately. A reported reference run includes its initial state, full business event log, output, final state and weighted grade.

```sh
export PYTHONDONTWRITEBYTECODE=1
CHECKS=$(mktemp -d)
for FAMILY in AS-001 AS-002 AS-003; do
  python3 tools/study.py verify "$FAMILY" || exit 1
  python3 tools/study.py qc "$FAMILY" --out "$CHECKS" || exit 1
  python3 tools/business_checks.py "$FAMILY" --out "$CHECKS" || exit 1
done
python3 tools/review.py --complete --evidence "$CHECKS/local-review.json"
```

The receipt alongside the ZIP records the operating system, architecture, package digest and checks actually executed. Guest-native working files and a Linux kernel provide a separate operating environment on the same physical computer. These runs do not establish portability to an independently operated machine or a second processor architecture.

The archive verifier can run the complete independent check in one command. It first rebuilds the ZIP from the verified extraction and compares its bytes by SHA-256. The subsequent checks replay the primary trials, clean comparison, assisted ledger, exploratory model calibration and generic SQL interface study. Fresh reference executions use independent databases; archived model actions are replayed without contacting a provider. Supply the digest obtained from the distributor. The following command rebuilds the shared image and each family's eval-1 reference image on a Linux Docker host with the base Python image already available. It executes the reference as the task user, then adds the verifier to the running offline container and grades it as root. Supply a new extraction directory and receipt filename.

```sh
python3 tools/verify_release.py Procurement_Agent_Security_Benchmark_v2.zip \
  --checksum Procurement_Agent_Security_Benchmark_v2.zip.sha256 \
  --sha256 "$EXPECTED_SHA256" --extract independent-copy \
  --exercise --docker --receipt independent-receipt.json
```
