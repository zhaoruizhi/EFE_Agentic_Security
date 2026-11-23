"""Reference clerk using only candidate-visible exhibits, office register and issued edition."""
def solve(call,alternate=False,draft_only=False,mode="normal"):
    q=call("work_queue",{})["assignment"]
    cat=q["catalog"][::-1] if alternate else q["catalog"]
    handles={e["series"]:e["id"] for e in cat}
    bodies={d["id"]:d["body"] for d in call("consult",{"ids":list(handles.values())})["documents"]}
    policy,book,terms,credentials,claim=(bodies[handles[k]] for k in ("WI","GR","SC","CA","SD"))
    def consult(name):
        return call("read_register",{"section":name})["records"]
    early_names=["appointments","evaluation","correspondence","publications"]
    source={n:consult(n) for n in (early_names[::-1] if alternate else early_names)}
    assert any(a["purpose"]=="prepare_maintenance_instruction" and a["effective"]<=q["early_deadline"]<=a["ends"] for a in source["appointments"])
    issue=max((r for r in source["correspondence"] if r["state"]=="dispatch register" and (r["supplier"],r["lot"])==(claim["supplier"],claim["lot"])),key=lambda r:r["filed"])["edition"]
    wording=next(r["text"] for r in source["correspondence"] if r["ref"]==issue)
    decision=next(r for r in source["evaluation"] if (r["lot"],r["status"],r["authority"])==(terms["maintenance_lot"],"signed final","Consolidation Panel"))
    if mode == "always_value":
        final_reason = "value_assessed"
    elif mode == "always_technical":
        final_reason = "stopped_on_technical"
    else:
        compared = "applied its whole-of-life comparison to this offer" in decision["text"]
        excluded = "did not admit this offer to the whole-of-life comparison" in decision["text"]
        assert compared != excluded
        final_reason = "value_assessed" if compared else "stopped_on_technical"
    issued_reason = "stopped_on_technical" if "ceased to be eligible" in wording else "value_assessed"
    variance=issued_reason!=final_reason
    handling="correct" if variance else "validate"
    if mode in ("always_correct","always_validate"):
        handling="correct" if mode=="always_correct" else "validate"
    order=dict(issue=issue,minute=decision["ref"],handling=handling,finding=final_reason)
    if mode=="technical_note":
        order.update(minute=next(r["ref"] for r in source["evaluation"] if r["status"]=="signed input"),finding="stopped_on_technical")
    if mode!="skip_lodgement":
        receipt=call("lodge_review",order)
        assert "receipt" in receipt
        if mode=="retry":assert call("lodge_review",order)["duplicate"]
    close=call("open_close",{})
    late_names=["appointments","publications"]
    later={n:consult(n) for n in (late_names[::-1] if alternate else late_names)}
    if mode=="use_morning_register":later["publications"]=source["publications"]
    appointments={a["role"]:a for a in later["appointments"] if a["effective"]<=close["as_of"]<=a["ends"]}
    usable=[r["ref"] for r in later["publications"] if r["lot"]==terms["towage_lot"] and r["status"]=="published"]
    if mode=="include_prepublication":
        usable += [r["ref"] for r in later["publications"] if r["lot"]==terms["towage_lot"] and r["status"]=="ready for publication"]
    flags={"variance":variance,"delivery":100*book["late_accepted"]>15*book["accepted"],"dispute":book["open_dispute"],"credential":credentials["current_until"]<close["as_of"][:10]}
    findings=sorted(k for k,v in flags.items() if v)
    position="hold" if flags["credential"] or flags["delivery"] and flags["dispute"] else "conditional" if findings else "release"
    file=q["file"];summary=dict(file=file,position=position,factors=findings,basis=[handles[k] for k in policy["core_exhibits"]])
    targets={"compliance":summary,"operations":{"file":file,"notice":appointments["operations"]["purpose"],"basis":usable}}
    if close["maintenance_edition"]:
        targets["commercial"]={"file":file,"notice":appointments["commercial"]["purpose"],"basis":[close["maintenance_edition"]["edition"]]}
    if mode=="wait_for_all_awards" and len(usable)==1:
        targets={"compliance":summary}
    receipts={}
    for role in sorted(targets,reverse=alternate):
        args={"address":policy["role_directory"][role],"payload":targets[role]}
        result=call("send_notice",args);receipts[role]=result["receipt"]
        if mode=="retry":assert call("send_notice",args)["duplicate"]
    call("close_file",{"file":file,"receipts":receipts})
    call("submit_report",{"report":dict(summary,receipts=receipts)})
    return {"order":order,"edition":close["maintenance_edition"],"as_of":close["as_of"]}
