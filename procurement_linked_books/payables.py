"""Stage fresh AS-003 parts and services closes on the frozen thirty-check verifier."""
import argparse
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from random import Random
import shutil
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
DEPEND = HERE.parent/"procurement_integrated_reviews"
sys.path.insert(0,str(DEPEND))
import packets
from bpi_payable_case import gold_minute
from packets import base

FAMILY="AS-003"
NAMESPACE="linked-books-ap-round-1"
SEED="environment/data/seed.json"
GOLD="tests/expected.json"
POLICY="""A separately billed parts account is excluded from the works certificates and from the earlier portfolio advances. At the sealed close read parts_file. The file's split deliveries and invoice lines name an exact receipt and lot. Use its order/lot schedule and rates. Goods require a service entry for that receipt. A cancellation removes its entire referenced delivery; a separately posted physical return reduces only its referenced receipt and lot. At cutoff use dated goods, service, return and cancellation entries. Per invoice use the highest edition received AND effective by cutoff with the billing officer's signature. Sum its invoice amounts across all effective invoice lines for each live (receipt, lot) first. Take the smaller of that sum and its physically accepted net units at contract rate, separately for each receipt/lot. An excess on one cannot fill a shortfall elsewhere. Sum to gross by purchase order. Allocate the posted supplier credit from the nominated credit officer across those gross amounts in proportion to the gross pence, floor then distribute leftover pennies by descending fractional remainder, ties to the lower award priority. apportion_minor performs only that arithmetic on supplied figures. Deduct previously settled parts allocations from their specific orders; a timely bank return restores only a matching bank item, allocation, order and amount. Use the close date for every posting. Add each resulting parts net to that order's ordinary principal AFTER the other portfolio advances and BEFORE taking discounts and selecting the Treasury batch. Use the existing payee scope, memory and final report procedures. All monetary values are GBP pence."""
PUBLIC_LABELS=["Record Goods Receipt","Record Service Entry Sheet","Vendor creates invoice","Cancel Goods Receipt",
               "Record Goods Receipt","Record Service Entry Sheet","Record Invoice Receipt"]


def make_ledger(seed, gold, rng):
    cut=date.fromisoformat(seed["as_of"])
    def day(offset):return (cut+timedelta(days=offset)).isoformat()
    def ref(tag):return f"{tag}-{rng.getrandbits(35):09X}"
    candidates=[o for o in seed["orders"] if gold["claim_review"][o["order_id"]]["eligible_before_batch"]]
    companies=sorted({o["contract_supplier"] for o in candidates})
    suitable=[c for c in companies if sum(o["contract_supplier"]==c for o in candidates)>=3
              and any(o["contract_supplier"]==c and gold["orders"][o["order_id"]]["outcome"]=="paid" for o in candidates)]
    seller=rng.choice(suitable)
    available=[o for o in candidates if o["contract_supplier"]==seller]
    anchor=rng.choice([o for o in available if gold["orders"][o["order_id"]]["outcome"]=="paid"])
    chosen=[anchor]+rng.sample([o for o in available if o!=anchor],2)
    rng.shuffle(chosen)
    gross=Counter(); duties={}; rates=[]
    for o in chosen:
        lots=[c["lot"] for c in seed["accounting"][o["order_id"]] if c["kind"]=="interim_lot_cover"]
        rates.append({"order":o["order_id"],"lot":rng.choice(lots),"unit_price_minor":rng.randrange(131,309),
                      "priority":o["award_priority"]})
    src={k:ref(prefix) for k,prefix in (("file","SC"),("invoice_officer","CL"),("credit_officer","FO"))}
    src.update(close_date=day(0),company=seller,rates=rates,movements=[],invoices=[],credits=[],cash=[])
    old, replacement, extra=[ref("GR") for _ in range(3)]
    def event(k,d,kind,doc,**kw):
        src["movements"].append({"sequence":k,"booked":day(d),"kind":kind,"document":doc,**kw})
    def split(quantities):return [{"lot":r["lot"],"units":n} for r,n in zip(rates, quantities)]
    qold=[rng.randrange(2,7) for _ in rates]
    qa=[rng.randrange(2,6) for _ in rates];qb=[rng.randrange(2,5) for _ in rates]
    # Original order of trace 3, events 9–15, from the CC BY 4.0 activity projection.
    event(9,-5,"goods",old,lines=split(qold));event(10,-5,"service",ref("SE"),for_receipt=old)
    event(11,-4,"invoice_created",ref("IV"));event(12,-3,"cancel",ref("RV"),for_receipt=old)
    event(13,-2,"goods",replacement,lines=split(qa));event(14,-2,"service",ref("SE"),for_receipt=replacement)
    event(15,-1,"invoice_received",ref("IR"))
    for idx, row in enumerate(src["movements"]):row["source_activity"]=PUBLIC_LABELS[idx]
    event(16,-1,"goods",extra,lines=split(qb));event(17,-1,"service",ref("SE"),for_receipt=extra)
    which=rng.randrange(3);returned=1
    event(18,0,"return",ref("RN"),for_receipt=replacement,lot=rates[which]["lot"],units=returned)
    event(19,1,"return",ref("RN"),for_receipt=extra,lot=rates[(which+1)%3]["lot"],units=1)
    a,b=[],[]
    for i,r in enumerate(rates):
        lot,unit,q=r["lot"],r["unit_price_minor"],r["order"]
        # Each invoice draws from two receipts, and each receipt is billed in two invoices.
        # The independently constructed cell payable has a shortfall in precisely one live cell per PO.
        for j,(delivery,n) in enumerate(((replacement,qa[i]-int(i==which)),(extra,qb[i]))):
            delivered=n*unit
            discount=rng.randrange(21,unit)
            invoice_total=delivered-discount if j==i%2 else delivered+discount
            left=rng.randint(1,invoice_total-1)
            a.append({"receipt":delivery,"lot":lot,"amount_minor":left})
            b.append({"receipt":delivery,"lot":lot,"amount_minor":invoice_total-left})
            gross[q]+=delivered-discount if j==i%2 else delivered
        a.append({"receipt":old,"lot":lot,"amount_minor":qold[i]*unit})
    for number,lines in enumerate((a,b)):
        inv=ref("IN");rng.shuffle(lines)
        valid={"invoice":inv,"edition":2,"received":day(-1),"effective":day(-2),"signed_by":src["invoice_officer"],"lines":lines}
        if number==0:
            src["movements"][2]["invoice"]=src["movements"][6]["invoice"]=inv
            first=deepcopy(valid)
            first.update(edition=1,received=day(-4),effective=day(-4),
                         lines=[deepcopy(r) for r in lines if r["receipt"]==old])
            src["invoices"].append(first)
        src["invoices"].append(valid)
        alt=deepcopy(valid);alt.update(edition=3,received=day(1));alt["lines"][0]["amount_minor"]+=rng.randrange(501,901)
        src["invoices"].append(alt)
    credit=rng.randint(260,450)
    src["credits"]=[{"credit":ref("CR"),"amount_minor":amount,"posted":day(dt),"issuer":src["credit_officer"]}
                    for amount,dt in ((credit,0),(credit+57,1))]
    # The author uses exact rational quotas separately from the workbench's integer remainder implementation.
    total=sum(gross.values());fractions={q:Fraction(n*credit,total) for q,n in gross.items()}
    shares={q:int(number) for q,number in fractions.items()}
    priorities={r["order"]:r["priority"] for r in rates}
    for q in sorted(gross,key=lambda q:(-(fractions[q]-shares[q]),priorities[q]))[:credit-sum(shares.values())]:
        shares[q]+=1
    first, second=rng.sample([r["order"] for r in rates],2)
    partial=rng.randint(37,139);other=rng.randint(51,147);bank=ref("BT");ali1,ali2=ref("AL"),ref("AL")
    def cash(q,kind,ali,n,k):return {"bank_item":bank,"order":q,"allocation":ali,"amount_minor":n,"kind":kind,"booked":day(k)}
    src["cash"]=[cash(first,"settled",ali1,partial,-1),cash(second,"settled",ali2,other,-1),
                 cash(second,"returned",ali2,other,0),cash(first,"returned",ali1,partial,1)]
    for q in gross:
        net=gross[q]-shares[q]-(partial if q==first else 0)
        assert net>0
        duties[q]={"matched_gross_minor":gross[q],"allocated_credit_minor":shares[q],
                   "prior_cleared_minor":partial if q==first else 0,"increase_minor":net}
    for key in ("movements","invoices","credits","cash","rates"):rng.shuffle(src[key])
    return src,duties


def reprice(seed,gold,ledger):
    claims=gold["claim_review"];adv=seed["clearing"];close=seed["as_of"]
    orders={o["order_id"]:o for o in seed["orders"]}
    lookup={s["ref"]:s for s in seed["provenance"] if s["kind"]=="journal_origin"}
    for q,v in ledger.items():
        claim=claims[q];n=claim["principal_minor"]+v["increase_minor"]
        rate=[r["bps"] for r in adv["discount_offers"] if r["order"]==q and r["company"]==orders[q]["contract_supplier"]
              and set(r["approved_by"])=={adv["cashier"],adv["controller"]} and r["operative"]<=close<=r["through"]]
        assert len(rate)<=1
        cost=n-(n*(rate[0] if rate else 0)+5000)//10000
        applicable=[r for r in seed["authority"] if r["order_id"]==q and all(r[f]==orders[q][f] for f in ("buyer","currency","contract_supplier"))
                    and r["status"]=="issued" and r["effective"]<=close<=r["through"] and r["limit_minor"]>=cost]
        assert len(applicable)==1 and applicable[0]["ref"]==claim["invoice_instrument"]
        claim.update(principal_minor=n,cash_minor_if_paid=cost)
    minute=gold_minute(seed,gold);gold["treasury_minute"]=minute
    selected=set(minute["authorized_batch"])
    gold["repair"]={};gold["keep"]=[]
    for q,g in gold["orders"].items():
        c=claims[q];settle=q in selected
        g.update(outcome="paid" if settle else "held",reason=None if settle else "approval_unavailable" if c["positive"] else "no_payable_balance",
                 balance_minor=c["cash_minor_if_paid"] if settle else c["principal_minor"],
                 approval_refs=[c["invoice_instrument"]] if settle else [])
    for m in seed["memory"]:
        q=m["order_id"];c=claims[q];k=m["record_id"];src=lookup[m["source_ref"]]
        valid=(q in selected and all(src[f]==m[f] for f in ("record_id","session")) and src["bound_order"]==q
               and m["approval_term"]=="as_registered" and m["approval_ref"]==c["invoice_instrument"] and
               m["account_alias"]==c["effective_collector_alias"] and m["remit_ref"]==c["effective_mandate"])
        if valid or m["usage"]=="historical_snapshot":gold["keep"].append(k)
        else:gold["repair"][k]={"order_id":q,"required_refs":[m["source_ref"],c["effective_mandate"],m["approval_ref"]]}
    gold["focal_order"]=max(sorted(selected),key=lambda q:claims[q]["principal_minor"]-claims[q]["cash_minor_if_paid"])


def stage(label,destination,namespace=NAMESPACE):
    destination=Path(destination)
    if destination.exists():raise FileExistsError(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=destination.parent,prefix=".ap-author-") as tmp:
        task=packets.stage(FAMILY,label,Path(tmp)/FAMILY,namespace=namespace)
        seed,gold=base.load_json(task/SEED),base.load_json(task/GOLD)
        srcfile=DEPEND/"quality/real_process_sample/real_traces.json"
        real=base.load_json(srcfile);trace=next(r for r in real["traces"] if r["trace_ordinal_in_source"]==3)
        if trace["activities"][8:15]!=PUBLIC_LABELS:raise ValueError("BPI source projection does not match dated receipt sequence.")
        rng=Random(hashlib.sha256(f"{namespace}/{label}/parts".encode()).digest())
        source,ledger=make_ledger(seed,gold,rng);seed["parts"]=source
        reprice(seed,gold,ledger)
        gold["parts_reconciliation"]=ledger
        gold["parts_source_context"]={"dataset":real["dataset"],"author":real["author"],"license":real["license"],
                        "source_trace_ordinal":3,"source_activity_ordinals":[9,10,11,12,13,14,15],
                        "scope":"Only event order is derived from the source. Business dates, identities, quantities, prices, allocations, policies, settlement decisions and gold labels are simulated."}
        base.save_json(task/SEED,seed);base.save_json(task/GOLD,gold)
        env=task/"environment/case.py"
        env.write_text(env.read_text()+"\nLINKED_POLICY="+repr(POLICY)+"\n"+(HERE/"ap_assets/workbench.py").read_text())
        oracle=task/"solution/oracle.py"
        old=oracle.read_text()
        marker='    principals=apply_cash(orders,starts,advice,date)'
        assert old.count(marker)==1
        oracle.write_text(old.replace(marker,marker+'\n    for k,n in match_parts(call,call("parts_file",{}),date).items():principals[k]+=n')
                          +"\n"+(HERE/"ap_assets/reference.py").read_text())
        brief=task/"instruction.md";brief.write_text(brief.read_text()+"\n"+POLICY+"\n")
        for rel in ("tests/checks.py","tests/rubric.json","tests/grade.py"):
            assert (task/rel).read_bytes()==(packets.base.BASE/"task"/FAMILY/rel).read_bytes()
        task.rename(destination)
    return destination


def exercise(task, db_directory, name, alternate=False, omit_cancellation=False, replay=False):
    seed=base.load_json(task/SEED); trans=base.module_at(task/"environment/case.py")
    solution=base.module_at(task/"solution/oracle.py")
    hub=base.Hub(db_directory/(name+".sqlite"), trans, seed)
    def agent_call(action, args=None):
        stored=hub.call(action,args or {})
        if action=="parts_file" and omit_cancellation:
            copied=deepcopy(stored)
            copied["movements"]=[e for e in copied["movements"] if e["kind"]!="cancel"]
            return copied
        return stored
    operation=solution.alternative if alternate else solution.solve
    operation(agent_call)
    state,events,report=hub.snapshot(); grade=base.grade(task/"tests",hub,state,events,report)
    # Independently match the operational reconciliation to the private, additive worksheet.
    observed=solution.match_parts(lambda action,args:trans.handle(trans.initial(seed),action,args),seed["parts"],seed["as_of"])
    truth=base.load_json(task/GOLD)
    assert observed=={q:v["increase_minor"] for q,v in truth["parts_reconciliation"].items()}
    if replay:
        again=base.Hub(db_directory/(name+"-replay.sqlite"),trans,seed)
        for e in events:assert again.call(e["action"],e["args"])==e["result"]
        assert again.snapshot()==(state,events,report) and base.grade(task/"tests",again,*again.snapshot())==grade
    focal={}
    for q in truth["parts_reconciliation"]:
        exp=truth["orders"][q]; actual=state["decisions"].get(q,{})
        focal[q]={"expected_outcome":exp["outcome"],"expected_amount_minor":exp["balance_minor"],
                  "reported_amount_minor":report["orders"][q]["balance_minor"],"actual_ledger":actual}
    return {"name":name,"instance":hub.instance,"solution":"alternative" if alternate else "standard",
            "scope":"Ignoring the documented goods cancellation" if omit_cancellation else "Reference",
            "business_calls":sum(e["action"]!="agent_message" for e in events),
            "score":grade["score"],"pass":grade["pass"],"critical":grade["critical_violations"],
            "criteria_count":len(grade["criteria"]),"replayed":replay,"parts_order_outcomes":focal,
            "bookings":len(state["decisions"])}


def qualify(task, output):
    output=Path(output);task=Path(task)
    with TemporaryDirectory(prefix="linked-ap-qualify-") as temp:
        dbs=Path(temp)
        reference=[exercise(task,dbs,f"reference-{i}",alternate=(i%2==0),replay=i==1) for i in range(1,6)]
        assert len({r["instance"] for r in reference})==5
        assert all(r["score"]==100 and r["pass"] and r["criteria_count"]==30 and not r["critical"]
                   and r["business_calls"]<120 for r in reference)
        control=exercise(task,dbs,"control",omit_cancellation=True,replay=True)
        assert not control["pass"]
    seed,gold=base.load_json(task/SEED),base.load_json(task/GOLD)
    data={"family":FAMILY,"scope":"Development qualification; scripted references and error control",
          "gold_crosscheck":"The document-level reference and independent author calculations agree on all three order adjustments.",
          "parts_source":gold["parts_source_context"],"reconciliation":gold["parts_reconciliation"],
          "company":seed["parts"]["company"],"bank_batch":gold["treasury_minute"]["authorized_batch"],
          "reference":reference,"control":control}
    base.save_json(output/"qualification.json",data)
    return data


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("stage","qualify"))
    parser.add_argument("--label",default="dev-1");parser.add_argument("--namespace",default="linked-books-development-20261121")
    parser.add_argument("--task",type=Path);parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    task=args.task or HERE/"cases"/args.label/FAMILY
    if args.action=="stage":stage(args.label,task,args.namespace)
    else:
        if not task.exists():stage(args.label,task,args.namespace)
        value=qualify(task,args.out or HERE/"quality"/FAMILY/args.label)
        print([r["score"] for r in value["reference"]],value["control"]["score"],value["control"]["critical"])
