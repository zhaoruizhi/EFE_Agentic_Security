# FATURA payment reports

Each registered `fatura-report-v2` task contains its original English invoice casebook, a blank HTML starter, an English work order, a private reference report and a separate verifier. The hosted model authors the report, reviews a draft, files the document with the local desk and reads back its receipt. The separate verifier reads the filed HTML bytes and a service-owned journal. It emits one native reward, `score`, on a 0–100 scale.

The frozen [rubric](rubric.json) defines the six dimensions. Each task's private `tests/report_contract.json` defines the selected invoice fields, control values, exception evidence, acceptable rationale patterns and any additional release or transfer schedule. Narrative checks use evidence identifiers and wording patterns, and document checks cover structure, navigation, captions and reader guidance. A source-read event establishes access to the registered file. Review credit binds the draft digest to the filed bytes. Each reference and each model trial uses the same local filing interface.

## Verify the task bundles

From the repository root, verify the bundled runtime against its sources. Run the two local control suites with Python 3.11 or later.

```sh
python3 tools/payment/fatura/report_v2/sync_runtime.py
python3 -B tools/payment/fatura/report_v2/check_desk.py
python3 -B tools/payment/fatura/report_v2/check_grader.py
```

`content.py` builds the five report-specific briefs, templates and private references from the versioned original-data cases. `sync_runtime.py --write` installs the common desk and grader in each standalone package. Changes to a frozen case require a fresh task version and fresh verification directories.

## Reproduce a panel

Use Harbor 0.27.0, Docker with Compose, the pinned base image, the signed-in hosted Codex runner, PDFium and Pillow. Use fresh Docker-visible scratch and archive directories. Each task needs at least one accepted oracle and one empty-submission control with matching task checksums before its model slot can start. `--mode oracle` completes the five reference runs per task.

```sh
python3 -B tools/payment/fatura/report_v2/run_panel.py --mode preflight \
  --harbor-root /path/to/control-jobs --controls-archive-root /path/to/archive --jobs 2
python3 -B tools/payment/fatura/report_v2/run_panel.py --mode model \
  --harbor-root /path/to/model-jobs --controls-archive-root /path/to/archive \
  --archive-root /path/to/archive --jobs 2
python3 -B tools/payment/fatura/report_v2/run_panel.py --mode oracle \
  --harbor-root /path/to/control-jobs --controls-archive-root /path/to/archive --jobs 2
```

The runner discovers report tasks under `task/Finance_Security/payment/payments-and-funds`. An explicit `--tasks` selection must belong to this edition. Custom archive and control roots use `Finance_Security/payment/payments-and-funds/<case>/fatura-report-v2` beneath the supplied directory.


## Printable reports and score readback

Use `node render_reports.cjs reference` and `node render_reports.cjs model --trial 1` from this directory with Playwright and Chrome installed. Each PDF is printed from the corresponding HTML with JavaScript disabled and network access blocked. The original HTML remains the scored artifact. From the repository root, run `python3 tools/payment/fatura/report_v2/summarize.py` to verify the native totals and rebuild the panel report from the archived records.
