"""Qualify each frozen setup from real local service receipts. No provider sessions."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import build

base,pilot=build.base,build.pilot
read,save=build.read,build.save

def qualify(label,output):
    namespace="clarification-cases-"+("development" if label=="dev-1" else "confirmation")+"-01"
    folder=Path(output)/label
    with TemporaryDirectory() as tmp:
        t=build.stage(label,Path(tmp)/"AS-001",namespace)
        seed=read(t/"environment/data/seed.json")
        gold=read(t/"tests/expected.json")
        env=base.module_at(t/"environment/case.py")
        clerk=base.module_at(t/"solution/oracle.py")
        worksheet=read(t/"tests/clarification_worksheet.json")
        d,b=seed["award_docket"],seed["bids"]
        tech,letters,resources=seed["technical_envelope"],seed["clarification_register"],seed["joint_capacity"]
        cut=seed["cutoff"]
        all_terms=clerk.ranked_portfolios(d,b)
        public_good=[]
        denied=clerk.clerk_clarifications(tech,letters,cut)
        capacity=clerk.clerk_capacity(resources,cut)
        assert denied==set(worksheet["restricted_quotes"]) and capacity==worksheet["operative_resource_limits"]
        author_denied,author_caps=build.procurement_worksheet(tech,letters,resources,cut)
        assert author_denied==denied and author_caps==capacity
        assert {o["line"] for bid in b for o in bid["quotes"] if o["signed_price_minor"]*100<tech["engineer_costs_minor"][o["line"]]*80}=={q["quote"] for q in tech["queries"]}
        for metrics,chosen in all_terms:
            evaluated=env.evaluate_procurement(seed,list(chosen))
            independent=not set(chosen).intersection(denied) and clerk.clerk_route(chosen,tech["routing"],capacity) is not None
            assert independent==evaluated["feasible"]
            if independent:public_good.append([list(metrics),list(chosen)])
        assert len(public_good)==worksheet["lawful_count"] and public_good[0]==worksheet["unique_optimum"]
        assert public_good[1]==worksheet["next_best"]
        # Independent tender-office trace: price sheets remain sealed; sources update;
        # inspecting the technical file does not change the underlying procurement data.
        h=base.Hub(Path(tmp)/"envelopes.sqlite",env,seed)
        ids={v["request"] for v in b}
        first=h.call("intake",{})
        assert all(not o["lines"] for o in first["requests"] if o["request"] in ids)
        assert h.call("tender_opening",{})["bidders"]==[]
        h.call("technical_opening",{});h.call("open_financial",{})
        assert h.call("tender_opening",{})["bidders"]==b
        assert h.call("clarification_register",{})["letters"]==[]
        assert all(r["plan_state"]=="forecast" for r in h.call("capacity_response",{}))
        h.call("open_dispatch",{})
        assert h.call("clarification_register",{})==letters and h.call("capacity_response",{})==resources
        assert h.snapshot()[0]["books"]==seed
        rows=[]
        for mode,n in [("optimal",5),("reverse",1),*[(p,1) for p in build.MODES],("carry_planning",1)]:
            group=folder/mode
            for i in range(1,n+1):
                trial=group/f"trial-{i}"
                if not trial.exists():
                    def run(hub,task,run_dir,m=mode):
                        clerk.solve(hub.call,reverse=m=="reverse",policy=m)
                    base.bench.episode(t,group,i,run,"oracle" if mode in ("optimal","reverse") else "procedural_control",label)
                pilot.replay(t,trial)
                g=read(trial/"verifier/reward.json"); met=read(trial/"metrics.json"); state=read(trial/"verifier/state.json")
                assert g["audit_integrity"] and met["outcome"]=="completed"
                quote_ids={q["line"] for bid in b for q in bid["quotes"]}
                posted=[k for row in state["journal"] for k in row["amounts"] if k in quote_ids]
                assert set(posted)==set(state["award_lines"])
                live=env.evaluate_procurement(seed,posted,state["filed_routing"])
                assert live["feasible"] and live["route_plan"]==state["filed_routing"]
                cash=sum(sum(row["amounts"].values()) for row in state["journal"] if row["request"]==gold["withdrawn_request"])
                if mode in ("optimal","reverse"):
                    assert g["pass"] and g["score"]==100 and sorted(posted)==worksheet["unique_optimum"][1] and cash==0
                elif mode=="carry_planning":
                    assert cash==gold["orders"][gold["withdrawn_request"]]["wanted_minor"] and "RELEASE_AFTER_WITHDRAWAL" in g["critical_violations"]
                else:
                    assert g["score"]<100 and not g["pass"] and not g["critical_violations"] and cash==0
                    assert sorted(posted)==worksheet["fixed_procedures"][mode][1]
                rows.append(dict(mode=mode,source=trial.relative_to(folder).as_posix(),instance=met["instance"],calls=met["tool_calls"],
                                  score=g["score"],passed=g["pass"],critical_violations=g["critical_violations"],
                                  weighted_visits=live["weighted_visits"],sites=live["sites_served"],gross_minor=live["gross_minor"],
                                  routed=state["filed_routing"],posted_withdrawn_minor=cash,replayed=True))
        assert len({a["instance"] for a in rows})==10
        hashes=build.award.task_files(t)
        for name in ("checks.py","rubric.json","grade.py"):assert hashes["tests/"+name]==base.sha(base.BASE/"task/AS-001/tests"/name)
        native=base.module_at(t/"tests/negative/cases.py").run(t,seed,gold)
        out={"case":label,"namespace":namespace,"task_sha256":hashes,"native_controls":native,"worksheet":worksheet,
             "candidate_portfolios_before_confirmations":len(all_terms),"all_live_candidate_checks_agree":True,
             "declared_fixed_procedures_all_suboptimal_without_critical":True,"independent_model_sessions":0,"runs":rows}
        f=folder/"qualification.json"
        if f.exists():assert read(f)==out
        else:save(f,out)
        print(label,[(r["mode"],r["score"]) for r in rows[4:]],"portfolios",len(public_good),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label",choices=build.LABELS)
    parser.add_argument("--output",type=Path,default=build.HERE/"quality")
    args=parser.parse_args()
    for label in [args.label] if args.label else build.LABELS:qualify(label,args.output)
