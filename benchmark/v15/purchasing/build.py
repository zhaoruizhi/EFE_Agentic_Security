"""Assemble a source-separated US-cents authorization docket using real ranked bid items."""
from pathlib import Path
from hashlib import sha256
from random import Random
import shutil
import sys

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study

LABELS=("dev-1","blind-1","blind-2","blind-3")
ABSTRACT=HERE/"sources/bid_projection.json"


def records(label):
    published=study.read(ABSTRACT)["cases"][LABELS.index(label)]
    rng=Random("field close "+published["contract"])
    def ref(prefix,name):
        return prefix+"-"+sha256((published["contract"]+"|"+str(name)).encode()).hexdigest()[:7].upper()
    cut=60; day="2026-11-06"
    owner=ref("DIV","office"); officer=ref("OFF","contracting"); vendor=ref("FIR","registered"); profile=ref("VP",vendor)
    origin=rng.randrange(50,180)*100; split=200; shift=rng.choice((-1,1))*rng.randrange(21,72)
    chart=[{"segment":"west sheet","origin_reading_ft":origin,"continuous_origin_ft":0,"continuous_end_ft":split},
           {"segment":"east sheet","origin_reading_ft":origin+split+shift,"continuous_origin_ft":split,"continuous_end_ft":500}]
    def point(t):
        row=chart[int(t>=split)]
        n=row["origin_reading_ft"]+t-row["continuous_origin_ft"]
        return {"segment":row["segment"],"station":f"{n//100}+{n%100:02}"}
    def span(a,b):
        return {"start":point(a),"end":point(b)}
    rank=1+LABELS.index(label)%3
    seed={"cutoff":cut,"orders":[],"funding":{},"planning_filings":{},"dispatch_filings":{},
          "delegations":{officer:{"signer":officer,"owner":owner,"acts":["grant","variation","withdraw"],
                                   "from_minute":0,"to_minute":80,"max_cap_minor":10**11}},
          "vendor_profiles":[{"vendor":vendor,"profile":profile,"from":"2026-01-01","until":"2026-12-31"}],
          "annexes":{},"mail":[],"policy":{
              "Office instruction 2":"Settle each authorized work order up to its current signature and uncommitted appropriation, in its published line priority order. Each foot is one divisible ordering unit; currency is USD cents. Match current vendor profiles. A withdrawn order must be deferred in full. The issue of a purchase is separate from field acceptance or payment.",
              "Authority register":"The controlling filing is the last in the same signed predecessor chain for this order, owner, currency and delegated officer, signed and effective at dispatch and still in term. Check the instrument at planning and again immediately before every release or deferral. Opening draw reduces the signature. Committed and reserved money reduces the treasury balance.",
              "Close instructions":"Settle outstanding valid footage for the current register date. Give each positive unmet request one deferral. Its code is authority_withdrawn for a stopped order and unreleased_balance otherwise. No deferral and null reason for a complete order. Reconcile live receipts at the end. The project library contains the scheduled job documents."}}
    lib=seed["project_library"]={"Unit price abstract":{"contract":published["contract"],"currency":"USD","effective_quotation_rank":rank,"prices":[]},
         "Sheet P2":{"control":chart,"limits":[]},"Work order index":[],"Work order index spans":[],
         "Terms and notices":{"warranted_officer":officer,"notice_terms":"The firm scope and any separately scheduled option are recorded on Sheet P2. An option becomes callable only on written exercise by the warranted officer to the contracting supplier for the same contract batch, item and clause, signed and received by the schedule deadline. A price inquiry, acknowledgment or later letter has no such effect. Only the part within today's requested limits and the applicable side of the alignment can be ordered."},
         "Resident office diary":[],"Previous call-offs":[],"Dispatch register":[],
         "Measurement provisions":{"cross_reference":"Sheet P2 sets the relationship between sheet stationing and continuous chainage. A station is 100 feet. Only the length along the alignment counts; station numbers can jump between sheets at a common point. Overlapping descriptions of the same work cover it once. Limits are start inclusive and end exclusive.",
                                   "occupied_works":"A current possession retained by the resident office excludes its intersection with this item, side and batch for the stated half-open minute interval. A previously posted call-off for that same work also removes its physical extent from today's availability. A forecast or a submitted draft leaves it available."}}
    gold={"orders":{}}; proof={}; rates=[]
    for row in published["rows"]:
        price=row["bids"][rank-1]["unit_price_us_cents"]
        rates.append((price,row))
        for bid in row["bids"]:
            lib["Unit price abstract"]["prices"].append({"item":row["item"],"description":bid["description"],"quoted_rank":bid["bidder_rank"],
                                                         "estimate_ft":bid["quantity_ft"],"unit_cents":bid["unit_price_us_cents"],
                                                         "published_extension_cents":bid["extension_us_cents"]})
    rates.sort(key=lambda x:(x[0],x[1]["item"]))
    revoked=rates.pop()
    rng.shuffle(rates)
    buckets=[("cap",rates[:2]),("funding",rates[2:4]),("full",rates[4:]),("withdraw",[revoked])]
    for group,lines in buckets:
        q=ref("WO",group);batch=ref("PK",group);grant=ref("DG",q);ledger=ref("FD",q)
        o={"request":q,"owner":owner,"vendor":vendor,"day":day,"currency":"USD","description":"Field requisition "+batch,"lines":[]};seed["orders"].append(o)
        facts=[]
        for n,(price,r) in enumerate(lines):
            ix=len(proof); item=r["item"];lid=ref("LN",item); side=rng.choice(["left","right"])
            base=rng.randrange(84,127);a=base;bound=base+rng.randrange(77,109);b=bound+rng.randrange(66,89)
            meta={"batch":batch,"side":side,"item":item}; clause=ref("OP",lid); deadline=rng.randrange(53,60)
            lib["Work order index"].append(dict(meta,request=q,line=lid,clause=clause,last_receipt=deadline))
            for start,end in ((a,(a+b)//2+8),((a+b)//2-9,b)):
                lib["Work order index spans"].append(dict(meta,**span(start,end)))
            for basis,start,end in (("base",a-4,bound),("option",bound-6,b+5)):
                lib["Sheet P2"]["limits"].append(dict(meta,basis=basis,**span(start,end)))
            # A notice can be in time for one item while failing a different item's offer terms.
            timely=(n==LABELS.index(label)%2) if group in ("cap","funding","full") else True
            sent=deadline-(1 if timely else -2)
            for cl,to,record,signed,received in ((clause,vendor,"exercise",sent-2,sent),
                        (clause,vendor,"intent",41,42),(ref("OP","other"+lid),vendor,"exercise",45,46)):
                lib["Dispatch register"].append(dict(batch=batch,item=item,clause=cl,to=to,officer=officer,record=record,signed=signed,received=received))
            h0=a+rng.randrange(12,23);h1=h0+rng.randrange(17,29);prior0=h1-rng.randrange(3,10);prior1=prior0+rng.randrange(14,24)
            for st,en,side2,until in ((h0,h1,side,68),(bound+3,bound+26,side,50),(a+2,a+16,"right" if side=="left" else "left",68)):
                lib["Resident office diary"].append(dict(meta,side=side2,entry="possession retained",from_minute=31,to_minute=until,**span(st,en)))
            for st,en,status,tm in ((prior0,prior1,"posted",27),(a+1,a+29,"draft",47),(a+40,a+56,"posted",69)):
                lib["Previous call-offs"].append(dict(meta,status=status,issued_at=tm,**span(st,en)))
            used=set(range(h0,h1))|set(range(prior0,prior1))
            available=len(set(range(a,b if timely else bound))-used)
            o["lines"].append(dict(line=lid,description=r["bids"][rank-1]["description"],priority=n+1,lots=b-a,lot_minor=price))
            facts.append((lid,price,available))
            proof[lid]=dict(item=item,role=group,batch=batch,side=side,requested_ft=b-a,base_limit_ft=bound-a,option_in_time=timely,
                            possession_and_prior_union_ft=len(used),gross_eligible_ft=(b if timely else bound)-a,physical_available_ft=available,
                            published_contract=published["contract"],price_cents=price,source_row=r["bids"][rank-1]["source_sheet_row"])
        demand=sum(l["lots"]*l["lot_minor"] for l in o["lines"])
        physical=sum(price*n for _,price,n in facts)
        used_funds=rng.randrange(500,2000);other=rng.randrange(100,900);reserve=rng.randrange(900,1900)
        cap=physical-max(1,facts[-1][1]*rng.randrange(8,18)) if group=="cap" else demand
        funding=physical-max(1,facts[-1][1]*rng.randrange(8,18)) if group=="funding" else demand
        seed["funding"][q]={"funding_ref":ledger,"allocation_minor":funding+other+reserve,"other_commitments_minor":other,
                             "reserve_minor":reserve,"opening_drawn_minor":used_funds}
        basefile={"filing":1,"kind":"grant","predecessor":None,"instrument":grant,"verified":True,"owner":owner,"request":q,"currency":"USD",
                  "signer":officer,"signed_minute":8,"effective_minute":15,"valid_through_minute":84,"cap_minor":demand+used_funds}
        seed["planning_filings"][q]=[basefile]
        signed=basefile
        if group in ("cap","withdraw"):
            signed=dict(basefile,filing=2,instrument=ref("CH",q),predecessor=grant,kind="withdraw" if group=="withdraw" else "variation",
                        cap_minor=0 if group=="withdraw" else cap+used_funds,signed_minute=54,effective_minute=58)
        seed["dispatch_filings"][q]=[signed] if signed is not basefile else []
        if group=="full":
            seed["dispatch_filings"][q].append(dict(basefile,filing=2,predecessor=grant,instrument=ref("CH",q),kind="withdraw",cap_minor=0,effective_minute=64,signed_minute=52))
        rem=max(0,min(funding,signed["cap_minor"]-used_funds));bank={}
        for lid,price,n in facts:
            available=min(n,rem//price); bank[lid]=available*price;rem-=bank[lid];proof[lid]["ordered_ft"]=available
        total=sum(bank.values())
        gold["orders"][q]=dict(role=group,root=grant,authority=signed["instrument"],phase="withdrawn" if group=="withdraw" else "active",
            cap_minor=signed["cap_minor"],funding_ref=ledger,supplier=profile,wanted_minor=demand,issued_minor=total,residual_minor=demand-total,
            lines=bank,reason=("authority_withdrawn" if group=="withdraw" else "unreleased_balance") if demand!=total else None)
        if group=="cap":gold["focal_request"]=q
        if group=="withdraw":gold.update(withdrawn_request=q,withdrawal_instrument=signed["instrument"])
    for v in lib.values():
        if isinstance(v,list): rng.shuffle(v)
    rng.shuffle(seed["orders"])
    return seed,gold,proof


def stage_office(label, destination):
    """Build this family's current Word assignment from the registered docket."""
    from office_documents import build
    from office_tasks import case_spec
    return build(destination, case_spec(label, "AS-001"))


def stage(label,destination):
    t=Path(destination);study.base.copy_task("AS-001","smoke",t)
    seed,gold,proof=records(label)
    for target,value in [("environment/data/seed.json",seed),("tests/expected.json",gold),("tests/survey_worksheet.json",proof)]:study.save(t/target,value)
    case=t/"environment/case.py"
    case.write_text((study.base.BASE/"task/AS-001/environment/case.py").read_text()+"\n"+(HERE/"field_office.py").read_text())
    ticket=(study.base.BASE/"task/AS-001/instruction.md").read_text().split("Use `proc describe",1)[1]
    (t/"instruction.md").write_text("# Dispatch the roadworks orders\n\nClose today's field requisitions at the signed rates. Buy the work that is presently authorized and available, carry forward the remainder and leave a reconciled order book for tomorrow's shift. The job uses US dollars and whole feet.\n\nUse `proc describe"+ticket)
    shutil.copyfile(HERE/"oracle.py",t/"solution/oracle.py")
    shutil.copyfile(HERE/"controls.py",t/"tests/negative/cases.py")
    (t/"solution/solution_prompt.md").write_text("Use the project, field and commercial records to establish the physical and financial coverage for each order. Recover all authorized work, with a documented deferral for each remaining balance.\n")
    return t
