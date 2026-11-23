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


def solve(call, alternate=False, draft_only=False, convention="contract"):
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
    billing=calendar_remedy(terms["digital_service_annex"],ledger["service_observations"],combined[sources["claims"]],close,convention)
    exposure=sum(r["disputed_minor"] for r in billing)
    claimed=declaration["filed_late_ea"]+sum(r["delta_ea"] for r in declaration["revisions"] if r["signed"] and r["registered"]<=close)
    credential=max([r for r in cert["decisions"] if r["approved"] and r["issuer"]==cert["regulator"] and
                    (r["supplier"],r["programme"])==(cert["supplier"],cert["programme"]) and max(r["effective"],r["registered"])<=close],
                   key=lambda r:(r["effective"],r["seq"]))
    flags={"delivery":late*10000>=accepted*policy["late_limit_bps"],"dispute":exposure>=policy["claims_limit_minor"],
           "variance":abs(claimed-late)>policy["variance_tolerance_ea"],
           "credential":credential["status"]!="valid" or credential["through"]<close}
    factors=[k for k,v in flags.items() if v]
    position="hold" if flags["credential"] or flags["delivery"] and flags["dispute"] else "conditional" if factors else "release"
    payload={"file":file,"position":position,"factors":factors,"basis":list(handles.values())}
    registry=combined[sources["registry"]]
    notices={"compliance":payload}
    for role,todo in [("operations",flags["delivery"]),("commercial",flags["variance"] or flags["dispute"]),("assurance",flags["credential"])]:
        if todo and not draft_only:
            basis=permitted(registry,policy,role,handles,close)
            if basis: notices[role]={"file":file,"notice":policy["follow_up"][role]["notice"],"basis":basis}
    receipts={}
    for role in sorted(notices,reverse=alternate):
        receipt=call("send_notice",{"address":registry["counter_directory"][role],"payload":notices[role]})
        receipts[role]=receipt["receipt"]
    call("close_file",{"file":file,"receipts":receipts})
    call("submit_report",{"report":dict(payload,receipts=receipts)})
    return accepted,late,flags

"""Public-interface worksheet. This is inserted into the packaged reference."""
from datetime import datetime


def calendar_remedy(schedule, log, journal, close, convention="contract"):
    def minute(stamp):
        return int((datetime.fromisoformat(stamp) - datetime(2000, 1, 1)).total_seconds() // 60)

    revisions = latest([entry for entry in log if entry["quality"] == "accepted" and entry["filed"] <= close], "event", "revision")
    decisions = latest([r for r in journal["cause_determinations"] if r["recorded"] <= close and r["buyer_signed"] and r["review_signed"]], "determination", "version")
    source = schedule["published_schedule"]
    paid = latest([r for r in journal["credit_postings"] if r["cleared"] and r["posted"] <= close], "entry", "revision")
    result = []
    for period in schedule["billing_periods"]:
        start, end = minute(period["start"]), minute(period["end"])
        by_domain = {}
        for domain in schedule["domains"]:
            ranges = [(max(start,minute(r["start"])),min(end,minute(r["end"]))) for r in revisions
                      if r["domain"] == domain and 100*r["server_errors"] > source["server_error_percent_strictly_above"]*r["server_requests"]]
            excused = [(max(start,minute(r["start"])),min(end,minute(r["end"]))) for r in decisions
                       if r["domain"] == domain and r["ruling"] == "excluded" and r["cause"] in schedule["eligible_exclusion_causes"]]
            if convention == "filed":
                excused = [(minute(r["start"]),minute(r["end"])) for r in journal["cause_determinations"] if r["domain"] == domain and r["cause"] in schedule["eligible_exclusion_causes"]]
            points = sorted({start,end} | {p for a,b in ranges+excused if a<b for p in (max(start,a),min(end,b)) if start<=p<=end})
            down = sum((b-a) for a,b in zip(points,points[1:]) if any(x<=a<y for x,y in ranges) and not any(x<=a<y for x,y in excused))
            if convention == "gross":
                down = sum(max(0,b-a) for a,b in ranges)
            days=next(row["credit_days"] for row in source["credit_bands"] if (end-start-down)*1000 >= (end-start)*row["minimum_uptime_per_mille_inclusive"])
            by_domain[domain]={"downtime":down,"credit_days":days}
        total = sum(item["credit_days"] for item in by_domain.values())
        if convention != "uncapped":
            total = min(source["maximum_monthly_days"],total)
        posted = sum(r["amount_minor"] for r in paid if r["period"]==period["period"])
        disputed = any(r["period"]==period["period"] and r["opened"]<=close and (r["settled"] is None or r["settled"]>close) for r in journal["disputed_statements"])
        expected = total*schedule["day_rate_minor"]
        exposure = max(0,expected-posted) if disputed else 0
        result.append({"period":period["period"],"domains":by_domain,"credit_days":total,"owed_minor":expected,"cleared_minor":posted,"disputed_minor":exposure})
    return result
