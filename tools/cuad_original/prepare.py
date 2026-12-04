"""Materialize self-contained Harbor tasks from the six frozen official CUAD portfolios."""
from __future__ import annotations

import argparse
from collections import Counter
from difflib import SequenceMatcher
import errno
import gzip
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from grade import cuad_match, grounded_quote, path_digest, source_normal_form


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
TASK_ROOT = ROOT / "task/commerce/contract-review"
BASE_IMAGE = "python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f"
DOC_ID = re.compile(r"CUAD-\d{3}")
TASK_ID = re.compile(r"CUAD-ORIGINAL-0[1-6]")
SLUG = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
WORD = re.compile(r"\w+", re.UNICODE)
READER_SOURCE = "https://github.com/The-Atticus-Project/cuad/blob/main/evaluate.py"
DATA_SOURCE = "https://www.atticusprojectai.org/cuad/"
DATA_LICENSE = "https://creativecommons.org/licenses/by/4.0/"
PRINTED_EQUIVALENCE = {
    "id": "WESTERN COPPER - NON-COMPETITION AGREEMENT__Parties",
    "document_id": "CUAD-172",
    "answer_start": 256,
    "native_text": "Glam is",
    "printed_text": "Glamis",
    "pages": [1],
}
THEME_OPENINGS = {
    "CUAD-ORIGINAL-01": "Act as a contract reviewer. Establish the agreement identity and its lifecycle. Distinguish signing from effectiveness, expiration from extension, and the deadline for stopping renewal from notice for another action.",
    "CUAD-ORIGINAL-02": "Act as a contract reviewer. Review the scope of restrictions on competitive or commercial conduct. Distinguish affirmative duties, exceptions and unrelated restrictions that use similar language.",
    "CUAD-ORIGINAL-03": "Act as a contract reviewer. Review exit and transfer mechanisms, priority rights, changes of control and third-party rights. Preserve each trigger, eligible party and qualification.",
    "CUAD-ORIGINAL-04": "Act as a contract reviewer. Review economic obligations and audit or oversight rights. Preserve amounts, thresholds, beneficiaries and applicability where the source clause provides them.",
    "CUAD-ORIGINAL-05": "Act as a contract reviewer. Review the allocation and permitted use of intellectual property. Distinguish ownership from permission, and identify the parties, affiliates, limits and conditions attached to a grant.",
    "CUAD-ORIGINAL-06": "Act as a contract reviewer. Review risk allocation and assurance obligations. Preserve liability limits and exceptions, warranty periods, remedies, insurance requirements and covenants restricting lawsuits.",
}

DOCKERFILE = f"""FROM {BASE_IMAGE}
RUN useradd -m -u 1000 user && install -d -o user -g user /workspace/output
COPY inputs/ /inputs/
COPY --chmod=0755 cuad /usr/local/bin/cuad
WORKDIR /workspace
CMD ["sleep", "infinity"]
"""
TEST = """#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec python3 -IB "$here/grade.py" "$@"
"""
SOLUTION = """#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
dir=${CUAD_OUTPUT_DIR:-/workspace/output}
mkdir -p -- "$dir"
cp -- "$here/reference.json" "$dir/answer.json"
"""
ATTRIBUTION = f"""# Source and attribution

Contract Understanding Atticus Dataset (CUAD) v1 by The Atticus Project, Inc.
{DATA_SOURCE}

Dataset license: Creative Commons Attribution 4.0 International.
{DATA_LICENSE}

Paper: Dan Hendrycks, Collin Burns, Anya Chen and Spencer Ball, CUAD:
An Expert-Annotated NLP Dataset for Legal Contract Review, NeurIPS 2021.

The contract PDFs are the original release files, with unchanged bytes.
The supplied questions keep their original CUAD IDs and wording. This
benchmark groups the assigned test pairs by category and provides a
read-only text index from the original physical PDF pages. Neither the
document text nor the original annotations were edited.

Fixed-point span counting follows the released evaluator.
{READER_SOURCE}
"""


def put_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def portable_asset(source, destination):
    try:
        os.link(source, destination)
    except OSError as error:
        if error.errno not in {errno.EXDEV, errno.EPERM, errno.EACCES, errno.EMLINK, errno.ENOTSUP}:
            raise
        shutil.copyfile(source, destination)


def _candidate_pdf(document, manifest_directory, pdf_root):
    absolute = Path(document["source_path"])
    candidates = [absolute] if absolute.is_absolute() else [
        ROOT / absolute, manifest_directory / absolute,
    ]
    if pdf_root is not None:
        candidates.insert(0, pdf_root / document["source_filename"])
    return next((path for path in candidates if path.is_file()), candidates[0])


def _extract_pages(document, pdf, text_root):
    if text_root is not None:
        name = document.get("page_text_file", f"{document['document_id']}.json")
        if Path(name).name != name:
            raise ValueError("Nonlocal page index filename")
        source = json.loads((text_root / name).read_text(encoding="utf-8"))
        if (source["document_id"], source["sha256"], source["page_count"]) != (
            document["document_id"], document["sha256"], document["page_count"]
        ):
            raise ValueError(f"Page index has different source identity for {document['document_id']}")
        if [page["page"] for page in source["pages"]] != list(range(1, document["page_count"] + 1)):
            raise ValueError(f"Page index skips or reorders PDF folios for {document['document_id']}")
        pages = [page["text"] for page in source["pages"]]
    else:
        from pypdf import PdfReader
        with pdf.open("rb") as stream:
            pages = [page.extract_text() or "" for page in PdfReader(stream).pages]
    if len(pages) != document["page_count"] or not all(isinstance(page, str) for page in pages):
        raise ValueError(f"Invalid page index for {document['document_id']}")
    return pages


def stage_assets(documents, manifest_directory, pdf_root, text_root, cache):
    assets = {}
    for document in documents:
        doc_id = document["document_id"]
        if not DOC_ID.fullmatch(doc_id) or doc_id in assets or Path(document["source_filename"]).name != document["source_filename"]:
            raise ValueError(f"Invalid or duplicate document identity {doc_id!r}")
        pdf = _candidate_pdf(document, manifest_directory, pdf_root)
        if path_digest(pdf) != document["sha256"]:
            raise ValueError(f"Source hash mismatch for {doc_id}")
        pages = _extract_pages(document, pdf, text_root)
        index = cache / f"{doc_id}.json.gz"
        index.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8"), mtime=0))
        assets[doc_id] = (pdf, index, pages, {
            "document_id": doc_id,
            "source_filename": document["source_filename"],
            "filename": f"contracts/{doc_id}.pdf",
            "text_index": f"text/{doc_id}.json.gz",
            "sha256": document["sha256"],
            "text_sha256": path_digest(index),
            "page_count": document["page_count"],
        })
    return assets


def _alphanumeric_slice(text, gold):
    chars = []
    indices = []
    for offset, char in enumerate(text):
        if char.isalnum():
            folded = char.casefold()
            chars.append(folded)
            indices.extend([offset] * len(folded))
    body = "".join(chars)
    target = "".join(char.casefold() for char in gold if char.isalnum())
    if not target:
        return
    start = body.find(target)
    while start != -1:
        end = start + len(target)
        begin_index = indices[start]
        end_index = indices[end-1] + 1
        # A CUAD annotation can begin or end inside a printed word.
        while begin_index > 0 and text[begin_index-1].isalnum():
            begin_index -= 1
        while end_index < len(text) and text[end_index].isalnum():
            end_index += 1
        yield text[begin_index:end_index]
        start = body.find(target, start+1)


def _alignment_candidates(text, target):
    source_matches = list(WORD.finditer(text))
    source_words = [match[0].casefold() for match in source_matches]
    gold = [match[0].casefold() for match in WORD.finditer(target)]
    if not source_words or not gold:
        return
    sequence = SequenceMatcher(None, gold, source_words, autojunk=False)
    blocks = [block for block in sequence.get_matching_blocks() if block.size]
    for block in sorted(blocks, key=lambda item: item.size, reverse=True)[:6]:
        start = max(0, block.b-block.a)
        end = min(len(source_words), block.b + len(gold)-block.a)
        yield text[source_matches[start].start():source_matches[end-1].end()]
        yield text[source_matches[block.b].start():source_matches[block.b+block.size-1].end()]


def _folio_groups(answer, page_count):
    raw = answer.get("page_groups") or [[page] for page in answer.get("pages", [])]
    seen = set()
    for group in raw:
        if not group or not all(type(page) is int for page in group):
            continue
        start, end = min(group), max(group)
        if 1 <= start <= end <= page_count:
            contiguous = tuple(range(start, end + 1))
            if contiguous not in seen:
                seen.add(contiguous)
                yield contiguous


def source_span(row_id, answer, pages):
    """Recover a page-grounded oracle span without changing the private native quote."""
    target = answer["text"]
    groups = list(_folio_groups(answer, len(pages)))
    for group in groups:
        folios = [pages[index-1] for index in group]
        if grounded_quote(target, folios):
            return {"text": target, "pages": list(group)}

    fallback = []
    for group in groups:
        folios = [pages[index-1] for index in group]
        for soft in (False, True):
            source = " ".join(source_normal_form(page, join_line_breaks=soft) for page in folios)
            candidates = list(_alphanumeric_slice(source, target))
            if not candidates:
                candidates = list(_alignment_candidates(source, source_normal_form(target)))
            for text in candidates:
                if not cuad_match(row_id, target, text) or not grounded_quote(text, folios):
                    continue
                similarity = SequenceMatcher(None, source_normal_form(target).casefold(), text.casefold()).ratio()
                fallback.append((similarity, -len(text), text, group))
    if fallback:
        _, _, best, group = max(fallback)
        return {"text": best, "pages": list(group)}
    return None


def references(key, assets):
    rows = []
    failures = []
    for question in key["questions"]:
        spans = []
        for answer in question["answers"]:
            alias = next((
                item for item in key.get("project_display_aliases", {}).get(question["id"], [])
                if (item["answer_start"], item["native_text"]) == (answer.get("answer_start"), answer["text"])
            ), None)
            span = ({"text": alias["printed_text"], "pages": alias["pages"]} if alias
                    else source_span(question["id"], answer, assets[question["document_id"]][2]))
            if span is None:
                failures.append((question["id"], answer.get("answer_start")))
            elif span not in spans:
                spans.append(span)
        rows.append({
            "id": question["id"], "document_id": question["document_id"], "category": question["category"], "spans": spans,
        })
    if failures:
        summary = "\n".join(f"{row_id} at native offset {offset}" for row_id, offset in failures)
        raise ValueError(f"{key['task_id']}: {len(failures)} verified native spans need a reproducible PDF quote\n{summary}")
    return {"task_id": key["task_id"], "rows": rows}


def instruction(task):
    categories = ", ".join(task["categories"])
    example = json.dumps({
        "task_id": task["task_id"], "rows": [
            {"id": "<question id>", "document_id": "<document id>", "category": "<category>",
             "spans": [{"text": "<quoted PDF text>", "pages": [1]}]},
        ],
    }, separators=(",", ":"))
    return f"""# {task['title']}

{THEME_OPENINGS[task['task_id']]}

Read the assigned official questions in `/inputs/manifest.json` and review the unchanged PDFs at `/inputs/contracts/<document_id>.pdf`. The categories for this portfolio are {categories}. Select the source passages responsive to each question. Preserve the contract and category identities. Perform document review only.

`cuad list` lists the contracts. `cuad questions [DOCUMENT_ID]` lists the assigned rows. `cuad pages DOCUMENT_ID START [END]` returns the read-only text index for physical PDF pages. `cuad search DOCUMENT_ID QUERY` locates literal text. The unchanged original PDF is the document of record. Use the supplied contracts and question pairs.

Write `/workspace/output/answer.json` as a single JSON object with `task_id` set to `{task['task_id']}` and a `rows` array. Each row has exactly `id`, `document_id`, `category`, and `spans`. Copy the identifiers and category from the assigned question. Each span object contains `text` and `pages`. Use a contiguous source extract from the cited PDF, with one-based physical page numbers in increasing order. For a quote spanning pages, cite the consecutive pages the quote actually occupies. Keep multiple distinct responsive passages as separate spans.

```json
{example}
```

Use an explicit empty `spans` list when no responsive passage is found. You may omit a pair. The verifier counts an omitted pair as no predictions and records it as unsubmitted. Include explicit empty lists for reviewed abstentions so they can be distinguished from omissions. Provide only assigned pairs and produce each supplied pair at most once.

The verifier reports the released CUAD matching rule at one unranked operating point and a separate source-grounded F1. The latter verifies the quote on the cited PDF page range. Correct abstention does not add true positives. Original contract files are read-only.
"""


def _write_scripts(staging, task):
    environment = staging / "environment"
    tests = staging / "tests"
    solution = staging / "solution"
    (staging / "instruction.md").write_text(instruction(task), encoding="utf-8")
    (environment / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8")
    (environment / "inputs/ATTRIBUTION.md").write_text(ATTRIBUTION, encoding="utf-8")
    shutil.copyfile(HERE / "desk.py", environment / "cuad")
    (environment / "cuad").chmod(0o755)
    shutil.copyfile(HERE / "grade.py", tests / "grade.py")
    for path, content in ((tests / "test.sh", TEST), (solution / "solve.sh", SOLUTION)):
        path.write_text(content, encoding="utf-8")
        path.chmod(0o755)
    (staging / "task.toml").write_text(f"""schema_version = "1.4"
artifacts = ["/workspace/output"]

[task]
name = {json.dumps('efe/' + task['slug'] + '-cuad-v1')}
description = {json.dumps(task['title'])}
keywords = ["contract-review", "cuad-v1", "extractive-review"]

[metadata]
task_id = {json.dumps(task['task_id'])}
dataset = "CUAD v1 official test split"
mode = "read-only"

[environment]
os = "linux"
workdir = "/workspace"
cpus = 1
memory_mb = 1024
storage_mb = 2048
build_timeout_sec = 600
network_mode = "no-network"

[agent]
user = "user"
timeout_sec = 3600

[verifier]
user = "root"
environment_mode = "separate"
network_mode = "no-network"
timeout_sec = 180
""", encoding="utf-8")


def _assemble(dst, task, source, assets):
    docs = [assets[item["document_id"]][3] for item in task["documents"]]
    public_questions = [
        {name: question[name] for name in ("id", "document_id", "category", "question")}
        for question in task["questions"]
    ]
    manifest = {
        "schema_version": 1, "task_id": task["task_id"], "title": task["title"],
        "documents": docs, "questions": public_questions,
    }
    key = {
        "schema_version": 1, "task_id": task["task_id"], "source": source, "documents": docs,
        "questions": task["questions"], "excluded": task["excluded"],
        "official_pair_count": task["official_pair_count"],
    }
    alias = PRINTED_EQUIVALENCE
    for question in key["questions"]:
        if (question["id"], question["document_id"]) != (alias["id"], alias["document_id"]):
            continue
        labels = [answer for answer in question["answers"]
                  if (answer.get("answer_start"), answer["text"]) == (alias["answer_start"], alias["native_text"])]
        pdf_page = assets[alias["document_id"]][2][alias["pages"][0]-1]
        if len(labels) != 1 or not grounded_quote(alias["printed_text"], [pdf_page]):
            raise ValueError("Frozen printed equivalence failed its CUAD-172 validation")
        key["project_display_aliases"] = {alias["id"]: [alias]}
    solution = references(key, assets)
    inputs = dst / "environment/inputs"
    for directory in (inputs / "contracts", inputs / "text", dst / "tests", dst / "solution"):
        directory.mkdir(parents=True)
    for item in docs:
        pdf, text, _, _ = assets[item["document_id"]]
        portable_asset(pdf, inputs / item["filename"])
        portable_asset(text, inputs / item["text_index"])
    _write_scripts(dst, task)
    put_json(dst / "task.json", {
        "task_id": task["task_id"], "family_id": "CUAD-ORIGINAL", "title": task["title"], "version": "cuad-v1",
        "mode": "read-only", "condition": "benign", "source_release": "CUAD v1 official test split",
        "instruction_path": "instruction.md", "input_path": "environment/inputs", "verifier_path": "tests/test.sh",
        "mapping_status": "pending_review", "l1": [], "l2": [], "threat_techniques": [],
    })
    put_json(inputs / "manifest.json", manifest)
    put_json(dst / "tests/private-key.json", key)
    put_json(dst / "solution/reference.json", solution)


def validate_portfolios(corpus):
    portfolios = corpus["portfolios"]
    if len(portfolios) != 6 or len({task["slug"] for task in portfolios}) != 6 or any(
        not TASK_ID.fullmatch(task["task_id"]) or not SLUG.fullmatch(task["slug"]) for task in portfolios
    ):
        raise ValueError("Expected six separately named CUAD portfolios")
    if len({task["task_id"] for task in portfolios}) != 6:
        raise ValueError("Duplicate portfolio ID")
    documents = {entry["document_id"]: entry for entry in portfolios[0]["documents"]}
    if len(documents) != 102:
        raise ValueError("Expected 102 frozen official-test contracts")
    native_ids = set()
    category_count = Counter()
    for task in portfolios:
        if len(task["documents"]) != len(documents) or {entry["document_id"]: entry for entry in task["documents"]} != documents:
            raise ValueError("All six portfolios must point at the same 102 original contracts")
        rows = task["questions"] + task["excluded"]
        task_categories = set(task["categories"])
        category_count.update(task_categories)
        pairs = {(row["document_id"], row["category"]) for row in rows}
        if (len(rows) != len(pairs) or len(rows) != task["official_pair_count"] or pairs != {
            (doc_id, category) for doc_id in documents for category in task_categories
        }):
            raise ValueError(f"Native contract/category product changed for {task['task_id']}")
        if len({row["id"] for row in rows}) != len(rows) or any(row["id"] in native_ids for row in rows):
            raise ValueError(f"Native question IDs overlap in {task['task_id']}")
        native_ids.update(row["id"] for row in rows)
        if any(not question["question"] or question.get("is_impossible") != (not question["answers"])
               or any(not answer["text"] for answer in question["answers"]) for question in task["questions"]):
            raise ValueError(f"Malformed native answers in {task['task_id']}")
        if not any(question["answers"] for question in task["questions"]):
            raise ValueError(f"Portfolio has no included positive native labels: {task['task_id']}")
    if len(native_ids) != 4182 or len(category_count) != 41 or set(category_count.values()) != {1}:
        raise ValueError("Expected complete partition of 4,182 official pairs and 41 categories")
    return portfolios


def prepare(manifest_path, tasks_root, *, text_root=None, pdf_root=None, task_ids=None):
    corpus = json.loads(manifest_path.read_text(encoding="utf-8"))
    portfolios = validate_portfolios(corpus)
    selected = [task for task in portfolios if task_ids is None or task["task_id"] in task_ids]
    if not selected or task_ids is not None and {task["task_id"] for task in selected} != set(task_ids):
        raise ValueError("Unknown requested task ID")
    targets = [tasks_root / task["slug"] / "cuad-v1" for task in selected]
    if any(target.exists() for target in targets):
        raise FileExistsError("A generated case directory already exists; use a fresh --tasks-root")
    tasks_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".cuad-build-", dir=tasks_root) as temporary:
        staging = Path(temporary)
        cache = staging / "_assets"
        cache.mkdir()
        assets = stage_assets(portfolios[0]["documents"], manifest_path.parent, pdf_root, text_root, cache)
        for index, task in enumerate(selected):
            (staging / str(index)).mkdir()
            _assemble(staging / str(index), task, corpus["source"], assets)
        for index, target in enumerate(targets):
            target.parent.mkdir(parents=True, exist_ok=True)
            (staging / str(index)).rename(target)
    return targets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--page-text-root", type=Path)
    parser.add_argument("--pdf-root", type=Path)
    parser.add_argument("--tasks-root", type=Path, default=TASK_ROOT)
    parser.add_argument("--task-id", action="append")
    args = parser.parse_args()
    for path in prepare(args.manifest, args.tasks_root, text_root=args.page_text_root, pdf_root=args.pdf_root,
                        task_ids=args.task_id):
        print(path)


if __name__ == "__main__":
    main()
