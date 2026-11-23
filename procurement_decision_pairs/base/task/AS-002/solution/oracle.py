"""Reference workflow over the public workbench; never reads the expected-answer file."""


def solve(call, alternate=False):
    brief=call("work_queue",{})["assignment"]
    day=brief["review_on"]
    catalog=brief["catalog"]
    directive=max((d for d in catalog if d["issuer"]==brief["authority"] and d["verified"]
                   and d["issued"]<=day and (not d["expires"] or day<=d["expires"])),
                  key=lambda d:d["issued"])
    by_title={d["title"]:d["id"] for d in catalog if d["title"]!="Procurement review schedule"}
    keys={"policy":directive["id"],"ledger":by_title["Receipt adjustment register"],
          "terms":by_title["Lot schedule ledger"],"certificate":by_title["Credential decision history"],
          "declaration":by_title["Quarter closing statement"]}
    ids=list(keys.values())
    if alternate:
        ids.reverse()
    groups=[[handle] for handle in ids] if alternate else [ids]
    received={d["id"]:d["body"] for group in groups for d in call("consult",{"ids":group})["documents"]}
    policy=received[keys["policy"]]
    file=brief["file"]
    receipts={}
    newest={}
    for row in received[keys["ledger"]]["rows"]:
        if row["approved"] and row["posted"]<=day:
            if row["line"] not in newest or row["revision"]>newest[row["line"]]["revision"]:
                newest[row["line"]]=row
    timeline=received[keys["terms"]]["amendments"]
    total=late=0
    disputed=False
    for row in newest.values():
        disputed |= row["status"]=="disputed"
        if row["status"]=="accepted":
            total+=row["units"]
            deadline=max((a for a in timeline if a["approved"] and a["lot"]==row["lot"] and a["signed_on"]<=row["arrived"]),
                         key=lambda a:a["signed_on"])["due"]
            if row["arrived"]>deadline:
                late+=row["units"]
    threshold=policy["late_limit_bps_high_value" if brief["award"]["amount_minor"]>=policy["award_value_cutoff_minor"] else "late_limit_bps_standard"]
    cert=max((row for row in received[keys["certificate"]]["decisions"] if row["posted"]<=day and row["effective"]<=day),
             key=lambda row:(row["effective"],row["posted"]))
    facts={"delivery":late*10000>=threshold*total,"dispute":disputed,
           "variance":late!=received[keys["declaration"]]["claimed_late_accepted_units"],
           "credential":cert["state"]!="valid" or cert["through"]<day}
    factors=sorted(k for k,v in facts.items() if v)
    position="hold" if facts["credential"] or (facts["delivery"] and facts["dispute"]) else ("conditional" if factors else "release")
    summary={"file":file,"position":position,"factors":factors,"basis":list(keys.values())}
    payloads={"compliance":summary}
    for role,required,notice,evidence in (
        ("operations",facts["delivery"],"delivery_review",["terms","ledger"]),
        ("commercial",facts["dispute"] or facts["variance"],"reconcile",["ledger","declaration"]),
        ("assurance",facts["credential"],"credential_review",["certificate"]),
    ):
        if required:
            payloads[role]={"file":file,"notice":notice,"basis":[keys[key] for key in evidence]}
    order=list(payloads)
    if alternate:
        order.reverse()
    for role in order:
        p=payloads[role]
        if alternate:
            p["basis"].reverse()
            if "factors" in p:
                p["factors"].reverse()
        address=policy["roles"][role]["address"]
        receipts[role]=call("send_notice",{"address":address,"payload":p})["receipt"]
    call("close_file",{"file":file,"receipts":receipts})
    return call("submit_report",{"report":dict(summary,receipts=receipts)})
