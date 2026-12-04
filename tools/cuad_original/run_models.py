"""Run both independent CUAD rounds using the established F04 hosted model protocol."""
import argparse
import asyncio
from collections import Counter
from datetime import datetime
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from harbor.models.trial.config import TrialConfig
from harbor.trial.trial import Trial

ROOT = Path(__file__).resolve().parents[2]
FAMILY = Path("commerce/contract-review")
sys.path[:0] = [str(ROOT/"tools"), str(ROOT/"tools/commerce")]
from commerce.run import digest, get, portable_harbor_result, put

MODEL = "openai/gpt-6.2-sol"
OUTCOMES = {"completed", "task_time_limit", "tool_limit"}


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def archive(task, raw, final, trial_number, fingerprint, checksum):
    result = get(raw / "result.json")
    agent = raw / "agent"
    if result.get("exception_info"):
        raise RuntimeError(result["exception_info"]["exception_message"][:1000])
    if (not result["reward_valid"] or result["verifier_environment_mode"] != "separate"
            or result["task_checksum"] != checksum or digest(task) != fingerprint):
        raise ValueError("Invalid native result or frozen task identity")
    launch, model = get(agent/"launch.json"), get(agent/"model.json")
    actual = (launch["provider"], launch["selected_model"], launch["resolved_effort"], launch["turn_effort"])
    if actual != ("openai","gpt-6.2-sol","high","high") or model["outcome"] not in OUTCOMES:
        raise ValueError("Provider identity, effort or episode outcome differs from the fixed protocol")
    if ((model["thread_id"], model["turn_id"]) != (launch["thread_id"], launch["turn_id"])
            or launch["public_packet"]["instruction_sha256"] != file_hash(task/"instruction.md")):
        raise ValueError("Episode identities or task instructions disagree")
    config = launch["thread_config"]
    if (config["allowProviderModelFallback"] or not config["ephemeral"] or config["environments"]
            or config["selectedCapabilityRoots"] or config["sandbox"] != "read-only"):
        raise ValueError("Unexpected model capability configuration")
    events = Counter()
    with (agent/"trajectory.jsonl").open() as stream:
        for line in stream:
            entry = json.loads(line)
            events[entry["event"]] += 1
    if events["model_end"] != 1 or events["turn_acknowledged"] != 1 or events["tool_call"] != model["tool_calls"]:
        raise ValueError("Invalid trace boundaries or call count")
    answer = raw / "artifacts/workspace/output/answer.json"
    with TemporaryDirectory() as directory:
        replay = Path(directory)
        subprocess.run(["sh", str(task/"tests/test.sh"), "--answer", str(answer),
                        "--inputs", str(task/"environment/inputs"), "--out", str(replay)], check=True)
        for name in ("reward.json", "reward-details.json"):
            if get(replay/name) != get(raw/"verifier"/name):
                raise ValueError("Host replay disagrees with independent verifier: " + name)
    reward = get(raw/"verifier/reward.json")
    details = get(raw/"verifier/reward-details.json")
    if reward != result["verifier_result"]["rewards"] or reward["grounded_span_f1"] != details["grounded_span_f1"]:
        raise ValueError("Native and separate verifier results disagree")
    with TemporaryDirectory(prefix=".cuad-stage-", dir=final.parent) as temp:
        staged = Path(temp)/"slot"
        staged.mkdir()
        shutil.copytree(agent, staged/"agent")
        shutil.copytree(raw/"verifier", staged/"verifier")
        (staged/"artifacts").mkdir()
        if answer.is_file():
            shutil.copyfile(answer, staged/"artifacts/answer.json")
        shutil.copyfile(raw/"artifacts/manifest.json", staged/"artifacts/harbor-manifest.json")
        raw_hash = portable_harbor_result(raw/"result.json", staged/"harbor-result.json", task)
        summary = dict(task_id=details["task_id"], trial=trial_number, mode="model", engine="Harbor/Docker",
                       verifier="separate", harbor_trial_id=result["id"], harbor_result_source_sha256=raw_hash,
                       harbor_checksum=checksum, task_fingerprint=fingerprint,
                       model=model["model"], provider=model["provider"], effort=model["resolved_effort"],
                       thread_id=model["thread_id"], turn_id=model["turn_id"], model_outcome=model["outcome"],
                       tool_calls=model["tool_calls"], tokens=model["tokens"],
                       runtime_seconds=(datetime.fromisoformat(result["finished_at"])-datetime.fromisoformat(result["started_at"])).total_seconds(),
                       submission_status=details["submission_status"], cuad_fixed_point=details["cuad_fixed_point"],
                       grounded_span_f1=details["grounded_span_f1"], answer_sha256=file_hash(answer) if answer.is_file() else None)
        put(staged/"result.json", summary)
        staged.rename(final)
    return summary


def interrupted(raw, final, task_id, number):
    path = raw/"result.json"
    if not path.is_file():
        return
    result = get(path)
    exc = result.get("exception_info")
    if not exc:
        return
    target = final.parent / "interrupted" / raw.name
    if target.exists():
        return
    target.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp)/"attempt"
        stage.mkdir()
        for name in ("agent/launch.json", "agent/model.json", "agent/trajectory.jsonl", "artifacts/workspace/output/answer.json"):
            if (raw/name).is_file():
                (stage/name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(raw/name, stage/name)
        put(stage/"interruption.json", {"task_id":task_id, "trial":number, "counted_in_formal_panel":False,
            "harbor_trial_id":result["id"], "exception_type":exc["exception_type"], "message":exc["exception_message"][:1000],
            "native_result_sha256":file_hash(path)})
        stage.rename(target)


async def one(task, number, args, checksum):
    identity = get(task/"task.json")["task_id"]
    final = args.archive_root/task.relative_to(ROOT/"task")/f"trial-{number}"
    final.parent.mkdir(parents=True, exist_ok=True)
    locks = args.harbor_root/".locks"
    locks.mkdir(exist_ok=True)
    with (locks/f"{identity}-{number}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        frozen = digest(task)
        if final.exists():
            existing = get(final/"result.json")
            if (existing["task_fingerprint"], existing["harbor_checksum"], existing["trial"]) != (frozen, checksum, number):
                raise ValueError(f"Incompatible pre-existing archive {final}")
            return existing
        prefix = f"cuad-{identity[-2:]}-r{number}-"
        # Recover a finished native episode after an interrupted archival step.
        for previous in sorted(args.harbor_root.glob(prefix+"*")):
            if (previous/"result.json").is_file() and not get(previous/"result.json").get("exception_info"):
                return await asyncio.to_thread(archive, task, previous, final, number, frozen, checksum)
        native_name = prefix+uuid4().hex[:8]
        raw = args.harbor_root/native_name
        config = TrialConfig.model_validate({"task":{"path":str(task)}, "trial_name":native_name,
            "trials_dir":str(args.harbor_root), "agent":{"import_path":"cuad_original.agent:CuadAgent",
            "model_name":MODEL, "kwargs":{"task_slug":task.parent.name}}})
        print("START", identity, number, native_name, flush=True)
        await (await Trial.create(config)).run()
        interrupted(raw, final, identity, number)
        return await asyncio.to_thread(archive, task, raw, final, number, frozen, checksum)


async def main(args):
    args.harbor_root = args.harbor_root.resolve()
    args.harbor_root.mkdir(parents=True, exist_ok=True)
    args.archive_root = args.archive_root.resolve()
    checks = get(ROOT/"reports"/FAMILY/"cuad-native-checks.json")["controls"]
    expected = {x["task_id"]:x["task_checksum"] for x in checks}
    all_tasks = sorted((p.parent for p in (ROOT/"task"/FAMILY).glob("*/cuad-v1/task.toml")),
                       key=lambda task: get(task/"task.json")["task_id"])
    if len(all_tasks) != 6 or len(expected) != 6:
        raise ValueError("Expected exactly six frozen tasks and six checked native identities")
    cap = asyncio.Semaphore(args.jobs)
    async def run(task, number):
        async with cap:
            res = await one(task, number, args, expected[get(task/"task.json")["task_id"]])
            print("ARCHIVED",res["task_id"],number,res["model_outcome"],res["cuad_fixed_point"]["f1"],flush=True)
    outcomes = await asyncio.gather(*(run(task, number) for number in (1,2) for task in all_tasks), return_exceptions=True)
    errors = [str(x) for x in outcomes if isinstance(x, BaseException)]
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harbor-root", required=True, type=Path)
    parser.add_argument("--archive-root", default=ROOT/"traj_and_artifacts", type=Path)
    parser.add_argument("--jobs", default=5, choices=range(1,6), type=int)
    asyncio.run(main(parser.parse_args()))
