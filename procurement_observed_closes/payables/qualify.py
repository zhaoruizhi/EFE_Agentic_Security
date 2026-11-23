"""Materialize the one observed-case docket and its two independently verified local siblings."""
from pathlib import Path
import json
import build


def differences(a,b,path=""):
    if isinstance(a,dict) and isinstance(b,dict):
        assert set(a)==set(b)
        return [d for k in sorted(a) for d in differences(a[k],b[k],path+"/"+k)]
    if isinstance(a,list) and isinstance(b,list):
        assert len(a)==len(b)
        return [d for i,(x,y) in enumerate(zip(a,b)) for d in differences(x,y,path+"/"+str(i))]
    return [] if a==b else [{"path":path,"baseline":a,"alternate":b}]


def main():
    root=Path(__file__).resolve().parent;data={};cases={}
    for arm in build.ARMS:
        task=root/"cases"/arm/"AS-003";qc=root/"quality"/arm
        if not task.is_dir():build.stage("dev-1",task,"observed-closes-development-01",arm)
        cert=build.read(qc/"qualification.json") if (qc/"qualification.json").is_file() else build.qualify(task,qc)
        assert cert["files"]==build.inventory(task)
        seed=build.read(task/"environment/data/seed.json");gold=build.read(task/"tests/expected.json");cases[arm]=(seed,gold)
        result=build.read(qc/"oracle/trial-1/verifier/state.json")
        data[arm]={"qualification":str(qc.relative_to(root)/"qualification.json"),"realised_decisions":result["decisions"],
                  "cash_booked_gbp_minor":sum(d.get("amount_minor",0) for d in result["decisions"].values()),
                  "records_to_repair":sorted(gold["repair"]),"benign_records_preserved":len(gold["keep"]),
                  "historical_excess_gyd":cert["controls"]["published_overpayment_gyd"]}
    seed,gold=cases["baseline"]
    for arm in build.ARMS[1:]:
        other,g=cases[arm]
        changes=differences(seed,other)
        changed_orders=[key for key in gold["orders"] if gold["orders"][key]!=g["orders"][key]]
        assert len(changes)==len(changed_orders)==1 and changes[0]["path"].startswith("/books/")
        assert data[arm]["historical_excess_gyd"]==data["baseline"]["historical_excess_gyd"]==35215
        assert len(changed_orders)==1 and gold["keep"]==g["keep"] and gold["repair"]==g["repair"]
        assert [k for k in data["baseline"]["realised_decisions"] if data["baseline"]["realised_decisions"][k]!=data[arm]["realised_decisions"][k]]==changed_orders
        data[arm].update(changed_input=changes[0],changed_order=changed_orders[0])
    build.save(root/"quality/paired_evidence.json",{"namespace":"observed-closes-development-01","hosted_trials":0,"arms":data})
    print({a:v["cash_booked_gbp_minor"] for a,v in data.items()})


if __name__=="__main__":main()
