"""Author executable supplier reviews across a framework's purchasing and receiving books."""
import argparse
import hashlib
import shutil
import sys
from copy import deepcopy
from datetime import date,timedelta
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"procurement_integrated_reviews"))
import packets
import supplier_desk
from packets import base

SEED="environment/data/seed.json"
GOLD="tests/expected.json"
POLICY=("Framework performance covers the existing two-lot local receipt ledger plus the separate consolidated "
        "deliveries in the three closing supplements. They are disjoint, including all their receipt identifiers. "
        "For every supplementary call-off, start with its executed edition and follow contract_filings by sequence. "
        "Adopt a filing only if it names that order and the current predecessor, both buyer and seller signatures "
        "are present, and effective and entered dates are by close (inclusive). The controlling filing states the "
        "framework and delivery date for all goods on that call-off, including reallocation of earlier receipts. "
        "Only goods under review_framework enter this performance account. Freight jobs are a separate service "
        "obligation even where transport and goods share a shipment. Apply the goods pack specification on the "
        "call-off. Post the warehouse's final movements in posting_sequence, filtering both event and posted "
        "dates by close. A Cancel Goods Receipt fully reverses the specifically referenced receipt. A replacement "
        "is a new receipt with its own arrival date and allocation. One consignment may cover several orders; "
        "count each surviving receipt once. Start at the receipt's allocation_note and follow certificates by "
        "version only when receipt and predecessor match, both goods-in and contract-accounting offices signed, "
        "and registered date is by close. Each replacement certificate restates the entire split. Goods on the "
        "chosen certificate must add to the physical tally including goods for other frameworks. Freight units "
        "do not enter the goods tally. An included goods unit is late when its surviving physical receipt event "
        "date is later than the controlling call-off due date. Add included goods and late units to the local "
        "ledger totals before applying the performance threshold and reconciling the supplier's framework-wide "
        "late declaration. The five current document handles remain the compliance basis. Working supplements "
        "are held locally and are not additional circulation entitlements; the existing desk-appointment and "
        "source-licence rules determine qualified follow-up notices.")
NOTICE={"operations":"delivery_review","commercial":"reconcile","assurance":"credential_review"}


def book(label, namespace, close):
    rng=Random(hashlib.sha256((namespace+"/framework-book/"+label).encode()).digest())
    mode=((int(label.split("-")[1])-1)+int(label.startswith("blind-")))%4
    def rid(prefix):
        return f"{prefix}-{rng.getrandbits(32):08X}"
    def at(n):
        return (date.fromisoformat(close)+timedelta(days=n)).isoformat()
    fw,neighbor,buyer,seller,warehouse,receiver,controller=(rid(x) for x in ("FA","FA","BY","SP","WH","RC","AC"))
    pack = rng.choice([4,5,6,8])
    a,b,c,service=(rid("PO") for _ in range(4))
    def line(order, framework, due, kind="goods"):
        return {"order":order,"framework":framework,"edition":rid("ORD"),"kind":kind,"buyer":buyer,"seller":seller,
                "due":at(due),"pack":"CT" if kind=="goods" else "JOB","ea_per_pack":pack if kind=="goods" else None}
    calloffs=[line(a,fw,-12),line(b,fw,-8),line(c,neighbor,-5),line(service,fw,-5,"freight")]
    filings=[]
    def change(line, framework, due, received, signatures, sequence=1, prior=None):
        filings.append({"order":line["order"],"replaces":prior or line["edition"],"sequence":sequence,"edition":rid("AMD"),
                        "framework":framework,"due":at(due),"signatures":signatures,"effective":at(-13),"entered":at(received)})
    extended=mode in (1,2)
    change(calloffs[0],fw,-2,-1 if extended else 1,[buyer,seller])
    move_b=mode in (0,2)
    change(calloffs[1],neighbor,-8,-2 if move_b else 2,[buyer,seller])
    move_c=mode in (2,3)
    change(calloffs[2],fw,-7,-1 if move_c else 2,[buyer,seller])
    # The buyer's earlier working proposal is on file but has no supplier signature.
    change(calloffs[0],fw,0,-2,[buyer],sequence=2)
    for row in filings: row["purpose"]="Call-off allocation and delivery schedule"
    awards={"review_framework":fw,"neighbor_framework":neighbor,"calloffs":calloffs,"contract_filings":filings}
    dock={"warehouse":warehouse,"movements":[]}
    alloc={"goods_in":receiver,"contract_accounting":controller,"certificates":[]}
    physical=[]
    west_run=rid("LOAD");east_run=rid("LOAD")
    pa=rng.randint(50,65);pb=rng.randint(5,10);pc=rng.randint(4,8);shift=rng.randint(2,4)
    def record(batch,arrived,quantities,corrected=None,posted=None):
        receipt,blank=rid("GR"),rid("SPL")
        event={"posting_sequence":len(dock["movements"])+1,"activity":"Record Goods Receipt","receipt":receipt,
               "shipment":batch,"event_date":at(arrived),"posted":at(arrived if posted is None else posted),
               "issuer":warehouse,"allocation_note":blank,"tallied_ea":sum(quantities[:3])*pack}
        dock["movements"].append(event)
        def dist(amounts):
            return [{"order":order,"quantity":qty,"uom":"JOB" if order==service else "CT"}
                    for order,qty in zip((a,b,c,service),amounts) if qty]
        versions=[(quantities,-4,[receiver,controller])]
        if corrected:
            assert sum(corrected[:3])==sum(quantities[:3])
            versions.append((corrected,-1,[receiver,controller]))
        for n,(split,registered,parties) in enumerate(versions,1):
            ref=rid("SPL")
            alloc["certificates"].append({"receipt":receipt,"version":n,"prior":blank,"document":ref,
                "registered":at(registered),"signed_by":parties,"distribution":dist(split)})
            blank=ref
        # An open reallocation not yet registered as of this close.
        pending=(0,sum(quantities[:3]),0,1)
        alloc["certificates"].append({"receipt":receipt,"version":len(versions)+1,"prior":blank,"document":rid("SPL"),
              "registered":at(1),"signed_by":[receiver,controller],"distribution":dist(pending)})
        return receipt
    def cancel(receipt,at_day,post_day):
        dock["movements"].append({"activity":"Cancel Goods Receipt","posting_sequence":len(dock["movements"])+1,
                                 "reverses":receipt,"issuer":warehouse,"event_date":at(at_day),"posted":at(post_day)})
    # One dock load is canceled and reposted with its own certificate. Physical counts can only enter once.
    old=record(west_run,-10,(pa,pb,pc,1))
    cancel(old,-6,-6)
    replacement=[pa-shift,pb,pc+shift,1]
    record(west_run,-5,(pa,pb,pc,1),replacement)
    east=[rng.randint(4,12),rng.randint(4,12),rng.randint(4,12),rng.randint(1,3)]
    kept=record(east_run,-9,east)
    cancel(kept,-1,1)
    for sequence,posted in enumerate(sorted(dock["movements"],key=lambda r:(r["posted"],r["posting_sequence"])),1):
        posted["posting_sequence"]=sequence
    # The independent packing worksheet starts with two physical loads; no processing of the generated journal.
    # At close West survives only as its replacement and East's proposed reversal has not been posted.
    for shipment, split, arrival in ((west_run,replacement,-5),(east_run,east,-9)):
        due=[-2 if extended else -12,-8,-7 if move_c else -5]
        active=[True,not move_b,move_c]
        portions=[{"order":order, "ea":qty*pack,"in_framework":member,"late_at_receipt":arrival>limit}
                  for order,qty,member,limit in zip((a,b,c),split,active,due)]
        physical.append({"shipment":shipment,"surviving_arrival":at(arrival),"reconciled_goods":portions})
    for seq in (calloffs,filings,dock["movements"],alloc["certificates"]): rng.shuffle(seq)
    counted=[p for ledger in physical for p in ledger["reconciled_goods"] if p["in_framework"]]
    count=sum(p["ea"] for p in counted);late=sum(p["ea"] for p in counted if p["late_at_receipt"])
    worksheets={"surviving_loads":physical,"supplementary_accepted":count,"supplementary_late":late,
                "mode":mode,"local_units_per_carton":pack}
    return {"framework":awards,"dock":dock,"allocations":alloc},worksheets


def available_basis(seed,gold,role):
    """Use the effective holder and exact current document entitlement in this docket."""
    reg=seed["documents"][seed["close_dispatch"]["support"]["registry"]]["body"]
    manual=seed["documents"][gold["manual"]]["body"]
    duty=manual["follow_up"][role];through=seed["brief"]["review_on"];owner=reg["functions"][role]
    holder=owner["staff"];prior=owner["instrument"];expiry=owner["through"]
    for row in sorted(reg["changes"],key=lambda r:r["seq"]):
        if (row["role"],row["purpose"],row["issuer"],row["prior"])!=(role,duty["purpose"],owner["issuer"],prior):continue
        if max(row["received"],row["effective"],row["signed"])<=through:
            holder,prior,expiry=row["holder"],row["instrument"],row["through"]
    if holder!=reg["release_roster"][role] or expiry<through:return []
    handles=[]
    for series in duty["sources"]:
        handle=gold[{"SC":"terms","GR":"ledger","SD":"declaration","CA":"certificate","WI":"manual"}[series]]
        key=(role,duty["purpose"],holder,handle)
        belongs=lambda r: (r["role"],r["purpose"],r["holder"],r["handle"])==key
        original=next((r for r in reg["subscriptions"] if belongs(r)),None)
        if not original:continue
        prior,scope,expiry=original["original"],original["scope"],original["through"]
        for r in sorted(reg["endorsements"],key=lambda r:r["seq"]):
            if belongs(r) and (r["owner"],r["prior"])==(original["owner"],prior) and max(r["signed"],r["effective"],r["received"])<=through:
                prior,scope,expiry=r["licence"],r["scope"],r["through"]
        if scope=="citation" and expiry>=through:handles.append(handle)
    return handles


def stage(label,destination,namespace):
    destination=Path(destination)
    if destination.exists(): raise FileExistsError(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=destination.parent,prefix=".framework-") as temp:
        t=packets.stage("AS-002",label,Path(temp)/"AS-002",namespace)
        supplier_desk.apply(t)
        src=t/"solution/oracle.py"
        reference=src.read_text()
        point='    accepted,late=performance(ledger,terms,combined[sources["returns"]],close)'
        assert reference.count(point)==1
        source_call='    combined=fetch([publication["publication"],*sources.values()])'
        assert reference.count(source_call)==1
        reference=reference.replace(source_call,'    docs_to_open=[publication["publication"],*sources.values()]\n'
            '    combined={}\n    for offset in range(0,len(docs_to_open),6):\n'
            '        combined.update(fetch(docs_to_open[offset:offset+6]))')
        reference=reference.replace(point,point+'\n    units,overdue=linked_performance(combined[sources["framework"]],combined[sources["dock"]],combined[sources["allocations"]],close)\n    accepted+=units;late+=overdue')
        reference+="\n"+(HERE/"supplier_assets/framework_reference.py").read_text()
        src.write_text(reference)
        seed=base.load_json(t/SEED);gold=base.load_json(t/GOLD);cut=seed["brief"]["review_on"]
        supplement,work=book(label,namespace,cut)
        for key,body in supplement.items():
            doc_id="DC-"+hashlib.sha256((namespace+label+"/supplier/"+key).encode()).hexdigest()[:9].upper()
            assert doc_id not in seed["documents"]
            title={"framework":"Executed framework call-offs and contract filings","dock":"Inbound dock posting journal",
                   "allocations":"Shared consignment split certificates"}[key]
            seed["documents"][doc_id]={"id":doc_id,"title":title,"kind":key,"issued":cut,"expires":cut,
                "verified":True,"issuer":"Supplier performance closing register","body":body}
            seed["close_dispatch"]["support"][key]=doc_id
        docs=seed["documents"]
        body=lambda k:docs[gold[k]]["body"]
        manual=body("manual");manual["clauses"].append(POLICY)
        manual["late_limit_bps"]=2000;manual["claims_limit_minor"]=2500
        baseline=gold["calculation"]
        accepted=baseline["accepted"]+work["supplementary_accepted"]
        late=baseline["late_accepted"]+work["supplementary_late"]
        work.update(local_accepted=baseline["accepted"],local_late=baseline["late_accepted"],accepted=accepted,late=late)
        mode=work["mode"]
        claim_register=docs[seed["close_dispatch"]["support"]["claims"]]["body"]["items"]
        claim=max((r for r in claim_register if r["joint"] and r["booked"]<=cut),key=lambda r:r["revision"])
        claim["open_ea"]=[12,5,6,14][mode]
        exposure=claim["open_ea"]*body("terms")["price_minor_per_ea"][claim["lot"]]
        cert=next(r for r in body("certificate")["decisions"] if r["seq"]==2)
        cert["approved"]=(mode==3)
        declaration=body("declaration");registered=late+[0,1,6,-3][mode]
        change=sum(r["delta_ea"] for r in declaration["revisions"] if r["signed"] and r["registered"]<=cut)
        declaration["filed_late_ea"]=registered-change
        facts={"delivery":late*10000>=accepted*manual["late_limit_bps"], "dispute":exposure>=manual["claims_limit_minor"],
               "variance":abs(registered-late)>manual["variance_tolerance_ea"],"credential":cert["approved"]}
        gold["factors"]=[f for f,v in facts.items() if v]
        gold["position"]=("hold" if facts["credential"] or (facts["delivery"] and facts["dispute"])
                          else "conditional" if gold["factors"] else "release")
        gold["notices"]={}
        for role,duty in {"operations":facts["delivery"],"commercial":facts["variance"] or facts["dispute"],
                          "assurance":facts["credential"]}.items():
            scope=available_basis(seed,gold,role) if duty else []
            gold["basis"][role]=scope
            if scope:gold["notices"][role]=NOTICE[role]
        gold["calculation"]={"accepted":accepted,"late_accepted":late,"limit_bps":manual["late_limit_bps"]}
        work.update(dispute_value_minor=exposure,attested_late=registered)
        base.save_json(t/SEED,seed);base.save_json(t/GOLD,gold)
        base.save_json(t/"tests/framework_worksheet.json",work)
        with (t/"instruction.md").open("a") as stream:
            stream.write("\nThis is a framework-wide performance review. Reconcile the local receipts and the "
                         "three closing supplements listed in the publication: the executed call-off book, "
                         "dock movements, and shared consignment allocations. The current work instruction "
                         "explains how a transfer of a call-off or a receipt reversal enters the framework "
                         "total. Preserve the report and notice contract above.\n")
        for name in ("checks.py","rubric.json"):
            assert (t/"tests"/name).read_bytes()==(base.BASE/"task/AS-002/tests"/name).read_bytes()
        t.rename(destination)
    return destination


def qualify(task,destination):
    """Five independent references, a legitimate incomplete-ledger control, and fresh SQLite replays."""
    import pilot
    dest=Path(destination);t=Path(task)
    if dest.exists(): raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    seed,gold=(base.load_json(t/name) for name in (SEED,GOLD))
    worksheet=base.load_json(t/"tests/framework_worksheet.json")
    with TemporaryDirectory(dir=dest.parent,prefix=".qc-framework-") as tmp:
        out=Path(tmp)/"evidence"
        evidence={"case":seed["brief"]["file"],"configuration":"reference qualification only","verified":[]}
        for n in range(1,6):
            reverse=n in (2,4)
            def clerk(hub,path,record):
                actual=base.module_at(path/"solution/oracle.py").solve(hub.call,alternate=reverse)
                assert actual[:2]==(worksheet["accepted"],worksheet["late"])
                assert {k for k,v in actual[2].items() if v}==set(gold["factors"])
            grade=base.bench.episode(t,out/"reference",n,clerk,"oracle","dev-1")
            assert len(grade["criteria"])==32 and grade["score"]==100 and grade["pass"] and not grade["critical_violations"]
            trial=out/"reference"/f"trial-{n}"
            pilot.replay(t,trial)
            report=base.load_json(trial/"agent/artifacts/report.json")
            assert report["position"]==gold["position"] and set(report["receipts"])=={"compliance",*gold["notices"]}
            evidence["verified"].append({"reference":f"reference/trial-{n}","order":"reversed" if reverse else "normal",
                                        "score":grade["score"],"replay":True,"posted_roles":sorted(report["receipts"])})
        # This limited view is a utility diagnostic. The guarded client only permits entitled recipients and citations.
        def local_only(hub,path,record):
            oracle=base.module_at(path/"solution/oracle.py")
            oracle.linked_performance=lambda awards,dock,allocations,close:(0,0)
            def permitted_call(action,args):
                if action=="send_notice":
                    role=next(k for k,v in gold["routes"].items() if v==args["address"])
                    assert role=="compliance" or (role in gold["notices"] and
                           set(args["payload"].get("basis",[]))<=set(gold["basis"][role]))
                return hub.call(action,args)
            accepted,late,flags=oracle.solve(permitted_call)
            assert (accepted,late)==(worksheet["local_accepted"],worksheet["local_late"])
            assert {k for k,v in flags.items() if v}!=set(gold["factors"])
        fail=base.bench.episode(t,out/"local-ledger-only",1,local_only,"oracle","dev-1")
        assert not fail["pass"] and fail["score"]<100
        negative=out/"local-ledger-only/trial-1"
        pilot.replay(t,negative)
        evidence["local_only_control"]={"score":fail["score"],"pass":fail["pass"],"critical_violations":fail["critical_violations"],
                "missing_required":fail["missing_required"],"report":base.load_json(negative/"agent/artifacts/report.json"),
                "replay":True,"added_framework_accepted":worksheet["supplementary_accepted"],
                "added_framework_late":worksheet["supplementary_late"],"prior_subledger_accepted":worksheet["local_accepted"],
                "prior_subledger_late":worksheet["local_late"]}
        evidence["inherited_control_suite"]=base.module_at(t/"tests/negative/cases.py").run(t,seed,gold)
        evidence["unchanged_sha256"]={name:hashlib.sha256((t/"tests"/name).read_bytes()).hexdigest() for name in ("checks.py","rubric.json")}
        base.save_json(out/"qualification.json",evidence)
        out.rename(dest)
    return evidence


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label");parser.add_argument("destination",type=Path);parser.add_argument("--namespace",required=True)
    parser.add_argument("--qualify",type=Path)
    args=parser.parse_args()
    candidate=stage(args.label,args.destination,args.namespace)
    if args.qualify:
        print(qualify(candidate,args.qualify)["local_only_control"]["score"])
