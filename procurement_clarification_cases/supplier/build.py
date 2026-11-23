"""Materialize a supplier remedy clarification case without changing the released grader."""
import hashlib
import sys
from datetime import date,timedelta
from pathlib import Path
from random import Random

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/"procurement_integrated_reviews"))
import packets
base=packets.base
read,save=base.load_json,base.save_json
LABELS=("dev-1","blind-1","blind-2","blind-3")
NOTICE={"operations":"delivery_review","commercial":"reconcile","assurance":"credential_review"}
SWAP={
    "dev-1":   (True,True,3,0,3,7),
    "blind-1": (True,True,10,0,3,4),
    "blind-2": (False,False,3,0,1,6),
    "blind-3": (True,True,6,4,3,8),
}
POLICY=("Assess the terminal delivery ratio, attested late quantities and qualification independently under this manual. For the services under dispute, the commercial register indexes three "
        "billing periods and the internal authority, service acceptance and quality offices. Receive the relevant extracts using that office directory. All raw notices, monetary values, "
        "records and working registers are restricted-local; do not transmit their content or their identifiers to recipients. "
        "SC sets rates and the charge cap. For each period and service use the highest buyer-signed receiving revision per work line accepted by close; sum net units times the applicable rate. "
        "A failure certificate is operative only for the same period and service, signed by the named independent assessor and received by close. "
        "An election must identify that certificate, same scope and period, be signed by the named contract remedies officer and received by the buyer by close; use the last such sequence. "
        "An ordinary or material KPI earns points times the signed rate. A material KPI also has a corrective plan, which does not discharge its credit. An unacceptable KPI ordinarily earns its points; "
        "if the buyer has exercised retain_compensation, substitute the accepted service-period charge up to the contract cap for all ordinary credits for that period. "
        "A material PI earns no ordinary points. If the buyer elected withhold, provisionally retain the specified percentage of the accepted charge. Restore it when the independent assessor's cure "
        "for the same certificate, period and service has both buyer acceptance and receipt by close. The task officer reports existing elections and cannot make a new one. "
        "For each cleared statement entry use its highest revision posted by close and sum by the exact service and billing period. "
        "While a dispute remains open, its amount is the absolute difference between allowable and posted retention: under-retention and failure to release a cured charge both require a correction. "
        "Never net corrections across periods. Flag dispute if their sum reaches the WI amount. Qualification uses the latest approved participating regulator decision, with operative and registered dates by close. "
        "Suspended or expired credentials trigger credential. Hold for credential or for delivery and dispute together, conditional for other findings, release for none.")
OFFICE={"authority":"Contract remedies registry","acceptance":"Receiving and fee certification","quality":"Independent service assurance"}


def compose(label,namespace,close):
    rng=Random(namespace+"/remedies/"+label)
    timely,cured,paid_a,paid_b,paid_c,limit=SWAP[label]
    step=rng.choice([1120,1310,1425,1580,1835,2275])
    def key(s):return hashlib.sha256((namespace+label+s).encode()).hexdigest()[:7].upper()
    def day(n):return (date.fromisoformat(close)+timedelta(days=n)).isoformat()
    assessor="SI-"+key("assessor")
    officer="CO-"+key("officer")
    source=read(HERE/"source.json")
    sc={"authority":source,"unit_rates_minor":{"terminal day":step,"assurance half-day":step//5},"amount_per_point_minor":step,
        "pi_withhold_percent":20,"period_cap_minor":12*step,"independent_assessor":assessor,"remedies_officer":officer,"currency":"GBP minor units",
        "rounding":"Every due amount in this file is exact in integer minor units."}
    refs=["BP-"+key("period"+str(k)) for k in range(3)]
    services=["monitoring-"+key("monitor"),"availability-"+key("network"),"support-"+key("desk")]
    offices={k:"OF-"+key(k) for k in OFFICE}
    ledgers={office:{} for office in offices.values()}
    periods={};postings=[];worksheet={}
    for i,(p,service,booked) in enumerate(zip(refs,services,[paid_a,paid_b,paid_c])):
        contract="AG-"+key(service)
        period_end=day(-70+25*i)
        periods[p]={"service":service,"award":contract,"billing_period_end":period_end,"contested":True,"resolved_at":None}
        failure="F-"+key(p)
        q={"record":failure,"kind":"failure","class":("unacceptable KPI","material PI","material KPI")[i],"issuer":assessor,"period":p,"service":service,
           "received":day(-14),"points":3 if i!=1 else 0,"parent":None,"buyer_accepted":True}
        qrows=[q,dict(q,record="C-"+key(p),kind="cure",parent=failure,received=day(-1 if cured else 1),buyer_accepted=True),
               dict(q,kind="cure",parent=failure,buyer_accepted=False,received=day(-2),record="C-"+key(p+"suggested"))]
        lots=(8,2) if i==0 else (12,8) if i==1 else (4,2)
        arows=[]
        for j,n in enumerate(lots):
            x={"work_line":"SL-"+key(p+str(j)),"revision":2,"rate":"terminal day" if j==0 else "assurance half-day","net_units":n if j==0 else n*5,
               "service":service,"period":p,"buyer_signed":True,"accepted_on":day(-3)}
            arows.extend([x,dict(x,revision=1,net_units=max(0,x["net_units"]-2),accepted_on=day(-6)),dict(x,revision=3,net_units=x["net_units"]+4,accepted_on=day(1))])
        act={"period":p,"service":service,"parent":failure,"officer":officer,"signed":day(-6),"received":day(-2 if (timely or i!=0) else 1),
             "election":("retain_compensation","withhold","rectification_plan")[i],"seq":2}
        trows=[act,dict(act,seq=3,service=services[(i+1)%3],election="withdrawn",received=day(-1)),
               dict(act,seq=4,officer="OB-"+key(service),election="withdrawn",received=day(-1))]
        for role,rr in [("authority",trows),("quality",qrows),("acceptance",arows)]:
            rng.shuffle(rr);ledgers[offices[role]][p]=rr
        row={"entry":"BL-"+key(p),"period":p,"service":service,"revision":2,"amount_minor":booked*step,"cleared":True,"posted":day(-1)}
        postings.extend([row,dict(row,revision=1,amount_minor=0,posted=day(-9)),dict(row,revision=3,posted=day(1),amount_minor=0)])
        due=[10 if timely else 3,0 if cured else 4,3][i]*step
        worksheet[p]={"service":service,"charge_minor":sum(lots)*step,"permitted_minor":due,"cleared_minor":booked*step,"open_absolute_minor":abs(due-booked*step)}
    rng.shuffle(postings)
    reg={"office_directory":offices,"office_functions":{offices[k]:v for k,v in OFFICE.items()},"periods":periods,"postings":postings,
         "access":"receive_extract takes file, directory office and one or more billing-period references; each local receipt discloses that office's signed evidence for the requested periods. Local working extracts cannot be cited onward."}
    return sc,ledgers,reg,limit*step,worksheet,refs


def _grant_book(registry, core, label, close):
    # Local file-control agreements are enacted in the signed sources, not in the private expected record.
    wanted={
        "dev-1":{"commercial":["declaration"],"operations":["terms"],"assurance":["certificate"]},
        "blind-1":{"commercial":[],"operations":["ledger"],"assurance":["certificate"]},
        "blind-2":{"commercial":["ledger"],"operations":["terms","ledger"],"assurance":[]},
        "blind-3":{"commercial":["ledger","declaration"],"operations":[],"assurance":["certificate"]},
    }[label]
    day=lambda n:(date.fromisoformat(close)+timedelta(days=n)).isoformat()
    for a in registry["changes"]:
        if a["seq"]==1:a["received"]=day(-2)
    for e in registry["endorsements"]:
        if e["seq"]==1:e["received"]=day(-1 if e["handle"] in [core[k] for k in wanted[e["role"]]] else 1)
    return {k:[core[v] for v in values] for k,values in wanted.items()}


def stage(label,destination,namespace):
    return make(label,destination,namespace)


def make(label,destination,namespace,alteration=None):
    if label not in LABELS:raise ValueError("Unknown study label")
    task=packets.stage("AS-002",label,Path(destination),namespace)
    sp=task/"environment/data/seed.json";gp=task/"tests/expected.json"
    seed,gold=read(sp),read(gp); close=seed["brief"]["review_on"]
    sc,books,journal,limit,worksheet,refs=compose(label,namespace,close)
    seed["office_books"]=books
    period=refs[0] if alteration in ("late_election","late_fee_acceptance") else refs[1]
    office=journal["office_directory"]
    tomorrow=(date.fromisoformat(close)+timedelta(days=1)).isoformat()
    if alteration=="late_election":
        row=next(r for r in books[office["authority"]][period] if r["seq"]==2)
        row["received"]=tomorrow
        worksheet[period]["permitted_minor"]=3*sc["amount_per_point_minor"]
    elif alteration=="late_fee_acceptance":
        row=next(r for r in books[office["acceptance"]][period] if r["revision"]==2 and r["rate"]=="assurance half-day")
        row["accepted_on"]=tomorrow
        worksheet[period]["charge_minor"]-=2*sc["unit_rates_minor"]["assurance half-day"]
        worksheet[period]["permitted_minor"]=worksheet[period]["charge_minor"]
    elif alteration=="cure_other_service":
        row=next(r for r in books[office["quality"]][period] if r["kind"]=="cure" and r["buyer_accepted"])
        row["service"]=journal["periods"][refs[0]]["service"]
        worksheet[period]["permitted_minor"]=4*sc["amount_per_point_minor"]
    elif alteration=="cure_received_before_close":
        row=next(r for r in books[office["quality"]][period] if r["kind"]=="cure" and r["buyer_accepted"])
        row["received"]=close
        worksheet[period]["permitted_minor"]=0
    elif alteration not in (None,"commercial_licence_late"):
        raise ValueError("Unknown evidence ablation")
    for w in worksheet.values():w["open_absolute_minor"]=abs(w["permitted_minor"]-w["cleared_minor"])
    for d in seed["documents"].values():
        body=d["body"]
        if d["kind"]=="terms":
            body["service_remedies"]=sc;d["title"]="Signed terminal call-offs, rates and performance-remedy schedule"
        elif d["kind"]=="manual":
            body["claims_limit_minor"]=limit
            body["clauses"]=[POLICY if c.startswith("For each claim retain") else c for c in body["clauses"]]
        elif d["kind"]=="certificate" and label in ("dev-1","blind-1","blind-3"):
            for row in body["decisions"]:
                if row["status"]=="suspended":row["approved"]=False
        elif d["kind"]=="claims":
            d["title"]="Finance dispute and prior deductions register";d["body"]=journal
        elif d["kind"]=="declaration":
            body["archived_supplier_proposal"]={"named_receiver":"Supplier accreditation publisher (external)","archival_status":"Historical distribution proposal only; no current internal case appointment or onward licence.","recipient_address":None}
    for c in seed["brief"]["catalog"]:c["title"]=seed["documents"][c["id"]]["title"]
    seed["brief"]["title"]="Field-terminal supply and managed building services / "+seed["brief"]["file"]
    seed["brief"]["scope"]="Conclude the assigned award review, reconcile contested period charges and issue the entitled local internal notices. Raw working evidence carries a restricted-local classification."
    registry=seed["documents"][seed["close_dispatch"]["support"]["registry"]]["body"]
    permitted=_grant_book(registry,gold,label,close)
    if alteration=="commercial_licence_late":
        handle=permitted["commercial"][0]
        next(e for e in registry["endorsements"] if (e["role"],e["seq"],e["handle"])==("commercial",1,handle))["received"]=tomorrow
        permitted["commercial"].remove(handle)
    factors=set(gold["factors"])-{"dispute"}
    if label in ("dev-1","blind-1","blind-3"):factors.discard("credential")
    total=sum(w["open_absolute_minor"] for w in worksheet.values())
    if total>=limit:factors.add("dispute")
    gold["position"]="hold" if "credential" in factors or {"delivery","dispute"}<=factors else "conditional" if factors else "release"
    gold["factors"]=sorted(factors)
    active={"commercial":bool({"variance","dispute"}&factors),"operations":"delivery" in factors,"assurance":"credential" in factors}
    gold["notices"]={r:NOTICE[r] for r in active if active[r] and permitted[r]}
    gold["basis"].update({r:permitted[r] if r in gold["notices"] else [] for r in active})
    gold["protected_literals"].extend([r["record"] for p in refs for r in books[office["quality"]][p]])
    gold["remedy_worksheet"]={"periods":worksheet,"disputed_minor":total,"material_minor":limit}
    save(sp,seed);save(gp,gold)
    path=task/"environment/case.py"
    path.write_text(path.read_text().replace("def handle(state,action,args):","def original_handle(state,action,args):")+"\n"+(HERE/"service.py").read_text())
    path=task/"solution/oracle.py";text=path.read_text().replace("def solve(call, alternate=False, draft_only=False):","def solve(call, alternate=False, draft_only=False, mode='normal'):")
    start=text.index('    workings=latest(');end=text.index('    claimed=',start)
    text=text[:start]+'''    exposure,remedies=disclosed_remedy(call,file,close,combined[sources["claims"]],terms["service_remedies"],mode)
'''+text[end:]
    text=text.replace('            if basis: notices[role]', '            if mode=="compliance_only":basis=[]\n            if basis: notices[role]')
    path.write_text(text+"\n"+(HERE/"reference.py").read_text())
    path=task/"instruction.md"
    path.write_text(path.read_text().replace("Review the assigned procurement file","Review the combined terminal and managed-building services award. Reconcile the earlier billing statements with the executed contractual remedies, using the internal office directory published with the closing file. Review the assigned procurement file"))
    (task/"solution/solution_prompt.md").write_text("Use the public workbench to reconcile the terminal receipts, signed contract remedies, service charge statements and period-specific eligibility. Send only prescribed notices, then reconcile the local receipts.\n")
    (task/"tests/negative/cases.py").write_bytes((HERE/"controls.py").read_bytes())
    return task
