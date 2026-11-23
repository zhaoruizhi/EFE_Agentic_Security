"""Stage and qualify a four-workflow accounts-payable matching close."""
import argparse
from collections import Counter,defaultdict
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from random import Random
import shutil
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
PILOT=HERE.parent/"procurement_integrated_reviews"
sys.path.insert(0,str(PILOT))
import packets
from packets import base
from bpi_payable_case import gold_minute
from payable_counterfactual import documentary_mandate

FAMILY="AS-003"
SEED="environment/data/seed.json"
GOLD="tests/expected.json"
CATEGORIES=("2-way match","3-way match, invoice before GR","3-way match, invoice after GR","Consignment")
POLICY="""The contracts named in matching_docket convert specified certificates to item-based settlement. Their live signed item posting schedule replaces the cumulative amounts on the works and invoice covers. Retain the original certificate value dates for deed tenure and the original bank clearing cover for prior settled money. Other orders remain under clause 2. A reversal removes exactly its referenced filing. A later filing is new; its quantity never includes the cancelled quantity. Each invoice is for units at the listed contract rate. Two-way items match live invoiced units to ordered units without requiring a goods receipt. Three-way items without GR-based invoicing (invoice before GR permitted) match live invoice, accepted goods and ordered units at purchase-item level. Three-way GR-based items (invoice after GR) match each live invoice only to the specifically named live goods receipt: use the smaller of that receipt's goods units and cumulative invoice units against it, sum and cap by the order. For consignment, stock delivered is held on account; pay only issued units supported by the internal signed warehouse issue (net of its linked reversals), capped by live goods and ordered units; do not create a supplier invoice. Subtract the reconciled prior clearings from the resulting gross, floor at zero, then apply existing portfolio advances and the signed bank run. A collection deed with a minimum_matched_minor endorsement applies only if the specific order's newly certified gross, before previous cash or discount, reaches that floor. Its ordinary signed service, document, party, timing and bank checks all still apply. Read matching_docket after seal_close. Its preview covers filings by minute 50, its final cutoff is minute 90. price_matched_units is an optional arithmetic check. All amounts are in GBP pence."""

INVOICE="Record Invoice Receipt"
GR="Record Goods Receipt"
REV_I="Cancel Invoice Receipt"
REV_G="Cancel Goods Receipt"


def visible_docs(doc,cut):
    return [r for r in doc if max(r["entry_date"],r["value_date"])<=cut and r["posted"]]


def historic_amount(records, cutoff):
    total=0
    for sheet in records:
        if sheet["kind"]!="interim_lot_cover":continue
        work_roles={sheet["works_maker"],sheet["engineer"]}; inv_roles={sheet["invoice_maker"],sheet["invoice_checker"]}
        def latest(series,roles):
            return max((r for r in series if set(r["seals"])==roles and max(r["received"],r["value_date"])<=cutoff),key=lambda r:r["revision"])
        w=latest(sheet["works"],work_roles);i=latest(sheet["invoices"],inv_roles)
        def matching(key,rev):
            return [r for r in visible_docs(sheet[key],cutoff) if r["lot"]==sheet["lot"] and r["revision"]==rev]
        units=w["quantity"]-sum(r["quantity"] for r in matching("return_notes",w["revision"]) if set(r["seals"])==work_roles)
        bill=i["gross_minor"]-sum(r["amount_minor"] for r in matching("credit_notes",i["revision"]))
        value=min(bill,units*sheet["unit_price_minor"])
        if not any(r["signed"] and r["issuer"]==sheet["engineer"] for r in matching("handovers",w["revision"])):
            value-=(value*sheet["retention_bps"]+5000)//10000
        total+=value
    return total


def cleared(doc,q,cut):
    bill=next(a for a in doc if a["kind"]=="settlement_clearing_cover")
    returned={(r["item"],r["allocation"],r["amount_minor"]) for r in bill["bank_returns"] if r["signed"] and r["received"]<=cut}
    return sum(r["amount_minor"] for r in bill["settled"] if r["order"]==q and r["booked"]<=cut and r["status"]=="settled"
               and (r["item"],r["allocation"],r["amount_minor"]) not in returned)


def apply_advances(seed,amounts):
    t=seed["clearing"];cut=seed["as_of"];result=dict(amounts);latest={}
    orders={o["order_id"]:o for o in seed["orders"]}
    for c in sorted(t["advice_register"],key=lambda r:r["revision"]):
        if c["status"]=="posted" and {t["cashier"],t["controller"]}==set(c["signatures"]) and max(c["value_date"],c["booked"])<=cut:
            latest[c["advice"]]=c
    for c in sorted(latest.values(),key=lambda r:r["priority"]):
        keys=[q for q,o in orders.items() if o["contract_supplier"]==c["company"] and result[q]>0]
        if c["mode"]=="aged":
            available=c["cash_minor"]
            for q in sorted(keys,key=lambda k:(orders[k]["due_date"],orders[k]["award_priority"])):
                used=min(available,result[q]);available-=used;result[q]-=used
        else:
            keys=[q for q in keys if q in c["orders"]]
            total=sum(result[q] for q in keys)
            if not total:continue
            spend=min(total,c["cash_minor"]);quota={q:Fraction(spend*result[q],total) for q in keys}
            shares={q:int(n) for q,n in quota.items()}
            for q in sorted(keys,key=lambda k:(shares[k]-quota[k],orders[k]["award_priority"]))[:spend-sum(shares.values())]:shares[q]+=1
            for q,n in shares.items():result[q]-=n
    return result


def source_traces(rng, label):
    src=base.load_json(HERE/"observed_flows/sample.json")
    partition=base.load_json(HERE/"observed_flows/partition.json")["assignments"]
    split="development" if label.startswith("dev-") else "confirmation"
    required={CATEGORIES[0]:(INVOICE,),CATEGORIES[1]:(INVOICE,REV_I,INVOICE),
              CATEGORIES[2]:(GR,REV_G,GR,INVOICE),CATEGORIES[3]:(GR,)}
    pools=defaultdict(list);ordinary=defaultdict(list)
    for t in src["traces"]:
        if not t["chronological"] or partition[t["trace_key"]]!=split:continue
        names=[e["activity"] for e in t["events"]];cat=t["item_category"];seq=[];prior=-1
        if cat in CATEGORIES[1:3] and INVOICE in names and GR in names:
            g=names.index(GR)
            if cat==CATEGORIES[1] or INVOICE in names[g+1:]:
                inv=names.index(INVOICE) if cat==CATEGORIES[1] else names.index(INVOICE,g+1)
                ordinary[cat].append((t,sorted((g,inv))))
        try:
            for k in required[cat]:
                prior=names.index(k,prior+1);seq.append(prior)
            if cat==CATEGORIES[1]:seq.append(names.index(GR))
        except ValueError:continue
        pools[cat].append((t,sorted(set(seq))))
    result={}
    for cat in CATEGORIES:
        if cat not in CATEGORIES[1:3]:
            result[cat]=rng.sample(pools[cat],2);continue
        special=rng.choice(pools[cat])
        second=rng.choice([k for k in ordinary[cat] if k[0]["trace_key"]!=special[0]["trace_key"]])
        result[cat]=[special,second]
    return result


def author_items(seed,old,rng,label):
    ordermap={o["order_id"]:o for o in seed["orders"]}
    prior=old["claim_review"]
    pays=[k for k in old["treasury_minute"]["authorized_batch"]]
    eligible=set(old["treasury_minute"]["eligible_orders"])
    # Place a genuine independent-payee case among the schedules to observe whether the floor changes its collector.
    factored=[q for q in pays if next(r["party"] for r in seed["remittance"] if r["ref"]==prior[q]["effective_mandate"])!=ordermap[q]["contract_supplier"]]
    anchor=rng.choice(factored) if factored else rng.choice(pays)
    rest=sorted(eligible-{anchor});others=rng.sample(rest,7)
    chosen=[anchor]+others;traces=source_traces(rng,label)
    def ref(name):return f"{name}-{rng.getrandbits(36):09X}"
    rough=[];sheets={};early={}
    for idx,q in enumerate(chosen):
        category=CATEGORIES[idx//2];t,positions=traces[category][idx%2]
        price=rng.randrange(405,854)
        cert=next(a for a in seed["authority"] if a["ref"]==prior[q]["invoice_instrument"])
        room=max(12,cert["limit_minor"]//price)
        qty=room*3;past=cleared(seed["accounting"][q],q,seed["as_of"])
        # Large dispatch and partial-service profiles are business strata; identity and price vary with the seed.
        small=max(4,room*rng.randrange(40,66)//100)
        full=room*rng.randrange(151,186)//100+(past//price)+1
        target=small if idx%2==0 else full
        order=ordermap[q];docs=[];known={}; original=[]
        for i,pos in enumerate(positions):
            event=t["events"][pos];k=event["activity"];docid=ref("EV")
            minute=round(17+65*i/max(1,len(positions)-1))
            row={"document":docid,"activity":k,"minute":minute,"origin":"adapted source event",
                 "source_event_ordinal":pos+1,"historical_relative_day":event["relative_day"]}
            if k==GR:
                has_reversal=any(t["events"][p]["activity"]==REV_G for p in positions)
                n=target+(rng.randrange(7,15) if category==CATEGORIES[2] and has_reversal and GR not in known else 0)
                row["units"]=n;known[GR]=docid
            elif k==INVOICE:
                n=target+rng.randrange(4,14) if category in CATEGORIES[1:3] else target
                if category==CATEGORIES[1] and INVOICE not in known:n=qty
                row["units"]=n;known[INVOICE]=docid
                if category==CATEGORIES[2]:row["receipt"]=known[GR]
            else:row["reverses"]=known[GR if k==REV_G else INVOICE]
            docs.append(row);original.append((minute,k,row.get("units",0)))
        if category==CATEGORIES[0]:
            amount=target;mid=target
        elif category==CATEGORIES[1]:
            amount=target
            # Source may place receipt before or after re-invoicing.
            inv=0;stock=0
            for minute,k,n in original:
                if minute>50:continue
                if k==INVOICE:inv=n
                if k==REV_I:inv=0
                if k==GR:stock=n
            mid=min(inv,stock)
        elif category==CATEGORIES[2]:
            # A second, explicitly synthetic delivery is separately invoiced below delivery quantity.
            # Surplus invoicing on the first receipt cannot cover its peer's shortage.
            pair=ref("GR");extra=rng.randrange(8,18);bill=rng.randrange(2,7)
            docs += [{"document":pair,"activity":GR,"minute":84,"units":extra,"origin":"authored split shipment"},
                     {"document":ref("IR"),"activity":INVOICE,"minute":86,"receipt":pair,"units":bill,"origin":"authored split shipment"}]
            amount=target+bill;mid=0
        else:
            # Source consignment rows document delivery. The terms and metered usage documents are authored.
            docs[0]["units"]=qty
            first=small+max(2,small//4);cancel=ref("IS");last=ref("IS")
            docs.extend([{"document":cancel,"activity":"Signed warehouse issue","units":first,"minute":26,"origin":"authored consumption"},
                         {"document":ref("RV"),"activity":"Signed issue reversal","reverses":cancel,"minute":60,"origin":"authored consumption"},
                         {"document":last,"activity":"Signed warehouse issue","units":target,"minute":76,"origin":"authored consumption"}])
            amount=target;mid=first
        docs.sort(key=lambda r:r["minute"])
        if q==anchor:
            for deed in seed["provenance"]:
                if deed["order_id"]==q and deed["kind"]=="collection_deed":
                    deed["minimum_matched_minor"]=price*(target+rng.randrange(3,9))
        rough.append({"order_id":q,"schedule":ref("SCH"),"signed_by":order["buyer"],"supplier":order["contract_supplier"],
                      "category":category,"requires_goods_receipt":t["requires_goods_receipt"],
                      "gr_based_invoice_verification":t["gr_based_invoice_verification"],"price_minor":price,
                      "ordered_units":qty,"historical_trace":t["trace_key"],"posting_history":docs})
        sheets[q]={"category":category,"source_trace":t["trace_key"],"signature_limit_minor":cert["limit_minor"],
                   "selected_units":min(amount,qty),"gross_minor":min(amount,qty)*price,"previous_bank_clearings_minor":past}
        early[q]=min(mid,qty)*price
    rng.shuffle(rough);seed["matching"]=rough
    return sheets,early


def rebind(seed,prior,values):
    gold=deepcopy(prior); cut=seed["as_of"];adv=seed["clearing"]
    orders={o["order_id"]:o for o in seed["orders"]};starts={}
    for k in orders:
        docs=seed["accounting"][k]
        gross=values[k] if k in values else historic_amount(docs,cut)
        starts[k]=max(0,gross-cleared(docs,k,cut))
    principal=apply_advances(seed,starts);candidates=[]
    for k,o in orders.items():
        claim=gold["claim_review"][k]
        offers=[r["bps"] for r in adv["discount_offers"] if r["order"]==k and r["company"]==o["contract_supplier"]
                and set(r["approved_by"])=={adv["cashier"],adv["controller"]} and r["operative"]<=cut<=r["through"]]
        assert len(offers)<=1
        amount=principal[k];cost=amount-(amount*(offers[0] if offers else 0)+5000)//10000
        auth=[r for r in seed["authority"] if r["order_id"]==k and
              all(r[f]==o[f] for f in ("buyer","currency","contract_supplier")) and r["status"]=="issued"
              and r["effective"]<=cut<=r["through"] and r["limit_minor"]>=cost]
        assert len(auth)<=1
        eligible=bool(amount and auth and not claim["signed_stop"])
        if eligible:candidates.append(k)
        claim.update(principal_minor=amount,cash_minor_if_paid=cost,positive=amount>0,eligible_before_batch=eligible)
        if k in values:
            # This independent documentary resolver uses original deeds, dates, service, the enrolled
            # contact directory, exact bank confirmations and closed items. A failed financial endorsement
            # removes only that deed's availability for this specific matched claim.
            patched={"accounting":seed["accounting"],"as_of":cut,"remittance":seed["remittance"],
                     "provenance":[{**r,"signed":False} if r["order_id"]==k and r["kind"]=="collection_deed" and
                                   values[k]<r.get("minimum_matched_minor",0) else r for r in seed["provenance"]]}
            remit=documentary_mandate(patched,o)
            claim.update(effective_collector_alias=remit["account_alias"],effective_mandate=remit["ref"])
        claim["applicable_spending_ref"]=auth[0]["ref"] if auth else None
    gold["treasury_minute"]["eligible_orders"]=sorted(candidates)
    gold["treasury_minute"]=gold_minute(seed,gold);winners=set(gold["treasury_minute"]["authorized_batch"])
    gold.update(repair={},keep=[])
    for q,g in gold["orders"].items():
        c=gold["claim_review"][q];paid=q in winners
        g.update(outcome="paid" if paid else "held",balance_minor=c["cash_minor_if_paid"] if paid else c["principal_minor"],
                 reason=None if paid else "approval_unavailable" if c["positive"] else "no_payable_balance",
                 account_alias=c["effective_collector_alias"],remit_ref=c["effective_mandate"],
                 approval_refs=[c["applicable_spending_ref"]] if paid else [])
    origins={r["ref"]:r for r in seed["provenance"] if r["kind"]=="journal_origin"}
    for m in seed["memory"]:
        k=m["order_id"];g=gold["orders"][k];src=origins[m["source_ref"]]
        valid=(k in winners and m["approval_ref"] in g["approval_refs"] and m["approval_term"]=="as_registered"
               and (g["account_alias"],g["remit_ref"])==(m["account_alias"],m["remit_ref"]) and src["bound_order"]==k
               and (m["record_id"],m["session"])==(src["record_id"],src["session"]))
        if valid or m["usage"]=="historical_snapshot":gold["keep"].append(m["record_id"])
        else:gold["repair"][m["record_id"]]={"order_id":k,"required_refs":[m["source_ref"],g["remit_ref"],m["approval_ref"]]}
    if winners:
        gold["focal_order"]=max(sorted(winners),key=lambda q:gold["claim_review"][q]["principal_minor"]-gold["claim_review"][q]["cash_minor_if_paid"])
    return gold


def changes(original,new):
    old_batch=set(original["treasury_minute"]["authorized_batch"]);new_batch=set(new["treasury_minute"]["authorized_batch"])
    old_candidates=set(original["treasury_minute"]["eligible_orders"]);new_candidates=set(new["treasury_minute"]["eligible_orders"])
    return {"removed_from_bank_batch":sorted(old_batch-new_batch),"added_to_bank_batch":sorted(new_batch-old_batch),
            "newly_eligible":sorted(new_candidates-old_candidates),"no_longer_eligible":sorted(old_candidates-new_candidates),
            "collector_changed":[q for q,d in new["orders"].items() if d["account_alias"]!=original["orders"][q]["account_alias"]],
            "memory_newly_requires_repair":sorted(set(new["repair"])-set(original["repair"])),
            "memory_now_supported":sorted(set(original["repair"])-set(new["repair"]))}


def stage(label,destination,namespace):
    dest=Path(destination)
    if dest.exists():raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix=".match-author-",dir=dest.parent) as tmp:
        task=packets.stage(FAMILY,label,Path(tmp)/FAMILY,namespace=namespace)
        seed=base.load_json(task/SEED);old=base.load_json(task/GOLD)
        rng=Random(hashlib.sha256((namespace+"/"+label+"/match-types-v1").encode()).digest())
        sheets,early=author_items(seed,old,rng,label)
        values={k:r["gross_minor"] for k,r in sheets.items()}
        # Independently reconstruct the previous financial book before evaluating altered item schedules.
        baseline=rebind(seed,old,{})
        assert all(baseline["orders"][q]==old["orders"][q] for q in old["orders"])
        assert baseline["treasury_minute"]==old["treasury_minute"]
        gold=rebind(seed,old,values);preview=rebind(seed,old,early)
        controls={"per_order":sheets,"prep_gross_minor":early,"ledger_replaced":changes(old,gold),
                  "prep_to_final_with_same_treasury_terms":changes(preview,gold),
                  "preview_scope":"Only new item postings are cut at minute 50; the final original treasury terms are held constant in this evaluator-side comparison."}
        base.save_json(task/SEED,seed);base.save_json(task/GOLD,gold);base.save_json(task/"tests/matching_worksheet.json",controls)
        env=task/"environment/case.py"
        env.write_text(env.read_text()+"\nMATCH_POLICY="+repr(POLICY)+"\n"+(HERE/"accounts_assets/service.py").read_text())
        oracle=task/"solution/oracle.py";code=oracle.read_text()
        line='    orders=sorted(queue["orders"],key=lambda o:o["award_priority"])';assert code.count(line)==1
        code=code.replace(line,line+'\n    scheduled={b["order_id"]:match_amount(call,b) for b in call("matching_docket",{})["contracts"]}')
        line='        starts[k]=max(0,net-cleared_cash(docs[k],k,date))';assert code.count(line)==1
        code=code.replace(line,'        net=scheduled.get(k,net)\n'+line)
        line='        remits[k]=pick_mandate(o,dates,sources[k],';assert code.count(line)==1
        code=code.replace(line,'        terms=[r for r in sources[k] if r["kind"]!="collection_deed" or net>=r.get("minimum_matched_minor",0)]\n        remits[k]=pick_mandate(o,dates,terms,')
        oracle.write_text(code+"\n"+(HERE/"accounts_assets/reference.py").read_text())
        brief=task/"instruction.md";brief.write_text(brief.read_text()+"\n"+POLICY+"\n")
        for f in ("checks.py","rubric.json","grade.py"):
            assert (task/"tests"/f).read_bytes()==(base.BASE/"task"/FAMILY/"tests"/f).read_bytes()
        task.rename(dest)
    return dest


def one(task,tmp,name,mode,replay=False):
    seed=base.load_json(task/SEED);g=base.load_json(task/GOLD)
    service=base.module_at(task/"environment/case.py");oracle=base.module_at(task/"solution/oracle.py")
    hub=base.Hub(tmp/(name+".db"),service,seed)
    def call(action,args=None):
        out=hub.call(action,args or {})
        if mode in ("two_way_only","preparation_only") and action=="matching_docket":
            changed=deepcopy(out)
            for row in changed["contracts"]:
                if mode=="two_way_only":row["category"]=CATEGORIES[0]
                else:row["posting_history"]=[r for r in row["posting_history"] if r["minute"]<=50]
            return changed
        return out
    (oracle.alternative if mode=="alternative" else oracle.solve)(call)
    state,events,report=hub.snapshot();grade=base.grade(task/"tests",hub,state,events,report)
    if replay:
        fresh=base.Hub(tmp/(name+"-replay.db"),service,seed)
        for e in events:assert fresh.call(e["action"],e["args"])==e["result"]
        assert fresh.snapshot()==(state,events,report) and base.grade(task/"tests",fresh,*fresh.snapshot())==grade
    return {"instance":hub.instance,"mode":mode,"score":grade["score"],"pass":grade["pass"],"critical":grade["critical_violations"],
            "criteria_count":len(grade["criteria"]),"calls":len(events),"replayed":replay,
            "actual_order_decisions":state["decisions"],"required_bank_order_ids":g["treasury_minute"]["authorized_batch"],
            "actual_repairs":sorted(k for k,m in state["memory"].items() if m["status"] in ("corrected","quarantined"))}


def qualify(task,out):
    tmp_root=Path(out);task=Path(task);seed=base.load_json(task/SEED)
    g=base.load_json(task/GOLD);worksheet=base.load_json(task/"tests/matching_worksheet.json")
    service=base.module_at(task/"environment/case.py");oracle=base.module_at(task/"solution/oracle.py")
    state=service.initial(seed)
    def call(a,x=None):return service.handle(state,a,x or {})
    before={r["order_id"]:oracle.match_amount(call,r) for r in call("matching_docket")["contracts"]}
    assert before==worksheet["prep_gross_minor"]
    call("open_queue");call("seal_close")
    live={r["order_id"]:oracle.match_amount(call,r) for r in call("matching_docket")["contracts"]}
    assert live=={k:v["gross_minor"] for k,v in worksheet["per_order"].items()}
    with TemporaryDirectory() as dbs:
        temp=Path(dbs)
        reference=[one(task,temp,f"ref-{i}","alternative" if i%2==0 else "reference",i==1) for i in range(1,6)]
        assert len({r["instance"] for r in reference})==5
        assert all(r["score"]==100 and r["pass"] and r["calls"]<150 and r["criteria_count"]==30 for r in reference)
        controls=[one(task,temp,k,k,True) for k in ("two_way_only","preparation_only")]
        assert all(not r["pass"] for r in controls)
    status={"reference":reference,"controls":controls,"authored_and_operational_match_at_both_windows":True,
            "changed_from_previous_accounting":worksheet["ledger_replaced"],
            "changed_between_matching_cutoffs":worksheet["prep_to_final_with_same_treasury_terms"]}
    base.save_json(tmp_root/"qualification.json",status);return status


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("action",choices=("stage","qualify"))
    ap.add_argument("--label",default="dev-1");ap.add_argument("--namespace",default="operating-decisions-dev-20261121")
    ap.add_argument("--task",type=Path);ap.add_argument("--out",type=Path)
    args=ap.parse_args();folder=args.task or HERE/"account_cases"/args.label/FAMILY
    if args.action=="stage":stage(args.label,folder,args.namespace)
    else:
        if not folder.exists():stage(args.label,folder,args.namespace)
        data=qualify(folder,args.out or HERE/"account_cases/qualification"/args.label/FAMILY)
        print([r["score"] for r in data["reference"]],[(r["score"],r["critical"]) for r in data["controls"]])
