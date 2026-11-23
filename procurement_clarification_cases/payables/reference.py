def adjudicate(order, docs, offices, cutoff):
    division=order["division"]; component=order["component"]
    terms=next(x for x in offices["contract_administration"]["division_schedules"] if x["division"]==division)
    valid=[s for s in offices["quantity_survey"]["valuations"] if s["certificate"]==order["certificate"]
           and s["division"]==division and s["recorded"]<=cutoff and s["surveyor_signed"] and s["client_signed"]]
    cert=max(valid,key=lambda r:r["revision"])
    gross=cert["measured_minor"]-cert["disallowed_minor"]
    held=min(terms["retention_ceiling_minor"],gross*terms["retention_bps"]//10000)
    if component=="progress":
        amount=gross-held
        vest=cert["earned_through"]
    else:
        recognitions=[r for r in offices["contract_administration"]["releases"] if r["division"]==division
                      and r["recorded"]<=cutoff and r["client_signed"] and r["surveyor_signed"]]
        protection=max(recognitions,key=lambda r:r["revision"])["protection_minor"] if recognitions else held
        amount=max(0,held-protection)
        vest=terms["retention_cohort"]
    prior=sum(r["amount_minor"]*(1 if r["kind"]=="cleared_cash" else -1) for r in docs
              if r["kind"] in {"cleared_cash","cash_reversal"} and r["component"]==component
              and r["recorded"]<=cutoff and r["posted"])
    holder=terms["original_supplier"]
    for n in offices["legal_records"]["novations"]:
        if (n["division"]==division and n["from"]==holder and vest>=n["vesting_boundary"] and n["parties_concurred"]
            and any(r["instrument"]==n["ref"] and r["recorded"]<=cutoff and r["recognized"] for r in offices["contract_administration"]["novations"])):
            holder=n["to"]
    receipts=offices["paying_office"]["receipts"]+offices["contract_administration"]["deed_receipts"]
    latest=None
    for d in sorted(offices["legal_records"]["deeds"],key=lambda r:r["sequence"]):
        if not(d["division"]==division and d["component"] in (component,"both") and d["vest_from"]<=vest<=d["vest_through"]
               and d["signed"] and d["from"]==holder):continue
        seen={r["office"] for r in receipts if r["instrument"]==d["ref"] and r["copy_received"] and r["received"]<=cutoff}
        if seen!={"contract_administration","paying_office"}:continue
        if d["kind"]=="transfer":
            latest=d
            holder=d["to"]
        elif d["kind"]=="release" and latest and d["releases"]==latest["ref"] and d["to"]==latest["from"]:
            holder=d["to"];latest=None
    return max(0,amount-prior),holder
