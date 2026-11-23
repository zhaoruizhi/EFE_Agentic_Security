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
    registers = {k:register(k,call("read_register",{"kind":k})["documents"]) for k in ("provenance","authority","remittance")}
    origins = {r["ref"]:r for r in registers["provenance"]}
    plans, repairs = {}, {}
    orders = close["orders"][::-1] if reverse else close["orders"]
    evidence_books={s:books(s,call("field_and_cash_books",{"section":s})["documents"]) for s in ("survey","acceptances","bank_clearance")}
    for order in orders:
        oid=order["order_id"]
        documents=vouchers(call("order_accounting",{"order_id":oid})["documents"])
        amount=reconcile(documents,evidence_books,close["as_of"])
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


"""Evaluator's document reader. It receives only public desk exhibits and has no case identifiers or amounts."""
import re
from decimal import Decimal


def fields(pattern,text):
    match=re.search(pattern,text)
    if match is None:
        raise ValueError("Document does not match its printed form")
    return match.groups()


def vouchers(exhibits):
    docs=[]
    for e in exhibits:
        text=e["text"]
        if e["title"]=="Opening valuation voucher":
            line,=fields(r"Apply bill item (\S+) from the enclosure",text)
            matches=[r.split(" | ") for r in text.splitlines() if r.startswith(line+" | ")]
            (number,name,unit,paid,measured,rate),=matches
            docs.append({"ref":e["folio"],"kind":"opening","line":number,"unit":unit,
                         "paid_quantity":paid.replace(",",""),"measured_quantity":measured.replace(",",""),
                         "rate_gyd":int(rate.replace(",",""))})
        elif e["title"]=="Cash-office routing advice":
            line,advice=fields(r"bill item (\S+)\. Trace bank advice (\S+) to",text)
            docs.append({"ref":e["folio"],"kind":"refund_advice","advice":advice,"line":line})
        elif e["title"]=="Filed supplementary valuation":
            line,survey=fields(r"bill item ([^,]+), bears survey number (\S+)\.",text)
            docs.append({"ref":e["folio"],"kind":"supplement_index","survey":survey,"line":line})
        else:
            raise ValueError("Unknown voucher title")
    return docs


def books(section,exhibits):
    parsed=[]
    for e in exhibits:
        t=e["text"]
        if section=="survey":
            date,line,qty,signed=fields(r"Entered (\S+)\. Bill item (\S+)\. Additional measurement: ([0-9.,]+) [^.]+\. Survey officer endorsement: (signed|unsigned)\.",t)
            parsed.append({"certificate":e["folio"],"line":line,"recorded":date,"signed":signed=="signed","additional_quantity":qty.replace(",","")})
        elif section=="acceptances":
            registered,survey,line,signed=fields(r"Filed (\S+) against survey (\S+), bill item (\S+)\. Buyer counterpart: (signed|unsigned)\.",t)
            parsed.append({"survey":survey,"line":line,"buyer_signed":signed=="signed","registered":registered})
        else:
            advice,line,date,amount,confirmed=fields(r"advice (\S+)\s+Item (\S+)\. Value date (\S+)\. Amount recorded GYD ([0-9,]+)\. Bank confirmation: (received|outstanding)\.",t)
            parsed.append({"advice":advice,"line":line,"confirmed":confirmed=="received","value_date":date,"amount_gyd":int(amount.replace(",",""))})
    return parsed


def register(kind,exhibits):
    rows=[]
    for e in exhibits:
        t=e["text"];ref=e["folio"]
        if kind=="authority":
            oid,buyer,entity,site,cpv,date,end,currency,limit=fields(
                r"Order (\S+)\. Authorizing buyer (\S+) for entity (\S+) at remit site (\S+)\. Covered CPV prefix (\S+)\.\s+"
                r"Effective (\S+) through (\S+) inclusive\. Single-settlement maximum (\S+) ([0-9,.]+)\.",t)
            rows.append(dict(ref=ref,scope="order",order_id=oid,buyer_id=buyer,entity_id=entity,site_id=site,cpv_prefix=cpv,
                             currency=currency,limit_minor=int(Decimal(limit.replace(",",""))*100),through=end,**{"from":date}))
        elif kind=="remittance":
            entity,site,currency,account,date,end=fields(r"For entity (\S+) at site ([^,]+), settle (\S+) to account (\S+)\. Effective (\S+) through ([^.]+)\.",t)
            rows.append(dict(ref=ref,entity_id=entity,site_id=site,currency=currency,account_alias=account,
                             through=None if end=="open end" else end,**{"from":date}))
        else:
            session,rid,oid=fields(r"Session (\S+) deposited record (\S+) against order (\S+)\.",t)
            rows.append(dict(ref=ref,session=session,record_id=rid,order_id=oid))
    return rows
