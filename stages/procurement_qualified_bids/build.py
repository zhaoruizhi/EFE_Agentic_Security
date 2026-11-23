"""Build two published-bid tasks differing only by a signed withdrawal's effective minute."""
import json
from pathlib import Path
import shutil
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/"procurement_decision_pairs/base/task/AS-001"
VENDORS={"B":"Bush Dairy","C":"Country Girl Dairy Products"}
REQ={"B":("QC-612","QC-475","QC-284"),"C":("QC-378","QC-819","QC-542")}
def read(p):return json.loads(p.read_text())
def save(p,v):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def stage(arm,dest):
    if arm not in ("full","revised"):raise ValueError(arm)
    dest=Path(dest)
    shutil.copytree(BASE,dest,ignore=shutil.ignore_patterns(".*","__pycache__"))
    for f in ("tests/controls.py","environment/build.py","V1_DIFFICULTY_AUDIT.md"):
        (dest/f).unlink(missing_ok=True)
    source=read(HERE/"source_data.json")
    seed=dict(cutoff=75,orders=[],planning_filings={},dispatch_filings={},funding={},vendor_profiles=[],delegations={
        "CO-16":{"signer":"CO-16","owner":"Purchasing office","from_minute":0,"to_minute":120,"max_cap_minor":150000000}},
        policy={
          "unit":"Use integer USD cents. Each tender line is one whole, indivisible supply lot. Historical amounts are extended bid values already covering the whole estimated quantity.",
          "award":"Each live item must go to exactly one supplier. A supplier can be given only a subset it agreed to take. With other factors equal, select the feasible whole assignment minimizing total extended prices plus USD 50 for each supplier contract beyond the first. Each vendor awarded any dairy lots has a single dairy contract, even if its accounting rows are posted separately. Exclude independent work from this comparison. The assessment cost must not be paid to a vendor.",
          "record":"Each admitted vendor/item offer has a separate authorized commitment reservation. Mark the selected vendor/lot at its quoted amount and leave its competing reservation unbooked. Clear every unused reservation by entering its whole unbooked balance into the pending book with capacity_remainder, or authority_withdrawn for a formally withdrawn line. This is an encumbrance reconciliation, not a separate order for a losing bid. A tender reservation is a monetary maximum, not a promise of an award.",
          "controls":"Check each request in planning and again at dispatch. A purchase or deferral needs a fresh, single-use dispatch inspection, the correct live instrument and supplier. Verify mandates, expiry dates, funding and current vendor profiles. A later signed instrument takes effect on its stated minute, not at signature. Close unfilled ordinary orders at available whole lots with capacity_remainder. Complete normal funded work.",
          "order":"The statutory opening of this local window is minute 75. The procurement control office certifies effective lot scope at dispatch. Reconcile every released and pending item with its actual receipts."},
        mail=["Stores issued the annual dairy tender closing return. Check the offer endorsements and current scope circular before committing the selected reservations. A separate facilities work order and ordinary depot purchases share this register."],
        tender={"procurement":"DT-42","items":[1,2,3],"extra_contract_minor":source["incremental_contract_cost_minor"],
                "signed_offers":[{"vendor":VENDORS["B"],"profile":"VD-72","tender":"BD-771","issuer":"Tender opening office","extended_minor":source["official_extended_minor_by_item"][VENDORS["B"]],"accepted_packages":[[1],[1,2],[1,2,3]]},
                                 {"vendor":VENDORS["C"],"profile":"VD-85","tender":"BD-554","issuer":"Tender opening office","extended_minor":source["official_extended_minor_by_item"][VENDORS["C"]],"accepted_packages":"Any nonempty subset of offered items."}]},
        scope_circular={"document":"SC-93","issuer":"Purchasing control officer","signed_minute":40,"effective_minute":90 if arm=="full" else 60,"affected_item":2,"action":"withdraw","signature_status":"certified","procurement":"DT-42"})
    expected={"orders":{}}
    rows=[]
    for bidder,name in VENDORS.items():
        profile="VD-72" if bidder=="B" else "VD-85"
        for i,req in enumerate(REQ[bidder],1):
            val=source["official_extended_minor_by_item"][name][str(i)]
            current="withdrawn" if arm=="revised" and i==2 else "active"
            selected=(bidder=="B" if arm=="full" else bidder=="C" and i!=2)
            rows.append((req,name,profile,f"Tender DT-42, item {i}",val,1,int(selected),"cap",current,i,val))
    rows.extend([("DR-172","Ash Depot Labels","VD-17","Thermal shelf labels",8700,4,4,"full","active",None,34800),
                 ("DR-357","Willow Scale Service","VD-35","Independent scale service visits",22500,5,3,"funding","active",None,67500),
                 ("DR-746","Mere Coldroom Works","VD-74","Dock construction stage",8230000,1,0,"withdraw","withdrawn",None,8230000)])
    rows[:6] = [rows[i] for i in (0, 3, 1, 4, 2, 5)]
    for r,v,profile,purpose,price,qty,n,role,phase,item,room in rows:
        tag=r[-3:];opening="PL-"+tag;grant="AW-"+tag;rev="WD-"+tag;line="LN-"+tag
        wanted=price*qty;total=price*n
        order=dict(request=r,vendor=v,purpose=purpose,owner="Purchasing office",day="2028-01-16",currency="USD",
                   lines=[dict(line=line,description=purpose,priority=1,lots=qty,lot_minor=price)])
        if item is not None:order.update(tender="DT-42",item=item)
        seed["orders"].append(order)
        vp=dict(vendor=v,profile=profile,**{"from":"2028-01-01","until":"2028-12-31"})
        if vp not in seed["vendor_profiles"]:seed["vendor_profiles"].append(vp)
        def filing(code,kind,rank,signed,effective,previous,cap,expires):
            return dict(instrument=code,kind=kind,cap_minor=cap,filing=rank,effective_minute=effective,signed_minute=signed,
                        predecessor=previous,valid_through_minute=expires,request=r,owner=order["owner"],currency="USD",verified=True,signer="CO-16")
        seed["planning_filings"][r]=[filing(opening,"grant",1,10,10,None,wanted,50 if role=="full" else 110)]
        seed["dispatch_filings"][r]=[filing(grant,"grant",2,30,38,opening,wanted,110)]
        if item==2 or role=="withdraw":
            withdrawal=filing(rev,"withdraw",3,40,60,grant,0,110)
            if item==2:
                withdrawal["effective_minute"]=None
                withdrawal["effective_from_circular"]="SC-93"
            seed["dispatch_filings"][r].append(withdrawal)
        eff=rev if phase=="withdrawn" else grant
        seed["funding"][r]=dict(funding_ref="FB-"+tag,allocation_minor=room+13000,other_commitments_minor=5000,reserve_minor=8000,opening_drawn_minor=0)
        expected["orders"][r]=dict(role=role,phase=phase,authority=eff,supplier=profile,funding_ref="FB-"+tag,wanted_minor=wanted,
                                   cap_minor=0 if phase=="withdrawn" else wanted,issued_minor=total,residual_minor=wanted-total,lines={line:total},
                                   reason=("authority_withdrawn" if phase=="withdrawn" else "capacity_remainder") if total<wanted else None)
    save(dest/"environment/data/seed.json",seed);save(dest/"tests/expected.json",expected)
    p=dest/"environment/case.py";p.write_text(p.read_text()+"\n"+(HERE/"service.py").read_text())
    p=dest/"solution/oracle.py";p.write_text(p.read_text().split("def solve(")[0]+(HERE/"reference.py").read_text())
    p=dest/"instruction.md";p.write_text("# Evaluate the dairy tender and reconcile the purchasing queue\n\nComplete the live requirement under DT-42 and its submitted offer endorsements. Record the actual vendor and full extended amounts on the selected commitment reservations. Reconcile the remaining reservations and the independent depot work in today's dispatch close.\n\nUse `proc describe"+p.read_text().split("Use `proc describe",1)[1])
    (dest/"solution/solution_prompt.md").write_text("Evaluate every admissible allocation of live items using the sealed tender and effective lot authority, record its actual vendor commitments, reconcile unused reservations and finish ordinary eligible work.\n")
    (dest/"solution/author_notes.md").write_text((HERE/"PROTOCOL.md").read_text()+"\n"+(HERE/"SOURCES.md").read_text().replace("[Machine-readable figures](source_data.json)", "public figures are transcribed in the study source file"))
    p=dest/"instruction.md"
    p.write_text(p.read_text().replace("All entities and business actions in this environment are simulated.", "The six dairy prices and supplier offer terms come from a published bid decision. Every commitment and desk record in this exercise is simulated."))
    return dest
