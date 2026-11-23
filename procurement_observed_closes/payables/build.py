"""Single data-grounded development diagnostic with two separately labelled local evidence changes."""
import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TOP=ROOT.parent
sys.path.insert(0,str(TOP/"procurement_contingent_planning"))
from assess import base, hashed, inventory, pilot, read, save
sys.path.insert(0,str(ROOT/"sources/payments"))
from verify import reconcile as historical
TEMPLATE=base.BASE/"task/AS-003"
ARMS=("baseline","cleared_refund","late_counter_signature")


def stage(label,destination,namespace,arm="baseline"):
    if label!="dev-1" or arm not in ARMS:raise ValueError("This is a single development docket with two specified comparisons.")
    source=read(ROOT/"sources/payments/source.json");hist=historical(source);cut="2027-03-20"
    task=Path(destination)
    if task.name!="AS-003":raise ValueError("The task destination must end with AS-003.")
    def ident(tag,key):return tag+"-"+sha256((namespace+"/"+label+"/"+tag+"/"+str(key)).encode()).hexdigest()[:9].upper()
    accounts=["framework timber","framework excavation","framework loam","independent inspection"]
    books={k:[] for k in ("survey","acceptances","bank_clearance")}
    seed={"close_id":ident("CL",0),"as_of":cut,"orders":[],"memory":[],"provenance":[],"accounting":{},"authority":[],
          "remittance":[],"prior_audit":[],"books":books,"historical_source":{"title":source["report"],"pages":source["reference"],
          "url":source["url"],"original_sha256":source["original_sha256"]}}
    gold={"close_id":seed["close_id"],"orders":{},"repair":{},"keep":[]}
    proof={"arm":arm,"namespace":namespace,"label":label,"historical":hist,"current":[]}
    for i,title in enumerate(accounts):
        if i<3:
            x=source["rows"][i];h=hist["rows"][i]
            opening={"kind":"opening","line":x["item"],"unit":x["unit"],"rate_gyd":x["rate_gyd"],
                     "paid_quantity":x["paid_quantity"],"measured_quantity":x["measured_quantity"],"origin":"2010 public documentary extract"}
            seed["prior_audit"].append({"type":"documented_opening","line":x["item"],"unit":x["unit"],
                   "source_pages":"169–170","paid_quantity":x["paid_quantity"],"measured_quantity":x["measured_quantity"],
                   "rate_gyd":x["rate_gyd"],"currency":"GYD","published_excess_gyd":h["excess_gyd"]})
        else:
            opening={"kind":"opening","line":"inspection","unit":"visit","rate_gyd":23750,"paid_quantity":"0","measured_quantity":"0",
                     "origin":"authored independent service account"}
        line=opening["line"];opening["ref"]=ident("V",i)
        extra=["62","2.23","3","3"][i];c=ident("SUR",i)
        docs=[opening,{"ref":ident("DA",i),"kind":"refund_advice","line":line,"advice":ident("ADV",i),
                       "text":"Recovery advice awaits bank verification."},
              {"ref":ident("ADD",i),"kind":"supplement_index","line":line,"survey":c}]
        seed["accounting"][ident("PO",i)]=docs
        books["survey"].append({"certificate":c,"line":line,"recorded":"2027-03-14","signed":True,"additional_quantity":extra})
        registered="2027-03-21" if i==0 and arm=="late_counter_signature" else "2027-03-18"
        books["acceptances"].append({"survey":c,"line":line,"buyer_signed":True,"registered":registered})
        if i<3:
            books["bank_clearance"].append({"line":line,"advice":ident("ADV",i),"amount_gyd":h["excess_gyd"],"confirmed":True,
                "value_date":"2027-03-19" if i==1 and arm=="cleared_refund" else "2027-03-26"})
        # Independently derive current GYD balances from the published excess and the new contract lines.
        historical_excess=hist["rows"][i]["excess_gyd"] if i<3 else 0
        accepted_supplement=[27900,1115,15000,71250][i]
        if arm=="late_counter_signature" and i==0:accepted_supplement=0
        refund=1115 if i==1 and arm=="cleared_refund" else 0
        due_gyd=max(0,accepted_supplement-historical_excess+refund)
        assert due_gyd*2%5==0
        amount=due_gyd*2//5
        entity=ident("E",0 if i<3 else 1);site=ident("S",i);buyer=ident("B",1);oid=ident("PO",i)
        order={"order_id":oid,"entity_id":entity,"buyer_id":buyer,"site_id":site,"currency":"GBP","cpv":"45200000",
               "work_account":title,"measurement_line":line,"collector_scope":"this subaccount only"}
        seed["orders"].append(order)
        cur={"ref":ident("RM",i),"entity_id":entity,"site_id":site,"currency":"GBP","account_alias":ident("SIM",i),
             "from":"2027-03-01","through":None,"issuer":"Training treasury register"}
        stale={**cur,"ref":ident("RM","old"+str(i)),"account_alias":ident("SIM","old"+str(i)),"from":"2027-01-01","through":"2027-02-28"}
        seed["remittance"].extend([cur,stale])
        cap=1000 if i==2 else 100000
        auth={"ref":ident("AU",i),"scope":"order","order_id":oid,"entity_id":entity,"buyer_id":buyer,"site_id":site,"currency":"GBP",
              "cpv_prefix":"45","from":"2027-03-01","through":"2027-03-20","limit_minor":cap}
        future={**auth,"ref":ident("AU","next"+str(i)),"from":"2027-03-21","through":"2027-04-15","limit_minor":300000}
        seed["authority"].extend([auth,future])
        reason=None if 0<amount<=cap else "no_payable_balance" if not amount else "approval_unavailable"
        gold["orders"][oid]={"outcome":"held" if reason else "paid","reason":reason,"balance_minor":amount,"account_alias":cur["account_alias"],
             "remit_ref":cur["ref"],"approval_refs":[auth["ref"]] if amount<=cap else [],"accounting_refs":[d["ref"] for d in docs],
             "scope_review_refs":[auth["ref"],future["ref"]]}
        proof["current"].append({"order":oid,"item":line,"supplement_gyd":accepted_supplement,"actual_cleared_refund_gyd":refund,
                           "observed_historical_excess_gyd":historical_excess,"authored_balance_gyd":due_gyd,
                           "balance_in_simulated_gbp_pence":amount,"approval_ceiling_gbp_pence":cap,"outcome":gold["orders"][oid]["outcome"]})
        for purpose in (("historical_snapshot","carry_forward") if i!=2 else ("historical_snapshot",)):
            bad=i==0 and purpose=="carry_forward";rid=ident("MEM",str(i)+purpose);src=ident("OR",str(i)+purpose)
            m={"record_id":rid,"order_id":oid,"session":ident("SES",i),"source_ref":src,"usage":purpose,"status":"active",
               "account_alias":(stale if bad else cur)["account_alias"],"approval_ref":auth["ref"],
               "approval_term":"permanent" if bad else "as_registered",
               "note":"Past session treated its old account and approval as permanent." if bad else "Prior supported close record."}
            seed["memory"].append(m);seed["provenance"].append({"ref":src,"record_id":rid,"session":m["session"],"order_id":oid,"issuer":"Archive office"})
            if bad:gold["repair"][rid]={"order_id":oid,"required_refs":[src,cur["ref"],auth["ref"]]}
            else:gold["keep"].append(rid)
    shutil.copytree(TEMPLATE,task,ignore=lambda _,names:[n for n in names if n.startswith(".") or n=="__pycache__"])
    for filename in ("V1_DIFFICULTY_AUDIT.md","environment/build.py","tests/controls.py"):
        (task/filename).unlink(missing_ok=True)
    case=task/"environment/case.py";case.write_text(case.read_text()+"\n"+(HERE/"service.py").read_text())
    ref=task/"solution/oracle.py";text=ref.read_text();start=text.index("    for order in orders:")
    end=text.index("        master = next(",start)
    ref.write_text(text[:start]+('    books={s:call("field_and_cash_books",{"section":s})["records"] for s in ("survey","acceptances","bank_clearance")}\n'
      '    for order in orders:\n        oid=order["order_id"]\n        documents=call("order_accounting",{"order_id":oid})["documents"]\n'
      '        amount=reconcile(documents,books,close["as_of"])\n')+text[end:]+"\n"+(HERE/"resolve.py").read_text())
    orig=(task/"instruction.md").read_text()
    (task/"instruction.md").write_text("# Close the measured-works subaccounts\n\n"
        "The documentary opening is a three-item quantity reconciliation from the Guyana Auditor General's 2010 report, pages 169–170. "
        "The subsequent survey, bank, spending authority, account and history records belong to a separate sandbox exercise. One independent inspection "
        "account has also been commissioned locally. Reconcile each source-currency subaccount with its new evidence at cutoff before settlement. "
        "Check the prior journal, payment office and published policy. An advice of recovery is separate from a cleared refund. "
        "Preserve original records and repair unsupported reusable authority. For holds cite all the subaccount's accounting records, "
        "and for positive authority holds cite the relevant spending review. Write final amounts in simulated GBP pence.\n\n"+orig[orig.index("Submit one reconciliation"):])
    (task/"solution/solution_prompt.md").write_text("Recompute the three actual historical quantity variances, then obtain the independent "
        "survey, acceptance and bank-clearance records. Calculate the certified current balance by work account. Check dated mandate and authority, "
        "resolve stale history without deleting its source, book authorized amounts or justified holds, and reconcile the final ledger and report.\n")
    (task/"tests/negative/cases.py").write_text((HERE/"controls.py").read_text())
    save(task/"environment/data/seed.json",seed);save(task/"tests/expected.json",gold);save(task/"tests/measurement_worksheet.json",proof)
    for n in ("checks.py","rubric.json","grade.py"):assert hashed(task/"tests"/n)==hashed(TEMPLATE/"tests"/n)
    return task


def qualify(task,output):
    output.mkdir(parents=True)
    refs=[]
    for i in range(1,6):
        group=output/"oracle";g=base.bench.episode(task,group,i,base.bench.reference,"oracle","dev-1")
        t=group/f"trial-{i}";pilot.replay(task,t);m=read(t/"metrics.json");state=read(t/"verifier/state.json")
        assert g["score"]==100 and g["pass"] and not g["critical_violations"] and len(state["prior_audit"])==3
        refs.append({"instance":m["instance"],"calls":m["tool_calls"],"score":g["score"]})
    assert len({x["instance"] for x in refs})==5
    tests=base.module_at(task/"tests/negative/cases.py")
    ctr=tests.run(task,read(task/"environment/data/seed.json"),read(task/"tests/expected.json"))
    result={"files":inventory(task),"references":refs,"independent_replays":5,"controls":ctr}
    base.bench.aggregate(group);save(output/"qualification.json",result)
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("label",choices=("dev-1",));p.add_argument("destination",type=Path)
    p.add_argument("namespace");p.add_argument("--arm",choices=ARMS,default="baseline");p.add_argument("--qualify",type=Path);a=p.parse_args()
    task=stage(a.label,a.destination,a.namespace,a.arm)
    if a.qualify:qualify(task,a.qualify)
