# Focused CUAD contract-review tasks

The retained focused tasks are T04 and T06 under `task/Finance_Security/commerce/contract-review/<topic>/cuad-brief-v2/`. Each independent task includes one target contract, one genuine comparison contract, four original CUAD questions, and an English four- or five-folio review assignment. Only the visible contents of `review.pdf` are scored. The packet contains both original PDFs, searchable page text, the public rubric and a report typesetter. The expert answers and reference exhibit are kept outside the agent environment.

## Score a PDF

From the repository root, supply the stable task ID and an authored searchable PDF. Standard output contains the numeric score on the 0–100 scale. The [rubric](rubric.md) specifies each denominator and how unsupported or duplicate citations affect the score. The verifier uses PDFium 5.13.0.

```sh
python3 -B tools/cuad_original/briefs/score.py CUAD-ORIGINAL-04 my-review.pdf
```

In an individual Harbor container, `render-review --input draft.json` typesets the model's own title, summary, findings, evidence and handoff to `/workspace/output/review.pdf`. A PDF with the labels from the public guide may also be authored directly. The verifier publishes a single `score` field in `reward.json`. Its engineering audit is recorded separately.

## Rebuild and evaluate

Each task ships the two upstream PDFium wheels needed for offline Linux ARM64 and x86-64 builds. Their SHA-256 values are pinned in `prepare.py`. From the repository root, these commands reproduce task inputs and reference PDFs in a fresh directory and execute the retained edition on Harbor. Use an authenticated Codex client for the hosted runs and supply Docker-visible scratch paths. The host-side renderer uses the bundled Python with Pillow and pypdfium2.

```sh
python3 -B tools/cuad_original/briefs/prepare.py --tasks-root /tmp/cuad-focused-rebuild
python3 -B tools/cuad_original/briefs/evaluate.py --mode controls --harbor-root /path/to/docker-visible/controls
python3 -B tools/cuad_original/briefs/evaluate.py --mode model --harbor-root /path/to/docker-visible/model-runs
```

The model receives both PDFs as numbered page images at session start. It can request exact text of either document and save a typeset report. The shared 150-call budget is stated up front and receipts report the remaining allowance. The hosted protocol uses independent ephemeral `openai/gpt-6.2-sol` sessions at high reasoning effort, a 1,140-second model deadline and a separate offline verifier. The model command resumes valid frozen slots. It prints the equally weighted mean of the two independent trials per retained task, rounded once to two decimal places. Trial UUIDs, reports, raw tool calls and scores are archived under `traj_and_artifacts/Finance_Security/commerce/contract-review/<topic>/cuad-brief-v2/`; the aggregate is written to `reports/Finance_Security/commerce/contract-review/cuad-brief-v2/score.txt`.

The builders discover retained packages from their task registrations. To rebuild all six historic focused tasks in a fresh directory, pass `--historical-all --v1-tasks-root /path/to/archived/task/commerce/contract-review` to the builder. Use `--task CUAD-ORIGINAL-04` with both evaluator modes to run one task. Single-task summaries go into a topic subdirectory of `--report-root`. For a fresh evaluation supply new `--harbor-root`, `--archive-root` and `--report-root` directories. The [selection report](../../../reports/index.html) includes the other retained topics from the desk edition.
