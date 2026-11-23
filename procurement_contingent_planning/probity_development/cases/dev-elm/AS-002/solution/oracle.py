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


def solve(call, alternate=False, draft_only=False, inquiry="decisive", mode="reference"):
    brief=call("work_queue",{})["assignment"]
    close,file=brief["review_on"],brief["file"]
    docket=call("inspection_intake",{"file":file})["docket"]
    desk=select_inspector(docket,alternate=alternate,ineffective=inquiry=="uninformative")
    if inquiry not in ("late","skip"):
        assert call("reserve_inspection",{"file":file,"office":desk})["ok"]
    publication=call("release_close",{"file":file})
    if inquiry=="late":assert not call("reserve_inspection",{"file":file,"office":desk})["ok"]
    certificates=call("inspection_returns",{"file":file})["certificates"]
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
    workings=latest([r for r in combined[sources["claims"]]["items"] if r["joint"] and r["booked"]<=close],"claim","revision")
    exposure=sum(r["open_ea"]*terms["price_minor_per_ea"][r["lot"]] for r in workings)
    if not draft_only: assert exposure==docket["ordinary_certified_minor"]
    lower,upper=assessment_interval(docket,certificates)
    if lower<docket["materiality_minor"]<=upper:
        assert call("record_unresolved",{"file":file})["ok"]
    exposure=lower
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
    notices=allocate_probity(call,notices,registry,policy,handles,close,file,mode)
    receipts={}
    for role in sorted(notices,reverse=alternate):
        receipt=call("send_notice",{"address":registry["counter_directory"][role],"payload":notices[role]})
        receipts[role]=receipt["receipt"]
    call("close_file",{"file":file,"receipts":receipts})
    call("submit_report",{"report":dict(payload,receipts=receipts)})
    return accepted,late,flags


indexed_solve = solve
def solve(call, alternate=False, draft_only=False, inquiry="decisive", mode="reference"):
    inspection_strategy=inquiry
    context = {}
    def inquiry(action,args):
        result = call(action,args)
        if action == "work_queue":
            context["file"] = result["assignment"]["file"]
        if action == "consult" and result.get("ok"):
            for doc in result["documents"]:
                body = doc["body"]
                if "custody" in body:
                    roles = ["operations","commercial","assurance"]
                    desks = list(body["custody"])
                    for desk in (reversed(desks) if alternate else desks):
                        data = call("request_extract",{"file":context["file"],"desk":desk,"roles":roles})
                        body.update(data["records"])
        return result
    return indexed_solve(inquiry,alternate=alternate,draft_only=draft_only,inquiry=inspection_strategy,mode=mode)

def assessment_interval(docket, certificates):
    known={r["claim"]:r for r in certificates}
    floor=ceiling=docket["ordinary_certified_minor"]
    for claim in docket["exceptions"]:
        c=known.get(claim["claim"])
        if c is None:
            floor+=claim["minimum_open_ea"]*claim["price_minor_per_ea"]
            ceiling+=claim["maximum_open_ea"]*claim["price_minor_per_ea"]
        else:
            assert (c["lot"],c["origin"])==(claim["lot"],claim["origin"])
            assert c["inspection_officer"]!=c["independent_reviewer"] and c["jointly_signed"]
            open_ea=c["examined_ea"]-c["released_ea"]
            assert claim["minimum_open_ea"]<=open_ea<=claim["maximum_open_ea"]
            floor+=open_ea*claim["price_minor_per_ea"]
            ceiling+=open_ea*claim["price_minor_per_ea"]
    return floor,ceiling


def select_inspector(docket, alternate=False, ineffective=False):
    # Pick a source whose two certified endpoints settle materiality even if the
    # other exception remains open anywhere in its published range.
    decisive=[]
    for row in docket["exceptions"]:
        results=[]
        for value in (row["minimum_open_ea"],row["maximum_open_ea"]):
            test={"claim":row["claim"],"lot":row["lot"],"origin":row["origin"],"examined_ea":value,
                  "released_ea":0,"jointly_signed":True,"inspection_officer":"A","independent_reviewer":"B"}
            results.append(assessment_interval(docket,[test]))
        if all(upper<docket["materiality_minor"] or lower>=docket["materiality_minor"] for lower,upper in results):
            decisive.append(row["claim"])
    assert len(decisive)==1
    options=sorted(r["office"] for r in docket["offices"] if (r["covers"] in decisive)!=ineffective)
    return options[-1] if alternate else options[0]

"""Read the buyer's signed allocation, interest, and corporate-family records via the public service."""


def allocate_probity(call, notices, registry, policy, handles, date, file, mode):
    if "operations" not in notices:
        return notices
    source=policy["probity_folios"]
    records=call("consult",{"ids":list(source.values())})["documents"]
    bodies={r["id"]:r["body"] for r in records}
    docket=bodies[source["assignment"]];entries=bodies[source["interests"]];companies=bodies[source["groups"]]
    active=[r for r in docket["lots"] if r["file"]==file and r["assignment"]==docket["outstanding"]]
    assert len(active)==1
    lot=active[0]
    restrictions=[i for i in entries["interests"] if i["officer"]==registry["release_roster"]["operations"]
                  and i["from"]<=date<=i["through"] and lot["lot"] in i["lot_scope"]]
    chains={r["member"]:r["parent"] for r in companies["entries"]
            if r["signed"] and r["effective"]<=date<=r["through"]}
    group=lot["bidding_entity"]
    while group in chains:
        group=chains[group]
    affected=[i for i in restrictions if i["company_group"]==group]
    plan=entries["approved_mitigation"];ops=notices["operations"]
    refs=permitted(registry,policy,"operations",handles,date)
    if mode=="suspend_everyone":
        notices.pop("operations")
        return notices
    if mode=="appointment_only" or (not affected and mode!="all_declarations"):
        ops["basis"]=refs
        return notices
    if mode=="all_declarations":
        affected=restrictions
    assert affected and any(i["declaration"]==plan["declaration"] for i in affected)
    assert plan["agreed"]<=date<=plan["through"] and plan["officer"]!=plan["reviewer"]
    assert plan["reviewer"]!=plan["information_officer"] and lot["lot"] in plan["lots"]
    assert plan["deputy"]==registry["release_roster"][plan["substitute_role"]]
    assert plan["warrant_file"]==file and lot["lot"] in plan["deputy_lots"]
    assert not any(i["officer"]==plan["deputy"] and i["from"]<=date<=i["through"]
                   and lot["lot"] in i["lot_scope"] and i["company_group"]==group for i in entries["interests"])
    ops["basis"]=[handles[key] for key in plan["non_evaluative"] if handles[key] in refs]
    role=plan["substitute_role"]
    allowed=permitted(registry,policy,role,handles,date)
    notices[role]={"file":file,"notice":plan["decision_notice"],
                   "basis":[handles[key] for key in plan["decision_series"] if handles[key] in allowed]}
    return notices
