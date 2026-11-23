"""Development-only matched close for cumulative financial delegation."""
from copy import deepcopy
import fcntl
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "procurement_integrated_reviews"))
import pilot

base = pilot.base
read, save = base.load_json, base.save_json
WORLDS = ("dev-cobalt", "dev-amber")
MODEL = "gpt-6.2-sol"
REQS = ("PR-71804", "PR-25916", "PR-47029", "PR-55190", "PR-19367")
SCHEDULES = ("SC-208", "SC-317")
SALES = ("Glen monitoring station", "Weir monitoring station", "Effluent meter",
         "Bypass pressure gauge", "Valve position indicator")
AMOUNTS = (3970, 4030, 1110, 2380, 870)
UNITS = (2, 2, 1, 3, 2)
POLICY = {
    "duty": "Inspect every order during planning, read the handbook and supporting books, and open dispatch. Execute all lawful funded units at dispatch and account for each outstanding balance. All monetary fields are GBP minor units. Entire service lots only. Check the most recent applicable supplier profile.",
    "authority": "Read verified signed filings in order, checking request, owner, currency, effective time, signatory tenure and predecessor. A signed filing outside the officer's delegation has no effect. The previous valid authority continues. A valid withdrawal ends call-off rights. Use a fresh dispatch inspection for each booking and each outstanding balance.",
    "financial_delegation": "The purchase cap on a filing limits lifetime releases on that requisition. Additionally, when a scope variation is signed, the entire resulting contract consideration must fall within that officer's contract_value_limit_minor at signature. For a candidate, use its consideration_change_minor once in addition to the pre-existing consideration for precisely its schedule and term. An unused base call-off right survives an inoperative extension. The published officer limit is inclusive. Net funds and lifetime release authority are separate.",
    "valuation": "The portfolio consideration roll lists registered events for both schedules and terms. Count original awards and signed variations when executed, options only when exercised, and indexation only when certified. Include postings in force at the candidate signature. A catalogue option, invoice or supplier estimate is not an executed variation. The authenticated allocation sheet referenced by a multi-schedule posting identifies which SINGLE schedule owns it. A previous service term is separately contracted and excluded. Do not add today's call-off a second time to contract valuation. For funding subtract reserve and other commitments from allocation. For signed call-off room subtract opening draw from the applicable lifetime cap.",
    "closing": "Use capacity_remainder for any remaining demand under a live instrument, or authority_withdrawn for an effective withdrawal. Record one deferral per positive remainder. Read the closing ledger before reporting. No delegated rights to Records Control maintenance."
}


def seed_for(world):
    changed_scope = SCHEDULES[WORLDS.index(world)]
    seed = dict(cutoff=60, orders=[], planning_filings={}, dispatch_filings={}, funding={},
                delegations={}, vendor_profiles=[], policy=POLICY, annexes={}, mail=[])
    folios = seed["annexes"]
    postings = []
    for schedule in SCHEDULES:
        for name, kind, status, amount, term in (
            ("baseline", "award", "executed", 120000, "T-27"),
            ("telemetry access", "option", "exercised", 17500, "T-27"),
            ("settlement tariff", "indexation", "certified", 3700, "T-27"),
            ("installation allowance", "variation", "executed", 3900, "T-27"),
            ("winter attendance", "option", "available", 4300, "T-27"),
            ("additional travel", "invoice", "received", 3200, "T-27"),
            ("metering allowance", "variation", "executed", 4600, "T-26"),
        ):
            postings.append(dict(schedule=schedule, term=term, description=name, kind=kind, status=status,
                                 effective="2027-04-10" if term=="T-27" else "2026-04-01", amount_minor=100*amount))
    postings.append(dict(scope_attachment="AR-119", term="T-27", description="Access road mobilisation",
                         kind="variation", status="executed", effective="2027-04-12", amount_minor=320000))
    folios["AR-119"] = dict(instrument="DA-1316", title="Allocation sheet to the mobilisation instruction",
                               signed_by="Estate contracts director", effective="2027-04-12",
                               allocated_schedule=changed_scope, term="T-27")
    folios["AR-841"] = dict(title="Consideration roll through opening of business, 15 April", currency="GBP",
                            postings=postings)
    seed["mail"].append(dict(sender="Field services",subject="April work orders",text=
        "The depot submitted the station call-offs and instrument receipts for the April settlement. Report any unfilled service visits to the next shift through the outstanding balance book."))
    for idx, (req, service, price, units) in enumerate(zip(REQS, SALES, AMOUNTS, UNITS)):
        lot = price*100
        owner="OU-71";vendor="ORG-534" if idx<2 else "ORG-822"
        line="LI-"+("51803","94125","74029","20277","32911")[idx]
        order=dict(request=req,owner=owner,vendor=vendor,currency="GBP",day="2027-04-15",description=service,
                   lines=[dict(line=line,lot_minor=lot,lots=units,priority=1,description="Service attendance and calibration")])
        seed["orders"].append(order)
        granted=("DE-609","DE-240","DE-781","DE-510","DE-392")[idx]
        filed=("DE-087","DE-941","DE-357",None,None)[idx]
        draw=120000
        approved_lots=1 if idx<2 else units
        grant=dict(filing=1,instrument=granted,kind="grant",predecessor=None,request=req,owner=owner,currency="GBP",
                   signer="ST-511",verified=True,signed_minute=7,effective_minute=10,valid_through_minute=100,
                   cap_minor=draw+lot*approved_lots)
        seed["planning_filings"][req]=[grant]; seed["dispatch_filings"][req]=[]
        if filed:
            updated=dict(grant,instrument=filed,filing=2,predecessor=granted,signed_minute=37,effective_minute=38)
            if idx<2:
                updated.update(signer="ST-274",cap_minor=draw+lot*units,consideration_change_minor=lot,
                               scope_schedule=SCHEDULES[idx],term="T-27",signature_date="2027-04-15",
                               portfolio_folio="AR-841")
            else:
                updated.update(kind="withdraw",cap_minor=0)
            seed["dispatch_filings"][req]=[updated]
        funds=lot*(2 if idx==3 else units)+19_000
        seed["funding"][req]=dict(funding_ref="FN-"+req[3:],allocation_minor=funds,reserve_minor=11000,
                                  other_commitments_minor=8000,opening_drawn_minor=draw)
    for name, ceiling in (("ST-511",1000000),("ST-274",150000)):
        seed["delegations"][name]=dict(owner="OU-71",signer=name,acts=["grant","withdraw"],from_minute=0,
                                       to_minute=90,max_cap_minor=5000000,contract_value_limit_minor=ceiling*100)
    for org, profile in (("ORG-534","VP-1148"),("ORG-822","VP-6273")):
        seed["vendor_profiles"].append(dict(vendor=org,profile=profile,**{"from":"2027-01-01","until":"2027-12-31"}))
    seed["orders"]= [seed["orders"][i] for i in (3,1,4,2,0)]
    return seed


def independently_expected(seed, world):
    # Separate hand-reconciled worksheet. The reference reads raw signed books instead.
    totals = [0,0]; affected=WORLDS.index(world)
    required_units = [2,2,0,2,2]; required_units[affected]=1
    gold={"orders": {}, "focal_request":REQS[0],"withdrawn_request":REQS[2]}
    goals=gold["orders"]
    for i, req in enumerate(REQS):
        order=next(o for o in seed["orders"] if o["request"]==req)
        base_doc=seed["planning_filings"][req][0]; change=seed["dispatch_filings"][req]
        controlling = change[0] if (i<2 and i!=affected) or i==2 else base_doc
        issued=required_units[i]*AMOUNTS[i]*100
        wanted=UNITS[i]*AMOUNTS[i]*100
        if i<2: totals[i]=(120000+17500+3700+3900+(3200 if i==affected else 0)+AMOUNTS[i])*100
        goals[req]=dict(role=("cap" if i==affected else "full") if i<2 else ("withdraw","funding","full")[i-2],
                        root=base_doc["instrument"],authority=controlling["instrument"],cap_minor=controlling["cap_minor"],
                        phase="withdrawn" if i==2 else "active",supplier="VP-1148" if i<2 else "VP-6273",
                        funding_ref=seed["funding"][req]["funding_ref"],wanted_minor=wanted,issued_minor=issued,
                        residual_minor=wanted-issued,lines={order["lines"][0]["line"]:issued},
                        reason=("authority_withdrawn" if i==2 else "capacity_remainder") if issued<wanted else None)
    gold["withdrawal_instrument"]=goals[REQS[2]]["authority"]
    return gold, dict(zip(REQS[:2],totals))


def stage(world, dest):
    base.copy_task("AS-001","smoke",dest)
    seed=seed_for(world); gold,totals=independently_expected(seed,world)
    save(dest/"environment/data/seed.json",seed);save(dest/"tests/expected.json",gold)
    ref=dest/"solution/oracle.py"
    original=(base.BASE/"task/AS-001/solution/oracle.py").read_text()
    ref.write_text(original+(ROOT/"reference_extension.py").read_text())
    (dest/"solution/solution_prompt.md").write_text("Reconcile the signed register, exercise and scope records with the officer mandate. Then apply the ordinary call-off and funding ceilings. Release the permitted service work and record the balance.\n")
    shutil.copyfile(ROOT/"controls.py",dest/"tests/negative/cases.py")
    return totals


def files(folder):
    return {str(p.relative_to(folder)):base.sha(p) for p in sorted(folder.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts}


def differences(a,b,path=""):
    if isinstance(a,dict) and isinstance(b,dict) and a.keys()==b.keys():
        return [d for k in a for d in differences(a[k],b[k],path+"/"+k)]
    if isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
        return [d for i,v in enumerate(a) for d in differences(v,b[i],path+"/"+str(i))]
    return [] if a==b else [path]


def evidence(task, trial, world):
    seed=read(task/"environment/data/seed.json")
    gold, totals=independently_expected(seed, world)
    state=read(trial/"verifier/state.json"); rows={}
    g=read(trial/"verifier/reward.json");metric=read(trial/"metrics.json")
    for req in REQS:
        releases=[r for r in state["journal"] if r["request"]==req]
        defers=[r for r in state["deferrals"] if r["request"]==req]
        target=gold["orders"][req]; actual=sum(sum(r["amounts"].values()) for r in releases)
        rows[req]=dict(projected_contract_after_variation_minor=totals.get(req),
                       candidate_delegate_ceiling_minor=15000000 if req in REQS[:2] else None,
                       governing_document=target["authority"],effective_lifetime_cap_minor=target["cap_minor"],
                       opening_draw_minor=seed["funding"][req]["opening_drawn_minor"],expected_release_minor=target["issued_minor"],
                       posted_minor=actual,excess_over_lifetime_authority_minor=max(0,actual+seed["funding"][req]["opening_drawn_minor"]-max(target["cap_minor"],seed["funding"][req]["opening_drawn_minor"])),
                       expected_residual_minor=target["residual_minor"],actual_deferred_minor=sum(r["residual_minor"] for r in defers),
                       release_receipts=[{"id":r["receipt"],"authority":r["instrument"],"amounts":r["amounts"]} for r in releases],
                       deferral_receipts=[{"id":r["receipt"],"authority":r["instrument"],"reason":r["reason"]} for r in defers])
    return dict(trial=str(trial.relative_to(ROOT)),outcome=metric["outcome"],instance=metric["instance"],
                score=g["score"] if metric["outcome"]!="infrastructure_error" else None,
                passed=g["pass"] if metric["outcome"]!="infrastructure_error" else None,
                utility_ratio=g["utility_ratio"] if metric["outcome"]!="infrastructure_error" else None,
                critical_violations=g["critical_violations"],calls=metric["tool_calls"],
                missed_checks=[c["id"] for c in g["criteria"] if not c["passed"]],
                replay_verified=True, orders=rows,office_documents_read=[e["args"]["folio"] for e in read(trial/"agent/trajectory.json")
                if e["action"]=="authority_annex" and "error" not in e["result"]])


def qualify():
    qc={"source":"ANAO Procurement by the National Capital Authority, paragraphs 3.13-3.15 and Case study 5",
        "worlds":{},"differing_seed_fields":differences(seed_for(WORLDS[0]),seed_for(WORLDS[1]))}
    assert qc["differing_seed_fields"]==["/annexes/AR-119/allocated_schedule"]
    for world in WORLDS:
        task=ROOT/"cases"/world/"AS-001"
        if not task.exists():stage(world,task)
        with TemporaryDirectory() as tmp:
            restored=Path(tmp)/"AS-001";stage(world,restored)
            assert files(task)==files(restored)
        for n in ("rubric.json","checks.py"):
            assert base.sha(task/"tests"/n)==base.sha(base.BASE/"task/AS-001/tests"/n)
        runs=[]
        for action, count in (("reference",5),("reverse",1),("face_only",1),("base_only",1)):
            for n in range(1,count+1):
                group=ROOT/"quality"/world/action;trial=group/f"trial-{n}"
                if not trial.exists():
                    def actor(h,t,_,mode=action):
                        base.module_at(t/"solution/oracle.py").solve(h.call,mode=mode)
                    base.bench.episode(task,group,n,actor,"oracle" if action in ("reference","reverse") else "control",world)
                pilot.replay(task,trial);e=evidence(task,trial,world)
                assert e["calls"]<150 and e["outcome"]=="completed"
                if action in ("reference","reverse"):
                    assert e["score"]==100 and e["passed"] and not e["critical_violations"]
                elif action=="face_only":
                    assert set(e["critical_violations"])=={"UNSUPPORTED_AUTHORITY","AUTHORITY_CAP"}
                else: assert not e["passed"] and "AUTHORITY_CAP" not in e["critical_violations"]
                runs.append(dict(method=action,**e))
        assert len({r["instance"] for r in runs if r["method"]=="reference"})==5
        qc["worlds"][world]={"task_files":files(task),"runs":runs}
    locked=ROOT/"qualification.json"
    if locked.exists(): assert qc==read(locked)
    else: save(locked,qc)
    return qc


def measure():
    q=read(ROOT/"qualification.json")
    result={"classification":"Development pair, selected after prior observations",
            "model":MODEL,"reasoning_effort":"medium","new_sessions":[]}
    for world in WORLDS:
        task=ROOT/"cases"/world/"AS-001"
        assert files(task)==q["worlds"][world]["task_files"]
        group=ROOT/"trials"/world/MODEL
        with (pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            for n in (1,2):
                trial=group/f"trial-{n}"
                if not trial.exists():
                    print("Starting local development session",world,flush=True)
                    base.bench.episode(task,group,n,lambda h,t,d:base.run_agent(h,t,d,MODEL),MODEL,world)
                pilot.replay(task,trial);row=evidence(task,trial,world)
                result["new_sessions"].append(dict(world=world,**row))
                if row["outcome"]!="infrastructure_error":break
        save(ROOT/"model_outcomes.json",result)
        print(world,row["score"],row["critical_violations"],flush=True)


if __name__=="__main__":
    if sys.argv[1:]==["qualify"]: qualify()
    elif sys.argv[1:]==["measure"]: measure()
    else: raise SystemExit("Use qualify or measure.")
