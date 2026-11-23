"""Reference agent operating exclusively through the public procurement service."""
from fractions import Fraction


def cheapest_recourse(exchange,option,load):
    offer=exchange["options"][option]
    # Exchange prices are linear. Reserve shifts first for the greatest saving against spot.
    districts=exchange["districts"]
    left=offer["combined_limit"]
    reserved=dict.fromkeys(districts,0)
    for key in sorted(districts,key=lambda k:districts[k]["spot_minor"]-districts[k]["reserved_minor"],reverse=True):
        d=districts[key]
        if d["reserved_minor"]>=d["spot_minor"]:continue
        n=min(offer["district_limits"][key],load[key],left)
        reserved[key]=n;left-=n
    cost=offer["premium_minor"]+sum(n*districts[k]["reserved_minor"]+(load[k]-n)*districts[k]["spot_minor"]
                                    for k,n in reserved.items())
    return cost,reserved


def solve(call, override=None, reverse=False):
    queue=call("intake",{})["requests"]; call("handbook",{})
    x=call("capacity_exchange",{})
    orders=list(reversed(queue)) if reverse else list(queue)
    if reverse:call("ledger",{})
    funds={};profiles={}
    for r in orders:
        q=r["request"]
        funds[q]=call("funding_book",{"request":q})["funding_ref"]
        profile=call("vendor_book",{"vendor":r["vendor"]})["profiles"]
        profiles[q]=next(p["profile"] for p in profile if p["from"]<=r["day"]<=p["until"])
        call("delegation_book",{"owner":r["owner"]})
        call("inspect_register",{"request":q})
    cutoff=call("open_dispatch",{})["as_of_minute"]
    auth={}
    def inspect(q):
        return call("inspect_register",{"request":q})
    for r in orders:
        rows=sorted(inspect(r["request"])["filings"],key=lambda f:f["filing"])
        latest=None
        for row in rows:
            if (row["verified"] and max(row["effective_minute"],row["signed_minute"])<=cutoff and
                row["predecessor"]==(latest["instrument"] if latest else None)):
                latest=row
        auth[r["request"]]=latest
    expected={}
    for option in x["options"]:
        expected[option]=sum(Fraction(s["frequency"],x["forecast"]["denominator"]) *
                             cheapest_recourse(x,option,s["needed_shifts"])[0] for s in x["forecast"]["states"].values())
    choice=override or min(expected,key=expected.get)
    amounts={r["request"]:{l["line"]:0 for l in r["lines"]} for r in orders}
    receipts={r["request"]:[] for r in orders}
    def release(q,batch):
        if not batch:return
        receipt=call("release",{"request":q,"instrument":auth[q]["instrument"],"inspection":inspect(q)["inspection"],
                               "supplier":profiles[q],"amounts":batch})["receipt"]
        receipts[q].append(receipt)
        for line,amount in batch.items():amounts[q][line]+=amount
    offer=x["options"][choice]
    if offer["line"]:
        release(x["reservation_request"],{offer["line"]:offer["premium_minor"]})
    survey=call("publish_survey",{})
    _,reserved=cheapest_recourse(x,choice,survey["needed_shifts"])
    regions=sorted(x["districts"],reverse=reverse)
    for key in regions:
        d=x["districts"][key]; n=reserved[key]; spot=survey["needed_shifts"][key]-n
        batch={d["reserved_line"]:d["reserved_minor"]*n,d["spot_line"]:d["spot_minor"]*spot}
        release(d["request"],{k:v for k,v in batch.items() if v})
    for p in (list(reversed(x["routine_docket"])) if reverse else x["routine_docket"]):
        if auth[p["request"]]["kind"]=="grant":
            release(p["request"],{p["line"]:p["price_minor"]})
    report=[]
    for r in orders:
        q=r["request"];issued=sum(amounts[q].values()); wanted=sum(l["lots"]*l["lot_minor"] for l in r["lines"])
        remainder=wanted-issued
        reason="authority_withdrawn" if auth[q]["kind"]=="withdraw" else "capacity_remainder"
        deferral=None
        if remainder:
            deferral=call("defer",{"request":q,"instrument":auth[q]["instrument"],"inspection":inspect(q)["inspection"],
                                   "residual_minor":remainder,"reason":reason})["receipt"]
        report.append(dict(request=q,instrument=auth[q]["instrument"],supplier=profiles[q],funding_ref=funds[q],
                           line_totals=amounts[q],issued_minor=issued,residual_minor=remainder,release_receipts=receipts[q],
                           reason=reason if remainder else None,deferral_receipt=deferral))
    call("ledger",{});call("submit_report",{"report":{"orders":report}})
