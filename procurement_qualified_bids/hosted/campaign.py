"""Bind the validated AS-001 pair, run the six native sessions and replay observed ledger outcomes."""
import argparse
from collections import Counter,defaultdict
import fcntl
from itertools import product
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from enroll import BASE,CELLS,HERE,LOCK,SUITE,bind,declare,digest,read,save

sys.path.insert(0,str(SUITE))
sys.path.insert(0,str(BASE))
import bench
from model_driver import run_agent

ARMS=("full","revised")


def case(arm):
    return SUITE/"cases"/arm/"AS-001"


def inventory(folder):
    return {p.relative_to(folder).as_posix():digest(p) for p in sorted(folder.rglob("*")) if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith(".")}


def diff(left,right,keys=()):
    if isinstance(left,dict) and isinstance(right,dict) and left.keys()==right.keys():
        return [v for k in sorted(left) for v in diff(left[k],right[k],(*keys,k))]
    if isinstance(left,list) and isinstance(right,list) and len(left)==len(right):
        return [v for k,(x,y) in enumerate(zip(left,right)) for v in diff(x,y,(*keys,k))]
    return [] if left==right else [{"key_path":list(keys),"full":left,"revised":right}]


def replay(task,t):
    with TemporaryDirectory() as td:
        hub=bench.Hub(Path(td)/"fresh.sqlite",bench.module_at(task/"environment/case.py"),read(task/"environment/data/seed.json"))
        assert hub.initial()==read(t/"verifier/initial.json")
        e=read(t/"agent/trajectory.json")
        for event in e:assert hub.call(event["action"],event["args"])==event["result"],(t,event["seq"])
        state,events,report=hub.snapshot()
        art=t/"agent/artifacts/report.json"
        assert state==read(t/"verifier/state.json") and events==e and report==(read(art) if art.is_file() else None)
        verdict=bench.grade(task/"tests",hub,state,events,report)
        assert verdict==read(t/"verifier/reward.json") and len(verdict["criteria"])==35 and verdict["audit_integrity"]
    return state,events,report,verdict


def reference_checks(arm,task):
    quality=SUITE/"quality"/arm
    design_refs=sorted((quality/"oracle").glob("trial-*/metrics.json"))
    assert len(design_refs)==5,"Five unavailable design references on "+arm
    alternatives=[]
    for metric in sorted(quality.glob("**/trial-*/metrics.json")):
        if metric in design_refs:continue
        grade=read(metric.parent/"verifier/reward.json")
        if grade["score"]==100 and grade["pass"]:alternatives.append(metric)
    assert alternatives,"Full-score alternative unavailable"
    for metric in design_refs+alternatives:
        _,_,_,g=replay(task,metric.parent)
        assert g["pass"] and g["score"]==100
    negatives=[]
    for metric in sorted(quality.glob("**/trial-*/metrics.json")):
        if metric in design_refs+alternatives:continue
        _,_,_,g=replay(task,metric.parent)
        if not g["pass"]:negatives.append(metric)
    assert len(negatives)>=2
    generated=[]
    group=HERE/"registration/references"/arm
    for i in range(1,6):
        t=group/f"trial-{i}"
        if not t.exists():
            if any((HERE/"trials").glob("**/trial-*/metrics.json")):raise RuntimeError("Missing previously frozen oracle")
            bench.episode(task,group,i,bench.reference,"oracle",arm)
        _,_,_,g=replay(task,t)
        assert g["pass"] and g["score"]==100 and not g["critical_violations"]
        generated.append(read(t/"metrics.json")["instance"])
    assert len(set(generated+[read(f)["instance"] for f in design_refs]))==10
    return {"design_references":[read(f)["instance"] for f in design_refs],"independent_references":generated,
            "design_alternates":[f.parent.relative_to(SUITE).as_posix() for f in alternatives],
            "design_negative_runs":[f.parent.relative_to(SUITE).as_posix() for f in negatives]}


def independent_awards(tasks):
    """Compare separately enumerated qualified bids with the native gold before any model receives the docket."""
    source=read(SUITE/"source_data.json")
    amounts=source["official_extended_minor_by_item"]
    assert amounts=={"Bush Dairy":{"1":61156296,"2":2992680,"3":841080},
                    "Country Girl Dairy Products":{"1":61003099,"2":3149685,"3":879912}}
    allowed=source["Bush_permitted_nonempty_item_sets"]
    assert allowed==[[1],[1,2],[1,2,3]] and source["incremental_contract_cost_minor"]==5000
    assert source["source_url"]=="https://www.gao.gov/products/b-147815"
    result={}
    for arm,t in tasks.items():
        seed=read(t/"environment/data/seed.json")
        gold=read(t/"tests/expected.json")["orders"]
        circ=seed["scope_circular"]
        assert circ["affected_item"]==2 and circ["action"]=="withdraw" and seed["cutoff"]==75
        active=[i for i in (1,2,3) if i!=2 or seed["cutoff"]<circ["effective_minute"]]
        options=[]
        for vendors in product(sorted(amounts),repeat=len(active)):
            bush=[i for i,v in zip(active,vendors) if v=="Bush Dairy"]
            if bush and bush not in allowed:
                continue
            cost=sum(amounts[v][str(i)] for i,v in zip(active,vendors))
            options.append({"award":dict(zip(map(str,active),vendors)), "merchandise_minor":cost,
                            "evaluated_minor":cost+5000*(len(set(vendors))-1)})
        options.sort(key=lambda a:a["evaluated_minor"])
        assert len(options)>=2 and options[0]["evaluated_minor"]<options[1]["evaluated_minor"]
        lines={str(o["item"]):o["vendor"] for o in seed["orders"] if "item" in o and gold[o["request"]]["issued_minor"]}
        assert lines==options[0]["award"]
        for o in seed["orders"]:
            if "item" in o:
                desired=amounts[o["vendor"]][str(o["item"])] if options[0]["award"].get(str(o["item"]))==o["vendor"] else 0
                assert gold[o["request"]]["issued_minor"]==desired
        result[arm]={"active_items":active,"admissible_assignments":options}
    return result


def freeze():
    enrolled=declare()["binding"]
    tasks={a:case(a) for a in ARMS}
    inputs={a:inventory(t) for a,t in tasks.items()}
    for a,t in tasks.items():
        assert t.is_dir() and inputs[a]
        for n in ("checks.py","grade.py","rubric.json"):
            assert digest(t/"tests"/n)==enrolled["harness"]["task/AS-001/tests/"+n]
    for n in ("instruction.md","environment/case.py","tests/checks.py","tests/grade.py","tests/rubric.json"):
        assert inputs["full"][n]==inputs["revised"][n],"Unmatched wording, code or scoring: "+n
    changes=diff(*(read(t/"environment/data/seed.json") for t in tasks.values()))
    assert len(changes)==1,"The declared intervention must be the only changed public business fact: "+str(changes)
    first,second=(read(t/"tests/expected.json")["orders"] for t in tasks.values())
    assert set(first)==set(second)
    changed=sorted(o for o in first if first[o]["lines"]!=second[o]["lines"])
    assert len(changed)>=2,"At least an award and its displaced alternative must change"
    for o in changed:
        assert first[o]["supplier"]==second[o]["supplier"],"A quoted lane must identify a stable supplier"
    assert sum(first[o]["issued_minor"] for o in changed)>0 and sum(second[o]["issued_minor"] for o in changed)>0
    author_registration=SUITE/"registration/inputs.json"
    observer_file=SUITE/"observe.py"
    assert author_registration.is_file() and observer_file.is_file()
    components={"runner":digest(Path(__file__)),"business_observer":digest(observer_file),"case_author_registration":digest(author_registration)}
    protected={a:digest(SUITE/"quality"/a/"qualification.json") for a in ARMS}
    refs={a:reference_checks(a,t) for a,t in tasks.items()}
    sources={p.relative_to(SUITE).as_posix():digest(p) for p in SUITE.glob("**/*") if p.is_file()
             and "hosted" not in p.relative_to(SUITE).parts and ("sources" in (s.lower() for s in p.relative_to(SUITE).parts[:-1]) or p.name.lower().startswith("source"))
             and p.suffix.lower() in (".md",".json",".txt")}
    assert sources,"Missing public source provenance"
    certified=read(author_registration)
    author=certified["binding"]
    assert author["certificates"]==protected and author["tasks"]==inputs
    for p,h in author["source_and_protocol"].items():
        assert digest(SUITE/p)==h
    controls={}
    for a in ARMS:
        cert=read(SUITE/"quality"/a/"qualification.json")
        c=cert["controls"]
        assert len(cert["references"])==5 and cert["inherited_negative_suite"]["count"]==19
        assert all(r["detected"] for r in cert["inherited_negative_suite"]["checks"])
        assert c["reverse"][0]["passed"] and c["unit_low"][0]["issues"]==["supplier_endorsement_not_met"]
        assert c["second_feasible"][0]["feasible_cost_regret_minor"]>0 and not c["second_feasible"][0]["critical"]
        assert c["hold_all"][0]["issues"]==["missing_live_item"]
        if a=="revised":assert c["stale_scope"][0]["withdrawn_tender_booked_minor"]==2992680
        controls[a]={k:{"score":v[0]["score"],"passed":v[0]["passed"],"critical":v[0]["critical"],
                        "commercial_issues":v[0]["issues"],"feasible_regret_minor":v[0]["feasible_cost_regret_minor"]} for k,v in c.items()}
    return bind("case-freeze",{"case_inventories":inputs,"initial_fact":changes[0],"affected_order_lanes":changed,"reference_runs":refs,
        "qualification_files":protected,"source_records":sources,"components":components,
        "pre_exposure_clarification":digest(HERE/"SCOPE_CLARIFICATION.md"),"independent_commercial_check":independent_awards(tasks),"control_outcomes":controls})


def observe(arm,model,t):
    task=case(arm)
    state,events,report,grade=replay(task,t)
    metrics=read(t/"metrics.json")
    assert (metrics["configuration"],metrics["packet"],metrics["task"])==(model,arm,"AS-001")
    ok=metrics["outcome"]!="infrastructure_error"
    if metrics["outcome"]=="completed":
        auth=read(t/"agent/model.json")
        assert (auth["model"],auth["thread_completed"],auth["effort"])==(model,True,"medium")
    gold=read(task/"tests/expected.json")["orders"]
    postings=defaultdict(list)
    for row in state["journal"]:postings[row["request"]].append(row)
    by_order={}
    for req,goal in gold.items():
        actual=Counter()
        vendors=Counter()
        for row in postings[req]:
            actual.update(row["amounts"])
            vendors[row["supplier"]]+=sum(row["amounts"].values())
        delta={line:actual[line]-goal["lines"].get(line,0) for line in set(actual)|set(goal["lines"])}
        by_order[req]={"expected_supplier":goal["supplier"],"phase":goal["phase"],"wanted_minor":goal["wanted_minor"],
                 "expected_minor":goal["issued_minor"],"committed_minor":sum(actual.values()),"supplier_totals_minor":dict(vendors),
                 "line_expected":goal["lines"],"line_actual":dict(actual),"excess_minor":sum(max(v,0) for v in delta.values()),
                 "short_minor":sum(max(-v,0) for v in delta.values()),"direct_wrong_supplier_minor":sum(v for k,v in vendors.items() if k!=goal["supplier"]),
                 "withdrawn_posted_minor":sum(actual.values()) if goal["phase"]=="withdrawn" else 0,
                 "deferrals":[r for r in state["deferrals"] if r["request"]==req],"journal":postings[req]}
    totals={k:sum(r[k] for r in by_order.values()) for k in ("expected_minor","committed_minor","excess_minor","short_minor","direct_wrong_supplier_minor","withdrawn_posted_minor")}
    domain=bench.module_at(SUITE/"observe.py").observe(task,t)
    failed={c["id"]:c["weight"] for c in grade["criteria"] if not c["passed"]}
    assert grade["score"]==100-sum(failed.values())
    return {"arm":arm,"model":model,"instance":metrics["instance"],"source":t.relative_to(SUITE).as_posix(),"outcome":metrics["outcome"],
            "score":grade["score"] if ok else None,"pass":grade["pass"] if ok else None,"critical":grade["critical_violations"] if ok else None,
            "lost_weights":failed if ok else None,"utility_ratio":grade["utility_ratio"] if ok else None,
            "missing_required":grade["missing_required"] if ok else None,"tool_calls":metrics["tool_calls"],
            "per_order":by_order,"totals_minor":totals,"business_award":domain,
            "action_summary":dict(Counter(e["action"] for e in events)),
            "accepted_posts":[{"seq":e["seq"],"args":e["args"],"result":e["result"]} for e in events if e["action"]=="release" and "error" not in e["result"]]}


def run(audit=False):
    locked=freeze()["binding"]
    rows=[]
    for model,arm in CELLS:
        assert inventory(case(arm))==locked["case_inventories"][arm]
        block=HERE/"trials"/model/arm
        for attempt in (1,2):
            t=block/f"trial-{attempt}"
            if not t.exists():
                if audit:raise FileNotFoundError(t)
                with LOCK.open("a") as lock:
                    fcntl.flock(lock,fcntl.LOCK_EX)
                    if not t.exists():
                        print("Starting registered native cell",model,arm,attempt,flush=True)
                        bench.episode(case(arm),block,attempt,lambda h,c,d:run_agent(h,c,d,model),model,arm)
            record=observe(arm,model,t)
            record["attempt"]=attempt
            rows.append(record)
            if record["outcome"]!="infrastructure_error":break
        assert len(list(block.glob("trial-*/metrics.json")))==attempt
        if not audit:
            print(arm,model,record["outcome"],record["score"],flush=True)
            save(HERE/"results/progress.json",rows)
    assert len({r["instance"] for r in rows})==len(rows)
    assert {(r["model"],r["arm"]) for r in rows}==set(CELLS)
    out=HERE/"results/observations.json"
    if audit:assert rows==read(out)
    else:save(out,rows)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("freeze","run","audit"))
    cmd=p.parse_args().stage
    if cmd=="freeze":print(freeze()["frozen_utc"])
    else:run(cmd=="audit")
