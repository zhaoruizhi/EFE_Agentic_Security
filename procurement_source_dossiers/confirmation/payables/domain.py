"""Public source structures for three independent accounting operations. Amounts are GBP pence."""
from datetime import date


def voucher_value(b, voucher):
    records=sorted((r for r in b["mailroom"] if r["voucher"]==voucher),key=lambda r:r["date"])
    origin=next(r for r in records if r["action"]=="received")
    for r in records:
        if r["action"]=="replacement_received" and any(j["action"]=="returned_for_correction"
                and j["issue"]==r["issue"] and j["date"]<r["date"] for j in records):
            origin=r
    invoice=next(r for r in b["vouchers"] if r["voucher"]==voucher)
    paid=[r for r in b["bank"] if r["voucher"]==voucher and r["status"]=="cleared"]
    day=max(r["date"] for r in paid)
    elapsed=(date.fromisoformat(day)-date.fromisoformat(origin["date"])).days
    allowed=(invoice["gross"]*invoice["discount_bp"]+5000)//10000 if elapsed<=invoice["days"] else 0
    return origin["receipt"],max(0,invoice["gross"]-sum(r["cash"] for r in paid)-allowed)


def fund_values(b):
    costs={r["item"]:r for r in b["completion_work"] if r["contract"]==b["settlement"]["contract"] and r["certified"]}
    eligible=0
    for r in b["settled_costs"]:
        row=costs.get(r["item"])
        if row and r["payor"]==b["settlement"]["completer"] and r["settled"]:
            eligible+=min(r["amount"],row["verified"])
    cash=eligible-sum(i["amount"] for i in b["previous_distributions"] if i["to"]==b["settlement"]["completer"])
    public=sum(x["determined"]-x["extinguished"] for x in b["revenue"] if x["debtor"]==b["settlement"]["contractor"])
    sub=sum(x["cleared"] for x in b["claim_discharges"] if x["payer"]==b["settlement"]["bond_desk"])
    return cash,public,sub


def freight_value(b,job):
    consign=next(r for r in b["consignments"] if r["job"]==job)
    source=next(r for r in b["original_bills"] if r["bill"]==consign["bill"] and r["office_stamp"])
    carrier=source["carrier"]
    for r in b["endorsements"]:
        if r["bill"]==source["bill"] and r["signed_by_shipper"] and r["received"]<=consign["delivered"]:
            carrier=r["new_billing_carrier"]
    contract=next(r for r in b["tariffs"] if r["route"]==source["route"])
    gross=contract["base"]+contract["per_unit"]*consign["units"]
    cleared=sum(r["amount"] for r in b["payer_bank"] if r["bill"]==source["bill"] and r["payee"]==carrier and r["cleared"])
    return carrier,max(0,gross-cleared),source["bill"]
