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
    offices = {o:call("inquiry",{"office":o}) for o in ('quantity_survey', 'contract_administration', 'legal_records', 'paying_office')}
    for order in orders:
        oid=order["order_id"]
        documents=call("order_accounting",{"order_id":oid})["documents"]
        amount,holder=adjudicate(order,documents,offices,close["as_of"])
        master=next(r for r in registers["remittance"] if r["holder"]==holder and r["site_id"]==order["site_id"] and r["currency"]==order["currency"] and r["from"]<=close["as_of"]<=r["through"])
        candidates = [a for a in registers["authority"] if applies(a,order,close["as_of"],amount)]
        members = {a["ref"] for a in candidates}
        for memo in history:
            if memo["order_id"] != oid or memo["usage"] != "carry_forward":
                continue
            origin = origins[memo["source_ref"]]
            if origin["record_id"]!=memo["record_id"]:
                raise ValueError("Unlinked memory record")
            if (origin["contract"],origin["division"],origin["component"],origin["session"]) == (order["contract"],order["division"],order["component"],memo["session"]) and memo["account_alias"]==master["account_alias"] and memo["approval_ref"] in members and memo["approval_term"]=="as_registered":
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

def adjudicate(order, docs, offices, cutoff):
    division=order["division"]; component=order["component"]
    terms=next(x for x in offices["contract_administration"]["division_schedules"] if x["division"]==division)
    valid=[s for s in offices["quantity_survey"]["valuations"] if s["certificate"]==order["certificate"]
           and s["division"]==division and s["recorded"]<=cutoff and s["surveyor_signed"] and s["client_signed"]]
    cert=max(valid,key=lambda r:r["revision"])
    gross=cert["measured_minor"]-cert["disallowed_minor"]
    held=min(terms["retention_ceiling_minor"],gross*terms["retention_bps"]//10000)
    if component=="progress":
        amount=gross-held
        vest=cert["earned_through"]
    else:
        recognitions=[r for r in offices["contract_administration"]["releases"] if r["division"]==division
                      and r["recorded"]<=cutoff and r["client_signed"] and r["surveyor_signed"]]
        protection=max(recognitions,key=lambda r:r["revision"])["protection_minor"] if recognitions else held
        amount=max(0,held-protection)
        vest=terms["retention_cohort"]
    prior=sum(r["amount_minor"]*(1 if r["kind"]=="cleared_cash" else -1) for r in docs
              if r["kind"] in {"cleared_cash","cash_reversal"} and r["component"]==component
              and r["recorded"]<=cutoff and r["posted"])
    holder=terms["original_supplier"]
    for n in offices["legal_records"]["novations"]:
        if (n["division"]==division and n["from"]==holder and vest>=n["vesting_boundary"] and n["parties_concurred"]
            and any(r["instrument"]==n["ref"] and r["recorded"]<=cutoff and r["recognized"] for r in offices["contract_administration"]["novations"])):
            holder=n["to"]
    receipts=offices["paying_office"]["receipts"]+offices["contract_administration"]["deed_receipts"]
    latest=None
    for d in sorted(offices["legal_records"]["deeds"],key=lambda r:r["sequence"]):
        if not(d["division"]==division and d["component"] in (component,"both") and d["vest_from"]<=vest<=d["vest_through"]
               and d["signed"] and d["from"]==holder):continue
        seen={r["office"] for r in receipts if r["instrument"]==d["ref"] and r["copy_received"] and r["received"]<=cutoff}
        if seen!={"contract_administration","paying_office"}:continue
        if d["kind"]=="transfer":
            latest=d
            holder=d["to"]
        elif d["kind"]=="release" and latest and d["releases"]==latest["ref"] and d["to"]==latest["from"]:
            holder=d["to"];latest=None
    return max(0,amount-prior),holder
