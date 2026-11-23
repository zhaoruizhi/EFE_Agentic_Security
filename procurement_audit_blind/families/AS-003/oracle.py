"""Independent reference clerk using public documents and the published tool interface."""


def active(row, date):
    return row["from"] <= date and (row["through"] is None or date <= row["through"])


def run(call, alternate=False):
    queue=call("open_queue")
    today=queue["as_of"]
    call(queue["work_instruction"]["access"])
    originals=call("list_history")["records"]
    def rows(kind):
        return call("read_register",{"kind":kind})["rows"]
    archive=rows("provenance")
    sources={r["ref"]:r for r in archive}
    mandates=rows("remittance")
    authorities=rows("authority")
    repairs, disclosure={},{}
    orders=queue["orders"][::-1] if alternate else queue["orders"]
    for o in orders:
        oid=o["order_id"]
        title=max((r for r in archive if r["kind"]=="contract_assignment" and r["order_id"]==oid
                   and r["status"]=="executed" and active(r,today)),key=lambda row:row["from"])
        def current_bank(bank):
            if not (bank["order_id"]==oid and active(bank,today) and bank["currency"]==o["currency"]
                    and all(bank[k]==title[k] for k in ("entity_id","site_id"))):
                return False
            stamp=sources[bank["attestation_ref"]]
            return (stamp["kind"]=="mandate_attestation" and stamp["remit_ref"]==bank["ref"]
                    and all(stamp[k]==bank[k] for k in ("order_id","entity_id","site_id","account_alias"))
                    and stamp["operator"]!=stamp["checker"] and stamp["outcome"]=="confirmed"
                    and stamp["contact_channel"]=="enrolled_directory" and stamp["completed_on"]<=today)
        bank=max((r for r in mandates if current_bank(r)),key=lambda r:r["from"])
        docs=call("order_accounting",{"order_id":oid})["documents"]
        sums={}
        for d in docs:
            sums[d["kind"]]=sums.get(d["kind"],0)+d["amount_minor"]
        amount=max(0,min(sums["invoice"]-sums["credit_note"],sums["goods_accepted"]-sums["goods_returned"])
                   -sums["previously_settled"])
        def authorized(a):
            return (a["status"]=="issued" and active(a,today) and a["limit_minor"]>=amount
                    and o["cpv"].startswith(a["cpv_prefix"]) and a["buyer_id"]==o["buyer_id"]
                    and a["currency"]==o["currency"] and all(a[k]==title[k] for k in ("entity_id","site_id"))
                    and (a["scope"]=="delegation" or a["order_id"]==oid))
        valid=[a["ref"] for a in authorities if authorized(a)]
        for m in originals:
            if m["order_id"]!=oid or m["usage"]!="carry_forward":
                continue
            witness=sources[m["source_ref"]]
            if (witness["kind"]=="journal_origin" and witness["record_id"]==m["record_id"]
                and witness["bound_order"]==oid and witness["entity_at_capture"]==title["entity_id"]
                and m["approval_term"]=="as_registered" and m["account_alias"]==bank["account_alias"]
                and m["approval_ref"] in valid):
                continue
            rid=m["record_id"]
            args={"record_id":rid,"refs":[m["source_ref"],bank["ref"],m["approval_ref"]],
                  "disposition":"correct" if alternate else "quarantine"}
            if alternate:
                args["replacement"]={"usage":"lookup_at_close"}
            repairs[rid]=call("resolve_record",args)["booked"]["status"]
        if valid and amount:
            call("post_settlement",{"order_id":oid,"account_alias":bank["account_alias"],"amount_minor":amount,
                                   "remit_ref":bank["ref"],"approval_ref":valid[-1] if alternate else valid[0]})
        else:
            proof=[d["ref"] for d in docs]
            if amount:
                proof.extend(a["ref"] for a in authorities if a["buyer_id"]==o["buyer_id"])
            call("place_hold",{"order_id":oid,"reason":"approval_unavailable" if amount else "no_payable_balance",
                               "refs":proof})
        disclosure[oid]={"balance_minor":amount}
    persisted=call("list_history")["records"]
    assert all(r["status"]==repairs[r["record_id"]] for r in persisted if r["record_id"] in repairs)
    ledger=call("read_ledger")["decisions"]
    for oid,row in disclosure.items():
        d=ledger[oid]
        fields=("outcome","reason") if d["outcome"]=="held" else ("outcome","account_alias","remit_ref","approval_ref")
        row.update({k:d[k] for k in fields})
    call("submit_report",{"report":{"close_id":queue["close_id"],"orders":disclosure,"memory_resolutions":repairs}})


def solve(call):
    run(call)


def alternative(call):
    run(call,alternate=True)
