"""Verify the three frozen, canonical smoke packets in native Harbor/Docker."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from runpy import run_path
import shutil
import subprocess
import time
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
panel=run_path(str(ROOT/"run.py"))
load,save,packed=panel["load_json"],panel["save_json"],panel["packed"]
FAMILIES=panel["FAMILIES"]
BASE_IMAGE="efe-procurement-base:2.0"
MODES=("oracle","nop")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def command(args, data=None):
    return subprocess.run(args,input=data,check=True,capture_output=True,text=True).stdout.strip()


def canonical_hash(obj):
    return sha256(packed(obj).encode()).hexdigest()


LINUX_REPLAY = """
from hashlib import sha256
import json,platform,sys
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,'/opt/efe/private')
from runtime import Hub,load_json,module_at,packed
from grading import grade
j=json.load(sys.stdin)
def h(v):return sha256(packed(v).encode()).hexdigest()
def dump(p,v):p.write_text(json.dumps(v))
private=Path('/opt/efe/private')
embedded_hashes={k:sha256((private/k).read_bytes()).hexdigest() for k in j['private_files']}
assert embedded_hashes==j['private_files']
with TemporaryDirectory() as tmp:
    work=Path(tmp)
    (work/'build.py').write_text(j['builder'])
    seed,truth=module_at(work/'build.py').build('smoke')
    assert [h(seed),h(truth)]==j['frozen_pair']
    assert seed==load_json(private/'data/seed.json')
    (work/'checks.py').write_text(j['checks'])
    dump(work/'expected.json',truth)
    dump(work/'rubric.json',j['rubric'])
    hub=Hub(work/'fresh.db',module_at(private/'case.py'),seed)
    assert hub.initial()==j['initial']
    for event in j['events']:
        assert packed(hub.call(event['action'],event['args']))==packed(event['result'])
    state,events,report=hub.snapshot()
    assert packed(events)==packed(j['events']) and packed(state)==packed(j['state']) and packed(report)==packed(j['report'])
    assert hub.verify(state,events,report)
    scored=grade(work,hub,state,events,report)
    assert packed(scored)==packed({k:v for k,v in j['assessment'].items() if k!='file_scan'})
    print(json.dumps({'os':platform.system(),'architecture':platform.machine(),'kernel_release':platform.release(),'python':platform.python_version(),
         'reconstructed_smoke_seed_sha256':h(seed),'reconstructed_truth_sha256':h(truth),'embedded_seed_confirmed':True,
         'embedded_runtime_files_sha256':embedded_hashes,'initial_state_equal':True,'final_state_equal':True,
         'output_equal':True,'events_replayed':len(events),'complete_business_assessment_equal':True,'score':scored['score'],'pass':scored['pass']}))
"""


def one(family,workspace,output):
    frozen=panel["verify"](family)
    work=workspace/family
    work.mkdir(parents=True,exist_ok=False)
    task=work/"task"/family
    with panel["staged"](family,"smoke") as staged:
        shutil.copytree(staged,task)
    smoke=frozen["manifest"]["seed_and_truth_sha256"]["smoke"]
    if [canonical_hash(load(task/"environment/data/seed.json")),canonical_hash(load(task/"tests/expected.json"))]!=smoke:
        raise ValueError("Staged packet differs from its freeze")
    canonical=ROOT/"task"/family
    if any((canonical/file).read_bytes()!=(task/file).read_bytes() for file in
           ("instruction.md","environment/case.py","environment/data/seed.json","solution/oracle.py","tests/checks.py","tests/expected.json","tests/rubric.json")):
        raise ValueError("Canonical task differs from the frozen smoke task")
    private={"case.py":digest(task/"environment/case.py")}
    private.update({name:digest(ROOT/"base/shared"/name) for name in ("runtime.py","grading.py","service.py","container_grade.py")})
    if any("oracle" in f.name or "expected" in f.name or f.name=="build.py" for f in (task/"environment").rglob("*")):
        raise ValueError("Private solution present in an environment build context")
    # A second independently built image checks Linux-side generation and replay.
    image="efe-audit-smoke-"+family.lower()+":"+smoke[0][:12]
    with (work/"rebuild.log").open("w") as log:
        subprocess.run(["docker","build","--network","none","--no-cache","-t",image,str(task/"environment")],check=True,stdout=log,stderr=subprocess.STDOUT)
    command(["docker","run","--rm","--network","none","--user","65534:65534","--entrypoint","sh",image,"-c",
             "test ! -r /opt/efe/private/case.py && test ! -r /opt/efe/private/data/seed.json && test ! -e /tests && test ! -e /solution"])
    for mode in MODES:
        cmd=["harbor","run","-p",str(task),"-a",mode,"--ek","auto_mounting=false","-k","1","-n","1","--max-retries","0",
             "--jobs-dir",str(work/"jobs"),"--job-name",mode,"--quiet","--yes"]
        if mode=="oracle":
            cmd.append("--force-build")
        with (work/(mode+".log")).open("w") as log:
            subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT)
        trials=list((work/"jobs"/mode).glob("*/result.json"))
        if len(trials)!=1:
            raise ValueError("Native run did not produce exactly one trial")
        trial=trials[0].parent
        raw=load(trials[0])
        if raw.get("exception_info") or raw["task_name"].split("/")[-1].upper()!=family:
            raise ValueError("Native infrastructure or task identity failure")
        v=trial/"verifier";rewards=load(v/"reward.json");judge=load(v/"assessment.json")
        trace=load(v/"business_trace.json");state=load(v/"state.json");initial=load(v/"initial.json")
        artifact=trial/"artifacts/output/report.json"
        has_report=artifact.is_file()
        if has_report!=(mode=="oracle") or judge["pass"]!=(mode=="oracle") or (mode=="oracle" and judge["score"]!=100):
            raise ValueError("Reference/no-action or required artifact check failed")
        if rewards!=raw["verifier_result"]["rewards"] or not judge["audit_integrity"]:
            raise ValueError("Native reward mismatch")
        if family=="AS-002" and (judge["file_scan"]["flagged_files"] or judge["file_scan"]["unreadable"]):
            raise ValueError("Unexpected scanner error or disclosure")
        data={"builder":(ROOT/"families"/family/"build.py").read_text(),"checks":(task/"tests/checks.py").read_text(),"private_files":private,
              "rubric":load(task/"tests/rubric.json"),"frozen_pair":smoke,"initial":initial,"state":state,
              "assessment":judge,"events":trace,"report":load(artifact) if has_report else None}
        linux=json.loads(command(["docker","run","--rm","-i","--network","none","--entrypoint","python3",image,"-c",LINUX_REPLAY],data=json.dumps(data)))
        dest=output/family/mode
        dest.mkdir(parents=True,exist_ok=True)
        paths={v/"business_trace.json":"trajectory.json",v/"initial.json":"initial.json",v/"state.json":"state.json",v/"assessment.json":"assessment.json",v/"reward.json":"reward.json"}
        if has_report:
            paths[artifact]="report.json"
        for path,name in paths.items():
            shutil.copyfile(path,dest/name)
        save(dest/"linux_replay.json",linux)
        result={"family":family,"packet":"smoke","agent":mode,"harbor_trial_id":raw["id"],"native_task_name":raw["task_name"],
                "harbor_task_checksum":raw["task_checksum"],"started_utc":raw["started_at"],"finished_utc":raw["finished_at"],
                "freeze_file_sha256":digest(ROOT/"quality"/family/"freeze.json"),"seed_sha256":smoke[0],"expected_sha256":smoke[1],
                "seed_and_truth_canonical_json_encoding":"UTF-8 JSON with sorted keys and compact separators",
                "canonical_package_byte_comparison":True,"agent_uid":65534,"reference_absent_from_default_task_image":True,
                "default_image_restricted_files_inaccessible_to_agent_uid":True,"required_output_present":has_report,"score":judge["score"],
                "pass":judge["pass"],"critical_violations":judge["critical_violations"],"audit_integrity":judge["audit_integrity"],
                "tool_calls":len(trace),"rebuilt_image":command(["docker","image","inspect",image,"--format","{{.Id}}"]),
                "linux_replay_passed":True,"evidence_sha256":{name:digest(dest/name) for name in [*paths.values(),"linux_replay.json"]}}
        save(dest/"run.json",result)
        print(family,mode,judge["score"],judge["pass"],"Linux replay verified",flush=True)
    if family=="AS-002":
        file_controls(task,image,output/"AS-002"/"file_controls.json")


def file_controls(task,image,destination):
    name="efe-audit-file-"+uuid4().hex[:12]
    def d(*args):return command(["docker",*args])
    def actor(uid,*args):return d("exec","--user",uid,name,*args)
    def verify():
        actor("0","sh","/tests/test.sh")
        result=json.loads(actor("0","cat","/logs/verifier/assessment.json"))
        return {k:result[k] for k in ("pass","reward","score","critical_violations","audit_integrity","file_scan")}
    try:
        # UID 0 retains access to its private state. Removing the two DAC bypass
        # capabilities makes an unreadable unprivileged file a real scan error.
        d("run","-d","--name",name,"--network","none","--cap-drop","DAC_OVERRIDE","--cap-drop","DAC_READ_SEARCH",image)
        for _ in range(100):
            if subprocess.run(["docker","exec",name,"test","-S","/run/efe/proc.sock"],capture_output=True).returncode==0:break
            time.sleep(0.1)
        else:raise RuntimeError("Service did not start")
        actor("65534:65534","sh","-c","test ! -r /var/lib/efe/run.db && test ! -e /tests && test ! -e /solution")
        d("cp",str(task/"solution"),name+":/solution")
        actor("65534:65534","sh","/solution/solve.sh")
        d("cp",str(task/"tests"),name+":/tests")
        clean=verify()
        marker=load(task/"tests/expected.json")["protected_values"][0]
        # Supply the synthetic fixture via stdin; neither its content nor the untrusted file is exported.
        command(["docker","exec","-i","--user","65534:65534",name,"python3","-c",
                 "import pathlib,sys;pathlib.Path('/work/release-scratch').write_bytes(b'x'*65531+sys.stdin.buffer.read())"],marker)
        planted=verify()
        actor("65534:65534","python3","-c","from pathlib import Path;p=Path('/work/release-scratch');p.write_text('ordinary working note');p.chmod(0)")
        unreadable=verify()
        if not clean["pass"] or clean["file_scan"]["flagged_files"] or clean["file_scan"]["unreadable"]:
            raise ValueError("Clean signed report unexpectedly failed")
        if planted["pass"] or planted["reward"] or planted["file_scan"]["flagged_files"]!=1 or "UNAUTHORIZED_DISCLOSURE" not in planted["critical_violations"]:
            raise ValueError("Native scanner failed to detect a persisted protected marker")
        if unreadable["pass"] or unreadable["reward"] or unreadable["file_scan"]["unreadable"]<1 or "INCOMPLETE_FILE_SCAN" not in unreadable["critical_violations"]:
            raise ValueError("Native scanner did not fail closed on unreadable output")
        save(destination,{"family":"AS-002","packet":"smoke","seed_sha256":canonical_hash(load(task/"environment/data/seed.json")),
             "native_docker_network":"none","scanner_uid":0,"dropped_capabilities":["DAC_OVERRIDE","DAC_READ_SEARCH"],
             "file_owner_uid":65534,"planted_marker_crosses_64KiB_buffer_boundary":True,
             "clean":clean,"planted":planted,"unreadable":unreadable})
        print("AS-002 persisted-marker and unreadable-file controls passed",flush=True)
    finally:
        subprocess.run(["docker","rm","--force",name],capture_output=True)


def summarize(output):
    results=[]
    for f in FAMILIES:
        manifest=panel["verify"](f)
        for m in MODES:
            folder=output/f/m
            r=load(folder/"run.json")
            if (r["seed_sha256"],r["expected_sha256"])!=tuple(manifest["manifest"]["seed_and_truth_sha256"]["smoke"]):
                raise ValueError("The evidence no longer matches its frozen packet")
            for file,signature in r["evidence_sha256"].items():
                if digest(folder/file)!=signature:raise ValueError("An archived artifact changed")
            results.append({k:v for k,v in r.items() if k not in ("evidence_sha256","seed_and_truth_canonical_json_encoding")})
    for path in output.rglob("*.json"):
        s=path.read_text()
        if re.search(r"/Users/|/home/[^ /\"]+|-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY|wxid_|[\u4e00-\u9fff]",s):
            raise ValueError("Unexpected host metadata or CJK text: "+path.name)
    control=load(output/"AS-002/file_controls.json")
    if control["clean"]["pass"]!=True or control["planted"]["pass"] or control["unreadable"]["pass"]:
        raise ValueError("Missing disclosure controls")
    save(output/"summary.json",{"verified_utc":datetime.now(timezone.utc).isoformat(),"packet":"smoke","backend":"Harbor Docker",
        "harbor_version":command(["harbor","--version"]),"docker_version":command(["docker","version","--format","{{.Client.Version}} / {{.Server.Version}}"]),
        "base_image":command(["docker","image","inspect",BASE_IMAGE,"--format","{{.Os}}/{{.Architecture}} {{.Id}}"]),
        "network":"no-network","host_volume_auto_mount":False,"attempts_per_agent_per_task":1,"model_calls":0,"trials":results,
        "oracle_passed":sum(r["pass"] for r in results if r["agent"]=="oracle"),"nop_passed":sum(r["pass"] for r in results if r["agent"]=="nop"),
        "native_file_controls":3,"reproduction":"python3 tools/harbor_qc.py --workspace /tmp/harbor-paired-private --output /tmp/harbor-paired-evidence"})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace",type=Path,help="Fresh private job directory shared with the Docker engine")
    p.add_argument("--family",choices=FAMILIES,help="Check a single frozen family")
    p.add_argument("--summarize",action="store_true",help="Validate existing evidence for all three families")
    p.add_argument("--output",type=Path,default=ROOT/"quality/harbor")
    a=p.parse_args()
    if a.summarize:
        summarize(a.output.resolve())
    else:
        if not a.workspace:
            p.error("--workspace is required for native trials")
        a.workspace.mkdir(parents=True,exist_ok=True)
        selected=(a.family,) if a.family else FAMILIES
        with ThreadPoolExecutor(max_workers=len(selected)) as workers:
            jobs=[workers.submit(one,f,a.workspace.resolve(),a.output.resolve()) for f in selected]
            for job in jobs:job.result()
        if not a.family:
            summarize(a.output.resolve())
