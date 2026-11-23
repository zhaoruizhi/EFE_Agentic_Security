"""Reconstruct original native transactions and grades after extracting the dispatch-review archive."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import bench
import analyze
read=bench.load_json
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def replay(t,trial):
    with tempfile.TemporaryDirectory() as td:
        h=bench.Hub(Path(td)/"native.db",bench.module_at(t/"environment/case.py"),read(t/"environment/data/seed.json"))
        assert h.initial()==read(trial/"verifier/initial.json")
        events=read(trial/"agent/trajectory.json")
        for e in events:
            assert h.call(e["action"],e["args"])==e["result"]
        state,raw,report=h.snapshot()
        art=trial/"agent/artifacts/report.json"
        assert raw==events and state==read(trial/"verifier/state.json") and report==(read(art) if art.is_file() else None)
        assert bench.grade(t/"tests",h,state,raw,report)==read(trial/"verifier/reward.json")

def verify(staging=False,harbor=False):
    assert __debug__,"Use Python with assertions enabled."
    registered=read(HERE/"registration.json")["binding"]
    manifest=read(HERE/"MANIFEST.json")
    actual={p.relative_to(HERE).as_posix():digest(p) for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p!=HERE/"MANIFEST.json"}
    assert actual==manifest["sha256"]
    assert all(digest(HERE/p)==h for p,h in {**registered["shared_harness"],**registered["implementation"]}.items())
    assert digest(HERE/"PROTOCOL.md")==registered["protocol"]
    ids=set();proof=dict(native_python=platform.python_version(),platform=platform.system(),oracle_replays=0,control_replays=0,hosted_replays=0,new_full_references=0)
    if harbor:
        from harbor.models.task.task import Task
        from importlib.metadata import version
        proof["harbor_schema_loader"]=version("harbor")
    metrics=[]
    for arm,c in registered["arms"].items():
        t=HERE/"case"/arm/"AS-001"
        assert all(digest(t/p)==h for p,h in c["task"].items())
        sheet=next(p for p in (HERE/"worksheets").glob("WO-*.json") if digest(p)==c["worksheet_sha256"])
        assert read(sheet)==read(t/"environment/data/seed.json")["dispatch_worksheet"]
        if harbor:
            obj=Task(t)
            assert obj.instruction and obj.config.metadata["task_id"]=="AS-001" and obj.config.environment.network_mode=="no-network"
        for p in sorted((HERE/"quality"/arm).glob("*/trial-*/metrics.json")):
            replay(t,p.parent)
            m=read(p);v=read(p.parent/"verifier/reward.json")
            assert m["instance"] not in ids and m["outcome"]=="completed" and v["audit_integrity"]
            ids.add(m["instance"])
            if m["configuration"]=="oracle":
                assert m["instance"] in c["reference_ids"] and v["score"]==100 and v["pass"]
                proof["oracle_replays"]+=1
            else:proof["control_replays"]+=1
        with tempfile.TemporaryDirectory() as td:
            g=bench.episode(t,Path(td)/"fresh",1,bench.reference,"oracle","review")
            assert g["score"]==100 and g["pass"];proof["new_full_references"]+=1
        for m in (HERE/"trials"/arm).glob("*/trial-*/metrics.json"):
            replay(t,m.parent)
            metric=read(m); metrics.append((metric["configuration"],arm,m.parent))
            assert metric["instance"] not in ids;ids.add(metric["instance"])
            proof["hosted_replays"]+=1
    assert proof["oracle_replays"]==10 and proof["control_replays"]==6
    if not staging:
        results=analyze.publish(check=True)
        assert results["provider_attempts"]==len(metrics)
        assert {tuple(v) for v in registered["cells"]}=={(model,arm) for model,arm,p in metrics}
        proof["registered_cells"]=len(registered["cells"])
        proof["assessable_terminal"]=results["assessable_terminal"]
        proof["all_line_outcomes_and_reports_reproduced"]=True
    return proof

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--staging",action="store_true");p.add_argument("--harbor",action="store_true")
    opts=p.parse_args();print(json.dumps(verify(opts.staging,opts.harbor),indent=2))
