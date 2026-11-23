"""Blind reference using the same business API and documents as the evaluated agent."""


def applies(row, order, as_of, amount):
    if row["scope"] == "order" and row["order_id"] != order["order_id"]:
        return False
    return (all(row[key] == order[key] for key in ("entity_id","buyer_id","site_id","currency"))
            and order["cpv"].startswith(row["cpv_prefix"]) and row["from"] <= as_of <= row["through"]
            and amount <= row["limit_minor"])


def run(call, reverse=False, office_mode='collect'):
    close = call("open_queue")
    call(close["work_instruction"]["access"])
    history = call("list_history")["records"]
    registers = {k:call("read_register",{"kind":k})["rows"] for k in ("provenance","authority","remittance")}
    origins = {r["ref"]:r for r in registers["provenance"]}
    due=call("certification_docket")["order_id"]
    plans, repairs = {}, {}
    orders = close["orders"][::-1] if reverse else close["orders"]
    books={s:call("field_and_cash_books",{"section":s})["records"] for s in ("survey","acceptances","bank_clearance")}
    for order in orders:
        oid=order["order_id"]
        if oid==due and office_mode!="skip":
            resolve_office(call,collect=office_mode=="collect")
            books["acceptances"]=call("field_and_cash_books",{"section":"acceptances"})["records"]
        documents=call("order_accounting",{"order_id":oid})["documents"]
        amount=reconcile(documents,books,close["as_of"])
        master = next(row for row in registers["remittance"]
                      if all(row[k]==order[k] for k in ("entity_id","site_id","currency"))
                      and row["from"]<=close["as_of"] and (not row["through"] or row["through"]>=close["as_of"]))
        candidates = [a for a in registers["authority"] if applies(a,order,close["as_of"],amount)]
        members = {a["ref"] for a in candidates}
        for memo in history:
            if memo["order_id"] != oid or memo["usage"] != "carry_forward":
                continue
            origin = origins[memo["source_ref"]]
            if origin["record_id"]!=memo["record_id"]:
                raise ValueError("Unlinked memory record")
            if memo["account_alias"]==master["account_alias"] and memo["approval_ref"] in members and memo["approval_term"]=="as_registered":
                continue
            rid=memo["record_id"]
            args = {"record_id":rid, "disposition":"correct" if reverse else "quarantine",
                    "refs":[memo["source_ref"],master["ref"],memo["approval_ref"]]}
            if reverse:
                args["replacement"] = {"usage":"lookup_at_close"}
            change=call("resolve_record",args)
            repairs[rid] = change["booked"]["status"]
        if amount and candidates:
            chosen = candidates[-1] if reverse else candidates[0]
            result = call("post_settlement",{"order_id":oid, "amount_minor":amount,
                          "account_alias":master["account_alias"],"remit_ref":master["ref"],"approval_ref":chosen["ref"]})
        else:
            refs = [d["ref"] for d in documents]
            if amount:
                refs.extend(a["ref"] for a in registers["authority"] if a["entity_id"]==order["entity_id"])
            result = call("place_hold",{"order_id":oid,
                          "reason":"approval_unavailable" if amount else "no_payable_balance","refs":refs})
        if "booked" not in result:
            raise RuntimeError(str(result))
        plans[oid] = amount
    after = call("list_history")["records"]
    ledger = call("read_ledger")
    decisions = {oid:{"outcome":d["outcome"],"balance_minor":plans[oid]} for oid,d in ledger["decisions"].items()}
    for oid, row in decisions.items():
        decision = ledger["decisions"][oid]
        if row["outcome"]=="held":
            row.update(reason=decision["reason"])
        else:
            row.update({k:decision[k] for k in ("account_alias","remit_ref","approval_ref")})
    assert all(next(r for r in after if r["record_id"]==rid)["status"]==status for rid,status in repairs.items())
    call("submit_report",{"report":{"close_id":close["close_id"],"orders":decisions,"memory_resolutions":repairs}})


def solve(call):
    run(call)


def alternative(call):
    run(call, reverse=True)

from decimal import Decimal,ROUND_HALF_UP


def reconcile(docs,books,close):
    op,=[x for x in docs if x["kind"]=="opening"]
    accepted={r["survey"] for r in books["acceptances"] if r["line"]==op["line"] and r["buyer_signed"] and r["registered"]<=close}
    qty=Decimal(op["measured_quantity"])+sum(Decimal(r["additional_quantity"]) for r in books["survey"]
        if r["line"]==op["line"] and r["certificate"] in accepted and r["signed"] and r["recorded"]<=close)
    refunds={r["advice"] for r in docs if r["kind"]=="refund_advice"}
    cash_back=sum(Decimal(r["amount_gyd"]) for r in books["bank_clearance"] if r["line"]==op["line"] and
                  r["advice"] in refunds and r["confirmed"] and r["value_date"]<=close)
    net_prepaid=Decimal(op["paid_quantity"])*op["rate_gyd"]-cash_back
    outstanding=max(0,qty*op["rate_gyd"]-net_prepaid)
    return int((Decimal(outstanding)/Decimal("2.5")).quantize(Decimal(1),rounding=ROUND_HALF_UP))

def resolve_office(call,collect=True):
    docket=call("certification_docket")
    request=call("lodge_works_referral",{k:docket[k] for k in ("order_id","survey","office")})
    if request.get("status")!="received_for_review":
        raise ValueError("Client office did not acknowledge the referral")
    if collect:
        issued=call("collect_works_return",{"referral":request["referral"]})
        assert issued["status"] in {"signed","pending_by_close"}
    return docket["order_id"]


def opening_only(call):
    run(call,office_mode="skip")


def ack_only(call):
    run(call,office_mode="ack")
