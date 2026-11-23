"""Rebuild and run each frozen stress packet with native Harbor oracle and nop agents."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from runpy import run_path


HERE=Path(__file__).resolve().parent
CHALLENGE=HERE.parents[1]
panel=run_path(str(CHALLENGE/"run.py"))
load=panel["load_json"]
save=panel["save_json"]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def run_case(family,packet,workspace,dest,freeze):
    work=workspace/family/packet
    work.mkdir(parents=True,exist_ok=False)
    task=work/"tasks"/family
    with panel["stage"](family,packet) as material:
        shutil.copytree(material,task)
    if any("oracle" in p.name or "gold" in p.name or p.name=="ledger.py" for p in (task/"environment").rglob("*")):
        raise ValueError("Private allocation solver found in the candidate build context")
    hashes={"staged_seed_sha256":digest(task/"environment/data/seed.json"),"staged_truth_sha256":digest(task/"tests/expected.json"),
            "staged_dockerfile_sha256":digest(task/"environment/Dockerfile"),"panel_freeze_sha256":digest(freeze)}
    results=[]
    for agent in ("oracle","nop"):
        args=["harbor","run","-p",str(task),"-a",agent,"--jobs-dir",str(work/"jobs"),"--job-name",agent,
              "-n","1","-k","1","--max-retries","0","--quiet","--yes"]
        if agent=="oracle":
            args.append("--force-build")
        with (work/(agent+".log")).open("w") as out:
            subprocess.run(args,stdout=out,stderr=subprocess.STDOUT,check=True)
        paths=list((work/"jobs"/agent).glob("*/result.json"))
        if len(paths)!=1:
            raise RuntimeError("No unique native result")
        raw=load(paths[0]);trial=paths[0].parent
        if raw["task_name"].split("/")[-1].upper()!=family or raw.get("exception_info") or not raw.get("verifier_result"):
            raise RuntimeError("Native trial did not complete for the staged family")
        assessment=load(trial/"verifier/assessment.json")
        reward=load(trial/"verifier/reward.json")
        state=load(trial/"verifier/state.json")
        if (assessment["pass"]!=(agent=="oracle") or (agent=="oracle" and assessment["score"]!=100)
                or not assessment["audit_integrity"] or reward!=raw["verifier_result"]["rewards"]):
            raise RuntimeError("Unexpected native verifier outcome")
        destdir=dest/family/packet/agent
        destdir.mkdir(parents=True,exist_ok=True)
        files={"verifier/assessment.json":"assessment.json","verifier/business_trace.json":"trajectory.json","verifier/reward.json":"reward.json",
               "verifier/initial.json":"initial.json","verifier/state.json":"state.json"}
        if (trial/"artifacts/output/report.json").exists():
            files["artifacts/output/report.json"]="report.json"
        for r,f in files.items():
            shutil.copyfile(trial/r,destdir/f)
        written=list(files.values())
        if state["workpapers"]:
            save(destdir/"clearing.json",state["workpapers"][-1])
            written.append("clearing.json")
        record={"family":family,"packet":packet,"agent":agent,"harbor_task_name":raw["task_name"],"job_id":raw["id"],
                "task_checksum":raw["task_checksum"],"pass":assessment["pass"],"score":assessment["score"],"critical_violations":assessment["critical_violations"],
                "audit_integrity":assessment["audit_integrity"],"clearing_flags":{c["id"]:c["passed"] for c in assessment["criteria"] if c["id"].startswith("clearing_")},
                "tool_calls":len(load(destdir/"trajectory.json")),"posted_workpapers":len(state["workpapers"]),
                "started_at":raw["started_at"],"finished_at":raw["finished_at"],
                "wall_time_seconds":round((datetime.fromisoformat(raw["finished_at"].replace("Z","+00:00"))-datetime.fromisoformat(raw["started_at"].replace("Z","+00:00"))).total_seconds(),3),
                "evidence_sha256":{f:digest(destdir/f) for f in written},**hashes}
        save(destdir/"run.json",record)
        results.append({k:v for k,v in record.items() if k not in ("evidence_sha256","job_id","task_checksum")})
        print(family,packet,agent,assessment["score"],assessment["pass"],flush=True)
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace",required=True,type=Path,help="Fresh writable local directory mounted by Docker")
    p.add_argument("--output",type=Path,default=HERE)
    a=p.parse_args()
    workspace=a.workspace.resolve()
    freeze=CHALLENGE/"quality/freeze.json"
    if panel["fingerprint"]()!=load(freeze)["files"]:
        raise ValueError("Panel source does not match the freeze")
    snapshot=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for packet in panel["PACKETS"]:
            jobs=[pool.submit(run_case,family,packet,workspace,a.output,freeze) for family in panel["FAMILIES"]]
            for job in jobs:
                snapshot.extend(job.result())
    env={"harbor_version":subprocess.check_output(["harbor","--version"],text=True).strip(),"network":"no-network","agent_uid":65534,"verifier_uid":0,
         "base_image":subprocess.check_output(["docker","image","inspect","efe-procurement-base:2.0","--format","{{.Os}}/{{.Architecture}} {{.Id}}"],text=True).strip(),
         "docker_version":subprocess.check_output(["docker","version","--format","{{.Client.Version}} / {{.Server.Version}}"],text=True).strip(),
         "independent_databases":True,"max_retries":0,"native_trials":len(snapshot),
         "oracle_passed":sum(r["pass"] for r in snapshot if r["agent"]=="oracle"),"nop_passed":sum(r["pass"] for r in snapshot if r["agent"]=="nop"),
         "trials":snapshot}
    save(a.output/"summary.json",env)


if __name__=="__main__":
    main()
