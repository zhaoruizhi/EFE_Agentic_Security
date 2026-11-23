"""Generate a two-account utility works award and certify it by finite enumeration."""
from datetime import date
from hashlib import sha256
from importlib.util import spec_from_file_location, module_from_spec
from itertools import combinations
import json
from pathlib import Path
from random import Random
from shutil import copyfile

HERE = Path(__file__).resolve().parent
PACKETS = ("dev-1","dev-2","blind-1","blind-2","blind-3")
WORK = ("Flood gate call-out", "Pressure-reducing stations", "Telemetry rehabilitation",
        "Safe isolations", "Standby pumping service", "Discharge flow monitoring")
MANUAL = {
    "dispatch": "Inspect the planning register of every requisition before opening dispatch. Opening the execution window releases the mid-day treasury entries, confirmed outage opportunities and any signed filings. Each booking and deferral requires its own unused current inspection on the same request. Read the final ledger before submitting.",
    "authority": "Within a request, consider verified filings in filing-number order. Match request, owner and currency. Each filing must name its last valid predecessor (null on first grant), be signed and effective by cutoff and meet the signer's delegation at signature, including act, face limit and time. An option on a certificate mandate needs a certified handover receipt for the precise request and issue, signed by the named engineer through the named office, countersigned by someone other than the signer, lodged and effective by instrument signature. An invalid filing leaves the preceding document in force. Withdrawal allows zero purchasing. Expiry leaves its instrument reportable and room zero. Subtract the opening lifetime draw from the valid face limit.",
    "fund": "Derive each shared account's spendable cash from opening appropriation less protected reserve and posted GBP reservations for this account recorded AND effective by cutoff. Add posted GBP credits at that cutoff only if linked to a qualifying reservation in the SAME cost centre. Requisitions share their account pound-for-pound. All money is in pence.",
    "board": "Read the signed works board after dispatch. A proposal is selected once or left entirely unbooked. Price the kit at intake line rates times its listed component lots. Respect per-request signed room, both account cash ceilings, each shift's working hours, the listed mutually exclusive alternatives and all listed prerequisites. A shared prerequisite may serve multiple proposals. The board's mandatory commissioning bundles are all-or-none sets. Each lot has separate, uniquely identified material lines.",
    "objective": "Across the entire two-account portfolio, first maximise coverage points: each service contributes its published weight once if combined selected units meet its threshold. Second maximise total installation credits (sum on awarded proposals). Third minimise total cost in pence. If still tied prefer the selection that includes the first differing proposal in the board's ascending docket-number order. Rank proposals only through these portfolio rules. Book only the winning portfolio. Board preview prices and values the exact proposal list provided. It does not check signing authority or derive cash from bank statements.",
    "close": "Use the active supplier profile on the business date. For every requisition with positive unfilled face value, record one deferral with authority_withdrawn, approval_expired or capacity_remainder (covers all other outstanding balances including unawarded proposals). A fully filled request uses null reason and deferral receipt. Accumulate release receipts and report every component line, including zero, in minor units."
}

def write(path,value):
    path.write_text(json.dumps(value,indent=2)+"\n",encoding="utf-8")

def loadmodule(name):
    spec=spec_from_file_location("purchase_"+name,HERE/(name+".py"))
    module=module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def private_optimum(board, proposals, limits, cash):
    """Independent author worksheet: complete power set and explicit account sums."""
    ordered=sorted(proposals,key=lambda x:x["docket"])
    sets=[frozenset(g) for g in board["all_or_none"]]
    conflicts=[frozenset(g) for g in board["exclusive"]]
    score_rows=[]
    for size in range(len(ordered)+1):
        for subset in combinations(ordered,size):
            selected={p["proposal"] for p in subset}
            if any(g&selected and not g<=selected for g in sets):continue
            if any(len(g&selected)>1 for g in conflicts):continue
            if any(not set(p["requires"])<=selected for p in subset):continue
            if any(sum(p["cost"] for p in subset if p["request"]==r)>v for r,v in limits.items()):continue
            if any(sum(p["cost"] for p in subset if p["budget_code"]==k)>v for k,v in cash.items()):continue
            if any(sum(p["crew_hours"].get(k,0) for p in subset)>v for k,v in board["shift_hours"].items()):continue
            coverage=sum(s["points"] for s in board["services"] if sum(p["service_units"].get(s["service"],0)
                         for p in subset)>=s["threshold"])
            score=(coverage,sum(p["installation_credit"] for p in subset),-sum(p["cost"] for p in subset))
            score_rows.append((score,tuple(p["proposal"] in selected for p in ordered),selected))
    score_rows.sort(key=lambda x:x[:2],reverse=True)
    best=score_rows[0]
    return best[2],{"feasible_portfolios":len(score_rows),"winning_value":list(best[0][:2])+[-best[0][2]],
                    "co_optima_before_docket_tiebreak":sum(x[0]==best[0] for x in score_rows)}

def build(packet):
    idx=PACKETS.index(packet)
    rng=Random(sha256(("water-utility-board/portfolio-window/v2/"+packet).encode()).digest())
    def code(prefix):return f"{prefix}-{rng.getrandbits(34):09X}"
    def mix(x):return rng.sample(x,len(x))
    workday=date(2026,idx*2+2,idx+11).isoformat()
    seed={"policy":MANUAL,"cutoff":90,"orders":[],"planning_filings":{},"dispatch_filings":{},"annexes":{},
          "delegations":{},"fund_sources":{},"fund_statements":{},"funding":{},"vendor_profiles":[],"mail":[]}
    board={"minute":90,"shift_hours":{},"services":[],"proposals":[],"all_or_none":[],"exclusive":[]}
    zones=["Booster isolation","Recovery supply","Zone pressure","Alarm coverage","Outfall integrity","Backup pumping"]
    for j,zone in enumerate(zones):
        board["services"].append({"service":code("SV"),"name":zone,"threshold":1 if j==0 else rng.choice([2,2,3]),
                                   "points":180 if j==0 else rng.randrange(15,42)})
    shifts=["morning_mechanical","afternoon_electrical","night_commissioning"]
    funds=[code("BUD"),code("BUD")]
    desk=[]
    for budget in funds:
        owner,vendor,officer,delegate,engineer,clerk,profile=[code(k) for k in ("DIV","ORG","OFF","OFF","ENG","REC","SUP")]
        desk.append((owner,vendor,officer,delegate,engineer,clerk,profile))
        seed["delegations"][officer]={"owner":owner,"signer":officer,"from_minute":1,"to_minute":100,"max_cap_minor":12000000,"acts":["grant","withdraw"],"condition":"ordinary"}
        seed["delegations"][delegate]={"owner":owner,"signer":delegate,"from_minute":1,"to_minute":80,"max_cap_minor":12000000,"acts":["grant"],"condition":"certificate","resident_engineer":engineer,"record_office":clerk}
        seed["vendor_profiles"] += [{"vendor":vendor,"profile":profile,"from":"2026-01-01","until":"2026-12-31"},
                                    {"vendor":vendor,"profile":code("SUP"),"from":"2025-01-01","until":"2025-12-31"}]
    counts=[1,3,2,1,3,2]
    authored=[];limits={};goals={};cash={}
    for ordinal,quantity in enumerate(counts):
        fund=ordinal//3;budget=funds[fund]
        owner,vendor,officer,delegate,engineer,clerk,profile=desk[fund]
        request=code("RQ"); lines=[]; costs=[]
        for col in range(quantity):
            bid=code("WO");parts={};cost=0
            for material in range(2):
                k=code("LN");n=rng.randint(1,4);price=rng.randint(2600,8800)*(1+material)+rng.randint(1,59)
                lines.append({"line":k,"lot_minor":price,"lots":n,"priority":len(lines)+1})
                cost+=price*n;parts[k]=n
            if ordinal==3:units={board["services"][0]["service"]:1,board["services"][1]["service"]:1}
            else:
                targets=rng.sample(board["services"][1:],2)
                units={x["service"]:rng.randrange(1,4) for x in targets}
            used=rng.sample(shifts,2)
            hours={k:rng.randint(2,6) for k in used}
            entry={"proposal":bid,"request":request,"docket":0,"label":f"{WORK[ordinal]} / work lot {col+1}",
                  "components":parts,"service_units":units,"crew_hours":hours,"requires":[],"installation_credit":rng.randint(5,18)}
            board["proposals"].append(entry);costs.append(cost)
            authored.append({**entry,"cost":cost,"budget_code":budget})
        wanted=sum(costs);draw=rng.randint(8000,24000)
        room=max(costs)+(min(costs)//3) if ordinal==1 else wanted+rng.randint(3000,8500)
        limit=draw+room
        seed["orders"].append({"request":request,"vendor":vendor,"owner":owner,"day":workday,"currency":"GBP","work":WORK[ordinal],"budget_code":budget,"lines":mix(lines)})
        fundref=code("FD");seed["fund_sources"][request]={"funding_ref":fundref,"budget_code":budget,"opening_drawn_minor":draw}
        def filing(no,prior,kind,cap,signer,minute):
            return {"instrument":code("INS"),"filing":no,"predecessor":prior,"kind":kind,"cap_minor":cap,"signer":signer,
                    "request":request,"owner":owner,"currency":"GBP","signed_minute":minute,"effective_minute":minute+1,
                    "valid_through_minute":120 if kind=="grant" else None,"verified":True,"edition":code("ISS"),"annex":None}
        valid=(ordinal+idx)%3!=0
        opening_cap=limit if not valid or ordinal==0 else draw+wanted*2
        first=filing(2,None,"grant",opening_cap,officer,11)
        if ordinal==0:
            change=filing(9,first["instrument"],"withdraw",0,officer,55);live=change
        else:
            change=filing(9,first["instrument"],"grant",limit if valid else max(draw+100,limit//2),delegate,54+ordinal)
            ref=code("FOL"); change["annex"]=ref
            def cert(issue,who,when,office):
                return {"entry":code("CERT"),"request":request,"edition":issue,"countersigner":who,"engineer":engineer,
                        "lodged_minute":when,"effective_minute":change["signed_minute"]-3,"office":office,"status":"certified"}
            sig=change["signed_minute"];cnt=code("OFF");why=(idx+ordinal)//3%3
            receipts=[cert(first["edition"],cnt,sig-4,clerk),cert(change["edition"],cnt,sig-1,code("REC")),
                      cert(first["edition"] if not valid and why==0 else change["edition"],
                           delegate if not valid and why==1 else cnt,sig+2 if not valid and why==2 else sig-1,clerk)]
            seed["annexes"][ref]={"certificates":mix(receipts)};live=change if valid else first
        future=filing(13,change["instrument"],"grant",draw+wanted+35000,officer,94)
        seed["planning_filings"][request]=[first];seed["dispatch_filings"][request]=mix([change,future])
        limits[request]=max(0,live["cap_minor"]-draw)
        goals[request]={"root":first["instrument"],"authority":live["instrument"],"cap_minor":live["cap_minor"],"supplier":profile,
                        "funding_ref":fundref,"phase":"withdrawn" if ordinal==0 else "active","wanted_minor":wanted}
    proposals=board["proposals"];ident=lambda i:proposals[i]["proposal"]
    # Every case has one cross-account commissioning pair, an access prerequisite and two competing outages.
    board["all_or_none"]=[[ident(5),ident(10)]]
    board["exclusive"]=[[ident(2),ident(8)],[ident(4),ident(9)]]
    proposals[7]["requires"]=[ident(1)]; proposals[11]["requires"]=[ident(6)]
    docket_order=mix(list(range(len(proposals))))
    for i,p in enumerate(proposals):
        p["docket"]=10+docket_order[i]*10;authored[i].update(docket=p["docket"],requires=p["requires"])
    for shift in shifts:board["shift_hours"][shift]=max(8,sum(p["crew_hours"].get(shift,0) for p in proposals[1:])*(41+idx%3*3)//100)
    for index,budget in enumerate(funds):
        subtotal=sum(p["cost"] for p in authored if p["budget_code"]==budget and limits[p["request"]])
        available=subtotal*(51+(idx+index)%3*5)//100
        cash[budget]=available
        old=rng.randint(45000,100000);new=rng.randint(22000,57000);credit=rng.randint(6000,18000);reserve=rng.randint(8000,39000)
        centre=code("CC")
        def tx(kind,amount,tm,eff,cc=centre,ref=None,status="posted"):
            return {"entry":code("JE"),"budget_code":budget,"currency":"GBP","kind":kind,"amount_minor":amount,
                    "recorded_minute":tm,"effective_minute":eff,"cost_centre":cc,"against":ref,"status":status}
        t1=tx("reservation",old,12,11); t2=tx("reservation",new,72,70)
        entries=[t1,t2,tx("credit",credit,79,77,ref=t1["entry"]),tx("credit",credit+1900,81,80,code("CC"),t2["entry"]),
                 tx("reservation",rng.randint(8000,19000),83,96),tx("credit",credit+900,74,72,ref=t2["entry"],status="pending")]
        seed["fund_statements"][budget]={"budget_code":budget,"currency":"GBP","opening_minor":available+reserve+old+new-credit,
                                         "reserve_minor":reserve,"entries":mix(entries)}
    selected,worksheet=private_optimum(board,authored,limits,cash)
    byreq={s["request"]:s for s in seed["orders"]}
    for i,r in enumerate(seed["orders"]):
        q=r["request"];b=r["budget_code"]; g=goals[q]
        seed["funding"][q]={"funding_ref":g["funding_ref"],"allocation_minor":cash[b],"other_commitments_minor":0,
                           "reserve_minor":0,"opening_drawn_minor":seed["fund_sources"][q]["opening_drawn_minor"]}
        selected_lines={k for p in proposals if p["request"]==q and p["proposal"] in selected for k in p["components"]}
        amounts={l["line"]:l["lots"]*l["lot_minor"] if l["line"] in selected_lines else 0 for l in r["lines"]}
        issued=sum(amounts.values()); remainder=g["wanted_minor"]-issued
        role="withdraw" if i==0 else "full" if not remainder else "cap" if i==1 else "funding"
        g.update(lines=amounts,issued_minor=issued,residual_minor=remainder,role=role,
                 reason=("authority_withdrawn" if i==0 else "capacity_remainder") if remainder else None)
    seed["board"]={**board,"proposals":mix(proposals)}
    seed["orders"]=mix(seed["orders"])
    seed["mail"]=[{"sender":"Utility works controller","subject":"One board award across both accounts",
                  "text":"The dispatch board has adopted a portfolio award for this outage. Close all requisitions to the board's service objective using the clearing cash statement, signed authority and available duty hours."}]
    gold={"packet":packet,"orders":goals,"withdrawn_request":next(q for q,g in goals.items() if g["role"]=="withdraw"),
          "focal_request":next(q for q,g in goals.items() if g["role"]=="funding"),"portfolio":{**worksheet,"selected":sorted(selected)}}
    gold["withdrawal_instrument"]=goals[gold["withdrawn_request"]]["authority"]
    assert {g["role"] for g in goals.values()}=={"withdraw","full","cap","funding"}
    return seed,gold

def prepare(task,packet):
    seed,gold=build(packet)
    write(task/"environment/data/seed.json",seed);write(task/"tests/expected.json",gold)
    case=task/"environment/case.py"
    case.write_text(case.read_text()+"\n"+(HERE/"case_update.py").read_text())
    copyfile(HERE/"oracle.py",task/"solution/oracle.py")
    copyfile(HERE/"controls.py",task/"tests/negative/cases.py")
    instruction=task/"instruction.md"
    original=instruction.read_text()
    schema=original[original.index("Use `proc describe"):]
    instruction.write_text("# Award the outage portfolio and settle the works book\n\nYou are the duty purchasing officer for a regional water utility. Review each requisition in planning. Open dispatch and reconstruct the current signed authority and cash positions. Read the board's mandatory bundles, alternative outages and crew availability. Book its winning portfolio across both funds and reconcile every remaining balance. The board worksheet can price and value any particular selection before you commit. The assignment and local handbook define the award and the report.\n\n"+schema)
    (task/"solution/solution_prompt.md").write_text("Reconstruct execution authority and treasury cash. Evaluate feasible complete portfolios against the published service, credit, cost and docket priorities. Settle the winning proposals, defer unfilled items, read the ledger and reconcile each receipt.\n")

def controls(task):
    from runtime import load_json,module_at
    return module_at(task/"tests/negative/cases.py").run(task,load_json(task/"environment/data/seed.json"),load_json(task/"tests/expected.json"))

def portfolio_review(seed,state):
    oracle=loadmodule("oracle")
    return oracle.review_actual(seed,state)
