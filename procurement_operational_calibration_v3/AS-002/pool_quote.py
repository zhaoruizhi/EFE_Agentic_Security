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
