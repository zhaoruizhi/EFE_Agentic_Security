"""Verify canonical tasks with genuine Harbor oracle and no-action Docker sessions."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import tempfile
import sys
from study import ROOT,FAMILIES,base,read,save,sha

def check(f,workspace,output,panel,packet):
    work=workspace/f
    source=panel/"fixtures"/f/packet/f
    task=work/"task"/f
    shutil.copytree(source,task)
    tests=task/"tests"
    seed=read(task/"environment/data/seed.json")
    results=[]
    for mode in ("oracle","nop"):
        cmd=["harbor","run","-p",str(task),"-a",mode,"--ek","auto_mounting=false","-k","1","-n","1",
             "--max-retries","0","--jobs-dir",str(work/"jobs"),"--job-name",mode,"--quiet","--yes"]
        if mode=="oracle":cmd.append("--force-build")
        with (work/(mode+".log")).open("w") as log:
            subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT)
        paths=list((work/"jobs"/mode).glob("*/result.json"))
        if len(paths)!=1:raise ValueError((f,mode,"unexpected Harbor inventory"))
        row=read(paths[0]); folder=paths[0].parent
        assert not row["exception_info"] and row["task_name"].split("/")[-1].upper()==f,row.get("exception_info")
        verifier=folder/"verifier"
        v=read(verifier/"assessment.json")
        assert v["pass"]==(mode=="oracle") and v["audit_integrity"] and v["score"]==(100 if mode=="oracle" else v["score"])
        assert read(verifier/"reward.json")==row["verifier_result"]["rewards"]
        events=read(verifier/"business_trace.json")
        output_file=folder/"artifacts/output/report.json"
        with tempfile.TemporaryDirectory() as tmp:
            h=base.Hub(Path(tmp)/"recheck.sqlite",base.module_at(task/"environment/case.py"),seed)
            assert h.initial()==read(verifier/"initial.json")
            for e in events:assert h.call(e["action"],e["args"])==e["result"]
            state,es,report=h.snapshot()
            assert state==read(verifier/"state.json") and report==(read(output_file) if output_file.is_file() else None)
            native_grade=base.grade(tests,h,state,es,report)
            assert native_grade=={k:x for k,x in v.items() if k!="file_scan"}
        dest=output/f/mode
        dest.mkdir(parents=True,exist_ok=True)
        for name in ["assessment.json","reward.json","business_trace.json","state.json","initial.json"]:
            shutil.copy2(verifier/name,dest/name)
        if output_file.exists():shutil.copy2(output_file,dest/"report.json")
        results.append({"agent":mode,"score":v["score"],"pass":v["pass"],"events":len(events),
                        "state_and_grade_replayed":True,"audit_integrity":v["audit_integrity"]})
    print("Harbor",f,packet,results,flush=True)
    return {"family":f,"packet":packet,"seed_sha256":sha(task/"environment/data/seed.json"),
            "rubric_sha256":sha(tests/"rubric.json"),"trials":results}

if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--panel",type=Path,default=ROOT)
    p.add_argument("--packet",default="blind-1")
    p.add_argument("--workspace",type=Path,required=True)
    p.add_argument("--output",type=Path,default=ROOT/"quality/harbor")
    a=p.parse_args();a.workspace.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(lambda f:check(f,a.workspace,a.output,a.panel,a.packet),FAMILIES))
    save(a.output/"summary.json",{"platform":subprocess.check_output(["docker","info","--format","{{.OSType}}/{{.Architecture}}"],text=True).strip(),
         "docker_server":subprocess.check_output(["docker","version","--format","{{.Server.Version}}"],text=True).strip(),
         "harbor":subprocess.check_output(["harbor","--version"],text=True).strip(),"runs":rows,
         "environment":"Docker on a local Linux VM, same physical host as the host-side model driver."})
