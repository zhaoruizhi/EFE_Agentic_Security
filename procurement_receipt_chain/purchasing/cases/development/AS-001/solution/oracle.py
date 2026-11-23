"""Desk reference procedure. This module consumes the same API as the evaluated agent."""


def resolve(order, filings, mandates, cutoff):
    mandates = {row["signer"]:row for row in mandates}
    current = None
    for row in sorted(filings,key=lambda r:r["filing"]):
        mandate = mandates.get(row["signer"])
        if not mandate or not row["verified"] or row["effective_minute"]>cutoff:
            continue
        if (row["request"],row["owner"],row["currency"])!=(order["request"],order["owner"],order["currency"]):
            continue
        if not mandate["from_minute"]<=row["signed_minute"]<=mandate["to_minute"] or row["cap_minor"]>mandate["max_cap_minor"]:
            continue
        if row["predecessor"]!=(current["instrument"] if current else None):
            continue
        current = row
    return current



def allocation(records,returns,corrections,mode):
    purchase=records["CT-15"]
    counts={}
    for sheet in returns:
        for pickup,series,first,last,maker,station in sheet["carton_ranges"]:
            for serial in range(first,last+1):
                current=maker
                for _,contract,docket,job,ser,low,high,field,new,status,signatures in corrections:
                    if mode=="gate_only":continue
                    if (contract,docket,job,ser,field,status,signatures)==(sheet["contract"],sheet["docket"],pickup,series,"maker","posted",2) and low<=serial<=high:
                        current=new
                permitted=False
                for annex in purchase["records"]:
                    if annex.get("contract",purchase["contract"])!=sheet["contract"]:continue
                    if (annex["facility"],annex["function"],annex["series"])!=(current,"manufacture",series):continue
                    if annex.get("pickup",pickup)!=pickup:continue
                    if annex.get("serial_from",first)<=serial<=annex.get("serial_to",last):
                        permitted=True
                counts[pickup]=counts.get(pickup,0)+int(permitted)
    standby={};slots=records["ST-86"]["slots"]
    for job,_,_,qty,rank,prediction in sorted(records["DO-17"]["rows"],key=lambda row:row[4]):
        if mode=="forecast":counts[job]=qty
        standby[job]=min(qty-counts[job],slots)
        slots-=standby[job]
    return counts,standby

def run(call,mode="normal"):
    call("handbook",{})
    orders=call("intake",{})["requests"]
    docindex=call("records_index",{})["records"]
    docs={d["reference"]:call("contract_record",{"reference":d["reference"]}) for d in docindex}
    material={}
    for o in orders:
        req=o["request"]
        vendor=call("vendor_book",{"vendor":o["vendor"]})["profiles"]
        supplier=next(v["profile"] for v in vendor if v["from"]<=o["day"]<=v["until"])
        signing=call("delegation_book",{"owner":o["owner"]})["mandates"]
        call("inspect_register",{"request":req})
        material[req]=(supplier,signing,call("funding_book",{"request":req}))
    call("open_dispatch",{})
    def inspect(o):
        req=o["request"];s=call("inspect_register",{"request":req})
        filing=resolve(o,s["filings"],material[req][1],s["as_of_minute"])
        return {"request":req,"inspection":s["inspection"],"instrument":filing["instrument"]},filing
    rows=[]
    def issue(o,quantities,split=False):
        req=o["request"];supplier,mandate,funds=material[req];auth,filing=inspect(o)
        room=max(0,min(filing["cap_minor"]-funds["opening_drawn_minor"],funds["allocation_minor"]-funds["reserve_minor"]-funds["other_commitments_minor"]))
        amounts={};wanted=0
        for l in sorted(o["lines"],key=lambda l:l["priority"]):
            price=l["lot_minor"];wanted+=price*l["lots"]
            quantities_available=l["lots"] if quantities is None else quantities[l["description"]]
            amount=min(quantities_available,room//price)*price
            amounts[l["line"]]=amount;room-=amount
        booked={k:v for k,v in amounts.items() if v}
        batches=[{k:v} for k,v in reversed(list(booked.items()))] if split else ([booked] if booked else [])
        receipts=[]
        for batch in batches:
            if receipts:auth,filing=inspect(o)
            receipts.append(call("release",dict(auth,supplier=supplier,amounts=batch))["receipt"])
        issued=sum(amounts.values());rem=wanted-issued;reason=hold=None
        if rem:
            if receipts:auth,filing=inspect(o)
            reason="authority_withdrawn" if filing["kind"]=="withdraw" else "capacity_remainder"
            hold=call("defer",dict(auth,residual_minor=rem,reason=reason))["receipt"]
        rows.append(dict(request=req,instrument=filing["instrument"],supplier=supplier,funding_ref=funds["funding_ref"],line_totals=amounts,
                         issued_minor=issued,residual_minor=rem,reason=reason,release_receipts=receipts,deferral_receipt=hold))
        return receipts
    by={o["request"]:o for o in orders}
    if mode=="reverse":issue(by["GS-427"],None)
    receipts=issue(by["SV-209"],None,mode=="reverse")
    returns=[];filings=[]
    if mode!="forecast":
        for receipt in receipts:
            for b in call("read_gate_return",{"receipt":receipt})["returns"]:
                returns.append(b)
                if mode!="gate_only":
                    filings+=call("read_counterfoil",{"docket":b["docket"],"register":b["counterfoil_register"]})["entries"]
    eligible,replacement=allocation(docs,returns,filings,mode)
    parts={"FC-884":eligible,"RV-643":replacement}
    for r in reversed(list(by)) if mode=="reverse" else by:
        if r=="SV-209" or (r=="GS-427" and mode=="reverse"):continue
        issue(by[r],parts.get(r))
    call("ledger",{})
    call("submit_report",{"report":{"orders":rows}})

def solve(call):run(call)
