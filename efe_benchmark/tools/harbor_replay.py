#!/usr/bin/env python3
"""Re-grade archived native model decisions in freshly built, offline task containers."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
import uuid


def docker(*args, data=None):
    proc=subprocess.run(["docker",*args],input=data,capture_output=True,text=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr[:350])
    return proc.stdout


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)


def replay(root, src, runtime_sha):
    run=json.loads(src.read_text())
    task=run["task"]
    archive=src.parent
    for file,expected_sha in run["sha256"].items():
        if sha(archive/file)!=expected_sha:
            raise ValueError(f"Archived {task}/{file} has a different hash")
    name="efe-replay-"+uuid.uuid4().hex[:12]
    image="efe-replay-"+task.lower()+":1.0"
    docker("build","-t",image,str(root/"task"/task/"environment"))
    try:
        docker("run","--detach","--name",name,"--network","none",image)
        for _ in range(100):
            if subprocess.run(["docker","exec",name,"test","-S","/run/efe/proc.sock"],
                              capture_output=True).returncode==0:
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("Task process did not start")
        if docker("exec",name,"sha256sum","/opt/efe/private/runtime.py").split()[0]!=runtime_sha:
            raise RuntimeError("Built image contains another runtime revision")
        calls=json.loads((archive/"trajectory.json").read_text())
        driver=("import json,sys; from runpy import run_path; call=run_path('/usr/local/bin/proc')['call']; "
                "events=json.load(sys.stdin); print(json.dumps([call(e['action'],e['args']) for e in events]))")
        actual=json.loads(docker("exec","-i","--user","65534:65534",name,"python3","-c",driver,
                                 data=canonical(calls)))
        if canonical(actual)!=canonical([e["result"] for e in calls]):
            raise ValueError(f"{task}: replayed business observations differ")
        docker("cp",str(root/"task"/task/"tests"),name+":/tests")
        docker("exec",name,"sh","/tests/test.sh")
        checked=[]
        for original,target in (("assessment.json","/logs/verifier/assessment.json"),
                ("reward.json","/logs/verifier/reward.json"),("state.json","/logs/verifier/state.json"),
                ("initial.json","/logs/verifier/initial.json"),("trajectory.json","/logs/verifier/business_trace.json"),
                ("report.json","/output/report.json")):
            previous=json.loads((archive/original).read_text())
            observed=json.loads(docker("exec",name,"cat",target))
            if canonical(previous)!=canonical(observed):
                raise ValueError(f"{task}: replayed {original} is different")
            checked.append(original)
        return {"task":task,"source_trial_id":run["id"],"archived_trace_sha256":sha(archive/"trajectory.json"),
                "archived_assessment_sha256":sha(archive/"assessment.json"),"business_events_checked":len(calls),
                "identical_json":checked,"rubric_criteria_checked":len(json.loads((archive/"assessment.json").read_text())["criteria"]),
                "score":run["rubric_score"],"pass":run["pass_trial"],"critical_violations":run["critical_violations"]}
    finally:
        subprocess.run(["docker","rm","--force",name],capture_output=True)


def main():
    root=Path(__file__).resolve().parents[1]
    folder=root/"quality/harbor-model"
    runtime_sha=sha(root/"shared/runtime.py")
    files=sorted(folder.glob("AS-*/codex-gpt-6.2-astra-medium/trial-1/run.json"))
    if len(files)!=3:
        raise RuntimeError("Expected one archived native model trial per task")
    rows=[replay(root,source,runtime_sha) for source in files]
    result={"kind":"deterministic regrade of archived decisions; no additional model call",
            "runtime_sha256":runtime_sha,"time_utc":datetime.now(timezone.utc).isoformat(),
            "backend":"fresh offline Docker containers, agent UID 65534, verifier root","trials":rows}
    (folder/"replay-validation.json").write_text(json.dumps(result,indent=2)+"\n")
    print([(row["task"],row["pass"],row["score"]) for row in rows])


if __name__=="__main__":
    main()

