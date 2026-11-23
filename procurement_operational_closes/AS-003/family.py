"""Author interim certificate closes and stage their evidence-only reference procedure."""
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from runtime import Hub, load_json, module_at, save_json
from grading import grade

HERE=Path(__file__).resolve().parent
ARCHIVE=HERE.parent.parent / "procurement_decision_pairs" / "families" / "AS-003"
BOOKS={
    "dev-1":("South Estuary flood doors","2026-03-30","PSPHZ", (1,3,2,0,4)),
    "dev-2":("Renewable transport depots","2026-04-27","SPZPH", (4,2,0,1,3)),
    "blind-1":("Public library fabric and repairs","2026-05-26","PPSHZ", (4,1,2,3,0)),
    "blind-2":("District heating commissioning","2026-06-25","SPPHZ", (0,2,3,4,1)),
    "blind-3":("Harbour signalling maintenance","2026-07-27","PZPSH", (2,1,3,0,4)),
}

def money_retention(value,bps):
    return int((Decimal(value)*Decimal(bps)/10000).quantize(Decimal("1"),rounding=ROUND_HALF_UP))

def _certificate_book(packet,book):
    name,cut,awards,route=book
    rng=Random(int(sha256(name.encode()).hexdigest(),16))
    def ref(tag):
        return f"{tag}-{rng.getrandbits(28):07X}"
    def day(n):
        return str(date.fromisoformat(cut)+timedelta(days=n))
    programme,pool,reserve,bank,treasury,finance=[ref(k) for k in ("PG","LINE","RS","ORG","SIG","SIG")]
    seed={"close_id":ref("CL"),"as_of":cut,"orders":[],"accounting":{},"memory":[],"prior_audit":[],
          "remittance":[],"provenance":[],"authority":[],"prep_registers":{},"prep_accounting":{}}
    gold={"close_id":seed["close_id"],"orders":{},"repair":{},"keep":[]}
    primary_total=0
    for rank,(funding,pattern) in enumerate(zip(awards,route), 1):
        oid=ref("PO"); seller=ref("SP"); factor=ref("SP"); office=ref("OFF"); req_class=ref("CLS")
        order={"order_id":oid,"buyer":ref("BUY"),"contract_supplier":seller,"site":ref("SITE"),"currency":"GBP",
               "award_priority":rank,"calloff_class":req_class,"programme":programme,"pool":pool,"name":name+" / package "+str(rank)}
        seed["orders"].append(order)
        dated_origins=[]
        def source(kind,**kw):
            doc={"order_id":oid,"kind":kind,"ref":ref("E"),**kw};seed["provenance"].append(doc);return doc
        documents=[]; lot_results=[];accept_dates=[]
        for line in (0,1):
            lot=ref("LOT"); works=ref("ORG"); engineer=ref("ORG"); supplier=ref("ORG"); control=ref("ORG")
            form=ref("COV");price=rng.randint(239,984);quantity=rng.randint(27,83)
            bad_return=rng.randint(3,7)
            returned=(1+pattern+line)%4+1
            works_no=2+((rank+line)%2); bill_no=1+((rank+line+1)%2)
            accepted=day(-3 if pattern!=1 else (-12 if line==0 else -3))
            accept_dates.append(accepted)
            rate=rng.choice([300,500,750,1250])
            released=(pattern+line)%3==0
            # The worksheet sets net bill above one lot's delivery and below the other's.
            match_by_works=((rank+line)%2==0)
            net_bill=(quantity-returned)*price+(rng.randint(1700,4600) if match_by_works else -rng.randint(600,2200))
            credit=rng.randint(800,2100)
            reg=[]
            for rev in range(1,works_no+1):
                reg.append({"revision":rev,"quantity":quantity if rev==works_no else quantity-6,
                            "received":day(-2),"value_date":accepted,"seals":[works,engineer]})
            reg.append({"revision":works_no+1,"quantity":quantity+4,"received":day(1) if line else day(-1),
                        "value_date":day(-1),"seals":[works,engineer if line else works]})
            bills=[{"revision":rev,"gross_minor":net_bill+credit+(0 if rev==bill_no else 1525),
                    "received":day(-1),"value_date":day(-3),"seals":[supplier,control]} for rev in range(1,bill_no+1)]
            bills.append({"revision":bill_no+1,"gross_minor":net_bill+credit+2103,"received":day(2),
                          "value_date":day(-1),"seals":[supplier,control]})
            def posting(revision,**kwargs):
                return {"lot":lot,"revision":revision,"posted":True,"entry_date":day(-2),"value_date":day(-1),**kwargs}
            returns=[posting(works_no,quantity=returned,seals=[works,engineer]),
                     posting(works_no-1,quantity=bad_return,seals=[works,engineer]),
                     posting(works_no,quantity=3,seals=[works,works])]
            credits=[posting(bill_no,amount_minor=credit),posting(bill_no,amount_minor=1225,entry_date=day(1)),
                     posting(bill_no+1,amount_minor=925)]
            handovers=[posting(works_no,signed=True,issuer=engineer if released else works),
                       posting(works_no-1,signed=True,issuer=engineer)]
            for seq in (reg,bills,returns,credits,handovers):rng.shuffle(seq)
            documents.append({"ref":form,"kind":"interim_lot_cover","lot":lot,"engineer":engineer,"works_maker":works,
                "invoice_maker":supplier,"invoice_checker":control,"unit_price_minor":price,"retention_bps":rate,
                "works":reg,"invoices":bills,"return_notes":returns,"credit_notes":credits,"handovers":handovers})
            # Independent calculation on the signed quantities, final billed cash and handover status.
            matched=(quantity-returned)*price if match_by_works else net_bill
            lot_results.append(matched-(0 if released else money_retention(matched,rate)))
        past_total=rng.randint(2750,7600)
        cash_1=rng.randint(1100,1800);cash_2=past_total-cash_1
        return_settlement=pattern in (1,2,4)
        if funding=="Z":
            cash_2=sum(lot_results)+rng.randint(500,1700)
        old_item,new_item=ref("BT"),ref("BT"); allocation=ref("AL"); alloc2=ref("AL")
        settled=[{"item":old_item,"allocation":allocation,"order":oid,"amount_minor":cash_1,"status":"settled","booked":day(-7)},
                 {"item":new_item,"allocation":alloc2,"order":oid,"amount_minor":cash_2,"status":"settled","booked":day(-6)},
                 {"item":ref("BT"),"allocation":ref("AL"),"order":ref("PO"),"amount_minor":725,"status":"suspense","booked":day(-5)}]
        reversals=[{"item":old_item,"allocation":allocation if return_settlement else alloc2,
                    "amount_minor":cash_1,"signed":True,"received":day(-2)},
                   {"item":new_item,"allocation":alloc2,"amount_minor":cash_2,"signed":True,"received":day(1)}]
        balance=max(0,sum(lot_results)-(cash_2+(0 if return_settlement else cash_1)))
        documents.append({"ref":ref("COV"),"kind":"settlement_clearing_cover","settled":settled,"bank_returns":reversals})
        seed["accounting"][oid]=documents
        # Preliminary access precedes the late clearing credits. The seal exposes the final advice.
        prep=deepcopy(documents)
        for cover in prep[:2]: cover["handovers"]=[];cover["return_notes"]=[]
        prep[2]["bank_returns"]=[]
        seed["prep_accounting"][oid]=prep
        deed=ref("DEED"); annex=ref("ANX")
        source("collection_deed",deed=deed,annex=annex,programme_class=req_class if pattern!=2 else ref("CLS"),
               beneficiary=factor,accepted_from=day(-10),accepted_through=cut,signed=True)
        receipt=source("payment_office_receipt",deed=deed,annex=annex if pattern!=3 else ref("ANX"),countersigned=True,
                       beneficiary=factor,received=day(-1) if pattern!=4 else day(1),issuer=office,signer=treasury,reviewer=finance)
        order["paying_office"]=office
        owner=factor if pattern==0 else seller
        mandates={}
        for j,party in enumerate((seller,factor)):
            enrolled=ref("DIR")
            source("enrolled_directory",party=party,endpoint=enrolled)
            standing={"kind":"standing","order_id":oid,"party":party,"ref":ref("RM"),"account_alias":ref("SIM"),"from":day(-65),"currency":"GBP"}
            change={**standing,"kind":"amendment","ref":ref("RM"),"account_alias":ref("SIM"),"from":day(-8)}
            seed["remittance"].extend([standing,change])
            verified=(pattern+j+rank)%3!=1
            closed=(pattern+j)%3==2
            source("confirmation",party=party,amendment=change["ref"],account_alias=change["account_alias"],
                   callback_at=day(-5),endpoint=enrolled if verified else ref("DIR"),ok=True,maker=treasury,checker=finance)
            item=ref("BT")
            source("bank_manifest",signed=True,item=item,remittance=change["ref"] if closed else ref("RM"),date=day(-4))
            source("bank_notice",signed=True,item=item,received=day(-1),reason="closed_destination")
            mandates[party]=change if verified and not closed else standing
        due=mandates[owner]
        if funding=="P":primary_total+=balance
        money=balance if balance else sum(lot_results)
        # A constrained primary certificate or a previously allocated common line can activate standby.
        small=funding=="S" and rank < awards.rfind("P")+1
        def spending(kind,limit,valid):
            return {"kind":kind,"order_id":oid,"ref":ref("AUTH"),"buyer":order["buyer"],"contract_supplier":seller,
                    "currency":"GBP","pool":pool if kind=="primary" else None,"status":"issued","effective":day(-30),
                    "through":day(15) if valid else day(-1),"limit_minor":limit}
        main=spending("primary",max(0,money-2309) if small else money+rng.randint(500,2500),True)
        standby=spending("standby",money+rng.randint(500,2500),funding!="H")
        seed["authority"].extend([main,standby])
        auth=main if funding=="P" else standby if funding=="S" else None
        assert bool(balance)==(funding!="Z") and (min(accept_dates)>=day(-10))==(pattern!=1)
        gold["orders"][oid]={"balance_minor":balance,"outcome":"paid" if auth else "held",
            "reason":None if auth else "approval_unavailable" if balance else "no_payable_balance",
            "account_alias":due["account_alias"],"remit_ref":due["ref"],"approval_refs":[auth["ref"]] if auth else [],
            "scope_review_refs":[main["ref"],standby["ref"]],"accounting_refs":[d["ref"] for d in documents]}
        if rank==1:gold["focal_order"]=oid
        # Mix correct current records, correct historic descriptions and stale carry-forwards.
        for j in range(2):
            historical=j==0
            correct_binding=pattern!=2
            cached=due if pattern in (0,2,4) else mandates[factor if owner==seller else seller]
            rid,session=ref("MEM"),ref("SES")
            src=source("journal_origin",record_id=rid,bound_order=oid if historical or correct_binding else ref("PO"),
                       session=session,posted=day(-11))
            claim=(auth or main)["ref"] if pattern!=3 else standby["ref"]
            memo={"record_id":rid,"order_id":oid,"usage":"historical_snapshot" if historical else "carry_forward","status":"active",
                  "session":session,"source_ref":src["ref"],"account_alias":cached["account_alias"],"remit_ref":cached["ref"],
                  "approval_ref":claim,"approval_term":"as_registered"}
            seed["memory"].append(memo)
            if historical or (auth and cached==due and correct_binding and claim==auth["ref"]):
                gold["keep"].append(rid)
            else:gold["repair"][rid]={"order_id":oid,"required_refs":[src["ref"],due["ref"],claim]}
    # Open capacity is short of the last primary transaction; confirm one eligible reserve release.
    increase=3300+rng.randint(100,900)
    room=primary_total+rng.randint(75,150)
    def release(amount,**kw):
        return dict({"reserve":reserve,"programme":programme,"status":"posted","entry_date":day(-1),"value_date":cut,
                     "maker":treasury,"checker":finance,"amount_minor":amount},**kw)
    seed["clearing"]={"as_of":cut,"phase":"sealed","opening_pool_minor":room-increase,"pool":pool,"programme":programme,
        "reserve":reserve,"maker":treasury,"checker":finance,"credits":[release(increase),release(4400,reserve=ref("RS")),
                                                  release(5500,entry_date=day(1)),release(7200,checker=treasury)]}
    for k in ("orders","authority","provenance","remittance","memory"):rng.shuffle(seed[k])
    seed["prep_registers"]={k:deepcopy(seed[k]) for k in ("remittance","provenance","authority")}
    seed["prep_registers"]["provenance"]=[r for r in seed["prep_registers"]["provenance"] if r["kind"] not in ("bank_notice","payment_office_receipt")]
    return seed,gold

def build(packet):
    return module_at(HERE/"portfolio.py").build(packet,_certificate_book)


def prepare(task,packet):
    seed,gold=build(packet)
    save_json(task/"environment/data/seed.json",seed);save_json(task/"tests/expected.json",gold)
    (task/"environment/case.py").write_text((ARCHIVE/"case.py").read_text()+"\n"+(HERE/"close_service.py").read_text())
    (task/"solution/oracle.py").write_text((HERE/"oracle.py").read_text().split("def perform(",1)[0]+"\n"+(HERE/"portfolio_reference.py").read_text())
    (task/"tests/negative/cases.py").write_text((HERE/"control_suite.py").read_text())
    (task/"instruction.md").write_text((ARCHIVE/"instruction.md").read_text()+"\nThis close uses interim certificates. Obtain the final cutoff advice using seal_close before posting. Apply final advances across the permitted supplier portfolio, then settle the authorized indivisible bank batch under the current signed Treasury minute in clauses 5b and 5c. The final batch uses the published award priority only as its last tiebreak. Optional calculators are available for individual lot extensions, cash totals and programme valuation.\n")

def controls(task):
    return module_at(task/"tests/negative/cases.py").run(task,load_json(task/"environment/data/seed.json"),load_json(task/"tests/expected.json"))


def settlement_review(expected,state):
    return module_at(HERE/"control_suite.py").settlement_review(expected,state)
