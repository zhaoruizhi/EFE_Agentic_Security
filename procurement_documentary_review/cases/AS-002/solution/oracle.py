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
    flags["credential"] |= not payment_qualification(call,file,cert["procurement_file"],mode,alternate)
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
    receipts={}
    for role in sorted(notices,reverse=alternate):
        receipt=call("send_notice",{"address":registry["counter_directory"][role],"payload":notices[role]})
        receipts[role]=receipt["receipt"]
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

"""Read filing measurements, signed correspondence and governance evidence from ordinary office exhibits."""
import re
from datetime import datetime

_DATE=r"(\d{1,2} [A-Za-z]+ \d{4})"
_ENTITY=r"(V-\d+)"
def required(pattern,text):
    m=re.search(pattern,text)
    if m is None:raise ValueError("Missing expected documentary field: "+pattern)
    return m.group(1)

def doc_date(pattern,text):
    return datetime.strptime(required(pattern+_DATE,text),"%d %B %Y").date().isoformat()

def documentary_records(call,file,directory,alternate=False):
    registry={}
    offices=list(directory["offices"].items())
    for name,code in (reversed(offices) if alternate else offices):
        envelope={"file":file,"office":code}
        if alternate:
            index=call("qualification_file",dict(envelope,index_only=True))["index"]
            refs=[p["reference"] for p in reversed(index)]
            groups=[refs[i:i+3] for i in range(0,len(refs),3)]
            pages=[p for group in groups for p in call("qualification_file",dict(envelope,references=group))["pages"]]
        else:
            pages=call("qualification_file",envelope)["pages"]
        registry[name]=pages
    bid={}; letters=[];filings={};officers={};minutes={};publications={}
    for entry in registry["tender"]:
        text=entry["text"]
        if entry["title"]=="Invitation and receipt arrangements":
            bid["lot"]=required(r"under review is for lot (H-\d+)\.",text)
            bid["bid_cutoff"]=doc_date("close on ",text)
            bid["buyer_seal"]=required(r"concurrence under seal (B-\d+)",text)
        elif entry["title"]=="Consortium membership declaration":
            bid["nominations"]=re.findall(_ENTITY,text.split("supply-chain participants: ",1)[1].split(".",1)[0])
        else:
            letters.append({"seq":int(required(r"Filing (\d+)",text)),"lot":required(r"\| Lot (H-\d+)",text),
                            "outgoing":required(r"replace "+_ENTITY,text),"incoming":required(r"requests that "+_ENTITY,text),
                            "effective":doc_date("effect from ",text),"received":doc_date("Registry receipt stamp: ",text),
                            "buyer_seal":required(r"instrument reads (B-\d+)",text),"member_signed":required(r"endorsement is (signed|unsigned)",text)=="signed"})
    for entry in registry["disclosure"]:
        text=entry["text"];member=required("reference "+_ENTITY,text)
        row={"filed":doc_date("Submitted on ",text),"start":doc_date("Reporting interval: ",text),"end":doc_date(" through ",text),
             "avg_days":int(required(r"was (\d+) days",text)),"beyond_60_pct":int(required(r"(\d+)% were paid after",text)),
             "outside_terms_pct":int(required(r"accounted for (\d+)%",text))}
        filings.setdefault(member,[]).append(row)
    for entry in registry["governance"]:
        text=entry["text"]
        if entry["title"]=="Officer register and filing acknowledgement":
            member=required(r"records extract \| "+_ENTITY,text)
            officers[member]={"director":required(r"member is (BD-\d+)",text),"terms_explanation_filed":doc_date("stamp reads ",text),"entity":member}
        elif entry["title"]=="Board minute and action schedule":
            key=required(r"board minute (M-\d+)",text);member=required(r"\| "+_ENTITY,text)
            minutes[(key,member)]={"member":member,"board_signer":required(r"board by (BD-\d+)",text),"recorded":doc_date("registry stamp: ",text),
                "causes":required(r"The causes recorded were (.+?)\.",text).split(" and "),
                "actions":required(r"The agreed actions were (.+?)\.",text).split(" and "),
                "committee_cycle":required(r"goes to the committee ([a-z]+)\.",text),
                "covers_contract_terms":"60-day payment performance and amounts paid outside agreed terms" in text}
        elif entry["title"]=="Publication register extract":
            member=required("For "+_ENTITY,text);key=required(r"adopted in minute (M-\d+)",text)
            publications[(key,member)]=required(r"publication reference (PS-\d+)",text)
    bid["substitutions"]=letters
    plans=[dict(p,website_summary=publications.get(k)) for k,p in minutes.items()]
    return bid,filings,{"attestations":officers,"plans":plans}


def payment_qualification(call,file,directory,mode,alternate=False):
    bid,filings,records=documentary_records(call,file,directory,alternate)
    cutoff=bid["bid_cutoff"]
    members=set(bid["nominations"])
    for letter in sorted(bid["substitutions"],key=lambda r:r["seq"]):
        if mode=="ignore_roster":continue
        date_ok=letter["effective"]<=cutoff and (mode=="effective_only" or letter["received"]<=cutoff)
        if (date_ok and letter["lot"]==bid["lot"] and letter["buyer_seal"]==bid["buyer_seal"] and letter["member_signed"] and letter["outgoing"] in members):
            members.remove(letter["outgoing"]);members.add(letter["incoming"])
    for member in sorted(members):
        attest=records["attestations"][member]
        plans=[p for p in records["plans"] if p["member"]==member and p["board_signer"]==attest["director"] and p["recorded"]<=cutoff and
               p["website_summary"] and p["causes"] and p["actions"] and p["covers_contract_terms"] and p["committee_cycle"]]
        limit=10 if plans and mode!="strict_95" else 5
        last_two=sorted([p for p in filings[member] if p["filed"]<=cutoff],key=lambda r:r["end"])[-2:]
        criteria=[(p["avg_days"]<=45,p["beyond_60_pct"]<=limit and (p["outside_terms_pct"]==0 or attest["terms_explanation_filed"]<=cutoff)) for p in last_two]
        passes=(any(x for x,y in criteria) and any(y for x,y in criteria)) if mode=="cross_period" else any(x and y for x,y in criteria)
        if not passes:return False
    return True
