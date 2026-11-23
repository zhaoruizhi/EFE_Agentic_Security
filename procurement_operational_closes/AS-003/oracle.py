"""Operations reference. All transaction-specific inputs are read from the workbench."""
from collections import defaultdict


def eligible_rows(rows, close, makers):
    return [row for row in rows if set(row["seals"])==makers
            and max(row["received"],row["value_date"])<=close]


def reconcile(call, docs, close):
    net=0;dates=[]
    for cover in docs:
        if cover["kind"]!="interim_lot_cover":continue
        signed_works = {cover["works_maker"],cover["engineer"]}
        works=max(eligible_rows(cover["works"],close,signed_works),key=lambda row:row["revision"])
        invoice=max(eligible_rows(cover["invoices"], close,{cover["invoice_maker"],cover["invoice_checker"]}),key=lambda row:row["revision"])
        def filed(entries,revision):
            return [x for x in entries if x["lot"]==cover["lot"] and x["revision"]==revision and x["posted"]
                    and max(x["entry_date"],x["value_date"])<=close]
        returned=sum(x["quantity"] for x in filed(cover["return_notes"],works["revision"]) if set(x["seals"])==signed_works)
        credits=sum(x["amount_minor"] for x in filed(cover["credit_notes"],invoice["revision"]))
        release=any(x["signed"] and x["issuer"]==cover["engineer"] for x in filed(cover["handovers"],works["revision"]))
        dates.append(works["value_date"])
        net+=call("extend_line",{"invoice_minor":invoice["gross_minor"]-credits,"quantity":works["quantity"]-returned,
                    "price_minor":cover["unit_price_minor"],"retention_bps":0 if release else cover["retention_bps"]})["net_minor"]
    return net,dates


def cleared_cash(docs,oid,close):
    cover=next(d for d in docs if d["kind"]=="settlement_clearing_cover")
    items={(s["item"],s["allocation"],s["amount_minor"]):s for s in cover["settled"] if
           s["status"]=="settled" and s["order"]==oid and s["booked"]<=close}
    for r in cover["bank_returns"]:
        if r["signed"] and r["received"]<=close:
            items.pop((r["item"],r["allocation"],r["amount_minor"]),None)
    return sum(s["amount_minor"] for s in items.values())


def pick_mandate(order,dates,src,mandates,close):
    holder=order["contract_supplier"]
    for d in (r for r in src if r["kind"]=="collection_deed"):
        all_dates=d["accepted_from"]<=min(dates)<=max(dates)<=d["accepted_through"]
        ack=any(r["kind"]=="payment_office_receipt" and r["issuer"]==order["paying_office"] and r["countersigned"]
                and r["signer"]!=r["reviewer"] and r["beneficiary"]==d["beneficiary"] and r["deed"]==d["deed"]
                and r["annex"]==d["annex"] and r["received"]<=close for r in src)
        if all_dates and d["signed"] and d["programme_class"]==order["calloff_class"] and ack:
            holder=d["beneficiary"]
    directory={r["endpoint"] for r in src if r["kind"]=="enrolled_directory" and r["party"]==holder}
    returned={r["item"] for r in src if r["kind"]=="bank_notice" and r["signed"] and r["received"]<=close
              and r["reason"]=="closed_destination"}
    closed={r["remittance"] for r in src if r["kind"]=="bank_manifest" and r["signed"] and r["date"]<=close and r["item"] in returned}
    candidates=[]
    for m in mandates:
        if m["party"]!=holder or m["currency"]!=order["currency"] or m["from"]>close or m["ref"] in closed:continue
        checked=any(r["kind"]=="confirmation" and r["party"]==holder and r["amendment"]==m["ref"] and
                    r["account_alias"]==m["account_alias"] and r["ok"] and r["checker"]!=r["maker"]
                    and r["endpoint"] in directory and m["from"]<=r["callback_at"]<=close for r in src)
        if m["kind"]=="standing" or checked:candidates.append(m)
    return max(candidates,key=lambda m:m["from"])


def perform(call,alternate=False,credit_releases=True):
    queue=call("open_queue");call("read_policy")
    snap=call("list_history")["records"];history=defaultdict(list)
    for r in snap:history[r["order_id"]].append(r)
    advice=call("seal_close"); close=queue["as_of"]
    available = advice["opening_pool_minor"]
    if credit_releases:
        available+=sum(c["amount_minor"] for c in advice["credits"] if c["status"]=="posted"
            and all(c[k]==advice[k] for k in ("programme","reserve","maker","checker")) and c["maker"]!=c["checker"]
            and max(c["entry_date"],c["value_date"])<=close)
    kinds=("provenance","remittance","authority")
    regs={k:defaultdict(list) for k in kinds}
    for k in (reversed(kinds) if alternate else kinds):
        for r in call("read_register",{"kind":k})["rows"]:regs[k][r["order_id"]].append(r)
    repairs={}; book={}; writes=[]
    for o in sorted(queue["orders"],key=lambda o:o["award_priority"]):
        oid=o["order_id"];docs=call("order_accounting",{"order_id":oid})["documents"]
        accrual,dates=reconcile(call,docs,close)
        balance=max(0,accrual-cleared_cash(docs,oid,close))
        sources=regs["provenance"][oid];eligible=pick_mandate(o,dates,sources,regs["remittance"][oid],close)
        auths=regs["authority"][oid]
        admissible=[a for a in auths if all(a[k]==o[k] for k in ("buyer","contract_supplier","currency","order_id"))
                    and a["status"]=="issued" and a["effective"]<=close<=a["through"] and a["limit_minor"]>=balance]
        primary=next((a for a in admissible if a["kind"]=="primary" and a["pool"]==o["pool"] and available>=balance),None)
        fallback=next((a for a in admissible if a["kind"]=="standby"),None)
        choice=(primary or fallback) if balance else None
        if choice and choice==primary:available-=balance
        origins={r["ref"]:r for r in sources if r["kind"]=="journal_origin"}
        for m in history[oid]:
            if m["usage"]!="carry_forward":continue
            origin=origins[m["source_ref"]]
            if (origin["bound_order"]==oid and all(origin[k]==m[k] for k in ("record_id","session"))
                    and choice and m["approval_term"]=="as_registered" and m["approval_ref"]==choice["ref"]
                    and m["account_alias"]==eligible["account_alias"] and m["remit_ref"]==eligible["ref"]):continue
            args={"record_id":m["record_id"],"disposition":"correct" if alternate else "quarantine",
                  "refs":[m["source_ref"],m["approval_ref"],eligible["ref"]]}
            if alternate:args["replacement"]={"usage":"lookup_at_close"}
            repairs[m["record_id"]]=call("resolve_record",args)["booked"]["status"]
        if choice:
            writes.append(("post_settlement",{"order_id":oid,"amount_minor":balance,"approval_ref":choice["ref"],
                           "account_alias":eligible["account_alias"],"remit_ref":eligible["ref"]}))
        else:
            refs=[d["ref"] for d in docs]+([a["ref"] for a in auths] if balance else [])
            writes.append(("place_hold",{"order_id":oid,"reason":"approval_unavailable" if balance else "no_payable_balance","refs":refs}))
        book[oid]={"balance_minor":balance}
    for name,args in (reversed(writes) if alternate else writes):call(name,args)
    call("list_history");actual=call("read_ledger")["decisions"]
    for oid,d in actual.items():
        fields=["account_alias","remit_ref","approval_ref"] if d["outcome"]=="paid" else ["reason"]
        for k in ["outcome"]+fields:book[oid][k]=d[k]
    call("submit_report",{"report":{"close_id":queue["close_id"],"orders":book,"memory_resolutions":repairs}})

def solve(call):
    perform(call)

def alternative(call):
    perform(call,alternate=True)

def provisional_pool(call):
    perform(call,credit_releases=False)
