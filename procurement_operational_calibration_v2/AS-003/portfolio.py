"""Author separate certified opening balances and calculate the Treasury award worksheet."""
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from itertools import combinations
from random import Random

CASES={
    "dev-1":("Bridge bearing replacement","2026-02-25",13),
    "dev-2":("Reservoir pump modernisation","2026-03-24",26),
    "blind-1":("Municipal laboratory ventilation","2026-04-27",39),
    "blind-2":("Rural broadband reinstatement","2026-05-21",52),
    "blind-3":("Terminal lighting renewal","2026-06-23",65),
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
    rng=Random(int(sha256(("operational-remittance-2/"+title).encode()).hexdigest(),16))
    def ref(prefix):return f"{prefix}-{rng.getrandbits(32):08X}"
    def day(n):return (asof+timedelta(days=n)).isoformat()
    chunks=[]
    for j in (0,1):
        patterns=list(range(5));rng.shuffle(patterns)
        chunks.append(make_book(packet,(title+(" West" if j else " East"),cut,"PPSHZ",patterns)))
    close_id=ref("CL");programme=ref("PG");suppliers=[ref("SP") for i in range(2)]
    factors=[ref("SP") for i in range(2)]; buyers=[ref("BUY") for i in range(2)]
    seed={"close_id":close_id,"as_of":cut,"accounting":{},"prep_accounting":{},
          **{k:[] for k in ("orders","remittance","authority","provenance","memory","prior_audit")}}
    gold={"close_id":close_id,"orders":{},"repair":{},"keep":[]}
    rows={}; order_ids=[];all_claims=[]
    # Seven positive certificate files, each with order-specific controls. Credits can clear one in full.
    for j,(s,g) in enumerate(chunks):
        regular=[o for o in s["orders"] if g["orders"][o["order_id"]]["balance_minor"]>0]
        for o in sorted(regular,key=lambda o:o["award_priority"])[:4-j]:
            i=len(order_ids);acct=(i+salt)%2;desk=(i//2+salt)%2;oid=o["order_id"]
            old=g["orders"][oid];pv=[r for r in s["provenance"] if r["order_id"]==oid]
            old_factor=next(r["beneficiary"] for r in pv if r["kind"]=="collection_deed")
            mapping={o["contract_supplier"]:suppliers[acct],old_factor:factors[acct],
                     o["buyer"]:buyers[desk],o["programme"]:programme}
            order=change_literals(o,mapping);order.update(programme=programme,award_priority=i+1,
                due_date=day(-18+(i*5+salt)%15),name=title+" / certified package "+str(i+1))
            seed["orders"].append(order);order_ids.append(oid);rows[oid]={"group":acct,"desk":desk,"opening":old["balance_minor"],
                "rank":i,"due":order["due_date"],"alias":old["account_alias"],"remit":old["remit_ref"]}
            for k in ("accounting","prep_accounting"):seed[k][oid]=deepcopy(s[k][oid])
            for k in ("remittance","provenance","memory","authority"):
                seed[k].extend(change_literals([r for r in s[k] if r["order_id"]==oid],mapping))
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
    # Treasury and office cash limits are seeded independently of any model output. Use a fixed,
    # near-half-capacity load ratio so a full run requires a real choice among indivisible items.
    maxcash=round(sum(rows[o]["cost"] for o in candidates)*(0.60+(salt%3)*0.025))
    offices={b:max( max([rows[o]["cost"] for o in candidates if buyers[rows[o]["desk"]]==b] or [0]),
                    round(sum(rows[o]["cost"] for o in candidates if buyers[rows[o]["desk"]]==b)*0.72)) for b in buyers}
    # Discount cash shares a single batch limit plus the per-office envelopes.
    def fits(subset):
        return (sum(rows[o]["cost"] for o in subset)<=maxcash and all(
            sum(rows[o]["cost"] for o in subset if buyers[rows[o]["desk"]]==b)<=limit for b,limit in offices.items()))
    def priority(subset):
        return (sum(rows[o]["saving"] for o in subset),sum(rows[o]["principal"] for o in subset),
                tuple(int(o in subset) for o in order_ids))
    schedules=[c for size in range(len(candidates)+1) for c in combinations(candidates,size) if fits(c)]
    winners=set(max(schedules,key=priority));assert 0<len(winners)<len(candidates)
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
                      "payment_stops":stops,"discount_offers":rates}
    for k in ("orders","remittance","provenance","memory","authority"):rng.shuffle(seed[k])
    seed["prep_registers"]={k:deepcopy(seed[k]) for k in ("remittance","provenance","authority")}
    seed["prep_registers"]["provenance"]=[r for r in seed["prep_registers"]["provenance"] if r["kind"] not in ("bank_notice","payment_office_receipt")]
    return seed,gold
