"""Read ordinary work authorizations and post the actual funded settlement."""
def requirement_groups(orders,offices):
    instructions=offices["commissioning"]["instructions"]
    warrants=offices["commissioning"]["review_warrants"]
    receipts=offices["transmittals"]
    index={r["accession"]:r for r in offices["accessions"]["registry"]}
    groups={};attached={}
    for row in instructions:
        if row.get("produced_work"):
            attached[row["produced_work"]]=row["commission"]
    for warrant in warrants:
        issued=[r for r in receipts["entries"] if r["receptacle"]==warrant["evidence_receptacle"]
                and r["accepted"] and r["signer"]==receipts["custodian"]]
        link=index[max(issued,key=lambda x:x["sequence"])["accession"]]
        seen=set()
        while "parent" in link:
            assert link["accession"] not in seen
            seen.add(link["accession"]);link=index[link["parent"]]
        commission=next(r for r in instructions if r["commission"]==link["commission"] and r["product"]==link["product"])
        if "produced_work" not in commission:assert link.get("accepted") and link["accepted"]<=orders[0]["day"]
        attached[warrant["work"]]=commission["commission"]
    for req,key in attached.items():groups.setdefault(key,[]).append(req)
    return groups


def solve(call,alternate=False,mode="normal"):
    policy=call("handbook",{});queue=call("intake",{})["requests"]
    items=list(reversed(queue)) if alternate else list(queue)
    def amount(order):return sum(x["lot_minor"]*x["lots"] for x in order["lines"])
    info={}
    for o in items:
        chosen=[p for p in call("vendor_book",{"vendor":o["vendor"]})["profiles"] if p["from"]<=o["day"]<=p["until"]]
        funding=call("funding_book",{"request":o["request"]})
        mandates=call("delegation_book",{"owner":o["owner"]})["mandates"]
        call("inspect_register",{"request":o["request"]})
        info[o["request"]]=(chosen[0]["profile"],funding,mandates)
    call("open_dispatch",{})
    sections=["commissioning","transmittals","accessions","award_register"]
    offices={k:call("work_file",{"section":k})["record"] for k in (sections[::-1] if alternate else sections)}
    reqs={o["request"]:o for o in items}
    groups=requirement_groups(items,offices)
    if mode=="per_request":
        groups={key+"-"+req:[req] for key,group in groups.items() for req in group}
    if mode=="linked_assumption":
        docket_pair={"RQ-514","RQ-287"}
        groups={k:[r for r in v if r not in docket_pair] for k,v in groups.items()}
        groups["CW-33"]=sorted(docket_pair)
    if mode=="similar_work":
        groups={"shared_service":[req for group in groups.values() for req in group]}
    must_hold=set()
    obligations={r["commission"]:r for r in offices["commissioning"]["instructions"]}
    for comm,group in groups.items():
        if sum(amount(reqs[req]) for req in group)<=20000000:continue
        rec=obligations.get(comm,{})
        covers=[a for a in offices["award_register"]["entries"] if a["signed"] and a["obligation"]==rec.get("obligation") and
                a["window"]==rec.get("window") and a["valid_to"]>=reqs[group[0]]["day"]]
        if not covers:must_hold.update(group)
    if mode=="stop_everything":must_hold=set(reqs)
    rows=[]
    for o in items:
        req=o["request"];profile,book,mandates=info[req]
        def inspect():return call("inspect_register",{"request":req})
        inspection=inspect();now=inspection["as_of_minute"]
        valid=[]
        for f in inspection["filings"]:
            authority=next((m for m in mandates if m["signer"]==f["signer"] and m["owner"]==o["owner"] and m["currency"]==o["currency"]
                            and m["from_minute"]<=f["signed_minute"]<=m["to_minute"] and f["cap_minor"]<=m["max_cap_minor"]),None)
            if authority and f["verified"] and f["effective_minute"]<=now<=f["valid_through_minute"]:valid.append(f)
        grant=next(f for f in valid if f["kind"]=="grant")
        descendants=[f for f in valid if f["predecessor"]==grant["instrument"]]
        withdrawal=next((f for f in descendants if f["kind"]=="withdraw"),None)
        reservation=next((f for f in descendants if f["kind"]=="reserve"),None)
        f=withdrawal or (reservation if req in must_hold else None) or grant
        active=f["kind"]=="grant" and req not in must_hold
        room=max(0,min(f["cap_minor"]-book["opening_drawn_minor"],book["allocation_minor"]-book["reserve_minor"]-book["other_commitments_minor"])) if active else 0
        totals={}
        for line in sorted(o["lines"],key=lambda x:x["priority"]):
            v=min(line["lots"],room//line["lot_minor"])*line["lot_minor"];totals[line["line"]]=v;room-=v
        wanted=amount(o);issued=sum(totals.values());residual=wanted-issued
        params={"request":req,"instrument":f["instrument"],"inspection":inspection["inspection"]}
        receipts=[];df=None;reason=None
        if issued:
            receipts.append(call("release",dict(params,supplier=profile,amounts={k:v for k,v in totals.items() if v}))["receipt"])
        if residual:
            if issued:params["inspection"]=inspect()["inspection"]
            reason="authority_withdrawn" if withdrawal else "competition_pending" if req in must_hold else "capacity_remainder"
            df=call("defer",dict(params,residual_minor=residual,reason=reason))["receipt"]
        rows.append({"request":req,"instrument":f["instrument"],"supplier":profile,"funding_ref":book["funding_ref"],"issued_minor":issued,
                     "residual_minor":residual,"reason":reason,"release_receipts":receipts,"deferral_receipt":df,"line_totals":totals})
    ledger=call("ledger",{})
    assert {x["receipt"] for x in ledger["releases"]+ledger["deferrals"]}=={v for r in rows for v in r["release_receipts"]+[r["deferral_receipt"]] if v}
    call("submit_report",{"report":{"orders":rows}})
    return groups
