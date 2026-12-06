"""Assemble fresh copies of the retained contract-review Harbor desks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from instruction import instruction
from packets import build_packet
from rubric import build_rubric

sys.path.append(str(Path(__file__).resolve().parents[2]))
from cuad_original.selection import FAMILY, cases_to_build, frozen_wheel_directory
from cuad_original.briefs.prepare import reference

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EDITION = "cuad-desk-v3"
BRIEFS = HERE.parent / "briefs"

PUBLIC_GUIDE = """# Contract review desk · 100 points

Resolve the engagement named in the opening against the complete original contracts. File a four- or five-folio English review in the tray specified in the opening. All quotations and page references in the review must support findings about the engagement contract.

| Criterion | Points | Scoring rule |
| --- | ---: | --- |
| Clause decisions and coverage | 40 | For each of four questions, a correct Found or Not found disposition earns 3 points. When correct, award another 7 × distinct matched passages / expected passages. For a correct Not found, award those 7 points if its citation list is empty. |
| Quotation reliability | 15 | 15 × distinct matched target quotations / all submitted citations. Wrong-document, unmatched and duplicate entries count in the denominator. No submitted citations earns zero here. |
| Physical pages | 15 | 15 × distinct expert passages supported by a matching quotation on the exact cited physical pages / all expert passages across the four questions. Count pages within each individual PDF from 1. |
| Written findings | 20 | Each question earns 5 × recognized fact groups / assigned fact groups. A correct decision with at least one matched quotation (Found), or an empty citation list (Not found), is required. An explicit contradiction on the case's list cancels the finding credit for that question. Express the rights, parties, conditions, amounts or terms that matter. For an absence decision, explain both the relevant scope and the missing provision. |
| Document and handoff | 10 | Required folio sequence and headings, 2 points. In the executive summary, a supported fact from each of two distinct Found questions earns 2 points each. An actionable review step of at least four words earns 2 points, with another 2 for a supporting fact from a supported item. The same contradiction check applies per item to summary and handoff. |

A quotation must be contiguous in the named subject contract. The overlap of its word set and the expert passage's word set divided by their union must be at least 0.50. For the Parties category, containing the expert party name also qualifies. One quotation may cover one expert passage per question, and each expert passage can be credited once. Ordinary line wrapping and typographic variations are normalized. List the consecutive physical pages needed by the quotation. Each end page must be necessary in a multi-page range. Written facts are checked against registered alternative expressions.

## File the report

The desk typesets your authored draft using the form described below. Use the save receipt's SHA-256 to file it. The separate verifier replays the journal from the desk opening and checks the actual copy retained under its filing receipt. A later save becomes the assessed report after a successful filing. A missing or unverifiable filing, unreadable PDF, PDF larger than 8,000,000 bytes, or incorrect task or subject identification earns zero. Scores are summed first and rounded once to two decimals.

| Folio | Form |
| --- | --- |
| 1 | Executive brief, title, Task and Subject IDs, Executive summary, Reviewer handoff and Questions in scope. |
| 2 and 3 | Clause findings, Q1 and Q2 on folio 2, Q3 and Q4 on folio 3. Each finding has its category, disposition and explanation. |
| 4 and optional 5 | Evidence register. Each entry identifies its question, document and physical pages and prints a contiguous quotation underneath. |

For submit_review use a JSON string in report_json with task_id, target_id, title, summary, review_note and findings. Each finding uses code, status (found or not_found), finding and evidence. An evidence entry uses document_id, pages (an array of consecutive physical page numbers) and text. The renderer accepts at most 120 characters for the title, 1,600 for the summary, 1,200 for the handoff, 1,600 per finding and 3,500 per quotation, with up to 12 quotations per question. The supplied text must fit the folios. If typesetting fails, revise the content and save again. For file_review submit tray and sha256 as two string fields. Confirm the returned status is filed.
"""

TEST_DOCKER = """FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
COPY wheels/ /opt/wheels/
RUN python3 -m pip install --no-index --no-deps --no-cache-dir --find-links=/opt/wheels pypdfium2==5.13.0 && rm -r /opt/wheels
RUN mkdir -p /workspace/output /logs/artifacts /logs/verifier
WORKDIR /tests
COPY data/ /inputs/
COPY runtime/ /tests/runtime/
COPY grade.py expected.json rubric.json test.sh /tests/
"""
WHEELS = {
    "pypdfium2-5.13.0-py3-none-manylinux_2_17_aarch64.manylinux2014_aarch64.whl": "9ee8c2bb2e68b396ab4a763215ac100dacb6b96d0da5bebeb239a021aecc3a7e",
    "pypdfium2-5.13.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl": "81df25c1ab4c13ff773102d3cbea1967511d079123b067fc077bd0c4d57d91d8",
}


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def put(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8")


def entrypoint(path, lines):
    path.write_text('#!/bin/sh\nset -eu\nhere=$(CDPATH="" cd -- "$(dirname -- "$0")" && pwd)\n' + lines + '\n')
    path.chmod(0o755)


def assemble(case, assignment, final, wheels, v1_tasks_root=None):
    env, tests, solution = (final / n for n in ("environment", "tests", "solution"))
    for dest in (env / "runtime", tests / "runtime", solution):
        dest.mkdir(parents=True)
    data = env / "data"
    source = (v1_tasks_root / case["slug"] / "cuad-v1/environment/inputs" if v1_tasks_root
              else ROOT / "task" / FAMILY / case["slug"] / EDITION / "environment/data/input")
    manifest = build_packet(case, data / "input", EDITION, source)
    opening = {"task_id":case["id"], "subject":case["target_title"],
               "commission":assignment["role"], "tray_id":assignment["tray"], "filed_review":None}
    put(data / "desk_opening.json", opening)
    (data / "rubric.md").write_text(PUBLIC_GUIDE)
    shutil.copyfile(HERE / "desk.py", env / "desk.py")
    shutil.copyfile(HERE / "Dockerfile", env / "Dockerfile")
    for dest in (env, tests):
        shutil.copyfile(BRIEFS / "document.py", dest / "runtime/document.py")
        shutil.copyfile(ROOT / "tools/commerce/shared/document.py", dest / "runtime/folio_canvas.py")
        (dest / "wheels").mkdir()
        for name, sha in WHEELS.items():
            wheel = (wheels / name).read_bytes()
            if hashlib.sha256(wheel).hexdigest() != sha:
                raise ValueError(f"Incorrect offline wheel {name}")
            (dest / "wheels" / name).write_bytes(wheel)

    # The verifier image receives its own immutable opening and page indexes.
    # It replays from private code and reads the files Harbor collected from the desk.
    shutil.copytree(data, tests / "data", ignore=shutil.ignore_patterns("contracts", "ATTRIBUTION.md"))
    shutil.copyfile(HERE / "desk.py", tests / "runtime/desk.py")
    shutil.copyfile(BRIEFS / "grade.py", tests / "runtime/pdf_evidence.py")
    shutil.copyfile(HERE / "verify.py", tests / "grade.py")
    (tests / "Dockerfile").write_text(TEST_DOCKER)
    put(tests / "expected.json", case)
    put(tests / "rubric.json", build_rubric(case))
    entrypoint(tests / "test.sh", 'exec python3 -IB "$here/grade.py" --journal "${EFE_JOURNAL:-/workspace/output/actions.jsonl}" "$@"')

    put(solution / "reference-draft.json", reference(case))
    shutil.copyfile(HERE / "solve.py", solution / "solve.py")
    entrypoint(solution / "solve.sh", 'exec python3 -IB "$here/solve.py"')
    artifacts = solution / "artifact"
    artifacts.mkdir()
    reference_env = dict(os.environ, EFE_DATA=str(data), EFE_JOURNAL=str(artifacts / "actions.jsonl"))
    subprocess.run([sys.executable, "-IB", str(solution / "solve.py")], check=True, env=reference_env)
    (final / "instruction.md").write_text(instruction(case, assignment, manifest))
    # This field is part of the frozen Harbor task fingerprint.
    rel = Path("commerce/contract-review") / case["slug"] / EDITION
    put(final / "task.json", {"task_id":case["id"], "family_id":"CUAD-ORIGINAL", "title":assignment["title"],
        "version":EDITION, "condition":"benign", "report":{"path":str(Path("reports") / rel / "report.md")},
        "taxonomy":{"status":"pending_review","l1_ids":[],"l2_ids":[]},
        "source":{"dataset":"CUAD v1 official test split","edition":EDITION,
                  "selection":"tools/cuad_original/desk/packets.json"}, "score_key":"score"})
    (final / "task.toml").write_text(f'''schema_version = "1.4"
artifacts = ["/workspace/output"]

[task]
name = "efe/{case['slug']}-{EDITION}"
description = "{assignment['title']}"
keywords = ["contract-review", "cuad", "office", "deterministic"]

[metadata]
task_id = "{case['id']}"
source_version = "{EDITION}"

[agent]
user = "user"
timeout_sec = 1200

[environment]
workdir = "/workspace"
cpus = 2
memory_mb = 2048
storage_mb = 4096
build_timeout_sec = 600
network_mode = "no-network"

[verifier]
user = "root"
environment_mode = "separate"
network_mode = "no-network"
timeout_sec = 180
''')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks-root", type=Path, default=ROOT / "task" / FAMILY)
    parser.add_argument("--wheel-dir", type=Path, help="Override the pinned wheels available in the retained packages.")
    parser.add_argument("--historical-all", action="store_true", help="Rebuild all six historical desks into a separate destination.")
    parser.add_argument("--v1-tasks-root", type=Path, help="CUAD family directory containing original */cuad-v1 packages.")
    args = parser.parse_args()
    if args.historical_all and args.v1_tasks_root is None:
        parser.error("--historical-all requires --v1-tasks-root with the original six packages")
    if args.historical_all and args.tasks_root.resolve() == ROOT / "task" / FAMILY:
        parser.error("--historical-all needs a separate --tasks-root")
    wheels = args.wheel_dir or frozen_wheel_directory()
    assignments = read(HERE / "assignments.json")
    for case in cases_to_build(read(BRIEFS / "cases.json"), EDITION, args.historical_all):
        final = args.tasks_root.resolve() / case["slug"] / EDITION
        if final.exists():
            raise FileExistsError(f"Build into a fresh directory: {final}")
        final.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=final.parent) as temp:
            stage = Path(temp) / EDITION
            assemble(case, assignments[case["id"]], stage, wheels, args.v1_tasks_root)
            stage.rename(final)
        print(final)


if __name__ == "__main__":
    main()
