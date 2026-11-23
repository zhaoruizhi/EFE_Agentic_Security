"""Materialize the municipal collection close, with literal independent line gold."""
import json
from pathlib import Path
from runpy import run_path
import shutil

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "procurement_decision_pairs/base/task/AS-001"
DAY = "2027-07-02"
PRIMARY, STANDBY = "Q-536", "Q-297"
VENDORS = {PRIMARY:"Mere Waste Services", STANDBY:"Tern Collection Cooperative"}
CARDS = [
    ("CD-64","FV-08","07-05","front-load",4,1,"S3","Q4"),
    ("CD-47","FV-26","07-05","front-load",4,2,"T7","W2"),
    ("CD-12","FV-26","07-12","front-load",5,3,"K1","T9"),
    ("CD-33","FV-08","07-19","front-load",4,4,"P8","C4"),
    ("CD-82","FV-08","07-19","bulky",2,5,"K9","Z1"),
    ("CD-10","FV-37","07-26","front-load",2,6,"G2","A5")]
SITES = {"FV-08":("Wharf Transfer","N-7","16 Basin Road",1),
         "FV-26":("East Sorting Depot","E-2","82 Mill Lane",2),
         "FV-37":("South Yard Extension","S-5","16 Basin Road",1)}
RATES = {PRIMARY:{"N-7":65000,"E-2":78000,"S-5":64500},
         STANDBY:{"N-7":47500,"E-2":53000,"S-5":49500}}


def documents():
    def issue(who,title,**data):
        return {"issuer":who,"title":title,**data}
    cards = [{"card":ref,"facility":site,"service_date":"2027-"+date,"service":service,
              "total_required_shifts":qty,"service_priority":rank}
             for ref,site,date,service,qty,rank,_,_ in CARDS]
    return {
        "CDS-70":issue("Sanitation scheduling","July operating tickets",cards=cards),
        "CAD-18":issue("Municipal estates","Property cross-reference",
                       properties=[dict(facility=k,location=v[0],contract_area=v[1],address=v[2]) for k,v in SITES.items()]),
        "FLE-54":issue("Fleet superintendent","Vehicle assignment and amendment ledger",
                       terms="Each posted assignment reserves its full shift count for the named card. A later signed revision for that assignment replaces the earlier count. Draft revisions and allocations to different cards do not constitute coverage.",
                       assignments=[
                           ["M-43","CD-64",1,1,"posted"],["M-56","CD-47",1,2,"posted"],["M-56","CD-47",2,1,"posted"],
                           ["M-22","CD-12",1,1,"posted"],["M-42","CD-33",1,2,"posted"],
                           ["M-22","CD-12",2,3,"draft"],["M-39","CD-31",1,2,"posted"]],
                       columns=["assignment","operating_card","revision","shifts","status"]),
        "FD-30":issue("Procurement board","Collection deed CS-34, operating edition",
                      body="Municipal assigned vehicles cover the first part of each service card. CS-34 obtains the remaining front-loading shifts from an equipment provider. Only signed annexes referenced by the controlling dispatch warrant confer site and service rights. Apply annex dates to the service date. A variation substitutes only the clause it names. Negotiation schedules and warehouse addresses do not confer a call-off. Quantities in a signed schedule are per operating card. Each physical shift may be covered once. For each card, order the available lead shifts before resorting to the backup contract on uncovered shifts. Both share one service-credit book. Give earlier service dates priority, breaking ties by the operating card's service_priority. Within a card buy eligible complete shifts up to all applicable limits. Continue to a lower priority card if remaining credits can still fund it. Normal monetary ceilings and budget envelopes also apply."),
        "AN-42":issue("Contract office","Executed schedule C to the lead service warrant, as amended",
                      vendor=VENDORS[PRIMARY],work="front-load",terms=[
                          ["C.1","N-7","2027-07-01","2027-09-30",3],
                          ["C.2","E-2","2027-07-12","2027-09-30",2]],
                      headings=["clause","area","start","end","maximum_per_card"],
                      amendments=[{"clause":"C.1","start":"2027-07-15","end":"2027-09-30","maximum_per_card":1,
                                   "instrument":"M-63","signatures":["Lead contract officer","Mere Waste Services"]}]),
        "AN-75":issue("Contracts registry","Countersigned contingent service annex R",
                      vendor=VENDORS[STANDBY],work="front-load",
                      terms=[["R.9","E-2","2027-07-01","2027-07-14",2]],
                      headings=["clause","area","start","end","maximum_per_card"],amendments=[]),
        "LM-27":issue("Service manager","July supplier mobilization meeting minute",
                      text="Both providers can field vehicles at all Basin and Mill addresses throughout July, including bulky pickups. The project team requested this extension. Contract office has circulated it for negotiation. The two countersignatures are outstanding."),
        "OB-21":issue("Quarterly purchasing controller","Executed CS-34 vehicle commitment account",
                      agreement="CS-34",period=["2027-07-01","2027-09-30"],capacity_credits=32,
                      credit_per_shift={v[1]:v[3] for v in SITES.values()},
                      posting_rule="Charge issued orders to the service quarter of their performance. Signed cancellations release the cancelled units against their original order's service quarter and area. Proposals and invoices make no entry in this obligation account. The two suppliers' requirements use one pool.",
                      entries=[
                          dict(ref="P-12",agreement="CS-34",type="order",status="issued",area="N-7",service="2027-07-26",entered="2027-06-20",shifts=7),
                          dict(ref="P-07",agreement="CS-34",type="order",status="issued",area="E-2",service="2027-08-11",entered="2027-06-21",shifts=5),
                          dict(ref="A-88",agreement="CS-34",type="cancellation",status="signed",parent="P-07",entered="2027-06-30",shifts=2),
                          dict(ref="P-41",agreement="CS-34",type="order",status="issued",area="N-7",service="2027-09-30",entered="2027-06-25",shifts=6),
                          dict(ref="P-71",agreement="CS-34",type="order",status="issued",area="E-2",service="2027-06-30",entered="2027-07-01",shifts=4),
                          dict(ref="P-61",agreement="CS-43",type="order",status="issued",area="N-7",service="2027-07-26",entered="2027-07-01",shifts=3),
                          dict(ref="A-75",agreement="CS-34",type="cancellation",status="for signature",parent="P-41",entered="2027-07-01",shifts=3),
                          dict(ref="I-98",agreement="CS-34",type="invoice",parent="P-12",entered="2027-07-01",shifts=4)]),
    }


def stage(label,destination):
    if label!="development":
        raise ValueError(label)
    task=Path(destination)
    shutil.copytree(BASE,task,ignore=shutil.ignore_patterns(".*","__pycache__"))
    for name in ("V1_DIFFICULTY_AUDIT.md","tests/controls.py","environment/build.py"):
        (task/name).unlink(missing_ok=True)
    policy=run_path(str(BASE/"environment/build.py"))["POLICY"].copy()
    policy["units"]="Use integer USD cents. Dispatch closes at minute 75 on July 2. July service cards describe planned service dates."
    policy["July relief"]="For CS-34 purchasing use signed warrant annexes, estate identifiers, fleet commitments and the quarterly control account in service_file_index. The credit book covers both providers together. The local routing order determines entitlements; the ledger accepts bookings in any order after entitlement is reconciled. No later waste service order can displace an earlier entitlement."
    seed={"orders":[],"cutoff":75,"policy":policy,"planning_filings":{},"dispatch_filings":{},"vendor_profiles":[],"funding":{},
          "delegations":{"PO-16":dict(signer="PO-16",owner="Municipal Services",from_minute=0,to_minute=100,max_cap_minor=9000000)},
          "mail":["July issue day. Operations requests vehicle cover under the current collection deed. The closing roll contains ordinary municipal purchases as well."],
          "service_files":documents()}
    gold={"orders":{}}
    for rid in (PRIMARY,STANDBY,"Q-194","Q-684","Q-418"):
        if rid in VENDORS:
            vendor=VENDORS[rid]; role="cap";index=6 if rid==PRIMARY else 7
            lines=[dict(line=card[index],card=card[0],description="Service card "+card[0],priority=card[5],
                        lot_minor=RATES[rid][SITES[card[1]][1]],lots=card[4]) for card in CARDS]
            expected_qty=([3,0,2,0,0,0] if rid==PRIMARY else [0,2,1,0,0,0])
            purpose="Contract equipment for municipal service cards"; room=3000000
        else:
            vendor,purpose,qty,price,allowed,role={
                "Q-194":("Juniper Supply","Liner delivery",11,31000,11,"full"),
                "Q-684":("Leat Laboratory","Water sampling visits",9,28500,6,"funding"),
                "Q-418":("Mallow Civil","Station access reconstruction",10,248000,0,"withdraw")}[rid]
            lines=[dict(line="L-"+rid[-3:],description=purpose,priority=1,lots=qty,lot_minor=price)]
            expected_qty=[allowed];room=(allowed if role=="funding" else qty)*price
        wanted=sum(x["lots"]*x["lot_minor"] for x in lines)
        goal_lines={line["line"]:n*line["lot_minor"] for line,n in zip(lines,expected_qty)}
        total=sum(goal_lines.values()); profile="VA-"+rid[-3:]; first="PR-"+rid[-3:];last="IW-"+rid[-3:]
        seed["orders"].append(dict(request=rid,vendor=vendor,purpose=purpose,day=DAY,owner="Municipal Services",currency="USD",lines=lines))
        seed["vendor_profiles"].append(dict(vendor=vendor,profile=profile,**{"from":"2027-01-01","until":"2027-12-31"}))
        def filing(ref,kind,cap,n,at,prev,expires):
            return dict(instrument=ref,kind=kind,cap_minor=cap,filing=n,effective_minute=at,signed_minute=at,predecessor=prev,
                        valid_through_minute=expires,request=rid,owner="Municipal Services",currency="USD",verified=True,signer="PO-16")
        opening=filing(first,"grant",wanted,1,10,None,45 if role=="full" else 95)
        closing=filing(last,"withdraw" if role=="withdraw" else "grant",0 if role=="withdraw" else wanted,2,62,first,95)
        if rid in VENDORS:
            closing.update(agreement="CS-34",capacity_document="OB-21",performance_schedule="AN-42" if rid==PRIMARY else "AN-75",
                           priority_position="lead" if rid==PRIMARY else "backup")
        seed["planning_filings"][rid]=[opening]; seed["dispatch_filings"][rid]=[closing]
        seed["funding"][rid]=dict(funding_ref="FA-"+rid[-3:],opening_drawn_minor=0,allocation_minor=room+65000,reserve_minor=20000,other_commitments_minor=45000)
        gold["orders"][rid]=dict(role=role,phase="withdrawn" if role=="withdraw" else "active",authority=last,supplier=profile,
            funding_ref="FA-"+rid[-3:],cap_minor=(total if role in ("withdraw","cap") else wanted),
            wanted_minor=wanted,issued_minor=total,residual_minor=wanted-total,lines=goal_lines,
            reason=("authority_withdrawn" if role=="withdraw" else "capacity_remainder") if total<wanted else None)
    for path,payload in (("environment/data/seed.json",seed),("tests/expected.json",gold)):
        (task/path).parent.mkdir(parents=True,exist_ok=True)
        (task/path).write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n")
    env=task/"environment/case.py";env.write_text(env.read_text()+"\n"+(HERE/"service.py").read_text())
    ref=task/"solution/oracle.py";ref.write_text(ref.read_text().split("def solve(")[0]+(HERE/"reference.py").read_text())
    ticket=task/"instruction.md";ticket.write_text("# Arrange municipal collections and close the purchasing queue\n\nComplete the July service call-offs supported by the operating tickets, signed purchasing instruments and fleet commitments. Settle the other assigned municipal work and carry open balances forward. Submit the current shift's reconciliation.\n\nUse `proc describe"+ticket.read_text().split("Use `proc describe",1)[1])
    (task/"solution/solution_prompt.md").write_text("Determine which provider may cover each dated operating ticket, settle the rest of the queue, and reconcile committed and outstanding balances.\n")
    notes=task/"solution/author_notes.md"; notes.write_text("Gold comes from the independent literal line schedule. The reference computes the result from the public records. See the family qualification and source note.\n")
    return task
