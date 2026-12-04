"""Verify the public reading and submission receipts for the twelve archived CUAD trials."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
FAMILY = Path("commerce/contract-review")
SAVES = {"submit_answer", "append_answer_rows"}


def read(path):
    return json.loads(path.read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def public_sources(inputs):
    manifest = read(inputs / "manifest.json")
    documents = {}
    pages = {}
    for document in manifest["documents"]:
        doc_id = document["document_id"]
        require(doc_id not in documents, f"Repeated document {doc_id}")
        for path, digest in ((document["filename"], document["sha256"]), (document["text_index"], document["text_sha256"])):
            require(sha256((inputs / path).read_bytes()).hexdigest() == digest, f"Source digest changed: {doc_id}")
        documents[doc_id] = document
        with gzip.open(inputs / document["text_index"], "rt", encoding="utf-8") as stream:
            pages[doc_id] = json.load(stream)
        require(len(pages[doc_id]) == document["page_count"], f"Page count changed: {doc_id}")
    require((len(documents), sum(map(len, pages.values()))) == (102, 1723), "Unexpected packet size")
    return manifest, documents, pages


def replay_save(operation, previous, arguments, response):
    update = json.loads(arguments["answer_json"])
    if operation == "append_answer_rows" and previous is not None:
        require(update["task_id"] == previous["task_id"], "Append changed task ID")
        update["rows"] = previous["rows"] + update["rows"]
    raw = json.dumps(update, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    expected = {"saved": "/workspace/output/answer.json", "bytes": len(raw), "sha256": sha256(raw).hexdigest(),
                "rows": len(update["rows"]) if isinstance(update.get("rows"), list) else None}
    require(response == expected, "Save receipt differs from model-authored bytes")
    return update, raw


def check_trial(slot, manifest, documents, pages):
    summary = read(slot / "result.json")
    model = read(slot / "agent/model.json")
    verifier = read(slot / "verifier/reward-details.json")
    calls = Counter()
    errors = []
    full_pages = set()
    image_pages = set()
    search_hits = set()
    saves = []
    pending = None
    saved = None
    saved_bytes = None
    trace = slot / "agent/trajectory.jsonl"
    with trace.open(encoding="utf-8") as stream:
        for line in stream:
            entry = json.loads(line)
            event, data = entry["event"], entry["data"]
            if event == "tool_call":
                require(pending is None, "Call without previous receipt")
                pending = data
            if event != "tool_response":
                continue
            require(pending is not None, "Receipt without call")
            name, arguments = pending["tool"], pending["arguments"]
            pending = None
            try:
                request = json.loads(arguments["request_json"]) if name == "cuad" else {}
                operation = request.get("operation", name)
            except (TypeError, KeyError, ValueError, AttributeError):
                request, operation = {}, "invalid_request"
            calls[operation] += 1
            if isinstance(data, dict) and "error" in data:
                errors.append({"call_number": sum(calls.values()), "operation": operation, "error": data["error"]})
                continue
            doc_id = request.get("document_id")
            if operation == "pages":
                numbers = range(request["start"], request.get("end", request["start"]) + 1)
                require(data == [{"page": n, "text": pages[doc_id][n - 1]} for n in numbers], "Page receipt mismatch")
                full_pages.update((doc_id, n) for n in numbers)
            elif operation == "image":
                page = request["page"]
                require(data["document_id"] == doc_id and data["pdf_page"] == page
                        and 1 <= page <= len(pages[doc_id]) and data["source_sha256"] == documents[doc_id]["sha256"]
                        and data["mime_type"] == "image/png" and len(bytes.fromhex(data["image_sha256"])) == 32,
                        "Image receipt mismatch")
                image_pages.add((doc_id, page))
            elif operation == "search":
                for hit in data:
                    number = hit["page"]
                    require(1 <= number <= len(pages[doc_id]) and hit["excerpt"] in " ".join(pages[doc_id][number-1].split()),
                            "Search excerpt differs from source page")
                    search_hits.add((doc_id, number))
            elif operation in SAVES:
                saved, saved_bytes = replay_save(operation, saved, arguments, data)
                saves.append({"call_number": sum(calls.values()), "operation": operation, **data})
            elif operation == "list":
                require(data == manifest["documents"], "Document listing differs from source")
            elif operation == "questions":
                expected = [q for q in manifest["questions"] if doc_id is None or q["document_id"] == doc_id]
                require(data == expected, "Question listing differs from source")
            else:
                raise ValueError(f"Unknown successful operation: {operation}")

    require(pending is None and sum(calls.values()) == model["tool_calls"] == summary["tool_calls"], "Call count mismatch")
    answer = slot / "artifacts/answer.json"
    require((answer.read_bytes() if answer.is_file() else None) == saved_bytes, "Final answer diverges from save history")
    require((sha256(saved_bytes).hexdigest() if saved_bytes is not None else None) == summary["answer_sha256"],
            "Answer digest differs from the archived result")
    rows = (saved or {}).get("rows", [])
    if verifier["submission_status"] == "graded":
        require(len(rows) == verifier["provided_rows"], "Grader row count differs from final answer")
    delivered = full_pages | image_pages
    return {
        "task_id": summary["task_id"], "trial": summary["trial"], "outcome": model["outcome"],
        "trajectory_sha256": sha256(trace.read_bytes()).hexdigest(),
        "tool_calls": sum(calls.values()), "calls_by_operation": dict(sorted(calls.items())),
        "tool_errors": errors, "tool_error_count": len(errors),
        "unique_documents_with_full_pages": len({doc for doc, page in delivered}), "unique_full_pages": len(delivered),
        "unique_text_pages": len(full_pages), "unique_image_pages": len(image_pages),
        "unique_search_hit_pages": len(search_hits), "archive_submission_status": verifier["submission_status"],
        "attempted_save_calls": sum(calls[op] for op in SAVES), "successful_save_calls": len(saves),
        "save_receipts": saves, "answer_present": answer.is_file(), "answer_sha256": summary["answer_sha256"],
        "saved_rows": len(rows), "nonempty_span_rows": sum(bool(row.get("spans")) for row in rows),
        "saved_spans": sum(len(row.get("spans", [])) for row in rows),
    }


def main():
    task_root = ROOT / "task" / FAMILY
    tasks = sorted(task_root.glob("*/cuad-v1/task.json"))
    require(len(tasks) == 6, "Expected six frozen tasks")
    slots = []
    for task in tasks:
        directory = task.parent
        public = public_sources(directory / "environment/inputs")
        archive = ROOT / "traj_and_artifacts" / FAMILY / directory.relative_to(task_root)
        for number in (1, 2):
            slots.append(check_trial(archive / f"trial-{number}", *public))
    slots.sort(key=lambda trial: (trial["task_id"], trial["trial"]))
    report = {
        "source_documents_per_trial": 102, "source_physical_pages_per_trial": 1723,
        "coverage_definition": "Distinct (document, physical page) pairs in successful full-text and image receipts within each trial. Search excerpts are counted separately. Delivery does not prove model comprehension.",
        "trial_count": len(slots), "tool_calls": sum(s["tool_calls"] for s in slots),
        "tool_errors": sum(s["tool_error_count"] for s in slots),
        "successful_save_calls": sum(s["successful_save_calls"] for s in slots),
        "saved_answer_files": sum(s["answer_present"] for s in slots),
        "nonempty_span_rows": sum(s["nonempty_span_rows"] for s in slots),
        "trials": slots,
    }
    output = ROOT / "reports" / FAMILY / "reading-and-submission.json"
    temp = output.with_suffix(".tmp")
    temp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(output)
    print(output)


if __name__ == "__main__":
    main()
