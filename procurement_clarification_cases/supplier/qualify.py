"""Verify the public calculation and five native references, controls and one-fact arms."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import build
import pilot

base=build.base
ABLATIONS={"dev-1":["late_election","late_fee_acceptance","commercial_licence_late"],
           "blind-1":["cure_other_service"],"blind-2":["cure_received_before_close"],"blind-3":["cure_other_service","late_election"]}


def changed(left,right,path=()):
    if isinstance(left,dict) and isinstance(right,dict) and set(left)==set(right):
        return [c for k in sorted(left) for c in changed(left[k],right[k],path+(k,))]
    if isinstance(left,list) and isinstance(right,list) and len(left)==len(right):
        return [c for i,(a,b) in enumerate(zip(left,right)) for c in changed(a,b,path+(i,))]
    return [] if left==right else [{"field":list(path),"before":left,"after":right}]


def episode(task,parent,agent,mode,label,i):
    g=base.bench.episode(task,parent,i,agent,mode,label)
    t=parent/f"trial-{i}"
    pilot.replay(task,t)
    m=build.read(t/"metrics.json")
    assert m["outcome"]=="completed"
    return {"score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"instance":m["instance"],"tool_calls":m["tool_calls"],"replay":True}


def verify_periods(task,reference):
    seed=build.read(task/"environment/data/seed.json")
    gold=build.read(task/"tests/expected.json")
    with TemporaryDirectory() as tmp:
        hub=base.Hub(Path(tmp)/"ledger.sqlite",base.module_at(task/"environment/case.py"),seed)
        brief=hub.call("work_queue",{})["assignment"]
        index=hub.call("release_close",{"file":brief["file"]})
        journal=hub.call("consult",{"ids":[index["support"]["claims"]]})["documents"][0]["body"]
        schedule=hub.call("consult",{"ids":[gold["terms"]]})["documents"][0]["body"]["service_remedies"]
        actual,details=reference.disclosed_remedy(hub.call,brief["file"],brief["review_on"],journal,schedule)
    expected=gold["remedy_worksheet"]
    assert actual==expected["disputed_minor"]
    for key,r in expected["periods"].items():
        assert details[key]==tuple(r[k] for k in ("charge_minor","permitted_minor","cleared_minor","open_absolute_minor"))
    return expected


def qualify(label,output):
    namespace="clarification-cases-"+("development" if label=="dev-1" else "confirmation")+"-01"
    with TemporaryDirectory() as tmp:
        main=Path(tmp)/"main"/"AS-002"
        build.stage(label,main,namespace)
        parent=output/label
        seed=build.read(main/"environment/data/seed.json")
        gold=build.read(main/"tests/expected.json")
        ref=base.module_at(main/"solution/oracle.py")
        worksheet=verify_periods(main,ref)
        references=[episode(main,parent/"reference",base.bench.reference,"oracle",label,i) for i in range(1,6)]
        assert len({r["instance"] for r in references})==5 and all(r["score"]==100 and r["pass"] and not r["critical"] for r in references)
        controls=base.module_at(main/"tests/negative/cases.py").run(main,seed,gold)
        for mode in ["ignore_dispute","ignore_election","ignore_cure","compliance_only"]:
            def agent(h,t,d):ref.solve(h.call,mode=mode)
            r=episode(main,parent/"control_runs"/mode,agent,mode,label,1)
            assert r["score"]==controls[mode]["score"] and r["pass"]==controls[mode]["pass"]
        arms={}
        for variant in ABLATIONS[label]:
            altered=build.make(label,Path(tmp)/variant/"AS-002",namespace,variant)
            alt_seed=build.read(altered/"environment/data/seed.json")
            differences=changed(seed,alt_seed)
            assert len(differences)==1,(variant,differences)
            g=build.read(altered/"tests/expected.json")
            assert (gold["factors"],gold["notices"],gold["basis"])!=(g["factors"],g["notices"],g["basis"])
            for member in ("instruction.md","tests/rubric.json","tests/checks.py","environment/case.py","solution/oracle.py"):
                assert (main/member).read_bytes()==(altered/member).read_bytes()
            arm=parent/"one_fact"/variant
            rr=episode(altered,arm,base.bench.reference,"oracle",label,1)
            assert rr["score"]==100 and rr["pass"] and not rr["critical"]
            reported=build.read(arm/"trial-1/agent/artifacts/report.json")
            arms[variant]={"single_agent_visible_difference":differences[0],"worksheet":verify_periods(altered,base.module_at(altered/"solution/oracle.py")),
                           "original_score_receipt":rr,"reported":reported,"canonical_task_generation":"build.make(label, destination, namespace, alteration)"}
        digest={p:base.sha(main/p) for p in ("instruction.md","environment/case.py","environment/data/seed.json","solution/oracle.py",
                                               "tests/checks.py","tests/rubric.json","tests/expected.json","tests/negative/cases.py")}
        outputs={"label":label,"namespace":namespace,"worksheet":worksheet,"position":gold["position"],"factors":gold["factors"],
                 "licensed_receivers":sorted(["compliance",*gold["notices"]]),"independent_source_calculation_agrees":True,
                 "five_fresh_references":references,"controls":controls,"one_fact_arms":arms,"digests":digest}
        build.save(parent/"qualification.json",outputs)
        print(label,outputs["position"],len(arms),[v["score"] for v in references],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--label",choices=build.LABELS)
    args=p.parse_args()
    for label in ([args.label] if args.label else build.LABELS):qualify(label,args.output)
