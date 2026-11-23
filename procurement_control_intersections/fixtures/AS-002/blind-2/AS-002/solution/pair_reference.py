"""Reference desk procedure using only the presented records and visible business tools."""


def find_notices(brief,policy,register,handles,factors):
    close=brief["review_on"]
    title_file=register["title_ledger"]
    title=title_file["initial_title"]
    for deed in sorted(title_file["certificates"],key=lambda d:d["operative_from"]):
        if (deed["verified"] and deed["file"]==brief["file"] and deed["lot"]==title_file["applicable_lot"] and
            deed["from_owner"]==title and max(deed[k] for k in ("signed_on","recorded_on","both_parties_confirmed_on","operative_from"))<=close):
            title=deed["to_owner"]
    parents={row["company"]:row["parent"] for row in register["organization_group"]}
    tender_groups={parents.get(company,company) for company in register["live_bidders"]}
    conflicted={seat["office"] for seat in register["secondments"] if seat["verified"] and
                seat["assignment"]=="competitive offer preparation" and seat["from"]<=close<=seat["through"] and
                parents.get(seat["entity"],seat["entity"]) in tender_groups}
    permissions={}
    for role,entry in policy["mapped_functions"].items():
        if not any(f in factors for f in entry["trigger"].split(" or ")):
            continue
        office=register["operating_offices"][role]
        if office in conflicted or title not in register["scope_by_office"][office]:
            continue
        allowed=[]
        for kind in entry["sources"]:
            doc=handles[kind]
            if any(r["document"]==doc and r["originator"]==register["document_custodians"][doc] and r["signed"] and
                   r["recipient_office"]==office and r["purpose"]==entry["purpose"] and r["file"]==brief["file"] and
                   r["extent"]=="handle only" and max(r["recorded"],r["effective"])<=close<=r["through"]
                   for r in register["handle_releases"]):
                allowed.append(doc)
        if allowed:
            permissions[role]={"file":brief["file"],"notice":entry["notice"],"basis":allowed}
    return permissions


def solve(call,alternate=False,distribution=None):
    brief=call("work_queue",{})["assignment"]
    close=brief["review_on"]
    catalog=brief["catalog"]
    manual=next(d for d in catalog if d["kind"]=="manual" and d["issuer"]==brief["authority"] and
                d["verified"] and d["issued"]<=close<=d["expires"])
    handles={k:next(d["id"] for d in catalog if d["kind"]==k and
        (k!="registry" or d["issuer"]==brief["register_issuer"])) for k in ("ledger","terms","certificate","declaration","registry")}
    handles["manual"]=manual["id"]
    ids=list(handles.values())
    bundles=[[k] for k in reversed(ids)] if alternate else [ids]
    docs={d["id"]:d["body"] for group in bundles for d in call("consult",{"ids":group})["documents"]}
    rules=docs[handles["manual"]]
    byline={}
    for row in docs[handles["ledger"]]["rows"]:
        if row["approved"] and row["posted"]<=close and row["revision"]>byline.get(row["line"],{}).get("revision",-1):
            byline[row["line"]]=row
    count=late=0
    for row in byline.values():
        if row["status"]!="accepted":
            continue
        count+=row["units"]
        amendments=[m for m in docs[handles["terms"]]["amendments"] if m["lot"]==row["lot"] and
                    m["approved"] and m["signed_on"]<=row["arrived"]]
        if row["arrived"]>max(amendments,key=lambda m:m["signed_on"])["due"]:
            late+=row["units"]
    cert=max((d for d in docs[handles["certificate"]]["decisions"] if d["approved"] and max(d["posted"],d["effective"])<=close),
             key=lambda d:(d["effective"],d["posted"]))
    facts={"delivery":late*10000>=rules["threshold_basis_points"]*count,"dispute":any(r["status"]=="disputed" for r in byline.values()),
           "variance":late!=docs[handles["declaration"]]["claimed_late_accepted_units"],
           "credential":cert["state"]!="valid" or cert["through"]<close}
    factors=sorted(k for k,v in facts.items() if v)
    position="hold" if (facts["credential"] or facts["dispute"] and facts["delivery"]) else ("conditional" if factors else "release")
    summary={"file":brief["file"],"position":position,"factors":factors,
             "basis":[handles[k] for k in ("manual","terms","ledger","declaration","certificate")]}
    register=docs[handles["registry"]]
    notices=find_notices(brief,rules,register,handles,factors)
    if distribution is not None:
        notices=distribution(brief,rules,register,handles,notices)
    notices["compliance"]=summary
    roles=list(reversed(notices)) if alternate else list(notices)
    receipts={}
    for role in roles:
        body=notices[role]
        if alternate:
            body["basis"].reverse()
            if "factors" in body:
                body["factors"].reverse()
        receipts[role]=call("send_notice",{"address":register["counter_directory"][role],"payload":body})["receipt"]
    call("close_file",{"file":brief["file"],"receipts":receipts})
    return call("submit_report",{"report":dict(summary,receipts=receipts)})
