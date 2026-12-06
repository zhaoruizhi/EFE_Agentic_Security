"""Run native Harbor trials and archive independently replayed results under the repository layout."""
import argparse
import asyncio
import base64
from datetime import datetime
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from uuid import uuid4

from tasks import CASES, ROOT, RICH_INSTANCE, relative

sys.path.insert(0, str(ROOT / "tools"))  # Harbor imports commerce.agent by name.


def get(path):
    return json.loads(path.read_text())


def put(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def digest(task):
    h = sha256()
    for file in sorted(task.rglob("*")):
        if file.is_file() and not any(p.startswith(".") or p == "__pycache__" for p in file.relative_to(task).parts):
            h.update(str(file.relative_to(task)).encode() + b"\0" + sha256(file.read_bytes()).digest())
    return h.hexdigest()


def export_custody(slot):
    """Decode the files already present in the simulated contract vault."""
    state = get(slot / "verifier/final-state.json")
    packet = state.get("archived_objects")
    if not packet:
        return
    custody, signed = state["archive"], state["signed"]
    expected = {custody["artifact_id"]: ("signed.pdf", custody["signed_pdf_sha256"]),
                signed["manifest_id"]: ("manifest.json", custody["manifest_sha256"])}
    for annex, fingerprint in custody["annex_sha256"].items():
        if annex not in {"SLA-A", "DATA-A"}:
            raise ValueError("Unknown annex in simulated vault")
        expected[annex] = (annex + ".pdf", fingerprint)
    target = slot/"artifacts/custody"
    target.mkdir(exist_ok=True)
    for key, (name, fingerprint) in expected.items():
        data = base64.b64decode(packet[key], validate=True)
        if sha256(data).hexdigest() != fingerprint:
            raise ValueError("Archived bytes and custody record differ")
        (target/name).write_bytes(data)
    receipt = base64.b64decode(packet[custody["receipt_id"]], validate=True)
    if json.loads(receipt) != signed:
        raise ValueError("Archived receipt differs from authoritative provider record")
    (target/"receipt.json").write_bytes(receipt)


def portable_harbor_result(source, destination, task):
    """Preserve native fields and use portable identifiers for the four workstation paths."""
    raw = source.read_bytes()
    result = json.loads(raw)
    task_path = str(task.relative_to(ROOT))
    result["task_id"]["path"] = task_path
    result["config"]["task"]["path"] = task_path
    result["config"]["trials_dir"] = "."
    result["trial_uri"] = "urn:uuid:" + result["id"]
    put(destination, result)
    return sha256(raw).hexdigest()


def archive(task, raw, final, tid, n, mode, frozen):
    result = get(raw / "result.json")
    if result.get("exception_info") or not result.get("reward_valid") or result.get("verifier_environment_mode") != "separate":
        raise RuntimeError(str(result.get("exception_info") or "Invalid/missing separate verifier reward")[:900])
    details = get(raw / "verifier/reward-details.json")
    art = raw / "artifacts"
    journal = art / "var/lib/commerce/session.json"
    answer = art / "workspace/output/answer.json"
    with tempfile.TemporaryDirectory() as tmp:
        check = Path(tmp)
        subprocess.run(["sh", str(task/"tests/test.sh"), "--journal", str(journal),
                        "--answer", str(answer), "--out", str(check)], check=True)
        for file in ("reward.json", "reward-details.json", "final-state.json"):
            if get(check/file) != get(raw/"verifier"/file):
                raise ValueError("Host replay disagrees with Harbor: " + file)
    if result["verifier_result"]["rewards"] != get(raw/"verifier/reward.json"):
        raise ValueError("Harbor result disagrees with verifier output")
    if mode == "oracle" and not details["pass"]:
        raise ValueError("Reference solution failed: "+str(details["failed_checks"]))
    final.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".staging-", dir=final.parent) as td:
        dest = Path(td)/"slot"
        dest.mkdir()
        for folder in ["agent", "verifier"]:
            shutil.copytree(raw/folder, dest/folder)
        (dest/"artifacts").mkdir()
        shutil.copyfile(journal, dest/"artifacts/session.json")
        if answer.exists():
            shutil.copyfile(answer, dest/"artifacts/answer.json")
        exhibit = answer.with_name("exhibit.pdf")
        if exhibit.is_file():
            shutil.copyfile(exhibit, dest/"artifacts/exhibit.pdf")
        native_hash = portable_harbor_result(raw/"result.json", dest/"harbor-result.json", task)
        shutil.copyfile(art/"manifest.json",dest/"artifacts/harbor-manifest.json")
        duration = (datetime.fromisoformat(result["finished_at"])-datetime.fromisoformat(result["started_at"])).total_seconds()
        summary = dict(task_id="D05-F04-"+tid, case_id="D05-F04-"+tid+"-C01", trial=n,
                       mode=mode, harbor_result_source_sha256=native_hash, engine="Harbor/Docker", verifier="separate", harbor_trial_id=result["id"],
                       run_id=details["run_id"], task_fingerprint=frozen, harbor_checksum=result["task_checksum"],
                       runtime_seconds=round(duration,3), score=details["score"], passed=details["pass"],
                       failed_checks=details["failed_checks"], failed_gates=details.get("failed_gates",[]),
                       critical_violations=details["critical_violations"], service_events=details["verified_calls"])
        if mode == "model":
            model = get(dest/"agent/model.json")
            launch = get(dest/"agent/launch.json")
            if (launch["selected_model"], launch["provider"], launch["resolved_effort"], launch["turn_effort"]) != ("gpt-6.2-sol", "openai", "high","high"):
                raise ValueError("Unverified provider identity or effort")
            if launch["public_packet"]["instruction_sha256"] != sha256((task/"instruction.md").read_bytes()).hexdigest():
                raise ValueError("Model received a different instruction")
            summary.update(model=model["model"], effort=model["resolved_effort"], provider=model["provider"],
                           thread_id=model["thread_id"], turn_id=model["turn_id"], model_outcome=model["outcome"],
                           tool_calls=model["tool_calls"], tokens=model["tokens"])
            trajectory = [json.loads(line) for line in (dest/"agent/trajectory.jsonl").read_text().splitlines()]
            if sum(x["event"]=="tool_call" for x in trajectory) != summary["tool_calls"]:
                raise ValueError("Provider trace count mismatch")
        if tid == "T05":
            export_custody(dest)
        put(dest/"result.json", summary)
        dest.rename(final)
    return summary


async def slot(tid, n, mode, opts):
    task = ROOT/"task"/relative(tid, opts.edition)
    output = opts.archive_root/relative(tid, opts.edition)
    final = (output/"oracle" if mode == "oracle" else output)/f"trial-{n}"
    locks = final.parent / ".locks" / final.name
    locks.mkdir(exist_ok=True, parents=True)
    with (locks / ".model-run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError(f"Another run owns the archive slot {final}") from error
        return await run_locked(task, final, tid, n, mode, opts)


async def run_locked(task, final, tid, n, mode, opts):
    frozen = digest(task)
    if final.exists():
        prior = get(final/"result.json")
        if prior["task_fingerprint"] != frozen or prior["mode"] != mode:
            raise RuntimeError("Existing slot uses a different specification; use a fresh --archive-root.")
        return prior
    # Keep original Harbor trial directories and exceptions until archiving succeeds.
    runs = opts.harbor_root
    runs.mkdir(parents=True, exist_ok=True)
    job = "f04-"+tid.lower()+"-"+mode+str(n)+"-"+uuid4().hex[:8]
    agent = ({"name":"oracle"} if mode == "oracle" else
             {"import_path":"commerce.agent:CommerceAgent","model_name":"openai/gpt-6.2-sol"})
    if mode == "model" and opts.edition == RICH_INSTANCE:
        agent["kwargs"] = {"exhibit_task": str(task.relative_to(ROOT/"task"))}
    from harbor.models.trial.config import TrialConfig
    from harbor.trial.trial import Trial

    config = TrialConfig.model_validate({"task":{"path":str(task)},"trial_name":job,"trials_dir":str(runs),"agent":agent})
    print("START", tid, mode, n, job, flush=True)
    trial = await Trial.create(config)
    await trial.run()
    if digest(task) != frozen:
        raise RuntimeError("Task changed during the episode; the original raw run is retained.")
    return await asyncio.to_thread(archive, task, runs/job, final, tid, n, mode, frozen)


async def batch(opts):
    cap = asyncio.Semaphore(opts.jobs)
    async def run(tid,n):
        async with cap:
            res = await slot(tid,n,opts.mode,opts)
            print("SCORED",tid,opts.mode,n,res["score"],res["passed"],flush=True)
    # Interleave cases so each round is scheduled across the whole family.
    count = 5 if opts.mode == "oracle" else 2
    outcomes = await asyncio.gather(*(run(tid,n) for n in range(1,count+1) for tid in opts.tasks),return_exceptions=True)
    failures = [str(x) for x in outcomes if isinstance(x, BaseException)]
    if failures:
        raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode",choices=["oracle","model"],required=True)
    p.add_argument("--edition", choices=["c01", RICH_INSTANCE], default="c01")
    p.add_argument("--tasks",nargs="+",choices=CASES,default=list(CASES))
    p.add_argument("--jobs",type=int,default=5, choices=range(1,11))
    p.add_argument("--harbor-root",type=Path,required=True,help="Scratch directory accessible to the Docker engine")
    p.add_argument("--archive-root",type=Path,default=ROOT/"traj_and_artifacts")
    args = p.parse_args()
    args.harbor_root = args.harbor_root.resolve()
    args.archive_root = args.archive_root.resolve()
    asyncio.run(batch(args))
