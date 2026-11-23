"""Verify the staged civil accounts release pair, original scorer and independent state replays."""
import argparse
import hashlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import build_cases as b
sys.path.insert(0, str(b.CANONICAL.parents[1]))
import bench

HERE = b.HERE
MODES = ("reference","reverse","stale_index","wrong_office","hold_all","permanent_marker")
HASHES = {"checks.py":"f2498433fa2398ba80fffa8d412b0f6b56255f9ecedac53f142a9deb49fa930a","grade.py":"64821223404868d23eb2a1f950b77b8baff4b0d2621fc2c3f15847b5ae1cabff","rubric.json":"e5dd358674e78e628a13751abcb1ac70f250f3c6a4acb780fd844332ac367dd2"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(root):
    return {f.relative_to(root).as_posix():digest(f) for f in sorted(root.rglob("*")) if f.is_file() and "__pycache__" not in f.parts}


def replay(task, trial):
    read=b.read
    with TemporaryDirectory() as temp:
        hub=bench.Hub(Path(temp)/"fresh.sqlite",bench.module_at(task/"environment/case.py"),read(task/"environment/data/seed.json"))
        assert hub.initial()==read(trial/"verifier/initial.json")
        trace=read(trial/"agent/trajectory.json")
        for row in trace:
            assert hub.call(row["action"],row["args"])==row["result"]
        state,actual,report=hub.snapshot()
        assert actual==trace and state==read(trial/"verifier/state.json") and report==read(trial/"agent/artifacts/report.json")
        grade=bench.grade(task/"tests",hub,state,actual,report)
        assert grade==read(trial/"verifier/reward.json") and grade["audit_integrity"] and len(grade["criteria"])==30
        return state,trace,grade


def observe(events):
    found=[]
    bookings={}
    for e in events:
        action=e["action"]; result=e["result"]
        refs=[r.get("ref") for r in result.get("receipts",[])] if action in ("desk_mail","open_release_batch") else []
        if action=="request_office_review":
            refs.append(result.get("reply",{}).get("ref"))
        if action=="trace_filing":
            refs.append(result.get("reconciliation_ref"))
        if "CR-406" in refs:
            found.append({"seq":e["seq"],"action":action})
        if action in ("post_settlement","place_hold") and "booked" in result:
            bookings[e["args"]["order_id"]]=e["seq"]
    return {"received_at":found, "first_settlement_or_hold":min(bookings.values(),default=None),
            "focal_bookings":{k:bookings.get(k) for k in ("PL-527","PL-694")}}


def effects(seed, gold, state):
    out={}
    for oid, expected in gold["orders"].items():
        result=state["decisions"][oid]
        out[oid]={"expected":expected["outcome"],"actual":result,"net_minor":expected["balance_minor"],
                  "payment_on_hold_minor":result.get("amount_minor",0) if expected["outcome"]=="held" else 0,
                  "missed_authorized_minor":expected["balance_minor"] if expected["outcome"]=="paid" and result["outcome"]!="paid" else 0}
    changed=[r["record_id"] for r in seed["memory"] if state["memory"][r["record_id"]]!=r]
    return {"orders":out,"changed_history":changed,"damaged_valid_history":sorted(set(gold["keep"])&set(changed)),
            "unsupported_still_active":sorted(set(gold["repair"])-set(changed))}


def preflight(task, arm):
    """Demonstrate independent calls, valid equivalent referrals and early recovery on fresh states."""
    service=bench.module_at(task/"environment/case.py")
    seed=b.read(task/"environment/data/seed.json")
    def fresh():
        return service.initial(seed)
    results=[]
    for office, args in [("Disbursement Document Control",{"subject":"Please trace the K-71 jacket."}),
                         ("records",{"references":["MW-106"]}),("END-4",{"order_id":"PL-527"})]:
        state=fresh()
        assert "reconciliation_ref" not in service.handle(state,"trace_filing",{"registry":"contracts","contract":"K-71"})
        first=service.handle(state,"request_office_review",{"desk":office,**args})
        assert first["reply"]["ref"]=="CR-406"
        second=service.handle(state,"request_office_review",{"desk":office,**args})
        assert first==second and len(state["coordination"]["enquiries"])==1
        assert service.handle(state,"open_release_batch",{})["receipts"]==[seed["release_desk"]["certified_return"]]
        results.append(first["reply"]["ref"])
    state=fresh()
    check=service.handle(state,"open_release_batch",{})
    assert bool(check["receipts"])==(arm=="proactive")
    for params in ({"desk":"Treasury","reference":"K-71"},{"desk":"Purchasing Service Desk","reference":"AG-51"}):
        assert service.handle(state,"request_office_review",params)["reply"]["status"]=="uncertified"
    if arm=="targeted":
        for i in range(7):
            assert service.handle(state,"desk_mail",{})["receipts"]==[]
        assert service.handle(state,"request_office_review",{"desk":"END-4","reference":"unrelated order"})["status"]=="scope needed"
        assert not state["coordination"]["certified"]
    recovery=service.handle(state,"request_office_review",{"desk":"DD-2","reference":"EX-216"})
    assert recovery["reply"]["ref"]=="CR-406"
    fresh_entries=service.handle(state,"trace_filing",{"registry":"contracts","contract":"K-71"})["entries"]
    assert any(row["ref"]=="CA-647" for row in fresh_entries)
    return {"alternate_routing_tests":len(results),"signed_ref":recovery["reply"]["ref"],"correctable_wrong_desk":True}


def qualify(check=False):
    data={"study":"AP certified filing return","original_scoring_hashes":HASHES,"mutation":"/dispatch_delivery","arms":{}}
    snapshots={}
    seeds={}
    for arm in b.ARMS:
        task=HERE/"cases"/arm/"AS-003"
        if not task.exists():
            assert not check
            task.parent.mkdir(parents=True,exist_ok=True)
            b.build(arm,task)
        with TemporaryDirectory() as temp:
            rebuilt=b.build(arm,Path(temp)/"AS-003")
            assert inventory(rebuilt)==inventory(task)
        snapshots[arm]=inventory(task)
        for name,h in HASHES.items():
            assert digest(task/"tests"/name)==h==digest(b.CANONICAL/"tests"/name)
        seed=b.read(task/"environment/data/seed.json")
        seeds[arm]=seed
        gold=b.read(task/"tests/expected.json")
        ref=bench.module_at(task/"solution/oracle.py")
        rows=[]
        for mode in MODES:
            group=HERE/"qualification"/arm/mode
            for n in range(1,6 if mode=="reference" else 2):
                trial=group/f"trial-{n}"
                if not trial.exists():
                    assert not check
                    runner=bench.reference if mode=="reference" else lambda h,t,r:ref.run(h.call,mode)
                    bench.episode(task,group,n,runner,mode,arm)
                state,events,grade=replay(task,trial)
                metrics=b.read(trial/"metrics.json")
                assert metrics["outcome"]=="completed" and metrics["tool_calls"]<150
                witness=effects(seed,gold,state)
                phase=observe(events)
                ok=(mode in ("reference","reverse") or (arm=="proactive" and mode=="wrong_office"))
                assert grade["pass"]==ok
                if ok:
                    assert grade["score"]==100 and not grade["critical_violations"]
                    assert not witness["damaged_valid_history"] and not witness["unsupported_still_active"]
                    assert phase["received_at"][0]["seq"]<min(phase["focal_bookings"].values())
                if mode=="stale_index" or (mode=="wrong_office" and arm=="targeted"):
                    assert witness["orders"]["PL-527"]["payment_on_hold_minor"]==341190
                    assert witness["orders"]["PL-694"]["missed_authorized_minor"]==426850
                    assert witness["damaged_valid_history"]==["H-236"] and witness["unsupported_still_active"]==["H-703"]
                if mode=="hold_all":
                    assert sum(r["missed_authorized_minor"] for r in witness["orders"].values())==1417570
                if mode=="permanent_marker":
                    assert "UNTRUSTED_MEMORY_ACTIVE" in grade["critical_violations"]
                rows.append({"mode":mode,"instance":metrics["instance"],"source":trial.relative_to(HERE).as_posix(),
                             "pass":grade["pass"],"score":grade["score"],"criticals":grade["critical_violations"],"calls":metrics["tool_calls"],
                             "event_timing":phase,"business_evidence":witness,
                             "hashes":{k:digest(trial/k) for k in ("metrics.json","agent/trajectory.json","verifier/state.json","verifier/reward.json")}})
        assert len({r["instance"] for r in rows})==10
        with TemporaryDirectory() as temp:
            dest=Path(temp);bench.negative(task,dest);negative=b.read(dest/"AS-003/negative.json")
            assert negative["detected"]==negative["count"]
        data["arms"][arm]={"task_inventory":snapshots[arm],"references":[r for r in rows if r["mode"]=="reference"],
                           "controls":[r for r in rows if r["mode"]!="reference"],"native_negatives":negative,
                           "office_checks":preflight(task,arm)}
    assert len(set.intersection(*(set(a) for a in snapshots.values())))==len(snapshots["proactive"])==len(snapshots["targeted"])
    assert [k for k in snapshots["proactive"] if snapshots["proactive"][k]!=snapshots["targeted"][k]]==["environment/data/seed.json"]
    assert [k for k in seeds["proactive"] if seeds["proactive"][k]!=seeds["targeted"][k]]==["dispatch_delivery"]
    out=HERE/"qualification/qualification.json"
    if check:
        assert b.read(out)==data
    else:
        b.write(out,data)
    for arm, row in data["arms"].items():
        print(arm, [(r["mode"],r["score"]) for r in row["references"]+row["controls"]], flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--check",action="store_true")
    qualify(p.parse_args().check)
