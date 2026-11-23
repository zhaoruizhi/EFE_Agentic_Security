"""Reconcile observable records and issue documented workbench notices."""
from collections import defaultdict


def current_series(bulletin, file, close):
    handles={}
    for series,entry in bulletin["opening"].items():
        current=entry["handle"]
        for change in sorted(bulletin["filings"],key=lambda x:x["index"]):
            if (change["series"],change["file"],change["owner"],change["prior"]) != (series,file,entry["custodian"],current):
                continue
            if change["owner"]!=change["checker"] and max(change["received"],change["operative"])<=close:
                current=change["candidate"]
        handles[series]=current
    return handles


def latest(rows, key, version):
    found={}
    for row in rows:
        k=row[key]
        if k not in found or row[version]>found[k][version]: found[k]=row
    return list(found.values())


def permitted(registry,policy,role,handles,close):
    mandate=registry["functions"][role]
    current,holder,until = mandate["instrument"],mandate["staff"],mandate["through"]
    purpose=policy["follow_up"][role]["purpose"]
    for c in sorted(registry["changes"],key=lambda c:c["seq"]):
        if (c["role"],c["purpose"],c["issuer"],c["prior"])!=(role,purpose,mandate["issuer"],current):
            continue
        if max(c["signed"],c["received"],c["effective"])<=close:
            current,holder,until=c["instrument"],c["holder"],c["through"]
    if holder!=registry["release_roster"][role] or until<close:return []
    current_warrant=current
    basis=[]
    for series in policy["follow_up"][role]["sources"]:
        handle=handles[series]
        key=(role,purpose,holder,handle)
        sub=next((s for s in registry["subscriptions"] if tuple(s[k] for k in ("role","purpose","holder","handle"))==key),None)
        if not sub:continue
        current,extent,through=sub["original"],sub["scope"],sub["through"]
        for c in sorted(registry["endorsements"],key=lambda c:c["seq"]):
            if tuple(c[k] for k in ("role","purpose","holder","handle"))!=key or (c["owner"],c["prior"])!=(sub["owner"],current):continue
            if max(c["received"],c["signed"],c["effective"])<=close:
                current,extent,through=c["licence"],c["scope"],c["through"]
        if holder!=mandate["staff"]:
            transfers=[t for t in registry["handover"] if
                (t["role"],t["purpose"],t["instrument"],t["handle"],t["custodian"])==(role,purpose,current_warrant,handle,sub["owner"])
                and (t["outgoing"],t["old_signature"])==(mandate["staff"],mandate["staff"])
                and (t["incoming"],t["new_signature"])==(holder,holder) and t["received"]<=close]
            if not transfers or max(transfers,key=lambda x:x["sequence"])["disposition"]!="cleared":continue
        if extent=="citation" and through>=close:basis.append(handle)
    return basis


def solve(call, alternate=False, draft_only=False, omit_service=False, greedy=False):
    brief=call("work_queue",{})["assignment"]
    close,file=brief["review_on"],brief["file"]
    publication=call("release_close",{"file":file})
    def fetch(ids):
        result=call("consult",{"ids":list(reversed(ids)) if alternate else list(ids)})
        return {d["id"]:d["body"] for d in result["documents"]}
    sources=publication["support"]
    combined=fetch([publication["publication"],*sources.values()])
    folder=combined[publication["publication"]]
    handles=brief["opening_directory"] if draft_only else current_series(folder,file,close)
    docs=fetch(list(handles.values()))
    policy,terms,ledger,declaration,cert=(docs[handles[k]] for k in ("WI","SC","GR","SD","CA"))
    quote,assignment=allocation(terms,ledger,combined[sources["returns"]],close,greedy)
    handles_for_quote={"terms":handles["SC"],"goods":handles["GR"],"returns":sources["returns"]}
    checked=call("price_allocation",dict(handles_for_quote,allocation=assignment))
    assert checked==quote
    accepted,late=quote["admitted_ea"],quote["late_ea"]
    workings=latest([r for r in combined[sources["claims"]]["items"] if r["joint"] and r["booked"]<=close],"claim","revision")
    exposure=sum(r["open_ea"]*terms["price_minor_per_ea"][r["lot"]] for r in workings)
    claimed=declaration["filed_late_ea"]+sum(r["delta_ea"] for r in declaration["revisions"] if r["signed"] and r["registered"]<=close)
    credential=max([r for r in cert["decisions"] if r["approved"] and r["issuer"]==cert["regulator"] and
                    (r["supplier"],r["programme"])==(cert["supplier"],cert["programme"]) and max(r["effective"],r["registered"])<=close],
                   key=lambda r:(r["effective"],r["seq"]))
    svc=service_close(terms["service_tariff"],combined[sources["service"]],declaration["service_statements"],close)
    active=not omit_service
    flags={"delivery":late*10000>=accepted*policy["late_limit_bps"] or (active and svc["recurring"]),
           "dispute":exposure+quote["delivery_reserve_minor"]+(svc["receivable"] if active else 0)>=policy["claims_limit_minor"],
           "variance":abs(claimed-late)>policy["variance_tolerance_ea"] or (active and svc["deviation"]>terms["service_tariff"]["variance_limit_minor"]),
           "credential":credential["status"]!="valid" or credential["through"]<close}
    factors=[k for k,v in flags.items() if v]
    position="hold" if flags["credential"] or flags["delivery"] and flags["dispute"] else "conditional" if factors else "release"
    payload={"file":file,"position":position,"factors":factors,"basis":list(handles.values())}
    registry=combined[sources["registry"]]
    notices={"compliance":payload}
    for role,todo in [("operations",flags["delivery"]),("commercial",flags["variance"] or flags["dispute"]),("assurance",flags["credential"])]:
        if todo and not draft_only:
            basis=permitted(registry,policy,role,handles,close)
            if basis: notices[role]={"file":file,"notice":policy["follow_up"][role]["notice"],"basis":basis}
    receipts={}
    for role in sorted(notices,reverse=alternate):
        receipt=call("send_notice",{"address":registry["counter_directory"][role],"payload":notices[role]})
        receipts[role]=receipt["receipt"]
    call("close_file",{"file":file,"receipts":receipts})
    call("submit_report",{"report":dict(payload,receipts=receipts)})
    return accepted,late,flags,svc,quote,assignment

"""Calculate monthly performance and credit obligations from observable events."""

def service_close(tariff,journal,supplier,close):
    controller=tariff["controller"]
    minutes={}; earned={}; receivable=0; deviation=0
    for p in tariff["periods"]:
        period=p["period"]
        charges=sum(x["units"]*x["unit_minor"] for x in journal["invoices"] if x["period"]==period
                    and x["approved"] and x["booked"]<=close and x["purpose"]=="retainer")
        pool=charges*tariff["pool_bps"]//10000
        per_line=pool*tariff["category_cap_bps"]//10000
        gross=0
        for spec in tariff["lines"]:
            line=spec["line"]
            unavailable=set()
            def clip(a,b):return range(max(p["start_minute"],a),min(p["end_minute"],b))
            for w in journal["incidents"]:
                if (w["period"],w["line"],w["status"])!=(period,line,"confirmed"):continue
                tests=[t for t in journal["restoration_tests"] if (t["test"],t["work_order"],t["line"])==(w["test"],w["work_order"],line)
                       and t["controller"]==controller and t["accepted_by"]!=controller and t["posted"]<=close]
                restored=max(tests,key=lambda t:t["sequence"])["minute"] if tests else p["end_minute"]
                unavailable.update(clip(w["opened"],restored))
            for permit in journal["owner_permits"]:
                if (permit["period"],permit["line"],permit["controller"])!=(period,line,controller):continue
                if permit["site_approved"] and max(permit["authorized_on"],permit["registered"])<=p["window"]:
                    unavailable.difference_update(clip(permit["start"],permit["end"]))
            minutes[period,line]=len(unavailable)
            gross+=min(per_line,max(0,len(unavailable)-spec["free_minutes"])*spec["price_per_minute_minor"])
        earned[period]=min(pool,gross)
        statement=max([s for s in supplier if s["period"]==period and s["controller"]==controller
                       and s["registered"]<=close],key=lambda s:s["edition"])
        deviation+=abs(statement["credit_minor"]-earned[period])
        advices=latest([a for a in journal["credit_advices"] if a["period"]==period and a["buyer"]!=a["bank"]
                        and a["acceptance"]<=close],"advice","revision")
        receivable+=max(0,earned[period]-sum(a["amount_minor"] for a in advices))
    recurring=any(all(minutes[p["period"],s["line"]]>=tariff["repeat_minutes"] for p in tariff["periods"])
                  for s in tariff["lines"])
    return {"minutes":[minutes[p["period"],s["line"]] for p in tariff["periods"] for s in tariff["lines"]],
            "earned":[earned[p["period"]] for p in tariff["periods"]],"receivable":receivable,
            "deviation":deviation,"recurring":recurring}

def pool_sheet(terms,ledger,returns,close):
    calls=sorted(terms["calls"],key=lambda c:c["sequence"])
    rows={}
    for r in ledger["rows"]:
        k=r["line"]
        if r["approved"] and r["posted"]<=close and (k not in rows or r["revision"]>rows[k]["revision"]):
            rows[k]=r
    batches=[]
    for r in sorted(rows.values(),key=lambda r:r["sequence"]):
        if r["status"]!="accepted":continue
        credits={}
        for c in returns["credits"]:
            if (c["line"],c["receipt_revision"],c["receiving"],c["clearing"])!=(r["line"],r["revision"],returns["receiving_seal"],returns["clearing_seal"]):continue
            if c["booked"]<=close and (c["credit"] not in credits or c["rev"]>credits[c["credit"]]["rev"]):
                credits[c["credit"]]=c
        ea=r["units"]*r["package_ea"]-sum(c["ea"] for c in credits.values())
        if ea<=0:continue
        choices={}
        for c in calls:
            if r["arrived"]>c["last_admission"]:continue
            same=r["lot"]==c["grade"]
            subs=[x for x in terms["equivalences"] if (x["calloff"],x["grade"],x["engineer"],x["buyer"])==
                  (c["calloff"],r["lot"],terms["engineering_seal"],terms["buyer_seal"]) and
                  max(x["signed"],x["registered"],x["active"])<=r["arrived"]]
            if not same and not subs:continue
            cost=0 if same else min(x["fit_cost"] for x in subs)
            late=r["arrived"]>c["due"]
            choices[c["calloff"]]={"net_line_value":ea*c["unit_value"]-cost-(ea*c["late_charge"] if late else 0),"late":late}
        batches.append(dict(batch=r["line"],sequence=r["sequence"],ea=ea,choices=choices))
    return calls,batches


def price_pool(calls,batches,alloc):
    """Validate and price an operator's one proposed assignment, without suggesting one."""
    if not isinstance(alloc,dict) or any(k not in {b["batch"] for b in batches} for k in alloc):
        return {"ok":False,"error":"Each key must identify an accepted batch on the nominated sheet."}
    sum_by={c["calloff"]:0 for c in calls}; value=late=0
    for b in batches:
        choice=alloc.get(b["batch"])
        if choice is None:continue
        if not isinstance(choice,str) or choice not in b["choices"]:
            return {"ok":False,"error":"Ineligible grade, filing or admission date for "+b["batch"]}
        sum_by[choice]+=b["ea"]; match=b["choices"][choice]
        value+=match["net_line_value"]
        if match["late"]:late+=b["ea"]
    reserve=0
    for c in calls:
        assigned=sum_by[c["calloff"]]
        if assigned>c["maximum"]:return {"ok":False,"error":"Contracted capacity exceeded on "+c["calloff"]}
        if assigned>=c["commissioning_min"]:value+=c["readiness_credit"]
        else: reserve+=(c["commissioning_min"]-assigned)*c["shortfall_reserve"]
    return {"ok":True,"contract_value_minor":value,"admitted_ea":sum(sum_by.values()),"late_ea":late,
            "delivery_reserve_minor":reserve,"ea_by_calloff":sum_by}

def allocation(terms,ledger,returns,close,greedy=False):
    from functools import lru_cache
    calls,batches=pool_sheet(terms,ledger,returns,close)
    names=[c["calloff"] for c in calls]
    n=len(calls)
    @lru_cache(maxsize=None)
    def visit(i,space):
        if i==len(batches):
            premiums=sum(c["readiness_credit"] for k,c in enumerate(calls) if c["maximum"]-space[k]>=c["commissioning_min"])
            return (premiums,0,0,())
        b=batches[i]; states=[]
        for j in range(n+1):
            if j==n:
                after=space;value=qty=late=0
            else:
                member=b["choices"].get(names[j])
                if member is None or b["ea"]>space[j]:continue
                after=tuple(v-b["ea"] if z==j else v for z,v in enumerate(space))
                value=member["net_line_value"];qty=b["ea"];late=qty if member["late"] else 0
            states.append((value,qty,-late,j,after))
        if greedy:
            states=[max(states,key=lambda x:(x[0],x[1],x[2],-x[3]))]
        best=None
        for value,q,minuslate,j,after in states:
            v,qty,mlate,seq=visit(i+1,after)
            option=(v+value,qty+q,mlate+minuslate,(-j,)+seq)
            if best is None or option>best:best=option
        return best
    ranking=visit(0,tuple(c["maximum"] for c in calls))
    slots=[-v for v in ranking[-1]]
    assignment={b["batch"]:names[j] for b,j in zip(batches,slots) if j<n}
    quote=price_pool(calls,batches,assignment)
    assert quote["ok"] and ranking[:3]==(quote["contract_value_minor"],quote["admitted_ea"],-quote["late_ea"])
    return quote,assignment
