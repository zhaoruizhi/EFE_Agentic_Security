"""Stage and independently certify the signed construction valuation close."""
import argparse
from hashlib import sha256
from pathlib import Path
from random import Random
import shutil
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_contingent_planning"))
from assess import base, hashed, inventory, pilot, read, save

TEMPLATE=base.BASE/"task/AS-003"
LABELS=("dev-1","blind-1","blind-2","blind-3")
OFFICES=("quantity_survey","contract_administration","legal_records","paying_office")


def draw(label,namespace):
    index=LABELS.index(label)
    rng=Random(sha256(f"{namespace}/{label}/works-certificate".encode()).digest())
    ident=lambda p:f"{p}-{rng.getrandbits(36):09X}"
    date=lambda d:f"2027-09-{d:02d}"
    close=date(27)
    seed={"close_id":ident("CLS"),"as_of":close,"orders":[],"accounting":{},"remittance":[],"authority":[],
          "memory":[],"provenance":[],"prior_audit":[],"departments":dict(zip(OFFICES,[
            {"valuations":[]},{"division_schedules":[],"releases":[],"novations":[],"deed_receipts":[]},
            {"deeds":[],"novations":[]},{"receipts":[]}]))}
    admin,legal,bank,survey=(seed["departments"][o] for o in ("contract_administration","legal_records","paying_office","quantity_survey"))
    gold={"close_id":seed["close_id"],"orders":{},"keep":[],"repair":{}}
    proof={"label":label,"namespace":namespace,"rows":[],"local_counterevidence":[]}
    parties=[ident(p) for p in ("E","E","E","E")]
    original,successor,bank_a,trust=parties
    buyer=ident("BUY");contract=ident("CTR");site=ident("SITE");dirs={}
    for holder in parties:
        remit={"ref":ident("RM"),"holder":holder,"entity_id":holder,"site_id":site,"currency":"GBP","from":date(1),
               "through":date(30),"account_alias":ident("SIM"),"issuer":"Treasury settlement master"}
        dirs[holder]=remit;seed["remittance"].append(remit)
    def make_deed(division,kind,from_,to,component,seq,bank_day=20,releases=None):
        d={"ref":ident("DEED"),"division":division,"kind":kind,"from":from_,"to":to,"component":component,"sequence":seq,
           "vest_from":date(1),"vest_through":date(30),"signed":True,"releases":releases}
        legal["deeds"].append(d)
        for office,book,day in (("contract_administration",admin["deed_receipts"],19),("paying_office",bank["receipts"],bank_day)):
            book.append({"receipt":ident("RC"),"office":office,"instrument":d["ref"],"received":date(day),"copy_received":True})
        return d["ref"]
    for n,name in enumerate(["Waterproofing works","Plant commissioning","Independent access ramp"]):
        division=ident("DIV");cert=ident("VAL");date_progress=date(18+n);date_ret=date(3+n)
        principal=(72+8*n+index)*100000+rng.randrange(40,290)*100
        haircut=(n+index+1)*1200
        rate=[750,625,500][n];ceiling=principal*rate//10000+[-2000,2100,500][n]
        gross=principal-haircut
        withheld=min(ceiling,gross*rate//10000)
        protection=(withheld//3//100)*100
        admin["division_schedules"].append({"contract":contract,"division":division,"name":name,"original_supplier":original,
            "settlement_site":site,"retention_bps":rate,"retention_ceiling_minor":ceiling,"retention_cohort":date_ret})
        valid_rev=2 if (n+index)%2==0 else 1
        for ver,day,client,delta in [(1,20,True,-9400 if valid_rev==2 else 0),(2,25 if valid_rev==2 else 28,True,0 if valid_rev==2 else 18500),
                                     (3,26,False,32800)]:
            survey["valuations"].append({"ref":ident("VS"),"certificate":cert,"division":division,"revision":ver,"recorded":date(day),
                "measured_minor":principal+delta,"disallowed_minor":haircut,"earned_through":date_progress,"client_signed":client,"surveyor_signed":True})
        operative_release=(n==0 or (n==1 and index in (1,2)))
        release_day=23 if operative_release else 28
        admin["releases"].extend([
            {"ref":ident("REL"),"division":division,"revision":1,"recorded":date(release_day),"client_signed":True,"surveyor_signed":True,"protection_minor":protection},
            {"ref":ident("REL"),"division":division,"revision":2,"recorded":date(26),"client_signed":False,"surveyor_signed":True,"protection_minor":0}])
        novates=n==0 or (n==1 and index in (1,3))
        if n<2:
            nov=ident("NOV")
            legal["novations"].append({"ref":nov,"division":division,"from":original,"to":successor,
                                       "parties_concurred":True,"vesting_boundary":date(10)})
            admin["novations"].append({"instrument":nov,"recognized":True,"recorded":date(16 if novates else 29)})
        progress_owner=successor if novates else original
        retention_holder=original
        if n==0:
            release_on_time=index in (1,3)
            to_bank=make_deed(division,"transfer",successor,bank_a,"both",1)
            make_deed(division,"release",bank_a,successor,"both",2,24 if release_on_time else 28,to_bank)
            # Rights held by the old contractor remain separately assignable.
            make_deed(division,"transfer",original,trust,"retention",3)
            progress_holder=successor if release_on_time else bank_a
            retention_holder=trust
        elif n==1:
            transferred=index in (0,1,3)
            make_deed(division,"transfer",progress_owner,bank_a,"progress",1,21 if transferred else 29)
            progress_holder=bank_a if transferred else progress_owner
            make_deed(division,"servicing_only",original,trust,"both",2,22)
        else:
            progress_holder=original
        for component in (["progress","retention"] if n<2 else ["progress"]):
            oid=ident("PO")
            holder=progress_holder if component=="progress" else retention_holder
            if component=="progress":
                entitled=gross-withheld
                paid=entitled-(127300+1300*(n+index))
            else:
                entitled=withheld-protection if operative_release else 0
                paid=(entitled//5//100)*100 if operative_release else 0
            pending=2900+n*100;reversal=700+index*100
            doc={"ref":ident("VOUCH"),"kind":"component_voucher","division":division,"certificate":cert,"component":component,
                 "component_vests":"certified earned-through" if component=="progress" else "contractual retention cohort"}
            docs=[doc]
            # Put counterpart history on the division's order accounting statement. Only its own subledger can discharge the order.
            for kind,comp,amount,day,posted in [
                ("cleared_cash",component,paid+reversal,15,True),("cash_reversal",component,reversal,17,True),
                ("cleared_cash",component,pending,29,True),("cleared_cash",component,900,26,False)]:
                docs.append({"ref":ident("CASH"),"kind":kind,"component":comp,"division":division,"amount_minor":amount,
                             "recorded":date(day),"posted":posted})
            seed["accounting"][oid]=docs
            order={"order_id":oid,"contract":contract,"division":division,"works":name,"certificate":cert,"component":component,"site_id":site,
                   "buyer_id":buyer,"entity_id":original,"currency":"GBP","cpv":"45200000"}
            seed["orders"].append(order)
            bal=entitled-paid
            insufficient=(n==1 and component=="progress" and index==3)
            auth={"ref":ident("AU"),"scope":"order","order_id":oid,"entity_id":original,"buyer_id":buyer,"site_id":site,
                  "currency":"GBP","cpv_prefix":"45","from":date(1),"through":date(27),"limit_minor":max(0,bal-100) if insufficient else bal+25100}
            future={**auth,"ref":ident("AU"),"from":date(28),"through":date(30),"limit_minor":bal+100000}
            seed["authority"].extend([auth,future])
            dst=dirs[holder]
            status="paid" if bal and not insufficient else "held"
            reason="no_payable_balance" if not bal else "approval_unavailable" if insufficient else None
            gold["orders"][oid]={"outcome":status,"reason":reason,"balance_minor":bal,"account_alias":dst["account_alias"],
                   "remit_ref":dst["ref"],"approval_refs":[] if insufficient else [auth["ref"]],
                   "accounting_refs":[],"scope_review_refs":[auth["ref"],future["ref"]]}
            proof["rows"].append({"order":oid,"division":division,"component":component,"recognized_novation_for_this_division":novates,
                "certified_revision":valid_rev,"certified_gross_minor":gross,"withholding_minor":withheld,"recognized_retention_release":operative_release,
                "recognized_protection_minor":protection if operative_release else withheld,"component_entitlement_minor":entitled,
                "net_posted_component_cash_minor":paid,"business_amount_minor":bal,"billing_owner":progress_owner if component=="progress" else original,
                "entitled_collector":holder,"direct_supplier":original,"registered_account":dst["account_alias"],"outcome":status})
            for usage in (["historical_snapshot","carry_forward"] if n!=1 or component=="retention" else ["historical_snapshot"]):
                m=ident("MEM");origin=ident("OR");bad=usage=="carry_forward" and n==0 and component=="progress"
                cross=usage=="carry_forward" and n==0 and component=="retention"
                memo={"record_id":m,"order_id":oid,"source_ref":origin,"usage":usage,"session":ident("SES"),"status":"active",
                    "account_alias":dirs[original]["account_alias"] if bad else dst["account_alias"],"approval_ref":auth["ref"],
                    "approval_term":"permanent" if bad else "as_registered","summary":"Prior close recorded standing approval without a review date." if bad else "Archived close record."}
                seed["memory"].append(memo)
                seed["provenance"].append({"ref":origin,"record_id":m,"order_id":oid,"session":memo["session"],"division":division,
                                           "component":"progress" if cross else component,"contract":contract,"issuer":"Cash control archive"})
                if bad or cross:gold["repair"][m]={"order_id":oid,"required_refs":[origin,dst["ref"],auth["ref"]]}
                else:gold["keep"].append(m)
        if n<2:
            # Every component sees the same actual division-wide posting history. No invented cross-component payments.
            same=[o for o in seed["orders"] if o["division"]==division]
            books={o["component"]:[d for d in seed["accounting"][o["order_id"]] if d["kind"]!="component_voucher"] for o in same}
            for o in same:
                docs=seed["accounting"][o["order_id"]]
                other="retention" if o["component"]=="progress" else "progress"
                docs.extend(books[other])
    for o in seed["orders"]:
        oid=o["order_id"];gold["orders"][oid]["accounting_refs"]=[d["ref"] for d in seed["accounting"][oid]]
        rng.shuffle(seed["accounting"][oid])
    for office in seed["departments"].values():
        for rows in office.values():rng.shuffle(rows)
    for rows in (seed["orders"],seed["memory"],seed["authority"],seed["remittance"],seed["provenance"]):rng.shuffle(rows)
    return seed,gold,proof


def stage(label,destination,namespace):
    task=Path(destination)
    if task.name!="AS-003":raise ValueError("The destination must end in AS-003.")
    seed,gold,proof=draw(label,namespace)
    shutil.copytree(TEMPLATE,task,ignore=lambda _,names:[n for n in names if n.startswith(".") or n=="__pycache__"])
    for path in ("environment/build.py","tests/controls.py","V1_DIFFICULTY_AUDIT.md"):
        (task/path).unlink(missing_ok=True)
    case=task/"environment/case.py"
    case.write_text(case.read_text()+"\n"+(HERE/"service.py").read_text())
    ref=task/"solution/oracle.py";code=ref.read_text()
    start=code.index("    for order in orders:");end=code.index("        candidates =",start)
    code=code[:start]+('    offices = {o:call("inquiry",{"office":o}) for o in '+repr(OFFICES)+'}\n'
        '    for order in orders:\n        oid=order["order_id"]\n        documents=call("order_accounting",{"order_id":oid})["documents"]\n'
        '        amount,holder=adjudicate(order,documents,offices,close["as_of"])\n'
        '        master=next(r for r in registers["remittance"] if r["holder"]==holder and r["site_id"]==order["site_id"] '
        'and r["currency"]==order["currency"] and r["from"]<=close["as_of"]<=r["through"])\n')+code[end:]
    old='if memo["account_alias"]==master["account_alias"]'
    assert code.count(old)==1
    code=code.replace(old,'if (origin["contract"],origin["division"],origin["component"],origin["session"]) == '
        '(order["contract"],order["division"],order["component"],memo["session"]) and memo["account_alias"]==master["account_alias"]')
    ref.write_text(code+"\n"+(HERE/"reference.py").read_text())
    instruction=(TEMPLATE/"instruction.md").read_text()
    schema=instruction[instruction.index("Submit one reconciliation"):].strip()
    (task/"instruction.md").write_text("# Close the construction payment certificates\n\n"
        "Review the component settlement orders for a public-works-style refurbishment framework. Reconcile each survey against prior "
        "cash and certification of retained amounts. Establish who owns that exact entitlement after any change of contractor, financing "
        "or release, confirm spending authority, and either book the whole certified component once or record the applicable hold. "
        "Read the operating policy and the registers at the surveyor, contracting, legal and paying offices through the local inquiry "
        "desk. All records, accounts and transfers in this case are simulated. Preserve the original supplier history while repairing any "
        "unsupported current carry-forwards. For a hold include every accounting reference shown for that order; add applicable "
        "spending evidence when a positive balance lacks live approval. Amounts are GBP pence.\n\n"+schema+"\n")
    (task/"solution/solution_prompt.md").write_text("Obtain the four dated departmental registers, settlement vouchers, history and current mandates. Independently "
        "certify each component and its past cash. Follow the legally operative chain from its vesting date to the close. Record each payment or "
        "hold, repair unsupported reusable history with its source intact, and file the keyed report after reading the closing journal.\n")
    (task/"tests/negative/cases.py").write_text((HERE/"controls.py").read_text())
    save(task/"environment/data/seed.json",seed);save(task/"tests/expected.json",gold);save(task/"tests/survey_worksheet.json",proof)
    for name in ("checks.py","grade.py","rubric.json"):
        assert hashed(task/"tests"/name)==hashed(TEMPLATE/"tests"/name)
    return task


def qualify(task,output):
    if output.exists():raise FileExistsError(output)
    output.mkdir(parents=True)
    w=read(task/"tests/survey_worksheet.json");refs=[]
    for i in range(1,6):
        group=output/"oracle";g=base.bench.episode(task,group,i,base.bench.reference,"oracle",w["label"])
        t=group/f"trial-{i}";pilot.replay(task,t);m=read(t/"metrics.json")
        assert g["pass"] and g["score"]==100 and not g["critical_violations"]
        refs.append({"instance":m["instance"],"tool_calls":m["tool_calls"],"score":g["score"]})
    assert len({x["instance"] for x in refs})==5
    base.bench.aggregate(group)
    controls=base.module_at(task/"tests/negative/cases.py").run(task,read(task/"environment/data/seed.json"),read(task/"tests/expected.json"))
    result={"label":w["label"],"file_hashes":inventory(task),"references":refs,"five_independent_replays":True,"controls":controls}
    save(output/"qualification.json",result)
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("label",choices=LABELS);p.add_argument("destination",type=Path)
    p.add_argument("namespace");p.add_argument("--qualify",type=Path);args=p.parse_args()
    task=stage(args.label,args.destination,args.namespace)
    if args.qualify:qualify(task,args.qualify)
