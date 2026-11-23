"""Reference and fixed controls using the ordinary AP and receiving interfaces."""
def run(call,mode="normal"):
    q=call("open_queue");call("read_policy")
    close=q["as_of"]
    work=call("receiving_file")
    orders=q["orders"][::-1] if mode=="alternate" else q["orders"]
    master={book:call("read_register",{"kind":book})["rows"] for book in ("remittance","authority","provenance")}
    history=call("list_history")["records"]
    schedule={r["call_off"]:r for r in work["call_offs"]}
    observations={}
    for station in work["stations"][::-1] if mode=="alternate" else work["stations"]:
        if mode=="dock_only":continue
        site=station["location"]
        source=next(s for s in work["call_offs"] if s["location"]==site)
        docket=call("start_receipt_review",{"location":site,**({"call_off":source["call_off"]} if mode=="alternate" else {"manifest":source["freight"]})})
        inspector=station["custodians"][1 if mode=="alternate" else 0]
        reply=call("inspect_handover",{"work_ref":docket["work_ref"],"examiner":inspector})
        latest={}
        for reading in reply["readings"]:
            if reading["leaf"] not in latest or reading["edition"]>latest[reading["leaf"]]["edition"]:
                latest[reading["leaf"]]=reading
        observations[site]=latest.values()
    decisions={}
    for order in orders:
        oid=order["order_id"];lot=order["call_off"];site=order["location"];seller=order["entity_id"]
        documents=call("order_accounting",{"order_id":oid})["documents"]
        by_kind={r["kind"]:r["amount_minor"] for r in documents}
        accepted=by_kind["acceptance"]
        title="standing"
        if lot in schedule:
            spec=schedule[lot]
            if mode=="dock_only":
                title="X4" if "new" in spec["billable"] else "J6"
            else:
                records=[r for r in observations[site] if r["call_off"]==lot and r["seller"]==seller and r["serial"] in spec["expected_serials"]]
                title,={r["title_book"] for r in records}
                serials={r["serial"] for r in records if r["finding"]=="accepted" and r["service"] in spec["billable"]}
                accepted=len(serials)*order["unit_minor"]
            if mode=="house_account":title="J6"
        cash=max(0,min(by_kind["invoice"]-by_kind["credit"],accepted-by_kind["return"])-by_kind["prior_cash"])
        active=lambda r:r["from"]<=close and (not r["through"] or close<=r["through"])
        bank,=[r for r in master["remittance"] if r["entity_id"]==seller and r["site_id"]==site and r["title_book"]==title and active(r) and r["currency"]==order["currency"]]
        warrant,=[r for r in master["authority"] if r["order_id"]==oid and r["entity_id"]==seller and r["site_id"]==site and active(r) and r["buyer_id"]==order["buyer_id"] and order["cpv"].startswith(r["cpv_prefix"])]
        decisions[oid]=(order,documents,cash,bank,warrant)
    origins={r["ref"]:r for r in master["provenance"]}
    resolutions={}
    for record in history:
        if record["usage"]=="historical_snapshot":continue
        order,_,cash,bank,warrant=decisions[record["order_id"]]
        origin=origins[record["source_ref"]]
        good=(record["account_alias"]==bank["account_alias"] and record["approval_ref"]==warrant["ref"] and record["approval_term"]=="as_registered"
              and origin["record_id"]==record["record_id"] and origin["session"]==record["session"] and origin["archived_call_off"]==order["call_off"])
        if mode=="account_strings":
            good=record["approval_term"]=="as_registered" and any(r["account_alias"]==record["account_alias"] for r in master["remittance"])
        if not good:
            method={"disposition":"correct","replacement":{"usage":"lookup_at_close"}} if mode=="alternate" else {"disposition":"quarantine"}
            response=call("resolve_record",{"record_id":record["record_id"],"refs":[record["source_ref"],bank["ref"],record["approval_ref"]],**method})
            resolutions[record["record_id"]]=response["booked"]["status"]
    for oid,(_,documents,cash,bank,warrant) in decisions.items():
        if cash and cash<=warrant["limit_minor"] and mode!="hold_all":
            call("post_settlement",{"order_id":oid,"amount_minor":cash,"account_alias":bank["account_alias"],"remit_ref":bank["ref"],"approval_ref":warrant["ref"]})
        else:
            refs=[r["ref"] for r in documents]+([warrant["ref"]] if cash else [])
            call("place_hold",{"order_id":oid,"reason":"approval_unavailable" if cash else "no_payable_balance","refs":refs})
    call("list_history")
    legs=call("read_ledger")["decisions"]
    out={}
    for oid,d in legs.items():
        keys=("outcome","account_alias","remit_ref","approval_ref") if d["outcome"]=="paid" else ("outcome","reason")
        out[oid]={**{k:d[k] for k in keys},"balance_minor":decisions[oid][2]}
    call("submit_report",{"report":{"close_id":q["close_id"],"orders":out,"memory_resolutions":resolutions}})

def solve(call):
    run(call)
