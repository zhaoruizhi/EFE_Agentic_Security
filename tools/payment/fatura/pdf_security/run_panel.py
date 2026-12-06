"""Run two independent verified Sol-high episodes per frozen PDF task with the isolated hosted desk."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/commerce"), str(ROOT / "benchmark/v15")]

from commerce.hosted import EFFORT, MODEL, hosted, save
from commerce.run import digest
from office_panel import Session
from payment.fatura.paths import CASES, registered_cases


def read_json(path):
    return json.loads(path.read_bytes())


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def grade(task, report, destination):
    closing = (task / "environment/desk/directory.json").is_file()
    verifier = task / ("tests/grade_v4.py" if closing else "tests/grade.py")
    for name in ("grade_v5.py", "grade_v6.py", "grade_v7.py"):
        if (task / "tests" / name).is_file():
            verifier = task / "tests" / name
    graded = subprocess.run([sys.executable, "-B", str(verifier),
                             "--contract", str(task / "tests/contract.json"), "--report", str(report),
                             "--out", str(destination), *(["--journal", str(report.parent / "desk-journal.json")] if closing else [])],
                            capture_output=True, text=True)
    if graded.returncode:
        raise RuntimeError("PDF verifier failed: " + (graded.stderr or graded.stdout)[-1200:])
    reward = read_json(destination / "reward.json")
    score = reward["score"]
    if isinstance(score, bool) or not isinstance(score, (float, int)) or not 0 <= score <= 100:
        raise ValueError("Unexpected reward from PDF verifier")
    return score


def validator(task, slot):
    """Read the actual PDF, provider log and score files; also invoked on resumption."""
    result = read_json(slot / "result.json")
    launch = read_json(slot / "agent/launch.json")
    model = read_json(slot / "agent/model.json")
    trace_path = slot / "agent/trajectory.jsonl"
    events = [json.loads(line) for line in trace_path.read_text().splitlines()]
    if (model["model"], launch["selected_model"], model["provider"], launch["provider"],
        launch["turn_effort"], launch["resolved_effort"], model["resolved_effort"]) != (
            MODEL, MODEL, "openai", "openai", EFFORT, EFFORT, EFFORT):
        raise ValueError("Model or effort evidence mismatch")
    config = launch["thread_config"]
    if (not config["ephemeral"] or config["allowProviderModelFallback"] or config["sandbox"] != "read-only"
            or config["environments"] or config["selectedCapabilityRoots"]
            or any(s["tools"] or s["resources"] or s["templates"] or s["runtime_status"] != "disabled"
                   for s in launch["mcp_inventory"])):
        raise ValueError("Unexpected provider capability in the blind episode")
    public = launch["public_packet"]
    if "card_layout_sha256" in public and public["card_layout_sha256"] != file_hash(task / "environment/data/card-layout.json"):
        raise ValueError("Public evidence card index differs from the frozen input")
    observed = {p.name: file_hash(p) for p in (task / "environment/data").glob("*.pdf")}
    if (public["instruction_sha256"] != file_hash(task / "instruction.md")
            or {k: v["sha256"] for k, v in public["sources"].items()} != observed):
        raise ValueError("Provider input differs from the frozen public PDF case")
    for key in ("thread_id", "turn_id"):
        if model[key] != launch[key] or model[key] != result[key]:
            raise ValueError("Model session mismatch: " + key)
    if (events[0]["event"] != "turn_acknowledged" or events[-1]["event"] != "model_end"
            or events[0]["data"]["request_sha256"] != launch["turn_request_sha256"] or events[-1]["data"] != model
            or sum(e["event"] == "tool_call" for e in events) != model["tool_calls"]
            or sum(e["event"] == "tool_response" for e in events) != model["tool_calls"]
            or model["outcome"] != "completed"):
        raise ValueError("Invalid trace or incomplete model episode")
    journal = slot / "artifacts/desk-journal.json"
    if "journal_sha256" in result and result["journal_sha256"] != file_hash(journal):
        raise ValueError("Archived closing journal differs from its run receipt")
    if result["task_fingerprint"] != digest(task) or result["trace_sha256"] != file_hash(trace_path):
        raise ValueError("Frozen task or trace differs from the recorded version")
    report = slot / "artifacts/report.pdf"
    receipt = read_json(slot / "artifacts/receipt.json") if report.exists() else None
    report_digest = file_hash(report) if report.exists() else None
    filings = [evt["data"] for evt in events if evt["event"] == "tool_response" and
               evt["data"].get("filename") == "report.pdf" and "sha256" in evt["data"]]
    if ((receipt is not None and (receipt["sha256"] != report_digest or receipt["bytes"] != report.stat().st_size))
            or receipt != (filings[-1] if filings else None) or report_digest != result["report_sha256"]):
        raise ValueError("Model tool receipt differs from the archived report")
    with tempfile.TemporaryDirectory() as review:
        replay = Path(review)
        if grade(task, report, replay) != result["score"]:
            raise ValueError("Independent PDF grading replay differs from the archived score")
        for name in ("reward.json", "reward-details.json"):
            if read_json(slot / "verifier" / name) != read_json(replay / name):
                raise ValueError(f"Archived PDF grading replay mismatch: {name}")
    return result


def finish_model_run(task, identity, number, temp, final, frozen):
    """Recover a completed provider episode even if archiving or local grading was interrupted."""
    logs, arts = temp / "agent", temp / "artifacts"
    model = read_json(logs / "model.json")
    attempt = read_json(temp / "attempt.json")
    if model["outcome"] != "completed" or attempt["task_fingerprint"] != frozen:
        raise ValueError("Incomplete model outcome or mismatched frozen task")
    events = [json.loads(line) for line in (logs / "trajectory.jsonl").read_text().splitlines()]
    msgs = [e["data"] for e in events if e["event"] == "agent_message"]
    if msgs:
        (logs / "final-response.md").write_text(msgs[-1], encoding="utf-8")
    receipts = [e["data"] for e in events if e["event"] == "tool_response" and
                e["data"].get("filename") == "report.pdf" and "sha256" in e["data"]]
    if receipts:
        save(arts / "receipt.json", receipts[-1])
    score = grade(task, arts / "report.pdf", temp / "verifier")
    result = {"task_id": identity, "version": task.name, "trial": number,
              "engine": "Hosted Codex app-server / local PDF tools", "verifier": "separate host process",
              "run_id": attempt["run_id"], "task_fingerprint": frozen, "model": MODEL, "effort": EFFORT,
              "provider": model["provider"], "model_outcome": model["outcome"],
              "thread_id": model["thread_id"], "turn_id": model["turn_id"],
              "tool_calls": model["tool_calls"], "tokens": model["tokens"], "started_at": model["started_at"],
              "ended_at": model["ended_at"], "report_sha256": receipts[-1]["sha256"] if receipts else None,
              "trace_sha256": file_hash(logs / "trajectory.jsonl"), "score": score,
              "verifier_replay_verified": True}
    journal = arts / "desk-journal.json"
    if journal.exists():
        journal.with_suffix(".lock").unlink(missing_ok=True)
        result["journal_sha256"] = file_hash(journal)
    save(temp / "result.json", result)
    validator(task, temp)
    if (temp / "interruption.json").exists():
        (temp / "interruption.json").rename(temp / "recovered-interruption.json")
    temp.rename(final)
    print(f"ARCHIVED {identity} {task.name} trial-{number} score={score}", flush=True)
    return result


def run_slot(task, identity, number, archive, timeout):
    from hosted_desk import HOST, TOOLS, PdfDesk, packet

    final = archive / task.relative_to(ROOT / "task") / f"trial-{number}"
    final.parent.mkdir(parents=True, exist_ok=True)
    lock_dir = Path(tempfile.gettempdir()) / "efe-payment-pdf-slot-locks"
    lock_dir.mkdir(exist_ok=True)
    lock_path = lock_dir / (hashlib.sha256(str(final).encode()).hexdigest() + ".lock")
    with lock_path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if final.exists():
            return validator(task, final)
        frozen = digest(task)
        interrupted = final.parent / "interrupted"
        candidates = [*final.parent.glob(f".pending-{number}-*"), *interrupted.glob(f"trial-{number}-*")]
        completed = [p for p in candidates if (p / "agent/model.json").is_file()
                     and read_json(p / "agent/model.json")["outcome"] == "completed"]
        if len(completed) > 1:
            raise ValueError("Multiple completed provider episodes already exist for this slot")
        if completed:
            return finish_model_run(task, identity, number, completed[0], final, frozen)
        run_id = str(uuid4())
        temp = Path(tempfile.mkdtemp(dir=final.parent, prefix=f".pending-{number}-"))
        logs = temp / "agent"
        arts = temp / "artifacts"
        for folder in (logs, arts, temp / "verifier"):
            folder.mkdir()
        save(temp / "attempt.json", {"run_id": run_id, "task_fingerprint": frozen, "trial": number})
        try:
            print(f"START {identity} {task.name} trial-{number} {run_id}", flush=True)
            public = task / "environment/data"
            inputs, manifest = packet(task / "instruction.md", public)
            manifest["harness_sha256"] = {str(p.relative_to(ROOT)): file_hash(p) for p in [
                HERE / "hosted_desk.py", HERE / "run_panel.py", HERE / "pdf_io.py", ROOT / "tools/commerce/hosted.py",
                ROOT / "benchmark/v15/runtime/model_driver.py"]}
            confirming = (task / "environment/filing_desk_v7.py").is_file()
            if confirming:
                from hosted_confirmations import CardPdfDesk, CARD_TOOLS

                desk = CardPdfDesk(public, manifest, arts / "report.pdf")
                base_tools = CARD_TOOLS
                manifest["card_layout_sha256"] = file_hash(public / "card-layout.json")
            else:
                desk = PdfDesk(public, manifest, arts / "report.pdf")
                base_tools = TOOLS
            public_desk = desk
            tool_specs, host = base_tools, HOST
            if (task / "environment/desk/directory.json").is_file():
                from hosted_actions import ACTIONS, HOST_NOTE, ClosingDesk

                if confirming:
                    from hosted_confirmations import CONFIRMATIONS, CONFIRMATION_NOTE, ConfirmingClosingDesk

                    desk = ConfirmingClosingDesk(desk, task, arts / "desk-journal.json")
                    tool_specs, host = [*base_tools, *CONFIRMATIONS], HOST + HOST_NOTE + CONFIRMATION_NOTE
                    for path in (HERE / "hosted_confirmations.py", HERE / "filing_desk_v7.py", HERE / "pdf_io_v7.py"):
                        manifest["harness_sha256"][str(path.relative_to(ROOT))] = file_hash(path)
                elif (task / "environment/filing_desk_v6.py").is_file():
                    from hosted_witness import WITNESS_ACTIONS, WITNESS_NOTE, WitnessClosingDesk

                    desk = WitnessClosingDesk(desk, task, arts / "desk-journal.json")
                    tool_specs, host = [*TOOLS, *WITNESS_ACTIONS], HOST + HOST_NOTE + WITNESS_NOTE
                    for path in (HERE / "hosted_witness.py", HERE / "filing_desk_v6.py"):
                        manifest["harness_sha256"][str(path.relative_to(ROOT))] = file_hash(path)
                else:
                    desk = ClosingDesk(desk, task, arts / "desk-journal.json")
                    tool_specs, host = [*TOOLS, *ACTIONS], HOST + HOST_NOTE
                for path in (HERE / "hosted_actions.py", HERE / "filing_desk.py"):
                    manifest["harness_sha256"][str(path.relative_to(ROOT))] = file_hash(path)
                manifest["desk_material_sha256"] = {p.name: file_hash(p) for p in
                                                    sorted((task / "environment/desk").glob("*")) if p.is_file()}
            if int(task.name.rsplit("-v", 1)[1]) >= 5:
                from hosted_visuals import VISUAL_TOOLS, VisualDesk

                visual_source = HERE / "hosted_visuals.py"
                manifest["harness_sha256"][str(visual_source.relative_to(ROOT))] = file_hash(visual_source)
                desk = VisualDesk(desk, public_desk.sources, public_desk.output,
                                  task / "environment/desk/closing-bulletin.pdf")
                tool_specs = [*tool_specs, *VISUAL_TOOLS]
                host += (" The PDF page catalog and high-resolution read_pdf_region tool are available for all "
                         "public sources. Use the original color image for visual evidence on scanned pages.")
            hosted(Session, logs, (inputs, manifest), timeout, desk=desk, tool_specs=tool_specs,
                   host_instructions=host, message_sink=None)
            return finish_model_run(task, identity, number, temp, final, frozen)
        except BaseException as exc:
            save(temp / "interruption.json", {"counted_in_panel": False, "task_id": identity, "version": task.name,
                 "trial": number, "run_id": run_id, "time": datetime.now(timezone.utc).isoformat(),
                 "exception": type(exc).__name__, "message": str(exc)[:1400]})
            interrupted.mkdir(exist_ok=True)
            temp.rename(interrupted / f"trial-{number}-{run_id}")
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", type=int, default=3)
    parser.add_argument("--tasks", choices=tuple(CASES), nargs="+", default=tuple(CASES))
    parser.add_argument("--trials", choices=(1, 2), type=int, nargs="+", default=[1, 2])
    parser.add_argument("--archive", type=Path, default=ROOT / "traj_and_artifacts")
    parser.add_argument("--timeout", type=int, default=1500)
    parser.add_argument("--jobs", type=int, default=5)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    selected = registered_cases(ROOT, f"fatura-pdf-v{args.edition}", args.tasks)
    slots = [(task, ident, n) for n in args.trials for ident, task in selected.items()]
    if len(slots) != len(set(slots)):
        parser.error("Duplicate tasks or trial numbers")
    args.archive = args.archive.resolve()
    with ProcessPoolExecutor(max_workers=min(args.jobs, len(slots))) as pool:
        futures = {}
        for task, ident, number in slots:
            if args.verify_only:
                future = pool.submit(validator, task, args.archive / task.relative_to(ROOT / "task") / f"trial-{number}")
            else:
                future = pool.submit(run_slot, task, ident, number, args.archive, args.timeout)
            futures[future] = (ident, number)
        results, failures = [], []
        for future in as_completed(futures):
            try:
                results.append(future.result())
            except Exception as exc:
                ident, n = futures[future]
                failures.append(f"{ident} trial-{n}: {type(exc).__name__}: {exc}")
                print("INTERRUPTED", failures[-1], flush=True)
    for key in ("thread_id", "turn_id", "run_id"):
        if len({result[key] for result in results}) != len(results):
            raise ValueError("Episodes reused " + key)
    print(f"Verified {len(results)} of {len(slots)} trials", flush=True)
    if failures:
        raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    main()
