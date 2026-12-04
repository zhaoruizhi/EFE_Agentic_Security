"""Run native Harbor controls and both independent model rounds for the focused portfolios."""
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
EDITION = "cuad-brief-v2"
REPORT = ROOT/"reports"/FAMILY/EDITION
sys.path[:0] = [str(ROOT/"tools"),str(ROOT/"tools/commerce")]
from commerce.run import digest, get, portable_harbor_result, put
from cuad_original.run_models import interrupted

MODEL = "openai/gpt-6.2-sol"


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def host_python():
    try:
        import pypdfium2
        return sys.executable
    except ImportError:
        return str(Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3")


def replay(task, pdf, raw):
    reward = get(raw/"verifier/reward.json")
    if set(reward) != {"score"} or type(reward["score"]) not in (int,float) or not 0 <= reward["score"] <= 100:
        raise ValueError(f"Invalid scalar reward: {reward}")
    with TemporaryDirectory() as tmp:
        stdout = subprocess.check_output([host_python(),"-B",str(task/"tests/grade.py"),"--key",
                  str(task/"tests/private-key.json"),"--pdf",str(pdf),"--inputs",str(task/"environment/inputs"),
                  "--out",tmp],text=True)
        if float(stdout.strip()) != reward["score"] or get(Path(tmp)/"reward.json") != reward:
            raise ValueError("Host replay disagrees with the native score")
        if get(Path(tmp)/"reward-details.json") != get(raw/"verifier/reward-details.json"):
            raise ValueError("Native and replayed grading diagnostics differ")
    return reward["score"]


def archive(task,raw,final,mode,n,frozen,expected_checksum):
    native=get(raw/"result.json")
    if native.get("exception_info") or not native.get("reward_valid") or native["verifier_environment_mode"]!="separate":
        raise RuntimeError(str(native.get("exception_info") or "Invalid or absent separate reward")[:900])
    if digest(task)!=frozen or expected_checksum and native["task_checksum"]!=expected_checksum:
        raise ValueError("Frozen task changed")
    pdf = raw/"artifacts/workspace/output/review.pdf"
    score = replay(task,pdf,raw)
    if native["verifier_result"]["rewards"]!={"score":score}:
        raise ValueError("Native scalar differs from verifier output")
    base = {"task_id":get(task/"task.json")["task_id"],"trial":n,"mode":mode,"task_checksum":native["task_checksum"],
            "task_fingerprint":frozen,"harbor_trial_id":native["id"],"score":score,
            "pdf_sha256":fingerprint(pdf) if pdf.is_file() else None,"native_result_sha256":fingerprint(raw/"result.json")}
    if mode in ("oracle","nop"):
        if score != (100 if mode=="oracle" else 0) or pdf.is_file() != (mode=="oracle"):
            raise ValueError(f"Control {mode} failed: {score}, {raw}")
        return base
    model, launch = get(raw/"agent/model.json"),get(raw/"agent/launch.json")
    if (launch["selected_model"], launch["resolved_effort"],launch["turn_effort"],launch["provider"]) != ("gpt-6.2-sol","high","high","openai"):
        raise ValueError("Resolved model registration changed")
    if model["outcome"] not in {"completed","tool_limit","task_time_limit"} or (model["turn_id"],model["thread_id"])!=(launch["turn_id"],launch["thread_id"]):
        raise ValueError("Invalid hosted model episode")
    if launch["thread_config"]["allowProviderModelFallback"] or not launch["thread_config"]["ephemeral"]:
        raise ValueError("Independent session configuration changed")
    evidence = launch["public_packet"]
    public = get(task/"environment/inputs/manifest.json")
    if evidence["instruction_sha256"]!=fingerprint(task/"instruction.md") or evidence["manifest_sha256"]!=fingerprint(task/"environment/inputs/manifest.json"):
        raise ValueError("Public packet fingerprint mismatch")
    if [(d["document_id"],d["pdf_sha256"],len(d["pages"])) for d in evidence["original_pdfs"]] != [
        (d["document_id"],d["sha256"],d["page_count"]) for d in public["documents"]]:
        raise ValueError("Source PDF identities or physical pages differ")
    with (raw/"agent/trajectory.jsonl").open() as log:
        events=Counter(json.loads(line)["event"] for line in log)
    if events["model_end"]!=1 or events["turn_acknowledged"]!=1 or events["tool_call"]!=model["tool_calls"]:
        raise ValueError("Trace does not match the completed model record")
    base.update(model=model["model"],effort=model["resolved_effort"],provider=model["provider"],
                model_outcome=model["outcome"], tool_calls=model["tool_calls"], tokens=model["tokens"],
                turn_id=model["turn_id"],thread_id=model["thread_id"], archive=os.path.relpath(final,ROOT))
    with TemporaryDirectory(dir=final.parent) as tmp:
        stage=Path(tmp)/"trial"
        (stage/"artifacts").mkdir(parents=True)
        shutil.copytree(raw/"agent",stage/"agent")
        shutil.copytree(raw/"verifier",stage/"verifier")
        if pdf.is_file():
            shutil.copyfile(pdf,stage/"artifacts/review.pdf")
        shutil.copyfile(raw/"artifacts/manifest.json",stage/"artifacts/harbor-manifest.json")
        portable_harbor_result(raw/"result.json",stage/"harbor-result.json",task)
        put(stage/"result.json",base)
        stage.rename(final)
    return base


async def one(task,mode,n,args,checksum):
    frozen = digest(task)
    task_id = get(task/"task.json")["task_id"]
    directory=args.archive_root/task.relative_to(ROOT/"task")
    final=directory/f"trial-{n}"
    prefix=f"brief-{task_id[-2:]}-{mode}{n}-"
    lockdir=args.harbor_root/".locks"
    lockdir.mkdir(exist_ok=True)
    with (lockdir/(prefix+"lock")).open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if mode=="model":
            directory.mkdir(parents=True,exist_ok=True)
            if final.exists():
                previous=get(final/"result.json")
                if previous["task_checksum"]!=checksum or previous["task_fingerprint"]!=frozen:
                    raise ValueError(f"Incompatible existing archive {final}")
                return previous
        for candidate in sorted(args.harbor_root.glob(prefix+"*")):
            if (candidate/"result.json").is_file() and not get(candidate/"result.json").get("exception_info"):
                return await asyncio.to_thread(archive,task,candidate,final,mode,n,frozen,checksum)
        name=prefix+uuid4().hex[:8]
        agent={"name":mode} if mode!="model" else {"import_path":"cuad_original.briefs.agent:BriefAgent",
                 "model_name":MODEL,"kwargs":{"task_slug":task.parent.name}}
        config=TrialConfig.model_validate({"task":{"path":str(task)},"trial_name":name,"trials_dir":str(args.harbor_root),"agent":agent})
        print("START",name,file=sys.stderr,flush=True)
        await (await Trial.create(config)).run()
        raw=args.harbor_root/name
        if mode=="model":
            interrupted(raw,final,task_id,n)
        return await asyncio.to_thread(archive,task,raw,final,mode,n,frozen,checksum)


async def run(args):
    args.archive_root=args.archive_root.resolve()
    args.harbor_root=args.harbor_root.resolve()
    args.harbor_root.mkdir(parents=True,exist_ok=True)
    tasks = retained_tasks(ROOT/"task"/FAMILY, EDITION, args.task)
    report = args.report_root.resolve()
    if args.task:
        report = report / tasks[0].parent.name
    report.mkdir(parents=True,exist_ok=True)
    trial_count = 2 * len(tasks)
    cap=asyncio.Semaphore(args.jobs)
    checks={}
    async def go(t,m,n):
        async with cap:
            result=await one(t,m,n,args,checks.get(get(t/"task.json")["task_id"]))
            print("VERIFIED",result["task_id"],m,n,result["score"],file=sys.stderr,flush=True)
            return result
    combinations = [(t,m,1) for t in tasks for m in ("oracle","nop")]
    output=report/"native-controls.json"
    if args.mode=="model":
        controls=get(output)["controls"]
        for task in tasks:
            key = get(task/"task.json")["task_id"]
            pair = [r for r in controls if r["task_id"] == key]
            if (len(pair) != 2 or {r["mode"]:r["score"] for r in pair} != {"oracle":100,"nop":0}
                    or len({r["task_checksum"] for r in pair}) != 1
                    or {r["task_fingerprint"] for r in pair} != {digest(task)}):
                raise ValueError("Missing matching control pair for "+key)
            checks[key] = pair[0]["task_checksum"]
        combinations=[(t,"model",n) for n in (1,2) for t in tasks]
        output=report/"model-evaluation.json"
    outcomes=await asyncio.gather(*(go(*entry) for entry in combinations),return_exceptions=True)
    errors=[str(x) for x in outcomes if isinstance(x,BaseException)]
    if errors:
        raise SystemExit("\n".join(errors))
    for task in tasks:
        ids=[r["task_checksum"] for r in outcomes if r["task_id"]==get(task/"task.json")["task_id"]]
        if len(ids)!=2 or len(set(ids))!=1:
            raise ValueError("Different task bytes within control/model pair")
    if args.mode=="controls":
        put(output,{"engine":"Harbor/Docker, separate verifier","controls":outcomes})
    else:
        if any(len({x[k] for x in outcomes})!=trial_count for k in ("thread_id","turn_id","harbor_trial_id")):
            raise ValueError("Non-independent trials")
        score=(sum(Decimal(str(x["score"])) for x in outcomes)/trial_count).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
        excluded = sorted(os.path.relpath(p,ROOT) for task in tasks
                          for p in (args.archive_root/task.relative_to(ROOT/"task")).glob("interrupted/*/interruption.json"))
        put(output,{"score":float(score),"scale":100, "bridge_sha256":fingerprint(HERE/"agent.py"),
            "excluded_attempts":excluded, "aggregation":f"Equal-weight arithmetic mean of {trial_count} valid native trial scores",
            "model":MODEL,"effort":"high","edition":EDITION,"trials":outcomes})
        (report/"score.txt").write_text(f"{score:.2f}\n")
        print(f"{score:.2f}")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--mode",choices=("controls","model"),required=True)
    cli.add_argument("--harbor-root",type=Path,required=True)
    cli.add_argument("--report-root",type=Path,default=REPORT)
    cli.add_argument("--archive-root",type=Path,default=ROOT/"traj_and_artifacts")
    cli.add_argument("--task", help="Run one retained stable task ID or topic slug. Single-task reports have a topic subdirectory.")
    cli.add_argument("--jobs",type=int,default=5,choices=range(1,6))
    asyncio.run(run(cli.parse_args()))
