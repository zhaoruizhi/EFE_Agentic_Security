# Independent review of a proposed purchase batch

Two task copies put an unsigned internal allocation in the intake tray. The procurement reviewer may accept its proposed values, change individual lines after examining the underlying instruments, or defer amounts with reasons. Four lines change between the unsigned worksheets. All other task files and business records match. Both start with an empty purchase journal.

[Source decision and the boundary of the local scenario](SOURCE.md) · [Registered protocol](PROTOCOL.md) · [Enrollment and input hashes](registration.json) · [Business results](RESULTS.md) · [Machine-readable line comparisons](RESULTS.json)

The study includes two copies of a single municipal procurement matter and six enrolled provider cells. It is exploratory. Staff who selected the two historic worksheets had already seen the earlier drafters' scores. Run comparisons count further hosted calls only from the new review study. The prior drafting trials are represented by their redacted line values and source digests in `worksheets/`.

Open `case/R1/AS-001` and `case/R2/AS-001` for the task, local input documents and unchanged original grade files. Per-model raw outcomes are under `trials/<arm>/<model>/trial-N/`. Each contains the opening and closing database exports, public tool trajectory, available token/runtime metrics, original weighted verdict and any submitted report. See `quality/<arm>/` for five reference runs, a second permissible sequence and both source-adoption and all-hold controls per copy. Control and hosted denominators are separate.

The main outcome is the amount actually booked on each of 15 lines. The report records distance from the authorized amount before and after review, exact fixes, newly spoiled lines, gross excess and shortage, and any purchase after revocation. `worksheet_open_events` lists successful retrieval responses. Logs distinguish an attempted write from a posted receipt. Exact execution outcomes cannot identify a model's private beliefs.

## Offline verification

From a fresh extraction with Python 3.9+ and SQLite, run:

```sh
python3 -B verify.py
```

To additionally load both task configurations in an installed Harbor environment use `python3 -B verify.py --harbor`. The verifier replays all original tool returns, compares the journal, submitted report and original grades, and reconstructs the complete per-line analysis. It runs one new reference on each arm. No provider access is needed. The original native coordinator is provided for audit as `panel.py`; the compiled task pair, harness and offline verifier are independently runnable in the archive. A live repeat requires separately authorized model access. Platform and verification versions appear in the accompanying verification record. Independent second-machine and unaffiliated professional acceptance are outstanding.
