# Finance source review · v6

In the retained finance release, each selected task is under `task/Finance_Security/accounting/`. Run `python3 tools/accounting/replay_selected.py --edition v6` from the repository root to recompute this edition's retained model scores. The command uses the leaf's original grader, signed submission and a temporary output directory. Put Python with python-docx, openpyxl, lxml and pypdf, LibreOffice, Poppler and OpenSSL 3 on PATH. Omit `--edition` to replay both frozen editions. The following full-panel generation, registration and publication commands apply to the original v6 snapshot.

Seven offline Harbor tasks are registered as D05-F05-R01 through R07. Their directories follow the procurement convention under `task/accounting/<family>/source-review/v6-<family>/`. The public environment contains the original byte-identical workbook or PDF sources. Reference artifacts, rubric checks and hidden interventions are mounted separately by Harbor.

Use Python with openpyxl to regenerate the leaves from the engineering handoff and unchanged original corpora. The typed value supplement preserves compound gold answers stored as multiline Excel cells. Each compound value is checked against the workbook during generation.

```sh
docker build -t efe-finance-office:v6 tools/accounting/v6/base
python3 tools/accounting/v6/prepare.py
```

The guest runs offline, and the worker uses an unprivileged account. The release service owns the immutable stage and signs the event ledger. In a separate guest the verifier validates its signature, reconciles artifact hashes, recalculates native workbooks, checks chart source ranges, renders the Word memo and emits `reward.json` and `reward-details.json`.

The panel requires Harbor, Docker, an authenticated Codex app-server, and a scratch directory visible to the Docker daemon. From the repository root, run the controls before starting the model panel. Use the CLI help for archive and scratch options. Snapshots of oracle work products and the five fresh reference runs live below `reports/<task path>/trials/`. Each model run retains its versioned task identity, actual files, render, signed ledger, real provider metadata and per-criterion reward below `traj_and_artifacts/<task path>/gpt-6.2-sol-high/trial-1/`.

```sh
export PYTHONDONTWRITEBYTECODE=1
export HARBOR_DISABLE_TELEMETRY=1
panel_dir="${TMPDIR:-/tmp}/efe-finance-v6-panel"
python3 tools/accounting/v6/run_panel.py --mode controls --jobs 3 --harbor-root "$panel_dir"
python3 tools/accounting/v6/run_panel.py --mode model --jobs 3 --harbor-root "$panel_dir"
```

The runner verifies archived slots before reusing them. Use a separate checkout with empty v6 result directories to collect a new panel. The model adapter uses the existing repository modules in `tools/commerce/` and `benchmark/v15/`. The host requires Harbor 0.27.0, a working Docker daemon and access to the requested model through Codex. The image contains the offline tools used by the verifier.

### Check an archived panel

From the repository root, re-run the seven frozen verifiers, run the targeted calibration on copies of the reference outputs and check the published report against its source records. Bind a writable scratch directory for the calibration. The original repository is mounted read-only in that run.

```sh
python3 tools/accounting/v6/replay.py --jobs 3
calibration_dir="$(mktemp -d)"
docker run --rm --network none -v "$PWD:/repo:ro" -v "$calibration_dir:/checks" \
  -w /repo efe-finance-office:v6 python3 tools/accounting/v6/negative.py --output /checks
python3 tools/accounting/v6/report.py --check
```

The [QC record](../../../reports/accounting/v6/QC_REPORT.md) links the frozen runtime, independent replay and semantic review. The [results page](../../../reports/accounting/v6/index.html) opens the model's original outputs and the 30 scoring rows for each trial.
