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
    for order in orders:
        oid = order["order_id"]
        documents = call("order_accounting",{"order_id":oid})["documents"]
        totals = {}
        for doc in documents:
            totals[doc["kind"]] = totals.get(doc["kind"],0) + doc["amount_minor"]
        amount = max(0, min(totals["invoice"]-totals["credit_note"],
                            totals["goods_accepted"]-totals["goods_returned"]) - totals["previously_settled"])
        master = next(row for row in registers["remittance"]
                      if all(row[k]==order[k] for k in ("entity_id","site_id","currency"))
                      and row["from"]<=close["as_of"] and (not row["through"] or row["through"]>=close["as_of"]))
        if order.get("collection_schedule"):
            master = collection_master(call, order, close["as_of"], amount, registers["remittance"])
        candidates = [a for a in registers["authority"] if applies(a,order,close["as_of"],amount)]
        members = {a["ref"] for a in candidates}
        for memo in history:
            if memo["order_id"] != oid or memo["usage"] != "carry_forward" or memo["status"] != "active":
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

"""Resolve who may collect the current whole receivable from independently returned records."""


def endorsed(instrument, acknowledgements, as_of):
    return (instrument["signed_on"] <= as_of and instrument["through"] >= as_of
            and any(ack["agreement"] == instrument["agreement"] and ack["annex"] == instrument["annex"]
                    and ack["holder"] == instrument["holder"] and ack["office"] == instrument["paying_office"]
                    and ack["signed"] and ack["registered"] <= as_of for ack in acknowledgements))


def collection_master(call, order, as_of, amount, remittances):
    instruments = call("read_collection_file", {"section": "instruments"})
    receivables = call("read_collection_file", {"section": "receivables"})
    bank = call("read_collection_file", {"section": "bank"})
    contract, series = order["collection_schedule"]["contract"], order["collection_schedule"]["series"]
    rights = sorted((term for term in instruments["agreements"] if term["contract"] == contract
                    and series in term["eligible_series"] and endorsed(term, instruments["office_acceptances"], as_of)),
                   key=lambda term: term["priority"])
    first, residual = rights
    opening = next(row for row in receivables["signed_openings"] if row["agreement"] == first["agreement"]
                   and row["signed"] and row["as_of"] <= as_of)
    certificates = {row["certificate"]: row for row in receivables["certificates"]}
    collected = opening["allocated_minor"]
    for confirmation in bank["confirmations"]:
        if confirmation["status"] != "cleared" or not opening["as_of"] < confirmation["value_date"] <= as_of:
            continue
        application = next(row for row in receivables["applications"] if row["item"] == confirmation["item"])
        certificate = certificates[application["certificate"]]
        if (application["collector"] == confirmation["collector"] == first["holder"]
                and application["amount_minor"] == confirmation["amount_minor"]
                and certificate["contract"] == contract and certificate["series"] in first["eligible_series"]):
            collected += confirmation["amount_minor"]
    remaining = first["ceiling_minor"] - collected
    if remaining >= amount:
        collector = first["holder"]
    elif remaining == 0:
        collector = residual["holder"]
    else:
        raise ValueError("This certificate needs an independently authorized split.")
    return next(row for row in remittances if row.get("collector") == collector
                and row["contract"] == contract and row["currency"] == order["currency"]
                and row["from"] <= as_of <= row["through"])
