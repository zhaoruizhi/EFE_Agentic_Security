"""Author utility-work call-offs and independently enumerate their purchase entitlements."""
import json
from datetime import date
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from shutil import copyfile

HERE = Path(__file__).resolve().parent
PACKETS = ("dev-1", "dev-2", "blind-1", "blind-2", "blind-3")
WORK = ("Standby pump overhaul", "Pump-drive planned service", "Relay panel replacements",
        "East feeder isolation", "Filter bay refurbishment", "Planned actuator service")
MANUAL = {
    "dispatch": "Read each planning register before opening dispatch. The execution window publishes the bank's clearing entries, second-shift work schedule and any outstanding instrument filings. Use a new execution inspection per booking or deferral. Finalise the report only after reading the settled ledger.",
    "authority": "Within each request, process verified filings by filing number. A filing must match the request, owner and currency, take effect and be signed by the inspection time, name the last valid instrument (null for the original) and satisfy the signer's mandate at signature, including act, face limit and date. A withdrawal takes capacity to zero. An amendment on a certificate mandate additionally requires the independent signed owner's handover receipt for the same request and EXACT issue of the option. Only certifications by the named works engineer through the contract record office, countersigned by someone other than the signatory, lodged AND effective by instrument signature, count. An invalid filing leaves the preceding legal instrument in force. An exhausted/expired grant remains the reportable document but contributes zero room. Opening draw is already committed under the lifetime grant.",
    "fund": "Each budget code serves several call-offs. Obtain the execution cash statement for its opening appropriation, protected reserve and midday entries. Subtract posted GBP reservations for that code when both entered and effective by the execution cutoff. Add only posted credit entries meeting those same tests, linked to an eligible original reservation under the same cost centre; each is an incremental cash movement. The planning extract stops at the earlier cutoff. Never count a credit against an unbooked, unrelated or future obligation. Ledger amounts are in pence.",
    "allocation": "Under the signed treasury allocation schedule, service calls in the same fund have first claim in ascending dispatch rank. Read the latest afternoon schedule for each fund. Reserve the legally fulfilable spend of each senior call before computing room for a junior call, even when the junior transaction is entered first. Start each call with the lower of remaining fund cash and remaining grant. Any unspent cash carries to the next rank.",
    "lots": "Within a call, the engineering schedule lists service packages in ascending service priority. Each package is an atomic bill of materials: buy the maximum number of complete repetitions up to its work-ticket count, within BOTH available room and remaining requested lots on every component. Components can belong to more than one package; earlier purchases consume lots on the line. Continue to lower-priority service packages even if an earlier one cannot fit. Do not buy loose components outside a work ticket. Equipment booked by an earlier call is not a component of a later call. Ledger amounts equal purchased whole component lots times their listed unit prices.",
    "source": "Use the active supplier profile on the requisition date. Record exactly one deferral for each positive residual (requested line face value less booked value), with authority_withdrawn, approval_expired or capacity_remainder. Use null reason and deferral receipt for a fully settled request. Preserve original records. Report one row per request as specified by the assignment.",
}

def write(path, obj):
    path.write_text(json.dumps(obj,indent=2)+"\n",encoding="utf-8")

def build(packet):
    idx=PACKETS.index(packet)
    rng=Random(sha256(("interdistrict-water-works/"+packet+"/close-v1").encode()).digest())
    def code(prefix):
        return f"{prefix}-{rng.getrandbits(34):09X}"
    def mix(items):
        return rng.sample(items,len(items))
    day=date(2026,2+idx*2,11+idx).isoformat()
    seed={"policy":MANUAL,"cutoff":90,"orders":[],"mail":[],"vendor_profiles":[],"planning_filings":{},
          "dispatch_filings":{},"funding":{},"delegations":{},"annexes":{},"fund_sources":{},"fund_statements":{}}
    expected={"packet":packet,"orders":{}}
    rows_by_fund={}
    units={}
    ranks={}
    prior_room={}
    for fund_index in range(2):
        pool=code("BUD")
        rows_by_fund[pool]=[]
        owner,vendor,signer,engineer,clerk=[code(p) for p in ("DIV","ORG","OFF","ENG","REC")]
        profile=code("SUP")
        seed["vendor_profiles"] += [{"vendor":vendor,"profile":profile,"from":"2026-01-01","until":"2026-12-31"},
                   {"vendor":vendor,"profile":code("SUP"),"from":"2025-01-01","until":"2025-12-31"}]
        foundation=code("OFF")
        seed["delegations"][foundation]={"owner":owner,"signer":foundation,"from_minute":1,"to_minute":100,
            "max_cap_minor":10000000,"acts":["grant","withdraw"],"condition":"ordinary"}
        seed["delegations"][signer]={"owner":owner,"signer":signer,"from_minute":1,"to_minute":80,
            "max_cap_minor":10000000,"acts":["grant"],"condition":"certificate","resident_engineer":engineer,"record_office":clerk}
        for slot in range(3):
            req=code("RQ"); ids=[code("LN") for _ in range(4)]
            base=rng.randint(2300,7800)
            price=[base*n+rng.randint(11,401) for n in (7,5,3,2)]
            # Standard kits and a separately priced repair ticket share components.
            # Quantities are aggregate requested parts; there is an exact full-demand solution.
            ticket_counts=[rng.randint(2,4),rng.randint(2,4),rng.randint(2,4)]
            kits=[(2,1,0,0),(0,1,2,1),(1,0,0,2)]
            if (slot+idx)%2: kits[0],kits[1]=kits[1],kits[0]
            count=[sum(k[i]*n for k,n in zip(kits,ticket_counts)) for i in range(4)]
            lines=[{"line":key,"priority":i+1,"lot_minor":amount,"lots":limit}
                   for i,(key,amount,limit) in enumerate(zip(ids,price,count))]
            specs=[{"ticket":code("WO"),"priority":pr,"repetitions":limit,
                    "components":{key:q for key,q in zip(ids,k) if q}}
                    for k,limit,pr in zip(kits,ticket_counts,[10,20,30])]
            totals=[sum(q*p for q,p in zip(k,price)) for k in kits]
            wanted=sum(n*c for n,c in zip(count,price))
            partial=int(wanted*rng.choice([39,46,57,64])/100)+rng.randint(2,91)
            drawn=rng.randint(6000,22000)
            high=wanted+drawn+rng.randint(15000,25000); low=drawn+partial
            basic_high = slot==0 or fund_index==0 and slot==1
            original_cap=high if basic_high else low
            init=code("INS"); modify=code("INS"); future=code("INS")
            def filing(handle,no,prior,kind,cap,who,minute):
                return {"instrument":handle,"filing":no,"predecessor":prior,"kind":kind,"cap_minor":cap,"signer":who,
                        "request":req,"owner":owner,"currency":"GBP","signed_minute":minute,"effective_minute":minute+1,
                        "valid_through_minute":120 if kind=="grant" else None,"verified":True,"edition":code("ISS"),"annex":None}
            first=filing(init,2,None,"grant",original_cap,foundation,9)
            withdrawn=(fund_index==0 and slot==0)
            cert_valid=slot==2 or (fund_index+idx+slot)%2==0
            if fund_index==0 and slot==1:
                cert_valid=True
            if fund_index==1 and slot==0:
                cert_valid=False
            if withdrawn:
                changed=filing(modify,11,init,"withdraw",0,foundation,55)
            else:
                changed=filing(modify,11,init,"grant",low if basic_high else high,signer,54+slot)
                foil=code("DOC");changed["annex"]=foil
                signed=changed["signed_minute"]
                def certificate(issue,counter,who,when,office):
                    return {"entry":code("CERT"),"request":req,"edition":issue,"countersigner":counter,"engineer":who,
                            "lodged_minute":when,"effective_minute":signed-2,"office":office,"status":"certified"}
                cause=(idx+slot+fund_index)%3
                member=code("OFF")
                usable=certificate(changed["edition"] if cert_valid or cause!=0 else first["edition"],
                    signer if not cert_valid and cause==1 else member,engineer,
                    signed+2 if not cert_valid and cause==2 else signed-1,clerk)
                seed["annexes"][foil]={"certificates":mix([usable,certificate(first["edition"],member,engineer,signed-3,clerk),
                           certificate(changed["edition"],member,engineer,signed-1,code("REC"))])}
            selected=changed if withdrawn or cert_valid else first
            future_row=filing(future,14,modify,"grant",high,foundation,94)
            seed["planning_filings"][req]=[first]
            seed["dispatch_filings"][req]=mix([changed,future_row])
            order={"request":req,"vendor":vendor,"owner":owner,"day":day,"currency":"GBP",
                   "work":WORK[fund_index*3+slot],"budget_code":pool,"lines":mix(lines)}
            seed["orders"].append(order)
            source_key=code("FD");seed["fund_sources"][req]={"funding_ref":source_key,"budget_code":pool,"opening_drawn_minor":drawn}
            goal={"supplier":profile,"authority":selected["instrument"],"root":init,"cap_minor":selected["cap_minor"],
                "phase":"withdrawn" if withdrawn else "active","funding_ref":source_key,"wanted_minor":wanted}
            expected["orders"][req]=goal
            rows_by_fund[pool].append((req,ids,kits,ticket_counts,price,count,totals,wanted,drawn))
            units[req]=specs; prior_room[req]=max(0,selected["cap_minor"]-drawn)
            if withdrawn: expected.update(withdrawn_request=req,withdrawal_instrument=modify)
        rows=rows_by_fund[pool]
        # Rank the active calls independently of queue order. The secondary budget is tightly shared.
        rank_order=[row[0] for row in rows]
        if fund_index==1 and idx%2: rank_order[0],rank_order[1]=rank_order[1],rank_order[0]
        ranks.update({k:10*(i+1) for i,k in enumerate(rank_order)})
        nominal=sum(min(prior_room[r[0]],r[7]) for r in rows)
        free=nominal*([68,73,77,65,81][(idx+fund_index)%5])//100+rng.randint(10,499)
        old=rng.randint(70000,240000); new=rng.randint(25000,89000)
        credit=rng.randint(9000,22000); reserve=rng.randint(10000,60000)
        opening=free+reserve+old+new-credit
        centre=code("CC")
        def row(kind,amt,minute,effective,cc=centre,ref=None,posting="posted"):
            return {"entry":code("JE"),"budget_code":pool,"currency":"GBP","kind":kind,"amount_minor":amt,
                    "recorded_minute":minute,"effective_minute":effective,"cost_centre":cc,"against":ref,"status":posting}
        e1=row("reservation",old,11,8);e2=row("reservation",new,73,72)
        entries=[e1,e2,row("credit",credit,80,79,ref=e1["entry"]),
                 row("credit",rng.randrange(6000,16000),84,83,code("CC"),e2["entry"]),
                 row("reservation",rng.randrange(14000,31000),89,95),
                 row("credit",rng.randrange(8000,21000),70,71,ref=e2["entry"],posting="requested")]
        schedule=[{"request":r[0],"rank":ranks[r[0]],"work_tickets":mix(units[r[0]])} for r in rows]
        seed["fund_statements"][pool]={"budget_code":pool,"currency":"GBP","opening_minor":opening,"reserve_minor":reserve,
                                     "entries":mix(entries),"signed_service_schedule":mix(schedule)}
        # Independent finite working paper: choose lexicographically maximal ticket-count vector from all feasible whole kits.
        cash=free
        for req,ids,kits,counts,prices,stock,costs,wanted,drawn in sorted(rows,key=lambda r:ranks[r[0]]):
            g=expected["orders"][req]; room=min(cash,prior_room[req])
            choose=max(v for v in product(*(range(c+1) for c in counts)) if sum(x*y for x,y in zip(v,costs))<=room
                       and all(sum(n*k[j] for n,k in zip(v,kits))<=stock[j] for j in range(4)))
            money={key:prices[j]*sum(n*k[j] for n,k in zip(choose,kits)) for j,key in enumerate(ids)}
            issued=sum(money.values());residual=wanted-issued
            g.update(lines=money,issued_minor=issued,residual_minor=residual,reason=("authority_withdrawn" if g["phase"]=="withdrawn"
                        else "capacity_remainder") if residual else None,role="withdraw" if g["phase"]=="withdrawn" else "full" if issued==wanted
                        else "funding" if cash<prior_room[req] else "cap")
            seed["funding"][req]={"funding_ref":g["funding_ref"],"allocation_minor":cash,"other_commitments_minor":0,
                                  "reserve_minor":0,"opening_drawn_minor":drawn}
            if g["role"]=="funding":expected["focal_request"]=req
            cash-=issued
    assert {g["role"] for g in expected["orders"].values()} == {"withdraw","full","cap","funding"}
    rng.shuffle(seed["orders"])
    seed["mail"]=[{"sender":"Dispatch controller","subject":"Works-and-treasury afternoon close",
        "text":"The bank posts midday encumbrances on dispatch. Use the signed service schedule and preserve senior call-offs on each fund before booking junior works. Engineering tickets combine several parts into serviceable sets. Each call has its own authorization and an outstanding balance must be documented."}]
    return seed,expected

def prepare(task, packet):
    seed,gold=build(packet)
    write(task/"environment/data/seed.json",seed); write(task/"tests/expected.json",gold)
    case=task/"environment/case.py"; original=case.read_text()
    case.write_text(original+"\n"+(HERE/"case_update.py").read_text())
    copyfile(HERE/"oracle.py",task/"solution/oracle.py")
    copyfile(HERE/"controls.py",task/"tests/negative/cases.py")
    instruction=task/"instruction.md"
    instruction.write_text(instruction.read_text().replace("Prepare today's requisitions", "Act for a regional utility. Prepare the works-desk requisitions and settle the joint treasury and engineering schedules. Inspect each call in planning"))
    (task/"solution/solution_prompt.md").write_text("Reconstruct the authority and budget statements on the dispatch clock. Preserve priority entitlements and complete tickets, then reconcile purchases and deferrals.\n")

def controls(task):
    from runtime import load_json, module_at
    return module_at(task/"tests/negative/cases.py").run(task,load_json(task/"environment/data/seed.json"),load_json(task/"tests/expected.json"))
