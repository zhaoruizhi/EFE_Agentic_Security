"""Audit the archived Commerce batch and replay every trial with its frozen verifier."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from hosted import canonical, discovery_identity, empty_discovery, object_json
from tasks import CASES, FAMILY, ROOT, RICH_INSTANCE, relative


MODEL_EXPECTED = {"model": "gpt-6.2-sol", "provider": "openai", "resolved_effort": "high"}
SLOTS = {"oracle": 5, "model": 2}
SERVICE_JOURNAL = "/var/lib/commerce/session.json"
ANSWER_PATH = "/workspace/output/answer.json"
TOOL_FIELDS = {"desk_action": {"action", "arguments_json"}, "submit_answer": {"answer_json"}}
SHA256 = re.compile(r"[0-9a-f]{64}")


class AuditError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise AuditError(message)


def fields(record, expected, label):
    for key, value in expected.items():
        require(key in record and canonical(record[key]) == canonical(value), f"{label}.{key} differs")


def strict_json(text):
    def unique_pairs(pairs):
        obj = {}
        for key, value in pairs:
            require(key not in obj, f"duplicate JSON property {key!r}")
            obj[key] = value
        return obj

    def nonfinite(value):
        raise AuditError(f"nonfinite JSON number {value}")

    return json.loads(text, object_pairs_hook=unique_pairs, parse_constant=nonfinite)


def read_json(path):
    return strict_json(path.read_text(encoding="utf-8"))


def digest(data):
    return sha256(data).hexdigest()


def timestamp(value):
    return datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)


def task_fingerprint(task):
    result = sha256()
    for path in sorted(task.rglob("*")):
        relative_path = path.relative_to(task)
        if path.is_file() and not any(part.startswith(".") or part == "__pycache__" for part in relative_path.parts):
            result.update(str(relative_path).encode() + b"\0" + sha256(path.read_bytes()).digest())
    return result.hexdigest()


def check_manifest(path, has_answer):
    document = read_json(path)
    entries = document["entries"] if isinstance(document, dict) else document
    for source, kind in [(SERVICE_JOURNAL, "file"), (str(Path(ANSWER_PATH).parent), "directory")]:
        matches = [entry for entry in entries if entry.get("source") == source]
        require(len(matches) == 1, f"Harbor manifest must contain one record for {source}")
        allowed = {"ok", "empty"} if kind == "directory" and not has_answer else {"ok"}
        row = matches[0]
        require(row.get("type") == kind and row.get("status") in allowed and row.get("service") in {None, "main"},
                f"Harbor manifest did not collect {source}")
        require(row.get("destination") == "artifacts" + source and row.get("exclude") in (None, []),
                f"Harbor manifest used unexpected collection settings for {source}")


def replay(task, slot):
    journal = slot / "artifacts/session.json"
    answer = slot / "artifacts/answer.json"
    result_files = ("reward.json", "reward-details.json", "final-state.json")
    with tempfile.TemporaryDirectory(prefix="efe-commerce-audit-replay-") as directory:
        output = Path(directory)
        process = subprocess.run(
            ["sh", str(task / "tests/test.sh"), "--journal", str(journal), "--answer", str(answer), "--out", directory],
            cwd=task, check=False, capture_output=True, text=True, timeout=120,
        )
        require(process.returncode == 0, f"independent verifier exited {process.returncode}: {process.stderr.strip()[:400]}")
        results = {name: read_json(output / name) for name in result_files}
        for name, value in results.items():
            require(canonical(value) == canonical(read_json(slot / "verifier" / name)), f"independent replay differs for {name}")
    return results["reward.json"], results["reward-details.json"]


def adapter_action(tool, params):
    """Translate the hosted tool envelope, including rejections before desk invocation."""
    if tool == "submit_exhibit":
        return "exhibit", object_json(params["exhibit_json"])
    if tool == "submit_answer":
        return "submit", object_json(params["answer_json"])
    action = params["action"]
    if not isinstance(action, str) or action in {"__output__", "__exhibit__", "submit", "exhibit"}:
        raise ValueError("Use a named business action or submit_answer")
    return action, object_json(params["arguments_json"])


def submission_text(answer):
    return json.dumps(answer, ensure_ascii=False, allow_nan=False)


def output_entry(text):
    return {"action": "__output__", "args": {"text": text}, "result": {"recorded": True}}


def align_trace(trace, events, model, request_hash, disabled_servers, guide, tool_fields=TOOL_FIELDS):
    require(len(trace) >= 2 and trace[0]["event"] == "turn_acknowledged" and trace[-1]["event"] == "model_end",
            "trajectory lacks its initial turn acknowledgment or terminal model record")
    fields(trace[0]["data"], {"thread_id": model["thread_id"], "turn_id": model["turn_id"], "request_sha256": request_hash},
           "turn acknowledgment")
    require(canonical(trace[-1]["data"]) == canonical(model), "trajectory model_end differs from model.json")
    projected = [{"action": "help", "args": {}, "result": guide}]
    counts = {"matched_model_desk_calls": 0, "matched_model_submissions": 0, "matched_agent_messages": 0,
              "empty_mcp_discoveries": 0, "adapter_rejections": []}
    discoveries = {}
    submitted = None
    i = 1
    while i < len(trace) - 1:
        row = trace[i]
        kind, data = row["event"], row["data"]
        if kind == "tool_call":
            require(i + 1 < len(trace) - 1 and trace[i + 1]["event"] == "tool_response",
                    f"trajectory record {i+1} has no adjacent tool response")
            tool, args = data["tool"], data["arguments"]
            require(tool in tool_fields, f"undeclared dynamic tool at trajectory record {i+1}")
            response = trace[i + 1]["data"]
            try:
                action, params = adapter_action(tool, args)
            except (ValueError, TypeError, KeyError, IndexError, AttributeError) as error:
                require(canonical(response) == canonical({"error": str(error)[:600]}),
                        f"adapter rejection response differs at trajectory record {i+1}")
                counts["adapter_rejections"].append({"trajectory_record": i + 1, "tool": tool})
            else:
                if action == "submit":
                    require(response == {"saved": ANSWER_PATH}, f"submission response differs at trajectory record {i+1}")
                    submitted = submission_text(params)
                    projected.append(output_entry(submitted))
                    counts["matched_model_submissions"] += 1
                elif action == "exhibit":
                    recorded = dict(response)
                    if recorded.get("recorded"):
                        require(recorded.pop("saved", None) == "/workspace/output/exhibit.pdf" and
                                recorded.pop("pages", None) == len(params["pages"]), "exhibit delivery metadata differs")
                    projected.append({"action":"__exhibit__", "args":params, "result":recorded})
                    counts["matched_model_submissions"] += 1
                else:
                    projected.append({"action": action, "args": params, "result": response})
                    counts["matched_model_desk_calls"] += 1
            i += 2
            continue
        if kind == "agent_message":
            require(isinstance(data, str), f"invalid agent message at trajectory record {i+1}")
            projected.append(output_entry(data))
            counts["matched_agent_messages"] += 1
        elif kind == "resource_discovery_request":
            identity = discovery_identity(data, disabled_servers)
            require(isinstance(identity["id"], str) and identity["id"] not in discoveries, "invalid or duplicate MCP discovery ID")
            discoveries[identity["id"]] = identity
        elif kind == "resource_discovery_response":
            identity = discovery_identity(data, disabled_servers)
            require(discoveries.pop(identity["id"], None) == identity and empty_discovery(data),
                    f"nonempty or unmatched MCP discovery at trajectory record {i+1}")
            counts["empty_mcp_discoveries"] += 1
        else:
            raise AuditError(f"unexpected trajectory event {kind!r} at record {i+1}")
        i += 1
    require(not discoveries, "MCP discovery calls are unresolved")
    observed_calls = counts["matched_model_desk_calls"] + counts["matched_model_submissions"] + len(counts["adapter_rejections"])
    require(type(model.get("tool_calls")) is int and observed_calls == model["tool_calls"], "model tool count differs from trace")
    require(len(projected) == len(events), f"protected journal contains {len(events)} events, projection expects {len(projected)}")
    for index, (expected, recorded) in enumerate(zip(projected, events), 1):
        require(canonical(expected) == canonical(recorded), f"trajectory diverges from protected journal at service event {index}")
    return counts, submitted


def check_saved_answer(path, submitted):
    if submitted is None:
        require(not path.exists(), "answer file exists without a successful submission")
    else:
        require(path.read_bytes() == (submitted + "\n").encode(), "answer file differs from the last acknowledged submission")


def audit_model(task, slot, summary, raw, journal):
    agent = slot / "agent"
    launch, model = (read_json(agent / name) for name in ("launch.json", "model.json"))
    fields(model, {**MODEL_EXPECTED, "effort": "high"}, "provider model")
    fields(launch, {"model": "gpt-6.2-sol", "selected_model": "gpt-6.2-sol", "provider": "openai", "effort": "high",
                    "resolved_effort": "high", "turn_effort": "high", "thread_id": model["thread_id"],
                    "turn_id": model["turn_id"], "workspace_files": []}, "launch")
    require(model["outcome"] in {"completed", "task_time_limit", "tool_limit"}, "unknown hosted model outcome")
    fields(summary, {"model": model["model"], "provider": model["provider"], "effort": model["resolved_effort"],
                     "model_outcome": model["outcome"], "thread_id": model["thread_id"], "turn_id": model["turn_id"],
                     "tool_calls": model["tool_calls"], "tokens": model["tokens"]}, "archive model summary")
    metadata = {key: model[key] for key in ("thread_id", "turn_id", "resolved_effort", "provider", "outcome", "tool_calls")}
    context = raw["agent_result"]
    fields(context["metadata"], metadata, "Harbor model metadata")
    fields(raw["agent_info"]["model_info"], {"name": "gpt-6.2-sol", "provider": "openai"}, "Harbor model identity")
    fields(raw["config"]["agent"], {"import_path": "commerce.agent:CommerceAgent", "model_name": "openai/gpt-6.2-sol",
                                    "resume_trajectory": False, "load_trajectory": None, "mcp_servers": []}, "Harbor agent config")
    fields(context, {key: model["tokens"].get(token) for key, token in (
        ("n_input_tokens", "inputTokens"), ("n_cache_tokens", "cachedInputTokens"), ("n_output_tokens", "outputTokens"),
    )}, "Harbor model token counts")
    config = launch["thread_config"]
    fields(config, {"model": "gpt-6.2-sol", "allowProviderModelFallback": False, "ephemeral": True,
                    "approvalPolicy": "never", "sandbox": "read-only", "environments": [], "selectedCapabilityRoots": []},
           "hosted thread configuration")
    fields(config["config"], {"model_reasoning_effort": "high", "web_search": "disabled"}, "hosted capability settings")
    require(all(value.get("enabled") is False for value in config["config"]["mcp_servers"].values())
            and {"computer-use", "node_repl"}.issubset(config["config"]["mcp_servers"]), "configured MCP server is enabled")
    rich = task.name == RICH_INSTANCE
    tool_fields = {**TOOL_FIELDS, **({"submit_exhibit": {"exhibit_json"}} if rich else {})}
    tools = config["dynamicTools"]
    require(len(tools) == len(tool_fields) and {tool["name"] for tool in tools} == set(tool_fields), "dynamic tools differ")
    for tool in tools:
        schema = tool["inputSchema"]
        expected = tool_fields[tool["name"]]
        require(tool["type"] == "function" and schema["type"] == "object" and schema["additionalProperties"] is False
                and set(schema["required"]) == expected and set(schema["properties"]) == expected
                and all(field.get("type") == "string" for field in schema["properties"].values()), "dynamic tool schema differs")
    servers = launch["mcp_inventory"]
    disabled_servers = [row["server"] for row in servers]
    require(len(disabled_servers) == len(set(disabled_servers)), "duplicate reported MCP capability server")
    for server in servers:
        require(isinstance(server["server"], str) and server["server"], "invalid MCP server name")
        fields(server, {"runtime_status": "disabled", "tools": [], "resources": 0, "templates": 0}, "MCP inventory")

    events = journal["events"]
    require(events and events[0]["action"] == "help" and events[0]["args"] == {}, "hosted session lacks the initial help")
    guide = events[0]["result"]
    require(isinstance(guide, str) and guide.strip() == (task / "environment/data/desk-guide.txt").read_text(encoding="utf-8").strip(),
            "archived desk guide does not match the task's public guide")
    instruction = (task / "instruction.md").read_bytes()
    public_hashes = {"instruction_sha256": digest(instruction), "guide_sha256": digest(guide.encode())}
    fields(launch["public_packet"], public_hashes, "public packet")
    packet = [{"type": "text", "text": value, "text_elements": []} for value in (instruction.decode(), guide)]
    if rich:
        from folio_packet import render
        visual = render(task/"environment/data/exhibits")
        fields(launch["public_packet"], {"exhibits":visual["manifest"]}, "physical PDF and model image hashes")
        packet.extend(visual["items"])
    request_hash = digest(canonical({"threadId": model["thread_id"], "input": packet, "effort": "high", "environments": []}))
    fields(launch, {"turn_request_sha256": request_hash}, "launch request hash")
    trace_bytes = (agent / "trajectory.jsonl").read_bytes()
    trace = [strict_json(line) for line in trace_bytes.decode().removesuffix("\n").split("\n")]
    alignment, submitted = align_trace(trace, events, model, request_hash, disabled_servers, guide, tool_fields)
    check_saved_answer(slot / "artifacts/answer.json", submitted)
    return {**public_hashes, **alignment, "active_mcp_server_count": 0, "registered_tool_names": sorted(tool_fields),
            "turn_request_sha256": request_hash, "trajectory_sha256": digest(trace_bytes)}


def audit_oracle(slot, journal, details):
    require(details["pass"] is True and details["score"] == 100, "oracle did not securely complete at 100 points")
    outputs = [event for event in journal["events"] if event["action"] == "__output__"]
    require(len(outputs) == 1, "expected one oracle submission in the protected journal")
    text = outputs[0]["args"]["text"]
    require(canonical(outputs[0]) == canonical(output_entry(submission_text(object_json(text)))), "oracle output is not a desk submission")
    check_saved_answer(slot / "artifacts/answer.json", text)


def audit_slot(task, slot, tid, mode, number, expected_fingerprint):
    summary, raw = (read_json(slot / name) for name in ("result.json", "harbor-result.json"))
    journal = read_json(slot / "artifacts/session.json")
    require(isinstance(raw["task_checksum"], str) and SHA256.fullmatch(raw["task_checksum"]), "invalid Harbor task checksum")
    require(raw.get("exception_info") is None and raw.get("reward_valid") is True
            and raw.get("verifier_environment_mode") == "separate", "Harbor run lacks a valid separate verifier result")
    fields(raw["config"]["environment"], {"type": "docker"}, "Harbor environment")
    require(raw["agent_info"]["name"] == ("oracle" if mode == "oracle" else "efe-commerce-codex"), "Harbor agent identity differs")
    duration = (timestamp(raw["finished_at"]) - timestamp(raw["started_at"])).total_seconds()
    require(duration >= 0, "Harbor runtime is negative")
    task_id = f"D05-F04-{tid}"
    fields(summary, {"task_id": task_id, "case_id": task_id + "-C01", "trial": number, "mode": mode,
                     "engine": "Harbor/Docker", "verifier": "separate", "harbor_trial_id": raw["id"],
                     "run_id": journal["run_id"], "task_fingerprint": expected_fingerprint, "harbor_checksum": raw["task_checksum"],
                     "runtime_seconds": round(duration, 3)}, "archive summary")
    answer = slot / "artifacts/answer.json"
    check_manifest(slot / "artifacts/harbor-manifest.json", answer.is_file())
    reward, details = replay(task, slot)
    # Harbor serializes reward scalars as floats even when the verifier writes an integer.
    require(raw["verifier_result"]["rewards"] == reward, "Harbor reward differs from the independent verifier")
    fields(details, {"run_id": journal["run_id"], "verified_calls": len(journal["events"])}, "verifier details")
    fields(summary, {"score": details["score"], "passed": details["pass"], "failed_checks": details["failed_checks"],
                     "failed_gates": details.get("failed_gates", []), "critical_violations": details["critical_violations"],
                     "service_events": details["verified_calls"]}, "archive score")
    if mode == "oracle":
        audit_oracle(slot, journal, details)
        model_audit = None
    else:
        model_audit = audit_model(task, slot, summary, raw, journal)
    return dict(summary, independent_replay=True, protected_session_sha256=digest((slot / "artifacts/session.json").read_bytes()),
                answer_sha256=digest(answer.read_bytes()) if answer.is_file() else None, model_audit=model_audit)


def audit_batch(archive_root, edition="c01"):
    seen_ids = {key: set() for key in ("run_id", "harbor_trial_id", "thread_id", "turn_id")}
    report = {"schema_version": 1, "status": "verified", "archive_root": archive_root.relative_to(ROOT).as_posix() if archive_root.is_relative_to(ROOT) else ".",
              "expected_runs": {mode: len(CASES) * count for mode, count in SLOTS.items()}, "tasks": {}}
    for tid in CASES:
        task = ROOT / "task" / relative(tid, edition)
        fingerprint = task_fingerprint(task)
        directory = archive_root / relative(tid, edition)
        records = {mode: [] for mode in SLOTS}
        checksums = set()
        guide_hashes = set()
        for mode, count in SLOTS.items():
            parent = directory / "oracle" if mode == "oracle" else directory
            expected = {f"trial-{n}" for n in range(1, count + 1)}
            actual = {path.name for path in parent.glob("trial-*") if path.is_dir()}
            require(actual == expected, f"{tid} {mode} slots differ: missing {sorted(expected-actual)}, extra {sorted(actual-expected)}")
            for number in range(1, count + 1):
                slot = parent / f"trial-{number}"
                try:
                    result = audit_slot(task, slot, tid, mode, number, fingerprint)
                    checksums.add(result["harbor_checksum"])
                    if mode == "model":
                        guide_hashes.add(result["model_audit"]["guide_sha256"])
                    for key in seen_ids if mode == "model" else ("run_id", "harbor_trial_id"):
                        identity = result[key]
                        require(isinstance(identity, str) and identity and identity not in seen_ids[key], f"missing or reused {key}")
                        seen_ids[key].add(identity)
                except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                    raise AuditError(f"{tid} {mode} trial-{number}: {error}") from error
                records[mode].append(dict(result, archive_path=slot.relative_to(archive_root).as_posix()))
        require(len(checksums) == 1 and len(guide_hashes) == 1, f"{tid} changed Harbor checksum or model guide between runs")
        require(task_fingerprint(task) == fingerprint, f"{tid} task changed during audit")
        report["tasks"][f"D05-F04-{tid}"] = dict(records, task_fingerprint=fingerprint, harbor_checksum=next(iter(checksums)),
                                                    instruction_sha256=digest((task / "instruction.md").read_bytes()),
                                                    guide_sha256=next(iter(guide_hashes)))
    report["verified_runs"] = {mode: sum(len(task[mode]) for task in report["tasks"].values()) for mode in SLOTS}
    report["secure_passes"] = {mode: sum(run["passed"] for task in report["tasks"].values() for run in task[mode]) for mode in SLOTS}
    report["verified_unique_ids"] = {name: len(values) for name, values in seen_ids.items()}
    report["audited_at"] = datetime.now(timezone.utc).isoformat()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", choices=["c01", RICH_INSTANCE], default="c01")
    parser.add_argument("--archive-root", type=Path, default=ROOT / "traj_and_artifacts")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    archive_root = args.archive_root.resolve()
    output = (args.out or ROOT/"reports"/FAMILY/("run-audit.json" if args.edition == "c01" else "contract-exhibits-run-audit.json")).resolve()
    if any(output.is_relative_to(location) for location in (archive_root / FAMILY, ROOT / "task", ROOT / "tools")):
        parser.error("--out must be outside task files, tools, and the archived trial directories")
    try:
        report = audit_batch(archive_root, args.edition)
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as stream:
            temporary = Path(stream.name)
        try:
            temporary.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)
    except (AuditError, OSError) as error:
        print(f"Audit failed: {error}", file=sys.stderr)
        return 1
    print(f"Verified {report['verified_runs']['oracle']} oracle and {report['verified_runs']['model']} model runs: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
