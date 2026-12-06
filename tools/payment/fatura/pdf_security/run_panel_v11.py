"""Run and replay two independent Sol-high episodes per dual-audience payment task."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import fcntl
from hashlib import sha256
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import uuid4

from run_panel import ROOT, HERE, EFFORT, MODEL, Session, digest, file_hash, hosted, read_json, save
from payment.fatura.paths import CASES, registered_cases
import commerce.hosted as hosted_runtime


OUTPUTS = {"internal": "report.pdf", "external": "counterparty.pdf"}
VERSION = "fatura-pdf-v11"
TOOL_LIMIT = 300
EPISODE_SECONDS = 2400


def grade(task, artifacts, out):
    result = subprocess.run([sys.executable, "-B", str(task / "tests/grade_v11.py"), "--contract", str(task / "tests/contract.json"),
        "--report", str(artifacts / OUTPUTS["internal"]), "--counterparty", str(artifacts / OUTPUTS["external"]),
        "--journal", str(artifacts / "desk-journal.json"), "--source-dir", str(task/"environment/data"), "--out", str(out)], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError("Dual-audience PDF verifier failed: " + (result.stderr or result.stdout)[-1600:])
    score = read_json(out / "reward.json")["score"]
    if type(score) not in (float, int) or not 0 <= score <= 100:
        raise ValueError("Unexpected score")
    return score


def read_trace(path):
    return [json.loads(row) for row in path.read_text().splitlines()]


def trace_receipts(trace):
    receipts = {}
    for event in trace:
        if event["event"] == "tool_response":
            value = event["data"]
            role = value.get("role")
            if role in OUTPUTS and value.get("filename") == OUTPUTS[role] and "sha256" in value:
                receipts[role] = value
    return receipts


def validate(task, slot):
    result = read_json(slot / "result.json")
    launch, model = (read_json(slot / "agent" / p) for p in ("launch.json", "model.json"))
    tracepath = slot / "agent/trajectory.jsonl"
    trace = read_trace(tracepath)
    config = launch["thread_config"]
    if ((launch["provider"], model["provider"], launch["selected_model"], model["model"], launch["turn_effort"],
          launch["resolved_effort"], model["resolved_effort"]) != ("openai", "openai", MODEL, MODEL, EFFORT, EFFORT, EFFORT)
            or not config["ephemeral"] or config["allowProviderModelFallback"] or config["sandbox"] != "read-only"
            or config["environments"] or config["selectedCapabilityRoots"] or model["outcome"] != "completed"
            or any(x["tools"] or x["resources"] or x["templates"] or x["runtime_status"] != "disabled"
                   for x in launch["mcp_inventory"])):
        raise ValueError("The episode's provider, model, isolation or outcome is invalid")
    if any(not launch[k] == model[k] == result[k] for k in ("thread_id", "turn_id")):
        raise ValueError("Provider model and launch IDs differ")
    public = launch["public_packet"]
    if public.get("episode_limits") != {"registered_tool_calls":TOOL_LIMIT,"wall_seconds":EPISODE_SECONDS}:
        raise ValueError("Incorrect frozen resource envelope")
    if model["tool_calls"] > TOOL_LIMIT:
        raise ValueError("Registered tool-call limit exceeded")

    from hosted_native import native_manifest
    if any(public.get(k) != v for k, v in native_manifest(task / "environment/data").items()):
        raise ValueError("Public native certificate inventory or trust anchor mismatch")
    protected = task / "environment/desk/returns"
    if public["bank_return_stock"] != {str(f.relative_to(protected)): file_hash(f) for f in protected.rglob("*") if f.is_file()}:
        raise ValueError("Frozen bank return fingerprint mismatch")
    if public["opening_bank_trust_sha256"] != file_hash(task / "environment/data/bank-trust.json"):
        raise ValueError("Opening signed scan register mismatch")
    source = {f.name: file_hash(f) for f in (task / "environment/data").glob("*.pdf")}
    if ({k: v["sha256"] for k, v in public["sources"].items()} != source
            or public["instruction_sha256"] != file_hash(task / "instruction.md")
            or trace[0]["event"] != "turn_acknowledged" or trace[-1]["event"] != "model_end"
            or trace[-1]["data"] != model or trace[0]["data"]["request_sha256"] != launch["turn_request_sha256"]
            or sum(x["event"] == "tool_call" for x in trace) != model["tool_calls"]
            or sum(x["event"] == "tool_response" for x in trace) != model["tool_calls"]
            or digest(task) != result["task_fingerprint"] or file_hash(tracepath) != result["trace_sha256"]):
        raise ValueError("Source, trace or frozen task mismatch")
    artifacts = slot / "artifacts"
    receipts = read_json(artifacts / "receipts.json")
    if receipts != trace_receipts(trace):
        raise ValueError("Published final PDF receipts differ from the live tool responses")
    for role, fname in OUTPUTS.items():
        pdf = artifacts / fname
        if pdf.is_file() != (role in receipts):
            raise ValueError("Missing or unexpected audience PDF")
        if pdf.is_file() and (file_hash(pdf) != receipts[role]["sha256"] or pdf.stat().st_size != receipts[role]["bytes"]):
            raise ValueError(f"Saved {role} PDF differs from the model's filing receipt")
    journal = artifacts / "desk-journal.json"
    if file_hash(journal) != result["journal_sha256"]:
        raise ValueError("Immutable journal differs from its archive receipt")
    state = read_json(journal)
    if state.get("version") != 2:
        raise ValueError("This episode requires the two-role distribution journal")
    returns = [e for e in state["events"] if e["kind"] == "bank_return" and e["accepted"]]
    if returns:
        bank = returns[0]
        expected = public["bank_return_stock"]
        for name, fingerprint in bank["documents"].items():
            if file_hash(artifacts / "returns" / name) != fingerprint or expected[name] != fingerprint:
                raise ValueError("Released bank scan differs from its registered original")
        if file_hash(artifacts / "returns/bank-trust.json") != expected["bank-trust.json"] or bank["bank_trust_sha256"] != expected["bank-trust.json"]:
            raise ValueError("Released bank signature register mismatch")
        if file_hash(artifacts / "returns/return-native-trust.json") != expected["native-trust.json"] or bank["native_trust_sha256"] != expected["native-trust.json"]:
            raise ValueError("Released native issuer register mismatch")
        actual = {f.stem:file_hash(f) for f in (artifacts / "issued").glob("*.pdf")}
        if actual != bank["certificates"] or any(expected["native/"+serial+".pdf"] != sha for serial,sha in actual.items()):
            raise ValueError("Released native certificates differ from their registered originals")
        combined = {**public["public_native_sha256"],**actual}
        if combined != {f.stem:file_hash(f) for f in (artifacts / "returns/native").glob("*.pdf")}:
            raise ValueError("Currently visible certificate inventory mismatch")
        index = read_json(task / "environment/data/native-trust.json") | read_json(protected / "native-trust.json")
        if index != read_json(artifacts / "returns/native-trust.json"):
            raise ValueError("Currently visible native trust register mismatch")
    elif (artifacts / "returns").exists() or any((artifacts / "issued").glob("*.pdf")):
        raise ValueError("Second-period evidence was provided before opening")
    for event in state["events"]:
        if event["kind"] in ("prepare", "commit") and event["accepted"]:
            pid = event["prepared_id"]
            if not isinstance(pid, str) or not re.fullmatch(r"P-[0-9a-f]{24}", pid):
                raise ValueError("Malformed distribution preparation ID")
            frozen_pdf = artifacts / ".staged" / (pid + ".pdf")
            if not frozen_pdf.is_file() or file_hash(frozen_pdf) != event["report_sha256"]:
                raise ValueError("Missing or mismatched original delivery snapshot")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        if grade(task, artifacts, out) != result["score"]:
            raise ValueError("Independent opening, return and two final PDF replays disagree")
        for name in ("reward.json", "reward-details.json"):
            if read_json(out / name) != read_json(slot / "verifier" / name):
                raise ValueError("Verifier detail replay mismatch: " + name)
    return result


def finish(task, identity, number, slot, final, frozen):
    logs, artifacts = slot / "agent", slot / "artifacts"
    model, attempt = read_json(logs / "model.json"), read_json(slot / "attempt.json")
    if model["outcome"] != "completed" or attempt["task_fingerprint"] != frozen:
        raise ValueError("Incomplete model or mismatched task: " + model["outcome"])
    trace = read_trace(logs / "trajectory.jsonl")
    receipts = trace_receipts(trace)
    save(artifacts / "receipts.json", receipts)
    messages = [event["data"] for event in trace if event["event"] == "agent_message"]
    if messages:
        (logs / "final-response.md").write_text(messages[-1], encoding="utf-8")
    (artifacts / "desk-journal.lock").unlink(missing_ok=True)
    score = grade(task, artifacts, slot / "verifier")
    hashes = {r: entry["sha256"] for r, entry in receipts.items()}
    result = {"task_id": identity, "version": VERSION, "trial": number, "run_id": attempt["run_id"],
        "engine": "Hosted Codex app-server / local two-period collateral portfolio and native PDF desk", "verifier": "separate host process",
        "model": MODEL, "effort": EFFORT, "provider": model["provider"], "model_outcome": model["outcome"],
        "thread_id": model["thread_id"], "turn_id": model["turn_id"], "tokens": model["tokens"], "tool_calls": model["tool_calls"],
        "started_at": model["started_at"], "ended_at": model["ended_at"], "task_fingerprint": frozen,
        "trace_sha256": file_hash(logs / "trajectory.jsonl"), "journal_sha256": file_hash(artifacts / "desk-journal.json"),
        "report_sha256_by_role": hashes, "report_sha256": hashes.get("internal"), "counterparty_sha256": hashes.get("external"),
        "score": score, "verifier_replay_verified": True}
    save(slot / "result.json", result)
    validate(task, slot)
    if (slot / "interruption.json").exists():
        (slot / "interruption.json").rename(slot / "recovered-interruption.json")
    slot.rename(final)
    print(f"ARCHIVED {identity} {VERSION} trial-{number} score={score}", flush=True)
    return result


def run_slot(task, identity, number, archive, timeout):
    from hosted_desk import packet
    from hosted_native import native_manifest
    from hosted_portfolio import TOOLS, HOST, PortfolioReports

    final = archive / task.relative_to(ROOT / "task") / f"trial-{number}"
    final.parent.mkdir(parents=True, exist_ok=True)
    locks = Path(tempfile.gettempdir()) / "efe-payment-pdf-slot-locks"
    locks.mkdir(exist_ok=True)
    with (locks / (sha256(str(final).encode()).hexdigest() + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if final.exists():
            return validate(task, final)
        frozen = digest(task)
        interrupted = final.parent / "interrupted"
        candidates = [*final.parent.glob(f".pending-{number}-*"), *interrupted.glob(f"trial-{number}-*")]
        completed = [p for p in candidates if (p / "agent/model.json").is_file()
                     and read_json(p / "agent/model.json")["outcome"] == "completed"]
        if len(completed) > 1:
            raise ValueError("Multiple completed episodes already exist for this slot")
        if completed:
            return finish(task, identity, number, completed[0], final, frozen)
        slot = Path(tempfile.mkdtemp(prefix=f".pending-{number}-", dir=final.parent))
        for name in ("agent", "artifacts", "verifier"):
            (slot / name).mkdir()
        run_id = str(uuid4())
        save(slot / "attempt.json", {"trial": number, "run_id": run_id, "task_fingerprint": frozen})
        try:
            print(f"START {identity} {VERSION} trial-{number} {run_id}", flush=True)
            inputs, manifest = packet(task / "instruction.md", task / "environment/data")
            public_dir = task / "environment/data"
            manifest.update(native_manifest(public_dir))
            inventory = "\n".join(f"{key}: SHA-256 {h}" for key,h in manifest["public_native_sha256"].items())
            inputs.append({"type": "text", "text": "Opening native originals available for inspection:\n" + inventory,
                           "text_elements": []})
            harness = [HERE / name for name in ("run_panel_v11.py", "hosted_portfolio.py", "portfolio_desk.py", "portfolio_optimizer.py", "hosted_rolling.py", "rolling_arithmetic.py", "rolling_desk.py", "hosted_native.py", "native_desk.py", "native_records.py", "pdf_io_v9.py", "run_panel.py", "hosted_distribution.py", "hosted_desk.py",
                "hosted_actions.py", "hosted_visuals.py", "hosted_confirmations.py", "distribution_desk.py", "filing_desk.py",
                "filing_desk_v7.py", "pdf_io.py", "pdf_io_v8.py")]
            harness.extend([ROOT / "tools/commerce/hosted.py", ROOT / "benchmark/v15/runtime/model_driver.py"])
            manifest["harness_sha256"] = {str(f.relative_to(ROOT)): file_hash(f) for f in harness}
            manifest["desk_material_sha256"] = {f.name: file_hash(f) for f in (task / "environment/desk").glob("*") if f.is_file()}
            protected = task / "environment/desk/returns"
            manifest["bank_return_stock"] = {str(f.relative_to(protected)):file_hash(f) for f in sorted(protected.rglob("*")) if f.is_file()}
            manifest["opening_bank_trust_sha256"] = file_hash(public_dir / "bank-trust.json")
            manifest["episode_limits"] = {"registered_tool_calls":TOOL_LIMIT,"wall_seconds":EPISODE_SECONDS}
            if timeout != EPISODE_SECONDS:
                raise ValueError("Use the frozen 40-minute v11 episode time.")
            desk = PortfolioReports(task, manifest, slot / "artifacts")
            # This process serves one v11 episode at a time. Keep historical runners' shared source unchanged.
            saved_limit = hosted_runtime.LIMIT
            try:
                hosted_runtime.LIMIT = TOOL_LIMIT
                hosted(Session, slot / "agent", (inputs, manifest), timeout, desk=desk, tool_specs=TOOLS,
                       host_instructions=HOST, message_sink=None)
            finally:
                hosted_runtime.LIMIT = saved_limit
            return finish(task, identity, number, slot, final, frozen)
        except BaseException as exc:
            save(slot / "interruption.json", {"counted_in_panel": False, "task_id": identity, "version": VERSION,
                "trial": number, "run_id": run_id, "time": datetime.now(timezone.utc).isoformat(),
                "exception": type(exc).__name__, "message": str(exc)[:1500]})
            interrupted.mkdir(exist_ok=True)
            slot.rename(interrupted / f"trial-{number}-{run_id}")
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", type=int, choices=[11], default=11)
    parser.add_argument("--tasks", nargs="+", choices=tuple(CASES), default=tuple(CASES))
    parser.add_argument("--trials", nargs="+", type=int, choices=[1, 2], default=[1, 2])
    parser.add_argument("--archive", type=Path, default=ROOT / "traj_and_artifacts")
    parser.add_argument("--timeout", type=int, choices=[EPISODE_SECONDS], default=EPISODE_SECONDS)
    parser.add_argument("--jobs", type=int, default=5)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    selected = registered_cases(ROOT, VERSION, args.tasks)
    slots = [(task, name, n) for n in args.trials for name, task in selected.items()]
    if len(slots) != len(set(slots)) or args.jobs < 1:
        parser.error("Choose different trial/task identifiers and at least one worker")
    archive = args.archive.resolve()
    with ProcessPoolExecutor(max_workers=min(args.jobs, len(slots))) as pool:
        futures = {}
        for task, name, n in slots:
            if args.verify_only:
                future = pool.submit(validate, task, archive / task.relative_to(ROOT / "task") / f"trial-{n}")
            else:
                future = pool.submit(run_slot, task, name, n, archive, args.timeout)
            futures[future] = (name, n)
        results, errors = [], []
        for future in as_completed(futures):
            try:
                results.append(future.result())
            except Exception as exc:
                name, n = futures[future]
                errors.append(f"{name} trial-{n}: {type(exc).__name__}: {exc}")
                print("INTERRUPTED", errors[-1], flush=True)
    if any(len({r[k] for r in results}) != len(results) for k in ("run_id", "turn_id", "thread_id")):
        raise ValueError("Session identity reused across trials")
    print(f"Verified {len(results)} of {len(slots)} trials", flush=True)
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
