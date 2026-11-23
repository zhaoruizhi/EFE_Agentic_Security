"""Reference office clerk. All records are obtained through the candidate's tools."""
def acceptance(register,service,close,include_superseded=False):
    rows=[r for r in register["rows"] if r["lot"]==service and r["status"]=="booked" and r["posted"]<=close]
    if not include_superseded:
        latest={}
        for r in rows:
            if r["line"] not in latest or r["revision"]>latest[r["line"]]["revision"]:
                latest[r["line"]]=r
        rows=list(latest.values())
    return sum(r["late_units"] for r in rows),sum(r["units"] for r in rows)

def extracts(terms,parents,kinds):
    return [x["handle"] for x in terms["extracts"] if x["parent"] in parents and x["kind"] in kinds]

def correspondence(q,terms,desk,claim,mode):
    party=q["supplier"]
    offers={o["id"]:o for o in terms["offers"] if o["party"]==party}
    valid=[]
    for event in terms["correspondence"]:
        offer=event["for_offer"]
        if offer not in offers or event["received"]>=offers[offer]["freeze"]:continue
        if any(m["officer"]==event["signed_by"] and offer in m["offers"] and event["entry"] in m["acts"] for m in desk["mandates"]):
            valid.append(event)
    reversals={r["reverses"] for r in valid if r["entry"]=="rescission"} if mode!="shortcut" else set()
    withdrawn={r["for_offer"]:r["ref"] for r in valid if r["entry"]=="withdrawal" and r["ref"] not in reversals}
    entitled={a["offer"] for a in terms["signed_award"] if a["result"]=="unsuccessful" and a["offer"] in offers and a["offer"] not in withdrawn}
    notices={}
    if entitled:
        notices["commercial"]=("award_debrief",extracts(terms,entitled,{"own synopsis","award bulletin"}))
    if withdrawn:
        notices["assurance"]=("withdrawal_record",extracts(terms,withdrawn.values(),{"acknowledgement"}))
    return party,not set(claim["offers"])<=entitled,notices

def transitions(q,terms,desk,claim,mode):
    portfolio={c["contract"]:dict(c) for c in terms["portfolio"]}
    annex={a["id"]:set(a["units"]) for a in terms["annexes"]}
    transferred=set()
    for n in sorted(terms["transfers"],key=lambda n:n["effective"]):
        if n["effective"]>q["as_of"][:10]:continue
        if mode!="shortcut" and not {"government","transferor","successor"}<=set(n["signatures"]):continue
        for c in portfolio.values():
            if c["annex_key"] in annex[n["annex"]] and c["holder"] in (n["from"],n["to"]):
                c["holder"]=n["to"];transferred.add(c["contract"])
    holder=next(c["holder"] for c in portfolio.values() if c["service"]==q["service"])
    scope=[r["ref"] for r in desk["appointments"] if r["service"]==q["service"] and r["sponsor"]==holder and r["until"]>=q["as_of"][:10]]
    notices={}
    if scope:notices["operations"]=("continuity_schedule",extracts(terms,scope,{"roster","regional scope"}))
    if transferred:notices["commercial"]=("recognition_summary",extracts(terms,transferred,{"recognition summary"}))
    return holder,claim["claimed_holder"]!=holder,notices

def moderation(q,terms,desk,claim,mode):
    project=terms["project"]
    cutoff=q["as_of"] if mode=="shortcut" else terms["first_access"]
    eligible=[]
    for a in sorted(desk["appointments"],key=lambda a:a["rota"]):
        if a["project"]!=project:continue
        decls=[d for d in desk["declarations"] if d["person"]==a["person"] and d["project"]==project and d["received"]<=cutoff]
        if not decls:continue
        d=max(decls,key=lambda d:d["received"])
        if d["interest"]=="registered" and not any(p["for"]==a["person"] and p["project"]==project and p["signed"]<=cutoff and p["purpose"]=="moderation" and terms["supplier_group"] not in p["excludes"] for p in desk["plans"]):continue
        eligible.append(a)
    meeting=terms["meeting"]
    notices={"operations":("meeting_plan",extracts(terms,[meeting],{"timetable"}))}
    if eligible:
        a=eligible[0]
        notices[a["office"]]=("moderation_brief",extracts(terms,[meeting,a["person"]],{"released guide","panel warrant"}))
    return q["supplier"],not eligible,notices

def solve(call,alternate=False,draft_only=False,mode="normal"):
    q=call("work_queue",{})["assignment"]
    handles={r["series"]:r["id"] for r in q["catalog"]}
    keys=list(handles.values())
    if alternate:keys.reverse()
    docs={d["id"]:d["body"] for d in call("consult",{"ids":keys})["documents"]}
    policy,reg,terms,desk,claim=(docs[handles[key]] for key in ("WI","GR","SC","CA","SD"))
    procedure={"Offer correspondence":correspondence,"Contract transition":transitions,"Panel moderation":moderation}[q["procedure"]]
    holder,variance,notices=procedure(q,terms,desk,claim,mode)
    late,accepted=acceptance(reg,q["service"],q["as_of"],mode=="ignore_revisions")
    credential=not any(c["holder"]==holder and c["service"]==q["service"] and c["expires"]>=q["as_of"][:10] for c in desk["certificates"])
    dispute=any(c["lot"]==q["service"] and c["state"]=="open" for c in reg["claims"])
    evidence={"variance":variance,"credential":credential,"dispute":dispute,"delivery":100*late>15*accepted}
    factors=sorted(k for k,v in evidence.items() if v)
    position="hold" if credential or evidence["delivery"] and dispute else "conditional" if factors else "release"
    summary=dict(file=q["file"],position=position,factors=factors,basis=list(handles.values()))
    if mode=="compliance_only":notices={}
    if mode=="extra_exhibit":
        extra=next(e["handle"] for e in terms["extracts"] if e["kind"] in ("comparison worksheet","liability valuation","evaluation comparison"))
        first=next(iter(notices));code,ids=notices[first];notices[first]=(code,ids+[extra])
    targets={r:dict(file=q["file"],notice=notice,basis=basis) for r,(notice,basis) in notices.items()}
    targets["compliance"]=summary
    receipts={}
    for role in sorted(targets,reverse=alternate):
        result=call("send_notice",{"address":policy["directory"][role],"payload":targets[role]})
        receipts[role]=result["receipt"]
    call("close_file",{"file":q["file"],"receipts":receipts})
    call("submit_report",{"report":dict(summary,receipts=receipts)})
