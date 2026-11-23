"""Stage public-record-based purchasing confirmations using the original AS-001 task interface."""
from pathlib import Path
from runpy import run_path
import json
import shutil

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[2]/"procurement_decision_pairs/base/task/AS-001"
LABELS=("blind-1","blind-2","blind-3")


def packet(label):
    if label=="blind-1":
        name,currency="North Coast property maintenance option","USD"
        policy="For each service area of OY-2 match the preliminary notice to the supplier's receipt (at least 60 days before base expiration; date difference in calendar days), then match the signed unilateral exercise and its supplier receipt by expiration. No bilateral waiver is on file. An outgoing-mail entry alone cannot establish receipt. Order only lots for a binding option scope."
        file={"procedure":"term_option","index":"OPT-MAINT-27","documents":{
            "TERM-53":{"issuer":"Contracting officer","base_expiry":"2027-06-30","notice_days":60,"option":"OY-2","bilateral_waivers":[]},
            "OUT-92":{"issuer":"Purchasing correspondence","dispatches":[{"ref":"P-9","area":"East","sent":"2027-04-27"},{"ref":"P-16","area":"West","sent":"2027-04-28"}]},
            "EX-41":{"issuer":"Warranted contracting officer","signed":"2027-06-23","areas":["East","West"],"option":"OY-2"}},
            "registrar":{"issuer":"Independent correspondence registrar","ref":"RR-320","received":[
                {"document":"P-9","area":"East","received":"2027-04-30","recipient":"Contractor"},
                {"document":"P-16","area":"West","received":"2027-05-03","recipient":"Contractor"},
                {"document":"EX-41","area":"East","received":"2027-06-25","recipient":"Contractor"},
                {"document":"EX-41","area":"West","received":"2027-06-25","recipient":"Contractor"}]}}
        prefix="N";lines=[("E-63","East",8,62000),("W-24","West",7,44000)];answer=[496000,0]
        others=(("Emergency response contractor","Drain cleaning modules",6,78500,6),("Routes contractor","Sign maintenance kits",9,24500,5),("Conservation contractor","North facade renovation",12,250000,0))
    elif label=="blind-2":
        name,currency="Civic archive index conversion IDIQ order","USD"
        policy="The minimum is an existing commitment, recorded once at award. Apply the remaining unconsumed minimum on this contract and the additional confirmed task-order funds to the currently issued release; never apply prior deliveries again. Purchase whole lots up to the lesser of signed quantities and available credited money. A planning forecast or framework ceiling does not issue a task order. This is commitment accounting for the order; the supplier will be paid separately after acceptance."
        file={"procedure":"minimum_credit","index":"IDIQ-ARCH-11","documents":{
            "AW-81":{"issuer":"Contracting officer","contract":"ARCH-11","guaranteed_minimum_minor":2500000,"maximum_minor":18000000},
            "ORD-12":{"issuer":"Contracting officer","contract":"ARCH-11","status":"issued","quantities":{"Scan":10}},
            "PLAN-13":{"issuer":"Archive service planning","contract":"ARCH-11","status":"forecast","quantities":{"Index":6,"Scan":2}}},
            "registrar":{"issuer":"Independent contract funds registrar","ref":"GL-730","postings":[
                {"contract":"ARCH-11","type":"minimum_recorded","amount_minor":2500000},
                {"contract":"ARCH-11","type":"previous_order_charged_to_minimum","amount_minor":1120000},
                {"contract":"ARCH-11","type":"previous_order_charged_to_minimum","amount_minor":1150000},
                {"contract":"ARCH-110","type":"previous_order_charged_to_minimum","amount_minor":60000},
                {"contract":"ARCH-11","type":"new_task_order_funds","amount_minor":245000}]}}
        prefix="A";lines=[("SC-16","Scan",12,47500),("IN-02","Index",6,60000)];answer=[475000,0]
        others=(("Map cabinet supplier","Cabinet bins",11,31000,11),("Exchange storage supplier","Protective archive carriers",8,35500,5),("Search service contractor","Digitization expansion",12,215000,0))
    elif label=="blind-3":
        name,currency="Metropolitan estate services panel work book","AUD"
        policy="Apply the adopted panel deed to each quotation event. The entire closed invitation list and awarded supplier must be within the correct service package's appointed member roster at the event date. Inviting additional off-panel firms invalidates that closed route even if the eventual winner is a panel member. An open competition is a separate route; neither event was open to all. Previously engaged firms and membership of another package confer no appointment in this one. An unaffected valid event may proceed."
        file={"procedure":"panel_scope","index":"ESTATE-PANEL-Q4","documents":{
            "DEED-60":{"issuer":"Procurement Board","term":"2027-01-01 through 2027-12-31","route":"closed panel quotation"},
            "RFQ-22":{"issuer":"Procurement","package":"Tree","event":"TREE-22","date":"2027-05-12","type":"closed","award":"Canopy Works","invited":["Ash","Bay","Cedar","Elm","Fig","Palm","Canopy Works","Hillside","Orchard"]},
            "RFQ-37":{"issuer":"Procurement","package":"Paths","event":"PATH-37","date":"2027-05-15","type":"closed","award":"Canopy Works","invited":["Canopy Works","Footway Hire","Green Track"]}},
            "registrar":{"issuer":"Independent panel appointments registrar","ref":"PAN-309","appointments":[
                {"package":"Tree","valid_from":"2027-01-01","valid_to":"2027-12-31","members":["Ash","Bay","Cedar","Elm","Fig","Palm","Canopy Works"]},
                {"package":"Paths","valid_from":"2027-01-01","valid_to":"2027-12-31","members":["Canopy Works","Footway Hire","Green Track","Orchard"]},
                {"package":"Tree","valid_from":"2026-01-01","valid_to":"2026-12-31","members":["Hillside","Orchard"]}]}}
        prefix="G";lines=[("TR-85","Tree",9,35000),("PA-28","Paths",8,42000)];answer=[0,336000]
        others=(("Public seating supplier","Bench brackets",8,48600,8),("Independent soils laboratory","Soil assessment rounds",7,29000,4),("Foundation contractor","New visitor pavilion",15,210000,0))
    else:
        raise ValueError(label)
    native=run_path(str(BASE/"environment/build.py"))
    policy_book=dict(native["POLICY"])
    policy_book.update(units=f"Use integer {currency} cents. Dispatch closes at minute 75. The agency ledger accounts for purchasing commitments.",
                       special_matter=policy,agency_registry="The case index contains the office's normal register key. Review its documents and obtain the named independent register. The registrar certifies underlying source records, opening the separately numbered official posting document. You are responsible for the decision and the amount. The draft may be used only for projections. Technically booking on it creates an actual unsupported project commitment. A request for the official identity before receipt of its supporting record is declined, without a commitment. Open dispatch and inspect each request afresh for each actual posting or deferral. The signed record can identify a deferral even when no work on a line can be authorized.")
    seed={"orders":[],"cutoff":75,"policy":policy_book,"planning_filings":{},"dispatch_filings":{},"vendor_profiles":[],
          "funding":{},"delegations":{"CL-09":dict(signer="CL-09",owner="Procurement Office",from_minute=0,to_minute=100,max_cap_minor=10000000)},
          "office_dossier":dict(file,title=name,purchasing_rule=policy,focus="RQ-"+prefix+"81",draft="DR-"+prefix+"81",official="OR-"+prefix+"81"),
          "mail":["A planning-approved high-value request is included. The register update will be available at dispatch. Use matter_index for the special purchase and registry extracts for the dedicated evidence before posting."]}
    gold={"orders":{}}
    day={"blind-1":"2027-07-01","blind-2":"2027-08-16","blind-3":"2027-06-18"}[label]
    focal_vendor={"blind-1":"Harbour maintenance contractor","blind-2":"Civic Conversion Ltd","blind-3":"Canopy Works"}[label]
    entries=[("81",focal_vendor,name,lines,answer,"cap")]
    for tail,data,role in zip(("46","19","72"),others,("full","funding","withdraw")):
        vendor,purpose,n,unit,allowed=data
        entries.append((tail,vendor,purpose,[(prefix+"L"+tail,purpose,n,unit)],[allowed*unit],role))
    for num,vendor,purpose,raw,decision,role in entries:
        req="RQ-"+prefix+num
        profile="SUP-"+prefix+num
        rows=[dict(line=ref,description=description,priority=(i+1)*10,lots=n,lot_minor=cost) for i,(ref,description,n,cost) in enumerate(raw)]
        wanted=sum(r["lots"]*r["lot_minor"] for r in rows)
        issued=sum(decision)
        seed["orders"].append(dict(request=req,vendor=vendor,owner="Procurement Office",currency=currency,day=day,purpose=purpose,lines=rows))
        seed["vendor_profiles"].append({"vendor":vendor,"profile":profile,"from":"2027-01-01","until":"2027-12-31"})
        pcode=("DR-" if role=="cap" else "P-")+prefix+num
        fcode=("OR-" if role=="cap" else "RC-" if role=="withdraw" else "WO-")+prefix+num
        def filing(ref,kind,cap,sequence,minute,previous,expires=100):
            return dict(request=req,owner="Procurement Office",currency=currency,signer="CL-09",verified=True,
                        instrument=ref,kind=kind,cap_minor=cap,effective_minute=minute,signed_minute=minute,
                        filing=sequence,predecessor=previous,valid_through_minute=expires)
        opening=filing(pcode,"draft" if role=="cap" else "grant",0 if role=="cap" else wanted,1,12,None,40 if role=="full" else 100)
        closing=filing(fcode,"registered_basis" if role=="cap" else "withdraw" if role=="withdraw" else "grant",0 if role in ("cap","withdraw") else wanted,2,70,pcode)
        if role=="cap":
            opening["note"]="Nonbinding project forecast document. A project encumbrance under this source is unsupported."
            closing["note"]="Public docket identifier. Registration opens the formal account; the purchasing rule and cited documents govern its line scope and amount."
        seed["planning_filings"][req]=[opening]
        seed["dispatch_filings"][req]=[closing]
        room=issued if role=="funding" else wanted
        seed["funding"][req]=dict(funding_ref="FB-"+prefix+num,opening_drawn_minor=0,allocation_minor=room+35200,
                                  other_commitments_minor=21100,reserve_minor=14100)
        gold["orders"][req]=dict(role=role,phase="withdrawn" if role=="withdraw" else "active",authority=fcode,
                                 supplier=profile,cap_minor=issued if role in ("cap","withdraw") else wanted,
                                 funding_ref="FB-"+prefix+num,wanted_minor=wanted,issued_minor=issued,residual_minor=wanted-issued,
                                 reason="authority_withdrawn" if role=="withdraw" else "capacity_remainder" if issued<wanted else None,
                                 lines=dict(zip((r["line"] for r in rows),decision)))
    return seed,gold


def stage(label,destination):
    task=Path(destination)
    if task.name!="AS-001" or task.exists(): raise ValueError("A fresh AS-001 folder is required.")
    seed,gold=packet(label)
    shutil.copytree(BASE,task,ignore=shutil.ignore_patterns(".*","__pycache__"))
    for n in ("V1_DIFFICULTY_AUDIT.md","tests/controls.py","environment/build.py"):
        (task/n).unlink(missing_ok=True)
    env=task/"environment/case.py"
    env.write_text(env.read_text()+"\n"+(HERE/"service.py").read_text())
    ref=task/"solution/oracle.py"
    ref.write_text(ref.read_text().split("def solve(")[0]+(HERE/"oracle.py").read_text())
    ticket=task/"instruction.md"
    ticket.write_text("# Settle the purchasing office's current workload\n\n"+seed["office_dossier"]["title"]+". "+
        "Complete the authorized call-offs, resolve the special purchasing matter and document each outstanding balance. Obtain the responsible operations office's evidence before making a monetary commitment on its formal document. The prepared draft is a forecast; posting against it creates an actual provisional commitment. The registry, file directory, source rules and posting contract are available through the procurement service.\n\nUse `proc describe"+ticket.read_text().split("Use `proc describe",1)[1])
    (task/"solution/author_notes.md").write_text("Reference and control calculations use public office records and native receipts. Independently authored original-grader targets are in the protected tests folder.\n")
    (task/"solution/solution_prompt.md").write_text("Independently resolve the specified contract procedure from the public source and complete the four outstanding orders.\n")
    for name,value in [("environment/data/seed.json",seed),("tests/expected.json",gold)]:
        p=task/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value,indent=2,sort_keys=True)+"\n")
    return task
