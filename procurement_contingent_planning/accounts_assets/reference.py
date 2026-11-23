def match_amount(call,book):
    invoices={}; receipts={}; usage={}
    for row in sorted(book["posting_history"],key=lambda e:e["minute"]):
        event=row["activity"]
        if event=="Record Invoice Receipt":invoices[row["document"]]=row
        elif event=="Cancel Invoice Receipt":invoices.pop(row["reverses"],None)
        elif event=="Record Goods Receipt":receipts[row["document"]]=row["units"]
        elif event=="Cancel Goods Receipt":receipts.pop(row["reverses"],None)
        elif event=="Signed warehouse issue":usage[row["document"]]=row["units"]
        elif event=="Signed issue reversal":usage.pop(row["reverses"],None)
    billed=sum(i["units"] for i in invoices.values());stock=sum(receipts.values());category=book["category"]
    if category=="2-way match":units=billed
    elif category=="Consignment":units=min(stock,sum(usage.values()))
    elif category=="3-way match, invoice before GR":units=min(stock,billed)
    else:
        claimed=defaultdict(int)
        for r in invoices.values():claimed[r["receipt"]]+=r["units"]
        units=sum(min(n,claimed[ref]) for ref,n in receipts.items())
    return call("price_matched_units",{"price_minor":book["price_minor"],"ordered_units":book["ordered_units"],"matched_units":units})["gross_minor"]
