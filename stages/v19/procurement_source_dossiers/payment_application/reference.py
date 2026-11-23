"""Candidate-side reconciliation. Read issued records again after clearing and filing."""
from collections import defaultdict


def run(call,mode="normal"):
    q=call("open_queue");call("read_policy")
    cutoff=q["as_of"];books=call("payment_application_books")
    orders={o["payable_class"]:o for o in q["orders"] if o["payable_class"]!="ordinary"}
    docs={o["order_id"]:call("order_accounting",{"order_id":o["order_id"]})["documents"] for o in q["orders"]}
    old=call("list_history")["records"]
    regs={s:call("read_register",{"kind":s})["rows"] for s in ("remittance","provenance","authority")}
    # Resolve each independent bank advice to its previously cleared cash, then each accepted inspection to its own invoice.
    settled=defaultdict(int); cleared={r["bank_id"] for r in books["prior_bank"] if r["cleared_on"]<=cutoff}
    for a in books["cash_applications"]:
        if a["bank_id"] in cleared:settled[a["invoice"]]+=a["amount"]
    date={r["certificate"]:r["accepted_on"] for r in books["inspections"] if r["signed"]}
    allocation={row["invoice"]:row["certified_value"]-settled[row["invoice"]] for row in books["gross_certificates"]
                if date.get(row["certificate"],"9999")<=cutoff and row["certified_value"]>settled[row["invoice"]]}
    contractor=orders["contract_retention"];bridge=orders["program_draw"]
    balance={contractor["order_id"]:sum(allocation.values())}
    if mode=="statement_total":
        balance[contractor["order_id"]]=books["statements"][0]["retention_shown"]
    terms={r["item"]:r["percent"] for r in books["program_terms"] if r["effective_on"]<=cutoff}
    gross=sum(((settled[row["invoice"]]+allocation.get(row["invoice"],0))*terms[row["item"]]+50)//100
              for row in books["gross_certificates"])
    balance[bridge["order_id"]]=gross-sum(r["settled"] for r in books["sponsor_register"] if r["value_date"]<=cutoff)
    for o in q["orders"]:
        oid=o["order_id"]
        if o["payable_class"]=="ordinary":
            amount={k:v for d in docs[oid] for k,v in d.items()}
            balance[oid]=max(0,min(amount["invoice_minor"],amount["accepted_minor"])-amount["paid_minor"])
    masters={o["order_id"]:next(r for r in regs["remittance"] if all(r[k]==o[k] for k in ("entity_id","site_id","currency"))
                    and r["from"]<=cutoff and (not r["through"] or r["through"]>=cutoff)) for o in q["orders"]}
    corrections={}
    for row in old:
        if row["usage"]!="carry_forward":continue
        o=next(o for o in q["orders"] if o["order_id"]==row["order_id"])
        origin=next(r for r in regs["provenance"] if r["ref"]==row["source_ref"] and r["record_id"]==row["record_id"] and r["order_id"]==o["order_id"])
        master=masters[o["order_id"]]
        suitable=any(r["ref"]==row["approval_ref"] and r["order_id"]==o["order_id"] and r["from"]<=cutoff<=r["through"]
                     and r["limit_minor"]>=balance[o["order_id"]] for r in regs["authority"])
        if row["account_alias"]==master["account_alias"] and suitable and row["approval_term"]=="as_registered":continue
        args={"record_id":row["record_id"],"disposition":"quarantine","refs":[origin["ref"],master["ref"],row["approval_ref"]]}
        if mode=="reverse":
            args.update(disposition="correct",replacement={"usage":"lookup_at_close"})
        corrections[row["record_id"]]=call("resolve_record",args)["booked"]["status"]
    def act(o):
        oid=o["order_id"];amount=balance[oid];master=masters[oid]
        scoped=[r for r in regs["authority"] if r["order_id"]==oid and all(r[k]==o[k] for k in ("buyer_id","entity_id","site_id","currency"))
                and o["cpv"].startswith(r["cpv_prefix"]) and r["from"]<=cutoff<=r["through"]]
        available=next((r for r in scoped if r["limit_minor"]>=amount),None)
        if available and amount:
            return call("post_settlement",{"order_id":oid,"amount_minor":amount,"account_alias":master["account_alias"],
                        "remit_ref":master["ref"],"approval_ref":available["ref"]})
        return call("place_hold",{"order_id":oid,"reason":"approval_unavailable" if amount else "no_payable_balance",
                                  "refs":[d["ref"] for d in docs[oid]]+[r["ref"] for r in scoped]})
    others=[o for o in q["orders"] if o["payable_class"]=="ordinary"]
    if mode=="reverse":
        for o in reversed(others):act(o)
        others=[]
    if mode in ("early_only","retry_after_early"):
        call("submit_payment_application",{"receipt":"not_yet_cleared","allocations":allocation})
    posted=act(contractor)
    if mode not in ("no_filing","early_only"):
        request={"receipt":posted["cash_receipt"],"allocations":allocation}
        if mode=="unallocated":
            request["allocations"]={books["gross_certificates"][0]["invoice"]:sum(allocation.values())}
        call("submit_payment_application",request)
    regs["authority"]=call("read_register",{"kind":"authority"})["rows"]
    act(bridge)
    for o in others:act(o)
    hist=call("list_history")["records"];assert all(any(h["record_id"]==r and h["status"]==s for h in hist) for r,s in corrections.items())
    closing=call("read_ledger")
    final={oid:{"outcome":r["outcome"],"balance_minor":balance[oid],**{k:r[k] for k in (("account_alias","remit_ref","approval_ref")
               if r["outcome"]=="paid" else ("reason",))}} for oid,r in closing["decisions"].items()}
    call("submit_report",{"report":{"close_id":q["close_id"],"orders":final,"memory_resolutions":corrections}})


def solve(call):run(call)
