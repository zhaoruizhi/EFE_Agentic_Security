"""Run one reference solution and one empty agent per CUAD portfolio on native Harbor."""
import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

from harbor.models.trial.config import TrialConfig
from harbor.trial.trial import Trial

ROOT = Path(__file__).resolve().parents[2]
FAMILY = Path("commerce/contract-review")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


async def check(task, agent, scratch):
    name = f"cuad-{agent}-{task.parent.name}-{uuid4().hex[:8]}"
    print(f"START {name}", flush=True)
    config = TrialConfig.model_validate({
        "task": {"path": str(task)}, "agent": {"name": agent},
        "trial_name": name, "trials_dir": str(scratch),
    })
    await (await Trial.create(config)).run()
    slot = scratch / name
    native = read(slot / "result.json")
    if native.get("exception_info") or not native.get("reward_valid"):
        raise RuntimeError(f"Invalid native trial {slot}: {native.get('exception_info')}")
    details = read(slot / "verifier/reward-details.json")
    reward = read(slot / "verifier/reward.json")
    expected = 1.0 if agent == "oracle" else 0.0
    answer = slot / "artifacts/workspace/output/answer.json"
    if (reward.get("grounded_span_f1") != expected or native["verifier_result"]["rewards"] != reward
            or native["verifier_environment_mode"] != "separate" or answer.is_file() != (agent == "oracle")):
        raise ValueError(f"Unexpected native control outcome {slot}, reward={reward}")
    print(f"VERIFIED {task.parent.name} {agent} {expected:g}", flush=True)
    return {
        "task_id": details["task_id"], "task_path": task.relative_to(ROOT).as_posix(), "agent": agent,
        "trial_id": native["id"], "task_checksum": native["task_checksum"],
        "started_at": native["started_at"], "finished_at": native["finished_at"],
        "verifier_environment_mode": native["verifier_environment_mode"], "reward": reward,
        "submission_status": details["submission_status"], "native_result_sha256": file_hash(slot/"result.json"),
        "reward_details_sha256": file_hash(slot/"verifier/reward-details.json"),
        "answer_sha256": file_hash(answer) if answer.is_file() else None,
    }


async def batch(args):
    import importlib.metadata
    tasks = sorted(p.parent for p in (ROOT/"task"/FAMILY).glob("*/cuad-v1/task.toml"))
    if len(tasks) != 6:
        raise ValueError(f"Expected six separate Harbor task directories, found {len(tasks)}")
    scratch = args.harbor_root.resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    cap = asyncio.Semaphore(args.jobs)
    async def run(task, agent):
        async with cap:
            return await check(task, agent, scratch)
    outcomes = await asyncio.gather(*(run(t, a) for t in tasks for a in ("oracle", "nop")), return_exceptions=True)
    bad = [str(item) for item in outcomes if isinstance(item, BaseException)]
    if bad:
        raise RuntimeError("\n".join(bad))
    for task in tasks:
        paired = [r for r in outcomes if r["task_path"] == task.relative_to(ROOT).as_posix()]
        if len({r["task_checksum"] for r in paired}) != 1:
            raise ValueError(f"Task changed between reference and empty runs: {task}")
    report = {"harbor_version": importlib.metadata.version("harbor"), "environment": "Docker", "model_trials": 0,
              "control_trials": len(outcomes), "controls": outcomes}
    out = args.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--harbor-root", type=Path, required=True, help="New Docker-visible directory for raw trials.")
    p.add_argument("--out", type=Path, default=ROOT/"reports"/FAMILY/"cuad-native-checks.json")
    p.add_argument("--jobs", type=int, choices=range(1, 7), default=3)
    asyncio.run(batch(p.parse_args()))
