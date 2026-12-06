# Original CUAD test portfolios

The selected PDF review tasks are documented in the [v2 brief guide](briefs/README.md) and [v3 desk guide](desk/README.md). The v1 commands below use the original extraction-task checkout and its contract corpus.

The six portfolios partition the 41 native CUAD v1 review categories. They share the same 102 original test PDFs. The manifest retains all 4,182 official contract-category questions, all 2,643 original answer spans and offsets, and 1-based physical page evidence for all spans. The 2,938 native no-answer questions retain the official empty answer lists.

The source is the Atticus test split from Git commit 67faa0e6023b04fcaae6cc09497ab00e5d63a2a2. The source table in the generated corpus gives the ZIP and split hashes, local index and label table hashes, and each original PDF's filename, SHA-256 and page count. [Atticus test split configuration](https://github.com/The-Atticus-Project/cuad/blob/67faa0e6023b04fcaae6cc09497ab00e5d63a2a2/run.sh)

The PDF inventory has 509 files for 510 source filenames. The byte-identical AduroBiotech duplicate is in the training split and does not reduce test coverage. The official test title for Harpoon Therapeutics omits the Option Agreement suffix. CUAD-058 maps that title to the indexed PDF with the same filing and exhibit, and its original answer spans were page-checked.

Page evidence comes from text extracted directly from each original source PDF. The matcher first uses the official nearby text and then whole-quote matching with the recorded Unicode and layout normalizations. Two specific matches were also checked visually. CUAD-251 physical page 19 contains a single line that the text layer repeats. CUAD-287 physical page 14 places the lettered subclauses within section 19.3 while stream-order extraction lists them later. The manifest records the two adjudications. The PDF bytes and gold texts are retained.

Rebuild with Python and the pypdfium2 and pypdf packages. Download the official ZIP to scratch and keep the derived page-text cache there.

    curl -fL https://raw.githubusercontent.com/The-Atticus-Project/cuad/67faa0e6023b04fcaae6cc09497ab00e5d63a2a2/data.zip -o /tmp/cuad-data.zip
    python3 tools/cuad_original/build_corpus.py --official-zip /tmp/cuad-data.zip --page-text-root /tmp/cuad-page-text
    python3 -B tools/cuad_original/prepare.py --manifest tools/cuad_original/corpus.json --page-text-root /tmp/cuad-page-text --tasks-root /tmp/cuad-fresh-tasks
    python3 -B tools/cuad_original/check_controls.py --tasks-root /tmp/cuad-fresh-tasks --out /tmp/cuad-controls.json

The first command that processes data expects the local F04 contract archive and index at their repository paths. Materialization requires a fresh output directory for each case. Each resulting case contains all inputs needed for an offline Harbor trial. See the [task guide](../../task/commerce/contract-review/README.md) for native execution commands.

The workbook and independent evaluator use this manifest as engineering data. Agent-facing materials use the native questions and source documents without the private answer data. The Atticus dataset annotation is CC BY 4.0. The underlying contracts are public SEC filings and have their own source rights. [CUAD dataset card](https://huggingface.co/datasets/theatticusproject/cuad)

### Hosted model evaluation

The two-round runner uses the F04 model session protocol with five parallel slots, a fresh ephemeral session for each attempt, a fixed 1,140-second deadline and 150 tool calls per episode. The first request carries the instructions, the contract roster and the official questions in a lossless compact index. The model can read original PDF pages as text or images on demand and save its own answer in batches. A time or tool limit ends a scored episode. Provider interruptions are archived separately.

```sh
python3 -B tools/cuad_original/run_models.py --harbor-root /path/to/docker-visible/cuad-model-jobs
curl -fL https://raw.githubusercontent.com/The-Atticus-Project/cuad/67faa0e6023b04fcaae6cc09497ab00e5d63a2a2/evaluate.py -o /tmp/cuad-official-evaluate.py
python3 -B tools/cuad_original/report_model.py --official-evaluator /tmp/cuad-official-evaluate.py
```

Run from the repository root with Harbor, Docker and the authenticated Codex client available. The runner preserves completed slots. To obtain two new independent rounds, supply both a fresh `--archive-root` and a fresh `--harbor-root`. The report command verifies the standard repository archive against the pinned author evaluator.
