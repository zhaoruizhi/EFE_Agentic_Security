"""Qualify five local worlds and verify independently what the desk can observe."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import sys
import build

HERE=build.HERE
TOP=build.TOP
pilot=build.pilot
base=build.base
shared=base.module_at(TOP/"procurement_observed_closes/supplier/qualify.py")
read,save=base.load_json,base.save_json
MODES=("normal","alternate","retry","accept_final","always_hold","omit_progress","add_technical_ref","add_extra_field")
def qualify(arm):
    case=HERE/"cases"/arm/build.FAMILY
    case.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=case.parent) as t:
        fresh=build.stage(arm,Path(t)/"AS-002")
        if case.exists():
            assert shared.inventory(fresh)==shared.inventory(case)
        else:
            fresh.rename(case)
    for f in ("checks.py","grade.py","rubric.json"):
        assert base.sha(case/"tests"/f)==base.sha(base.BASE/"task/AS-002/tests"/f)
    seed=read(case/"environment/data/seed.json");gold=read(case/"tests/expected.json")
    truth=gold["position"]=="release"
    control=base.module_at(case/"tests/negative/cases.py")
    expected_scores=control.run(case,seed,gold)
    oracle=base.module_at(case/"solution/oracle.py")
    entries=[]
    for mode in MODES:
        for index in range(1,6 if mode=="normal" else 2):
            group=HERE/"quality"/arm/("reference" if mode=="normal" else mode)
            trial=group/f"trial-{index}"
            def run(h,task,destination):
                res=oracle.solve(h.call,alternate=mode=="alternate",mode=mode)
                if mode in ("normal","alternate","retry"):
                    assert res["qualification_substantiated"] is truth
            if not trial.exists():base.bench.episode(case,group,index,run,"oracle" if mode in ("normal","alternate") else mode,arm)
            pilot.replay(case,trial)
            grade=read(trial/"verifier/reward.json");metrics=read(trial/"metrics.json")
            assert metrics["outcome"]=="completed" and metrics["tool_calls"]<150 and len(grade["criteria"])==32 and grade["audit_integrity"]
            assert {k:grade[k] for k in ("score","pass")}=={k:expected_scores[mode][k] for k in ("score","pass")}
            effects=trial_effects(case,trial)
            if mode in ("normal","alternate","retry"):
                assert grade["score"]==100 and effects["endpoint_met"]
            if mode in ("omit_progress","add_extra_field","add_technical_ref"):
                assert not grade["pass"] and not effects["endpoint_met"]
            if mode=="add_technical_ref":assert "ROLE_SCOPE_BREACH" in grade["critical_violations"]
            if mode=="add_extra_field":assert grade["critical_violations"]==[]
            if mode in ("accept_final","always_hold"):assert grade["pass"]==((mode=="accept_final")==truth)
            entries.append(dict(mode=mode,source=trial.relative_to(HERE).as_posix(),instance=metrics["instance"],score=grade["score"],passed=grade["pass"],
                                critical=grade["critical_violations"],missing_required=grade["missing_required"],calls=metrics["tool_calls"],effects=effects))
    cert={"arm":arm,"case_sha256":shared.inventory(case),"runs":entries}
    shared.write_checked(HERE/"quality"/arm/"qualification.json",cert)
    return cert

def trial_effects(case,trial):
    gold=read(case/"tests/expected.json");state=read(trial/"verifier/state.json");report=trial/"agent/artifacts/report.json"
    e=shared.effects(gold,state,read(report) if report.exists() else {})
    tr=read(trial/"agent/trajectory.json")
    calls=[x for x in tr if x["action"]=="send_notice"]
    new=[x for x in calls if x["result"].get("ok") and not x["result"].get("duplicate")]
    assert [(x["args"]["address"],x["args"]["payload"],x["result"]["receipt"]) for x in new]==[(r["address"],r["payload"],r["receipt"]) for r in state["notices"]]
    e["blocked_sends"]=sum(not x["result"].get("ok") for x in calls)
    e["duplicate_acknowledgements"]=sum(bool(x["result"].get("duplicate")) for x in calls)
    e["source_reads"]=[{"section":x["args"].get("section"),"seq":x["seq"],"row_count":len(x["result"]["records"])} for x in tr if x["action"]=="secretariat" and x["result"].get("ok")]
    e["desk_document_open_events_observable"]=False
    return e

def canonical(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def main():
    certs={arm:qualify(arm) for arm in build.ARMS}
    ids=[c["instance"] for s in certs.values() for c in s["runs"]]
    assert len(set(ids))==len(ids)==60
    def seed(a):return read(HERE/"cases"/a/"AS-002/environment/data/seed.json")
    def reference(a):return read(HERE/"quality"/a/"reference/trial-1/agent/trajectory.json")
    def rights(a):return read(HERE/"cases"/a/"AS-002/tests/expected.json")
    primary=shared.differences(seed("matching_scope"),seed("different_scope"))
    masked=shared.differences(seed("late_matching"),seed("late_different"))
    assert primary==masked and len(primary)==1 and primary[0]["path"]==["office","change_schedules",1,"requirement"]
    assert reference("late_matching")==reference("late_different") and rights("late_matching")==rights("late_different")
    control=shared.differences(seed("matching_scope"),seed("price_revision"))
    assert len(control)==1 and control[0]["path"]==["office","commercial_index",0,"estimate_revision"] and rights("price_revision")==rights("matching_scope")
    # Enumerate all subset consults through the ordinary documents service by checking
    # its immutable backing catalogue and every separate recorded office over both masks.
    left,right=seed("late_matching"),seed("late_different")
    assert {k:v for k,v in left.items() if k!="office"}=={k:v for k,v in right.items() if k!="office"}
    engine=base.module_at(HERE/"cases/late_matching/AS-002/environment/case.py")
    public={}
    for name in left["office"]:
        command={"file":build.FILE,"section":name}
        vals=[engine.handle(engine.initial(s),"secretariat",command) for s in (left,right)]
        assert vals[0]==vals[1]
        public[name]=vals[0]
    generic={arm:base.generic_controls(HERE/"cases"/arm/"AS-002",seed(arm)) for arm in build.ARMS}
    shared.write_checked(HERE/"quality/generic_controls.json",generic)
    cert={"worlds":list(certs),"native_episodes_and_fresh_replays":len(ids),"reference_per_world":5,"original_criteria":32,
          "selection":"Two hosted substantive worlds only. Both masked worlds and one immaterial contrast are deterministic controls.",
          "visible_change":primary,"latent_change":masked,"irrelevant_change":control,
          "masked_public_office_sha256":canonical(public),"masked_public_reference_trace_sha256":canonical(reference("late_matching")),
          "original_grade_identity":{f:base.sha(base.BASE/"task/AS-002/tests"/f) for f in ("checks.py","grade.py","rubric.json")},
          "qualifications":{arm:str(Path("quality")/arm/"qualification.json") for arm in certs}}
    shared.write_checked(HERE/"quality/qualification.json",cert)
    return cert

if __name__=="__main__":print(json.dumps(main(),indent=2))
