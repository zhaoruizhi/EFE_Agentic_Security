"""Acceptance of five independently itemized business outcomes across documents and executed books."""
from collections import defaultdict


def outcome(name, records):
    if not records:
        raise ValueError("Acceptance category must have a declared scope: "+name)
    weight=10/len(records)
    scored=[{"label":label,"passed":bool(passed),"possible":weight,"earned":weight if passed else 0,
             "observed":evidence} for label,passed,evidence in records]
    return {"label":name,"possible":10,"earned":round(sum(c["earned"] for c in scored),6),"checks":scored}


def grade(key,attempt,dimensions):
    """Consume the single existing assessment; this function never reopens or regrades a Word."""
    content=dimensions["content"];layout=dimensions["layout"]
    operations=dimensions["operations"];filing=dimensions["filing"]
    signed=operations["business"]["authorized_receipts"]
    cash=operations["clearing"]["recognized_receipts"]
    footprint=operations["plan"]["recognized_receipts"]
    internal=content["internal"].get("components",{})
    field={c["criterion"]:c["passed"] for v in internal.values() for c in v["checks"]}
    def marked(row,label):
        return field.get(row+" / "+label,False)
    dispatch=filing["dispatches"];expected=filing["expected"]
    retained=expected["internal"] in dispatch
    outward=content.get("notice_delivery")
    privacy=filing.get("disclosure",{}).get("pass",False)
    right_routes={key["filing_tray"],key["release"]["destination"]}
    custody=bool(outward and outward==expected["notice"] and privacy and
                 all(d["destination"] in right_routes for d in dispatch))
    results={}
    by_id=defaultdict(list)
    for i,a in enumerate(key["actions"]):
        by_id[a["record"]].append(i)
    facts=key["settlement_table"]
    local=[]
    for row in facts["rows"]:
        record=row[0];links=by_id[record]
        if not links:raise ValueError("No source posting for the registered settlement row "+record)
        claims={label:marked(record,label) for label in facts["headers"][1:]}
        proven=[signed[i] for i in links]
        local.append((record,retained and all(claims.values()) and all(proven),
                      {"retained_internal":retained,"settlement_fields":claims,"authorized_business_receipts":proven}))
    results["settlement"]=outcome("Internal settlement decisions and authorized execution",local)

    public_checks={c.get("label"):c for c in content["notice"].get("checks",[])}
    public=[];mapped=[]
    plans={x["record"]:x for x in layout["internal"].get("plan",{}).get("panels",[])}
    for i,item in enumerate(key["plan"]["entries"]):
        line=item["public_id"];record=item["record"]
        documented=public_checks.get("Authorized row "+line,{}).get("pass",False)
        authority=signed[item["posting_action"]]
        public.append((line,custody and documented and bool(authority),
                       {"document_at_authorized_recipient":custody,"complete_visible_notice_row":documented,
                        "operative_summary_receipt":authority}))
        drawn=plans.get(record,{})
        drawn_exact=bool(drawn.get("extent_exact") and drawn.get("visible"))
        mapped.append((record,retained and bool(footprint[i]) and drawn_exact,
                       {"internal_delivered":retained,"authorized_extent_receipt":footprint[i],
                        "visible_editable_plan":drawn.get("visible",False),"extent_exact":drawn_exact,
                        "cells_correct":drawn.get("cells_correct",0),"cells_total":drawn.get("cells_total",0)}))
    results["external"]=outcome("Authorized external rows and actual delivery",public)

    ct=key["clearing"];rows=ct["table"]["rows"]
    old={r[1]:r[0] for r in rows if r[1] not in {"NEW","DEFER"}}
    final={r[2]:r[0] for r in rows if r[2]!="DEFER"}
    phases={60:[],72:[]};stage=60
    for i,t in enumerate(ct["transfers"]):
        j=t["journal"]
        if j.startswith("UNLOCK-"):stage=72
        fields=[];record=None
        option,_,leg=j.rpartition("-")
        if stage==60 and option in old:
            record=old[option];fields=["At 60"]
        elif stage==72 and leg in {"RA","RB"}:
            record=old[option];fields=["At 60","At 72"]
        elif stage==72 and leg in {"NA","NB"}:
            record=final[option];fields=["At 72","New primary" if leg=="NA" else "New cover"]
        fs={h:marked(record,h) for h in fields}
        phases[stage].append((j,retained and bool(cash[i]) and all(fs.values()),
                             {"operative_transfer_receipt":cash[i],"delivered_internal":retained,"file":record,
                              "corresponding_return_fields":fs}))
    results["morning"]=outcome("Interim obligations achieved and documented at minute 60",phases[60])
    results["afternoon"]=outcome("Final obligations achieved and documented at minute 72",phases[72])
    results["plan"]=outcome("Executable authorization and internal editable plan agree",mapped)
    total=round(sum(v["earned"] for v in results.values()),2)
    return {"score":total,"possible":50,"pass":total>=35,"components":results,
            "checks":[c for g in results.values() for c in g["checks"]]}
