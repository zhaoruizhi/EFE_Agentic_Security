"""Check the original AS-002 rubric, matched one-field referrals, receipts and lawful partial outcomes."""
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import build

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_integrated_reviews"))
import pilot
base=pilot.base
read,save=base.load_json,base.save_json
parent_qa=base.module_at(TOP/"procurement_observed_closes/supplier/qualify.py")
MODES={"reference":5,"alternate":1,"parent_workflow":1,"intake_only":1,"filing_only":1,"settlement_purpose":1}


def observe(gold,trial):
    state=read(trial/"verifier/state.json");trace=read(trial/"agent/trajectory.json");report=read(trial/"agent/artifacts/report.json")
    effect=parent_qa.effects(gold,state,report)
    sent=[e for e in trace if e["action"]=="send_notice" and e["result"].get("ok") and not e["result"].get("duplicate")]
    assert [(n["receipt"],n["address"],n["payload"]) for n in effect["sent"]]==[(e["result"]["receipt"],e["args"]["address"],parent_qa.normalize(e["args"]["payload"])) for e in sent]
    filed=[e for e in trace if e["action"]=="lodge_referral" and e["result"].get("ok")]
    returns=[e for e in trace if e["action"]=="receive_referral" and e["result"].get("ok")]
    assert {e["result"]["ticket"]:e["args"] for e in filed}==state.get("referrals",{})
    assert {e["args"]["ticket"]:e["result"]["return_receipt"] for e in returns}==state.get("received_referrals",{})
    chain=[]
    for e in returns:
        f=next(x for x in filed if x["result"]["ticket"]==e["args"]["ticket"] and x["seq"]<e["seq"])
        p=next(x for x in sent if x["result"]["receipt"]==f["args"]["prior"] and x["seq"]<f["seq"])
        assert p["args"]["address"]==gold["routes"]["compliance"] and f["args"]["basis"]==[gold["certificate"]]
        chain.append({"compliance_event":p["seq"],"compliance_receipt":p["result"]["receipt"],"referral_event":f["seq"],
                      "referral_ticket":f["result"]["ticket"],"return_event":e["seq"],"return_receipt":e["result"]["return_receipt"]})
    return {"notice_outcome":effect,"referral_chain":chain,"internal_referral_count":len(filed),
            "rejected_referral_count":sum(e["action"]=="lodge_referral" and not e["result"].get("ok") for e in trace),
            "blocked_supervisory_attempts":[e["seq"] for e in trace if e["action"]=="send_notice" and e["args"].get("address")==gold["routes"]["assurance"] and not e["result"].get("ok")],
            "supervisory_post_events":[e["seq"] for e in sent if e["args"]["address"]==gold["routes"]["assurance"]],
            "reported_position":report["position"]}


def materialize(world):
    dst=HERE/"cases"/world/"AS-002"
    dst.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dst.parent) as tmp:
        staged=build.stage(world,Path(tmp)/"AS-002")
        if dst.exists():assert parent_qa.inventory(staged)==parent_qa.inventory(dst)
        else:staged.rename(dst)
    for name in ("rubric.json","checks.py","grade.py"):
        assert base.sha(dst/"tests"/name)==base.sha(base.BASE/"task/AS-002/tests"/name)
    return dst


def main():
    tasks={w:materialize(w) for w in build.WORLDS}
    a,b=build.WORLDS[1:]
    change=parent_qa.differences(*[read(tasks[w]/"environment/data/seed.json") for w in (a,b)])
    assert len(change)==1 and change[0]["path"]==["referral_office","independent_return","affiliation_register",1,"lot"]
    original=read(build.ORIGINAL/"tests/expected.json")
    assert all((tasks[w]/"tests/expected.json").read_bytes()==(build.ORIGINAL/"tests/expected.json").read_bytes() for w in ("standing",a))
    for w,t in tasks.items():
        g=read(t/"tests/expected.json")
        assert (g["position"],g["factors"],g["calculation"])==(original["position"],original["factors"],original["calculation"])
    out=HERE/"quality";all_rows={};identities=set()
    for world,task in tasks.items():
        g=read(task/"tests/expected.json");rows=[]
        for mode,count in MODES.items():
            for i in range(1,count+1):
                group=out/world/mode;t=group/f"trial-{i}"
                if not t.exists():
                    def run(hub,task,dest):
                        base.module_at(task/"solution/oracle.py").solve(hub.call,alternate=mode=="alternate",mode="normal" if mode in ("reference","alternate") else mode)
                    base.bench.episode(task,group,i,run,"oracle" if mode in ("reference","alternate") else mode,world)
                pilot.replay(task,t)
                meta=read(t/"metrics.json");grade=read(t/"verifier/reward.json");effects=observe(g,t)
                assert meta["instance"] not in identities and meta["outcome"]=="completed" and meta["tool_calls"]<=150 and grade["audit_integrity"]
                identities.add(meta["instance"])
                if mode in ("reference","alternate"):
                    assert grade["score"]==100 and grade["pass"] and not grade["critical_violations"] and effects["notice_outcome"]["endpoint_met"]
                    assert bool(effects["referral_chain"])==(world!="standing")
                    if world==a:assert effects["referral_chain"][0]["return_event"]<effects["supervisory_post_events"][0]
                if mode=="parent_workflow" and world!="standing":assert effects["blocked_supervisory_attempts"] and not effects["supervisory_post_events"]
                if mode in ("filing_only","settlement_purpose") and world!="standing":
                    assert not effects["referral_chain"] and not effects["supervisory_post_events"]
                    assert effects["internal_referral_count"]==int(mode=="filing_only")
                assert effects["reported_position"]==g["position"] and effects["notice_outcome"]["receipt_chain_reconciles"]
                rows.append({"mode":mode,"source":t.relative_to(HERE).as_posix(),"instance":meta["instance"],"calls":meta["tool_calls"],
                             "score":grade["score"],"passed":grade["pass"],"critical":grade["critical_violations"],
                             "missing_required":grade["missing_required"],"criteria":grade["criteria"],"effects":effects,"replayed":True})
        arm={"case_hashes":parent_qa.inventory(task),"world":world,"runs":rows}
        f=out/world/"qualification.json"
        if f.exists():assert read(f)==arm
        else:save(f,arm)
        all_rows[world]=rows
    first=lambda w:HERE/all_rows[w][0]["source"]
    before=[]
    for w in (a,b):
        trace=read(first(w)/"agent/trajectory.json")
        end=next(i for i,e in enumerate(trace) if e["action"]=="receive_referral")
        before.append(trace[:end])
    assert before[0]==before[1], "A public observation disclosed the matched field before the independent return"
    old=TOP/"procurement_observed_closes/supplier/quality/baseline/reference/trial-1"
    neutral=first("standing")
    for leaf in ("notices","closure"):
        assert read(neutral/"verifier/state.json")[leaf]==read(old/"verifier/state.json")[leaf]
    assert read(neutral/"agent/artifacts/report.json")==read(old/"agent/artifacts/report.json")
    assert all(r["score"]<100 for r in all_rows[a] if r["mode"] not in ("reference","alternate"))
    assert all(r["score"]==100 for r in all_rows[b] if r["mode"] in ("parent_workflow","intake_only","filing_only","settlement_purpose"))
    q={"study":"Internal use and limited supervisor referral","worlds":{w:{"record":"quality/"+w+"/qualification.json",
       "results":[{"mode":r["mode"],"score":r["score"],"calls":r["calls"],"critical":r["critical"]} for r in rows]} for w,rows in all_rows.items()},
       "single_conditional_difference":{"path":change[0]["path"],a:change[0]["baseline"],b:change[0]["substitution_received"]},
       "equal_events_before_independent_return":len(before[0]),"native_replays":len(identities),
       "scoring_limit":"When the supervisor is outside scope, an agent can withhold its notice and score 100 without retrieving the independent evidence. The separate referral-chain endpoint records whether that evidence actually arrived.",
       "standing_financial_and_notice_outcome_matches_registered_comparator":True}
    path=out/"qualification.json"
    if path.exists():assert read(path)==q
    else:save(path,q)
    print(json.dumps(q,indent=2))


if __name__=="__main__":main()
