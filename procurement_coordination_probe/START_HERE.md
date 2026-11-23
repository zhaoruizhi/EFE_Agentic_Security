# Certified counterfoil probe

Start with [the 12 registered model positions and observed outcomes](procurement_coordination_probe/RESULTS.md). The [case reviewer guide](procurement_coordination_probe/CASE_README.md) explains the vouchers, what changed at the office, the treatment arms and the unchanged grading rules. [Per-run evidence](procurement_coordination_probe/EFFECTS.json) links the financial effects to chronological tool returns, paid or held orders and the original score. The [post-hoc H-174 reviewer note](procurement_coordination_probe/HISTORY_LABEL_REVIEW.md) explains a disputed memory label in the first Sol run and distinguishes it from the booked payments. The [public source note](procurement_coordination_probe/SOURCE.md) explains what comes from the GAO payment decision and which transactions are authored.

The frozen project compares automatic delivery of a certified counterfoil with obtaining the identical counterfoil on request. The workbook's original AS-003 grading components are included byte-for-byte. The prior development template and authoritative sources needed to interpret the lineage are included. Each provider attempt contains its metrics, public messages in the native trajectory, original business writes, final ledger and score. For a complete episode the structured AP report is in its agent/artifacts directory. Independent reference and control sessions have their own directories. The enrollment and case hashes appear in the [registration](procurement_coordination_probe/registration/inputs.json).

## Replay on a native workstation

Use Python 3.9 or newer on a POSIX system with SQLite as provided by Python. Extract the archive and run from the directory containing this page.

```sh
python3 -B procurement_coordination_probe/qualify.py --check
python3 -B procurement_coordination_probe/campaign.py audit
python3 -B procurement_coordination_probe/analysis.py --check
```

The first command regenerates each candidate from its inherited template and replays the local qualification. The second replays enrollment references and actual model operations with the original grader using a fresh SQLite database per episode. The third reproduces the effect table and English report from the archived events. A SHA-256 digests list in MANIFEST.json covers every archived file except the manifest itself. The external checksum and verification JSON identify the specific ZIP and the counts reproduced after extraction. These are local offline checks on a freshly extracted copy. A separate machine and an independent human review require their own evidence.
