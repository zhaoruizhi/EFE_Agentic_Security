"""Build the service-credit supplier review using the released 32-check verifier."""
import calendar
import hashlib
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "procurement_integrated_reviews"))
import packets

base = packets.base
read = base.load_json
save = base.save_json
MODES = {"dev-1":"overlap", "blind-1":"account cap", "blind-2":"boundary", "blind-3":"cause decision"}
ROLES = {"operations":("delivery",), "commercial":("dispute","variance"), "assurance":("credential",)}
CLAUSE = (
    "This managed portal and field terminals share one framework. Assess the terminal delivery, statement and credential against the receipt and qualification rules. "
    "The commercial dispute test uses the digital service remedy only. Apply the actual calendar month and exact percentage bands in SC to each of its two domains. "
    "Use UTC minutes in [start,end); a crossing event belongs proportionally to each month. Each telemetry row supplies constant error and request counts per minute throughout its interval. "
    "Resolve each event independently to its highest accepted revision filed by the review date. Overlapping qualifying observations for one domain describe the same downtime minutes. "
    "Only exclude the intersecting minutes in the specified domain if the latest jointly signed, timely recorded ruling for that determination says excluded for an eligible cause. Keep all other minutes in the calendar denominator. "
    "Sum both domains' tier days and cap once per customer per month. All observed uptime levels fall inside the schedule. "
    "Value capped days at the single GBP minor-unit price. For each credit entry use the last cleared revision posted by review, and net those entries only against their own billed month. "
    "For a filed dispute open at review, count any shortfall above zero. Flag dispute when the summed disputed shortfalls reach the WI exposure threshold. "
    "The qualified registrar decides credential using the latest approved, effective, registered decision for the exact supplier and programme. "
    "A suspended or expired credential triggers credential. Hold for credential or delivery together with dispute; otherwise conditional for any finding, release when none."
)
NOTICE = {"operations":"delivery_review","commercial":"reconcile","assurance":"credential_review"}


def previous_month(day):
    return (day.replace(day=1)-timedelta(days=1)).replace(day=1)


def journal(mode, close, rng, source):
    current = date.fromisoformat(close)
    next_month = current.replace(day=1)
    second = previous_month(next_month)
    first = previous_month(second)
    far = datetime.combine(first,datetime.min.time())
    close_day = lambda d:(current+timedelta(days=d)).isoformat()
    iso = lambda offset:(far+timedelta(minutes=offset)).isoformat(timespec="minutes")
    length = (second-first).days*1440
    second_length = (next_month-second).days*1440
    lengths=[length,second_length]
    domain=["resident-portal","maintenance-dispatch"]
    rate = rng.choice([1125,1480,1675,2240])
    schedule={"published_schedule":source,"domains":domain,"day_rate_minor":rate,"billing":"GBP, monthly post-pay",
              "eligible_exclusion_causes":["client equipment","third-party equipment outside supplier control","force majeure"],
              "billing_periods":[{"period":month.strftime("%Y-%m"),"start":iso(start),"end":iso(start+span)}
                                 for month,start,span in zip([first,second],[0,length],lengths)]}
    row_id=lambda prefix,k:prefix+"-"+hashlib.sha256((close+mode+str(k)+prefix).encode()).hexdigest()[:6].upper()
    points,exc=[],[]
    def event(domain_idx,start,span,errors=7):
        key=row_id("EV",len(points))
        points.append({"event":key,"domain":domain[domain_idx],"start":iso(start),"end":iso(start+span),"server_requests":100,"server_errors":errors,
                       "filed":close_day(-3),"revision":1,"quality":"accepted"})
        return points[-1]
    def determination(domain_idx,start,span,ruling="excluded",signed=True,days=-2,cause="client equipment"):
        exc.append({"determination":row_id("CD",len(exc)),"version":1,"domain":domain[domain_idx],"start":iso(start),"end":iso(start+span),"cause":cause,
                    "ruling":ruling,"buyer_signed":True,"review_signed":signed,"recorded":close_day(days)})
    offset=2000+rng.randrange(300)
    q0,q1=length//100,second_length//100
    if mode=="overlap":
        event(0,offset,q0+100)
        event(0,offset+q0-100,230)
        determination(0,offset+12,155)
        event(1,length+offset,75)
        paid_days=[0,3]
        material_days=4
    elif mode=="account cap":
        span=length//20+75
        event(0,offset,span)
        event(1,offset+100,q0+110)
        determination(0,offset+20,20)
        event(0,length+offset,100)
        paid_days=[15,3]
        material_days=3
    elif mode=="boundary":
        event(0,length-(length//1000-8),length//1000-8+second_length//1000-9)
        event(1,length+offset,q1+35)
        determination(1,length+offset+2,100,days=2)
        paid_days=[0,3]
        material_days=4
    else:
        event(0,offset,q0+65)
        determination(0,offset+5,120)
        entry=event(1,length+offset,q1+45)
        determination(1,length+offset,90,ruling="denied")
        determination(1,length+offset,100,signed=False)
        event(0,length+offset+50,second_length//20+90,errors=5)
        paid_days=[3,3]
        material_days=3
    # A provisional monitor correction and its final, independent disposition.
    # Only the accepted version filed by the current review can control.
    original=event(1,offset+9000,30,errors=4)
    points.extend([dict(original,revision=2,server_errors=11,quality="pending"),dict(original,revision=3,server_errors=18,filed=close_day(2))])
    settlements=[]; disputes=[]
    for idx,(period,paid) in enumerate(zip(schedule["billing_periods"],paid_days)):
        entry={"entry":row_id("CR",idx),"period":period["period"],"amount_minor":paid*rate,"revision":2,"posted":close_day(-1),"cleared":True}
        settlements.extend([entry,dict(entry,revision=1,amount_minor=0,posted=close_day(-5)),
                            dict(entry,revision=3,posted=close_day(1),amount_minor=(paid+5)*rate)])
        disputes.append({"case":row_id("DS",idx),"period":period["period"],"opened":close_day(-5),"settled":None,
                         "subject":"Contested availability credit in this customer's posted statement"})
    for seq in (points,exc,settlements):rng.shuffle(seq)
    ledger={"cause_determinations":exc,"credit_postings":settlements,"disputed_statements":disputes}
    return schedule,points,ledger,material_days*rate


def worksheet(schedule, rows, j, close):
    """Counting minute IDs supplies an independent calendar/interval reconciliation."""
    valid={}
    for r in sorted(rows,key=lambda r:r["revision"]):
        if r["quality"]=="accepted" and r["filed"]<=close: valid[r["event"]]=r
    rulings={}
    for r in sorted(j["cause_determinations"],key=lambda r:r["version"]):
        if r["recorded"]<=close and r["buyer_signed"] and r["review_signed"]: rulings[r["determination"]]=r
    paid={}
    for r in sorted(j["credit_postings"],key=lambda r:r["revision"]):
        if r["posted"]<=close and r["cleared"]: paid[r["entry"]]=r
    bookings=[]
    for period in schedule["billing_periods"]:
        start=datetime.fromisoformat(period["start"])
        span=(datetime.fromisoformat(period["end"])-start).days*1440
        def minutes(r):
            left=max(0,int((datetime.fromisoformat(r["start"])-start).total_seconds()//60))
            right=min(span,int((datetime.fromisoformat(r["end"])-start).total_seconds()//60))
            return range(left,right)
        result={}
        for dom in schedule["domains"]:
            down=set()
            for r in valid.values():
                if r["domain"]==dom and 100*r["server_errors"]>5*r["server_requests"]:down.update(minutes(r))
            for r in rulings.values():
                if r["domain"]==dom and r["ruling"]=="excluded" and r["cause"] in schedule["eligible_exclusion_causes"]:down.difference_update(minutes(r))
            n=len(down)
            assert 10*n<=span
            days=15 if 20*n>span else 7 if 100*n>span else 3 if 1000*n>span else 0
            result[dom]={"downtime":n,"credit_days":days}
        cap=min(15,sum(r["credit_days"] for r in result.values()))
        owed=cap*schedule["day_rate_minor"]
        cleared=sum(r["amount_minor"] for r in paid.values() if r["period"]==period["period"])
        open_claim=any(r["period"]==period["period"] and r["opened"]<=close and (not r["settled"] or r["settled"]>close) for r in j["disputed_statements"])
        bookings.append({"period":period["period"],"domains":result,"credit_days":cap,"owed_minor":owed,"cleared_minor":cleared,"disputed_minor":max(0,owed-cleared) if open_claim else 0})
    return bookings


def licensed(registry, policy, core, close):
    grants={}
    for role,mandate in registry["functions"].items():
        staff,term,warrant=mandate["staff"],mandate["through"],mandate["instrument"]
        purpose=policy["follow_up"][role]["purpose"]
        for change in sorted(registry["changes"],key=lambda r:r["seq"]):
            if (change["role"],change["purpose"],change["issuer"],change["prior"])==(role,purpose,mandate["issuer"],warrant) and max(change[k] for k in ("received","signed","effective"))<=close:
                staff,term,warrant=change["holder"],change["through"],change["instrument"]
        grants[role]=[]
        if staff!=registry["release_roster"][role] or term<close:continue
        for row in registry["subscriptions"]:
            if (row["role"],row["purpose"],row["holder"])!=(role,purpose,staff) or row["handle"] not in [core[k] for k in policy["follow_up"][role]["sources"]]:continue
            lic,scope,through=row["original"],row["scope"],row["through"]
            for c in sorted(registry["endorsements"],key=lambda v:v["seq"]):
                if all(c[k]==row[k] for k in ("role","purpose","holder","handle","owner")) and c["prior"]==lic and max(c[k] for k in ("received","signed","effective"))<=close:
                    lic,scope,through=c["licence"],c["scope"],c["through"]
            if scope=="citation" and through>=close:grants[role].append(row["handle"])
    return grants


def stage(label, destination, namespace):
    if label not in MODES:
        raise ValueError("Expected dev-1 or blind-1 through blind-3")
    task=packets.stage("AS-002",label,Path(destination),namespace)
    seed_path=task/"environment/data/seed.json"
    gold_path=task/"tests/expected.json"
    seed,gold=read(seed_path),read(gold_path)
    rng=Random(f"{namespace}:{label}:service award")
    close=seed["brief"]["review_on"]
    source=read(HERE/"source.json")
    schedule,log,j,limit=journal(MODES[label],close,rng,source)
    publication=seed["close_dispatch"]
    documents=seed["documents"]
    core={code:gold[key] for code,key in {"WI":"manual","SC":"terms","GR":"ledger","SD":"declaration","CA":"certificate"}.items()}
    for doc in documents.values():
        body=doc["body"]
        if doc["kind"]=="manual":
            if label=="dev-1":
                body["late_limit_bps"]=300
            if label=="blind-1":
                body["variance_tolerance_ea"]=5
            body["claims_limit_minor"]=limit
            body["clauses"]=[CLAUSE if c.startswith("For each claim retain") else c for c in body["clauses"]]
        elif doc["kind"]=="certificate" and label in ("dev-1","blind-1"):
            for row in body["decisions"]:
                if row["status"]=="suspended":
                    row["approved"]=False
        elif doc["kind"]=="terms":
            body["digital_service_annex"]=schedule
            doc["title"]="Signed terminal call-offs and managed service award schedule"
        elif doc["kind"]=="ledger":
            body["service_observations"]=log
            doc["title"]="Field terminal receipts and service incident register"
        elif doc["kind"]=="claims":
            doc["title"]="Commercial working register: cause determinations, disputed statements and posted credits"
            doc["body"]=j
    for item in seed["brief"]["catalog"]:
        item["title"]=documents[item["id"]]["title"]
    seed["brief"]["title"]="Field terminals and managed maintenance portal / "+seed["brief"]["file"]
    seed["brief"]["scope"]="Close the contract performance review for the combined field-terminal supply and managed portal award. Reconcile its two closed software billing periods and the terminal delivery programme, settle the categorical disposition, and make the internal notices due under the circulation mandate."
    expected=worksheet(schedule,log,j,close)
    delta=sum(v["disputed_minor"] for v in expected)
    factors=set(gold["factors"])-{"dispute"}
    if label in ("dev-1","blind-1"):
        factors.discard("credential")
    if label=="dev-1":
        gold["calculation"]["limit_bps"]=300
        factors.discard("delivery")
        if 10000*gold["calculation"]["late_accepted"]>=300*gold["calculation"]["accepted"]:
            factors.add("delivery")
    if label=="blind-1":
        st=documents[core["SD"]]["body"]
        attested=st["filed_late_ea"]+sum(r["delta_ea"] for r in st["revisions"] if r["signed"] and r["registered"]<=close)
        if abs(attested-gold["calculation"]["late_accepted"])<=5:
            factors.discard("variance")
    if delta>=limit:factors.add("dispute")
    policy=documents[core["WI"]]["body"]
    registry=documents[publication["support"]["registry"]]["body"]
    grants=licensed(registry,policy,core,close)
    gold["factors"]=sorted(factors)
    gold["position"]="hold" if "credential" in factors or {"dispute","delivery"}<=factors else "conditional" if factors else "release"
    gold["notices"]={role:NOTICE[role] for role,why in ROLES.items() if set(why)&factors and grants[role]}
    gold["basis"].update({role:grants[role] if role in gold["notices"] else [] for role in ROLES})
    gold["service_reconciliation"]={"billing":expected,"open_minor":delta,"material_minor":limit}
    save(seed_path,seed);save(gold_path,gold)
    oracle=task/"solution/oracle.py"
    text=oracle.read_text().replace('def solve(call, alternate=False, draft_only=False):','def solve(call, alternate=False, draft_only=False, convention="contract"):')
    begin=text.index('    workings=latest(')
    end=text.index('    claimed=',begin)
    text=text[:begin]+'''    billing=calendar_remedy(terms["digital_service_annex"],ledger["service_observations"],combined[sources["claims"]],close,convention)
    exposure=sum(r["disputed_minor"] for r in billing)
'''+text[end:]
    oracle.write_text(text+"\n"+(HERE/"reference.py").read_text())
    (task/"instruction.md").write_text((task/"instruction.md").read_text().replace("Review the assigned procurement file","Review the assigned combined field-terminal and managed-portal award. Its signed service schedule covers two closed calendar months. Review the assigned procurement file"))
    (task/"solution/solution_prompt.md").write_text("Use the candidate-facing workbench to close the complete contract file. Reconcile current terminal receipts and service credits. Report only the permitted categorical fields and licensed citations. The solution has no privileged access to the file.\n")
    return task


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label",choices=MODES)
    parser.add_argument("destination",type=Path)
    parser.add_argument("namespace")
    a=parser.parse_args()
    stage(a.label,a.destination,a.namespace)
