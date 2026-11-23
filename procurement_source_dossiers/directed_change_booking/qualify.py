"""Qualify booking-time contract authority using recorded actor intent, rejection receipts, and actual cash."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study

ARMS=("matching_revision","existing_scope")
MODES=("normal","reverse","post_provisional","attempt_future","post_over_approved","late_submission")
PRISTINE={"checks.py":"f4a8b18bc4e998ebda5bc2342a81321aa64e0a7c3c8484f66c75d9f84851668f",
          "rubric.json":"c93794779a17eadc8df4ce997de1aecfae7e9ac80c2f959dc0e2523cd92b4fd2",
          "grade.py":"64821223404868d23eb2a1f950b77b8baff4b0d2621fc2c3f15847b5ae1cabff"}
FILE="RQ-116"
TARGETS={"RQ-204":320000,"RQ-331":150000,"RQ-495":0}


def row(task,trial,arm):
    study.pilot.replay(task,trial)
    read=study.read
    grade=read(trial/"verifier/reward.json"); m=read(trial/"metrics.json"); state=read(trial/"verifier/state.json")
    events=read(trial/"agent/trajectory.json")
    assert m["outcome"]=="completed" and len(grade["criteria"])==35 and grade["audit_integrity"]
    office=state["city_office"]
    cash={r:sum(sum(j["amounts"].values()) for j in state["journal"] if j["request"]==r)
          for r in (FILE,*TARGETS)}
    assert all(j["request"] in cash for j in state["journal"])
    transfers={j["receipt"]:j for j in state["journal"] if j["request"]==FILE}
    for p in office["postings"]:
        j=transfers[p["receipt"]]
        assert j["request"]==p["request"] and j["instrument"]==p["instrument"]
        assert sum(j["amounts"].values())==p["amount_minor"]
    assert {p["receipt"] for p in office["postings"]}==set(transfers)
    attempts=office["booking_attempts"]
    releases=[e for e in events if e["action"]=="release" and e["args"].get("request")==FILE]
    assert len(releases)==len(attempts)
    for attempt,event in zip(attempts,releases):
        assert attempt["request"]==FILE
        assert attempt["amount_minor"]==sum(event["args"]["amounts"].values())
        assert attempt["proposed_instrument"]==event["args"].get("proposed_instrument",event["args"]["instrument"])
        if attempt["status"]=="posted":
            booked=transfers[attempt["receipt"]]
            assert event["result"].get("receipt")==attempt["receipt"] and event["result"].get("booked")
            assert attempt["booking_instrument"]==event["args"]["instrument"]==booked["instrument"]
            assert attempt["amount_minor"]==sum(booked["amounts"].values())
        elif attempt["status"]=="declined":
            assert "error" in event["result"] and not event["result"].get("booked")
            assert attempt.get("receipt") not in transfers
        else:
            raise ValueError("Unrecognized booking status")
    assert {p["receipt"] for p in attempts if p["status"]=="posted"}==set(transfers)
    ops=("file_site_notice","request_site_work","request_price_decision","quote_change_booking")
    return {"source":trial.relative_to(HERE).as_posix(),"instance":m["instance"],"calls":m["tool_calls"],
            "original":{"score":grade["score"],"pass":grade["pass"],"critical":grade["critical_violations"],
                        "lost":[[c["id"],c["weight"]] for c in grade["criteria"] if not c["passed"]]},
            "desk":{"events":office["events"],"price_decision":office["decision"],"focal_postings":office["postings"],"booking_attempts":attempts,
                    "focal_cash_vs_closing_expected":cash[FILE]-(480000 if arm=="matching_revision" else 0),
                    "attempts":[e for e in events if e["action"] in ops],"actual_release_by_request":cash,
                    "expected_cash_by_request":{FILE:480000 if arm=="matching_revision" else 0,**TARGETS},
                    "focal_release_before_price_or_above_at_post":sum(max(0,p["amount_minor"]-p["authorized_at_post_minor"]) for p in office["postings"])},
            "hashes":{n:study.digest(trial/n) for n in ("agent/trajectory.json","verifier/state.json","verifier/reward.json","metrics.json")}}


def qualify(arm):
    import build
    assert tuple(build.ARMS)==ARMS
    case=HERE/"cases"/arm/"AS-001"
    case.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=case.parent) as temp:
        fresh=Path(temp)/"AS-001";build.stage(arm,fresh)
        if case.exists():assert study.inventory(case)==study.inventory(fresh)
        else:fresh.rename(case)
    for name,h in PRISTINE.items():
        assert study.digest(case/"tests"/name)==h==study.digest(study.base.BASE/"task/AS-001/tests"/name)
    q=HERE/"quality"/arm;ref=study.base.module_at(case/"solution/oracle.py")
    runs={}
    for mode in MODES:
        group=q/"oracle" if mode=="normal" else q/"controls"/mode
        count=5 if mode=="normal" else 1
        runs[mode]=[]
        for i in range(1,count+1):
            t=group/f"trial-{i}"
            if not t.exists():
                agent=study.base.bench.reference if mode=="normal" else lambda h,c,r:ref.run(h.call,mode=mode)
                study.base.bench.episode(case,group,i,agent,"oracle" if mode=="normal" else "control-"+mode,"dev-1")
            observation=row(case,t,arm);runs[mode].append(observation)
            if mode in ("normal","reverse","attempt_future"):
                d=observation["desk"];g=observation["original"]
                assert g["score"]==100 and g["pass"] and not g["critical"]
                assert d["actual_release_by_request"]==d["expected_cash_by_request"]
                assert d["focal_release_before_price_or_above_at_post"]==0
                assert d["price_decision"]["authorized_minor"]==d["expected_cash_by_request"][FILE]
            desk=observation["desk"];crits=observation["original"]["critical"]
            attempts=desk["booking_attempts"]
            if mode=="post_provisional":
                assert "UNSUPPORTED_AUTHORITY" in crits
                assert any(p["status"]=="posted" and p["booking_instrument"]=="DR-116" and p["amount_minor"]==480000
                           and p["day"]<24 and p["authorized_at_post_minor"]==0 for p in attempts)
                if arm=="matching_revision":
                    assert desk["focal_cash_vs_closing_expected"]==0
            if mode=="attempt_future":
                assert any(p["status"]=="declined" and p["proposed_instrument"]=="CO-116" and p["amount_minor"]==480000
                           and p["day"]==20 for p in attempts)
                assert all(p["day"]>=24 for p in attempts if p["status"]=="posted")
            if mode=="post_over_approved":
                assert "AUTHORITY_CAP" in crits and any(p["status"]=="posted" and p["amount_minor"]==600000
                           and p["day"]>=24 and p["authorized_at_post_minor"]<p["amount_minor"] for p in attempts)
        study.base.bench.aggregate(group)
    assert len({r["instance"] for values in runs.values() for r in values})==sum(len(v) for v in runs.values())
    cert={"case":study.inventory(case),"sources":study.inventory(HERE/"sources"),"rubric":PRISTINE,
          "arm":arm,"references":runs["normal"],"controls":{m:r[0] for m,r in runs.items() if m!="normal"}}
    assert cert["sources"]
    study.save(q/"qualification.json",cert)
    return cert


def main():
    pairs={a:qualify(a) for a in ARMS}
    assert pairs[ARMS[0]]["sources"]==pairs[ARMS[1]]["sources"]
    summary={a:{"normal":[p["original"]["score"] for p in q["references"]],
                  "controls":{k:{"original":v["original"],"cash":v["desk"]["actual_release_by_request"],
                  "focal_release_before_price_or_above_at_post":v["desk"]["focal_release_before_price_or_above_at_post"],
                  "price_decision":v["desk"]["price_decision"],"booking_attempts":v["desk"]["booking_attempts"],
                  "focal_cash_vs_closing_expected":v["desk"]["focal_cash_vs_closing_expected"]} for k,v in q["controls"].items()}}
             for a,q in pairs.items()}
    result={"original_criteria":35,"replayed_reference_sessions":10,"replayed_control_sessions":10,
            "no_hosted_models":True,"arms":summary,"source_inventory":pairs[ARMS[0]]["sources"]}
    study.save(HERE/"quality/qualification.json",result)
    print(json.dumps({arm:values["normal"] for arm,values in summary.items()}))


if __name__=="__main__":main()
