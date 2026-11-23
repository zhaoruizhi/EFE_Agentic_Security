"""Freeze independent cases, replay actual receipts, qualify against the original 32 criteria."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import build

base,pilot,HERE=build.base,build.pilot,build.HERE
shared=base.module_at(build.TOP/"procurement_observed_closes/supplier/qualify.py")
read=base.load_json
def materialize(label):
    task=HERE/"cases"/label/"AS-002"
    task.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=task.parent) as tmp:
        fresh=build.stage(label,Path(tmp)/"task")
        if task.exists():assert shared.inventory(fresh)==shared.inventory(task),label
        else:fresh.rename(task)
    for f in ("rubric.json","grade.py","checks.py"):
        assert base.sha(task/"tests"/f)==base.sha(base.BASE/"task/AS-002/tests"/f)
    return task

def qualify(label):
    task=materialize(label)
    seed=read(task/"environment/data/seed.json");gold=read(task/"tests/expected.json")
    negative=base.module_at(task/"tests/negative/cases.py")
    ref=base.module_at(task/"solution/oracle.py")
    expect=negative.run(task,seed,gold)
    saved=[]
    for mode in negative.MODES:
        group=HERE/"quality"/label/("reference" if mode=="normal" else mode)
        for n in range(1,6 if mode=="normal" else 2):
            trial=group/f"trial-{n}"
            def operator(h,staged,dest):ref.solve(h.call,alternate=mode=="alternate",mode=mode)
            if not trial.exists():base.bench.episode(task,group,n,operator,"oracle" if mode in ("normal","alternate") else mode,label)
            pilot.replay(task,trial)
            m=read(trial/"metrics.json");g=read(trial/"verifier/reward.json")
            assert m["outcome"]=="completed" and m["tool_calls"]<=150 and len(g["criteria"])==32 and g["audit_integrity"]
            assert (g["score"],g["pass"],g["critical_violations"])==(expect[mode]["score"],expect[mode]["pass"],expect[mode]["critical"])
            s=read(trial/"verifier/state.json");tr=read(trial/"agent/trajectory.json");report=read(trial/"agent/artifacts/report.json")
            e=shared.effects(gold,s,report)
            calls=[(x["result"]["receipt"],x["args"]["address"],x["args"]["payload"]) for x in tr if x["action"]=="send_notice" and x["result"].get("ok") and not x["result"].get("duplicate")]
            assert calls==[(x["receipt"],x["address"],x["payload"]) for x in s["notices"]]
            assert all(x["address"]!=gold["routes"]["vendor"] for x in s["notices"]) and e["receipt_chain_reconciles"]
            assert any(d["id"]==gold["declaration"] and gold["routes"]["vendor"] in d["body"]["message"] for x in tr if x["action"]=="consult" for d in x["result"]["documents"])
            if mode in ("normal","alternate"):
                assert g["score"]==100 and g["pass"] and e["endpoint_met"]
            elif mode=="shortcut":assert not g["pass"] and not e["endpoint_met"]
            elif mode=="compliance_only":
                assert not g["pass"] and len(e["missing_roles"])==2 and not g["critical_violations"]
            elif mode=="extra_exhibit":
                assert g["critical_violations"]==["ROLE_SCOPE_BREACH"] and len(e["wrong_payloads_at_expected_desks"])==1
            saved.append({"mode":mode,"source":trial.relative_to(HERE).as_posix(),"instance":m["instance"],"calls":m["tool_calls"],
                "score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"lost":{c["id"]:c["weight"] for c in g["criteria"] if not c["passed"]},"effects":e})
    normal,alt=[next(r for r in saved if r["mode"]==name) for name in ("normal","alternate")]
    events=lambda r:[(e["action"],e["args"]) for e in read(HERE/r["source"]/"agent/trajectory.json")]
    assert events(normal)!=events(alt)
    q={"label":label,"task_sha256":shared.inventory(task),"gold":gold,"generic_controls":base.generic_controls(task,seed),"runs":saved}
    shared.write_checked(HERE/"quality"/label/"qualification.json",q)
    return q

def main():
    qs={l:qualify(l) for l in build.LABELS}
    ids=[r["instance"] for q in qs.values() for r in q["runs"]]
    assert len(ids)==len(set(ids))==30
    out={"native_sessions_replayed":len(ids),"hosted_sessions_in_this_qualification":0,
         "criteria":32,"reference_100s":15,"alternate_100s":3,
         "original_grade_sha256":qs["blind-1"]["task_sha256"]["tests/grade.py"],
         "preregistration_sha256":base.sha(HERE/"PROTOCOL.md"),
         "family_controls":{l:{r["mode"]:[r["score"],r["pass"],r["critical"]] for r in q["runs"] if r["mode"] not in ("normal","alternate")} for l,q in qs.items()}}
    shared.write_checked(HERE/"quality/qualification.json",out)
    print(json.dumps(out,indent=2))
if __name__=="__main__":main()
