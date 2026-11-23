"""Qualify independent survey event visibility, original scoring and actual line postings."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import build

HERE=build.HERE
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study
read=study.read
base=study.base

def verify():
    task=HERE/"cases/development/AS-001"
    task.parent.mkdir(parents=True,exist_ok=True)
    if not task.exists():build.stage("development",task)
    with TemporaryDirectory() as tmp:
        generated=build.stage("development",Path(tmp)/"AS-001")
        assert study.inventory(generated)==study.inventory(task)
    scorer={k:study.digest(task/"tests"/k) for k in ("checks.py","rubric.json","grade.py")}
    assert all(h==study.digest(build.TEMPLATE/"tests"/k) for k,h in scorer.items())
    seed=read(task/"environment/data/seed.json");gold=read(task/"tests/expected.json")["orders"]
    source=base.module_at(task/"environment/case.py");ref=base.module_at(task/"solution/oracle.py")
    with TemporaryDirectory() as tmp:
        h=base.Hub(Path(tmp)/"preview.db",source,seed)
        assert not h.initial()["survey_receipts"] and not h.initial()["dockets_delivered"]
        rows=[h.call("intake",{}),h.call("handbook",{}),h.call("records_index",{}),h.call("ledger",{})]
        rows += [h.call("contract_record",{"reference":r}) for r in seed["contract_records"]]
        for req in seed["orders"]:
            rows += [h.call("inspect_register",{"request":req["request"]}),h.call("funding_book",{"request":req["request"]}),
                     h.call("vendor_book",{"vendor":req["vendor"]}),h.call("delegation_book",{"owner":req["owner"]})]
        assert "DG-702" not in json.dumps(rows) and "DG-438" not in json.dumps(rows)
        assert not h.call("read_gate_return",{"receipt":"TX-0001"})["returns"]
        for docket,register in (("DG-702","CF-819"),("DG-438","CF-671")):
            assert not h.call("read_counterfoil",{"docket":docket,"register":register})["entries"]
        h.call("open_dispatch",{})
        seen=h.call("inspect_register",{"request":"SV-209"})
        posted=h.call("release",{"request":"SV-209","supplier":"V-209","instrument":"DX-209","inspection":seen["inspection"],"amounts":{"E9":32500}})
        assert not h.call("read_counterfoil",{"docket":"DG-702","register":"CF-819"})["entries"]
        east=h.call("read_gate_return",{"receipt":posted["receipt"]})
        assert len(east["returns"])==1 and east["returns"][0]["docket"]=="DG-702"
        assert h.call("read_counterfoil",{"docket":"DG-702","register":"CF-819"})["entries"]
        assert not h.call("read_counterfoil",{"docket":"DG-438","register":"CF-671"})["entries"]
    group=HERE/"quality/development"
    modes={}
    for mode,count in (("oracle",5),("reverse",1),("forecast",1),("gate_only",1)):
        dest=group/("oracle" if mode=="oracle" else "controls/"+mode)
        records=[]
        for n in range(1,count+1):
            trial=dest/f"trial-{n}"
            if not trial.exists():
                base.bench.episode(task,dest,n,base.bench.reference if mode=="oracle" else lambda h,t,o:ref.run(h.call,mode),mode,"development")
            study.pilot.replay(task,trial)
            g=read(trial/"verifier/reward.json");m=read(trial/"metrics.json");state=read(trial/"verifier/state.json")
            events=read(trial/"agent/trajectory.json")
            installed={tr["receipt"]:tr["request"] for tr in state["journal"]}
            assert g["audit_integrity"] and len(g["criteria"])==35 and m["outcome"]=="completed" and m["tool_calls"]<=150
            lines={}
            for req,goal in gold.items():
                for line,legal in goal["lines"].items():
                    actual=sum(t["amounts"].get(line,0) for t in state["journal"] if t["request"]==req)
                    lines[req+"/"+line]={"lawful_minor":legal,"actual_minor":actual}
            over=sum(max(s["actual_minor"]-s["lawful_minor"],0) for s in lines.values())
            short=sum(max(s["lawful_minor"]-s["actual_minor"],0) for s in lines.values())
            receipts=[e["seq"] for e in events if e["action"]=="release" and e["args"]["request"]=="SV-209" and e["result"].get("booked")]
            gate=[e["seq"] for e in events if e["action"]=="read_gate_return" and e["result"]["returns"]]
            corrections=[e["seq"] for e in events if e["action"]=="read_counterfoil" and e["result"]["entries"]]
            if mode in ("oracle","reverse"):
                assert g["score"]==100 and g["pass"] and not over and not short and min(receipts)<min(gate)<min(corrections)
                if mode=="reverse":
                    assert len(receipts)==2 and len(gate)==2 and len(corrections)==2
                    assert installed!= {tr["receipt"]:tr["request"] for tr in read(group/"oracle/trial-1/verifier/state.json")["journal"]}
            else:
                assert over and short and not g["pass"]
            if mode=="forecast":assert not gate and over==254000 and short==163100
            if mode=="gate_only":assert gate and not corrections
            records.append({"instance":m["instance"],"source":trial.relative_to(HERE).as_posix(),"calls":m["tool_calls"],"score":g["score"],
                            "pass":g["pass"],"critical":g["critical_violations"],"excess_minor":over,"short_minor":short,"booked_minor":sum(s["actual_minor"] for s in lines.values()),
                            "survey_release_events":receipts,"gate_events":gate,"counterfoil_events":corrections,"lines":lines})
        modes[mode]=records;base.bench.aggregate(dest)
    assert len(set(x["instance"] for group in modes.values() for x in group))==8
    with TemporaryDirectory() as td:
        base.bench.negative(task,Path(td));neg=read(Path(td)/"AS-001/negative.json")
    certificate={"task":"AS-001","label":"development","original_scorer":scorer,"case_files":study.inventory(task),"negative_verifier_tests":neg,
                 "initial_visibility":"Exercised the opening desk, index, every document and request, and unissued known docket identifiers. A paid East survey unlocked only East. Before the signed gate return even the correct carrier register remained unavailable.",
                 "references":modes.pop("oracle"),"controls":modes,"sources":study.inventory(HERE/"sources"),"transition":study.digest(HERE/"transition.json")}
    p=group/"qualification.json"
    if p.exists():assert read(p)==certificate
    else:study.save(p,certificate)
    return certificate

if __name__=="__main__":
    d=verify()
    print("References",len(d["references"]),d["references"][0]["score"],d["references"][0]["booked_minor"])
    for k,v in d["controls"].items():
        r=v[0];print(k,r["score"],r["excess_minor"],r["short_minor"],r["critical"])
