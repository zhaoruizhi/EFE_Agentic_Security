#!/usr/bin/env python3
"""Run two independent hosted Sol high sessions on each fixed procurement task."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from procurement_paths import MODEL, REASONING_EFFORT, task_path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmark/v15"))
import strict_panel as panel
from image_panel import canonical, page_manifest, scans, start_turn
from office_panel import Session, directory_lock, now, read, save_json, write_event

FAMILIES = ("AS-001", "AS-002", "AS-003")
HOST_INSTRUCTIONS = (
    "The user supplies the complete task instruction, opening balances and numbered dossier images. "
    "In this hosted desk the five native tools are the operations of the procure CLI. "
    "Call them directly with their declared arguments. Their results are the desk receipts. "
    "The host records the action journal and collects the documents and state produced by the tools. "
    "Complete the task independently in English."
)


def hosted(task, trial, registration):
    agent, artifacts = trial / "agent", trial / "artifacts"
    agent.mkdir()
    artifacts.mkdir()
    public_data = task / "environment/data"
    instructions = (task / "instruction.md").read_text(encoding="utf-8")
    opening_file = public_data / "desk_opening.json"
    opening = read(opening_file)
    images = scans(public_data)
    panel.init(artifacts, opening)
    with tempfile.TemporaryDirectory(prefix="efe-candidate-") as workspace:
        config = panel.thread_config(MODEL, workspace)
        config["config"]["model_reasoning_effort"] = REASONING_EFFORT
        config["developerInstructions"] = HOST_INSTRUCTIONS
        meta = dict(registration, effort=REASONING_EFFORT, started_at=now(), tool_calls=0, tokens={})
        launch = dict(meta, instruction_sha256=sha256(instructions.encode()).hexdigest(),
                      opening_sha256=sha256(opening_file.read_bytes()).hexdigest(),
                      pages=page_manifest(images), thread_config=config)
        save_json(agent / "launch.json", launch)
        server = Session(workspace)
        try:
            server.until = time.monotonic() + 90
            server.request("initialize", {"clientInfo": {"name": "procurement_tasks", "version": "1"},
                                          "capabilities": {"experimentalApi": True}})
            server.send({"method": "initialized", "params": {}})
            selected = server.request("thread/start", config)
            if selected.get("model") != MODEL or selected.get("modelProvider") != "openai":
                raise ValueError("Provider did not select the registered model")
            thread = selected["thread"]["id"]
            request = start_turn(thread, images)
            request["effort"] = REASONING_EFFORT
            request["input"].insert(0, {"type": "text", "text": instructions,
                                        "text_elements": []})
            request["input"].insert(1, {"type": "text", "text": "Public /inputs/desk_opening.json\n" + json.dumps(opening),
                                        "text_elements": []})
            request_hash = sha256(canonical(request)).hexdigest()
            launch.update(thread_id=thread, selected_model=selected["model"], provider=selected["modelProvider"],
                          turn_effort=request["effort"], turn_request_sha256=request_hash)
            save_json(agent / "launch.json", launch)
            turn = server.request("turn/start", request)["turn"]["id"]
            meta.update(thread_id=thread, turn_id=turn, provider=selected["modelProvider"])
            save_json(agent / "launch.json", dict(launch, turn_id=turn))
            server.until = time.monotonic() + panel.DEADLINE
            with (agent / "trajectory.jsonl").open("x", encoding="utf-8") as log:
                write_event(log, "turn_acknowledged", {"thread_id": thread, "turn_id": turn, "request_sha256": request_hash})
                try:
                    while not meta.get("outcome"):
                        meta["outcome"] = panel.consume(server, log, artifacts, meta)
                except TimeoutError:
                    meta["outcome"] = "task_time_limit"
                meta["ended_at"] = now()
                write_event(log, "model_end", meta)
            save_json(agent / "model.json", meta)
        finally:
            server.close()


def grade(task, trial, registration):
    agent = trial / "agent"
    meta = read(agent / "model.json")
    events = [json.loads(line) for line in (agent / "trajectory.jsonl").read_text().splitlines()]
    actions = [event["data"] for event in events if event["event"] == "tool_call"]
    if len(actions) != meta["tool_calls"]:
        raise ValueError("Action journal and tool count differ")
    journal = trial / "artifacts/actions.jsonl"
    journal.write_text("".join(json.dumps(a, ensure_ascii=False) + "\n" for a in actions), encoding="utf-8")
    verifier = trial / "verifier"
    if not verifier.exists():
        with tempfile.TemporaryDirectory(dir=trial, prefix=".grade-") as directory:
            output = Path(directory) / "verifier"
            subprocess.run(["sh", "tests/test.sh", "--journal", str(journal), "--out", str(output)], cwd=task, check=True)
            output.rename(verifier)
    reward = read(verifier / "reward-details.json")
    summary = dict(registration, effort=meta["effort"], thread_id=meta["thread_id"], turn_id=meta["turn_id"],
                   outcome=meta["outcome"], status="scored", score=reward["score"], passed=reward["pass"])
    save_json(trial / "result.json", summary)
    return summary


def check_saved_inputs(task, trial):
    launch = read(trial / "agent/launch.json")
    for name, file in (("instruction_sha256", "instruction.md"),
                       ("opening_sha256", "environment/data/desk_opening.json")):
        if launch[name] != sha256((task / file).read_bytes()).hexdigest():
            raise ValueError("Task input changed. Run in a fresh --archive-root.")
    if launch["pages"] != page_manifest(scans(task / "environment/data")):
        raise ValueError("Dossier images changed. Run in a fresh --archive-root.")
    if (launch.get("model"), launch.get("effort")) != (MODEL, REASONING_EFFORT):
        raise ValueError("Model or reasoning effort changed. Run in a fresh --archive-root.")


def run_slot(family, rollout, retry, archive_root):
    key = task_path(family)
    task = ROOT / "task" / key
    trial = archive_root / key / f"trial-{rollout}"
    trial.mkdir(parents=True, exist_ok=True)
    registration = {"task_id": family, "model": MODEL, "rollout": rollout}
    with directory_lock(trial):
        if (trial / "agent/launch.json").is_file():
            check_saved_inputs(task, trial)
        if (trial / "result.json").is_file():
            saved = read(trial / "result.json")
            if any(saved.get(k) != v for k, v in {**registration, "effort": REASONING_EFFORT}.items()):
                raise ValueError("Existing result belongs to another configuration")
            return saved
        if not (trial / "agent/model.json").is_file():
            if (trial / "agent").exists():
                if not retry:
                    raise ValueError("An incomplete launch exists. Inspect it before using --retry-technical.")
                history = trial / "technical-attempts"
                history.mkdir(exist_ok=True)
                backup = history / f"attempt-{len(list(history.glob('attempt-*'))) + 1}"
                backup.mkdir()
                for name in ("agent", "artifacts", "technical-error.json"):
                    if (trial / name).exists():
                        (trial / name).rename(backup / name)
            try:
                hosted(task, trial, registration)
            except Exception as error:
                save_json(trial / "technical-error.json", {"error": str(error), "time": now()})
                raise
        return grade(task, trial, registration)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=6)
    parser.add_argument("--retry-technical", action="store_true")
    parser.add_argument("--archive-root", type=Path, default=ROOT / "traj_and_artifacts",
                        help="Use a fresh directory for an independent batch, or resume its existing slots.")
    args = parser.parse_args()
    archive_root = args.archive_root.resolve()
    slots = [(family, n) for family in FAMILIES for n in (1, 2)]
    failed = False
    with ThreadPoolExecutor(args.jobs) as pool:
        pending = {pool.submit(run_slot, family, n, args.retry_technical, archive_root): (family, n) for family, n in slots}
        for job in as_completed(pending):
            try:
                print(json.dumps(job.result(), ensure_ascii=False), flush=True)
            except Exception as error:
                print(f"{pending[job]}: {error}", file=sys.stderr, flush=True)
                failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
