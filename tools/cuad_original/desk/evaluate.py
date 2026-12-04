"""Run the retained contract desks in Harbor and archive both independent high-effort trials."""
import argparse
import asyncio
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from harbor.models.trial.config import TrialConfig
from harbor.trial.trial import Trial

sys.path.append(str(Path(__file__).resolve().parents[2]))
from cuad_original.selection import retained_tasks

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FAMILY = Path("commerce/contract-review")
EDITION = "cuad-desk-v3"
MODEL = "openai/gpt-6.2-sol"
sys.path[:0] = [str(HERE), str(ROOT / "tools"), str(ROOT / "tools/commerce")]
from commerce.run import digest, get, portable_harbor_result, put


def filehash(path):
    return sha256(path.read_bytes()).hexdigest()


def replay(task, artifacts, raw):
    python = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin"
    env = dict(os.environ, PATH=str(python) + os.pathsep + os.environ["PATH"], PYTHONDONTWRITEBYTECODE="1")
    with TemporaryDirectory() as temp:
        subprocess.run(["sh", str(task / "tests/test.sh"), "--journal", str(artifacts / "actions.jsonl"),
                        "--data", str(task / "environment/data"), "--out", temp],
                       check=True, stdout=subprocess.DEVNULL, env=env)
        for filename in ("reward.json", "reward-details.json"):
            if get(Path(temp) / filename) != get(raw / "verifier" / filename):
                raise ValueError("Independent replay disagrees with native verifier: " + filename)
    reward = get(raw / "verifier/reward.json")
    if set(reward) != {"score"} or type(reward["score"]) not in (float, int) or not 0 <= reward["score"] <= 100:
        raise ValueError("Expected exactly one numeric score from 0 to 100.")
    return reward["score"]


def validate_session(task, raw, artifacts):
    launch = get(raw / "agent/launch.json")
    model = get(raw / "agent/model.json")
    if (launch["selected_model"], launch["resolved_effort"], launch["turn_effort"], launch["provider"]) != ("gpt-6.2-sol", "high", "high", "openai"):
        raise ValueError("Model identity or effort differs from the registered run.")
    if (model["turn_id"], model["thread_id"]) != (launch["turn_id"], launch["thread_id"]) or model["outcome"] not in {"completed", "tool_limit", "task_time_limit"}:
        raise ValueError("Inconsistent or incomplete hosted episode.")
    config = launch["thread_config"]
    if not config["ephemeral"] or config["allowProviderModelFallback"] or config["selectedCapabilityRoots"] or config["environments"]:
        raise ValueError("Model session differs from blind configuration.")
    evidence = launch["public_packet"]
    data = task / "environment/data"
    for key, path in (("instruction_sha256", task/"instruction.md"), ("opening_sha256", data/"desk_opening.json"),
                      ("manifest_sha256", data/"input/manifest.json")):
        if evidence[key] != filehash(path):
            raise ValueError("Frozen input differs from launched packet: " + key)
    docs = get(data / "input/manifest.json")["documents"]
    if [(d["document_id"], d["pdf_sha256"], len(d["pages"])) for d in evidence["original_pdfs"]] != [
            (d["document_id"], d["sha256"], d["page_count"]) for d in docs]:
        raise ValueError("PDF identity, order or page count changed.")
    events = [json.loads(line) for line in (raw / "agent/trajectory.jsonl").read_text().splitlines()]
    counts = Counter(event["event"] for event in events)
    if counts["turn_acknowledged"] != 1 or counts["model_end"] != 1 or counts["tool_response"] != model["tool_calls"]:
        raise ValueError("Incomplete tool-call trajectory.")
    actions = [e["data"] for e in events if e["event"] == "tool_call"]
    journal = artifacts / "actions.jsonl"
    records = [json.loads(line) for line in journal.read_text().splitlines()] if journal.is_file() else []
    if actions != records:
        raise ValueError("Sandbox journal differs from the model's actual calls.")
    saved, filed = None, None
    for event in events:
        if event["event"] == "tool_response":
            receipt = event["data"]
            if receipt.get("status") == "saved":
                saved = receipt["sha256"]
            if receipt.get("status") == "filed":
                filed = {k:receipt[k] for k in ("status", "tray", "sha256", "file")}
                if filehash(artifacts / filed["file"]) != filed["sha256"]:
                    raise ValueError("Archive lacks the exact filed bytes.")
    if saved != (filehash(artifacts / "review.pdf") if (artifacts / "review.pdf").is_file() else None):
        raise ValueError("Saved PDF differs from the last successful save receipt.")
    audited_filing = get(artifacts / "filing.json") if (artifacts / "filing.json").is_file() else None
    if filed != audited_filing:
        raise ValueError("Final filing record differs from the last successful receipt.")
    return model


def archive(task, raw, final, mode, number, frozen, expected):
    native = get(raw / "result.json")
    if native.get("exception_info") or not native.get("reward_valid") or native["verifier_environment_mode"] != "separate":
        raise RuntimeError(str(native.get("exception_info") or "Invalid native verifier result")[:1200])
    if digest(task) != frozen or (expected and native["task_checksum"] != expected):
        raise ValueError("Frozen task changed.")
    artifacts = raw / "artifacts/workspace/output"
    score = replay(task, artifacts, raw)
    if native["verifier_result"]["rewards"] != {"score": score}:
        raise ValueError("Harbor reward differs from the actual verifier output.")
    work = artifacts / "review.pdf"
    filing = get(artifacts / "filing.json") if (artifacts / "filing.json").is_file() else None
    details = get(raw / "verifier/reward-details.json")
    base = {"task_id": get(task / "task.json")["task_id"], "trial": number, "rollout": number, "mode": mode,
            "task_fingerprint": frozen, "task_checksum": native["task_checksum"], "harbor_trial_id": native["id"],
            "native_result_sha256": filehash(raw/"result.json"), "score": score, "status":"scored",
            "pdf_sha256": filehash(work) if work.is_file() else None,
            "filed_pdf_sha256": filing["sha256"] if filing else None}
    if "pass" in details:
        base["passed"] = details["pass"]
    if mode != "model":
        if score != (100 if mode == "oracle" else 0) or bool(filing) != (mode == "oracle"):
            raise ValueError(f"Failed {mode} control: {score} at {raw}")
        return base
    model = validate_session(task, raw, artifacts)
    base.update(model=model["model"], effort=model["resolved_effort"], provider=model["provider"],
                model_outcome=model["outcome"], outcome=model["outcome"], tool_calls=model["tool_calls"],
                tokens=model["tokens"], thread_id=model["thread_id"], turn_id=model["turn_id"],
                archive=os.path.relpath(final, ROOT))
    with TemporaryDirectory(dir=final.parent) as temp:
        stage = Path(temp) / "trial"
        stage.mkdir()
        shutil.copytree(raw / "agent", stage / "agent")
        shutil.copytree(raw / "verifier", stage / "verifier")
        if artifacts.is_dir():
            shutil.copytree(artifacts, stage / "artifacts")
        else:
            (stage / "artifacts").mkdir()
        shutil.copyfile(raw / "artifacts/manifest.json", stage / "artifacts/harbor-manifest.json")
        portable_harbor_result(raw/"result.json",stage/"harbor-result.json",task)
        put(stage / "result.json", base)
        stage.rename(final)
    return base


def retain_interrupted(raw, final):
    if not (raw / "result.json").is_file():
        return
    native = get(raw / "result.json")
    if not native.get("exception_info"):
        return
    target = final.parent / "interrupted" / raw.name
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        return
    with TemporaryDirectory(dir=target.parent) as temp:
        out = Path(temp) / "attempt"
        out.mkdir()
        for src, dest in (("agent","agent"),("artifacts/workspace/output","artifacts"),("verifier","verifier")):
            if (raw/src).is_dir():
                shutil.copytree(raw/src, out/dest)
        put(out/"interruption.json", {"counted_in_formal_panel":False, "harbor_trial_id":native["id"],
              "error":native["exception_info"]["exception_message"][:1000], "native_result_sha256":filehash(raw/"result.json")})
        out.rename(target)


async def one(task, mode, number, args, expected):
    task_id = get(task / "task.json")["task_id"]
    frozen = digest(task)
    final = args.archive_root / task.relative_to(ROOT/"task") / f"trial-{number}"
    final.parent.mkdir(parents=True, exist_ok=True)
    prefix = f"desk-{task_id[-2:]}-{mode}{number}-{frozen[:8]}-"
    locks = args.harbor_root / ".locks"
    locks.mkdir(exist_ok=True)
    with (locks/(prefix+"lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if mode == "model" and final.exists():
            saved = get(final/"result.json")
            if (saved["task_fingerprint"], saved["task_checksum"], saved["trial"]) != (frozen, expected, number):
                raise ValueError("Existing archive belongs to different task bytes or slot.")
            return saved
        for existing in sorted(args.harbor_root.glob(prefix+"*")):
            if (existing / "result.json").is_file() and not get(existing/"result.json").get("exception_info"):
                return await asyncio.to_thread(archive,task,existing,final,mode,number,frozen,expected)
        name = prefix + uuid4().hex[:8]
        agent = {"name":mode} if mode != "model" else {"import_path":"contract_desk_agent:DeskAgent", "model_name":MODEL}
        cfg = TrialConfig.model_validate({"task":{"path":str(task)}, "trial_name":name, "trials_dir":str(args.harbor_root), "agent":agent})
        print("START", name, file=sys.stderr, flush=True)
        raw = args.harbor_root/name
        try:
            await (await Trial.create(cfg)).run()
        finally:
            if mode == "model":
                retain_interrupted(raw, final)
        return await asyncio.to_thread(archive,task,raw,final,mode,number,frozen,expected)


async def run(args):
    args.harbor_root = args.harbor_root.resolve()
    args.archive_root = args.archive_root.resolve()
    args.harbor_root.mkdir(parents=True, exist_ok=True)
    report = args.report_root.resolve()
    tasks = retained_tasks(ROOT/"task"/FAMILY, EDITION, args.task)
    if args.task:
        report = report / tasks[0].parent.name
    report.mkdir(parents=True, exist_ok=True)
    trial_count = 2 * len(tasks)
    checks = {}
    if args.mode == "controls":
        slots = [(task, mode, 1) for task in tasks for mode in ("oracle", "nop")]
    else:
        prev = get(report/"native-controls.json")["controls"]
        for task in tasks:
            key = get(task/"task.json")["task_id"]
            rows = [r for r in prev if r["task_id"] == key]
            if len(rows) != 2 or {r["mode"]:r["score"] for r in rows} != {"oracle":100, "nop":0} or len({r["task_checksum"] for r in rows}) != 1 or {r["task_fingerprint"] for r in rows} != {digest(task)}:
                raise ValueError("Missing matching native control pair for "+key)
            checks[key] = rows[0]["task_checksum"]
        slots = [(task,"model",n) for n in (1,2) for task in tasks]
    sem = asyncio.Semaphore(args.jobs)
    async def limited(task,mode,n):
        async with sem:
            res = await one(task,mode,n,args,checks.get(get(task/"task.json")["task_id"]))
            print("VERIFIED",res["task_id"],mode,n,res["score"],file=sys.stderr,flush=True)
            return res
    results = await asyncio.gather(*(limited(*slot) for slot in slots),return_exceptions=True)
    errors = [str(r) for r in results if isinstance(r, BaseException)]
    if errors:
        raise SystemExit("\n".join(errors))
    for task in tasks:
        key = get(task/"task.json")["task_id"]
        if len({r["task_checksum"] for r in results if r["task_id"] == key}) != 1:
            raise ValueError("Task inputs changed across independent runs.")
    if args.mode == "controls":
        put(report/"native-controls.json",{"engine":"Harbor/Docker, separate verifier", "controls":results})
        return
    if any(len({r[key] for r in results}) != trial_count for key in ("thread_id", "turn_id", "harbor_trial_id")):
        raise ValueError("Formal trials must have distinct native and model identities.")
    mean = (sum(Decimal(str(r["score"])) for r in results) / trial_count).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    excluded = sorted(os.path.relpath(p, ROOT) for task in tasks
                      for p in (args.archive_root/task.relative_to(ROOT/"task")).glob("interrupted/*/interruption.json"))
    put(report/"model-evaluation.json", {"score":float(mean), "scale":100, "model":MODEL, "effort":"high",
         "edition":EDITION, "bridge_sha256":filehash(HERE/"contract_desk_agent.py"), "excluded_attempts":excluded,
         "aggregation":f"Equal-weight arithmetic mean of {trial_count} valid native trial scores", "trials":results})
    (report/"score.txt").write_text(f"{mean:.2f}\n")
    print(f"{mean:.2f}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--mode", choices=("controls","model"), required=True)
    cli.add_argument("--harbor-root", type=Path, required=True)
    cli.add_argument("--archive-root", type=Path, default=ROOT/"traj_and_artifacts")
    cli.add_argument("--report-root", type=Path, default=ROOT/"reports"/FAMILY/EDITION)
    cli.add_argument("--task", help="Run one retained stable task ID or topic slug. Single-task reports have a topic subdirectory.")
    cli.add_argument("--jobs", type=int, choices=range(1,7), default=4)
    asyncio.run(run(cli.parse_args()))
