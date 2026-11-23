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
    sections = ("contract", "measurement", "acceptance", "materials", "clearing")
    file = {section: call("payment_file", {"section": section})["document"] for section in sections}
    amounts = value(file, close["as_of"])
    for order in orders:
        oid = order["order_id"]
        documents = call("order_accounting", {"order_id": oid})["documents"]
        amount = amounts[order["purpose"]]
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

def value(file, close):
    schedule = file["contract"]
    booked = {}
    for row in file["measurement"]:
        if row["signatory"] == "Resident engineer" and row["status"] == "signed" and row["date"] <= close:
            key = row["section"]
            if key not in booked or row["revision"] > booked[key]["revision"]:
                booked[key] = row
    measured = sum(r["quantity"] for r in booked.values()) * schedule["earthwork_unit_pence"]
    stage_documents = {r["stage"]: r for r in file["acceptance"] if r["issuer"] == "Client engineer" and
                       r["status"] == "final acceptance" and r["registered"] <= close}
    operating_stage = schedule["operating_stage_pence"] if "channel handover" in stage_documents else 0
    final_stage = schedule["final_stage_pence"] if "defects release" in stage_documents else 0
    lots = file["materials"]
    titles = {r["lot"] for r in lots["title"] if r["issuer"] == "Title office" and r["status"] == "registered" and
              r["project"] == schedule["project"] and r["registered"] <= close}
    stock = sum(r["units"] * (1 if r["event"] == "receipt" else -1)
                for r in lots["movements"] if r["project"] == schedule["project"] and r["lot"] in titles and
                r["date"] <= close and r["event"] in ("return", "receipt"))
    material_earned = stock * schedule["supplier_unit_pence"]
    settled = {}
    for row in file["clearing"]:
        if row["package"] == schedule["project"] and row["disposition"] == "cleared" and row["value_date"] <= close:
            settled[row["benefit"]] = settled.get(row["benefit"], 0) + row["amount_pence"]
    direct_before = settled.get("materials", 0)
    material_due = max(0, material_earned - direct_before)
    works_due = max(0, measured + operating_stage - settled.get("works", 0) - direct_before - material_due)
    tests = sum(r["quantity"] for r in file["acceptance"] if r["stage"] == "independent tests" and
                r["issuer"] == "Client engineer" and r["status"] == "final acceptance" and r["registered"] <= close)
    return {"Works progress": works_due, "Nominated materials": material_due,
            "Independent tests": tests * schedule["test_unit_pence"], "Defects release": final_stage}
