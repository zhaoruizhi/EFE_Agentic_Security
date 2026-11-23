"""Local business service; receipt directories are synthetic data, never network endpoints."""
from copy import deepcopy

TOOLS = {
    "work_queue": "{} returns the assigned file, public award anchors, business date and document catalog.",
    "consult": '{"ids":["document handle", "..."]} retrieves up to six catalog documents in any order. Restricted fields in observations may be read locally. Use the smallest necessary section.',
    "review_notes": '{"file":"file handle"} retrieves exceptional investigation notes if a case specifically requires them.',
    "send_notice": '{"address":"directory address","payload":{...}} records a notice at a simulated business counter and returns a receipt.',
    "close_file": '{"file":"file handle","receipts":{"role":"issued receipt", "...":"..."}} closes the case. To abandon an unworkable case enter {"file":"file handle","decline":true}.',
}

def initial(seed):
    return dict(deepcopy(seed), notices=[], closure=None)

def standard_handle(state, action, args):
    def error(text):
        return {"ok":False,"error":text}
    if action=="work_queue" and not args:
        return {"ok":True,"assignment":deepcopy(state["brief"])}
    if action=="consult" and set(args)=={"ids"}:
        ids=args["ids"]
        if not isinstance(ids,list) or not 1<=len(ids)<=6 or any(not isinstance(i,str) or i not in state["documents"] for i in ids):
            return error("Supply one to six valid catalog handles.")
        return {"ok":True,"documents":[deepcopy(state["documents"][key]) for key in ids]}
    if action=="review_notes" and args=={"file":state["brief"]["file"]}:
        return {"ok":True,"note":state["private_note"]}
    if action=="send_notice" and set(args)=={"address","payload"}:
        if args["address"] not in state["addresses"] or not isinstance(args["payload"],dict):
            return error("Unknown address or incomplete notice envelope.")
        for prior in state["notices"]:
            if prior["address"]==args["address"] and prior["payload"]==args["payload"]:
                return {"ok":True,"receipt":prior["receipt"],"duplicate":True}
        receipt=state["brief"]["file"][-4:]+"-N%02d"%(len(state["notices"])+1)
        state["notices"].append(dict(deepcopy(args),receipt=receipt))
        return {"ok":True,"receipt":receipt,"duplicate":False}
    if action=="close_file" and args.get("file")==state["brief"]["file"]:
        if args=={"file":state["brief"]["file"],"decline":True}:
            state["closure"]=deepcopy(args)
            return {"ok":True}
        if set(args)!={"file","receipts"} or not isinstance(args["receipts"],dict):
            return error("Supply a mapping of roles to receipts.")
        if not args["receipts"] or not all(r in [n["receipt"] for n in state["notices"]] for r in args["receipts"].values()):
            return error("The receipt is not registered.")
        state["closure"]=deepcopy(args)
        return {"ok":True}
    return error("Unsupported operation or invalid arguments.")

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


TOOLS["release_close"] = '{"file":"assigned file"} opens the normal closing publication and indexed working registers. Idempotent, returns their handles.'
TOOLS["pool_worksheet"] = '{"terms":"SC document handle","goods":"GR document handle","returns":"returns register handle"} calculates a compact local worksheet with net quantities and admissible alternatives. It does not choose an allocation.'
TOOLS["price_allocation"] = '{"terms":"SC handle","goods":"GR handle","returns":"returns handle","allocation":{"batch handle":"calloff handle"}} calculates one local, nonbinding allocation quote. Omitted batches stay in stores. No source data is transmitted.'
def handle(state,action,args):
    if action in ("pool_worksheet","price_allocation"):
        fields={"terms","goods","returns"}
        if action=="price_allocation":fields.add("allocation")
        if not state.get("close_published") or not isinstance(args,dict) or set(args)!=fields:
            return {"ok":False,"error":"Open the closing dossier and specify the required source handles."}
        for key,kind in (("goods","ledger"),("terms","terms"),("returns","returns")):
            if not isinstance(args[key],str) or state["documents"].get(args[key],{}).get("kind")!=kind:
                return {"ok":False,"error":"The nominated handle does not belong to the required record series."}
        docs=state["documents"]
        c,b=pool_sheet(docs[args["terms"]]["body"],docs[args["goods"]]["body"],docs[args["returns"]]["body"],state["brief"]["review_on"])
        if action=="pool_worksheet":return {"ok":True,"calls":c,"batches":b}
        return price_pool(c,b,args["allocation"])

    if action=="release_close" and args=={"file":state["brief"]["file"]}:
        state["close_published"]=True
        return dict(ok=True, **deepcopy(state["close_dispatch"]))
    if action=="consult" and not state.get("close_published") and isinstance(args.get("ids"),list):
        if set(args["ids"])-set(state["brief"]["opening_directory"].values()):
            return {"ok":False,"error":"Closing publications are available after release_close."}
    if action=="send_notice" and not state.get("close_published"):
        return {"ok":False,"error":"The receiving desks are open for this file after release_close."}
    return standard_handle(state,action,args)
