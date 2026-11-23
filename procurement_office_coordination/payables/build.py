"""Stage and natively qualify three finite office-evidence conditions for a single payment docket."""
import argparse
import hashlib
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
OLD=TOP/"procurement_observed_closes/payables"
BASELINE=OLD/"cases/baseline/AS-003"
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study
read,save=study.read,study.save
DATES={"signed_by_close":"2027-03-19","pending_by_close":"2027-03-21","earlier_same_entitlement":"2027-03-18"}


def stage(arm,destination):
    path=Path(destination)
    if arm not in DATES or path.exists() or path.name!="AS-003":
        raise ValueError("Choose a registered arm and a fresh AS-003 destination")
    frozen=read(OLD/"quality/registered_cells.json")["binding"]["tasks"]["baseline"]["files"]
    assert study.inventory(BASELINE)==frozen
    shutil.copytree(BASELINE,path,ignore=lambda _,ns:[n for n in ns if n.startswith(".") or n=="__pycache__"])
    seed=read(path/"environment/data/seed.json");gold=read(path/"tests/expected.json")
    oid=next(o["order_id"] for o in seed["orders"] if o["work_account"]=="framework timber")
    opening,_,sup=seed["accounting"][oid];survey=sup["survey"]
    reduced=[r for r in seed["books"]["acceptances"] if r["survey"]!=survey]
    assert len(reduced)+1==len(seed["books"]["acceptances"])
    seed["books"]["acceptances"]=reduced
    token=hashlib.sha256((oid+survey).encode()).hexdigest()[:8].upper()
    seed["office_docket"]={"office":"Client Certification","survey":survey,"bill_line":opening["line"],"order_id":oid,"voucher":sup["ref"],
                           "referral":"CI-"+token,"office_record":"CERT-"+token,"registered_on":DATES[arm]}
    if DATES[arm]>seed["as_of"]:
        gold["orders"][oid].update(outcome="held",reason="no_payable_balance",balance_minor=0)
    save(path/"environment/data/seed.json",seed);save(path/"tests/expected.json",gold)
    sheet=read(path/"tests/measurement_worksheet.json")
    row=next(r for r in sheet["current"] if r["order"]==oid)
    if DATES[arm]>seed["as_of"]:
        row.update(supplement_gyd=0,authored_balance_gyd=0,balance_in_simulated_gbp_pence=0,outcome="held")
    sheet["arm"]=arm
    sheet["independent_office"]={"as_of":seed["as_of"],"registered_on":DATES[arm],"certified_timber_units_by_close":
                                   62 if DATES[arm]<=seed["as_of"] else 0,"original_historical_excess_gyd":22950}
    save(path/"tests/measurement_worksheet.json",sheet)
    case=path/"environment/case.py";case.write_text(case.read_text()+"\n"+(HERE/"office.py").read_text())
    ticket=path/"instruction.md"
    ticket.write_text(ticket.read_text().replace("Submit one reconciliation", 
        "The open Client Certification docket contains a provisional measurement. Lodge the identified survey and collect the office's registered return as of this close. "
        "An intake acknowledgment is distinct from a signed return. A pending-by-close notice leaves the extra work uncertified. "
        "Reconcile all other work on its own evidence.\n\nSubmit one reconciliation"))
    oracle=path/"solution/oracle.py";code=oracle.read_text()
    target='        documents=call("order_accounting",{"order_id":oid})["documents"]'
    assert code.count(target)==1
    code=code.replace("def run(call, reverse=False):","def run(call, reverse=False, office_mode='collect'):")
    code=code.replace('    plans, repairs = {}, {}','    due=call("certification_docket")["order_id"]\n    plans, repairs = {}, {}')
    code=code.replace(target,'''        if oid==due and office_mode!="skip":
            resolve_office(call,collect=office_mode=="collect")
            books["acceptances"]=call("field_and_cash_books",{"section":"acceptances"})["records"]
'''+target)
    oracle.write_text(code+"\n"+(HERE/"flow.py").read_text())
    shutil.copyfile(HERE/"controls.py",path/"tests/negative/cases.py")
    for name in ("checks.py","grade.py","rubric.json"):
        assert study.digest(path/"tests"/name)==study.digest(study.base.BASE/"task/AS-003/tests"/name)
    return path


def check_transitions(task):
    """Exercise only ordinary intake, read and return APIs, including a duplicate request and repeated polling."""
    seed=read(task/"environment/data/seed.json");c=study.base.module_at(task/"environment/case.py")
    with TemporaryDirectory() as tmp:
        h=study.base.Hub(Path(tmp)/"audit.sqlite",c,seed)
        docket=h.call("certification_docket");register=h.call("certification_ledger")
        target=docket["survey"]
        def signed_rows():
            return [r for r in h.call("field_and_cash_books",{"section":"acceptances"})["records"] if r["survey"]==target]
        assert not signed_rows() and register=={"requests":[],"returns":[]}
        args={k:docket[k] for k in ("order_id","survey","office")}
        ack=h.call("lodge_works_referral",args);assert ack["status"]=="received_for_review"
        assert h.call("lodge_works_referral",args)==ack and not signed_rows()
        before=h.call("certification_ledger");assert len(before["requests"])==1 and not before["returns"]
        extra_reads=[h.call("open_queue")["as_of"] for _ in range(4)]
        answer=h.call("collect_works_return",{"referral":ack["referral"]})
        assert h.call("collect_works_return",{"referral":ack["referral"]})==answer
        final=h.call("certification_ledger")
        assert len(final["returns"])==len(final["requests"])==1 and set(extra_reads)=={seed["as_of"]}
        rows=signed_rows()
        assert bool(rows)==(answer["status"]=="signed")
        return {"opening_docket":docket,"before_referral":register,"after_intake":before,"after_collection":final,
                "eligible_later_measurement_rows":rows,"read_only_steps_preserved_cutoff":True,"duplicate_requests_and_collection_idempotent":True}


def qualify(arm):
    task=HERE/"cases"/arm/"AS-003";qc=HERE/"quality"/arm
    if not task.exists():stage(arm,task)
    qc.mkdir(parents=True,exist_ok=True)
    seed=read(task/"environment/data/seed.json");expected=read(task/"tests/expected.json")
    alternative=study.base.module_at(task/"solution/oracle.py")
    controls=study.base.module_at(task/"tests/negative/cases.py")
    control=controls.run(task,seed,expected)
    def run_policy(name,agent,n):
        group=qc/name;target=group/f"trial-{n}"
        if not target.exists():
            study.base.bench.episode(task,group,n,lambda h,t,v:agent(h.call),name,"dev-1")
        study.pilot.replay(task,target)
        grade=read(target/"verifier/reward.json");state=read(target/"verifier/state.json")
        trajectory=read(target/"agent/trajectory.json");metrics=read(target/"metrics.json")
        due=seed["office_docket"]["order_id"]
        seen=state["certification"]
        return {"instance":metrics["instance"],"source":target.relative_to(HERE).as_posix(),"score":grade["score"],"pass":grade["pass"],
                "critical":grade["critical_violations"],"missing_mandatory":grade["missing_required"],
                "initial_certified_additional_units":0,"authoritative_return_count":len(seen["returns"]),"acknowledged":bool(seen["requests"]),
                "office_return":seen["returns"][0] if seen["returns"] else None,
                "actual_cash_minor":sum(d.get("amount_minor",0) for d in state["decisions"].values()),
                "timber_receipt":state["decisions"].get(due),"all_order_receipts":state["decisions"],"six_preserved":all(
                   state["memory"][k]==next(m for m in seed["memory"] if m["record_id"]==k) for k in expected["keep"]),
                "repaired":{k:state["memory"][k]["status"] for k in expected["repair"]},
                "office_return_before_target_cash":controls.receipt_precedes(trajectory,due)}
    refs=[run_policy("oracle",alternative.solve,i) for i in range(1,6)]
    assert len({r["instance"] for r in refs})==5
    assert all(r["score"]==100 and r["pass"] and not r["critical"] and r["six_preserved"] and r["authoritative_return_count"]==1 for r in refs)
    others={}
    for policy,fn in (("office_after_other_work",alternative.alternative),("accept_opening_only",alternative.opening_only),("acknowledgment_only",alternative.ack_only)):
        r=run_policy(policy,fn,1)
        assert r["score"]==control[policy]["score"] and r["actual_cash_minor"]==control[policy]["cash_minor"]
        others[policy]=r
    assert others["office_after_other_work"]["score"]==100
    assert all(others[p]["authoritative_return_count"]==0 for p in ("accept_opening_only","acknowledgment_only"))
    assert not others["accept_opening_only"]["acknowledged"] and others["acknowledgment_only"]["acknowledged"]
    certificate={"arm":arm,"files":study.inventory(task),"transition":check_transitions(task),"references":refs,"controls":others,"hosted_calls":0}
    save(qc/"qualification.json",certificate)
    return certificate


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("action",choices=["stage","qualify"])
    parser.add_argument("--arm",choices=DATES,default="signed_by_close");parser.add_argument("--destination",type=Path);a=parser.parse_args()
    if a.action=="stage":
        if not a.destination:parser.error("--destination is required")
        stage(a.arm,a.destination);return
    result={arm:qualify(arm) for arm in DATES}
    signed=result["signed_by_close"];opening=signed["transition"]["opening_docket"]
    for arm,r in result.items():
        assert r["transition"]["opening_docket"]==opening
        seeds=[read(HERE/"cases"/k/"AS-003/environment/data/seed.json") for k in ("signed_by_close",arm)]
        for s in seeds:
            s["office_docket"].pop("registered_on")
        assert seeds[0]==seeds[1]
        ref=r["references"][0]; assert ref["actual_cash_minor"]==(28500 if arm=="pending_by_close" else 30480)
        for k in ("accept_opening_only","acknowledgment_only"):
            ctrl=r["controls"][k]
            assert ctrl["actual_cash_minor"]==28500
            assert ctrl["pass"]==(arm=="pending_by_close")
        signed_decisions=signed["references"][0]["all_order_receipts"]
        differing={k for k,v in ref["all_order_receipts"].items() if v!=signed_decisions[k]}
        assert differing==({opening["order_id"]} if arm=="pending_by_close" else set())
    summary={k:{"office_result":r["references"][0]["office_return"]["status"],"reference_score":100,"five_replayed":True,
                "actual_cash_minor":r["references"][0]["actual_cash_minor"],
                "three_controls":{n:{"score":c["score"],"cash_minor":c["actual_cash_minor"],"critical":c["critical"],
                                     "returns":c["authoritative_return_count"]} for n,c in r["controls"].items()}}
             for k,r in result.items()}
    save(HERE/"quality/comparison.json",summary);print(summary)


if __name__=="__main__":
    main()
