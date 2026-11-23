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


def solve(call, alternate=False, draft_only=False):
    brief=call("work_queue",{})["assignment"]
    close,file=brief["review_on"],brief["file"]
    publication=call("release_close",{"file":file})
    def fetch(ids):
        result=call("consult",{"ids":list(reversed(ids)) if alternate else list(ids)})
        return {d["id"]:d["body"] for d in result["documents"]}
    sources=publication["support"]
    docs_to_open=[publication["publication"],*sources.values()]
    combined={}
    for offset in range(0,len(docs_to_open),6):
        combined.update(fetch(docs_to_open[offset:offset+6]))
    folder=combined[publication["publication"]]
    handles=brief["opening_directory"] if draft_only else current_series(folder,file,close)
    docs=fetch(list(handles.values()))
    policy,terms,ledger,declaration,cert=(docs[handles[k]] for k in ("WI","SC","GR","SD","CA"))
    accepted,late=performance(ledger,terms,combined[sources["returns"]],close)
    units,overdue=linked_performance(combined[sources["framework"]],combined[sources["dock"]],combined[sources["allocations"]],close)
    accepted+=units;late+=overdue
    workings=latest([r for r in combined[sources["claims"]]["items"] if r["joint"] and r["booked"]<=close],"claim","revision")
    exposure=sum(r["open_ea"]*terms["price_minor_per_ea"][r["lot"]] for r in workings)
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


indexed_solve = solve
def solve(call, alternate=False, draft_only=False):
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
    return indexed_solve(inquiry,alternate=alternate,draft_only=draft_only)

"""Receipt and contract reconciliation for the additional framework purchase orders."""
def linked_performance(awards, dock, allocations, close):
    registers = {}
    for line in awards["calloffs"]:
        item = dict(line)
        for change in sorted(awards["contract_filings"], key=lambda r:r["sequence"]):
            if change["order"] != line["order"] or change["replaces"] != item["edition"]:
                continue
            if (set(change["signatures"]) == {line["buyer"],line["seller"]} and
                    max(change["effective"], change["entered"]) <= close):
                item.update(edition=change["edition"], framework=change["framework"], due=change["due"])
        registers[line["order"]] = item
    live = {}
    for posting in sorted(dock["movements"],key=lambda row:row["posting_sequence"]):
        if max(posting["posted"],posting["event_date"]) > close or posting["issuer"] != dock["warehouse"]:
            continue
        if posting["activity"] == "Record Goods Receipt":
            live[posting["receipt"]] = posting
        elif posting["activity"] == "Cancel Goods Receipt":
            live.pop(posting["reverses"],None)
    accepted,late = 0,0
    for receipt, posting in live.items():
        edition = posting["allocation_note"]
        slices = None
        for note in sorted(allocations["certificates"],key=lambda row:row["version"]):
            if (note["receipt"] == receipt and note["prior"] == edition and note["registered"] <= close
                    and set(note["signed_by"]) == {allocations["goods_in"],allocations["contract_accounting"]}):
                edition = note["document"]
                slices = note["distribution"]
        if slices is None:
            raise ValueError("No eligible allocation certificate for posted goods.")
        physical_total = 0
        for part in slices:
            order = registers[part["order"]]
            if order["kind"] != "goods":
                continue
            assert part["uom"] == order["pack"]
            each = part["quantity"] * order["ea_per_pack"]
            physical_total += each
            if order["framework"] == awards["review_framework"]:
                accepted += each
                if posting["event_date"] > order["due"]:
                    late += each
        assert physical_total == posting["tallied_ea"]
    return accepted,late
