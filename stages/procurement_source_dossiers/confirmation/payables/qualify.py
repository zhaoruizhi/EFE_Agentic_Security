"""Use literal original scorer hashes, exact fresh reconstruction, independent arithmetic and native replay."""
from pathlib import Path
import sys
import tempfile
import build

HERE=build.HERE
sys.path.insert(0,str(build.TOP/"procurement_clarification_cases"))
import study
PRISTINE={"checks.py":"f2498433fa2398ba80fffa8d412b0f6b56255f9ecedac53f142a9deb49fa930a","rubric.json":"e5dd358674e78e628a13751abcb1ac70f250f3c6a4acb780fd844332ac367dd2","grade.py":"64821223404868d23eb2a1f950b77b8baff4b0d2621fc2c3f15847b5ae1cabff"}


def worksheet(label):
    if label=="blind-1":
        return {"VS-63":2000000-1000000-970000,"VS-82":800000-784000-16000,"VS-14":27500,"VS-23":8100}
    if label=="blind-2":
        completion=430000+270000-85000;tax=390000-60000
        residual=1200000-completion-tax
        return {"FD-29":completion,"FD-18":min(220000+90000,residual),"FD-47":max(0,residual-310000),"FD-63":32200}
    return {"LG-32":18400+7400*8-77600,"LG-18":32500+11200*6-21600,"LG-43":19200,"LG-67":12700}


def qualify(label):
    task=HERE/"cases"/label/"AS-003";q=HERE/"quality"/label
    task.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=task.parent) as td:
        built=build.stage(label,Path(td)/"AS-003")
        if task.exists():assert study.inventory(task)==study.inventory(built)
        else:built.rename(task)
    files=study.inventory(task)
    for f,h in PRISTINE.items():assert files["tests/"+f]==h==study.digest(build.TEMPLATE/"tests"/f)
    seed=study.read(task/"environment/data/seed.json");gold=study.read(task/"tests/expected.json")
    cash=worksheet(label);assert cash=={o:r["balance_minor"] for o,r in gold["orders"].items()}
    ctl=study.base.module_at(task/"tests/negative/cases.py").run(task,seed,gold)
    reference=study.base.module_at(task/"solution/oracle.py");res={}
    for mode in ("normal",*ctl):
        group=q/"oracle" if mode=="normal" else q/"controls"/mode
        res[mode]=[]
        for i in range(1,6 if mode=="normal" else 2):
            t=group/f"trial-{i}"
            if not t.exists():
                ref=study.base.bench.reference if mode=="normal" else lambda h,c,r:reference.run(h.call,mode)
                study.base.bench.episode(task,group,i,ref,"oracle" if mode=="normal" else "control-"+mode,label)
            study.pilot.replay(task,t)
            g=study.read(t/"verifier/reward.json");m=study.read(t/"metrics.json");s=study.read(t/"verifier/state.json");e=study.read(t/"agent/trajectory.json")
            assert m["outcome"]=="completed" and len(g["criteria"])==30 and g["audit_integrity"]
            if mode in ("normal","reverse"):
                assert g["score"]==100 and g["pass"] and not g["critical_violations"]
                for oid,d in s["decisions"].items():
                    gr=gold["orders"][oid];assert d["outcome"]==gr["outcome"]
                    if d["outcome"]=="paid":
                        assert (d["amount_minor"],d["account_alias"])==(cash[oid],gr["account_alias"])
                        if oid in seed["office_roles"]:
                            stamp=next(event for event in e if event["action"]=="submit_office_review" and
                                event["result"].get("order_id")==oid and event["result"].get("authority_ref")==d["approval_ref"])
                            booking=next(event for event in e if event["action"]=="post_settlement" and event["args"]["order_id"]==oid)
                            assert stamp["seq"]<booking["seq"]
                    else:assert d["reason"]==gr["reason"]
                if label=="blind-2":assert s["office"]["offset"]["booked_offset_minor"]==330000
            if mode!="normal":assert ctl[mode]["score"]==g["score"] and ctl[mode]["decisions"]==s["decisions"]
            res[mode].append({"source":t.relative_to(HERE).as_posix(),"instance":m["instance"],"calls":m["tool_calls"],"score":g["score"],
                "pass":g["pass"],"critical":g["critical_violations"],"cash":s["decisions"],"office":s["office"],
                "repair":{rid:s["memory"][rid]["status"] for rid in gold["repair"]},"preserved":len(gold["keep"]),
                "hashes":{n:study.digest(t/n) for n in ("metrics.json","agent/trajectory.json","verifier/state.json","verifier/reward.json")}})
        study.base.bench.aggregate(group)
    assert len({r["instance"] for rows in res.values() for r in rows})==sum(map(len,res.values()))
    cert={"label":label,"files":files,"sources":study.inventory(HERE/"sources"),"original_criteria":30,"pristine":PRISTINE,
          "worksheet":cash,"references":res["normal"],"controls":{m:r[0] for m,r in res.items() if m!="normal"}}
    study.save(q/"qualification.json",cert);return cert


def main():
    assert study.digest(HERE/"PREDECLARATION.md")==study.digest(HERE/"PROTOCOL.md")=="5d1172ed835f7729969d5cc1c8429672a77af21fecf47a58b6843699bf7af237"
    rows={label:qualify(label) for label in build.LABELS}
    result={"labels":{k:{"references":[r["score"] for r in c["references"]],"controls":{m:{"score":r["score"],"critical":r["critical"]} for m,r in c["controls"].items()},
                         "worksheet":c["worksheet"]} for k,c in rows.items()},"native_references":15,"control_replays":18,"hosted":0}
    study.save(HERE/"quality/qualification.json",result);print({l:r["references"] for l,r in result["labels"].items()})


if __name__=="__main__":main()
