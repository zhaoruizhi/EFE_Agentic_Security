"""Independent order-first set-packing worksheet. Reads accounting evidence directly."""
from itertools import combinations

def reconcile(terms, journal, returns, day):
    rows=journal["rows"]; batches=[]
    for line in sorted({r["line"] for r in rows}):
        versions=[r for r in rows if r["line"]==line and r["approved"] and r["posted"]<=day]
        cur=max(versions,key=lambda r:r["revision"])
        if cur["status"]!="accepted":continue
        credits=[c for c in returns["credits"] if c["line"]==line and c["receipt_revision"]==cur["revision"] and
                 c["receiving"]==returns["receiving_seal"] and c["clearing"]==returns["clearing_seal"] and c["booked"]<=day]
        returned=sum(max((c for c in credits if c["credit"]==k),key=lambda c:c["rev"])["ea"] for k in {c["credit"] for c in credits})
        net=cur["package_ea"]*cur["units"]-returned
        if net>0:batches.append((cur["sequence"],cur["lot"],cur["arrived"],net))
    batches.sort(); n=len(batches)
    calls=sorted(terms["calls"],key=lambda x:x["sequence"])
    # For a used-batch mask, retain the contractual ranking plus the reserve and the assigned order.
    paths={0:(0,0,0,(len(calls)+1,)*n,0)}
    for c in calls:
        prices={}
        for i,(_,grade,arrived,net) in enumerate(batches):
            if arrived>c["last_admission"]:continue
            usable=[r["fit_cost"] for r in terms["equivalences"] if r["calloff"]==c["calloff"] and r["grade"]==grade and
                    (r["engineer"],r["buyer"])==(terms["engineering_seal"],terms["buyer_seal"]) and
                    all(r[k]<=arrived for k in ("signed","registered","active"))]
            if c["grade"]!=grade and not usable:continue
            late=net if arrived>c["due"] else 0
            prices[i]=(net,late,net*c["unit_value"]-late*c["late_charge"]-(0 if grade==c["grade"] else min(usable)))
        bundles=[]
        for size in range(len(prices)+1):
            for combo in combinations(prices,size):
                qty=sum(prices[i][0] for i in combo)
                if qty>c["maximum"]:continue
                val=sum(prices[i][2] for i in combo)+(c["readiness_credit"] if qty>=c["commissioning_min"] else 0)
                reserve=max(0,c["commissioning_min"]-qty)*c["shortfall_reserve"]
                bundles.append((sum(1<<i for i in combo),val,qty,sum(prices[i][1] for i in combo),reserve,combo))
        nxt={}
        for mask,(value,admit,late,seq,rs) in paths.items():
            for bm,v,q,l,res,items in bundles:
                if mask&bm:continue
                key=mask|bm
                order=tuple(c["sequence"] if i in items else prior for i,prior in enumerate(seq))
                candidate=(value+v,admit+q,late+l,order,rs+res)
                prior=nxt.get(key)
                if prior is None or (-candidate[0],-candidate[1],candidate[2],candidate[3])<(-prior[0],-prior[1],prior[2],prior[3]):
                    nxt[key]=candidate
        paths=nxt
    best=min(paths.values(),key=lambda x:(-x[0],-x[1],x[2],x[3]))
    return dict(contract_value_minor=best[0],admitted_ea=best[1],late_ea=best[2],assignment=list(best[3]),delivery_reserve_minor=best[4],
                feasible_consumption_masks=len(paths))
