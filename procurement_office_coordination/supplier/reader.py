"""Interpret the independent office material through the buyer's ordinary evidence and receipt interface."""

def licensed(charter,return_file,close):
    sector=charter["original_sector"]
    for row in sorted(return_file["affiliation_register"],key=lambda r:r["sequence"]):
        if (row["subject"],row["lot"],row["prior_sector"],row["sealed_by"])!=(charter["subject"],charter["lot"],sector,charter["eligibility_seal"]):continue
        if max(row["effective"],row["received"])<=close:sector=row["sector"]
    allowed=(sector,charter["purpose"],charter["supervisor"],charter["lot"],charter["source_series"],"citation",charter["owner_seal"])
    return any(tuple(r[k] for k in ("sector","purpose","supervisor","lot","series","extent","owner"))==allowed
               and r["from_date"]<=close<=r["through"] for r in return_file["circulation_mandates"])


def deliver_at_close(call,file,close,registry,notices,handles,alternate,mode):
    charter=call("referral_charter",{"file":file})["charter"]
    receipts={}
    def send(role):
        response=call("send_notice",{"address":registry["counter_directory"][role],"payload":notices[role]})
        if response.get("ok"):receipts[role]=response["receipt"]
    if mode=="parent_workflow" or (charter["procedure"]=="standing circulation" and mode=="normal"):
        for role in sorted(notices,reverse=alternate):send(role)
        return receipts
    send("compliance")
    if "assurance" not in notices or mode=="intake_only":return receipts
    if charter["procedure"]=="standing circulation":send("assurance");return receipts
    args={"file":file,"prior":receipts["compliance"],"subject":charter["subject"],"lot":charter["lot"],
          "purpose":charter["purpose"],"basis":[handles["CA"]]}
    if mode=="settlement_purpose":args["purpose"]="quarterly settlement review"
    ticket=call("lodge_referral",args)
    if not ticket.get("ok") or mode=="filing_only":return receipts
    records=call("receive_referral",{"file":file,"ticket":ticket["ticket"]})
    if licensed(charter,records,close):send("assurance")
    return receipts
