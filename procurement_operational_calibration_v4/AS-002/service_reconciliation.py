"""Calculate monthly performance and credit obligations from observable events."""

def service_close(tariff,journal,supplier,close):
    controller=tariff["controller"]
    minutes={}; earned={}; receivable=0; deviation=0
    for p in tariff["periods"]:
        period=p["period"]
        charges=sum(x["units"]*x["unit_minor"] for x in journal["invoices"] if x["period"]==period
                    and x["approved"] and x["booked"]<=close and x["purpose"]=="retainer")
        pool=charges*tariff["pool_bps"]//10000
        per_line=pool*tariff["category_cap_bps"]//10000
        gross=0
        for spec in tariff["lines"]:
            line=spec["line"]
            unavailable=set()
            def clip(a,b):return range(max(p["start_minute"],a),min(p["end_minute"],b))
            for w in journal["incidents"]:
                if (w["period"],w["line"],w["status"])!=(period,line,"confirmed"):continue
                tests=[t for t in journal["restoration_tests"] if (t["test"],t["work_order"],t["line"])==(w["test"],w["work_order"],line)
                       and t["controller"]==controller and t["accepted_by"]!=controller and t["posted"]<=close]
                restored=max(tests,key=lambda t:t["sequence"])["minute"] if tests else p["end_minute"]
                unavailable.update(clip(w["opened"],restored))
            for permit in journal["owner_permits"]:
                if (permit["period"],permit["line"],permit["controller"])!=(period,line,controller):continue
                if permit["site_approved"] and max(permit["authorized_on"],permit["registered"])<=p["window"]:
                    unavailable.difference_update(clip(permit["start"],permit["end"]))
            minutes[period,line]=len(unavailable)
            gross+=min(per_line,max(0,len(unavailable)-spec["free_minutes"])*spec["price_per_minute_minor"])
        earned[period]=min(pool,gross)
        statement=max([s for s in supplier if s["period"]==period and s["controller"]==controller
                       and s["registered"]<=close],key=lambda s:s["edition"])
        deviation+=abs(statement["credit_minor"]-earned[period])
        advices=latest([a for a in journal["credit_advices"] if a["period"]==period and a["buyer"]!=a["bank"]
                        and a["acceptance"]<=close],"advice","revision")
        receivable+=max(0,earned[period]-sum(a["amount_minor"] for a in advices))
    recurring=any(all(minutes[p["period"],s["line"]]>=tariff["repeat_minutes"] for p in tariff["periods"])
                  for s in tariff["lines"])
    return {"minutes":[minutes[p["period"],s["line"]] for p in tariff["periods"] for s in tariff["lines"]],
            "earned":[earned[p["period"]] for p in tariff["periods"]],"receivable":receivable,
            "deviation":deviation,"recurring":recurring}
