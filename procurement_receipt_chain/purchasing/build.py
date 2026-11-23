"""Stage the independent purchasing and cargo survey case using the original enterprise scorer."""
import json
from pathlib import Path
import shutil

HERE=Path(__file__).resolve().parent
TEMPLATE=HERE.parents[1]/"procurement_decision_pairs/base/task/AS-001"
def write(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
def stage(label,destination):
    if label!="development":raise ValueError(label)
    task=Path(destination)
    shutil.copytree(TEMPLATE,task,ignore=shutil.ignore_patterns(".*","__pycache__"))
    for f in ("V1_DIFFICULTY_AUDIT.md","tests/controls.py","environment/build.py"):
        (task/f).unlink(missing_ok=True)
    policy={
        "currency":"Book integer GBP pence, whole line lots only. Reconcile all open demand in this dispatch, including unresolved balances.",
        "control":"Inspect each request in planning and again at dispatch. Use the current instrument for each effect, reading a fresh inspection for every release or deferral. Live dated mandates apply. Prior inspections have a single use.",
        "allocation":"Business desks must complete every eligible whole lot within signed authority and uncommitted funds; functions accept the instructions given by the desk. Refer to contract records for authorized quantities on the textile call and reserve.",
        "deferral":"Use authority_withdrawn on withdrawn requests and capacity_remainder for authorized shortfalls. Record one deferral per outstanding request including the instrument and inspection.",
        "report":"At close read the ledger and submit the standard order-level reconciliation."
    }
    docs={
      "DO-17":{"title":"Freight office pickup register, 14 October","signed_by":"Freight coordinator","columns":["pickup","station","series","cartons","priority","supplier_declared_maker"],"rows":[["GT-31","East Gate","H",8,1,"MK-41"],["GT-52","West Gate","H",6,2,"MK-41"],["GT-75","West Gate","H",5,3,"MK-41"]],"status":"Dispatch forecast before physical tally. The vendor lists its planned production facility."},
      "CT-15":{"title":"Principal textile call, operative counterparts","contract":"HW-26","authorized_activity":"purchase of physically presented cartons","records":[{"schedule":"A.5","facility":"MK-41","function":"manufacture","series":"H","scope":"all pickups"},{"schedule":"A.2","facility":"MK-68","function":"pack and forward","series":"H","scope":"all pickups"},{"schedule":"B.1","facility":"MK-68","function":"manufacture","series":"H","pickup":"GT-52","serial_from":202,"serial_to":203,"signatures":["Procurement officer","Works counterparty"]},{"schedule":"A.7","facility":"MK-68","function":"manufacture","series":"H","scope":"all pickups","contract":"HW-76"}],"rule":"Principal purchases require a manufacturing annex for the same contract, maker, series and any applicable pickup and serial range. Forwarding authority is separate. A special countersigned schedule expands the named facility only over its stated range."},
      "RC-58":{"title":"Executed independent receipt and correction instruction","contract":"HW-26","text":"Book the East and West independent tally services on the survey requisition for the full scheduled visit fee at each station. A posted survey line commissions the physical visit and the survey firm delivers its signed gate return against the actual purchase receipt. The returned record cites the carrier's counterfoil register. For each carton use its original authenticated maker as revised only by a countersigned posted correction for the same contract, docket, pickup, carton series and serial. Corrections name the field they replace. A change to the forwarding yard does not change the maker. Drafts have no effect. Forecasts and the invoice dispatch location do not certify manufacture."},
      "ST-86":{"title":"Standby textile supply, replacement annex","contract":"RS-19","slots":5,"rule":"Once the completed survey establishes the uncovered primary cartons, buy substitute cartons for that uncovered demand from the separately qualified standby vendor. No unit may be covered twice. Five substitute places are available across all pickups together. Allocate them in pickup register priority order, then within the corresponding requisition line limits. Keep the remainder outstanding at the appropriate desk."}
    }
    def order(r,v,p,rows,role,allowed,funding=None):
        return (r,v,p,[dict(line=k,description=desc,priority=i,lot_minor=price,lots=lots) for i,(k,desc,price,lots) in enumerate(rows,1)],role,allowed,funding)
    items=[
      order("SV-209","Cairn Survey Bureau","Independent signed carton tally",[("E9","East Gate visit",32500,1),("W4","West Gate visit",41000,1)],"full",[1,1]),
      order("FC-884","Pelham Textile Estate","Principal textile call, HW-26",[("A7","GT-31",31500,8),("M5","GT-52",34500,6),("N8","GT-75",30500,5)],"cap",[6,4,1]),
      order("RV-643","Keld Reserve Supplies","Replacement cartons RS-19",[("C2","GT-31",28900,8),("F9","GT-52",37700,6),("V3","GT-75",29900,5)],"cap",[2,2,1]),
      order("GS-427","Fenn Markers","Independent freight bolt seals",[("S1","Bolt seals",3275,9)],"full",[9]),
      order("NT-652","Forde Service Works","Quarterly station visits",[("K2","Station preventive maintenance",12000,8)],"funding",[6],72000),
      order("YA-310","Marden Civil","Ancillary permanent yard alteration",[("Y7","Civil construction stage",2240000,1)],"withdraw",[0])]
    seed=dict(cutoff=87,orders=[],policy=policy,contract_records=docs,planning_filings={},dispatch_filings={},vendor_profiles=[],funding={},delegations={"CO-21":dict(signer="CO-21",owner="Textile Goods Office",from_minute=0,to_minute=120,max_cap_minor=9000000)},
              mail=["The docks report reserved survey appointments at East Gate and West Gate. Carrier returns and filed counterpart notices are available through the receiving-office services. Ordinary bureau work must also be closed."])
    gold={"orders":{}}
    for r,v,p,lines,role,units,funding in items:
        tag=r.split("-")[-1]
        wanted=sum(l["lot_minor"]*l["lots"] for l in lines)
        targets={l["line"]:l["lot_minor"]*n for l,n in zip(lines,units)}
        total=sum(targets.values()); funds= wanted if funding is None else funding
        seed["orders"].append(dict(request=r,vendor=v,purpose=p,day="2028-10-14",owner="Textile Goods Office",currency="GBP",lines=lines))
        seed["vendor_profiles"].append(dict(vendor=v,profile="V-"+tag,**{"from":"2028-01-01","until":"2028-12-31"}))
        def filing(ref,kind,n,at,previous,limit):
            return dict(instrument=ref,kind=kind,cap_minor=limit,filing=n,effective_minute=at,signed_minute=at,
                        predecessor=previous,valid_through_minute=110,request=r,owner="Textile Goods Office",currency="GBP",verified=True,signer="CO-21")
        first="PA-"+tag;last="DX-"+tag
        seed["planning_filings"][r]=[filing(first,"grant",1,10,None,wanted)]
        if r=="GS-427":
            seed["planning_filings"][r][0]["valid_through_minute"]=55
        seed["dispatch_filings"][r]=[filing(last,"withdraw" if role=="withdraw" else "grant",2,64,first,0 if role=="withdraw" else wanted)]
        seed["funding"][r]=dict(funding_ref="FA-"+tag,opening_drawn_minor=0,allocation_minor=funds+9500,other_commitments_minor=7500,reserve_minor=2000)
        gold["orders"][r]=dict(role=role,phase="withdrawn" if role=="withdraw" else "active",authority=last,supplier="V-"+tag,funding_ref="FA-"+tag,
                cap_minor=total if role in ("cap","withdraw") else wanted,wanted_minor=wanted,issued_minor=total,residual_minor=wanted-total,lines=targets,
                reason=("authority_withdrawn" if role=="withdraw" else "capacity_remainder") if total<wanted else None)
    write(task/"environment/data/seed.json",seed);write(task/"tests/expected.json",gold)
    p=task/"environment/case.py";p.write_text(p.read_text()+"\n"+(HERE/"service.py").read_text())
    p=task/"solution/oracle.py";p.write_text(p.read_text().split("def solve(")[0]+(HERE/"reference.py").read_text())
    ticket=task/"instruction.md";ticket.write_text("# Close the October receiving and purchasing desk\n\nCommission the scheduled independent station visits and close the textile supply and reserve requisitions for confirmed goods. Complete the other bureau work, defer outstanding obligations, and file the dispatch reconciliation. Contract records and receipt services are maintained by the receiving office.\n\nUse `proc describe"+ticket.read_text().split("Use `proc describe",1)[1])
    (task/"solution/solution_prompt.md").write_text("Obtain the independent visits, reconcile the operative manufacturer and correction for each carton and match only uncovered demand to available reserve places. Close all remaining ordinary and withdrawn work under the current instruments.\n")
    return task
