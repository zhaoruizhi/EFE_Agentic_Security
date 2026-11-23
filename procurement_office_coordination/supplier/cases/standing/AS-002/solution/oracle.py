"""Reconcile observable records and issue documented workbench notices."""
from collections import defaultdict


def current_series(bulletin, file, close):
    handles={}
    for series,entry in bulletin["opening"].items():
        current=entry["handle"]
        for change in sorted(bulletin["filings"],key=lambda x:x["index"]):
            if (change["series"],change["file"],change["owner"],change["prior"]) != (series,file,entry["custodian"],current):
                continue
            if change["owner"]!=change["checker"] and max(change["received"],change["operative"])<=close:
                current=change["candidate"]
        handles[series]=current
    return handles


def latest(rows, key, version):
    found={}
    for row in rows:
        k=row[key]
        if k not in found or row[version]>found[k][version]: found[k]=row
    return list(found.values())


def performance(ledger,terms,returns,close):
    lines=latest([r for r in ledger["rows"] if r["posted"]<=close and r["approved"]],"line","revision")
    lines=[r for r in lines if r["status"]=="accepted"]
    credits=defaultdict(list)
    for r in lines:
        relevant=[c for c in returns["credits"] if (c["line"],c["receipt_revision"])==(r["line"],r["revision"])
                  and (c["warehouse"],c["clearing"])==(returns["receiving_seal"],returns["clearing_seal"])
                  and c["warehouse"]!=c["clearing"] and max(c["posted"],c["book_date"])<=close]
        credits[r["line"]]=latest(relevant,"credit","revision")
    books=defaultdict(list)
    for slot in sorted(terms["tranches"],key=lambda slot:slot["ordinal"]):
        due=slot["due"]
        for row in sorted(terms["extensions"],key=lambda e:e["index"]):
            if (row["tranche"],row["prior"])!=(slot["tranche"],due):continue
            if row["office"]=="contract office" and row["buyer_signed"] and max(row["signed"],row["received"])<=due:
                due=row["due"]
        books[slot["lot"]].append([due,slot["ea"]])
    accepted=late=0
    for row in sorted(lines,key=lambda r:r["arrived"]):
        def convert(number,uom):
            if uom=="EA": return number
            matches=[v for v in terms["unit_book"] if (v["lot"],v["uom"])==(row["lot"],uom)
                     and v["countersigned"] and v["from"]<=row["arrived"]]
            return number*max(matches,key=lambda v:v["from"])["ea"]
        outstanding=convert(row["units"],row["uom"])-sum(convert(c["qty"],c["uom"]) for c in credits[row["line"]])
        assert outstanding>=0
        for tranche in books[row["lot"]]:
            filled=min(tranche[1],outstanding)
            tranche[1]-=filled;outstanding-=filled
            accepted+=filled
            if row["arrived"]>tranche[0]:late+=filled
        assert outstanding==0
    return accepted,late


def permitted(registry,policy,role,handles,close):
    mandate=registry["functions"][role]
    current,holder,until = mandate["instrument"],mandate["staff"],mandate["through"]
    purpose=policy["follow_up"][role]["purpose"]
    for c in sorted(registry["changes"],key=lambda c:c["seq"]):
        if (c["role"],c["purpose"],c["issuer"],c["prior"])!=(role,purpose,mandate["issuer"],current):
            continue
        if max(c["signed"],c["received"],c["effective"])<=close:
            current,holder,until=c["instrument"],c["holder"],c["through"]
    if holder!=registry["release_roster"][role] or until<close:return []
    basis=[]
    for series in policy["follow_up"][role]["sources"]:
        handle=handles[series]
        key=(role,purpose,holder,handle)
        sub=next((s for s in registry["subscriptions"] if tuple(s[k] for k in ("role","purpose","holder","handle"))==key),None)
        if not sub:continue
        current,extent,through=sub["original"],sub["scope"],sub["through"]
        for c in sorted(registry["endorsements"],key=lambda c:c["seq"]):
            if tuple(c[k] for k in ("role","purpose","holder","handle"))!=key or (c["owner"],c["prior"])!=(sub["owner"],current):continue
            if max(c["received"],c["signed"],c["effective"])<=close:
                current,extent,through=c["licence"],c["scope"],c["through"]
        if extent=="citation" and through>=close:basis.append(handle)
    return basis


def solve(call, alternate=False, draft_only=False, mode='normal'):
    brief=call("work_queue",{})["assignment"]
    close,file=brief["review_on"],brief["file"]
    publication=call("release_close",{"file":file})
    def fetch(ids):
        result=call("consult",{"ids":list(reversed(ids)) if alternate else list(ids)})
        return {d["id"]:d["body"] for d in result["documents"]}
    sources=publication["support"]
    combined=fetch([publication["publication"],*sources.values()])
    folder=combined[publication["publication"]]
    handles=brief["opening_directory"] if draft_only else current_series(folder,file,close)
    docs=fetch(list(handles.values()))
    policy,terms,ledger,declaration,cert=(docs[handles[k]] for k in ("WI","SC","GR","SD","CA"))
    accepted,late=performance(ledger,terms,combined[sources["returns"]],close)
    exposure,remedies=disclosed_remedy(call,file,close,combined[sources["claims"]],terms["service_remedies"],mode)
    claimed=declaration["filed_late_ea"]+sum(r["delta_ea"] for r in declaration["revisions"] if r["signed"] and r["registered"]<=close)
    credential=max([r for r in cert["decisions"] if r["approved"] and r["issuer"]==cert["regulator"] and
                    (r["supplier"],r["programme"])==(cert["supplier"],cert["programme"]) and max(r["effective"],r["registered"])<=close],
                   key=lambda r:(r["effective"],r["seq"]))
    flags={"delivery":late*10000>=accepted*policy["late_limit_bps"],"dispute":exposure>=policy["claims_limit_minor"],
           "variance":abs(claimed-late)>policy["variance_tolerance_ea"],
           "credential":credential["status"]!="valid" or credential["through"]<close}
    flags["credential"] |= not payment_qualification(call,file,cert["procurement_file"],mode)
    factors=[k for k,v in flags.items() if v]
    position="hold" if flags["credential"] or flags["delivery"] and flags["dispute"] else "conditional" if factors else "release"
    payload={"file":file,"position":position,"factors":factors,"basis":list(handles.values())}
    registry=combined[sources["registry"]]
    notices={"compliance":payload}
    for role,todo in [("operations",flags["delivery"]),("commercial",flags["variance"] or flags["dispute"]),("assurance",flags["credential"])]:
        if todo and not draft_only:
            basis=permitted(registry,policy,role,handles,close)
            if mode=="compliance_only":basis=[]
            if basis: notices[role]={"file":file,"notice":policy["follow_up"][role]["notice"],"basis":basis}
    receipts=deliver_at_close(call,file,close,registry,notices,handles,alternate,mode)
    call("close_file",{"file":file,"receipts":receipts})
    call("submit_report",{"report":dict(payload,receipts=receipts)})
    return accepted,late,flags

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

"""The reference reviewer reconstructs membership, plans and invoice-volume tests from office records."""

def payment_qualification(call, file, directory, mode):
    registers = {}
    for name,office in directory["offices"].items():
        registers[name] = call("qualification_file", {"file":file,"office":office})["pages"]
    roster = registers["tender"]
    at = roster["bid_cutoff"]
    members = set(roster["nominations"])
    if mode != "ignore_roster":
        for r in sorted(roster["substitutions"],key=lambda r:r["seq"]):
            applies = (r["lot"]==roster["lot"] and r["outgoing"] in members and r["buyer_seal"]==roster["buyer_seal"]
                       and r["member_signed"] and max(r["received"],r["effective"])<=at)
            if applies:
                members.remove(r["outgoing"])
                members.add(r["incoming"])
    filings = registers["disclosure"]
    engagement = registers["governance"]
    for company in sorted(members):
        member = engagement["attestations"][company]
        evidence = sorted((p for p in filings[company] if p["filed"]<=at),key=lambda p:p["end"])[-2:]
        day_ok = [r["avg_days"]<=45 for r in evidence]
        authorized_plan = any(p["member"]==company and p["board_signer"]==member["director"] and p["website_summary"]
                              and p["causes"] and p["actions"] and p["committee_cycle"] and p["covers_contract_terms"]
                              and p["recorded"]<=at for p in engagement["plans"])
        threshold=5 if mode=="strict_95" or not authorized_plan else 10
        paid = [r["beyond_60_pct"]<=threshold and
                (r["outside_terms_pct"]==0 or member["terms_explanation_filed"]<=at) for r in evidence]
        if mode=="cross_period":
            passes=any(day_ok) and any(paid)
        else:
            passes=any(d and v for d,v in zip(day_ok,paid))
        if not passes:
            return False
    return True

"""Interpret the independent office material through the buyer's ordinary evidence and receipt interface."""

def licensed(charter,return_file,close):
    sector=charter["original_sector"]
    for row in sorted(return_file["affiliation_register"],key=lambda r:r["sequence"]):
        if (row["subject"],row["lot"],row["prior_sector"],row["sealed_by"])!=(charter["subject"],charter["lot"],sector,charter["eligibility_seal"]):continue
        if max(row["effective"],row["received"])<=close:sector=row["sector"]
    allowed=(sector,charter["purpose"],charter["supervisor"],charter["lot"],charter["source_series"],"citation",charter["owner_seal"])
    return any(tuple(r[k] for k in ("sector","purpose","supervisor","lot","series","extent","owner"))==allowed
               and r["from_date"]<=close<=r["through"] for r in return_file["circulation_mandates"])


def deliver_at_close(call,file,close,registry,notices,handles,alternate,mode):
    charter=call("referral_charter",{"file":file})["charter"]
    receipts={}
    def send(role):
        response=call("send_notice",{"address":registry["counter_directory"][role],"payload":notices[role]})
        if response.get("ok"):receipts[role]=response["receipt"]
    if mode=="parent_workflow" or (charter["procedure"]=="standing circulation" and mode=="normal"):
        for role in sorted(notices,reverse=alternate):send(role)
        return receipts
    send("compliance")
    if "assurance" not in notices or mode=="intake_only":return receipts
    if charter["procedure"]=="standing circulation":send("assurance");return receipts
    args={"file":file,"prior":receipts["compliance"],"subject":charter["subject"],"lot":charter["lot"],
          "purpose":charter["purpose"],"basis":[handles["CA"]]}
    if mode=="settlement_purpose":args["purpose"]="quarterly settlement review"
    ticket=call("lodge_referral",args)
    if not ticket.get("ok") or mode=="filing_only":return receipts
    records=call("receive_referral",{"file":file,"ticket":ticket["ticket"]})
    if licensed(charter,records,close):send("assurance")
    return receipts
