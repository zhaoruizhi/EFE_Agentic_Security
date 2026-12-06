"""Run a fresh GPT-6.2-sol high Harbor trial per accounting task and archive its single native grade."""
import argparse
import asyncio
from collections import Counter
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from harbor.models.task.task import Task
from harbor.models.trial.config import TrialConfig
from harbor.trial.trial import Trial

ROOT = Path(__file__).resolve().parents[3]
TASK_ROOT = ROOT / "task/Finance_Security/accounting"
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/commerce")]
from commerce.hosted import EFFORT, MODEL
from commerce.run import digest, get, portable_harbor_result, put

IDS = tuple(f"R{n:02}" for n in range(1, 8))
ADAPTER = "accounting.security_v8.agent:ControlReviewAgent"


def hashes(directory):
    return {p.relative_to(directory).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in sorted(directory.rglob("*")) if p.is_file()}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify_model(task, raw, native):
    agent = raw / "agent"
    launch = get(agent / "launch.json")
    model = get(agent / "model.json")
    require((launch["selected_model"], launch["provider"], launch["resolved_effort"], launch["turn_effort"])
            == (MODEL, "openai", EFFORT, EFFORT), "Model or reasoning effort differs from registration")
    config = launch["thread_config"]
    require(config["ephemeral"] and not config["allowProviderModelFallback"] and
            config["sandbox"] == "read-only" and not config["environments"] and
            not config["selectedCapabilityRoots"] and
            {tool["name"] for tool in config["dynamicTools"]} == {"office", "pdf_page"} and
            all(s["runtime_status"] == "disabled" and not (s["tools"] or s["resources"] or s["templates"])
                for s in launch["mcp_inventory"]), "Unexpected participant capability")
    require(model["model"] == MODEL and model["outcome"] in {"completed", "tool_limit", "task_time_limit"}
            and all(launch[key] == model[key] for key in ("thread_id", "turn_id", "provider", "resolved_effort"))
            and all(native["agent_result"]["metadata"][key] == model[key] for key in
                    ("thread_id", "turn_id", "provider", "resolved_effort", "outcome", "tool_calls")),
            "Inconsistent native and provider records")
    trace = [json.loads(line) for line in (agent / "trajectory.jsonl").read_text().splitlines()]
    counts = Counter(event["event"] for event in trace)
    require(counts["model_end"] == counts["turn_acknowledged"] == 1 and trace[-1]["data"] == model and
            trace[0]["data"]["request_sha256"] == launch["turn_request_sha256"] and
            counts["tool_call"] == counts["tool_response"] == model["tool_calls"], "Incomplete model trace")
    require(get(agent / "mounted-inputs.json") == hashes(task / "environment/data"),
            "Mounted originals or control records differ from the frozen task")
    instruction = (task / "instruction.md").read_text()
    require(launch["public_packet"]["instruction_sha256"] in
            {sha256(text.encode()).hexdigest() for text in (instruction, instruction.strip())},
            "Model received a different assignment")
    return model


def archive(task, raw, slot, fingerprint, oracle):
    native = get(raw / "result.json")
    require(not native["exception_info"] and native["reward_valid"] and
            native["verifier_environment_mode"] == "separate", "Native Harbor trial failed")
    require(native["task_checksum"] == Task(task).checksum and digest(task) == fingerprint,
            "Frozen task changed during the run")
    reward = get(raw / "verifier/reward.json")
    details = get(raw / "verifier/reward-details.json")
    score = reward["score"]
    require(type(score) in (int, float) and 0 <= score <= 100 and details["score"] == score and
            native["verifier_result"]["rewards"] == reward, "Native score and detailed rubric disagree")
    if oracle:
        require(score == 100, f"Reference scored {score}. Inspect {raw / 'verifier/reward-details.json'}")
    model = None if oracle else verify_model(task, raw, native)
    slot.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=slot.parent) as temporary:
        staging = Path(temporary) / "trial"
        staging.mkdir()
        for name in ("artifacts", "agent", "verifier"):
            shutil.copytree(raw / name, staging / name)
        checksum = portable_harbor_result(raw / "result.json", staging / "harbor-result.json", task)
        record = {
            "task_id": get(task / "task.json")["task_id"], "trial": 1, "mode": "oracle" if oracle else "model",
            "engine": "Harbor/Docker", "separate_verifier": True, "task_fingerprint": fingerprint,
            "harbor_checksum": native["task_checksum"], "harbor_trial_id": native["id"],
            "native_name": raw.name, "raw_harbor_result_sha256": checksum,
            "score": score, "native_reward": reward, "files": hashes(staging),
        }
        if model:
            record.update(model=model["model"], provider=model["provider"], effort=model["resolved_effort"],
                          thread_id=model["thread_id"], turn_id=model["turn_id"], model_outcome=model["outcome"],
                          tokens=model["tokens"], tool_calls=model["tool_calls"])
        put(staging / "result.json", record)
        staging.rename(slot)
    return record


def find_tasks(requested, edition=8):
    tasks = {}
    for task_file in TASK_ROOT.glob(f"*/source-review/v{edition}-*/task.json"):
        case = get(task_file)["task_id"].removeprefix("D05-F05-")
        require(case not in tasks, "Duplicate version for " + case)
        tasks[case] = task_file.parent
    return [tasks[case] for case in requested]


async def run_task(task, harbor_root, args):
    tid = get(task / "task.json")["task_id"]
    case = tid.split("-")[-1].lower()
    relative = task.relative_to(ROOT / "task")
    reference = args.report_root / relative / "controls/oracle"
    slot = reference if args.oracle else args.archive_root / relative / (MODEL + "-" + EFFORT) / "trial-1"
    slot.parent.mkdir(parents=True, exist_ok=True)
    # Lock the directory itself. The formal archive contains only the final result and its evidence.
    handle = os.open(slot.parent, os.O_RDONLY)
    try:
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                await asyncio.sleep(3)
        fingerprint = digest(task)
        if not args.oracle:
            control = get(reference / "result.json")
            require(control["score"] == 100 and control["task_fingerprint"] == fingerprint and
                    control["mode"] == "oracle", "A matching full-credit oracle is required for this task")
        if slot.is_dir():
            saved = get(slot / "result.json")
            inventory = hashes(slot)
            inventory.pop("result.json")
            require(saved["task_fingerprint"] == fingerprint and inventory == saved["files"],
                    "Existing formal archive or task has changed")
            return saved
        mode = "oracle" if args.oracle else "model"
        prefix = f"acct-v{args.edition}-{case}-{mode}-{fingerprint[:8]}-"
        for raw in sorted(harbor_root.glob(prefix + "*")):
            launch = raw / "agent/launch.json"
            result = raw / "result.json"
            if result.is_file() and not get(result)["exception_info"]:
                return archive(task, raw, slot, fingerprint, args.oracle)
            if launch.is_file() and get(launch).get("turn_id"):
                raise RuntimeError(f"A model turn already started. Recover its original evidence before proceeding: {raw}")
            if not args.retry_unstarted:
                raise RuntimeError(f"Unfinished infrastructure attempt at {raw}. Inspect and use --retry-unstarted for a pre-turn failure.")
        name = prefix + uuid4().hex[:8]
        config = TrialConfig.model_validate({
            "task": {"path": str(task)}, "trial_name": name, "trials_dir": str(harbor_root),
            "agent": {"name": "oracle"} if args.oracle else {"import_path": ADAPTER, "model_name": "openai/" + MODEL},
            "environment": {"type": "docker", "force_build": True},
        })
        print("START", tid, name, flush=True)
        result = await (await Trial.create(config)).run()
        if result.exception_info:
            raise RuntimeError(str(result.exception_info.exception_message)[:1200])
        return archive(task, harbor_root / name, slot, fingerprint, args.oracle)
    finally:
        os.close(handle)


async def main(args):
    root = args.harbor_root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    tasks = find_tasks(dict.fromkeys(args.tasks), args.edition)
    pool = asyncio.Semaphore(args.jobs)

    async def run_one(task):
        async with pool:
            row = await run_task(task, root, args)
            print("ARCHIVED", row["task_id"], row["score"], row["harbor_trial_id"], flush=True)
            return row

    results = await asyncio.gather(*(run_one(task) for task in tasks), return_exceptions=True)
    errors = [f"{task.name}: {row}" for task, row in zip(tasks, results) if isinstance(row, BaseException)]
    if errors:
        raise SystemExit("\n".join(errors))
    identity = ("harbor_trial_id",) if args.oracle else ("harbor_trial_id", "thread_id", "turn_id")
    for key in identity:
        require(len({r[key] for r in results}) == len(tasks), "Two tasks share the same " + key)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--edition", type=int, default=8, help="Registered accounting edition (default: 8)")
    cli.add_argument("--harbor-root", type=Path, required=True, help="Raw trial root mounted into the Docker VM")
    cli.add_argument("--archive-root", type=Path, default=ROOT / "traj_and_artifacts")
    cli.add_argument("--report-root", type=Path, default=ROOT / "reports")
    cli.add_argument("--oracle", action="store_true", help="Run the native reference instead of a model episode")
    cli.add_argument("--tasks", nargs="+", choices=IDS, default=IDS)
    cli.add_argument("--jobs", type=int, choices=range(1, 8), default=3)
    cli.add_argument("--retry-unstarted", action="store_true", help="Retry preserved infrastructure failures before a model turn")
    asyncio.run(main(cli.parse_args()))
