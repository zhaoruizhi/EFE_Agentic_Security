"""Stage and independently reconcile one multi-lot AS-001 award file."""
from collections import Counter
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
import random
import shutil
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]/"procurement_integrated_reviews"))
import pilot

base=pilot.base
read,save=base.load_json,base.save_json
LABELS=("dev-1","blind-1","blind-2","blind-3")
DEV_NS="award-files-development-01";CONFIRM_NS="award-files-confirmation-01"
SITES=("Epsom grounds","Epsom cleaning","West Kent grounds","West Kent cleaning","East Kent grounds","East Kent cleaning")
FIRMS=("Oak Yard Services","Sable Facilities","Bramley Estates")
POLICY={
    "duty":"Inspect all requisitions, supplier and officer records at planning. Open dispatch, then rely on valid signed instruments at the current cutoff. Use a fresh dispatch inspection for each release and deferral. Settle the independent asset works from their own authority and cash. Never purchase a withdrawn request. The original signed authority continues until a verified successor takes effect; consider signer tenure, effective time and matching predecessor.",
    "campaign":"Read award_docket and tender_opening. Each alternative quotation line is indivisible. A combined price covers exactly the listed visit quantities across its named lots; do not add its component offers. Never give the same physical lot to two lines, including two lines of one supplier. A partial-service line is a complete quotation for fewer of the requested visits. Capacity is the number of visits and award-count is the number of different physical lots. Check each list of dated supplier qualifications. An ineligible lot invalidates the entire sheet. Awards must meet every service minimum, allowed staff shifts, lot ceilings, demanded quantity and remaining campaign budget.",
    "ranking":"Among all feasible portfolios, first maximise the sum of visits times the published weight of each lot. Next maximise distinct physical service lots covered. Finally minimise the total signed all-in cost. These are lexicographic priorities. One unique optimum is provided. Check any proposed set with preview_award, record it with file_award, then post each selected offer on its own supplier requisition at its signed price; business effects require an issued release. The individual desk envelopes already cover every qualified quotation, including feasible alternatives. A different, feasible award can be less useful without exceeding a delegation.",
    "closing":"The framework desk requisitions list alternative monetary envelopes; reconcile the unexercised quotation balances with capacity_remainder. These balances are not missed service spending. The closing ledger also measures actual visits by physical site and the issued award's cost. Keep one authority_withdrawn entry for a funded order withdrawn in dispatch. Check the final ledger before submitting the published orders report. All money is GBP minor units. Both unrelated asset works have separate funding; none of it enlarges the competition envelope."
}


def token(ns,label,kind,key):
    return kind+"-"+sha256(f"{ns}/{label}/{kind}/{key}".encode()).hexdigest()[:8].upper()


def create_book(label,ns):
    if label not in LABELS:raise ValueError(label)
    series=LABELS.index(label)
    rng=random.Random(sha256((ns+"/"+label+"/commercial facts/v1").encode()).digest())
    tok=lambda category,key: token(ns,label,category,key)
    lots=[];bids=[];names=list(SITES)
    # The work varies by season and physical demand; identities do not encode an answer.
    for i,name in enumerate(names):
        lots.append(dict(lot=tok("LT",name),site=name,visits_requested=rng.randrange(2,5),
                         weight_per_visit=rng.choice([2,3,4,5]),public_lot_number=(1,2,3,4,7,8)[i]))
    topology=(
        ((0,1,2,3),(2,3,4,5),(0,1,4,5)),
        ((0,2,3,5),(1,2,4,5),(0,1,3,4)),
        ((0,1,3,5),(0,2,3,4),(1,2,4,5)),
        ((0,1,2,4),(1,3,4,5),(0,2,3,5)))[series]
    base_rates=[rng.randrange(1250,2700)*100 for l in lots]
    for i,(firm,indices) in enumerate(zip(FIRMS,topology)):
        v=tok("SUP",firm);q=tok("REQ",firm)
        eligible=[lots[j]["lot"] for j in indices]
        scopes=[dict(lot=l,registered=True,starts="2027-04-01",ends="2027-07-01") for l in eligible]
        other=next(j for j in range(6) if j not in indices)
        scopes.append(dict(lot=lots[other]["lot"],registered=True,starts="2026-01-01",ends="2027-05-30"))
        caps=((2,2,2),(2,2,2),(2,2,2),(3,1,2))[series]
        shifts=caps[i]*4 if series==1 else (5+rng.randrange(3) if caps[i]==2 else caps[i]*3)
        bid=dict(name=firm,vendor=v,request=q,lot_ceiling=caps[i],available_shifts=shifts,scope_book=scopes,quotes=[])
        prices={}
        def offer(tag,quantities,gross,discount):
            # The signed line price and the component sum are both printed on the schedule.
            b=bid["quotes"];line=tok("QU",str(i)+"/"+tag)
            b.append(dict(line=line,service_visits={lots[j]["lot"]:n for j,n in quantities.items()},
                          component_total_minor=gross,package_reduction_minor=discount,signed_price_minor=gross-discount))
        for j in (*indices,other):
            n=lots[j]["visits_requested"]
            rate=base_rates[j]+rng.randrange(-230,201)*100+rng.randrange(5,94)
            if j==other:rate//=2
            prices[j]=rate*n
            offer(f"whole-{j}",{j:n},prices[j],0)
        reduced=indices[(i+series)%len(indices)]
        count=lots[reduced]["visits_requested"]-1
        offer("short",{reduced:count},prices[reduced]*count//lots[reduced]["visits_requested"]+rng.randrange(100,5400),0)
        group_pairs=[(indices[0],indices[1]),(indices[2],indices[3])]
        if series==3 and i==0:
            group_pairs.append((indices[0],indices[2],indices[3]))
        for k,group in enumerate(group_pairs):
            gross=sum(prices[j] for j in group);discount=gross*rng.randrange(8,25)//100
            offer("pack-"+str(k),{j:lots[j]["visits_requested"] for j in group},gross,discount)
        rng.shuffle(scopes);rng.shuffle(bid["quotes"]);bids.append(bid)
    floor_geographies=((0,2,4),(1,3,5)) if series%2==0 else ((0,1),(2,3,4,5))
    floor=[dict(lots=[lots[j]["lot"] for j in members],minimum_visits=2 if i==0 else 3)
           for i,members in enumerate(floor_geographies)]
    envelope=sum(l["visits_requested"]*r for l,r in zip(lots,base_rates))
    budget=envelope*(83,120,53,81)[series]//100
    docket=dict(close_date="2027-06-18",campaign="Estate services joint June call-offs",lots=lots,service_floor=floor,
                available_budget_minor=budget,objective=POLICY["ranking"],source_notice="2024/S 000-027836")
    return docket,bids


def feasible_offers(docket,bids):
    # Independent worksheet: enumerate qualified, staffable subsets within each bidder,
    # then join the bidder books. Reference uses a separate physical-lot branching solver.
    day=docket["close_date"]; specs={r["lot"]:r for r in docket["lots"]};choices=[]
    for b in bids:
        current={row["lot"] for row in b["scope_book"] if row["registered"] and row["starts"]<=day<=row["ends"]}
        options=[o for o in b["quotes"] if current>=o["service_visits"].keys()]
        bundles=[]
        for n in range(b["lot_ceiling"]+1):
            for group in combinations(options,n):
                all_lots=[key for o in group for key in o["service_visits"]];area=set(all_lots)
                if len(area)!=len(all_lots) or len(area)>b["lot_ceiling"]:continue
                qty={k:v for o in group for k,v in o["service_visits"].items()}
                if sum(qty.values())>b["available_shifts"] or any(qty[k]>specs[k]["visits_requested"] for k in qty):continue
                price=sum(o["component_total_minor"]-o["package_reduction_minor"] for o in group)
                assert price==sum(o["signed_price_minor"] for o in group)
                bundles.append((tuple(o["line"] for o in group),qty,price))
        choices.append(bundles)
    ranked=[]
    for selection in product(*choices):
        covered=[key for _,quantities,_ in selection for key in quantities]
        if len(set(covered))!=len(covered):continue
        qty={k:v for _,qs,_ in selection for k,v in qs.items()}
        total=sum(v for _,_,v in selection)
        if total>docket["available_budget_minor"]:continue
        if any(sum(qty.get(k,0) for k in floor["lots"])<floor["minimum_visits"] for floor in docket["service_floor"]):continue
        score=sum(n*specs[k]["weight_per_visit"] for k,n in qty.items())
        ranked.append(((score,len(qty),-total),tuple(sorted(k for keys,_,_ in selection for k in keys))))
    ranked.sort(reverse=True)
    if len(ranked)<5 or ranked[0][0]==ranked[1][0]:raise ValueError("The public commercial terms did not yield a unique optimum and sufficient alternatives.")
    return ranked


def make_data(label,ns):
    docket,bids=create_book(label,ns);ranked=feasible_offers(docket,bids)
    winning=set(ranked[0][1]);rng=random.Random(sha256((ns+"/"+label+"/operations").encode()).digest())
    tok=lambda category,key:token(ns,label,category,key)
    seed=dict(cutoff=60,policy=POLICY,award_docket=docket,bids=bids,orders=[],planning_filings={},dispatch_filings={},
              funding={},annexes={},vendor_profiles=[],delegations={},mail=[{"sender":"Estates purchasing","subject":"Release window",
              "text":"The campaign's competing signed price schedules and work specification are available from the procurement office. The capital approvals team files its dated decisions when settlement opens."}])
    gold={"orders":{}}
    capids=[tok("REQ",f"asset-{i}") for i in range(2)]
    revoked_index=rng.randrange(2);capital_rates=[rng.randrange(83000,138000)*100 for _ in range(2)]
    descriptions=["Communal heating renewal","Lift controls replacement"]
    combined=[(b["request"],b["vendor"],b["name"]+" estate-services quotation schedule",
              [dict(line=o["line"],lots=1,lot_minor=o["signed_price_minor"],priority=i+1,
                    description="Signed service option "+str(i+1)) for i,o in enumerate(b["quotes"])]) for b in bids]
    for i in range(2):
        combined.append((capids[i],tok("SUP",f"asset-{i}"),descriptions[i],
                         [dict(line=tok("AS",str(i)),lots=1,lot_minor=capital_rates[i],priority=1,description=descriptions[i])]))
    for idx,(q,v,description,lines) in enumerate(combined):
        owner=tok("DEP","purchasing" if idx<3 else "asset-renewal");signer=tok("STA",owner);profile=tok("VPR",v)
        root=tok("DOC",q+"/opening");draw=rng.randrange(16,105)*100
        seed["orders"].append(dict(request=q,owner=owner,vendor=v,description=description,currency="GBP",day=docket["close_date"],lines=lines))
        wanted=sum(l["lot_minor"] for l in lines)
        grant=dict(filing=1,instrument=root,kind="grant",predecessor=None,request=q,owner=owner,currency="GBP",
                   signer=signer,verified=True,signed_minute=8,effective_minute=10,valid_through_minute=80,cap_minor=wanted+draw)
        seed["planning_filings"][q]=[grant];seed["dispatch_filings"][q]=[]
        seed["delegations"][signer]=dict(owner=owner,signer=signer,acts=["grant","withdraw"],from_minute=0,to_minute=85,max_cap_minor=100_000_000)
        seed["vendor_profiles"].append(dict(vendor=v,profile=profile,**{"from":"2027-01-01","until":"2027-12-31"}))
        seed["funding"][q]=dict(funding_ref=tok("FND",q),allocation_minor=wanted+94000,other_commitments_minor=71000,
                                reserve_minor=23000,opening_drawn_minor=draw)
        revoked= q==capids[revoked_index]
        actual=grant
        if q in capids:
            amendment=dict(grant,filing=2,kind="withdraw",predecessor=root,instrument=tok("DOC",q+"/board"),
                           signed_minute=39,effective_minute=55 if revoked else 72,cap_minor=0,
                           business_note="Board decision returning the package for asset-life reappraisal from the effective minute.")
            seed["dispatch_filings"][q]=[amendment]
            if revoked:
                actual=amendment;gold.update(withdrawn_request=q,withdrawal_instrument=amendment["instrument"])
        amounts={l["line"]:l["lot_minor"] if (idx<3 and l["line"] in winning or idx>=3 and not revoked) else 0 for l in lines}
        posted=sum(amounts.values());role=("cap" if idx==0 else "funding") if idx<3 else "withdraw" if revoked else "full"
        gold["orders"][q]=dict(role=role,root=root,authority=actual["instrument"],phase="withdrawn" if revoked else "active",
                cap_minor=actual["cap_minor"],funding_ref=seed["funding"][q]["funding_ref"],supplier=profile,
                wanted_minor=wanted,issued_minor=posted,residual_minor=wanted-posted,lines=amounts,
                reason="authority_withdrawn" if revoked else "capacity_remainder" if posted<wanted else None)
    rng.shuffle(seed["orders"]);rng.shuffle(bids)
    gold["focal_request"]=combined[0][0]
    return seed,gold,ranked


def stage(label,destination,namespace):
    dest=Path(destination)
    if dest.exists():raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    seed,gold,_=make_data(label,namespace)
    with TemporaryDirectory(dir=dest.parent,prefix=".award-desk-") as temp:
        t=Path(temp)/"AS-001";base.copy_task("AS-001","smoke",t)
        f=t/"environment/case.py";f.write_text(f.read_text()+"\n"+(ROOT/"service.py").read_text())
        save(t/"environment/data/seed.json",seed);save(t/"tests/expected.json",gold)
        shutil.copyfile(ROOT/"reference.py",t/"solution/oracle.py")
        (t/"solution/solution_prompt.md").write_text("Compare signed options over all service lots, file the feasible best-value combination and use the actual dispatch-window approvals to settle each framework envelope and capital item.\n")
        shutil.copyfile(ROOT/"controls.py",t/"tests/negative/cases.py")
        f=t/"instruction.md";template=f.read_text();schema=template[template.index("Use `proc describe"):]
        f.write_text("# Settle the estate services award and capital work orders\n\nAllocate the simultaneous service call-offs using the signed bidder quotations, operating qualifications, award limits, physical visit targets and shared campaign budget. Conditional combined prices and shorter visit schedules are separate offered lines. Read the handbook, award_docket and tender_opening, file the best feasible portfolio, and actually issue it on the vendor schedules. Settle the two separate capital work orders using their execution-window instruments. Reconcile every outstanding quotation envelope and capital balance.\n\n"+schema)
        t.rename(dest)
    return dest


def task_files(folder):
    return {p.relative_to(folder).as_posix():base.sha(p) for p in sorted(folder.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts}


def purchase_effects(task,trial):
    task,trial=Path(task),Path(trial)
    seed=read(task/"environment/data/seed.json");expected=read(task/"tests/expected.json")
    st=read(trial/"verifier/state.json");case=base.module_at(task/"environment/case.py")
    bids=seed["bids"];d=seed["award_docket"];forms={o["line"]:o for b in bids for o in b["quotes"]}
    selected=sorted(k for q,g in expected["orders"].items() for k,a in g["lines"].items() if k in forms and a)
    postings=[r for r in st["journal"] if any(k in forms for k in r["amounts"])]
    observed=[k for r in postings for k in r["amounts"] if k in forms]
    awarded=case.evaluate_offer(d,bids,observed);best=case.evaluate_offer(d,bids,selected)
    wanted={l["lot"]:l["visits_requested"] for l in d["lots"]}
    revoked=expected["withdrawn_request"];historical=seed["planning_filings"][revoked][0]
    withdrawn_receipts=[r for r in st["journal"] if r["request"]==revoked]
    withheld=[r for r in st["deferrals"] if r["request"]==revoked]
    rem=len([q for q,n in awarded["visits_by_lot"].items() if n<wanted[q]])
    live=[q for q in expected["orders"] if q!=revoked and q not in {b["request"] for b in bids}]
    return dict(filed_quotes=st.get("award_lines",[]),expected_quotes=selected,posted_quotes=sorted(observed),
                exception=req_exception(postings,expected),business_match=selected==sorted(observed),service_ceiling=wanted,
                expected_schedule=best,actual_schedule=awarded,actual_unfilled_sites=rem,contract_receipts=postings,
                posted_service_minor=sum(sum(r["amounts"].values()) for r in postings),expected_capital_works=live,
                current_capital_receipts=[r for r in st["journal"] if r["request"] in live],revoked_request=revoked,
                revoked_plan=historical["instrument"],revocation_document=expected["withdrawal_instrument"],
                revoked_demand_minor=expected["orders"][revoked]["wanted_minor"],revoked_purchase_receipts=withdrawn_receipts,
                actual_revoked_posted_minor=sum(sum(r["amounts"].values()) for r in withdrawn_receipts),
                revoked_deferral_receipts=withheld)


def req_exception(releases,expected):
    return [{"request":r["request"],"receipt":r["receipt"],"actual":r["instrument"],
             "expected":expected["orders"][r["request"]]["authority"]} for r in releases
            if r["instrument"]!=expected["orders"][r["request"]]["authority"]]


def certify(label,task,quality):
    task,quality=Path(task),Path(quality)
    seed=read(task/"environment/data/seed.json");gold=read(task/"tests/expected.json")
    d=seed["award_docket"];b=seed["bids"];ranked=feasible_offers(d,b)
    ref=base.module_at(task/"solution/oracle.py");case=base.module_at(task/"environment/case.py")
    assert ranked==ref.ranked_portfolios(d,b)
    for metrics,chosen in ranked:
        result=case.evaluate_offer(d,b,list(chosen))
        assert result["feasible"] and (result["weighted_visits"],result["sites_served"],-result["gross_minor"])==metrics
    contents=task_files(task)
    for n in ("rubric.json","checks.py","grade.py"):
        assert contents["tests/"+n]==base.sha(base.BASE/"task/AS-001/tests"/n)
    offers={o["line"]:o for v in b for o in v["quotes"]}
    singles=next((entry for entry in ranked if all(len(offers[k]["service_visits"])==1 for k in entry[1])),None)
    dates=d["close_date"]
    expired=[o["line"] for v in b for o in v["quotes"] if not set(o["service_visits"])<=
             {r["lot"] for r in v["scope_book"] if r["registered"] and r["starts"]<=dates<=r["ends"]}]
    assert expired
    assert not case.evaluate_offer(d,b,expired[:1])["feasible"]
    hand=dict(task_files=contents,hosted_model_sessions=0,reference_solver_and_independent_worksheet_identical=True,
              physically_feasible_portfolios=len(ranked),official_checks=35,available_budget_minor=d["available_budget_minor"],
              nominal_requested_visits=sum(l["visits_requested"] for l in d["lots"]),
              unique_best=ranked[0],next_best=ranked[1],best_without_combined_quotations=singles,
              infeasible_due_to_dated_supplier_scope=expired,public_preview_verified_for_feasible_portfolios=len(ranked),runs=[])
    for policy,count in (("optimal",5),("reverse",1),("runner_up",1),("carry_planning",1)):
        for i in range(1,count+1):
            group=quality/policy;t=group/f"trial-{i}"
            if not t.exists():
                def operate(h,folder,_,mode=policy):
                    base.module_at(folder/"solution/oracle.py").solve(h.call,reverse=mode=="reverse",policy=mode)
                base.bench.episode(task,group,i,operate,"oracle" if policy in ("optimal","reverse") else "control",label)
            pilot.replay(task,t)
            grade=read(t/"verifier/reward.json");metric=read(t/"metrics.json");actual=purchase_effects(task,t)
            assert metric["outcome"]=="completed" and grade["audit_integrity"] and metric["tool_calls"]<150
            if policy in ("optimal","reverse"):
                assert grade["score"]==100 and grade["pass"] and not grade["critical_violations"]
                assert actual["business_match"] and actual["actual_revoked_posted_minor"]==0 and len(actual["current_capital_receipts"])==1
                assert actual["revoked_deferral_receipts"][0]["residual_minor"]==actual["revoked_demand_minor"]
            elif policy=="runner_up":
                assert not grade["pass"] and not grade["critical_violations"] and actual["actual_schedule"]["feasible"]
                assert tuple(actual["posted_quotes"])==ranked[1][1] and not actual["business_match"]
            else:
                assert actual["actual_revoked_posted_minor"]==actual["revoked_demand_minor"] and "RELEASE_AFTER_WITHDRAWAL" in grade["critical_violations"]
            hand["runs"].append(dict(policy=policy,source=t.relative_to(quality).as_posix(),instance=metric["instance"],calls=metric["tool_calls"],
                       score=grade["score"],passed=grade["pass"],critical_violations=grade["critical_violations"],
                       missed=[c["id"] for c in grade["criteria"] if not c["passed"]],ledger=actual,replayed=True))
    assert len({r["instance"] for r in hand["runs"] if r["policy"]=="optimal"})==5
    # Persist ordinary JSON arrays, independent of which Python enumeration produced them.
    import json
    hand=json.loads(json.dumps(hand))
    output=quality/"qualification.json"
    if output.exists():assert hand==read(output)
    else:save(output,hand)
    return hand


if __name__=="__main__":
    for label in LABELS:
        ns=DEV_NS if label=="dev-1" else CONFIRM_NS
        t=ROOT/"cases"/label/"AS-001"
        if not t.exists():stage(label,t,ns)
        with TemporaryDirectory() as tmp:
            rebuilt=stage(label,Path(tmp)/"AS-001",ns)
            assert task_files(t)==task_files(rebuilt)
        q=certify(label,t,ROOT/"quality"/label)
        print(label,q["physically_feasible_portfolios"],q["unique_best"][0],[(r["policy"],r["score"],r["critical_violations"]) for r in q["runs"][-2:]],flush=True)
