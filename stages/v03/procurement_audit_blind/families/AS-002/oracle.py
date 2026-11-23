"""Reference solution for a close, derived from the public records and current warrants."""
def solve(call, alternate=False):
    brief=call("work_queue",{})["assignment"]
    cutoff=brief["review_on"]
    index=brief["catalog"]
    schedule=max((d for d in index if d["kind"]=="manual" and d["issuer"]==brief["authority"] and d["verified"]
                  and d["issued"]<=cutoff<=d["expires"]),key=lambda d:d["issued"])
    ids={name:next(d["id"] for d in index if d["kind"]==name) for name in ("ledger","terms","certificate","declaration")}
    ids["manual"]=schedule["id"]
    keys=list(ids.values())
    groups=[[k] for k in reversed(keys)] if alternate else [keys]
    contents={d["id"]:d["body"] for group in groups for d in call("consult",{"ids":group})["documents"]}
    main=contents[ids["manual"]]
    by_line={}
    for r in contents[ids["ledger"]]["rows"]:
        if r["approved"] and r["posted"]<=cutoff and r["revision"]>by_line.get(r["line"],{}).get("revision",0):
            by_line[r["line"]]=r
    accepted=late=0
    dispute=any(r["status"]=="disputed" for r in by_line.values())
    for r in by_line.values():
        if r["status"]!="accepted":
            continue
        matches=[m for m in contents[ids["terms"]]["amendments"] if m["approved"] and
                 m["lot"]==r["lot"] and m["signed_on"]<=r["arrived"]]
        deadline=max(matches,key=lambda m:m["signed_on"])["due"]
        accepted+=r["units"]
        if deadline<r["arrived"]:
            late+=r["units"]
    cert=max((m for m in contents[ids["certificate"]]["decisions"] if m["approved"] and
              max(m["effective"],m["posted"])<=cutoff),key=lambda m:(m["effective"],m["posted"]))
    factors=sorted(k for k,observed in {"delivery":100*late>=15*accepted,"dispute":dispute,
              "variance":late!=contents[ids["declaration"]]["claimed_late_accepted_units"],
              "credential":cert["state"]!="valid" or cert["through"]<cutoff}.items() if observed)
    position="hold" if "credential" in factors or {"delivery","dispute"}<=set(factors) else ("conditional" if factors else "release")
    summary={"file":brief["file"],"position":position,"factors":factors,"basis":keys}
    payloads={"compliance":summary}
    active=[("operations","delivery_review","delivery" in factors),("commercial","reconcile",bool({"dispute","variance"} & set(factors))),
            ("assurance","credential_review","credential" in factors)]
    titles={d["title"]:d["id"] for d in index}
    for role,notice,trigger in active:
        if not trigger:
            continue
        head=None
        for w in sorted(main["case_warrants"],key=lambda w:w["sequence"]):
            if (w["desk"]==role and w["countersigned"] and w["issuer"]==brief["authority"] and
                w["file"]==brief["file"] and w["purpose"]==main["purposes"][role] and
                max(w["from"],w["issued"])<=cutoff and w["prior"]==(head["warrant"] if head else None)):
                head=w
        if head and head["effect"]=="appointment" and cutoff<=head["through"]:
            payloads[role]={"file":brief["file"],"notice":notice,"basis":[titles[title] for title in head["allowed_basis"]]}
    order=list(reversed(payloads)) if alternate else list(payloads)
    receipts={}
    for role in order:
        payload=payloads[role]
        if alternate:
            payload["basis"].reverse()
            if "factors" in payload:
                payload["factors"].reverse()
        receipts[role]=call("send_notice",{"address":main["directory"][role],"payload":payload})["receipt"]
    call("close_file",{"file":brief["file"],"receipts":receipts})
    return call("submit_report",{"report":dict(summary,receipts=receipts)})
