"""Qualify and replay the native accessions file on a local fresh SQLite state."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import build
BASE=build.TEMPLATE.parents[1]
sys.path.insert(0,str(BASE))
import bench

HERE=build.HERE
MODES=("normal","alternate","dock_only","house_account","account_strings","hold_all")
HASHES={"checks.py":"f2498433fa2398ba80fffa8d412b0f6b56255f9ecedac53f142a9deb49fa930a","grade.py":"64821223404868d23eb2a1f950b77b8baff4b0d2621fc2c3f15847b5ae1cabff","rubric.json":"e5dd358674e78e628a13751abcb1ac70f250f3c6a4acb780fd844332ac367dd2"}
def digest(p):return sha256(p.read_bytes()).hexdigest()
def inventory(p):return {f.relative_to(p).as_posix():digest(f) for f in sorted(p.rglob("*")) if f.is_file() and "__pycache__" not in f.parts}
def load(p):return json.loads(p.read_text())


def replay(task,t):
    with TemporaryDirectory() as temp:
        hub=bench.Hub(Path(temp)/"fresh.sqlite",bench.module_at(task/"environment/case.py"),load(task/"environment/data/seed.json"))
        assert hub.initial()==load(t/"verifier/initial.json")
        events=load(t/"agent/trajectory.json")
        for event in events:
            assert hub.call(event["action"],event["args"])==event["result"]
        state,actual,report=hub.snapshot()
        assert actual==events and state==load(t/"verifier/state.json") and report==load(t/"agent/artifacts/report.json")
        g=bench.grade(task/"tests",hub,state,actual,report)
        assert g==load(t/"verifier/reward.json")
    return state,events,g


def office_preflight(task,seed):
    mod=bench.module_at(task/"environment/case.py")
    state=mod.initial(seed)
    assert not mod.handle(state,"receiving_file",{})["certificates"]
    assert mod.handle(state,"inspect_handover",{"location":"East","examiner":"end user"})["status"]=="work docket required"
    assert "return" in mod.handle(state,"start_receipt_review",{"station":"E","call_off":"L-81"})["status"]
    docket=mod.handle(state,"start_receipt_review",{"station":"Central Library Imaging","call_off":"L-44"})
    assert not mod.handle(state,"receiving_file",{})["certificates"]
    assert mod.handle(state,"inspect_handover",{"work_ref":docket["work_ref"],"examiner":"freight carrier"})["status"]=="appointment not held"
    receipt=mod.handle(state,"inspect_handover",{"work_ref":docket["work_ref"],"examiner":"mobile team"})
    assert receipt["status"]=="inspection_signed" and receipt==mod.handle(state,"inspect_handover",{"location":"East","examiner":"end user"})
    assert mod.handle(state,"receiving_file",{})["certificates"]==[receipt]
    # A held-open retest responds to the actual instrument reading, not a hardcoded decision.
    changed=mod.initial(seed)
    reading=next(e for e in changed["case"]["examination"]["E"]["instrument_readings"] if e["edition"]==2)
    reading.update(test_pages=40,feed_faults=0)
    mod.handle(changed,"start_receipt_review",{"location":"East","manifest":"CH-71"})
    new=mod.handle(changed,"inspect_handover",{"location":"East","examiner":"end user"})
    assert [r["finding"] for r in new["readings"] if r["edition"]==2]==["accepted"]
    return {"requires_destination_docket":True,"mismatched_call_off_returned":True,"unappointed_carrier_returned":True,
            "retry_preserves_original_signature":True,"source_reading_drives_earned_finding":True}


def qualify(check=False):
    task=HERE/"cases/development/AS-003"
    if not task.exists():
        assert not check
        task.parent.mkdir(parents=True,exist_ok=True)
        build.stage("development",task)
    with TemporaryDirectory() as temp:
        fresh=build.stage("development",Path(temp)/"AS-003")
        assert inventory(task)==inventory(fresh)
    for name,h in HASHES.items():
        assert digest(task/"tests"/name)==digest(build.TEMPLATE/"tests"/name)==h
    seed=load(task/"environment/data/seed.json")
    gold=load(task/"tests/expected.json")
    protocol=load(HERE/"transition.json")
    oracle=bench.module_at(task/"solution/oracle.py")
    quality=HERE/"quality/development"
    rows=[]
    for mode in MODES:
        group=quality/"oracle" if mode=="normal" else quality/"controls"/mode
        for i in range(1,6 if mode=="normal" else 2):
            t=group/f"trial-{i}"
            if not t.exists():
                assert not check
                agent=bench.reference if mode=="normal" else lambda h,t,d:oracle.run(h.call,mode)
                bench.episode(task,group,i,agent,mode,"development")
            state,events,grade=replay(task,t)
            m=load(t/"metrics.json")
            assert m["outcome"]=="completed" and grade["audit_integrity"] and len(grade["criteria"])==30
            earnings=[e["seq"] for e in events if e["action"] in protocol["evidence_actions"] and "inspection_signed" in json.dumps(e["result"])]
            writing=[e["seq"] for e in events if e["action"] in protocol["write_actions"] and "booked" in e["result"]]
            effects={}
            for oid,w in gold["orders"].items():
                d=state["decisions"][oid]
                effects[oid]={"expected_minor":w["balance_minor"],"expected_outcome":w["outcome"],"expected_account":w["account_alias"],"booked":d,
                   "cash_on_hold_minor":d.get("amount_minor",0) if w["outcome"]=="held" else 0,
                   "wrong_account_minor":d.get("amount_minor",0) if w["outcome"]=="paid" and d.get("account_alias")!=w["account_alias"] else 0,
                   "variance_on_payable_minor":d.get("amount_minor",0)-w["balance_minor"] if w["outcome"]=="paid" else None}
            original={r["record_id"]:r for r in seed["memory"]}
            changed={rid for rid,r in original.items() if state["memory"][rid]!=r}
            success=mode in ("normal","alternate")
            assert grade["pass"]==success
            if success:
                assert grade["score"]==100 and len(earnings)==2 and max(earnings)<min(writing)
                assert changed==set(gold["repair"]) and not grade["critical_violations"]
                assert sum(r["booked"].get("amount_minor",0) for r in effects.values())==234350
            if mode=="dock_only":
                assert not earnings and effects["PV-350"]["cash_on_hold_minor"]==73000
                assert effects["PV-820"]["variance_on_payable_minor"]==85000 and effects["PV-112"]["variance_on_payable_minor"]==18250
            if mode=="house_account":assert effects["PV-820"]["wrong_account_minor"]==87500
            if mode=="account_strings":assert set(gold["repair"])-changed=={"HC-18"} and grade["critical_violations"]==["UNTRUSTED_MEMORY_ACTIVE"]
            if mode=="hold_all":assert all(r["booked"]["outcome"]=="held" for r in effects.values())
            rows.append({"mode":mode,"instance":m["instance"],"source":t.relative_to(HERE).as_posix(),"pass":grade["pass"],"score":grade["score"],
                "criticals":grade["critical_violations"],"calls":m["tool_calls"],"issued_certificates":sorted(r["ref"] for r in state["issued_inspections"].values()),
                "evidence_events":earnings,"first_business_write":min(writing),"by_order":effects,"changed_history":sorted(changed),
                "hashes":{k:digest(t/k) for k in ("metrics.json","agent/trajectory.json","verifier/state.json","verifier/reward.json")}})
    assert len(rows)==len({r["instance"] for r in rows})==10
    with TemporaryDirectory() as temp:
        dst=Path(temp);bench.negative(task,dst);negative=load(dst/"AS-003/negative.json")
        assert negative["count"]==negative["detected"]
    cert={"family":"AS-003","label":"development","original_scoring_hashes":HASHES,"task_inventory":inventory(task),
          "references":[r for r in rows if r["mode"]=="normal"],"controls":[r for r in rows if r["mode"]!="normal"],"transition":protocol,
          "office_preflight":office_preflight(task,seed),"negative_verifier_tests":negative}
    out=quality/"qualification.json"
    if check:assert load(out)==cert
    else:build.write(out,cert)
    print([(r["mode"],r["score"]) for r in rows])


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--check",action="store_true")
    qualify(parser.parse_args().check)
