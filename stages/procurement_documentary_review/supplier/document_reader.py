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
