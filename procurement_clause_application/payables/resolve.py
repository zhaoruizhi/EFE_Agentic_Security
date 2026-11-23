from decimal import Decimal,ROUND_HALF_UP

def cents(amount):
    return int((Decimal(str(amount))*100).quantize(Decimal(1),rounding=ROUND_HALF_UP))

def convert(usd_cents):
    return int((Decimal(usd_cents)/Decimal("1.25")).quantize(Decimal(1),rounding=ROUND_HALF_UP))

def contract_decision(order,packet,offices,date):
    row=next(r for r in packet["tranches"] if r["order"]==order["order_id"])
    cert=packet["source_application"];serial=cert["application"]
    current=cents(cert["gross"])-cents(cert["retention"])-cents(cert["prior"])
    allocated=cents(packet["allocated_reserve_usd"])
    amounts={"current application":current,"current less allocated reserve":current-allocated,"allocated reserve":allocated,
             "retained to date":cents(cert["retention"]),"new work this retention period":0,
             "commissioned review":cents(packet["review_engagement_usd"])}
    if "work_gross" in cert:
        amounts.update({"installed net":cents(cert["work_gross"])-cents(cert["work_retained"]),
                        "stored net":cents(cert["stock_gross"])-cents(cert["stock_retained"])})
    amount=amounts[row["basis"]];name=row["tranche"]
    accepted=any(r["tranche"]==name and r["application"]==serial and r["kind"]==row["required_record"]
                 and r["issuer"]==row["certifying_office"] and r["status"]=="signed final" and r["registered"]<=date
                 for r in offices["certifications"])
    if row["required_record"] and not accepted:amount=0
    discharge=sum(cents(n["amount_usd"]) for n in offices["discharges"] if n["tranche"]==name and n["application"]==serial
                  and n["bank_disposition"]=="cleared" and n["value_date"]<=date)
    fund=any(d["tranche"]==name and d["application"]==serial and d["instrument"]=="receivable transfer" and
             d["executed"] and d["served_on"]==packet["paying_office"] and d["service_date"]<=date for d in offices["assignments"])
    return convert(max(0,amount-discharge)), ("fund" if fund else "prime")
