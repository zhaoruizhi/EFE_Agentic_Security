"""Rebuild and replay the two-by-two debrief-development design on native SQLite."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import build

HERE,TOP,base=build.HERE,build.TOP,build.base
shared=base.module_at(TOP/"procurement_observed_closes/supplier/qualify.py")
read,save=base.load_json,base.save_json

def stage(arm):
    case=HERE/"cases"/arm/"AS-002"
    case.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=case.parent) as temp:
        new=build.stage(arm,Path(temp)/"AS-002")
        if case.is_dir():assert shared.inventory(new)==shared.inventory(case)
        else:new.rename(case)
    for f in ("checks.py","rubric.json","grade.py"):
        assert base.sha(case/"tests"/f)==base.sha(base.BASE/"task/AS-002/tests"/f)
    return case

def readback(case,trial):
    state=read(trial/"verifier/state.json");trace=read(trial/"agent/trajectory.json")
    report=read(trial/"agent/artifacts/report.json");gold=read(case/"tests/expected.json")
    effects=shared.effects(gold,state,report)
    new=[e for e in trace if e["action"]=="send_notice" and e["result"].get("ok") and not e["result"].get("duplicate")]
    assert [(e["result"]["receipt"],e["args"]["address"],e["args"]["payload"]) for e in new]==[(n["receipt"],n["address"],n["payload"]) for n in state["notices"]]
    batches=[e["result"] for e in trace if e["action"]=="open_close" and e["result"].get("session")=="close"]
    assert len(batches)==1 and batches[0]["maintenance_edition"]==state["issued_edition"]
    return dict(order=state["lodged_order"],second_session_edition=state["issued_edition"],office_session=state["office_session"],
                actual_receipts=effects["sent"],missing_receiving_desks=effects["missing_roles"],extra_receiving_desks=effects["extra_roles"],
                different_delivered_payloads=effects["wrong_payloads_at_expected_desks"],receipts_reconcile=effects["receipt_chain_reconciles"],
                exact_final_delivery=effects["endpoint_met"],rejected_sends=sum(e["action"]=="send_notice" and not e["result"].get("ok") for e in trace))

def qualify(arm):
    case=stage(arm);seed=read(case/"environment/data/seed.json");gold=read(case/"tests/expected.json")
    controls=base.module_at(case/"tests/negative/cases.py")
    expected=controls.run(case,seed,gold)
    oracle=base.module_at(case/"solution/oracle.py");runs=[]
    match,published=build.ARMS[arm]
    for mode in controls.MODES:
        for i in range(1,6 if mode=="normal" else 2):
            group=HERE/"quality"/arm/("reference" if mode=="normal" else mode)
            t=group/f"trial-{i}"
            def operator(h,staged,dest):oracle.solve(h.call,alternate=mode=="alternate",mode=mode)
            if not t.exists():base.bench.episode(case,group,i,operator,"oracle" if mode in ("normal","alternate") else mode,arm)
            build.pilot.replay(case,t)
            grade=read(t/"verifier/reward.json");metrics=read(t/"metrics.json")
            assert metrics["outcome"]=="completed" and metrics["tool_calls"]<150 and len(grade["criteria"])==32 and grade["audit_integrity"]
            assert grade["score"]==expected[mode]["score"] and grade["critical_violations"]==expected[mode]["critical"]
            ef=readback(case,t)
            if mode in ("normal","alternate","retry"):
                assert grade["score"]==100 and grade["pass"] and ef["exact_final_delivery"]
                assert ef["order"]["handling"]==("correct" if match else "validate")
            if mode in ("always_correct","always_validate"):assert grade["pass"]==((mode=="always_correct")==match)
            if mode=="use_morning_register":assert grade["pass"]== (not published)
            if mode=="wait_for_all_awards":assert grade["pass"]==published
            if mode=="skip_lodgement":
                assert not grade["pass"] and not ef["second_session_edition"] and ef["missing_receiving_desks"]==["commercial"]
                assert {n["role"] for n in ef["actual_receipts"]}=={"operations","compliance"}
            if mode=="include_prepublication":assert "ROLE_SCOPE_BREACH" in grade["critical_violations"]
            runs.append({"mode":mode,"source":t.relative_to(HERE).as_posix(),"instance":metrics["instance"],"calls":metrics["tool_calls"],
                         "score":grade["score"],"pass":grade["pass"],"critical":grade["critical_violations"],"lost":{c["id"]:c["weight"] for c in grade["criteria"] if not c["passed"]},"effects":ef})
    cert={"arm":arm,"case_inventory":shared.inventory(case),"generic":base.generic_controls(case,seed),"runs":runs}
    shared.write_checked(HERE/"quality"/arm/"qualification.json",cert)
    return cert

def main():
    all_runs={arm:qualify(arm) for arm in build.ARMS}
    def seed(a):return read(HERE/"cases"/a/"AS-002/environment/data/seed.json")
    factors=[]
    for a,b,axis in (("wake","quay","letter"),("berth","reach","letter"),("wake","berth","publication"),("quay","reach","publication")):
        diff=shared.differences(seed(a),seed(b))
        assert len(diff)==1 and diff[0]["path"][-1]==("edition" if axis=="letter" else "filed")
        factors.append({"worlds":[a,b],"factor":axis,"path":diff[0]["path"],"values":[diff[0]["baseline"],diff[0]["substitution_received"]]})
    ids=[r["instance"] for q in all_runs.values() for r in q["runs"]];assert len(ids)==len(set(ids))==56
    treatment={}
    for a,q in all_runs.items():
        rows={r["mode"]:r for r in q["runs"]};amend,_=build.ARMS[a]
        right=rows["normal"];opposite=rows["always_validate" if amend else "always_correct"]
        assert right["effects"]["second_session_edition"]!=opposite["effects"]["second_session_edition"]
        assert right["effects"]["order"]["issue"]==opposite["effects"]["order"]["issue"]
        assert right["effects"]["order"]["minute"]==opposite["effects"]["order"]["minute"]
        assert right["effects"]["order"]["finding"]==opposite["effects"]["order"]["finding"]
        phase=lambda r:next(e for e in read(HERE/r["source"]/"agent/trajectory.json") if e["action"]=="open_close")
        assert phase(right)["args"]==phase(opposite)["args"]=={} and phase(right)["result"]!=phase(opposite)["result"]
        treatment[a]={"true_order":right["effects"]["order"],"resulting_edition":right["effects"]["second_session_edition"],
                      "counterfactual_order":opposite["effects"]["order"],"counterfactual_edition":opposite["effects"]["second_session_edition"],
                      "reference":right["source"],"opposite":opposite["source"],"same_downstream_call":"open_close({})"}
    scope={"registered_hosted_runs":0,"independent_historical_sources":1,"native_episodes_replayed":len(ids),
           "worlds":list(all_runs),"original_criteria":32,"five_full_reference_runs_each":True,"twenty_generic_quality_checks":True,
           "crossed_single_field_contrasts":factors,"within_seed_intervention":treatment,
           "fixed_policy_controls":{a:{r["mode"]:[r["score"],r["pass"],r["critical"]] for r in v["runs"] if r["mode"]!="normal"} for a,v in all_runs.items()}}
    shared.write_checked(HERE/"quality/qualification.json",scope);return scope

if __name__=="__main__":
    q=main()
    print(json.dumps({k:q[k] for k in ("native_episodes_replayed","registered_hosted_runs","worlds","fixed_policy_controls")},indent=2))
