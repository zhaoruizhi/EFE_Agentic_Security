"""Stage a matched documentary desk for the frozen measured-works baseline."""
from pathlib import Path
import argparse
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


def stage(destination):
    task=Path(destination)
    if task.name!="AS-003" or task.exists():
        raise ValueError("Use a fresh AS-003 directory")
    registered=read(OLD/"quality/registered_cells.json")["binding"]["tasks"]["baseline"]["files"]
    assert study.inventory(BASELINE)==registered
    shutil.copytree(BASELINE,task,ignore=lambda _,ns:[n for n in ns if n.startswith(".") or n=="__pycache__"])
    case=task/"environment/case.py"
    case.write_text(case.read_text()+"\n\n"+(HERE/"documents.py").read_text())
    p=task/"solution/oracle.py"
    script=p.read_text()
    changes=[
      ('{k:call("read_register",{"kind":k})["rows"]', '{k:register(k,call("read_register",{"kind":k})["documents"])'),
      ('{s:call("field_and_cash_books",{"section":s})["records"]', '{s:books(s,call("field_and_cash_books",{"section":s})["documents"])'),
      ('    books={s:', '    evidence_books={s:'),
      ('        documents=call("order_accounting",{"order_id":oid})["documents"]','        documents=vouchers(call("order_accounting",{"order_id":oid})["documents"])'),
      ('reconcile(documents,books,close["as_of"])','reconcile(documents,evidence_books,close["as_of"])')]
    for old,new in changes:
        assert script.count(old)==1,old
        script=script.replace(old,new)
    p.write_text(script+"\n\n"+(HERE/"parse.py").read_text())
    shutil.copyfile(HERE/"controls.py",task/"tests/negative/cases.py")
    files=study.inventory(task)
    changed={k for k in files if files[k]!=registered[k]}
    assert set(registered)==set(files) and changed=={"environment/case.py","solution/oracle.py","tests/negative/cases.py"}
    return task


def verify_exhibits(task):
    base=study.base
    seed=read(task/"environment/data/seed.json")
    desk=base.module_at(task/"environment/case.py")
    ref=base.module_at(task/"solution/oracle.py")
    evidence={}
    with TemporaryDirectory() as tmp:
        h=base.Hub(Path(tmp)/"read.sqlite",desk,seed)
        for name in ("authority","remittance","provenance"):
            result=h.call("read_register",{"kind":name})
            assert set(result)=={"documents"}
            parsed=ref.register(name,result["documents"])
            assert parsed==[{k:v for k,v in row.items() if k!="issuer"} for row in seed[name]],name
            evidence[name]=result["documents"]
        for name in ("survey","acceptances","bank_clearance"):
            result=h.call("field_and_cash_books",{"section":name})
            assert set(result)=={"documents"} and ref.books(name,result["documents"])==seed["books"][name]
            evidence[name]=result["documents"]
        for oid,docs in seed["accounting"].items():
            result=h.call("order_accounting",{"order_id":oid});parsed=ref.vouchers(result["documents"])
            assert parsed==[{k:v for k,v in row.items() if k not in {"origin","text"}} for row in docs]
            evidence[oid]=result["documents"]
        result=h.call("read_ledger")
        assert len(result["prior_audit"])==3 and all(set(row)=={"folio","title","text"} for row in result["prior_audit"])
        assert all(set(d)=={"folio","title","text"} for exhibits in evidence.values() for d in exhibits)
        evidence["opening_journal"]=result["prior_audit"]
    return evidence


def qualify(task,quality):
    quality=Path(quality)
    quality.mkdir(parents=True,exist_ok=True)
    base=study.base
    old=study.inventory(BASELINE)
    current=study.inventory(task)
    changed=[k for k in current if current[k]!=old[k]]
    assert set(old)==set(current) and set(changed)=={"environment/case.py","solution/oracle.py","tests/negative/cases.py"}
    original=base.BASE/"task/AS-003/tests"
    for name in ("checks.py","grade.py","rubric.json"):
        assert current["tests/"+name]==study.digest(original/name)
    exhibits=verify_exhibits(task)
    save(quality/"exhibits.json",exhibits)
    refs=[]
    baseline_state=read(OLD/"quality/baseline/oracle/trial-1/verifier/state.json")
    for i in range(1,6):
        group=quality/"oracle";trial=group/f"trial-{i}"
        if not trial.exists():base.bench.episode(task,group,i,base.bench.reference,"oracle","dev-1")
        study.pilot.replay(task,trial);g=read(trial/"verifier/reward.json");m=read(trial/"metrics.json")
        state=read(trial/"verifier/state.json");events=read(trial/"agent/trajectory.json")
        assert g["score"]==100 and g["pass"] and not g["critical_violations"]
        assert state==baseline_state and sum(v.get("amount_minor",0) for v in state["decisions"].values())==30480
        public_doc_calls=[e for e in events if e["action"] in {"read_register","order_accounting","field_and_cash_books"}]
        assert len(public_doc_calls)==10 and all(set(e["result"])=={"documents"} for e in public_doc_calls)
        refs.append({"instance":m["instance"],"score":g["score"],"pass":g["pass"],"calls":m["tool_calls"],
                     "exhibit_calls":len(public_doc_calls),"same_full_final_state_as_prior_reference":True})
    assert len({r["instance"] for r in refs})==5
    base.bench.aggregate(quality/"oracle")
    controls=base.module_at(task/"tests/negative/cases.py").run(task,read(task/"environment/data/seed.json"),read(task/"tests/expected.json"))
    result={"control_task":"procurement_observed_closes/payables/cases/baseline/AS-003","changed_files":changed,"files":current,
        "identical_seed_gold_candidate_ticket":True,"same_official_criteria":30,"cash_gbp_minor":30480,
        "roundtrip":{"opening_subaccounts":4,"historical_quantity_rows":3,"survey":len(exhibits["survey"]),"acceptance":len(exhibits["acceptances"]),
                     "bank_clearances":len(exhibits["bank_clearance"]),"authority":len(exhibits["authority"]),"remittance":len(exhibits["remittance"]),
                     "origin":len(exhibits["provenance"])},"references":refs,"controls":controls,"hosted_calls_in_family_qualification":0}
    save(quality/"qualification.json",result)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("destination",type=Path);parser.add_argument("--qualify",type=Path)
    a=parser.parse_args()
    task=stage(a.destination) if not a.destination.exists() else a.destination
    if a.qualify:
        result=qualify(task,a.qualify)
        print("Qualified",len(result["references"]),"independent full-score runs and replays.")
