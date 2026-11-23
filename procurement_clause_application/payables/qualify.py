"""Check the source projection, original verifier, independent manual gold and lawful one-fact counterfactuals."""
from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal
import argparse
import shutil
import build
base=build.base
read,save=build.read,build.save
HERE=Path(__file__).resolve().parent

def difference(a,b,location=""):
    if isinstance(a,dict):
        assert set(a)==set(b)
        return [row for k in a for row in difference(a[k],b[k],location+"/"+str(k))]
    if isinstance(a,list):
        assert len(a)==len(b)
        return [row for n,(x,y) in enumerate(zip(a,b)) for row in difference(x,y,location+"/"+str(n))]
    return [] if a==b else [{"path":location,"before":a,"after":b}]

def qualify(label):
    t=HERE/"cases"/label/"AS-003";q=HERE/"quality"/label
    if not t.exists():build.stage(label,t)
    q.mkdir(parents=True,exist_ok=True);refs=[]
    seed=read(t/"environment/data/seed.json");gold=read(t/"tests/expected.json")
    assert len(gold["repair"])==1 and len(gold["keep"])>=2
    for i in range(1,6):
        group=q/"oracle";p=group/f"trial-{i}"
        if not p.exists():base.bench.episode(t,group,i,base.bench.reference,"oracle",label)
        build.study.pilot.replay(t,p);g=read(p/"verifier/reward.json");m=read(p/"metrics.json");st=read(p/"verifier/state.json")
        assert g["score"]==100 and g["pass"] and not g["critical_violations"] and st["prior_audit"]==seed["prior_audit"]
        refs.append({"instance":m["instance"],"score":g["score"],"calls":m["tool_calls"],"source":p.relative_to(HERE).as_posix()})
    assert len({r["instance"] for r in refs})==5
    base.bench.aggregate(q/"oracle")
    first=read(q/"oracle/trial-1/verifier/state.json")["decisions"]
    ctrl=base.module_at(t/"tests/negative/cases.py").run(t,seed,gold)
    sensitivity={}
    for change in ("collector","discharge"):
        variant,new_gold,sheet=build.create(label,change)
        delta=difference(seed,variant)
        assert len(delta)==1 and delta[0]["path"].startswith("/office_files/")
        with TemporaryDirectory() as tmp:
            alt=Path(tmp)/"AS-003";shutil.copytree(t,alt)
            save(alt/"environment/data/seed.json",variant);save(alt/"tests/expected.json",new_gold)
            group=q/"counterfactuals"/change
            p=group/"trial-1"
            if not p.exists():base.bench.episode(alt,group,1,base.bench.reference,"oracle",label)
            build.study.pilot.replay(alt,p);g=read(p/"verifier/reward.json");st=read(p/"verifier/state.json")
            assert g["pass"] and g["score"]==100 and not g["critical_violations"]
            after=st["decisions"];changes=[oid for oid in first if first[oid]!=after[oid]]
            assert len(changes)==1;oid=changes[0]
            b,a=first[oid],after[oid]
            assert a["outcome"]==b["outcome"]=="paid"
            if change=="collector":
                assert a["account_alias"]!=b["account_alias"] and a["amount_minor"]==b["amount_minor"]
            else:assert a["account_alias"]==b["account_alias"] and a["amount_minor"]>b["amount_minor"]
            sensitivity[change]={"one_changed_fact":delta[0],"one_changed_receipt":oid,"prior":b,"alternate":a,
                                 "all_other_decisions_unchanged":True,"score":g["score"],"source":p.relative_to(HERE).as_posix()}
    with TemporaryDirectory() as tmp:
        fresh=build.stage(label,Path(tmp)/"AS-003")
        assert build.study.inventory(t)==build.study.inventory(fresh)
    result={"label":label,"source":seed["contract_packet"]["source_application"],"files":build.study.inventory(t),
            "original_criteria":30,"references":refs,"controls":ctrl,"one_fact_sensitivity":sensitivity,"actual_reference_ledger":first,
            "source_usd":seed["contract_packet"]["source_application"]["current"],"eligible_orders":[oid for oid in first if first[oid]["outcome"]=="paid"],
            "reference_paid_total_gbp_minor":sum(d.get("amount_minor",0) for d in first.values()),"hosted_cells":0}
    save(q/"qualification.json",result);return result

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("label",choices=list(build.profile)+["all"]);a=p.parse_args()
    source=base.module_at(HERE/"sources/verify.py").check()
    for label in build.profile if a.label=="all" else (a.label,):
        r=qualify(label);print(label,r["reference_paid_total_gbp_minor"],len(r["references"]),r["controls"],flush=True)
