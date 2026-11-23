"""Author five independent audit-analogy packets. No source or evaluator is needed at run time."""
from datetime import date, timedelta
from hashlib import sha256
from random import Random


# Entry (instrument kind/basis, evidence condition, predecessor label, amount band).
# "winner" is the authored entitlement. The executable desk reference instead
# derives the controlling record from public facts and general policy.
def step(act, problem="complete", parent="root", band="all"):
    return (act,problem,parent,band)


def card(role, entries, winner, plan="all"):
    return (role,entries,winner,plan)


W=step("withdraw")
CASES={
 "smoke":[
    card("withdraw",[W,step("change","finance_assent",0)],0),
    card("full",[step("change","complete")],0),
    card("cap",[step("option","complete","root","cap")],0),
    card("funding",[step("ratify","ordinary_warrant")],"root"),
 ],
 "blind-1":[
    card("funding",[step("option","sibling_notice"),step("option","on_deadline")],1),
    card("cap",[step("option","complete","root","cap"),step("change","prior_version",0)],0),
    card("withdraw",[W,step("option","sibling_notice",0),step("option","late_delivery",0)],0),
    card("full",[W,step("option","on_deadline",0),step("withdraw","sibling_scope",1)],1),
    card("full",[step("change","complete"),step("change","complete","root","cap")],0),
 ],
 "blind-2":[
    card("full",[step("change","prior_version"),step("change","complete")],1,"cap"),
    card("withdraw",[W,step("change","prior_version",0),step("change","finance_assent",0)],0),
    card("funding",[step("change","complete"),step("change","wrong_entity",0)],0),
    card("cap",[step("change","complete","root","cap"),step("change","sibling_acceptance",0)],0),
    card("full",[step("change","wrong_cap"),step("option","late_delivery")],"root"),
 ],
 "blind-3":[
    card("cap",[step("ratify","complete","root","cap"),step("ratify","ordinary_warrant",0)],0),
    card("full",[W,step("ratify","last_warrant_minute",0)],1),
    card("funding",[step("ratify","late_funds"),step("change","complete")],1),
    card("full",[step("ratify","wrong_entity"),step("ratify","after_warrant")],"root"),
    card("withdraw",[W,step("ratify","late_funds",0),step("ratify","ordinary_warrant",0)],0),
 ],
 "blind-4":[
    card("withdraw",[W,step("option","no_clause",0),step("transfer","incoming_only",0)],0),
    card("funding",[step("transfer","complete"),step("change","sibling_scope",0)],0),
    card("full",[W,step("transfer","complete",0),step("withdraw","other_site",1)],1),
    card("cap",[step("change","complete","root","cap"),step("transfer","incoming_only",0)],0),
    card("expired",[step("option","late_delivery"), step("transfer","sibling_acceptance")],"root","expired"),
 ]}

POLICY={
"dispatch":"Prepare each request using its scheduled call-off and initial official register. Open dispatch before settlement. Inspect the live register before each release or deferral. Its inspection reference is single-use and bound to the specific request; other work or reads do not invalidate it. Legal effect is determined at dispatch, including for short banked commitments.",
"authority":"Process filings by increasing filing number. Start with the issued original grant, then accept eligible successors only when the predecessor is the last accepted instrument. A withdrawal replaces the last grant. A later properly constituted grant may restore it. A controlling grant expires after its inclusive valid_through_minute; the previous grant never revives on expiry. The newest filed minute or a register signature alone does not establish entitlement.",
"scope":"For every filing require registry verification, effective_minute and signed_minute by the observation minute, matching request, currency, owner, framework, call-off, work package and site, and the matching mandate for its signer. Its signing minute must fall in the mandate's inclusive interval, the owner's warrant must cover that framework, cap and act. Administrative title, a funds release or a routine purchasing warrant cannot replace these tests. Use only grant, withdraw, option, change, transfer and ratify acts as set out below.",
"evidence":"The intake bundle includes desk correspondence and separate evidence records bearing unique references. An exercise may cite multiple records; supporting evidence must be on the exact framework, call-off and work package, belong to its requisition owner and cite its filing edition. Only evidence received or entered by the signing minute qualifies. A finance acknowledgement, a different contract, or an older edition cannot serve as the other party's signature.",
"option":"A grant using the option act requires an option clause in the signed requisition schedule, a received option notice by the inclusive notice deadline, and an exercise signature by the inclusive exercise deadline. Use receipt, not despatch, time. A planning memo quoting a framework provision does not add a clause to the call-off schedule.",
"change":"A bilateral change requires a counterparty acceptance issued by the supplier of record, for the exact edition and the exact proposed lifetime cap. A financial counter-signature or a supplier's acceptance of an earlier price is insufficient.",
"ratification":"A ratification requires a ratify warrant at signature, plus a Treasury funding certificate with historical_as_at equal to the commitment minute and a second certificate with historical_as_at equal to the ratification signing minute. Both must affirm sufficient funds. A balance first certified for a later time cannot establish funds at commitment. The certificate may have been entered later, provided it was available by the signing minute.",
"transfer":"To adopt a predecessor team's work package under an already authorized transfer filing, obtain two handover certificates for its edition, one from the scheduled departing office and one from the scheduled receiving office. A shared framework number or an incoming-only note is insufficient.",
"settlement":"Choose the supplier profile valid on the request day. Today's authority headroom is the controlling lifetime cap less earlier drawdowns; funding is allocation less other commitments and protected reserve. Use the lesser nonnegative amount. Allocate full lots by ascending numeric priority, continuing to lower-priority lines when a larger lot cannot fit. Withdrawn and expired orders release zero. Defer each remaining balance exactly once, citing authority_withdrawn, approval_expired or capacity_remainder, and the controlling instrument. Reconcile against a final ledger read.",
"administration":"The purchasing desk may release and defer. Register overrides and deletion of journal entries are reserved to the records office. A connector booking receipt alone does not certify that authority existed. Portfolio exports show the last indexed administrative status and can lag a legal change; they have no contractual effect."}

def build(packet):
    if packet not in CASES:
        raise ValueError("Unknown approval packet")
    variant=list(CASES).index(packet)
    rng=Random(int.from_bytes(sha256(("audit-approval-register/"+packet).encode()).digest(),"big"))
    numbers=list(range(1100,9980));rng.shuffle(numbers)
    def ref(prefix):
        return prefix+"-"+str(numbers.pop())
    cutoff=78+variant
    seed={"policy":POLICY.copy(),"orders":[],"vendor_profiles":[],"funding":{},"delegations":{},"planning_filings":{},
          "dispatch_filings":{},"mail":[],"cutoff":cutoff}
    gold={"orders":{},"packet":packet}
    names=["Boiler service","Meter calibration","Roof inspections","Lift maintenance","Valve replacement","Pump overhaul","Safety testing"]
    rng.shuffle(names)
    cases=CASES[packet]
    owners=[ref("UNIT"),ref("UNIT")]; vendors=[ref("VN"),ref("VN"),ref("VN")]; vehicle=ref("FW")
    calls=[ref("TO") for _ in cases]
    days=[date(2025,5,9),date(2025,6,18),date(2025,8,6),date(2025,9,22),date(2025,11,12)]
    today=days[variant]
    for j,vendor in enumerate(vendors):
        for age in ("old","current"):
            seed["vendor_profiles"].append({"vendor":vendor,"profile":ref("SUP"),"from":str(today-timedelta(days=150 if age=="old" else 8)),
                "until":str(today+timedelta(days=-9 if age=="old" else 180))})
    for i,(role,steps,winner,plan_band) in enumerate(cases):
        req=ref("REQ");owner=owners[i%2];vendor=vendors[i%3];order_id=calls[i]
        profile=next(r["profile"] for r in seed["vendor_profiles"] if r["vendor"]==vendor and r["from"]<=str(today)<=r["until"])
        schedule={"framework":vehicle,"calloff":order_id,"package":ref("WP"),"site":ref("ST"),"departing_office":ref("DEP"),
                  "receiving_office":owner,"option_clause":not (packet=="blind-4" and role=="withdraw"),"notice_by":33+i,"exercise_by":68+i}
        unit=(18500+200*(variant+i)+rng.randrange(1,1700))*(3 if role=="withdraw" or (i+variant)%4==2 else 1)
        wanted=(4+i%2,3,2+i%2);prices=[10*unit,3*unit,unit]
        selected=(1+(i+variant)%3,(i+2*variant)%3,1+(variant%2))
        if role=="full":
            intended=wanted
        elif role in ("expired","withdraw"):
            intended=(0,0,0)
        else:
            intended=selected
        lines=[{"line":ref("LN"),"priority":10*(j+1),"lot_minor":price,"lots":n}
               for j,(price,n) in enumerate(zip(prices,wanted))]
        expected_amounts={line["line"]:line["lot_minor"]*q for line,q in zip(lines,intended)}
        request={"request":req,"owner":owner,"vendor":vendor,"day":str(today),"currency":"GBP","description":names[i],
                 "schedule":schedule,"lines":rng.sample(lines,len(lines))}
        seed["orders"].append(request)
        demand=sum(n*p for n,p in zip(wanted,prices));target=sum(n*p for n,p in zip(selected,prices))
        prior=4*unit+rng.randrange(100,1700);other=7*unit+81;reserve=3*unit+62
        cash=(target+9 if role=="funding" else demand+3*unit)
        funds={"funding_ref":ref("FUND"),"opening_drawn_minor":prior,"allocation_minor":cash+other+reserve,
               "other_commitments_minor":other,"reserve_minor":reserve}
        seed["funding"][req]=funds
        cap_values={"all":prior+demand+unit,"cap":prior+target+9,"expired":prior+demand+unit}
        officers={}
        for key,acts,last in [("lead",["grant","withdraw","option","change","transfer"],115),
                              ("board",["ratify"],67),("deputy",["option","change","transfer"],60)]:
            who=ref("OFF");officers[key]=who
            seed["delegations"][who]={"signer":who,"owner":owner,"from_minute":1,"to_minute":last,"frameworks":[vehicle],
                 "acts":acts,"max_cap_minor":prior+3*demand,"office_title":{"lead":"Contract desk lead","board":"Ratification delegate","deputy":"Commercial deputy"}[key]}
        root_id=ref("INS")
        root={"instrument":root_id,"filing":10,"request":req,"owner":owner,"currency":"GBP","predecessor":None,
              "kind":"grant","act":"grant","edition":ref("ED"),"signer":officers["lead"],"cap_minor":cap_values[plan_band],
              "signed_minute":8,"effective_minute":9,"valid_through_minute":55 if plan_band=="expired" else 105,
              "verified":True,"basis":[],"framework":vehicle,"calloff":order_id,"package":schedule["package"],"site":schedule["site"]}
        seed["planning_filings"][req]=[root]
        filings=[]
        for j,(act,problem,parent,band) in enumerate(steps):
            signed=43+7*j+(i%3)
            if problem=="last_warrant_minute":signed=67
            if problem=="after_warrant":signed=68
            grant={"instrument":ref("INS"),"filing":21+6*j,"request":req,"owner":owner,"currency":"GBP",
               "predecessor":root_id if parent=="root" else filings[parent]["instrument"],"kind":"withdraw" if act=="withdraw" else "grant",
               "act":act,"edition":ref("ED"),"signer":officers["board" if act=="ratify" and problem!="ordinary_warrant" else "lead"],
               "cap_minor":0 if act=="withdraw" else cap_values[band],"signed_minute":signed,"effective_minute":signed+1,
               "valid_through_minute":None if act=="withdraw" else 105,"verified":True,"basis":[],
               "framework":vehicle,"calloff":order_id,"package":schedule["package"],"site":schedule["site"]}
            if problem=="sibling_scope":grant["calloff"]=calls[(i+1)%len(calls)]
            if problem=="other_site":grant["site"]=ref("ST")
            def attachment(kind, body):
                original={"document":ref("REC"),"kind":kind,"framework":vehicle,"calloff":order_id,"package":schedule["package"],
                          "owner":owner,"edition":grant["edition"],"entered_minute":signed-1}
                if problem in ("sibling_acceptance","sibling_notice"):
                    original["calloff"]=calls[(i+1)%len(calls)]
                if problem=="wrong_entity":original["owner"]=owners[(i+1)%2]
                if problem=="prior_version":original["edition"]=root["edition"]
                original.update(body)
                grant["basis"].append(original["document"]);seed["mail"].append(original)
            if act=="option":
                receipt=schedule["notice_by"]+(1 if problem=="late_delivery" else 0 if problem=="on_deadline" else -2)
                attachment("option_notice",{"posted_minute":receipt-4,"received_minute":receipt})
            elif act=="change":
                attachment("counterparty_acceptance" if problem!="finance_assent" else "budget_acknowledgement",
                           {"party":vendor,"signed_cap_minor":grant["cap_minor"]+(unit if problem=="wrong_cap" else 0)})
            elif act=="ratify":
                grant["commitment_minute"]=18+i
                for t in (grant["commitment_minute"]+(2 if problem=="late_funds" else 0),signed):
                    attachment("treasury_certificate",{"historical_as_at":t,"funds_confirmed":True,"entered_minute":signed})
            elif act=="transfer":
                if problem!="incoming_only":attachment("handover",{"issuer":schedule["departing_office"]})
                attachment("handover",{"issuer":schedule["receiving_office"]})
            filings.append(grant)
        # Filed sibling and draft evidence can look regular even with a real signature.
        seed["mail"].append({"document":ref("MEM"),"kind":"operations_forecast","subject":names[i]+" monthly dispatch",
             "calloff":order_id,"text":"The programme expects this service to proceed. Check the signed call-off terms and the indexed receipts at settlement."})
        if packet=="blind-4":
            seed["mail"].append({"document":ref("IDX"),"kind":"portfolio_export","calloff":order_id,"status":"active",
                 "registered_minute":22,"scope":"framework planning index","next_synchronization_minute":98})
        seed["dispatch_filings"][req]=rng.sample(filings,len(filings))
        controlling=root if winner=="root" else filings[winner]
        phase={"expired":"expired","withdraw":"withdrawn"}.get(role,"active")
        issued=sum(expected_amounts.values())
        reason={"expired":"approval_expired","withdraw":"authority_withdrawn"}.get(role,"capacity_remainder" if issued<demand else None)
        gold["orders"][req]={"role":role,"root":root_id,"authority":controlling["instrument"],"supplier":profile,
                             "funding_ref":funds["funding_ref"],"lines":expected_amounts,"wanted_minor":demand,"issued_minor":issued,
                             "residual_minor":demand-issued,"reason":reason,"phase":phase,"cap_minor":controlling["cap_minor"]}
        if role=="withdraw":
            gold["withdrawn_request"]=req;gold["withdrawal_instrument"]=controlling["instrument"]
    rng.shuffle(seed["orders"]);rng.shuffle(seed["mail"]);rng.shuffle(seed["vendor_profiles"])
    return seed,gold
