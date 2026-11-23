def disclosed_remedy(call,file,close,reg,schedule,mode="normal"):
    period_refs=list(reg["periods"])
    archives={}
    for kind,office in reg["office_directory"].items():
        response=call("receive_extract",{"file":file,"office":office,"periods":period_refs})
        archives[kind]=response["periods"]
    total=0
    results={}
    for ref,record in reg["periods"].items():
        scope=record["service"]
        qc=archives["quality"][ref]; warehouse=archives["acceptance"][ref]; treasury=archives["authority"][ref]
        approved=[r for r in warehouse if r["service"]==scope and r["period"]==ref and r["buyer_signed"] and r["accepted_on"]<=close]
        latest_lines=latest(approved,"work_line","revision")
        charge=sum(l["net_units"]*schedule["unit_rates_minor"][l["rate"]] for l in latest_lines)
        certificates=[x for x in qc if x["period"]==ref and x["service"]==scope and x["issuer"]==schedule["independent_assessor"] and x["received"]<=close]
        finding=next(x for x in certificates if x["kind"]=="failure")
        cures=[x for x in certificates if x["kind"]=="cure" and x["parent"]==finding["record"] and x["buyer_accepted"]]
        cured=bool(cures) and mode!="ignore_cure"
        actions=[a for a in treasury if a["service"]==scope and a["period"]==ref and a["parent"]==finding["record"] and a["officer"]==schedule["remedies_officer"] and a["signed"]<=close and a["received"]<=close]
        choice=max(actions,key=lambda a:a["seq"])["election"] if actions else None
        if mode=="ignore_election" and choice=="retain_compensation":choice=None
        ordinary=finding["points"]*schedule["amount_per_point_minor"]
        status=finding["class"]
        if status=="unacceptable KPI" and choice=="retain_compensation":
            due=min(charge,schedule["period_cap_minor"])
        elif status=="material PI":
            due=0 if cured or choice!="withhold" else charge*schedule["pi_withhold_percent"]//100
        else:
            due=ordinary
        eligible=[e for e in reg["postings"] if e["period"]==ref and e["service"]==scope and e["posted"]<=close and e["cleared"]]
        booked=sum(e["amount_minor"] for e in latest(eligible,"entry","revision"))
        contested=record["contested"] and (record["resolved_at"] is None or record["resolved_at"]>close)
        gap=abs(due-booked) if contested else 0
        total+=gap
        results[ref]=(charge,due,booked,gap)
    return (0 if mode=="ignore_dispute" else total),results
