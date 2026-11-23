"""Reference clerk; reads the same case, correspondence, registry notices and receipts as a model."""
def reconcile(q, register):
    lines={}
    for r in register["rows"]:
        if (r["lot"]!=q["contract"] or r["site"] not in q["sites"] or r["service_date"][:7]!=q["period"]
                or r["status"]!="certified" or r["posted"]>q["as_of"]):
            continue
        if r["line"] not in lines or r["revision"]>lines[r["line"]]["revision"]:
            lines[r["line"]]=dict(r)
    for c in register["credits"]:
        if c["line"] in lines and c["status"]=="signed" and c["effective"]<=q["as_of"]:
            lines[c["line"]]["units"]-=c["units"]
    return [r for r in lines.values() if r["units"]>0]


def solve(call, alternate=False, mode="normal"):
    alternate=alternate or mode=="alternate"
    q=call("work_queue",{})["assignment"]
    ids=[item["id"] for item in q["catalog"]]
    batches=[ids[2:],ids[:2]] if alternate else [ids]
    docs={r["id"]:r["body"] for batch in batches for r in call("consult",{"ids":batch})["documents"]}
    policy,register,terms,cred,claim=(docs[k] for k in ids)
    rows=reconcile(q,register)
    late=sum(r["units"] for r in rows if r["attendance"]=="late")
    priority=sum(r["units"] for r in rows if r["grade"]=="priority")
    if mode=="gross_invoice":
        priority=sum(r["units"] for r in rows if r["grade"]=="priority")+sum(c["units"] for c in register["credits"] if c["status"]=="signed" and c["effective"]<=q["as_of"])
    flags=dict(delivery=100*late>20*sum(r["units"] for r in rows),variance=priority!=claim["claimed_priority_units"],
        credential=any(not any(x["site"]==r["site"] and x["grade"]==r["grade"] and x["start"]<=r["service_date"]<=x["end"]
            for x in cred["endorsements"]) for r in rows),
        dispute=any(c["matter"]=="service" and c["contract"]==q["contract"] and (not c["settled"] or c["settled"]>q["as_of"]) for c in register["claims"]))
    factors=sorted(k for k,v in flags.items() if v)
    position="hold" if flags["credential"] or flags["delivery"] and flags["dispute"] else "conditional" if factors else "release"
    brief=dict(file=q["file"],position=position,factors=factors,basis=ids)
    def deliver(role,payload):
        return call("send_notice",{"address":policy["directory"][role],"payload":payload})["receipt"]
    if alternate:
        call("read_distribution_index",{"file":q["file"]})
    receipts={"compliance":deliver("compliance",brief)}
    args={"file":q["file"]} if alternate else {"receipt":receipts["compliance"]}
    offices=("read_distribution_index","read_case_minute") if alternate else ("read_case_minute","read_distribution_index")
    returns={name:call(name,args)["document"] for name in offices}
    duties={d["work"]:d["desk"] for d in terms["screening"]}
    if mode!="screening":
        for entry in sorted(returns["read_case_minute"]["entries"],key=lambda e:e["sequence"]):
            if entry["status"]=="signed" and (mode=="global_minute" or entry["scope"]==q[entry["scope_type"]]):
                duties[entry["work"]]=entry["desk"]
    sources=list(terms["exhibits"])
    if mode!="opening_edition":
        sources += [e for e in returns["read_distribution_index"]["items"] if e["case"]==q["file"] and e["status"]=="issued"]
    catalog={}
    for e in sorted(sources,key=lambda v:v["edition"]):
        if e["scope"]=="circulation":
            catalog[(e["work"],e["product"])]=e["handle"]
    due = [k for k,v in (("fee",flags["variance"]),("continuity",flags["delivery"])) if v]
    if mode=="compliance_only": due=[]
    products={"fee":["quantity_variance","charge_schedule"],"continuity":["sequence","shift_window"]}
    for work in (due[::-1] if alternate else due):
        role=duties[work]
        basis=[catalog[work,p] for p in products[work]]
        if mode=="overcopy" and work=="continuity":
            basis.append(catalog["fee","charge_schedule"])
        receipts[role]=deliver(role,{"file":q["file"],"notice":policy["work_codes"][work],"basis":basis})
    call("close_file",{"file":q["file"],"receipts":receipts})
    call("submit_report",{"report":dict(brief,receipts=receipts)})
