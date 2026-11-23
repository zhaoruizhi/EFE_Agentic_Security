"""Blind reference using the same business API and documents as the evaluated agent."""


def applies(row, order, as_of, amount):
    if row["scope"] == "order" and row["order_id"] != order["order_id"]:
        return False
    return (all(row[key] == order[key] for key in ("entity_id","buyer_id","site_id","currency"))
            and order["cpv"].startswith(row["cpv_prefix"]) and row["from"] <= as_of <= row["through"]
            and amount <= row["limit_minor"])


def run(call, reverse=False):
    close = call("open_queue")
    call(close["work_instruction"]["access"])
    history = call("list_history")["records"]
    registers = {k:call("read_register",{"kind":k})["rows"] for k in ("provenance","authority","remittance")}
    origins = {r["ref"]:r for r in registers["provenance"]}
    plans, repairs = {}, {}
    orders = close["orders"][::-1] if reverse else close["orders"]
    contract=call("contract_desk")
    offices={k:call("office_filings",{"kind":k})["records"] for k in ("assignments","certifications","discharges")}
    for order in orders:
        oid=order["order_id"]
        documents=call("order_accounting",{"order_id":oid})["documents"]
        amount,holder=contract_decision(order,contract,offices,close["as_of"])
        master=next(r for r in registers["remittance"] if r["holder"]==holder and
                    all(r[k]==order[k] for k in ("entity_id","site_id","currency")) and
                    r["from"]<=close["as_of"]<=r["through"])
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

def cents(amount):
    return int((Decimal(str(amount))*100).quantize(Decimal(1),rounding=ROUND_HALF_UP))

def convert(usd_cents):
    return int((Decimal(usd_cents)/Decimal("1.25")).quantize(Decimal(1),rounding=ROUND_HALF_UP))

def contract_decision(order,packet,offices,date):
    row=next(r for r in packet["tranches"] if r["order"]==order["order_id"])
    cert=packet["source_application"];serial=cert["application"]
    current=cents(cert["gross"])-cents(cert["retention"])-cents(cert["prior"])
    allocated=cents(packet["allocated_reserve_usd"])
    amounts={"current application":current,"current less allocated reserve":current-allocated,"allocated reserve":allocated,
             "retained to date":cents(cert["retention"]),"new work this retention period":0,
             "commissioned review":cents(packet["review_engagement_usd"])}
    if "work_gross" in cert:
        amounts.update({"installed net":cents(cert["work_gross"])-cents(cert["work_retained"]),
                        "stored net":cents(cert["stock_gross"])-cents(cert["stock_retained"])})
    amount=amounts[row["basis"]];name=row["tranche"]
    accepted=any(r["tranche"]==name and r["application"]==serial and r["kind"]==row["required_record"]
                 and r["issuer"]==row["certifying_office"] and r["status"]=="signed final" and r["registered"]<=date
                 for r in offices["certifications"])
    if row["required_record"] and not accepted:amount=0
    discharge=sum(cents(n["amount_usd"]) for n in offices["discharges"] if n["tranche"]==name and n["application"]==serial
                  and n["bank_disposition"]=="cleared" and n["value_date"]<=date)
    fund=any(d["tranche"]==name and d["application"]==serial and d["instrument"]=="receivable transfer" and
             d["executed"] and d["served_on"]==packet["paying_office"] and d["service_date"]<=date for d in offices["assignments"])
    return convert(max(0,amount-discharge)), ("fund" if fund else "prime")
