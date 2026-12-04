"""Build the inspection page from the actual inputs, filed artifacts and native scores."""
import argparse
import base64
from decimal import Decimal, ROUND_HALF_UP
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FAMILY = Path("commerce/contract-review")
EDITION = "cuad-desk-v3"
sys.path.insert(0, str(ROOT / "tools"))
from commerce.hosted import canonical
from cuad_original.briefs.packet import packet


def read(path):
    return json.loads(path.read_bytes())


def records(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def relative(path):
    return path.relative_to(ROOT).as_posix()


def check(ok, context):
    if not ok:
        raise ValueError(f"Inconsistent inspection evidence: {context}")


def add_pdf(path, expected, data):
    content = path.read_bytes()
    digest = sha256(content).hexdigest()
    check(digest == expected, path)
    src = relative(path)
    data["pdf_by_src"][src] = digest
    if digest not in data["pdfs"]:
        data["pdfs"][digest] = base64.b64encode(content).decode("ascii")
    return src


def input_documents(inputs, manifest, rendered, case, selections, data):
    display = []
    page_items = iter(rendered["items"])
    for doc, original, selection in zip(manifest["documents"], rendered["source"], selections, strict=True):
        label = next(page_items)["text"]
        doc_id = doc["document_id"]
        check(selection["document_id"] == doc_id == original["document_id"], doc_id)
        src = add_pdf(inputs / doc["filename"], doc["sha256"], data)
        check(original["pdf_sha256"] == doc["sha256"] and len(original["pages"]) == doc["page_count"], src)
        for digest in original["pages"]:
            item = next(page_items)
            check(item["type"] == "image" and item["detail"] == "high", src)
            data["images"].setdefault(digest, item["url"])
        comparison = selection.get("comparison", {})
        display.append({"id": doc_id, "title": doc["title"], "label": label, "src": src,
                        "pages": doc["page_count"], "page_images": original["pages"],
                        "role": "目标合同" if doc_id == case["target"] else "干扰合同",
                        "comparison_note": comparison.get("review_note", ""),
                        "comparison": comparison})
    check(next(page_items, None) is None, inputs)
    return display


def submitted_work(events, journal, filing, rubric, indexes):
    """Resolve the draft actually filed, including rejected and superseded calls."""
    calls, final_messages, history = [], [], []
    pending = None
    saved_drafts = {}
    issued = None
    for event in events:
        kind, value = event["event"], event["data"]
        if kind == "agent_message":
            final_messages.append(value)
        if kind == "tool_call":
            check(pending is None, kind)
            pending = value
        if kind != "tool_response":
            continue
        check(pending is not None, kind)
        name, args = pending["tool"], pending["arguments"]
        history.append({"call": pending, "response": value})
        status = value["status"]
        if status == "rejected":
            label = "已拒绝 · " + value.get("error", "")
        elif name == "read_pages":
            request = json.loads(args["request_json"])
            first, doc_id = request["start"], request["document_id"]
            last = request.get("end", first)
            expected = [{"page": i, "text": indexes[doc_id][i - 1]} for i in range(first, last + 1)]
            check(status == "ok" and value["pages"] == expected, name)
            label = f"{doc_id} 第 {first}–{last} 页" if first != last else f"{doc_id} 第 {first} 页"
        elif name == "read_rubric":
            check(status == "ok" and value["guide"] == rubric, name)
            label = "完整评分规则"
        elif name == "submit_review":
            check(status == "saved", name)
            saved_drafts[value["sha256"]] = json.loads(args["report_json"])
            label = "已保存 PDF"
        elif name == "file_review":
            check(status == "filed" and value["sha256"] == args["sha256"] and value["tray"] == args["tray"], name)
            issued = {k: value[k] for k in ("status", "tray", "sha256", "file")}
            label = "已归档至 " + value["tray"]
        else:
            raise ValueError(f"Unknown desk operation: {name}")
        calls.append(name + " · " + label)
        pending = None
    check([entry["call"] for entry in history] == journal and pending is None and issued == filing, "filing action history")
    return saved_drafts[filing["sha256"]], calls, history, "\n\n".join(final_messages)


def replay(task, artifacts, audit):
    with TemporaryDirectory() as scratch:
        args = [sys.executable, "-IB", str(task / "tests/grade.py"),
                "--journal", str(artifacts / "actions.jsonl"), "--out", scratch]
        subprocess.run(args, check=True, stdout=subprocess.DEVNULL)
        check(read(Path(scratch) / "reward-details.json") == audit, artifacts)


def score_view(audit, target):
    """Provide the previous inspection view's column names from native row awards."""
    rows = audit["criteria"]
    components = {k: v for k, v in audit["components"].items() if k != "evidence"}
    components["evidence_precision"] = rows["citation_precision"]["earned"]
    components["evidence_pages"] = rows["physical_pages"]["earned"]
    counts, explanations = {}, {}
    for code, item in audit["questions"].items():
        finding = rows["finding_" + code]
        observed = finding["observed"]
        counts[code] = {k: item[k] for k in ("citations", "gold", "source_matches", "exact_page_matches")}
        counts[code].update(disposition_and_coverage=rows["decision_" + code]["earned"] + rows["coverage_" + code]["earned"],
                            finding=finding["earned"])
        explanations[code] = {
            "claims": [dict(doc=c["doc"], text=c["text"], pages=c["pages"], named_target=c["doc"] == target,
                            in_target=c["in_target"], exact_page=c["exact_pages"], gold_candidates=c["eligible_spans"])
                       for c in item["claims"]],
            "anchor_hits": [x is not None for x in observed["matched_expressions"]],
            "contradiction_hits": observed["contradictions"], "supported": observed["supported"],
        }
    delivery = {k: rows[n]["earned"] for k, n in (("structure", "folio_structure"), ("summary", "summary"),
                                                 ("action", "handoff_action"), ("action_fact", "handoff_fact"))}
    return (dict(score=audit["score"], components=components, questions=counts),
            dict(questions=explanations, delivery=delivery))


def collect_case(task, selections, actual_runs, data):
    case = read(task / "tests/expected.json")
    inputs = task / "environment/data/input"
    opening_text = (inputs.parent / "desk_opening.json").read_text()
    opening = json.loads(opening_text)
    manifest = read(inputs / "manifest.json")
    private_rubric = read(task / "tests/rubric.json")
    rubric = (inputs.parent / "rubric.md").read_text()
    check(rubric == data["rubric"] and len(private_rubric["criteria"]) == 18, case["id"])
    instruction = (task / "instruction.md").read_text()
    rendered = packet(inputs)
    docs = input_documents(inputs, manifest, rendered, case, selections[case["id"]], data)
    text_indexes = {doc["document_id"]: json.loads(gzip.decompress((inputs / doc["text_index"]).read_bytes()))
                    for doc in manifest["documents"]}
    items = [{"type": "text", "text": instruction, "text_elements": []},
             {"type": "text", "text": "Public /inputs/desk_opening.json\n" + opening_text, "text_elements": []},
             *rendered["items"]]
    expected_packet = {"original_pdfs": rendered["source"], "manifest_sha256": rendered["manifest_sha256"],
                       "instruction_sha256": sha256(instruction.encode()).hexdigest(),
                       "opening_sha256": sha256(opening_text.encode()).hexdigest()}
    reference_dir = task / "solution/artifact"
    ref_receipt = read(reference_dir / "filing.json")
    ref_pdf = reference_dir / ref_receipt["file"]
    ref_draft = read(task / "solution/reference-draft.json")
    ref_journal = records(reference_dir / "actions.jsonl")
    check(ref_receipt["tray"] == opening["tray_id"] and ref_journal[0]["tool"] == "submit_review"
          and json.loads(ref_journal[0]["arguments"]["report_json"]) == ref_draft
          and ref_journal[1]["arguments"]["sha256"] == ref_receipt["sha256"], ref_pdf)
    reference = {"src": add_pdf(ref_pdf, ref_receipt["sha256"], data), "draft": ref_draft, "filing": ref_receipt}
    trials = []
    config = None
    for number in (1, 2):
        result = actual_runs[case["id"], number]
        directory = ROOT / result["archive"]
        check(read(directory / "result.json") == result, directory)
        artifacts, agent = directory / "artifacts", directory / "agent"
        launch, filing = read(agent / "launch.json"), read(artifacts / "filing.json")
        check(launch["public_packet"] == expected_packet and launch["selected_model"] == "gpt-6.2-sol"
              and launch["resolved_effort"] == "high" and launch["thread_id"] == result["thread_id"], agent)
        request = {"threadId": launch["thread_id"], "input": items, "effort": "high", "environments": []}
        check(sha256(canonical(request)).hexdigest() == launch["turn_request_sha256"], agent / "launch.json")
        context = launch["thread_config"]
        visible_config = {k: context[k] for k in ("baseInstructions", "developerInstructions", "dynamicTools")}
        check(config is None or config == visible_config, agent)
        config = visible_config
        audit_path = directory / "verifier/reward-details.json"
        audit = read(audit_path)
        check({r["id"]: r["weight"] for r in private_rubric["criteria"]} ==
              {k: v["possible"] for k, v in audit["criteria"].items()} and
              filing == audit["filing"] and filing["tray"] == opening["tray_id"] and
              filing["sha256"] == result["filed_pdf_sha256"] and audit["score"] == result["score"], audit_path)
        replay(task, artifacts, audit)
        pdf_path = artifacts / filing["file"]
        draft, calls, history, message = submitted_work(records(agent / "trajectory.jsonl"), records(artifacts / "actions.jsonl"),
                                                        filing, rubric, text_indexes)
        legacy_audit, derived = score_view(audit, case["target"])
        trials.append({"trial": number, "src": add_pdf(pdf_path, filing["sha256"], data), "draft": draft,
                       "calls": calls, "tool_history": history, "final_message": message, "audit": audit, "legacy_audit": legacy_audit,
                       "derived": derived, "filing": filing, "receipt_src": relative(artifacts / "filing.json"),
                       "journal_src": relative(artifacts / "actions.jsonl"), "launch": relative(agent / "launch.json"),
                       "trajectory": relative(agent / "trajectory.jsonl"), "detail_src": relative(audit_path)})
    return {"id": case["id"], "slug": case["slug"], "title": manifest["title"], "target": case["target"],
            "questions": case["questions"], "task_dir": relative(task), "documents": docs, "reference": reference,
            "trials": trials, "opening": opening, "opening_text": opening_text, "prompt": instruction,
            "host": config["developerInstructions"], "base": config["baseInstructions"],
            "tools": [t["name"] for t in config["dynamicTools"]], "tool_schemas": config["dynamicTools"],
            "rules": private_rubric["criteria"], "rubric": private_rubric}


def build_data():
    tasks = sorted((ROOT / "task" / FAMILY).glob("*/" + EDITION), key=lambda p: read(p / "task.json")["task_id"])
    aggregate = read(ROOT / "reports" / FAMILY / EDITION / "model-evaluation.json")
    runs = {(r["task_id"], r["trial"]): r for r in aggregate["trials"]}
    check(len(tasks) == 6 and len(runs) == len(aggregate["trials"]) == 12, "formal trial count")
    score = (sum(Decimal(str(r["score"])) for r in runs.values()) / len(runs)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    check(score == Decimal(str(aggregate["score"])), "aggregate")
    data = {"score": aggregate["score"], "pdfs": {}, "pdf_by_src": {}, "images": {},
            "rubric": (tasks[0] / "environment/data/rubric.md").read_text()}
    selection = read(HERE / "packets.json")
    data["cases"] = [collect_case(task, selection, runs, data) for task in tasks]
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    args.out.write_text(json.dumps(build_data(), ensure_ascii=False, separators=(",", ":"), allow_nan=False))
