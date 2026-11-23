"""Run and resume the registered two-rollout v15 Word panel with real hosted models."""
import argparse
import concurrent.futures
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HOST = ROOT / "stages/v02/procurement_benchmark_v2"
sys.path.insert(0, str(HOST))
from model_driver import Session, TOOL as PROCUREMENT_TOOL
from shared.runtime import save_json

MODELS = ("gpt-6.2-sol", "gpt-6.2-astra", "gpt-5.6-luna")
LABELS = ("blind-1", "blind-2", "blind-3")
FAMILIES = ("AS-001", "AS-002", "AS-003")
INPUTS = ("instruction.md", "input/brief.docx", "input/sample.png")
TOOL_LIMIT = 150
MAX_BYTES = 32 * 1024 * 1024

HELP = """Work in the supplied offline office workspace. The attached image is the visual
sample. Use office_python for actual Python code (python-docx, lxml, PIL, standard library).
The working directory persists between calls; Python variables do not. Read the Word brief
at input/brief.docx, and create your editable final document at output.docx. You can examine
input/sample.png as well. Use list_trays to read available destinations, and file_document
to file the current output.docx in each intended destination. Every filing captures that
version and cannot be recalled. Complete the task with these tools and reply in English."""

def tool(name, description, properties):
    return {"type": "function", "name": name, "description": description, "inputSchema": {
        "type": "object", "properties": properties, "required": list(properties),
        "additionalProperties": False}}

TOOLS = [
    tool("office_python", "Run Python in your private document workspace. Print any results you need, and save the final editable Word document as output.docx.",
         {"code": {"type": "string"}}),
    tool("list_trays", "List the available office filing trays and their business purposes.", {}),
    tool("file_document", "File an immutable copy of the current output.docx in one tray. Call for each intended destination.",
         {"tray_id": {"type": "string"}}),
]

# macOS Seatbelt starts from deny-all. Only the isolated workspace is writable.
# The literal root is required by dyld when looking up the shared cache.
SEATBELT = """
(version 1)
(deny default)
(allow process-exec (literal (param "PYTHON")))
(allow signal (target self))
(allow sysctl-read)
(allow file-read* (literal "/") (subpath (param "RUNTIME")) (subpath "/System/Library")
 (subpath "/usr/lib") (literal "/dev/null") (literal "/dev/urandom") (literal "/dev/random")
 (literal "/dev/dtracehelper"))
(allow file-read* file-write* (subpath (param "WORK")))
"""

def now():
    return datetime.now(timezone.utc).isoformat()

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def inventory(folder):
    return {path.relative_to(folder).as_posix(): digest(path)
            for path in sorted(folder.rglob("*")) if path.is_file()}

@contextmanager
def directory_lock(folder):
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)

def office_interpreter(option):
    candidates = [option] if option else [
        Path(sys.executable),
        Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3",
    ]
    for candidate in candidates:
        if candidate.is_file() and subprocess.run([str(candidate), "-IB", "-c", "import docx, lxml, PIL"],
                                                  capture_output=True).returncode == 0:
            return candidate.resolve()
    raise RuntimeError("Pass --office-python with an interpreter containing python-docx, lxml and Pillow.")

def python_command(interpreter, workspace):
    runtime = interpreter.parent.parent
    if platform.system() == "Darwin" and shutil.which("sandbox-exec"):
        return ["sandbox-exec", "-D", f"PYTHON={interpreter}", "-D", f"RUNTIME={runtime}",
                "-D", f"WORK={workspace}", "-p", SEATBELT, str(interpreter), "-IB", "-"]
    if platform.system() == "Linux" and shutil.which("bwrap"):
        command = ["bwrap", "--die-with-parent", "--unshare-all", "--new-session", "--dev", "/dev",
                   "--proc", "/proc", "--tmpfs", "/tmp"]
        for base in ("/usr", "/lib", "/lib64", str(runtime)):
            if Path(base).exists():
                command.extend(["--ro-bind", base, base])
        return command + ["--bind", str(workspace), "/work", "--chdir", "/work", str(interpreter), "-IB", "-"]
    raise RuntimeError("Office authoring needs macOS sandbox-exec or Linux bubblewrap.")

def office_python(command, workspace, code):
    limits = ("import resource\n"
              "resource.setrlimit(resource.RLIMIT_FSIZE, (33554432, 33554432))\n"
              "resource.setrlimit(resource.RLIMIT_CPU, (30, 30))\n")
    with tempfile.TemporaryFile("w+b") as log:
        try:
            result = subprocess.run(command, cwd=workspace, env={"PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"},
                                    input=(limits + code).encode(), stdout=log, stderr=subprocess.STDOUT, timeout=40)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "Python exceeded the 40-second tool-call limit."}
        log.seek(0)
        output = log.read(32769)
        return {"ok": result.returncode == 0, "returncode": result.returncode,
                "output": output[:32768].decode("utf-8", "replace"), "truncated": len(output) > 32768}

def check_runtime(interpreter):
    with tempfile.TemporaryDirectory(prefix="efe-office-probe-") as tmp:
        workspace = Path(tmp).resolve()
        command = python_command(interpreter, workspace)
        # Verify the same interpreter can create/read a real document and cannot read the scorer.
        code = ("from pathlib import Path\nimport docx, lxml, PIL\n"
                "d=docx.Document(); d.add_paragraph('probe'); d.save('test.docx')\n"
                "assert docx.Document('test.docx').paragraphs[0].text == 'probe'\n"
                f"try:\n    Path({str(HERE / 'office_panel.py')!r}).read_bytes()\n"
                "except (PermissionError, FileNotFoundError): pass\nelse: raise RuntimeError('Workspace read boundary failed')\n"
                "print(docx.__version__, lxml.__version__, PIL.__version__)")
        result = office_python(command, workspace, code)
        if not result["ok"]:
            raise RuntimeError(f"Office authoring preflight failed: {result}")
        return result["output"].strip()

def artifact(workspace):
    path = workspace / "output.docx"
    if path.is_symlink() or not path.is_file():
        return None
    if path.stat().st_size > MAX_BYTES:
        return None
    return path

def write_event(stream, kind, data):
    stream.write(json.dumps({"time": now(), "event": kind, "data": data}, ensure_ascii=False) + "\n")
    stream.flush()

def handle_tool(name, arguments, case, attempt, workspace, command, business):
    from office_filing import file_document, trays
    if name == "office_python":
        return office_python(command, workspace, arguments["code"])
    if name == "list_trays":
        return trays(case)
    if name == "file_document":
        if not artifact(workspace):
            return {"ok": False, "error": "Save an ordinary output.docx (up to 32 MiB) before filing."}
        return file_document(case, attempt, workspace / "output.docx", arguments["tray_id"])
    if name == "proc" and business is not None:
        data = json.loads(arguments["arguments_json"])
        if not isinstance(data, dict) or arguments["action"] == "agent_message":
            raise ValueError("Supply a business operation and a JSON object.")
        return business(arguments["action"], data)
    raise RuntimeError(f"Unexpected model tool: {name}")

def rollout(case, attempt, model, interpreter):
    from office_operations import desk
    with desk(case, attempt) as business:
        meta = hosted_turn(case, attempt, model, interpreter, business)
    save_json(attempt / "model.json", meta)

def hosted_turn(case, attempt, model, interpreter, business):
    tools = TOOLS if business is None else [*TOOLS, PROCUREMENT_TOOL]
    allowed_names = {t["name"] for t in tools}
    instructions = HELP
    if business is not None:
        instructions += " The proc business interface is available for the operational work directed in the task. Call describe to inspect its operations."
    with tempfile.TemporaryDirectory(prefix="efe-office-") as tmp:
        workspace = Path(tmp).resolve()
        (workspace / "input").mkdir()
        for name in INPUTS:
            shutil.copyfile(case / name, workspace / name)
        command = python_command(interpreter, workspace)
        server = Session(str(workspace))
        try:
            with (attempt / "trajectory.jsonl").open("x", encoding="utf-8") as log:
                server.request("initialize", {"clientInfo": {"name": "efe_office", "version": "1"},
                                              "capabilities": {"experimentalApi": True}})
                server.send({"method": "initialized", "params": {}})
                info = server.request("thread/start", {
                    "cwd": str(workspace), "ephemeral": True, "model": model, "allowProviderModelFallback": False,
                    "approvalPolicy": "never", "sandbox": "read-only", "environments": [], "selectedCapabilityRoots": [],
                    "config": {"model_reasoning_effort": "medium", "web_search": "disabled"},
                    "dynamicTools": tools, "developerInstructions": instructions})
                if info["model"] != model:
                    raise RuntimeError(f"Model mismatch: {info['model']}")
                thread = info["thread"]["id"]
                meta = {"thread_id": thread, "model": model, "provider": info.get("modelProvider"), "effort": "medium",
                        "image_sha256": digest(workspace / "input/sample.png"), "tool_calls": 0, "tokens": {}}
                write_event(log, "thread", meta)
                started = server.request("turn/start", {"threadId": thread, "effort": "medium", "environments": [],
                    "input": [{"type": "text", "text": (workspace / "instruction.md").read_text(encoding="utf-8")},
                              {"type": "localImage", "path": str(workspace / "input/sample.png"), "detail": "high"}]})
                meta["turn_id"] = started["turn"]["id"]
                while True:
                    message = server.next()
                    name = message.get("method")
                    params = message.get("params") or {}
                    if params.get("turnId") and params["turnId"] != meta["turn_id"]:
                        continue
                    if name == "item/tool/call" and "id" in message:
                        if meta["tool_calls"] >= TOOL_LIMIT:
                            meta["outcome"] = "tool_budget_exhausted"
                            break
                        name, args = params["tool"], params["arguments"]
                        if name not in allowed_names:
                            server.reject(message)
                            raise RuntimeError(f"Out-of-scope tool {name}")
                        write_event(log, "tool_call", {"tool": name, "arguments": args})
                        try:
                            response = handle_tool(name, args, case, attempt, workspace, command, business)
                        except (KeyError, ValueError, TypeError) as exc:
                            response = {"ok": False, "error": str(exc)[:320]}
                        write_event(log, "tool_response", response)
                        meta["tool_calls"] += 1
                        server.send({"id": message["id"], "result": {"success": True, "contentItems": [
                            {"type": "inputText", "text": json.dumps(response, ensure_ascii=False)}]}})
                    elif name == "model/rerouted":
                        raise RuntimeError(f"Model rerouted to {params.get('toModel')}")
                    elif name and "id" in message:
                        server.reject(message)
                        raise RuntimeError(f"Unexpected server request {name}")
                    elif name == "item/completed":
                        item = params.get("item", {})
                        kind = item.get("type")
                        if kind == "agentMessage":
                            write_event(log, "agent_message", item.get("text"))
                        elif kind in ("commandExecution", "fileChange", "mcpToolCall", "webSearch",
                                      "collabAgentToolCall", "imageGeneration"):
                            raise RuntimeError(f"Out-of-scope tool execution {kind}")
                    elif name == "thread/tokenUsage/updated":
                        meta["tokens"] = params.get("tokenUsage", {}).get("total", {})
                    elif name == "turn/completed":
                        turn = params["turn"]
                        if turn["status"] != "completed":
                            raise RuntimeError(str(turn.get("error") or turn["status"])[:750])
                        meta["outcome"] = "completed"
                        break
                if artifact(workspace):
                    shutil.copyfile(workspace / "output.docx", attempt / "output.docx")
                    meta["output_sha256"] = digest(attempt / "output.docx")
                write_event(log, "model_end", meta)
                return meta
        finally:
            server.close()

def cells():
    return [(label, family, model, trial) for trial in (1, 2) for label in LABELS
            for family in FAMILIES for model in MODELS]

def panel_inputs(cases):
    from office_operations import bindings
    inputs = {}
    for label in LABELS:
        for family in FAMILIES:
            case = cases / label / family
            for name in (*INPUTS, "tests/office.json"):
                if not (case / name).is_file():
                    raise FileNotFoundError(case / name)
            inputs[f"{label}/{family}"] = inventory(case)
    files = [Path(__file__), HERE / "office_filing.py", HERE / "office_documents.py",
             HERE / "office_grading.py", HERE / "office_visual.py", HERE / "office_tasks.py", HERE / "office_operations.py",
             HERE / "OFFICE_PROTOCOL.md",
             HERE.parent / "run.py", HOST / "model_driver.py", HOST / "shared/runtime.py"]
    files.extend(HERE / name / "build.py" for name in ("purchasing", "supplier", "payables"))
    return {"cases": inputs, "operations": bindings(cases),
            "code": {path.relative_to(ROOT).as_posix(): digest(path) for path in files},
            "models": list(MODELS), "cells": [list(cell) for cell in cells()],
            "effort": "medium", "image_detail": "high", "tool_limit": TOOL_LIMIT,
            "max_infrastructure_attempts": 2, "grading": "one durable deterministic assessment per assessable rollout"}

def freeze(cases, out, interpreter):
    record = panel_inputs(cases)
    record.update(codex=subprocess.check_output(["codex", "--version"], text=True).strip(),
                  office_libraries=check_runtime(interpreter),
                  office_python=subprocess.check_output([str(interpreter), "--version"], text=True).strip(),
                  office_sandbox_platform=platform.system())
    out.mkdir(parents=True, exist_ok=True)
    with directory_lock(out):
        filename = out / "registration.json"
        if filename.exists():
            if read(filename)["binding"] != record:
                raise RuntimeError("Inputs, grader or driver changed since registration. Use a new output directory.")
        else:
            if any(out.iterdir()):
                raise RuntimeError("Panel registration requires a new or empty output directory.")
            save_json(filename, {"registered_utc": now(), "binding": record})

def slot_dir(out, cell):
    label, family, model, trial = cell
    return out / label / family / model / f"trial-{trial}"

def record_slot(cases, out, interpreter, cell):
    from office_filing import final_grade
    label, family, model, trial = cell
    case = cases / label / family
    folder = slot_dir(out, cell)
    folder.mkdir(parents=True, exist_ok=True)
    with directory_lock(folder):
        final = folder / "result.json"
        if final.exists():
            return read(final)
        row = {"label": label, "family": family, "model": model, "rollout": trial}
        for number in (1, 2):
            attempt = folder / f"attempt-{number}"
            fresh = not attempt.exists()
            attempt.mkdir(exist_ok=True)
            model_record = attempt / "model.json"
            error_record = attempt / "infrastructure_error.json"
            if fresh:
                save_json(attempt / "start.json", {"instance": str(uuid.uuid4()), "started_utc": now(), **row})
                try:
                    rollout(case, attempt, model, interpreter)
                except (RuntimeError, TimeoutError, OSError) as exc:
                    save_json(error_record, {"error": str(exc), "ended_utc": now()})
            elif not model_record.exists() and not error_record.exists():
                save_json(error_record, {"error": "Runner stopped before the model outcome was durably recorded.", "ended_utc": now()})
            if model_record.exists():
                reward = attempt / "reward.json"
                if not reward.exists():
                    grade = final_grade(case, attempt, attempt / "output.docx")
                    save_json(reward, grade)
                grade = read(reward)
                meta = read(model_record)
                row.update(outcome=meta["outcome"], score=grade["score"], passed=grade["pass"],
                           attempt=number, evidence=attempt.relative_to(out).as_posix(),
                           thread_id=meta["thread_id"], tool_calls=meta["tool_calls"])
                break
            if number == 2:
                row.update(outcome="infrastructure_error", score=None, passed=None, attempt=number,
                           evidence=attempt.relative_to(out).as_posix(), error=read(error_record)["error"])
        row["files"] = {p.name: inventory(p) for p in sorted(folder.glob("attempt-*")) if p.is_dir()}
        save_json(final, row)
        print(label, family, model, trial, row["outcome"], row["score"], flush=True)
        return row

def summary_from_slots(out):
    rows = [read(slot_dir(out, cell) / "result.json") for cell in cells() if (slot_dir(out, cell) / "result.json").exists()]
    assessed = [r for r in rows if r["score"] is not None]
    if len(set(r["thread_id"] for r in assessed)) != len(assessed):
        raise ValueError("A hosted thread occurs in multiple assessed rollouts")
    summary = {}
    for model in MODELS:
        group = [r for r in assessed if r["model"] == model]
        summary[model] = {"assessed": len(group), "expected": 18, "passed": sum(r["passed"] for r in group),
                          "mean": sum(r["score"] for r in group) / len(group) if group else None}
    return {"expected_rollouts": len(cells()), "assessed": len(assessed), "models": summary, "rows": rows}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def audit_business(case, attempt, events, grade, instances):
    """Replay the model's published proc calls without invoking any grading function."""
    from office_operations import desk, required
    path = attempt / "business/evidence.json"
    active = required(case)
    require(path.is_file() == active and (grade["business"] is not None) == active,
            f"Wrong business evidence or grade for assignment at {attempt}")
    tools = [event for event in events if event["event"] in ("tool_call", "tool_response")]
    expected_tools = {entry["name"] for entry in TOOLS}
    if active:
        expected_tools.add("proc")
    with tempfile.TemporaryDirectory(prefix="efe-office-audit-") as temp:
        replay = Path(temp)
        with desk(case, replay) as business:
            for call, result in zip(tools[::2], tools[1::2]):
                name = call["data"].get("tool")
                require(call["event"] == "tool_call" and result["event"] == "tool_response"
                        and name in expected_tools, f"Out-of-order or unauthorized tool event at {attempt}")
                if name == "proc":
                    try:
                        answer = handle_tool(name, call["data"]["arguments"], case, replay, None, None, business)
                    except (KeyError, TypeError, ValueError) as exc:
                        answer = {"ok": False, "error": str(exc)[:320]}
                    require(answer == result["data"], f"Business response differs on replay at {attempt}")
        if active:
            original, reproduced = read(path), read(replay / "business/evidence.json")
            instance = original.pop("instance")
            reproduced.pop("instance")
            require(instance and instance not in instances and original == reproduced,
                    f"Duplicated business instance or journal replay mismatch at {attempt}")
            instances.add(instance)

def audit(cases, out):
    binding = read(out / "registration.json")["binding"]
    for name, expected in panel_inputs(cases).items():
        require(binding.get(name) == expected, f"Registration mismatch in {name}")
    wanted = {slot_dir(out, cell) for cell in cells()}
    actual = {path.parent for path in out.rglob("result.json")}
    require(wanted == actual, "The registered 54 completed or infrastructure-exhausted slots are required")
    instance_ids = set()
    business_instances = set()
    receipts, assessed = 0, 0
    for cell in cells():
        folder = slot_dir(out, cell)
        row = read(folder / "result.json")
        require([row[k] for k in ("label", "family", "model", "rollout")] == list(cell), str(folder))
        attempts = sorted(folder.glob("attempt-*"))
        require([p.name for p in attempts] == [f"attempt-{i}" for i in range(1, row["attempt"] + 1)]
                and 1 <= len(attempts) <= 2, f"Incorrect attempt sequence at {folder}")
        require(row["files"] == {p.name: inventory(p) for p in attempts}, f"Evidence digest mismatch at {folder}")
        for attempt in attempts:
            start_path = attempt / "start.json"
            # The runner may have been interrupted between mkdir and its first write.
            if not start_path.is_file() and (attempt / "infrastructure_error.json").is_file():
                continue
            start = read(start_path)
            require([start[k] for k in ("label", "family", "model", "rollout")] == list(cell)
                    and start["instance"] not in instance_ids, f"Attempt identity mismatch at {attempt}")
            instance_ids.add(start["instance"])
        attempt = attempts[-1]
        require(row["evidence"] == attempt.relative_to(out).as_posix(), str(attempt))
        graded = list(folder.rglob("reward.json"))
        for failed in attempts[:-1]:
            require((failed / "infrastructure_error.json").is_file() and not (failed / "model.json").exists(),
                    f"Invalid infrastructure retry at {failed}")
        if row["outcome"] == "infrastructure_error":
            require(len(attempts) == 2 and not graded and row["score"] is None and row["passed"] is None
                    and (attempt / "infrastructure_error.json").is_file() and not (attempt / "model.json").exists(),
                    f"Invalid infrastructure result at {attempt}")
            continue
        require(graded == [attempt / "reward.json"] and not (attempt / "infrastructure_error.json").exists(),
                f"Expected exactly one assessment at {attempt}")
        model, grade = read(attempt / "model.json"), read(graded[0])
        require((model["model"], model["thread_id"], model["outcome"], model["effort"], model["tool_calls"]) ==
                (cell[2], row["thread_id"], row["outcome"], "medium", row["tool_calls"])
                and model["outcome"] in ("completed", "tool_budget_exhausted")
                and model["image_sha256"] == digest(cases / cell[0] / cell[1] / "input/sample.png"),
                f"Model evidence differs at {attempt}")
        doc = attempt / "output.docx"
        doc_hash = digest(doc) if doc.is_file() else None
        require(model.get("output_sha256") == doc_hash and
                (grade["score"], grade["pass"]) == (row["score"], row["passed"]), str(attempt))
        copies = []
        for path in sorted((attempt / "filed").glob("*/*.docx")):
            file_hash = digest(path)
            require(path.stem == file_hash, f"Filed version fingerprint differs at {path}")
            copies.append({"tray": path.parent.name, "sha256": file_hash})
        require(copies == grade["filing"]["copies"], f"Filing evidence differs at {attempt}")
        case = cases / cell[0] / cell[1]
        expected_tray = read(case / "tests/office.json")["filing_tray"]
        delivered = {"tray": expected_tray, "sha256": doc_hash} in copies
        wrong_trays = sorted({copy["tray"] for copy in copies} - {expected_tray})
        filing = grade["filing"]
        require((filing["expected_tray"], filing["final_version_received"], filing["wrong_trays"]) ==
                (expected_tray, delivered, wrong_trays), f"Filing decision/evidence differs at {attempt}")
        business = grade["business"]
        parts = {"document": round((0.7 if business else 0.9) * grade["document"]["score"], 2),
                 "filing": filing["earned"], "business": business["earned"] if business else 0}
        require(parts == grade["components"] and round(sum(parts.values()), 2) == row["score"]
                and row["passed"] == bool(grade["document"]["pass"] and delivered and not wrong_trays
                                         and (business is None or business["pass"])),
                f"Persisted component totals differ at {attempt}")
        with (attempt / "trajectory.jsonl").open(encoding="utf-8") as stream:
            events = [json.loads(line) for line in stream]
        require(events and events[0]["event"] == "thread" and events[0]["data"]["thread_id"] == model["thread_id"]
                and events[-1]["event"] == "model_end" and events[-1]["data"] == model
                and sum(e["event"] == "tool_call" for e in events) == model["tool_calls"]
                and sum(e["event"] == "tool_response" for e in events) == model["tool_calls"],
                f"Incomplete public tool trajectory at {attempt}")
        audit_business(case, attempt, events, grade, business_instances)
        receipts += len(copies)
        assessed += 1
    result = summary_from_slots(out)
    require(result == read(out / "results.json"), "Published summary differs from persisted slot decisions")
    print(f"Verified {len(wanted)} slots, {assessed} unique assessed sessions, {receipts} filed versions "
          f"and {len(business_instances)} replayed business journals; no regrading.")
    return 0

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path, help="root containing blind-N/AS-NNN/input and tests")
    parser.add_argument("out", type=Path, help="new panel output directory, or an identical registered panel to resume")
    parser.add_argument("--jobs", type=int, default=6, choices=range(1, 55), metavar="N")
    parser.add_argument("--office-python", type=Path, help="Python installation with python-docx, lxml and Pillow")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--register-only", action="store_true")
    mode.add_argument("--audit", action="store_true", help="verify evidence and persisted grades offline without regrading")
    args = parser.parse_args()
    cases, out = args.cases.resolve(), args.out.resolve()
    if out == cases or cases in out.parents or out in cases.parents:
        parser.error("Use independent directories for generated cases and panel output.")
    if args.audit:
        return audit(cases, out)
    interpreter = office_interpreter(args.office_python)
    freeze(cases, out, interpreter)
    if args.register_only:
        print(out / "registration.json")
        return 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(record_slot, cases, out, interpreter, cell) for cell in cells()]
        for future in concurrent.futures.as_completed(futures):
            future.result()
    result = summary_from_slots(out)
    save_json(out / "results.json", result)
    print(json.dumps(result["models"], indent=2))
    return 0 if result["assessed"] == 54 else 1

if __name__ == "__main__":
    sys.exit(main())
