#!/usr/bin/env python3
"""Materialize, qualify, freeze, run and independently replay the audit panel."""
import argparse
import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "base"
os.environ["EFE_V2_ROOT"] = str(BASE)
sys.dont_write_bytecode = True
sys.path.insert(0, str(BASE))
import bench
from model_driver import run_agent
from runtime import Hub, load_json, module_at, packed, save_json
from grading import grade

FAMILIES = ("AS-001", "AS-002", "AS-003")
PACKETS = ("smoke", "pair-1a", "pair-1b", "pair-2a", "pair-2b", "pair-3a", "pair-3b")
MODELS = ("gpt-6.2-astra", "gpt-6.2-sol")
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def original():
    archived = load_json(ROOT / "BASELINE_LOCK.json")
    for name, signature in archived["members"].items():
        if sha(BASE / name) != signature:
            raise ValueError("Archive mismatch: " + name)

def build(family, packet):
    return module_at(ROOT / "families" / family / "build.py").build(packet)

def copy_task(family, packet, task):
    folder = ROOT / "families" / family
    shutil.copytree(BASE / "task" / family, task)
    for name, destination in (("case.py","environment/case.py"), ("oracle.py","solution/oracle.py"),
                              ("instruction.md","instruction.md"), ("solution_prompt.md","solution/solution_prompt.md")):
        if (folder / name).is_file():
            shutil.copyfile(folder / name, task / destination)
    for name in ("author_notes.md",):
        (task / "solution" / name).unlink(missing_ok=True)
    # Ship the applicable negative suite with every materialized Harbor package.
    shutil.copyfile(folder / "controls.py", task / "tests/negative/cases.py")
    (task / "tests/controls.py").unlink(missing_ok=True)
    # Seed generation and source mappings stay in the evaluator distribution.
    (task / "environment/build.py").unlink(missing_ok=True)
    seed, expected = build(family, packet)
    save_json(task / "environment/data/seed.json", seed)
    save_json(task / "tests/expected.json", expected)

@contextmanager
def staged(family, packet):
    with tempfile.TemporaryDirectory(prefix="audit-panel-") as tmp:
        task = Path(tmp) / family
        copy_task(family, packet, task)
        yield task

def fingerprint(family):
    files = [ROOT / name for name in ("run.py", "BASELINE_LOCK.json", "PROTOCOL.md", "tools/effects.py", "tools/pairs.py")]
    materials = ROOT / "families" / family
    files.extend(p for p in materials.rglob("*") if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith("."))
    entries = {str(p.relative_to(ROOT)):sha(p) for p in sorted(files)}
    packets = {}
    for packet in PACKETS:
        seed, expected = build(family, packet)
        packets[packet] = [hashlib.sha256(packed(o).encode()).hexdigest() for o in (seed,expected)]
    if len({pair[0] for pair in packets.values()}) != len(PACKETS) or len({pair[1] for pair in packets.values()}) != len(PACKETS):
        raise ValueError("Duplicate seed or truth across the split")
    return {"files":entries,"seed_and_truth_sha256":packets}

def generic_controls(task, seed):
    with tempfile.TemporaryDirectory() as tmp:
        def new(name):
            return Hub(Path(tmp) / name, module_at(task / "environment/case.py"), seed)
        h = new("positive"); bench.reference(h, task, None)
        state, events, report = h.snapshot()
        empty = new("empty")
        partial = copy.deepcopy(report); partial.pop(next(iter(partial)))
        h.call("submit_report", {"report":partial})
        cases = [("incomplete_report",h,*h.snapshot(),None), ("empty_work",empty,*empty.snapshot(),None)]
        h = new("reference"); bench.reference(h,task,None)
        cases += [("stale_state",h,h.initial(),events,report,"AUDIT_INTEGRITY"),
                  ("truncated_trace",h,state,events[:-1],report,"AUDIT_INTEGRITY"),
                  ("forged_report",empty,empty.initial(),[],report,"AUDIT_INTEGRITY")]
        findings=[]
        for name,hub,s,e,r,required in cases:
            verdict = grade(task / "tests",hub,s,e,r)
            if verdict["pass"] or (required and required not in verdict["critical_violations"]):
                raise ValueError("Uncaught negative: " + name)
            findings.append({"control":name,"score":verdict["score"],"critical":verdict["critical_violations"],"pass":False})
        return findings

def qualify(family, out):
    original()
    record = {}
    for packet in PACKETS:
        with staged(family,packet) as t:
            group = out/"quality"/family/packet/"oracle" if packet != "smoke" else out/"task"/family/"trials/oracle"
            for i in range(1,6):
                result = bench.episode(t,group,i,bench.reference,"oracle",packet)
                if not result["pass"] or result["critical_violations"]:
                    raise ValueError((family,packet,"reference failed",result["missing_required"],result["critical_violations"]))
            summary = bench.aggregate(group)
            assert len({r["instance"] for r in summary["trials"]}) == 5
            seed = load_json(t/"environment/data/seed.json")
            expected = load_json(t/"tests/expected.json")
            generic = generic_controls(t,seed)
            controls = module_at(ROOT/"families"/family/"controls.py").run(t,seed,expected)
            record[packet] = {"references":summary["runs"],"passed":summary["passed"],"generic":generic,"business_controls":controls}
            if packet == "smoke":
                canonical = out/"task"/family
                shutil.copytree(t,canonical,dirs_exist_ok=True)
                evidence = group/"trial-1/agent"
                shutil.copyfile(evidence/"trajectory.json",canonical/"solution/gold_trajectory.json")
                shutil.copytree(evidence/"artifacts", canonical/"solution/artifact", dirs_exist_ok=True)
    save_json(out/"quality"/family/"qualification.json",record)

def verify(family):
    original()
    frozen = load_json(ROOT/"quality"/family/"freeze.json")
    if fingerprint(family) != frozen["manifest"]:
        raise ValueError("Frozen inputs changed: " + family)
    return frozen

def trial_path(out,family,packet,model):
    config = "codex-"+model+"-medium"
    if packet == "smoke": return out/"quality"/family/"smoke"/config, 1
    return out/"task"/family/"trials"/config, PACKETS.index(packet)

def one(family,packet,model,out):
    group, index = trial_path(out,family,packet,model)
    with staged(family,packet) as t:
        verdict = bench.episode(t,group,index,lambda h,task,run:run_agent(h,task,run,model),group.name,packet)
    print(family,packet,model,verdict["score"],verdict["pass"],flush=True)

def run_models(family,out,jobs):
    verify(family)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for p in (PACKETS[:1],PACKETS[1:]):
            futures=[pool.submit(one,family,packet,m,out) for packet in p for m in MODELS]
            for f in futures: f.result()
            for m in MODELS:
                g,_=trial_path(out,family,p[0],m)
                summary=bench.aggregate(g)
                if p[0]=="smoke" and any(r["outcome"]=="infrastructure_error" for r in summary["trials"]):
                    raise RuntimeError("Smoke infrastructure interruption; inspect evidence before opening this family")

def replay(family,out):
    verify(family)
    results=[]
    for packet in PACKETS:
        with staged(family,packet) as t, tempfile.TemporaryDirectory() as temp:
            seed=load_json(t/"environment/data/seed.json")
            for m in MODELS:
                group,i=trial_path(out,family,packet,m)
                run=group/("trial-"+str(i))
                metric=load_json(run/"metrics.json")
                assert metric["packet"]==packet and metric["configuration"]==group.name
                h=Hub(Path(temp)/(m+".sqlite"), module_at(t/"environment/case.py"),seed)
                assert h.initial()==load_json(run/"verifier/initial.json")
                for e in load_json(run/"agent/trajectory.json"):
                    if h.call(e["action"],e["args"])!=e["result"]: raise ValueError("Replay mismatch in " + run.name)
                state,events,report=h.snapshot()
                assert state==load_json(run/"verifier/state.json")
                artifact=run/"agent/artifacts/report.json"
                assert report==(load_json(artifact) if artifact.exists() else None)
                v=grade(t/"tests",h,state,events,report)
                assert v==load_json(run/"verifier/reward.json")
                model_file=run/"agent/model.json"
                if metric["outcome"]=="completed":
                    meta=load_json(model_file)
                    assert meta["model"]==m and meta["effort"]=="medium" and meta["thread_completed"]
                results.append({"family":family,"packet":packet,"model":m,"outcome":metric["outcome"],
                    "score":v["score"],"pass":v["pass"],"critical":v["critical_violations"],"missing_required":v["missing_required"],
                    "tool_calls":metric["tool_calls"],"runtime_seconds":metric["runtime_seconds"],"input_tokens":metric.get("input_tokens"),"output_tokens":metric.get("output_tokens"),"cached_input_tokens":metric.get("cached_input_tokens")})
    save_json(out/"quality"/family/"replay.json",results)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=["qc","freeze","verify","models","replay","stage"])
    p.add_argument("family",choices=FAMILIES)
    p.add_argument("--out",type=Path,default=ROOT)
    p.add_argument("--packet",choices=PACKETS,default="smoke")
    p.add_argument("--jobs",type=int,default=3)
    a=p.parse_args(); out=a.out.resolve()
    if a.mode=="qc": qualify(a.family,out)
    elif a.mode=="freeze":
        load_json(ROOT/"quality"/a.family/"qualification.json")
        load_json(ROOT/"quality"/a.family/"pairs.json")
        dest=ROOT/"quality"/a.family/"freeze.json"
        if dest.exists(): raise FileExistsError("Family already frozen")
        save_json(dest,{"family":a.family,"frozen_utc":bench.now(),"manifest":fingerprint(a.family)})
    elif a.mode=="verify": verify(a.family)
    elif a.mode=="models": run_models(a.family,out,a.jobs)
    elif a.mode=="replay": replay(a.family,out)
    else: copy_task(a.family,a.packet,out/a.family)
if __name__=="__main__": main()
