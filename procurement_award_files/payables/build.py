"""Stage a certified AP open-item close and independently prove its order residuals."""
import argparse
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from random import Random
from shutil import copytree
import sys

HERE=Path(__file__).resolve().parent
TOP=HERE.parent.parent
sys.path.insert(0,str(TOP/"procurement_contingent_planning"))
from assess import base, hashed, inventory, pilot, read, save


TEMPLATE=base.BASE/"task/AS-003"
LABELS=("dev-1","blind-1","blind-2","blind-3")
LOT_NAMES=["projects","extensions","support"]
CYCLES=["monthly","milestone","callout"]


def sign_money(value):
    return int(Decimal(value)*100)


def graph_proof(legs,payments,apply_cycle=True):
    """Independent author proof enumerates invoice masks and backtracks with disjointness."""
    options=[]
    for row in payments:
        admissible=[]
        for used in range(1,1<<len(legs)):
            if bin(used).count("1")!=row["count"]:continue
            lot=[r for i,r in enumerate(legs) if used & (1<<i)]
            if sum(r["amount"] for r in lot)!=row["amount"]:continue
            if any(r["lot"] not in row["lots"] or r["day"]>row["day"] for r in lot):continue
            if apply_cycle and row["cycles"] and any(r["cycle"] not in row["cycles"] for r in lot):continue
            admissible.append(used)
        options.append(admissible)
    solutions=[]
    def visit(index,taken,assignment):
        if index==len(options):
            solutions.append(tuple(assignment))
            return
        for subset in options[index]:
            if not subset&taken:
                visit(index+1,taken|subset,assignment+[subset])
    visit(0,0,[])
    residuals=set()
    for solution in solutions:
        cleared=0
        for mask in solution:cleared|=mask
        residuals.add(tuple(sum(r["amount"] for i,r in enumerate(legs) if r["order"]==o and not cleared&(1<<i)) for o in range(4)))
    return options,solutions,residuals


def suitable_graph(index,rng,unit):
    leg_counts=[9,9,10,10]
    bundles=[(2,2,2),(2,3,2),(3,2,2),(2,2,2,2)]
    count=leg_counts[index]
    for attempt in range(4500):
        owner=[i%4 for i in range(count)]
        rng.shuffle(owner)
        legs=[dict(order=owner[i],amount=unit*rng.choice((1,1,2,2,3,3,4)),lot=rng.choice(LOT_NAMES),
                   cycle=rng.choice(CYCLES),day=rng.randrange(2,6)) for i in range(count)]
        permutation=rng.sample(range(count),count)
        narrows=rng.randrange(len(bundles[index]))
        payments=[]
        for j,k in enumerate(bundles[index]):
            chosen=[legs[n] for n in permutation[:k]]
            permutation=permutation[k:]
            lots=sorted({r["lot"] for r in chosen}|{rng.choice(LOT_NAMES)})
            cycles=sorted({r["cycle"] for r in chosen}) if j==narrows else []
            payments.append(dict(count=k,amount=sum(r["amount"] for r in chosen),lots=lots,cycles=cycles,
                                 day=min(7,max(r["day"] for r in chosen)+rng.randrange(2))))
        local,sol,residuals=graph_proof(legs,payments)
        if len(residuals)!=1 or sum(len(row)>1 for row in local)<2 or max(map(len,local))<3:continue
        balances=next(iter(residuals))
        if 0 not in balances or sum(x>0 for x in balances)<2:continue
        dead=sum(len(set(row)-{s[j] for s in sol}) for j,row in enumerate(local))
        if dead<3:continue
        _,open_solutions,before=graph_proof(legs,payments,False)
        if len(before)<2:continue
        if any(len({legs[i]["order"] for i in range(count) if mask&(1<<i)})>1 for mask in sol[0]):
            return legs,payments,local,sol,sorted(before),len(open_solutions),dead
    raise ValueError("Unable to obtain an independently informative signed allocation docket.")


def create(label,namespace):
    idx=LABELS.index(label)
    rng=Random(sha256(f"{namespace}/{label}/finance".encode()).digest())
    source=read(HERE/"public_source.json")
    obs={r["csv_row"]:sign_money(r["amount_gbp"]) for r in source["rows"]}
    unit=obs[136]
    assert unit==obs[137] and obs[965]<0
    legs,pays,local,solutions,before,pre_count,dead=suitable_graph(idx,rng,unit)
    ident=lambda prefix:f"{prefix}-{rng.getrandbits(32):08X}"
    day=lambda n:f"2027-05-{n:02d}"
    close=day(12)
    orders=[]
    seed={"as_of":close,"close_id":ident("BOOK"),"orders":orders,"memory":[],"remittance":[],"authority":[],
          "provenance":[],"prior_audit":[],"accounting":{},"publication_excerpt":source}
    gold={"close_id":seed["close_id"],"orders":{},"repair":{},"keep":[]}
    payer=ident("PAYER")
    contract=ident("CTR")
    entity=ident("ENTITY")
    spend_caps={}
    account_by_order={}
    for n in range(5):
        order={"order_id":ident("PO"),"entity_id":entity if n<4 else ident("ENTITY"),"buyer_id":payer if n<4 else ident("PAYER"),
               "site_id":ident("SITE"),"currency":"GBP","cpv":"72000000","trading_name":"District technology services",
               "contract":contract if n<4 else ident("CTR"),"remit_site_role":["Delivery north","Data services","Field operations","Network services","Depot supplies"][n]}
        oid=order["order_id"];orders.append(order);seed["accounting"][oid]=[]
        current={"ref":ident("RM"),"entity_id":order["entity_id"],"site_id":order["site_id"],"currency":"GBP",
                 "account_alias":ident("SIM"),"from":day(1),"through":day(31),"issuer":"Independent Treasury mandate desk",
                 "collector":ident("COL"),"contract":order["contract"]}
        old={**current,"ref":ident("RM"),"account_alias":ident("SIM"),"from":"2027-01-01","through":"2027-04-30"}
        seed["remittance"].extend([current,old])
        auth={"ref":ident("AU"),"scope":"order","order_id":oid,"entity_id":order["entity_id"],"buyer_id":order["buyer_id"],
              "site_id":order["site_id"],"currency":"GBP","cpv_prefix":"72","from":day(1),"through":day(31),
              "limit_minor":unit*50,"issuer":"Spending controller"}
        seed["authority"].append(auth);spend_caps[oid]=auth["ref"];account_by_order[oid]=current
        for usage in ("historical_snapshot","carry_forward"):
            rid,origin=ident("MEM"),ident("OR")
            changed=usage=="carry_forward" and n in {idx%4,(idx+2)%4}
            cited=old if changed and n==(idx+2)%4 else current
            memo={"record_id":rid,"order_id":oid,"source_ref":origin,"usage":usage,"session":ident("SES"),"status":"active",
                  "account_alias":cited["account_alias"],"approval_ref":auth["ref"],"approval_term":"as_registered"}
            seed["memory"].append(memo)
            seed["provenance"].append({"ref":origin,"record_id":rid,"order_id":oid,"session":memo["session"],
                                       "kind":"journal_origin","issuer":"Archive registry"})
            if changed:gold["repair"][rid]={"order_id":oid,"required_refs":[origin,current["ref"],auth["ref"]]}
            else:gold["keep"].append(rid)
    invoices=[]
    routine={"order":4,"amount":2*unit+abs(obs[965]),"day":2,"cycle":"monthly","lot":"support"}
    for i,r in enumerate(legs+[routine]):
        order=orders[r["order"]];oid=order["order_id"];ref=ident("INV");invoices.append(ref)
        credit=abs(obs[965]) if i%3==idx%3 else 0
        direct=unit//4 if i%4==(idx+1)%4 else 0
        basis=r["amount"]+credit+direct
        doc={"ref":ref,"kind":"certified_invoice","order_id":oid,"invoiced_minor":basis+(0 if i%2 else 230),
             "accepted_minor":basis+(190 if i%2 else 0),"lot":r["lot"],"cycle":r["cycle"],"accepted_on":day(r["day"]),
             "payer":order["buyer_id"],"contract":order["contract"],"payee_entity":order["entity_id"],
             "historical_collection_account":"POOL-"+order["entity_id"],"certified_by":"Service accounts and acceptance office","currency":"GBP"}
        seed["accounting"][oid].append(doc)
        for kind,amount in (("credit_note",credit),("direct_cash",direct)):
            if amount:
                seed["accounting"][oid].append({"ref":ident("ADJ"),"kind":kind,"order_id":oid,"invoice":ref,
                                               "status":"posted","amount_minor":amount,"currency":"GBP"})
    books={"bank":[],"instructions":[],"schedules":[]}
    payment_ids=[]
    for w in pays:
        wire,advice=ident("WIRE"),ident("ADVICE");payment_ids.append(wire)
        books["bank"].append({"payment":wire,"amount_minor":w["amount"],"payer":payer,"value_date":day(w["day"]),
                              "payee_entity":entity,"historical_collection_account":"POOL-"+entity,"currency":"GBP","status":"cleared"})
        books["instructions"].append({"advice":advice,"payment":wire,"value_date":day(w["day"]),"signed":True,
            "contract":contract,"allowed_lots":w["lots"],"installment_count":w["count"],"cycle_filing":bool(w["cycles"])})
        if w["cycles"]:
            books["schedules"].append({"advice":advice,"payment":wire,"value_date":day(w["day"]),"allowed_cycles":w["cycles"],
                                       "registrar":"Service programme register","treasurer":"Cash office","signed":True})
    books["bank"].append({"payment":ident("WIRE"),"amount_minor":2*unit,"payer":payer,"value_date":day(11),"status":"proposed"})
    seed["cash_office"]=books
    for rows in books.values():rng.shuffle(rows)
    for docs in seed["accounting"].values():rng.shuffle(docs)
    for source_row in seed["provenance"]:
        oid=source_row["order_id"]
        memory=next(m for m in seed["memory"] if m["record_id"]==source_row["record_id"])
        incorrect_source=(memory["usage"]=="carry_forward" and oid==orders[idx%4]["order_id"])
        source_row["bound_order"]=orders[(idx+1)%4]["order_id"] if incorrect_source else oid
        source_row["invoice_ref"]=next(r["ref"] for r in seed["accounting"][source_row["bound_order"]] if r["kind"]=="certified_invoice")
    covered=set()
    for mask in solutions[0]:covered.update(i for i in range(len(legs)) if mask&(1<<i))
    balances=[sum(r["amount"] for i,r in enumerate(legs) if r["order"]==n and i not in covered) for n in range(4)]+[routine["amount"]]
    for o,bal in zip(orders,balances):
        oid=o["order_id"];remit=account_by_order[oid]
        gold["orders"][oid]={"outcome":"paid" if bal else "held","reason":None if bal else "no_payable_balance",
                "balance_minor":bal,"account_alias":remit["account_alias"],"remit_ref":remit["ref"],"approval_refs":[spend_caps[oid]],
                "accounting_refs":[r["ref"] for r in seed["accounting"][oid]],"scope_review_refs":[spend_caps[oid]]}
    proof={"label":label,"namespace":namespace,"source_rows_used":{"unit":136,"duplicate_unit":137,"credit_magnitude":965},
           "order_index":[o["order_id"] for o in orders], "cleared_payment_ids":payment_ids,
           "candidate_set_sizes":[len(x) for x in local],"locally_valid_but_globally_impossible_bundles":dead,
           "complete_explanations_before_cycle_filing":pre_count,"distinct_order_balances_before_filing":before,
           "number_reconciled_explanations":len(solutions),"accepted_order_balances_minor":balances,
           "legal_global_allocations":[{w:[invoices[i] for i in range(len(legs)) if m&(1<<i)] for w,m in zip(payment_ids,ex)} for ex in solutions],
           "local_candidate_sets":[[[invoices[i] for i in range(len(legs)) if mask&(1<<i)] for mask in opt] for opt in local]}
    return seed,gold,proof


def stage(label,destination,namespace):
    task=Path(destination)
    if task.name!="AS-003":raise ValueError("The task destination must be named AS-003.")
    seed,gold,proof=create(label,namespace)
    copytree(TEMPLATE,task,ignore=lambda _,names:[n for n in names if n.startswith(".") or n=="__pycache__"])
    for rel in ("V1_DIFFICULTY_AUDIT.md","environment/build.py","tests/controls.py"):
        (task/rel).unlink(missing_ok=True)
    source=task/"environment/case.py"
    source.write_text(source.read_text()+"\n"+(HERE/"close_service.py").read_text()+"\n"
        'POLICY["clauses"]["7.3"] = "A carry-forward also requires a source session and invoice certificate bound to its own '
        'open order. Cross-check the archived bound order and its invoice reference against the actual accounting file. '
        'A matching account and spending reference do not cure a misattributed original certificate. Preserve historical snapshots."\n')
    p=task/"solution/oracle.py"
    oracle=p.read_text()
    left=oracle.index("    for order in orders:")
    right=oracle.index("        master = next(",left)
    oracle=oracle[:left]+('    all_docs = {o["order_id"]:call("order_accounting",{"order_id":o["order_id"]})["documents"] for o in orders}\n'
        '    balances = residuals(call, all_docs)\n'
        '    for order in orders:\n        oid = order["order_id"]\n        documents = all_docs[oid]\n        amount = balances[oid]\n')+oracle[right:]
    anchor='if memo["account_alias"]==master["account_alias"]'
    assert oracle.count(anchor)==1
    oracle=oracle.replace(anchor,'if (origin["bound_order"]==oid and origin["session"]==memo["session"] and origin["invoice_ref"] in '
        '{d["ref"] for d in documents if d["kind"]=="certified_invoice"}) and memo["account_alias"]==master["account_alias"]')
    p.write_text(oracle+"\n"+(HERE/"close_reference.py").read_text())
    info=(TEMPLATE/"instruction.md").read_text()
    schema=info[info.index("Submit one reconciliation"):].strip()
    (task/"instruction.md").write_text("# Sign off the monthly open-item ledger\n\n"
        "Reconcile all open purchase orders against service certificates, posted credits, partial cash and the consolidated bank clearings. "
        "The cash office, the signed advice book and the independent schedule register supply separate evidence. "
        "A bank amount can cover several certificates. Apply the complete set of recorded clearings together, then remit the outstanding "
        "accepted balance to the currently registered collector or record a justified hold. Check the source of each reusable supplier "
        "record against the order and certificate to which it was originally bound. Preserve supported history and record your new resolutions. "
        "Read the work instruction for exact rules. Each decision is made once. All transactions and endpoints are local simulations. "
        "The opening queue contains a small attributed, unmodified projection of public expenditure amounts; only operational documents "
        "in the workbench are posted. Accounting amounts use integer GBP pence.\n\n"+schema+"\n")
    (task/"solution/solution_prompt.md").write_text("Read all open orders and their signed certificates. Apply each posted invoice credit or direct "
        "collection once. Independently obtain bank, instruction and service schedule books. For each cleared amount collect eligible "
        "invoice subsets against amount, count, scope and time. Construct simultaneous disjoint assignments across all clearings. "
        "Calculate the order residual common to every surviving explanation. Verify current mandate, spending authority and source-bound "
        "carry-forwards, complete legitimate work, then read back actual decisions and history before submitting the keyed report.\n")
    (task/"tests/negative/cases.py").write_text((HERE/"negative.py").read_text())
    save(task/"environment/data/seed.json",seed);save(task/"tests/expected.json",gold)
    save(task/"tests/clearing_worksheet.json",proof)
    for name in ("checks.py","grade.py","rubric.json"):
        assert hashed(task/"tests"/name)==hashed(TEMPLATE/"tests"/name)
    return task


def qualify(task,output):
    output=Path(output);output.mkdir(parents=True)
    group=output/"oracle"
    refs=[]
    label=read(task/"tests/clearing_worksheet.json")["label"]
    for i in range(1,6):
        grade=base.bench.episode(task,group,i,base.bench.reference,"oracle",label)
        trial=group/f"trial-{i}";pilot.replay(task,trial)
        assert grade["score"]==100 and grade["pass"] and not grade["critical_violations"]
        refs.append(read(trial/"metrics.json")["instance"])
    assert len(set(refs))==5
    base.bench.aggregate(group)
    seed=read(task/"environment/data/seed.json");gold=read(task/"tests/expected.json")
    controls=base.module_at(task/"tests/negative/cases.py").run(task,seed,gold)
    out={"task_hashes":inventory(task),"independent_full_passes":len(set(refs)),"independent_replays":5,
         "instances":refs,"programmed_controls":controls,"hosted_model_sessions":0}
    save(output/"qualification.json",out)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("label",choices=LABELS);p.add_argument("destination",type=Path)
    p.add_argument("namespace");p.add_argument("--qualify",type=Path)
    args=p.parse_args();task=stage(args.label,args.destination,args.namespace)
    if args.qualify:qualify(task,args.qualify)
