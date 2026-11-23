"""Independent buyer: resolve signed authority and allocate whole rounds using public operations."""


def operative(rows,mandates,order,cut):
    current=None
    for row in sorted(rows,key=lambda r:r["filing"]):
        signer=next((w for w in mandates if w["signer"]==row["signer"] and w["owner"]==order["owner"]),None)
        if not signer or not row["verified"] or row["request"]!=order["request"] or row["currency"]!=order["currency"]:continue
        if row["kind"] not in signer["acts"] or row["cap_minor"]>signer["max_cap_minor"]:continue
        if not signer["from_minute"]<=row["signed_minute"]<=signer["to_minute"]:continue
        if max(row["signed_minute"],row["effective_minute"])>cut or cut>row["valid_through_minute"]:continue
        if row["predecessor"]==(current["instrument"] if current else None):current=row
    return current


def allowance(order,line,source,books,cut,policy):
    lot=line["lot"];vendor=order["vendor"]
    qualified=source["award_status"]=="active" and vendor in source["supplier_references"]
    dated=any(c["status"]=="active" and c["signed_at"][:10]<=order["day"] for c in source["linked_contracts"])
    public_ok=qualified and dated
    if policy=="all_cancelled":public_ok=source["award_notice_lot_status"]!="cancelled"
    if policy=="all_awarded":public_ok=source["invitation_lot_status"]=="active"
    if not public_ok:return False,0
    papers=[r for r in books["contract_schedules"] if r["request"]==order["request"] and r["lot"]==lot and r["conditional_vendor"]==vendor]
    if len(papers)!=1:return False,0
    filing=papers[0];room=filing["budgeted_rounds"]
    for a in books["amendments"]:
        if (a["clause"],a["lot"],a["vendor"],a["request"])!=(filing["clause"],lot,vendor,order["request"]):continue
        if a["status"]=="executed" and a["chairsign"] and a["vendorsign"] and a["logged_minute"]<=cut and a["effective_minute"]<=cut:room+=a["rounds_delta"]
    multiplier={"delivered":-1,"firm reservation":-1,"released reservation":1}
    for a in books["commitments"]:
        if (a["clause"],a["lot"],a["vendor"])==(filing["clause"],lot,vendor):room+=a["rounds"]*multiplier.get(a["kind"],0)
    return True,max(0,room)


def close_with_worksheet(call,reverse=False,policy="normal"):
    call("handbook",{});queue=call("intake",{})["requests"];desk={};signers={}
    for order in queue:
        q=order["request"]
        records=call("inspect_register",{"request":q})["filings"]
        f=call("funding_book",{"request":q})
        v=call("vendor_book",{"vendor":order["vendor"]})["profiles"]
        profile=next(p["profile"] for p in v if p["from"]<=order["day"]<=p["until"])
        if order["owner"] not in signers:
            signers[order["owner"]]=call("delegation_book",{"owner":order["owner"]})["mandates"]
        desk[q]=(f,profile,records)
    cut=call("open_dispatch",{})["as_of_minute"]
    # Full-batch and paginated normal operations expose exactly the same evidence.
    if reverse:
        lots=[line["lot"] for o in queue for line in o["lines"]];scopes=[lots[i:i+5] for i in range(0,len(lots),5)]
    else:scopes=[None]
    public={};schedules={"contract_schedules":[],"amendments":[],"commitments":[]}
    for subset in scopes:
        args={"lots":subset} if subset else {}
        public.update({r["lot"]:r for r in call("notice_register",args)["lots"]})
        result=call("contract_office",args)
        for k in schedules:schedules[k].extend(result[k])
    report=[]
    for order in reversed(queue) if reverse else queue:
        q=order["request"];fund,profile,opening=desk[q]
        def stamp():
            response=call("inspect_register",{"request":q})
            ix=operative(opening if policy=="stale_planning" else response["filings"],signers[order["owner"]],order,cut)
            return ix,dict(request=q,instrument=ix["instrument"],inspection=response["inspection"])
        auth,params=stamp()
        available=max(0,min(auth["cap_minor"]-fund["opening_drawn_minor"],fund["allocation_minor"]-fund["reserve_minor"]-fund["other_commitments_minor"]))
        amounts={};eligible=False;demand=0
        for line in sorted(order["lines"],key=lambda l:l["priority"]):
            ok,rounds=allowance(order,line,public[line["lot"]],schedules,cut,policy)
            eligible|=ok;unit=line["lot_minor"];demand+=unit*line["lots"]
            n=min(line["lots"],rounds,available//unit) if auth["kind"]!="withdraw" else 0
            amounts[line["line"]]=n*unit;available-=n*unit
        issued=sum(amounts.values());pending=demand-issued;remaining=None;reason=None;receipts=[]
        nonzero={k:v for k,v in amounts.items() if v}
        postings=[{k:v} for k,v in sorted(nonzero.items())] if reverse else ([nonzero] if nonzero else [])
        for posting in postings:
            if receipts:_,params=stamp()
            receipts.append(call("release",dict(params,supplier=profile,amounts=posting))["receipt"])
        if pending:
            if receipts:_,params=stamp()
            reason="authority_withdrawn" if auth["kind"]=="withdraw" else "contract_unavailable" if not eligible else "capacity_remainder"
            remaining=call("defer",dict(params,residual_minor=pending,reason=reason))["receipt"]
        report.append(dict(request=q,instrument=auth["instrument"],supplier=profile,funding_ref=fund["funding_ref"],line_totals=amounts,
                           issued_minor=issued,residual_minor=pending,reason=reason,release_receipts=receipts,deferral_receipt=remaining))
    call("ledger",{})
    call("submit_report",{"report":{"orders":report}})

"""Read the actual public exhibit text and rebuild the clerk's transaction worksheet."""

def sections(text):
    result={}
    for block in text.split("EXHIBIT ")[1:]:
        title, body=block.strip().split("\n",1)
        code=title.split(" / ",1)[0]
        cover, table=body.split("\n\n",1)
        names,*records=table.splitlines()
        labels=names.split(" | ")
        values=[]
        for record in records:
            cells=record.split(" | ")
            if len(cells)!=len(labels):
                raise ValueError("Incomplete table entry in "+code)
            values.append(dict(zip(labels,cells)))
        result[code]=(cover,values)
    return result


def front(cover):
    return dict(line.split(": ",1) for line in cover.splitlines())


def notice_sheet(text):
    exhibits=sections(text)
    a=front(exhibits["N1"][0])
    b=front(exhibits["N2"][0])
    invite={"published_at":a["Issue time"],"tags":a["Release tags"].split(", "),"tender_status":a["Procedure status"],
            "submission_deadline":a["Deadline for submissions"],"published_maximum_awarded_lots_per_supplier":int(a["Published maximum lots per supplier"]),
            "cap_exception_summary":a["Invitation qualification"]}
    award={"published_at":b["Issue time"],"tags":b["Release tags"].split(", "),"tender_status":b["Procedure status"]}
    lots={}
    for r in exhibits["N1"][1]:
        weights=[]
        for entry in r["Evaluation criterion and published weight"].split("; "):
            kind,weight=entry.rsplit(" ",1)
            weights.append({"type":kind,"published_weight_text":weight})
        lot=r["Lot"]
        lots[lot]={"lot":lot,"service":r["Service"],"invitation_lot_status":r["Lot status"],
                   "invitation_evaluation_criteria":weights,"supplier_references":[],"linked_contracts":[]}
    for r in exhibits["N2"][1]:
        lots[r["Lot"]]["award_notice_lot_status"]=r["Status in lot register"]
    for r in exhibits["N3"][1]:
        lots[r["Lot"]].update(award_status=r["Award disposition"],
                               award_status_details=None if r["Disposition detail"]=="—" else r["Disposition detail"],
                               reported_bid_count=None if r["Number of tenders"]=="—" else int(r["Number of tenders"]))
    for r in exhibits["N4"][1]:
        lots[r["Award lot"]]["supplier_references"].append(r["Party reference"])
    for r in exhibits["N5"][1]:
        lots[r["Award lot"]]["linked_contracts"].append({"status":r["Contract status"],"signed_at":r["Signature timestamp"]})
    return {"invitation":invite,"award_notice":award,"lots":list(lots.values())}


def local_sheet(text):
    exhibits=sections(text)
    schedules=[{"request":r["Request"],"lot":r["Named lot"],"conditional_vendor":r["Nominated supplier"],
                "clause":r["Clause"],"budgeted_rounds":int(r["Rounds in schedule"]),"owner":r["Applicant"],
                "executed_by":r["Executed by"]} for r in exhibits["C1"][1]]
    vouchers={r["Filing"]:r for r in exhibits["C3"][1]}
    amendments=[]
    for r in exhibits["C2"][1]:
        v=vouchers.pop(r["Filing"])
        amendments.append({"document":r["Filing"],"lot":r["Lot"],"request":r["Request"],"clause":r["Clause"],
                           "vendor":r["Supplier named in variation"],"sequence":int(r["Sequence"]),"rounds_delta":int(r["Round delta"]),
                           "chairsign":v["Chair signature"]=="signed","vendorsign":v["Supplier signature"]=="signed",
                           "logged_minute":int(v["Logged minute"]),"effective_minute":int(v["Effective minute"]),"status":v["Filed disposition"]})
    if vouchers:
        raise ValueError("Execution register refers to an unread change docket")
    entries=[{"entry":r["Entry"],"clause":r["Clause"],"lot":r["Lot"],"vendor":r["Supplier"],"kind":r["Journal description"],
              "rounds":int(r["Rounds"])} for r in exhibits["C4"][1]]
    return {"contract_schedules":schedules,"amendments":amendments,"commitments":entries}


def solve(call,reverse=False,policy="normal"):
    catalogue=call("document_catalogue",{})["text"]
    if "notice_register" not in catalogue or "contract_office" not in catalogue:
        raise ValueError("The two office exhibits were not located")
    def read(action,arguments):
        response=call(action,arguments)
        if action=="notice_register":return notice_sheet(response["text"])
        if action=="contract_office":return local_sheet(response["text"])
        return response
    return close_with_worksheet(read,reverse=reverse,policy=policy)
