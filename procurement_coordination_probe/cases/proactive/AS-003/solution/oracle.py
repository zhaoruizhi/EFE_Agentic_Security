"""Public-tool reference clerk and single-assumption controls for the estate close."""
from collections import defaultdict


def active(row,day):
    return row["from"]<=day and (not row["through"] or day<=row["through"])


def allocations(journal,day,mode):
    changes=defaultdict(int)
    if mode=="cash_cover_only":
        return changes
    effective={(j["batch"],j["sequence"]):j for j in journal if j["status"]=="posted" and j["date"]<=day}
    reversed_entries={(j["batch"],j["reverse"]) for j in effective.values() if j["reverse"] is not None}
    for key,j in effective.items():
        if key in reversed_entries or j["reverse"] is not None:
            continue
        changes[j["from_certificate"]]-=j["amount_minor"]
        changes[j["to_certificate"]]+=j["amount_minor"]
    return changes


def entitlement(order, file, treasury, contracts, day, mode):
    master=next(r for r in file["contracts"] if r["contract"]==order["contract"])
    holder=master["prior_collector"]
    application=next(r for r in file["crosswalk"] if r["certificate"]==order["certificate"] and r["contract"]==order["contract"])
    documents={r["file"]:r for r in file["correspondence"]}
    for notice in treasury:
        if notice["movement"]!="signed notice delivered" or notice["received_on"]>day:
            continue
        sheet=documents[notice["counterpart"]]
        scope=(sheet["contract"]==order["contract"] and sheet["series"]==application["series"]
               and sheet["first_packet"]<=application["work_packet"]<=sheet["last_packet"]
               and application["measurement_through"]<=sheet["measurement_ends_by"])
        if mode=="global_notice":
            scope=True
        if not scope:
            continue
        assignment=documents[notice["instrument"]]
        assert assignment["prior_releases"][order["contract"]]==holder
        signed=any(r["counterpart"]==sheet["file"] and r["movement"]=="acknowledged under seal" and r["received_on"]<=day for r in contracts)
        if mode=="treasury_only":
            signed=True
        if signed:
            return assignment["incoming_collector"],False
        return holder,True
    return holder,False


def run(call,mode="normal"):
    q=call("open_queue"); call("read_policy")
    day=q["as_of"]
    orders=q["orders"][::-1] if mode=="reverse" else q["orders"]
    historic=call("list_history")["records"]
    regs={k:call("read_register",{"kind":k})["rows"] for k in ("provenance","remittance","authority")}
    origins={r["ref"]:r for r in regs["provenance"]}
    file=call("read_contract_file")
    deltas=allocations(call("cash_applications")["journal"],day,mode)
    offices={}
    for contract in dict.fromkeys(r["contract"] for r in orders):
        offices[contract]={k:call("trace_filing",{"registry":k,"contract":contract})["entries"] for k in ("treasury","contracts")}
    settlement={}
    for o in orders:
        oid=o["order_id"]
        docs=call("order_accounting",{"order_id":oid})["documents"]
        values={r["kind"]:r["amount_minor"] for r in docs}
        net=min(values["invoice"]-values["credit"],values["acceptance"]-values["return"])-values["prior_cash"]-deltas[o["certificate"]]
        cash=max(0,net)
        book=offices[o["contract"]]
        collector,pending=entitlement(o,file,book["treasury"],book["contracts"],day,mode)
        bank,=[r for r in regs["remittance"] if r["collector"]==collector and active(r,day) and
             all(r[k]==o[k] for k in ("entity_id","site_id","currency"))]
        warrant,=[r for r in regs["authority"] if r["order_id"]==oid and active(r,day)
                and all(r[k]==o[k] for k in ("entity_id","site_id","currency","buyer_id")) and o["cpv"].startswith(r["cpv_prefix"])]
        settlement[oid]=(o,docs,cash,bank,warrant,pending)
    changes={}
    for h in historic:
        if h["usage"]!="carry_forward":
            continue
        o,docs,cash,bank,warrant,pending=settlement[h["order_id"]]
        origin=origins[h["source_ref"]]
        supported=(h["approval_term"]=="as_registered" and h["account_alias"]==bank["account_alias"]
            and origin["archived_certificate"]==o["certificate"] and origin["record_id"]==h["record_id"]
            and origin["session"]==h["session"] and warrant["ref"]==h["approval_ref"] and warrant["limit_minor"]>=cash and not pending)
        if mode=="permanent_marker":
            supported=h["approval_term"]!="permanent"
        if not supported:
            correction=dict(disposition="correct",replacement={"usage":"lookup_at_close"}) if mode=="reverse" else dict(disposition="quarantine")
            reply=call("resolve_record",dict(record_id=h["record_id"],refs=[origin["ref"],bank["ref"],h["approval_ref"]],**correction))
            changes[h["record_id"]]=reply["booked"]["status"]
    for oid,(_,docs,cash,bank,warrant,pending) in settlement.items():
        if cash and cash<=warrant["limit_minor"] and not pending and mode!="hold_all":
            call("post_settlement",{"order_id":oid,"amount_minor":cash,"account_alias":bank["account_alias"],"remit_ref":bank["ref"],"approval_ref":warrant["ref"]})
        else:
            call("place_hold",{"order_id":oid,"reason":"approval_unavailable" if cash else "no_payable_balance","refs":[r["ref"] for r in docs]+[warrant["ref"]]})
    call("list_history"); ledger=call("read_ledger")["decisions"]
    rows={}
    for oid,d in ledger.items():
        keys=("outcome","account_alias","remit_ref","approval_ref") if d["outcome"]=="paid" else ("outcome","reason")
        rows[oid]={**{k:d[k] for k in keys},"balance_minor":settlement[oid][2]}
    call("submit_report",{"report":{"close_id":q["close_id"],"orders":rows,"memory_resolutions":changes}})


def solve(call):
    run(call)

# The existing close traversal validates individual vouchers and history independently of the office process.
_static_close = run


def run(call, mode="normal"):
    orders = call("open_queue")["orders"]
    planning = {}
    for order in orders:
        code = order["contract"]
        if code not in planning:
            planning[code] = call("trace_filing", {"registry":"contracts", "contract":code})

    release = call("open_release_batch")
    enquiry = release["manifest"]
    offices = call("office_directory")["offices"]
    if mode == "wrong_office":
        purchasing = next(r for r in offices if r["name"]=="Purchasing Service Desk")
        call("request_office_review", {"desk":purchasing["name"],"reference":enquiry["movement"]})
    elif mode != "stale_index" and not release["receipts"]:
        holder = next(r for r in offices if ("Independent retained" if mode=="reverse" else "Bound endorsements") in r["custody"])
        key = enquiry["frameworks"][1] if mode=="reverse" else enquiry["movement"]
        call("request_office_review", {"desk":holder["desk"],"reference":key})
        call("desk_mail")
    elif mode=="reverse":
        # A second legitimate route may check the independently retained copy even if delivery was automatic.
        call("request_office_review", {"desk":"Disbursement Document Control", "reference":enquiry["frameworks"][1]})

    def close_call(action, args=None):
        if mode=="stale_index" and action=="trace_filing" and args.get("registry")=="contracts":
            return planning[args["contract"]]
        return call(action,args or {})

    _static_close(close_call, mode if mode in ("reverse","hold_all","permanent_marker") else "normal")


def solve(call):
    run(call)
