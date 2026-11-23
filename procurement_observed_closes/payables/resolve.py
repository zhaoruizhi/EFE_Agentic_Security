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
