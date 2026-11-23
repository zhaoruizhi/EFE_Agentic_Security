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
