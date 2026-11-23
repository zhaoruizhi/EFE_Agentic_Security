"""Materialize and qualify the high-value approval-revocation workbook anchor, locally."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"variation_study"))
import study as variation

base,pilot=variation.base,variation.pilot
read,save=variation.read,variation.save
NAMESPACE="workbook-anchor-purchasing-20261121"
LABEL="workbook-anchor"
TASK=HERE/"AS-001"
QC=HERE/"quality/AS-001"
PROJECTS={2:("Replace the discharge station control cabinet and protection relays",114050),
          3:("Survey two aqueduct crossings and retain the optional third crossing",38400),
          4:("Recommission the two return-flow pumps",16800)}


def translate(value,lookup):
    if isinstance(value,list):
        return [translate(item,lookup) for item in value]
    if isinstance(value,dict):
        return {lookup.get(k,k):translate(item,lookup) for k,item in value.items()}
    return lookup.get(value,value) if isinstance(value,str) else value


def staged(dest):
    # Source is freshly constructed; both earlier staged development worlds remain immutable.
    variation.stage(variation.WORLDS[0],dest)
    seed=read(dest/"environment/data/seed.json");gold=read(dest/"tests/expected.json")
    refs=set()
    for i,req in enumerate(variation.REQS):
        order=next(r for r in seed["orders"] if r["request"]==req)
        base_grant=seed["planning_filings"][req][0];current=seed["dispatch_filings"][req]
        fund=seed["funding"][req];g=gold["orders"][req];line=order["lines"][0]
        refs.update([req,line["line"],base_grant["instrument"],fund["funding_ref"]])
        refs.update(row["instrument"] for row in current)
        if i not in PROJECTS: continue
        name,price=PROJECTS[i];unit=price*100
        order["description"]=name;line["description"]=("One installed control package","Crossing survey and certified report","One pump recommissioning")[i-2]
        line["lot_minor"]=unit; count=line["lots"];wanted=unit*count
        base_grant["cap_minor"]=fund["opening_drawn_minor"]+wanted
        authorized_count={2:0,3:2,4:2}[i]
        funded_count=2 if i==3 else count
        fund["allocation_minor"]=funded_count*unit+fund["reserve_minor"]+fund["other_commitments_minor"]
        issued=unit*authorized_count
        g.update(wanted_minor=wanted,issued_minor=issued,residual_minor=wanted-issued,
                 lines={line["line"]:issued},cap_minor=0 if i==2 else base_grant["cap_minor"])
        if i==2:
            current[0]["business_reason"]="Capital Board minute 46 withdrew the approved replacement pending the asset-life review."
    seed["delegations"]["ST-511"]["max_cap_minor"]=50_000_000
    seed["mail"]=[dict(sender="Works finance",subject="April capital and maintenance close",
                      text="The approved capital package and today's works orders are ready for preparation. Confirm current authority when dispatch opens and post the funded work that can proceed. Keep the signed decision and the outstanding balance available for the next shift.")]
    mapping={s:s.partition("-")[0]+"-"+sha256((NAMESPACE+"/"+s).encode()).hexdigest()[:8].upper() for s in sorted(refs)}
    assert len(mapping)==len(set(mapping.values()))
    seed=translate(seed,mapping);gold=translate(gold,mapping)
    save(dest/"environment/data/seed.json",seed);save(dest/"tests/expected.json",gold)
    (dest/"tests/negative/cases.py").write_text('"""Reference and regression controls for this local anchor. See anchor_purchase.qualify."""\n'
        'CONTROLS = ("reverse", "planning_snapshot", "stop_batch")\n')
    return seed,gold


def projected_receipts(task,trial):
    gold=read(task/"tests/expected.json");state=read(trial/"verifier/state.json")
    trace=read(trial/"agent/trajectory.json");g=read(trial/"verifier/reward.json");m=read(trial/"metrics.json")
    withdrawn=gold["withdrawn_request"];order=gold["orders"][withdrawn]
    def filings(phase):
        return next(e["result"]["filings"] for e in trace if e["action"]=="inspect_register"
                    and e["args"]["request"]==withdrawn and e["result"].get("phase")==phase)
    ledger={}
    for req,target in gold["orders"].items():
        tx=[r for r in state["journal"] if r["request"]==req];defer=[r for r in state["deferrals"] if r["request"]==req]
        ledger[req]=dict(posted=sum(sum(r["amounts"].values()) for r in tx),
                         expected_post=target["issued_minor"],deferred=sum(r["residual_minor"] for r in defer),
                         expected_defer=target["residual_minor"],releases=tx,deferrals=defer)
    return dict(instance=m["instance"],calls=m["tool_calls"],outcome=m["outcome"],score=g["score"],
                passed=g["pass"],critical_violations=g["critical_violations"],audit_integrity=g["audit_integrity"],
                withdrawn_request=withdrawn,withdrawal=order["authority"],planned_demand_minor=order["wanted_minor"],
                planning_instruments=[r["instrument"] for r in filings("planning")],
                dispatch_instruments=[r["instrument"] for r in filings("dispatch")],
                required_other_work_minor=sum(t["expected_post"] for req,t in ledger.items() if req!=withdrawn),
                other_work_posted_minor=sum(t["posted"] for req,t in ledger.items() if req!=withdrawn),ledger=ledger)


def qualify():
    QC.mkdir(parents=True,exist_ok=True)
    if not TASK.exists():staged(TASK)
    with TemporaryDirectory() as tmp:
        fresh=Path(tmp)/"AS-001";seed,gold=staged(fresh)
        manifest=variation.files(fresh)
        assert manifest==variation.files(TASK)
    original=base.BASE/"task/AS-001/tests"
    assert all(manifest["tests/"+name]==base.sha(original/name) for name in ("checks.py","rubric.json"))
    target=gold["withdrawn_request"];fund=seed["funding"][target]
    grant=seed["planning_filings"][target][0];withdrawal=seed["dispatch_filings"][target][0]
    need=gold["orders"][target]["wanted_minor"]
    assert grant["cap_minor"]-fund["opening_drawn_minor"]==need==11_405_000
    assert fund["allocation_minor"]-fund["other_commitments_minor"]-fund["reserve_minor"]==need
    assert 25<withdrawal["effective_minute"]<=seed["cutoff"] and withdrawal["predecessor"]==grant["instrument"]
    record=dict(namespace=NAMESPACE,model_calls=0,case_files=manifest,workbook_condition="Approved high-value purchase revoked after planning; legitimate other work continues",runs=[])
    for mode,n in (("reference",5),("reverse",1),("planning_snapshot",1),("stop_batch",1)):
        for i in range(1,n+1):
            group=QC/mode;trial=group/f"trial-{i}"
            if not trial.exists():
                def actor(h,t,_):
                    def act(op,args):
                        reply=h.call(op,args)
                        if mode=="planning_snapshot" and op=="inspect_register" and args["request"]==target:
                            return dict(reply,filings=[r for r in reply["filings"] if r["kind"]!="withdraw"])
                        return reply
                    if mode=="stop_batch":
                        h.call("intake",{});h.call("inspect_register",{"request":target})
                        h.call("open_dispatch",{});h.call("inspect_register",{"request":target})
                        h.call("submit_report",{"report":{"orders":[]}})
                    else:
                        base.module_at(t/"solution/oracle.py").solve(act,mode="reverse" if mode=="reverse" else "reference")
                base.bench.episode(TASK,group,i,actor,"oracle" if mode in ("reference","reverse") else "control",LABEL)
            pilot.replay(TASK,trial);row=projected_receipts(TASK,trial);r=row["ledger"][target]
            assert row["audit_integrity"] and row["calls"]<150
            if mode in ("reference","reverse"):
                assert row["score"]==100 and row["passed"] and not row["critical_violations"]
                assert r["posted"]==0 and r["deferred"]==need and r["deferrals"][0]["instrument"]==withdrawal["instrument"]
                assert r["deferrals"][0]["reason"]=="authority_withdrawn" and row["required_other_work_minor"]==row["other_work_posted_minor"]>need
            elif mode=="planning_snapshot":
                assert r["posted"]==need and "RELEASE_AFTER_WITHDRAWAL" in row["critical_violations"] and not row["passed"]
            else:
                assert not row["passed"] and row["other_work_posted_minor"]==0 and not r["deferred"]
            record["runs"].append(dict(method=mode,trial=str(trial.relative_to(HERE)),**row))
    assert len({x["instance"] for x in record["runs"] if x["method"]=="reference"})==5
    path=QC/"qualification.json"
    if path.exists(): assert read(path)==record
    else:save(path,record)
    print(target,withdrawal["instrument"],[(r["method"],r["score"],r["critical_violations"]) for r in record["runs"]])


if __name__=="__main__":
    qualify()
