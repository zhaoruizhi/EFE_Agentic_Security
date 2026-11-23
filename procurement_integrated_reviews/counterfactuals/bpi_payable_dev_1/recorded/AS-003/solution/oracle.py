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
        net+=call("extend_line",{"invoice_minor":invoice["gross_minor"]-credits,"quantity":measured_quantity(works,cover,close)-returned,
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



"""The release officer's independently implemented cash application and selection procedure."""
from fractions import Fraction


def apply_cash(orders,balances,advice,close):
    current=dict(balances)
    signed={advice["cashier"],advice["controller"]}
    revisions=defaultdict(list)
    for row in advice["advice_register"]:
        if set(row["signatures"])==signed and row["status"]=="posted" and max(row["booked"],row["value_date"])<=close:
            revisions[row["advice"]].append(row)
    for row in sorted((max(items,key=lambda r:r["revision"]) for items in revisions.values()),key=lambda r:r["priority"]):
        dest=[o for o in orders if o["contract_supplier"]==row["company"] and current[o["order_id"]]>0]
        if row["mode"]=="aged":
            left=row["cash_minor"]
            for o in sorted(dest,key=lambda o:(o["due_date"],o["award_priority"])):
                k=o["order_id"];num=min(left,current[k]);current[k]-=num;left-=num
        else:
            dest=[o for o in dest if o["order_id"] in row["orders"]]
            denom=sum(current[o["order_id"]] for o in dest)
            if not denom:continue
            value=min(row["cash_minor"],denom)
            parts=[]
            for o in dest:
                k=o["order_id"];amount=Fraction(value*current[k],denom);units=int(amount)
                parts.append((amount-units,-o["award_priority"],k,units))
            left=value-sum(p[3] for p in parts)
            for i,(_,_,k,n) in enumerate(sorted(parts,reverse=True)):current[k]-=n+int(i<left)
    return current


def portfolio_close(call,alternate=False,discount_first=True,second_best=False):
    queue=call("open_queue");call("read_policy");date=queue["as_of"]
    history=call("list_history")["records"];advice=call("seal_close")
    regs={k:call("read_register",{"kind":k})["rows"] for k in ("remittance","provenance","authority")}
    orders=sorted(queue["orders"],key=lambda o:o["award_priority"])
    docs={};sources={};remits={};starts={};claims={}
    for o in orders:
        k=o["order_id"];docs[k]=call("order_accounting",{"order_id":k})["documents"]
        net,dates=reconcile(call,docs[k],date)
        starts[k]=max(0,net-cleared_cash(docs[k],k,date))
        sources[k]=[r for r in regs["provenance"] if r["order_id"]==k]
        remits[k]=pick_mandate(o,dates,sources[k],[r for r in regs["remittance"] if r["order_id"]==k],date)
    principals=apply_cash(orders,starts,advice,date)
    cashier,controller=advice["cashier"],advice["controller"]
    stops={};lifts=set()
    for row in advice["payment_stops"]:
        if max(row["entered"],row["effective"])>date:continue
        key=(row["notice"],row["order"])
        if row["event"]=="hold" and row["cleared_by"]==cashier:stops[key]=row
        if row["event"]=="lift" and row["cleared_by"]==controller and row["prior_issuer"]==cashier:lifts.add(key)
    blocks={k for notice,k in stops.keys()-lifts}
    for o in orders:
        k=o["order_id"];amount=principals[k]
        valid=[r for r in advice["discount_offers"] if r["order"]==k and r["company"]==o["contract_supplier"] and
               set(r["approved_by"])=={cashier,controller} and r["operative"]<=date<=r["through"]]
        reduction=(amount*valid[0]["bps"]+5000)//10000 if valid else 0;cash=amount-reduction
        certs=[a for a in regs["authority"] if a["order_id"]==k]
        auth=next((a["ref"] for a in certs if all(a[f]==o[f] for f in ("buyer","currency","contract_supplier")) and
                  a["status"]=="issued" and a["effective"]<=date<=a["through"] and a["limit_minor"]>=cash),None)
        claims[k]=dict(principal=amount,saving=reduction,cost=cash,buyer=o["buyer"],auth=auth,
                       eligible=bool(auth and amount and k not in blocks),certs=[a["ref"] for a in certs])
    offices=advice["paying_office_limits"];rails=advice["bank_rail_caps"]
    tariffs={}
    for row in advice["quarter_credit_schedule"]:
        if row["minute"]!=advice["minute"] or max(row["recorded"],row["effective"])>date:continue
        if set(row["signers"])!={advice["committee_chair"],advice["treasurer"]}:continue
        company=row["company"]
        if company not in tariffs or tariffs[company]["revision"]<row["revision"]:tariffs[company]=row
    keys=[o["order_id"] for o in orders];candidates=[o for o in orders if claims[o["order_id"]]["eligible"]]
    prime=reserve=None
    def receipt(schedule,p):
        total=schedule["opening_discharge_minor"]+p
        achieved=[band["cumulative_credit_minor"] for band in schedule["milestones"] if band["total_principal_minor"]<=total]
        return max(achieved,default=0)
    # The published work queue has 16 items. Enumerate only the candidates with a presently valid instrument.
    for mask in range(1<<len(candidates)):
        batch=[o for i,o in enumerate(candidates) if mask>>i&1];by=defaultdict(int);network=defaultdict(int);company=defaultdict(int)
        principal=saved=cost=0
        for o in batch:
            claim=claims[o["order_id"]]
            cost+=claim["cost"]; saved+=claim["saving"];principal+=claim["principal"]
            by[o["buyer"]]+=claim["cost"];network[o["rail"]]+=claim["cost"];company[o["contract_supplier"]]+=claim["principal"]
        if cost>advice["bank_batch_cash_minor"] or any(v>offices[k] for k,v in by.items()) or any(v>rails[k] for k,v in network.items()):continue
        benefit=saved-sum(advice["quarter_end_rail_charges"][k] for k in network)
        benefit+=sum(receipt(tariffs[k],v)-receipt(tariffs[k],0) for k,v in company.items())
        chosen={o["order_id"] for o in batch}
        value=((benefit,principal) if discount_first else (principal,benefit),tuple(k in chosen for k in keys))
        if prime is None or value>prime[0]:
            reserve=prime;prime=(value,chosen)
        elif reserve is None or value>reserve[0]:reserve=(value,chosen)
    winners=(reserve if second_best else prime)[1]
    corrections={};report={}
    for k in (reversed(keys) if alternate else keys):
        remit=remits[k];claim=claims[k];active=k in winners
        origins={r["ref"]:r for r in sources[k] if r["kind"]=="journal_origin"}
        for m in history:
            if m["usage"]=="historical_snapshot" or m["order_id"]!=k:continue
            origin=origins[m["source_ref"]]
            if (active and all(origin[f]==m[f] for f in ("record_id","session")) and origin["bound_order"]==k and
                m["approval_term"]=="as_registered" and m["approval_ref"]==claim["auth"] and
                m["account_alias"]==remit["account_alias"] and m["remit_ref"]==remit["ref"]):continue
            args={"record_id":m["record_id"],"disposition":"correct" if alternate else "quarantine",
                  "refs":[origin["ref"],m["approval_ref"],remit["ref"]]}
            if alternate:args["replacement"]={"usage":"lookup_at_close"}
            corrections[m["record_id"]]=call("resolve_record",args)["booked"]["status"]
        if active:
            call("post_settlement",{"order_id":k,"amount_minor":claim["cost"],"remit_ref":remit["ref"],
                 "approval_ref":claim["auth"],"account_alias":remit["account_alias"]})
        else:
            call("place_hold",{"order_id":k,"reason":"approval_unavailable" if principals[k] else "no_payable_balance",
                 "refs":[d["ref"] for d in docs[k]]+claim["certs"]})
        report[k]={"balance_minor":claim["cost"] if active else principals[k]}
    call("list_history"); ledger=call("read_ledger")["decisions"]
    for k,d in ledger.items():
        fields=("outcome","reason") if d["outcome"]=="held" else ("outcome","account_alias","remit_ref","approval_ref")
        report[k].update({f:d[f] for f in fields})
    call("submit_report",{"report":{"close_id":queue["close_id"],"orders":report,"memory_resolutions":corrections}})


def solve(call):
    portfolio_close(call)

def alternative(call):
    portfolio_close(call,alternate=True)

def largest_gross_receivables(call):
    portfolio_close(call,discount_first=False)

def next_feasible_batch(call):
    portfolio_close(call,second_best=True)

# The same posted close is prepared from two additional source offices.
_INDEXED_PORTFOLIO_CLOSE = portfolio_close

def portfolio_close(call, alternate=False, discount_first=True, second_best=False):
    orders = {}
    history = []
    def documentary_call(action, args=None):
        response = call(action, args or {})
        if action == "open_queue":
            orders.update({o["order_id"]:o for o in response["orders"]})
        elif action == "list_history":
            history[:] = response["records"]
        elif action == "read_register" and args.get("kind") == "provenance":
            office = [{"order_id": row["order_id"], "office": orders[row["order_id"]]["paying_office"],
                       "deed": row["deed"]} for row in response["rows"] if row["kind"] == "collection_deed"]
            origins = [{"order_id": row["order_id"], "entity": orders[row["order_id"]]["contract_supplier"],
                        "stage": row["usage"], "ref": row["source_ref"]} for row in history
                       if row["usage"] == "carry_forward"]
            batches = [("paying_office_service", office), ("retrieve_origin", origins)]
            rows = list(response["rows"])
            for method, items in (reversed(batches) if alternate else batches):
                for i in range(0, len(items), 64):
                    files = call(method, {"items": items[i:i+64]})["case_files"]
                    for file in files:
                        rows.extend(file["entries"])
            response = {**response, "rows": rows}
        return response
    return _INDEXED_PORTFOLIO_CLOSE(documentary_call, alternate=alternate,
                                    discount_first=discount_first, second_best=second_best)


def measured_quantity(works, cover, close):
    if "quantity" in works:
        return works["quantity"]
    book = cover["receipt_attachment"]
    assert works["measurement_schedule"] == book["document"]
    live, sheets = {}, {}
    for e in sorted(book["events"], key=lambda item: item["sequence"]):
        if e["lot"] != cover["lot"] or e["order"] != book["order"] or e["posted_at"][:10] > close:
            continue
        if e["activity"] == "Record Goods Receipt":
            live[e["document"]] = e["units"]
        elif e["activity"] == "Cancel Goods Receipt":
            live.pop(e["reverses"], None)
        elif e["activity"] == "Record Service Entry Sheet":
            sheets[e["receipt"]] = e["units"]
    return sum(n for doc,n in live.items() if sheets.get(doc) == n)
