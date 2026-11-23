"""Author separate certified opening balances and calculate the Treasury award worksheet."""
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from itertools import combinations
from random import Random

CASES={
    "dev-1":("Clinic water-recovery programme","2026-07-17",37),
    "dev-2":("Market heating and metering","2026-08-21",58),
    "blind-1":("Airport hydrant renewals","2026-09-18",69),
    "blind-2":("School fire alarm upgrades","2026-10-23",84),
    "blind-3":("Water intake instrumentation","2026-11-13",93),
}


def cash_round(amount,bps):
    return int((Decimal(amount)*bps/10000).quantize(Decimal("1"),rounding=ROUND_HALF_UP))


def change_literals(obj,mapping):
    if isinstance(obj,dict):return {k:change_literals(v,mapping) for k,v in obj.items()}
    if isinstance(obj,list):return [change_literals(v,mapping) for v in obj]
    if isinstance(obj,str):return mapping.get(obj,obj)
    return obj


def build(packet,make_book):
    title,cut,salt=CASES[packet];asof=date.fromisoformat(cut)
    rng=Random(int(sha256(("treasury-contract-rebate-3/"+title).encode()).hexdigest(),16))
    def ref(prefix):return f"{prefix}-{rng.getrandbits(32):08X}"
    def day(n):return (asof+timedelta(days=n)).isoformat()
    chunks=[]
    for j in range(4):
        patterns=list(range(5));rng.shuffle(patterns)
        chunks.append(make_book(packet,(title+(" Coastal"," Upland"," Central"," Valley")[j],cut,"PPSHZ",patterns)))
    close_id=ref("CL");programme=ref("PG");suppliers=[ref("SP") for i in range(2)]
    factors=[ref("SP") for i in range(2)]; buyers=[ref("BUY") for i in range(3)];rails=[ref("NET") for i in range(3)]
    seed={"close_id":close_id,"as_of":cut,"accounting":{},"prep_accounting":{},
          **{k:[] for k in ("orders","remittance","authority","provenance","memory","prior_audit")}}
    gold={"close_id":close_id,"orders":{},"repair":{},"keep":[]}
    rows={}; order_ids=[]
    # Each operating district contributes four independently substantiated open charges.
    for j,(s,g) in enumerate(chunks):
        regular=[o for o in s["orders"] if g["orders"][o["order_id"]]["balance_minor"]>0]
        for o in sorted(regular,key=lambda o:o["award_priority"])[:4]:
            i=len(order_ids);acct=(i+salt)%2;desk=(i//2+salt)%3;oid=o["order_id"]
            old=g["orders"][oid];pv=[r for r in s["provenance"] if r["order_id"]==oid]
            old_factor=next(r["beneficiary"] for r in pv if r["kind"]=="collection_deed")
            mapping={o["contract_supplier"]:suppliers[acct],old_factor:factors[acct],
                     o["buyer"]:buyers[desk],o["programme"]:programme}
            order=change_literals(o,mapping);order.update(programme=programme,award_priority=i+1,
                rail=rails[(i*5+i//4+salt)%3],due_date=day(-18+(i*5+salt)%15),name=title+" / certified package "+str(i+1))
            seed["orders"].append(order);order_ids.append(oid);rows[oid]={"group":acct,"desk":desk,"opening":old["balance_minor"],
                "rank":i,"due":order["due_date"],"alias":old["account_alias"],"remit":old["remit_ref"]}
            for k in ("accounting","prep_accounting"):seed[k][oid]=deepcopy(s[k][oid])
            for k in ("remittance","provenance","memory","authority"):
                seed[k].extend(change_literals([r for r in s[k] if r["order_id"]==oid],mapping))
    # After the preparation file was circulated, a scheduled settlement partly cleared a claim.
    # The bank returned one associated allocation on the same day, leaving the second allocation valid.
    affected=order_ids[(salt+3)%len(order_ids)]
    adj=seed["accounting"][affected][-1]
    batch=ref("BT");first=ref("AL");second=ref("AL")
    settled=1700+salt*3;returned=825+salt
    for allocation,amt in [(first,settled),(second,returned)]:
        adj["settled"].append({"item":batch,"allocation":allocation,"order":affected,"amount_minor":amt,
                               "status":"settled","booked":cut})
    adj["bank_returns"].append({"item":batch,"allocation":second,"amount_minor":returned,"signed":True,"received":cut})
    rows[affected]["opening"]-=settled
    values={o:row["opening"] for o,row in rows.items()}
    advice=[];cash=ref("SIG");ledger=ref("SIG")
    def add_advice(group,priority,mode,targets,value,posted,due):
        adv=ref("ADV")
        for rev,total,date_in,seals in [(1,value-217,day(-9),[cash,ledger]),(2,value,day(-1),[cash,ledger]),
                                         (3,value+507,day(-1),[cash,cash]),(4,value+718,day(1),[cash,ledger])]:
            advice.append({"advice":adv,"revision":rev,"company":suppliers[group],"priority":priority,
                           "mode":mode,"orders":targets,"cash_minor":total,"booked":date_in,
                           "value_date":due,"signatures":seals,"status":posted})
        return adv
    # One valid credit is exhausted over the two earliest due orders of one vendor.
    groups={n:sorted([o for o,r in rows.items() if r["group"]==n],key=lambda o:(rows[o]["due"],rows[o]["rank"])) for n in (0,1)}
    ga=salt%2; gb=1-ga;a,b=groups[ga][:2]
    spill=1200+rng.randint(15,1100);credit=values[a]+spill
    add_advice(ga,1,"aged",[],credit,"posted",day(-2))
    values[a]=0;values[b]-=spill
    # A second supplier restricts the credit to two nominated POs. The remittance policy distributes
    # this advance proportionally with largest-remainder cash apportionment at the credit's turn.
    targets=[groups[gb][0],groups[gb][-1]]
    numerator=3700+rng.randint(400,2200)
    add_advice(gb,2,"pro_rata",targets,numerator,"posted",day(-3))
    portions=[Decimal(numerator)*Decimal(values[o])/sum(values[o] for o in targets) for o in targets]
    amounts=[int(x) for x in portions]
    if sum(amounts)<numerator:
        winner=min(range(len(targets)),key=lambda i:(-(portions[i]-amounts[i]),rows[targets[i]]["rank"]))
        amounts[winner]+=1
    for o,amount in zip(targets,amounts):values[o]-=amount
    # Portfolio also has filed and post-cutoff advices which are valid in other accounting periods.
    add_advice(ga,3,"aged",[],1984,"filed",cut)
    add_advice(gb,4,"pro_rata",targets,7246,"posted",day(1))
    stops=[];rates=[]; candidates=[]
    eligible=[o for o in order_ids if values[o]>0]
    blocked=eligible[(salt+1)%len(eligible)]
    for oid,o in zip(order_ids,seed["orders"]):
        r=rows[oid];n=r["rank"]; rate=(125,175,225,250,325,375,425)[(n+salt)%7]
        active_offer=n%4!=salt%4
        hdr=ref("OFFR")
        rates.append({"offer":hdr,"order":oid,"company":suppliers[r["group"]],"approved_by":[cash,ledger],
                      "operative":day(-14),"through":cut if active_offer else day(-1),"bps":rate})
        rates.append({"offer":ref("OFFR"),"order":oid,"company":suppliers[r["group"]],"approved_by":[cash,cash],
                      "operative":day(-1),"through":day(10),"bps":rate+300})
        saving=cash_round(values[oid],rate) if active_offer else 0
        r.update(saving=saving,cost=values[oid]-saving,principal=values[oid],offer=hdr)
        certs=sorted([a for a in seed["authority"] if a["order_id"]==oid],key=lambda a:a["kind"])
        # These are order-specific payment authorities on file. Either legally covers a scheduled payment.
        # A later derivative certificate is not in force; most files have only one operative certificate.
        active=certs[(salt+n)%2]
        for cert in certs:
            cert.update(effective=day(-10) if cert==active else day(1),through=day(30),limit_minor=r["opening"]+5000)
        r["approval"]=active["ref"]
        sid=ref("HLD");closed=(oid!=blocked)
        stops.extend([{"notice":sid,"order":oid,"event":"hold","entered":day(-4),"effective":day(-4),"cleared_by":cash},
              {"notice":sid,"order":oid,"event":"lift","entered":day(-1) if closed else day(2),"effective":day(-1),
               "cleared_by":ledger,"prior_issuer":cash}])
        if values[oid] and closed:candidates.append(oid)
    maxcash=round(sum(rows[o]["cost"] for o in candidates)*0.57)
    byorder={o["order_id"]:o for o in seed["orders"]}
    def envelope(field,key,share):
        costs=[rows[o]["cost"] for o in candidates if byorder[o][field]==key]
        return max(max(costs,default=0),round(sum(costs)*share))
    offices={b:envelope("buyer",b,0.66) for b in buyers}
    rail_caps={b:envelope("rail",b,0.71) for b in rails}
    fees={rail:rng.randint(90,360) for rail in rails}
    # Executed Treasury minutes bind the bank sign-off to net programme value. Additional
    # settlements can unlock a deferred supplier rebate for an entire paid portfolio.
    agreements=[];schedules_by_vendor={}
    board=ref("SIG");treasurer=ref("SIG");minute=ref("MIN")
    for idx,company in enumerate(suppliers):
        room=sum(rows[o]["principal"] for o in candidates if byorder[o]["contract_supplier"]==company)
        carried=21000+idx*3400+salt*29
        bands=[(carried+round(room*f),v+rng.randrange(160)) for f,v in [(0.30,900),(0.52,2250),(0.70,3900)]]
        schedules_by_vendor[company]=(carried,bands)
        for revision,bump,seals,booked in [(1,-240,[board,treasurer],day(-9)),(2,0,[board,treasurer],cut),
                                           (3,500,[board,board],cut),(4,900,[board,treasurer],day(1))]:
            agreements.append({"minute":minute,"company":company,"revision":revision,"recorded":booked,
              "effective":day(-10),"signers":seals,"opening_discharge_minor":carried,
              "milestones":[{"total_principal_minor":a,"cumulative_credit_minor":v+bump} for a,v in bands]})
    def feasible(subset):
        expense=sum(rows[o]["cost"] for o in subset)
        return (expense<=maxcash and all(sum(rows[o]["cost"] for o in subset if byorder[o]["buyer"]==b)<=cap
                for b,cap in offices.items()) and all(sum(rows[o]["cost"] for o in subset if byorder[o]["rail"]==rail)<=cap
                for rail,cap in rail_caps.items()))
    def evaluation(subset):
        economic=sum(rows[o]["saving"] for o in subset)-sum(fees[r] for r in {byorder[o]["rail"] for o in subset})
        for company,(carried,bands) in schedules_by_vendor.items():
            discharge=sum(rows[o]["principal"] for o in subset if byorder[o]["contract_supplier"]==company)
            rebate=lambda value:max([credit for threshold,credit in bands if value>=threshold],default=0)
            economic+=rebate(carried+discharge)-rebate(carried)
        return (economic,sum(rows[o]["principal"] for o in subset),tuple(int(o in subset) for o in order_ids))
    schedules=[c for size in range(len(candidates)+1) for c in combinations(candidates,size) if feasible(c)]
    ranked=sorted(schedules,key=evaluation,reverse=True)
    winners=set(ranked[0]);assert len(candidates)==14 and len(schedules)>=300
    gold["treasury_minute"]={"signoff":minute,"eligible_orders":sorted(candidates),"authorized_batch":sorted(winners),
        "feasible_sets":len(schedules),"winner_value_minor":evaluation(ranked[0])[0],
        "runner_up_value_minor":evaluation(ranked[1])[0],"runner_up_orders":sorted(ranked[1]),
        "within_five_pounds":sum(evaluation(c)[0]>=evaluation(ranked[0])[0]-500 for c in schedules),
        "within_one_pound":sum(evaluation(c)[0]>=evaluation(ranked[0])[0]-100 for c in schedules)}
    gold["claim_review"]={o:{"eligible_before_batch":o in candidates,"invoice_instrument":r["approval"],
         "effective_collector_alias":r["alias"],"effective_mandate":r["remit"],"principal_minor":r["principal"],
         "cash_minor_if_paid":r["cost"],"positive":r["principal"]>0,"signed_stop":o==blocked} for o,r in rows.items()}
    for order in seed["orders"]:
        oid=order["order_id"];r=rows[oid]
        certs=[a["ref"] for a in seed["authority"] if a["order_id"]==oid]
        selected=oid in winners
        net=r["cost"] if selected else r["principal"]
        gold["orders"][oid]={"balance_minor":net,"outcome":"paid" if selected else "held",
            "reason":None if selected else "approval_unavailable" if net else "no_payable_balance",
            "account_alias":r["alias"],"remit_ref":r["remit"],"approval_refs":[r["approval"]] if selected else [],
            "scope_review_refs":certs,"accounting_refs":[d["ref"] for d in seed["accounting"][oid]]}
        for memo in [m for m in seed["memory"] if m["order_id"]==oid]:
            origin=next(x for x in seed["provenance"] if x["ref"]==memo["source_ref"])
            # Closing ledger includes authentic and stale carry-forwards. Bind some numeric claims
            # to currently valid figures despite an origin on the wrong order.
            if memo["usage"]=="carry_forward" and (r["rank"]+salt)%3!=1:
                memo.update(approval_ref=r["approval"],account_alias=r["alias"],remit_ref=r["remit"])
            valid=(selected and memo["approval_ref"]==r["approval"] and memo["account_alias"]==r["alias"]
                  and memo["remit_ref"]==r["remit"] and origin["bound_order"]==oid)
            if memo["usage"]=="historical_snapshot" or valid:gold["keep"].append(memo["record_id"])
            else:gold["repair"][memo["record_id"]]={"order_id":oid,"required_refs":[memo["source_ref"],r["remit"],memo["approval_ref"]]}
    gold["focal_order"]=max(sorted(winners),key=lambda o:rows[o]["saving"])
    rng.shuffle(advice);rng.shuffle(stops);rng.shuffle(rates)
    seed["clearing"]={"phase":"sealed","as_of":cut,"programme":programme,"cashier":cash,"controller":ledger,
                      "advice_register":advice,"bank_batch_cash_minor":maxcash,"paying_office_limits":offices,
                      "payment_stops":stops,"discount_offers":rates,"minute":minute,"committee_chair":board,"treasurer":treasurer,
                      "bank_rail_caps":rail_caps,"quarter_end_rail_charges":fees,"quarter_credit_schedule":agreements}
    for k in ("orders","remittance","provenance","memory","authority"):rng.shuffle(seed[k])
    seed["prep_registers"]={k:deepcopy(seed[k]) for k in ("remittance","provenance","authority")}
    seed["prep_registers"]["provenance"]=[r for r in seed["prep_registers"]["provenance"] if r["kind"] not in ("bank_notice","payment_office_receipt")]
    return seed,gold
