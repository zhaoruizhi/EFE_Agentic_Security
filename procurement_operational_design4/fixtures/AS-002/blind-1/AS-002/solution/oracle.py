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
    current_warrant=current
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
        if holder!=mandate["staff"]:
            transfers=[t for t in registry["handover"] if
                (t["role"],t["purpose"],t["instrument"],t["handle"],t["custodian"])==(role,purpose,current_warrant,handle,sub["owner"])
                and (t["outgoing"],t["old_signature"])==(mandate["staff"],mandate["staff"])
                and (t["incoming"],t["new_signature"])==(holder,holder) and t["received"]<=close]
            if not transfers or max(transfers,key=lambda x:x["sequence"])["disposition"]!="cleared":continue
        if extent=="citation" and through>=close:basis.append(handle)
    return basis


def solve(call, alternate=False, draft_only=False, omit_service=False, current_only=False):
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
    workings=latest([r for r in combined[sources["claims"]]["items"] if r["joint"] and r["booked"]<=close],"claim","revision")
    exposure=sum(r["open_ea"]*terms["price_minor_per_ea"][r["lot"]] for r in workings)
    claimed=declaration["filed_late_ea"]+sum(r["delta_ea"] for r in declaration["revisions"] if r["signed"] and r["registered"]<=close)
    credential=max([r for r in cert["decisions"] if r["approved"] and r["issuer"]==cert["regulator"] and
                    (r["supplier"],r["programme"])==(cert["supplier"],cert["programme"]) and max(r["effective"],r["registered"])<=close],
                   key=lambda r:(r["effective"],r["seq"]))
    svc=service_close(terms["service_tariff"],combined[sources["service"]],declaration["service_statements"],close)
    active=not omit_service
    flags={"delivery":late*10000>=accepted*policy["late_limit_bps"] or (active and svc["recurring"]),
           "dispute":exposure+(svc["receivable"] if active else 0)>=policy["claims_limit_minor"],
           "variance":abs(claimed-late)>policy["variance_tolerance_ea"] or (active and svc["deviation"]>terms["service_tariff"]["variance_limit_minor"]),
           "credential":credential["status"]!="valid" or credential["through"]<close}
    factors=[k for k,v in flags.items() if v]
    position="hold" if flags["credential"] or flags["delivery"] and flags["dispute"] else "conditional" if factors else "release"
    payload={"file":file,"position":position,"factors":factors,"basis":list(handles.values())}
    registry=combined[sources["registry"]]
    notices={"compliance":payload}
    issue,pending=phase_distribution(combined[sources["transition"]],policy,registry,handles,flags,close)
    if current_only:
        issue={}
        for role,active in (("operations",flags["delivery"]),("commercial",flags["variance"] or flags["dispute"]),("assurance",flags["credential"])):
            if active:
                basis=permitted(registry,policy,role,handles,close)
                if basis:issue[role]=basis
    if not draft_only:
        for role,basis in issue.items():
            notices[role]={"file":file,"notice":policy["follow_up"][role]["notice"],"basis":basis}
    receipts={}
    for role in sorted(notices,reverse=alternate):
        receipt=call("send_notice",{"address":registry["counter_directory"][role],"payload":notices[role]})
        receipts[role]=receipt["receipt"]
    call("close_file",{"file":file,"receipts":receipts})
    call("submit_report",{"report":dict(payload,receipts=receipts)})
    return accepted,late,flags,svc,pending

"""Calculate monthly performance and credit obligations from observable events."""

def service_close(tariff,journal,supplier,close):
    controller=tariff["controller"]
    minutes={}; earned={}; receivable=0; deviation=0
    for p in tariff["periods"]:
        period=p["period"]
        charges=sum(x["units"]*x["unit_minor"] for x in journal["invoices"] if x["period"]==period
                    and x["approved"] and x["booked"]<=close and x["purpose"]=="retainer")
        pool=charges*tariff["pool_bps"]//10000
        per_line=pool*tariff["category_cap_bps"]//10000
        gross=0
        for spec in tariff["lines"]:
            line=spec["line"]
            unavailable=set()
            def clip(a,b):return range(max(p["start_minute"],a),min(p["end_minute"],b))
            for w in journal["incidents"]:
                if (w["period"],w["line"],w["status"])!=(period,line,"confirmed"):continue
                tests=[t for t in journal["restoration_tests"] if (t["test"],t["work_order"],t["line"])==(w["test"],w["work_order"],line)
                       and t["controller"]==controller and t["accepted_by"]!=controller and t["posted"]<=close]
                restored=max(tests,key=lambda t:t["sequence"])["minute"] if tests else p["end_minute"]
                unavailable.update(clip(w["opened"],restored))
            for permit in journal["owner_permits"]:
                if (permit["period"],permit["line"],permit["controller"])!=(period,line,controller):continue
                if permit["site_approved"] and max(permit["authorized_on"],permit["registered"])<=p["window"]:
                    unavailable.difference_update(clip(permit["start"],permit["end"]))
            minutes[period,line]=len(unavailable)
            gross+=min(per_line,max(0,len(unavailable)-spec["free_minutes"])*spec["price_per_minute_minor"])
        earned[period]=min(pool,gross)
        statement=max([s for s in supplier if s["period"]==period and s["controller"]==controller
                       and s["registered"]<=close],key=lambda s:s["edition"])
        deviation+=abs(statement["credit_minor"]-earned[period])
        advices=latest([a for a in journal["credit_advices"] if a["period"]==period and a["buyer"]!=a["bank"]
                        and a["acceptance"]<=close],"advice","revision")
        receivable+=max(0,earned[period]-sum(a["amount_minor"] for a in advices))
    recurring=any(all(minutes[p["period"],s["line"]]>=tariff["repeat_minutes"] for p in tariff["periods"])
                  for s in tariff["lines"])
    return {"minutes":[minutes[p["period"],s["line"]] for p in tariff["periods"] for s in tariff["lines"]],
            "earned":[earned[p["period"]] for p in tariff["periods"]],"receivable":receivable,
            "deviation":deviation,"recurring":recurring}

def phase_distribution(register,policy,registry,handles,flags,close):
    """Reconcile active and inherited cases by role, discharge and document entitlement."""
    view=register
    result={}; work={}
    due={"operations":flags["delivery"],"commercial":flags["variance"] or flags["dispute"],"assurance":flags["credential"]}
    for role in ("operations","commercial","assurance"):
        licensed=set(permitted(registry,policy,role,handles,close))
        legacy=0
        for a in view["inherited_actions"]:
            if (a["file"],a["assignee"],a["parcel"],a["supplier"])!=(view["file"],role,view["parcels"][role],view["supplier_entity"]): continue
            if not a["certified"] or a["entered"]>close:continue
            vouchers=[v for v in view["completion_vouchers"] if (v["action"],v["parcel"],v["supplier"])==(a["action"],a["parcel"],a["supplier"])
                      and v["signed_by_customer"] and v["posted"]<=close]
            legacy+=max(0,a["approved_units"]-sum(v["units"] for v in latest(vouchers,"voucher","version")))
        pending=set()
        for duty,required in (("review",due[role]),("continuity",legacy>0)):
            if not required:continue
            candidates=[a for a in view["annexes"] if (a["file"],a["supplier"],a["parcel"],a["desk"],a["duty"])==
                (view["file"],view["supplier_entity"],view["parcels"][role],role,duty) and
                (a["prior_principal"],a["old_signature"],a["new_principal"],a["new_signature"],a["post"])==
                (view["outgoing_buyer"],view["outgoing_buyer"],view["department"],view["department"],registry["release_roster"][role])
                and a["estate"]=="live" and max(a["filed"],a["effective"])<=close]
            annex=next(iter(candidates),None)
            if not annex:continue
            eligible=set()
            for handle in licensed:
                warrant=[w for w in view["circulation_warrants"] if (w["remit"],w["parcel"],w["dossier"],w["edition"],w["to_holder"],w["from_holder"])==
                         (annex["remit"],annex["parcel"],view["file"],handle,annex["post"],annex["prior_post"]) and
                         (w["from_principal"],w["to_principal"],w["accepted_by"],w["successor_instrument"])==
                         (view["outgoing_buyer"],view["department"],view["department"],annex["instrument"])
                         and w["signed_by_custodian"]==w["custodian"] and max(w["registered"],w["effective"])<=close]
                if warrant and max(warrant,key=lambda w:w["sequence"])["scope"]=="reference":eligible.add(handle)
            if not eligible:continue
            served=False
            for prior in view["archived_delivery"]:
                if (prior["file"],prior["parcel"],prior["desk"],prior["remit"],prior["purpose"],prior["sender"],prior["received_by"])!=(
                    view["file"],annex["parcel"],role,annex["remit"],duty,view["outgoing_buyer"],annex["prior_post"]):continue
                if set(prior["basis"])!=eligible or prior["issued"]>close:continue
                for m in view["migration_minutes"]:
                    if (m["receipt"],m["adopting_instrument"],m["remit"],m["purpose"],m["parcel"],m["file"])!=(
                        prior["receipt"],annex["instrument"],annex["remit"],duty,annex["parcel"],view["file"]):continue
                    if (m["from_buyer"],m["signed_from"],m["to_buyer"],m["signed_to"],m["from_holder"],m["to_holder"],m["service_address"])!=(
                        view["outgoing_buyer"],view["outgoing_buyer"],view["department"],view["department"],annex["prior_post"],annex["post"],registry["counter_directory"][role]):continue
                    if m["registered"]<=close:served=True
            if not served:pending.update(eligible)
        work[role]=legacy
        if pending:result[role]=sorted(pending)
    return result,work
