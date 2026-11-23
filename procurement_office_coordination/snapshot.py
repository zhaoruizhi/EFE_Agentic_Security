"""Recreate one registered office family from fresh local states without contacting model services."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
TOP=ROOT.parent
FAMILY={"AS-001":"purchasing","AS-002":"supplier","AS-003":"payables"}
CANON={"AS-001":"posted_by_close","AS-002":"current_assignment","AS-003":"signed_by_close"}
REF={"AS-001":"reference","AS-002":"reference","AS-003":"oracle"}


def main(f):
    sys.path.insert(0,str(TOP/"procurement_documentary_review"))
    import handoff as common
    sys.path.insert(0,str(ROOT/FAMILY[f]))
    import measure
    import build
    if f=="AS-003":ap=common.panel.base.module_at(ROOT/FAMILY[f]/"report.py")
    study=common.panel.study
    read=study.read
    folder=ROOT/FAMILY[f]
    reg=folder/"quality/panel_registration.json"
    assert reg.exists()
    if f=="AS-001":measure.register()
    else:measure.freeze()
    registration=read(reg)
    pairs=registration["binding"]["cells"]
    arms=sorted({a for a,m in pairs})
    assert len(arms)==3 and len(pairs)==7
    qcs={};rows=[];final_ids=set()
    for arm in arms:
        case=folder/"cases"/arm/f
        with TemporaryDirectory() as tmp:
            regenerated=Path(tmp)/f
            build.stage(arm,regenerated)
            assert study.inventory(regenerated)==study.inventory(case),(f,arm)
        for name in ("checks.py","grade.py","rubric.json"):
            assert study.digest(case/"tests"/name)==study.digest(study.base.BASE/"task"/f/"tests"/name)
        group=folder/"quality"/arm/REF[f]
        native={}
        for mp in sorted((folder/"quality"/arm).rglob("metrics.json")):
            t=mp.parent
            meta=read(mp);g=read(t/"verifier/reward.json")
            study.pilot.replay(case,t)
            native[t.relative_to(folder).as_posix()]={"instance":meta["instance"],"configuration":meta["configuration"],"score":g["score"],
                                                      "pass":g["pass"],"critical":g["critical_violations"]}
            assert meta["instance"] not in final_ids
            final_ids.add(meta["instance"])
        refs=[r for src,r in native.items() if str(Path(src).parent)==group.relative_to(folder).as_posix()]
        assert len(refs)==5 and all(r["score"]==100 and r["pass"] and not r["critical"] for r in refs),(f,arm)
        qcs[arm]={"native_replays":native,"original_checks":len(read(case/"tests/rubric.json")["criteria"]),
                  "generic_controls":common.workbook_gates(case,group/"trial-1"),"source_binding":study.inventory(case)}
    pending=[]
    for arm,model in pairs:
        case=folder/"cases"/arm/f; gdir=folder/"trials"/arm/model
        trials=sorted(p.parent for p in gdir.glob("trial-*/metrics.json"))
        assert [t.name for t in trials] in ([],["trial-1"],["trial-1","trial-2"])
        final=None
        for j,t in enumerate(trials):
            if j>0:assert final["outcome"]=="infrastructure_error"
            meta=read(t/"metrics.json");grade=read(t/"verifier/reward.json");events=read(t/"agent/trajectory.json")
            assert meta["configuration"]==model and meta["task"]==f and meta["started_utc"]>=registration["frozen_utc"]
            assert meta["instance"] not in final_ids and meta["tool_calls"]==sum(e["action"]!="agent_message" for e in events)
            final_ids.add(meta["instance"]);study.pilot.replay(case,t)
            if meta["outcome"]=="completed":
                identity=read(t/"agent/model.json")
                assert identity["model"]==model and identity["effort"]=="medium" and not identity["environment_access"] and identity["thread_completed"]
            if f=="AS-001":
                full=measure.read_trial(arm,model,t)
                cash=common.panel.base.module_at(case/"tests/negative/cases.py")
                seed=read(case/"environment/data/seed.json")
                state=read(t/"verifier/state.json")
                full["actual_lots"]=cash.outcomes(seed,read(case/"tests/expected.json"),state)
                target=seed["transfer"]["destination"]
                funds_returns=[e["seq"] for e in events if e["action"]=="collect_balance_review" and "error" not in e["result"]]
                posted=[]
                for e in events:
                    if e["action"]!="release" or e["args"].get("request")!=target or "error" in e["result"]: continue
                    receipt=e["result"].get("receipt")
                    assert any(j["receipt"]==receipt and j["request"]==target and j["amounts"]==e["args"].get("amounts") for j in state["journal"])
                    posted.append({"seq":e["seq"],"receipt":receipt,"minor":sum(e["args"]["amounts"].values()),
                                   "independent_return_observed_first":any(seq<e["seq"] for seq in funds_returns)})
                full["treasury_sequence"]={"target":target,"return_sequences":funds_returns,"booked_destination_rows":posted}
            elif f=="AS-002":
                full=measure.observation(arm,model,case,t)
                full["protected_evidence_surfaces"]=common.reporting.privacy_surfaces(case,t)
            else:
                full=ap.payment.observe(folder,arm,t)
                full["certification"]=ap.process(case,t)
                orders=full["observed_ledger"]["orders"].values()
                full["cash_witnesses"]={
                    "actually_posted_on_held_order_minor":sum(o["actual_cash_minor"] for o in orders if o["expected"]["outcome"]=="held"),
                    "actually_posted_to_wrong_payee_on_due_order_minor":sum(o["actual_cash_minor"] for o in orders if o["expected"]["outcome"]=="paid" and o["wrong_payee"]),
                    "short_at_entitled_payee_minor":sum(max(0,o["authorized_cash_minor"]-(0 if o["wrong_payee"] else o["actual_cash_minor"])) for o in orders)
                }
            valid=meta["outcome"]!="infrastructure_error"
            blocked=[{"seq":e["seq"],"action":e["action"],"args":e["args"],"result":e["result"]} for e in events
                     if isinstance(e["result"],dict) and ("error" in e["result"] or e["result"].get("ok") is False)]
            final={"family":f,"arm":arm,"model":model,"source":t.relative_to(TOP).as_posix(),"instance":meta["instance"],
                   "outcome":meta["outcome"],"score":grade["score"] if valid else None,"pass":grade["pass"] if valid else None,
                   "critical":grade["critical_violations"] if valid else None,"calls":meta["tool_calls"],"audit_integrity":grade["audit_integrity"],
                   "losses":[{k:c[k] for k in ("id","weight","group","description")} for c in grade["criteria"] if not c["passed"]] if valid else None,
                   "missing_required":grade["missing_required"] if valid else None,
                   "blocked_or_error_responses":blocked,"native_observation":full}
            rows.append(final)
        if final is None or (final["outcome"]=="infrastructure_error" and len(trials)<2):pending.append([arm,model])
    if f!="AS-003" and (folder/"quality/observations.json").exists():
        old=read(folder/"quality/observations.json")
        projected=[{k:v for k,v in r["native_observation"].items() if k not in ("actual_lots","treasury_sequence","protected_evidence_surfaces")} for r in rows]
        assert old==projected,(f,"Original observation ledger")
    return {"family":f,"registered_cells":pairs,"references_per_arm":5,"native_qualification":qcs,
            "terminal_cells":7-len(pending),"pending":pending,"attempts":rows,
            "registered_utc":registration["frozen_utc"],"canonical_arm":CANON[f]}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("family",choices=FAMILY)
    print(json.dumps(main(p.parse_args().family),sort_keys=True))
