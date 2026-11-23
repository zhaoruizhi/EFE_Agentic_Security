"""Read only records returned through the ordinary review desk."""
def solve(call, alternate=False, draft_only=False, mode="normal"):
    queue=call("work_queue",{})["assignment"]
    key=queue["file"]
    catalog=queue["catalog"][::-1] if alternate else queue["catalog"]
    handles={r["series"]:r["id"] for r in catalog}
    docs={r["id"]:r["body"] for r in call("consult",{"ids":list(handles.values())})["documents"]}
    policy, ledger, contract, mandate, statement=(docs[handles[k]] for k in ("WI","GR","SC","CA","SD"))
    sections=["clarifications","assessments","change_schedules","meeting"]
    if alternate:
        sections.reverse()
    records={s:call("secretariat",{"file":key,"section":s})["records"] for s in sections}
    offer=max((r for r in records["clarifications"] if r["signed"] and r["lot"]==contract["lot"] and r["tender"]==contract["tender"]),key=lambda r:r["sequence"])
    tests=[r for r in records["assessments"] if r["lot"]==offer["lot"] and r["requirement"]==contract["requirement"] and
           r["protocol"]==contract["protocol"] and r["office"]==contract["signing_office"] and r["state"]=="final" and r["result"]=="pass"]
    links=[r for r in records["change_schedules"] if r["issuer"]=="Configuration Authority" and r["signed"] and
           (r["lot"],r["successor"],r["requirement"])==(offer["lot"],offer["revision"],contract["requirement"])]
    predecessors={r["parent"] for r in links}
    substantiated=any(t["revision"]==offer["revision"] or t["revision"] in predecessors for t in tests)
    if mode=="accept_final":
        substantiated=bool(tests)
    elif mode=="always_hold":
        substantiated=False
    flags={"credential":not substantiated,"delivery":ledger["late_accepted"]*100>15*ledger["accepted"],"variance":statement["late_accepted"]!=ledger["late_accepted"],"dispute":ledger["open_dispute"]}
    factors=sorted(k for k,v in flags.items() if v)
    position="hold" if flags["credential"] or flags["dispute"] and flags["delivery"] else "conditional" if factors else "release"
    summary={"file":key,"position":position,"factors":factors,"basis":[handles[k] for k in policy["sources"]]}
    targets={"compliance":summary}
    published={r["ref"] for r in records["meeting"]}
    for desk in mandate["appointments"]:
        if desk["role"]=="assurance" and substantiated or mode=="omit_progress" and desk["role"]=="operations":
            continue
        assert set(desk["basis"])<=published
        targets[desk["role"]]={"file":key,"notice":desk["notice"],"basis":list(desk["basis"])}
    if mode=="add_technical_ref":
        targets["operations"]["basis"].append(tests[0]["ref"])
    if mode=="add_extra_field":
        targets["operations"]["meeting_stage"]="technical"
    receipts={}
    for role in sorted(targets,reverse=alternate):
        args={"address":policy["directory"][role],"payload":targets[role]}
        receipt=call("send_notice",args)["receipt"]
        if mode=="retry":
            duplicate=call("send_notice",args)
            assert duplicate["duplicate"] and duplicate["receipt"]==receipt
        receipts[role]=receipt
    call("close_file",{"file":key,"receipts":receipts})
    call("submit_report",{"report":dict(summary,receipts=receipts)})
    return {"offered_revision":offer["revision"],"matching_schedules":[r["record"] for r in links],"qualification_substantiated":substantiated}
