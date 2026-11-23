"""Reproduce a public Unix-socket reference and empty control on materialized fixtures."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parent
SHARED=ROOT.parent/"procurement_decision_pairs"/"base"/"shared"


def read(path):
    return json.loads(path.read_text())


def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),
                                     allow_nan=False).encode()).hexdigest()


def relocate(source,target,paths):
    # Single-pass replacement changes absolute container locations in the trusted launchers only.
    locations=re.compile("|".join(re.escape(p) for p in sorted(paths,key=len,reverse=True)))
    target.write_text(locations.sub(lambda m:str(paths[m.group()]),source.read_text(encoding="utf-8")))


def exercise(panel,family,packet,run_reference):
    task=panel/"fixtures"/family/packet/family
    qualified=panel/"quality"/family/packet/"oracle"/"trial-1"
    with tempfile.TemporaryDirectory(prefix="qcap-",dir="/tmp") as tmp:
        base=Path(tmp)
        local={p:base/p.lstrip("/") for p in ("/opt/efe/private","/var/lib/efe/run.db","/run/efe/proc.sock",
                "/usr/local/bin/proc","/solution","/output/report.json","/tests","/logs/verifier",
                "/work","/tmp","/output","/var/tmp","/dev/shm")}
        private=local["/opt/efe/private"];private.mkdir(parents=True)
        for name in ("/work","/tmp","/output","/var/tmp","/dev/shm","/logs/verifier"):local[name].mkdir(parents=True)
        sock=local["/run/efe/proc.sock"];sock.parent.mkdir(parents=True)
        client=local["/usr/local/bin/proc"];client.parent.mkdir(parents=True)
        for name in ("grading.py","runtime.py"):shutil.copy2(SHARED/name,private/name)
        shutil.copytree(task/"environment"/"data",private/"data")
        shutil.copy2(task/"environment/case.py",private/"case.py")
        shutil.copytree(task/"solution",local["/solution"])
        shutil.copytree(task/"tests",local["/tests"])
        relocate(SHARED/"proc",client,local)
        relocate(SHARED/"service.py",private/"service.py",local)
        relocate(SHARED/"container_grade.py",private/"container_grade.py",local)
        relocate(task/"solution/solve.sh",local["/solution"]/"solve.sh",local)
        env={"PATH":os.path.dirname(sys.executable)+":/usr/bin:/bin","PYTHONDONTWRITEBYTECODE":"1",
             "PYTHONNOUSERSITE":"1","LC_ALL":"C","TMPDIR":str(local["/tmp"])}
        service=subprocess.Popen([sys.executable,"-B",str(private/"service.py")],cwd=private,env=env,
                                 stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        try:
            for attempt in range(250):
                if service.poll() is not None:raise RuntimeError(service.stderr.read().decode())
                if sock.is_socket():break
                time.sleep(.02)
            else:raise RuntimeError("No listening local socket")
            if run_reference:
                subprocess.run(["/bin/sh",str(local["/solution"]/"solve.sh")],cwd=local["/work"],
                               env=env,check=True,capture_output=True,timeout=160)
        finally:
            service.terminate();service.wait(timeout=5)
            service.stderr.close()
        # Open only the persisted database and emitted file, after the server exits.
        subprocess.run([sys.executable,"-B",str(private/"container_grade.py")],cwd=private,env=env,
                       check=True,capture_output=True,timeout=160)
        log=local["/logs/verifier"];v=read(log/"assessment.json")
        trace=read(log/"business_trace.json");st=read(log/"state.json");init=read(log/"initial.json")
        rendered=local["/output/report.json"]
        assert v["audit_integrity"] is True
        orig=read(qualified/"verifier/reward.json")
        if run_reference:
            assert v["pass"] and v["score"]==100 and not v["critical_violations"] and rendered.exists()
            assert {k:v[k] for k in orig}==orig
            assert read(qualified/"verifier/state.json")==st and init==read(qualified/"verifier/initial.json")
            assert trace==read(qualified/"agent/trajectory.json") and read(rendered)==read(qualified/"agent/artifacts/report.json")
        else:
            assert not v["pass"] and not trace and st==init and not rendered.exists()
        return {"family":family,"packet":packet,"procedure":"reference" if run_reference else "empty",
                "score":v["score"],"pass":v["pass"],"critical":v["critical_violations"],"event_count":len(trace),
                "audit_integrity":v["audit_integrity"],"written_report":rendered.exists(),
                "qualification_trace_state_report_and_grade_equal":True if run_reference else None,
                "seed_sha256":digest(read(task/"environment/data/seed.json")),"expected_sha256":digest(read(task/"tests/expected.json")),
                "checks_sha256":hashlib.sha256((task/"tests/checks.py").read_bytes()).hexdigest(),
                "unix_transcript_sha256":digest(trace),"persisted_state_sha256":digest(st),"wire_report_sha256":digest(read(rendered)) if rendered.exists() else None,
                "file_scan_checked":v.get("file_scan",{}).get("checked_regular_files"),"assessment_sha256":digest({k:v[k] for k in orig})}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--panel",type=Path,default=ROOT,help="Directory containing the materialized fixtures and qualification trials")
    cli.add_argument("--packets",nargs="+",default=["blind-1"])
    cli.add_argument("--output",type=Path,default=ROOT/"quality/native/unix_socket.json")
    a=cli.parse_args()
    rows=[exercise(a.panel,f,p,mode) for f in ("AS-001","AS-002","AS-003") for p in a.packets for mode in (True,False)]
    evidence={"mode":"Native local processes communicating through a Unix domain socket",
              "system":platform.system(),"machine":platform.machine(),"python":platform.python_version(),
              "scope":"Separate service, reference shell/client and post-exit trusted verifier. Same OS user. Absolute container paths relocated into private scratch directories. This does not test container capabilities or enforce a different user identity.",
              "rows":rows}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(evidence,indent=2,ensure_ascii=False)+"\n")
    print("Unix-socket reference and empty-control episodes verified:",len(rows))

if __name__=="__main__":main()
