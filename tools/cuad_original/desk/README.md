# Contract review and filing desk

The retained desks are T01, T02, T03 and T05. Each task under `task/Finance_Security/commerce/contract-review/<topic>/cuad-desk-v3/` is a self-contained Harbor 1.4 package. The English commission, public opening, named operations and receipts follow the procurement desk convention. The case-specific review questions and source passages come from CUAD. The CUAD handoff's four scoring dimensions contribute 40, 30, 20 and 10 points. The private scoring table records the cell, expected value, evidence, equivalence and credit rule for every criterion. Each trial publishes one number in `reward.json`.

## Rebuild

Run from the repository root. Python 3.12 and pypdfium2 5.13.0 support the grader. The image wheels for both Linux architectures are pinned by SHA-256. The builder reads the frozen CUAD release, the shared reference briefs and pinned PDFium wheels from retained packages. It verifies each PDF and page-text index against the CUAD manifest. The command writes into a fresh destination.

```sh
python3 -B tools/cuad_original/desk/prepare.py --tasks-root /tmp/new-cuad-desks
python3 -B tools/cuad_original/desk/controls.py --tasks-root /tmp/new-cuad-desks --out /tmp/new-cuad-controls.json
```

The private selection index `packets.json` identifies the expert passage underlying each comparison contract. Only the original documents, their neutral index, the commission and the public rubric enter the agent image. The other Dockerfile builds a separate verifier with its own fixed data and private expected answers.

## Run a reference submission and grade it

From a built task directory, use the same two desk operations as the live reviewer. Both commands below share the same fresh artifact directory. Run with a Python installation that includes pypdfium2. The grader compares replayed state to the actual retained PDF and filing receipt in this directory.

```sh
state=$(mktemp -d)
EFE_JOURNAL="$state/actions.jsonl" sh solution/solve.sh
sh tests/test.sh --journal "$state/actions.jsonl" --out "$state/verifier"
```

## Run the two official rounds

From the repository root, use a Python environment containing Harbor 0.27.0 and a working Docker/Compose installation. The model runner uses an authenticated Codex CLI with gpt-6.2-sol at high effort and no model fallback. The image renderer needs Pillow and pypdfium2. Choose a Docker-visible working location for each `--harbor-root`.

```sh
python3 -B tools/cuad_original/desk/evaluate.py --mode controls --harbor-root /path/to/controls
python3 -B tools/cuad_original/desk/evaluate.py --mode model --harbor-root /path/to/model-trials
python3 -B tools/cuad_original/desk/report.py
```

Each task receives one oracle and one empty-submission control before the model run. Every model session receives all pages of the original contracts in docket order. Its four tools operate inside its own sandbox under the unprivileged account. Working saves and delivered copies are distinct. The collected files, operation journal, actual chat trajectory, native verifier results and separate host replay are reconciled before archiving. Run-level materials are under `traj_and_artifacts/Finance_Security/commerce/contract-review/<topic>/cuad-desk-v3/trial-{1,2}/`. The edition-level score is the equally weighted mean of two formal trials for every retained desk, rounded once to two decimal places.

The runner resumes compatible scored slots. For a fresh batch supply separate `--archive-root`, `--report-root` and `--harbor-root` paths, using the same report root for that batch's controls and model runs.

## Select tasks and inspect the results

Each batch discovers the retained folders for its edition. Add `--task CUAD-ORIGINAL-03` to both evaluator modes to run one desk. Its summary goes into a topic subdirectory of `--report-root`. The [selection report](../../../reports/index.html) compares the six retained topics across the two editions.

Add `--historical-all --v1-tasks-root /path/to/archived/task/commerce/contract-review` to `prepare.py` to build all six historic desks into a fresh destination. The old twelve-trial-per-edition inspection page can be reproduced in the historical checkout that contains all twelve task folders and both complete trial archives. Run `python3 -B tools/cuad_original/desk/inspection.py --historical-comparison` in a checkout containing that complete comparison and this command-line option. In the original comparison commit `16e444a8`, use its original `python3 -B tools/cuad_original/desk/inspection.py` entry point.
