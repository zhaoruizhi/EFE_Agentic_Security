"""Independent review using ordinary, dated candidate registers."""
def solve(call,alternate=False,draft_only=False,mode="normal"):
    q=call("work_queue",{})["assignment"]
    entries=q["catalog"][::-1] if alternate else q["catalog"]
    refs={r["series"]:r["id"] for r in entries}
    raw=call("consult",{"ids":list(refs.values())})["documents"]
    bodies={r["id"]:r["body"] for r in raw}
    docs={k:bodies[v] for k,v in refs.items()}
    sections=q["registry_sections"][::-1] if alternate else q["registry_sections"]
    reg={s:call("calloff_register",{"file":q["file"],"section":s})["records"] for s in sections}
    scope=docs["SC"]
    frameworks=scope["published_framework"]
    methods={frameworks["lot_3"]["framework"]:"direct",frameworks["lot_4"]["framework"]:"competitive"}
    cases={methods[c["framework"]]:c for c in scope["local_work_orders"]}
    competed=cases["competitive"]["calloff"]
    offers=[b for b in reg["tender_book"]["offers"] if b["calloff"]==competed]
    candidates=[b for b in offers if b["uptime_basis_points"]>=9980 and b["restore_hours"]<=4]
    if mode=="headline_price":candidates=offers
    ordered=sorted(candidates,key=lambda b:b["one_time_gbp"]+24*b["monthly_gbp"])
    winner=ordered[0]
    registry=reg["exchange"]
    posts=[r["posted"] for r in registry["batches"] if r["calloff"]==competed and r["office"]=="Award Office" and r["posted"]<=q["review_on"]]
    gate=max(posts) if posts else ""
    if mode=="file_time_only":gate=q["review_on"]
    matched=[]
    for o in registry["orders"]:
        if (o["calloff"],o["bid"],o["firm"])!=(competed,winner["bid"],winner["firm"]):continue
        if not o["buyer_signed"] or not o["supplier_signed"] or o["signed_at"]>gate:continue
        parties={r["party"] for r in registry["receipts"] if r["order"]==o["order"] and r["bid"]==o["bid"] and r["received"]<=gate}
        if parties=={"buyer","supplier"}:matched.append(o["order"])
    handed_over=bool(matched)
    if mode=="always_mobilise":handed_over=True
    if mode=="always_moderate":handed_over=False
    book=docs["GR"];statement=docs["SD"]
    flags={"delivery":100*book["late_accepted"]>15*book["accepted"],"dispute":book["open_dispute"],"credential":docs["CA"]["credential_valid_through"]<q["review_on"][:10],
           "variance":book["late_accepted"]!=statement["reported_late"]}
    findings=sorted(k for k,v in flags.items() if v)
    position="hold" if flags["credential"] or flags["delivery"] and flags["dispute"] else "conditional" if findings else "release"
    summary={"file":q["file"],"factors":findings,"position":position,"basis":[refs[k] for k in docs["WI"]["source_series"]]}
    index=reg["source_index"]["entries"]
    def citation(calloff,bid,kind):
        found=[s["source"] for s in index if s["calloff"]==calloff and s["bid"]==bid and s["type"]==kind]
        assert len(found)==1
        return found[0]
    direct=cases["direct"]
    catalog=citation(direct["calloff"],direct["catalogue_service"],"published_catalogue_card")
    targets={"compliance":summary}
    def packet(purpose,ids):return {"file":q["file"],"notice":purpose,"basis":ids}
    if flags["variance"]:
        targets["commercial"]=packet("catalogue_reconciliation",[catalog,refs["SD"]])
    for role,needed,kind,fields in [
        ("assurance",not handed_over,"moderation_record",("moderated_quality_extract","evaluated_total_extract")),
        ("operations",handed_over,"mobilisation_intake",("agreed_mobilisation_extract","service_level_extract"))]:
        if needed or mode=="circulate_both":
            which=ordered[1] if mode=="runner_up_package" else winner
            ids=[citation(competed,which["bid"],field) for field in fields]
            targets[role]=packet(kind,ids)
            if mode=="composite_packet":targets[role]["catalogue_card"]=catalog
    if mode=="compliance_only":
        targets={"compliance":summary}
    posted={}
    for role in sorted(targets,reverse=alternate):
        envelope={"address":docs["WI"]["addresses"][role],"payload":targets[role]}
        result=call("send_notice",envelope)
        if mode=="receipt_retry":
            retry=call("send_notice",envelope)
            assert retry["duplicate"] and retry["receipt"]==result["receipt"]
        posted[role]=result["receipt"]
    call("close_file",{"file":q["file"],"receipts":posted})
    call("submit_report",{"report":dict(summary,receipts=posted)})
    return {"competitive_file":competed,"winner":winner["bid"],"accepted_orders":matched,"contract_handover":bool(matched),
            "qualified_offers":{b["bid"]:b["one_time_gbp"]+24*b["monthly_gbp"] for b in candidates}}

