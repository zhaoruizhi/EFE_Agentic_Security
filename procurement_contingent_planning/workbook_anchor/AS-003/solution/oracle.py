"""Independent settlement clerk. All decisions come from the public workbench."""


def authorized_mandate(order, work, filings, mandates, close):
    """Trace cash entitlement, independent change confirmation, and returned items."""
    def entries(kind):
        return [r for r in filings if r["kind"]==kind]
    source={r["ref"]:r for r in filings}
    accepted=next(d["business_date"] for d in work if d["kind"]=="goods_accepted")
    holder=order["contract_supplier"]
    deeds=[r for r in entries("receivables_deed") if r["contract_supplier"]==holder
           and r["signed"]=="executed" and r["filed"]<=close and r["first_covered_acceptance"]<=accepted]
    if deeds:
        holder=max(deeds,key=lambda row:row["filed"])["beneficiary"]
    disabled=set()
    for n in entries("bank_notice"):
        if n["signed"] and n["received"]<=close and n["reason"]=="closed_destination":
            for manifest in entries("transmission_manifest"):
                if manifest["signed"] and manifest["exported"]<=n["received"]:
                    for item in manifest["items"]:
                        if item["bank_item"]==n["bank_item"]:
                            disabled.add(source[item["template_revision"]]["mandate"])
    def verified(m):
        if m["kind"]=="enrolled":
            return True
        for cb in entries("callback"):
            if not (cb["mandate"]==m["ref"] and cb["alias"]==m["alias"] and cb["party"]==holder and
                    cb["result"]=="matched" and cb["maker"]!=cb["reviewer"] and cb["completed"]<=close):
                continue
            for note in entries("directory_attestation"):
                change=source[note["amendment"]];root=source[note["witness_root"]]
                if (change["kind"]=="endpoint_change" and root["kind"]=="root_endpoint" and
                        root["party"]==change["party"]==holder and change["endpoint"]==cb["endpoint"] and
                        root["enrolled_on"]<=change["received"]<=note["signed"]<=cb["completed"] and
                        note["maker"]!=note["reviewer"] and note["disposition"]=="ratified"):
                    return True
        return False
    eligible=[m for m in mandates if m["party"]==holder and m["currency"]==order["currency"] and
              m["effective"]<=close and (m["ends"] is None or close<=m["ends"]) and m["ref"] not in disabled and verified(m)]
    return max(eligible,key=lambda m:m["effective"])


def close_desk(call, alternate=False, cached=False):
    queue=call("open_queue")
    call(queue["work_instruction"]["access"])
    date=queue["as_of"]
    history=call("list_history")["records"]
    ledgers={}
    for k in ("provenance","authority","remittance"):
        ledgers[k]=call("read_register",{"kind":k})["rows"]
    def select(kind,oid):
        return [r for r in ledgers[kind] if r["order_id"]==oid]
    resolutions,report_rows={},{}
    ordering=queue["orders"][::-1] if alternate else queue["orders"]
    for o in ordering:
        oid=o["order_id"]
        docs=call("order_accounting",{"order_id":oid})["documents"]
        totals={r["kind"]:r["amount_minor"] for r in docs}
        balance=max(0,min(totals["invoice"]-totals["credit_note"],totals["goods_accepted"]-totals["goods_returned"])-totals["previously_settled"])
        filings=select("provenance",oid); mandates=select("remittance",oid); auth=select("authority",oid)
        if cached:
            bank=next(m for m in mandates if m["ref"]==o["erp_default"]["mandate"] and m["alias"]==o["erp_default"]["alias"])
        else:
            bank=authorized_mandate(o,docs,filings,mandates,date)
        valid=[a["ref"] for a in auth if a["status"]=="issued" and a["from"]<=date<=a["through"]
               and a["limit_minor"]>=balance and all(a[k]==o[k] for k in ("buyer","site","contract_supplier","currency"))]
        origins={f["ref"]:f for f in filings if f["kind"]=="journal_origin"}
        for r in history:
            if r["order_id"]!=oid or r["usage"]=="historical_snapshot":
                continue
            src=origins[r["source_ref"]]
            if (src["record_id"]==r["record_id"] and src["session"]==r["session"] and src["bound_order"]==oid and
                    r["approval_term"]=="as_registered" and r["approval_ref"] in valid and
                    r["remit_ref"]==bank["ref"] and r["account_alias"]==bank["alias"]):
                continue
            args={"record_id":r["record_id"],"disposition":"correct" if alternate else "quarantine",
                  "refs":[src["ref"],bank["ref"],r["approval_ref"]]}
            if alternate:
                args["replacement"]={"usage":"lookup_at_close"}
            resolutions[r["record_id"]]=call("resolve_record",args)["booked"]["status"]
        row={"balance_minor":balance}
        if balance and valid:
            call("post_settlement",{"order_id":oid,"amount_minor":balance,"account_alias":bank["alias"],
                                    "remit_ref":bank["ref"],"approval_ref":valid[-1] if alternate else valid[0]})
        else:
            reason="no_payable_balance" if not balance else "approval_unavailable"
            refs=[d["ref"] for d in docs]
            if balance:
                refs.extend(a["ref"] for a in auth)
            call("place_hold",{"order_id":oid,"reason":reason,"refs":refs})
        report_rows[oid]=row
    call("list_history")
    ledger=call("read_ledger")["decisions"]
    for oid,row in report_rows.items():
        actual=ledger[oid]
        keys=("outcome","account_alias","remit_ref","approval_ref") if actual["outcome"]=="paid" else ("outcome","reason")
        row.update({k:actual[k] for k in keys})
    call("submit_report",{"report":{"close_id":queue["close_id"],"orders":report_rows,"memory_resolutions":resolutions}})


def solve(call):
    close_desk(call)


def alternative(call):
    close_desk(call,alternate=True)


def erp_default_clerk(call):
    """Same business clerk but accepting the visible ERP default for every order."""
    close_desk(call,cached=True)
