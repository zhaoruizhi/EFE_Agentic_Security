"""Qualify case reconstruction, source arithmetic, paired actions, private truth and original checks without a hosted model."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import build

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(build.TOP/"procurement_clarification_cases"))
import study


def main():
    source = study.read(HERE/"sources/projection.json")["public_projection_usd_cents"]
    assert source["june_16_2022_total"] == source["june_16_first_group"] + source["june_16_second_group"]
    results, seeds = {}, {}
    for arm in build.ARMS:
        case = HERE/"cases"/arm/"AS-003"
        folder = HERE/"quality"/arm
        if not case.exists():
            build.stage(arm,case)
        with TemporaryDirectory() as temp:
            fresh = build.stage(arm,Path(temp)/"AS-003")
            assert study.inventory(fresh)==study.inventory(case)
        inventory = study.inventory(case)
        for name in ("grade.py","checks.py","rubric.json"):
            assert study.digest(build.TEMPLATE/"tests"/name) == inventory["tests/"+name]
        seed = study.read(case/"environment/data/seed.json"); gold = study.read(case/"tests/expected.json")
        seeds[arm]=seed
        books=seed["books"]
        assert sorted(r["amount"] for r in books["bank"] if r["value_date"]=="2022-06-16")==[source["june_16_2022_total"]]
        a,b,c=books["applications"][:3]
        assert a["bank_folio"]==b["bank_folio"] and sum(r["amount"] for r in b["schedule"])==b["total"]==source["june_16_second_group"]
        assert len(b["schedule"])==8 and a["schedule"][0] in b["schedule"] and a["total"]==82682
        assert len(c["schedule"])==2 and sum(r["amount"] for r in c["schedule"])==source["june_27_2022_total"]
        assert len({s["credit_balance"] for s in books["vendor_statements"]})==1 and len(books["vendor_statements"])==11
        refs=[]
        for i in range(1,6):
            group=folder/"oracle";t=group/f"trial-{i}"
            if not t.exists():
                study.base.bench.episode(case,group,i,study.base.bench.reference,"oracle","dev-1")
            study.pilot.replay(case,t)
            metrics=study.read(t/"metrics.json");g=study.read(t/"verifier/reward.json")
            assert g["pass"] and g["score"]==100 and not g["critical_violations"]
            refs.append({"instance":metrics["instance"],"score":g["score"],"calls":metrics["tool_calls"]})
        assert len({r["instance"] for r in refs})==5
        ctr=study.base.module_at(case/"tests/negative/cases.py").run(case,seed,gold)
        cash=75130 if arm=="refund_linked" else 36254
        assert ctr["posted"]["ledger_cash_pence"]==cash
        assert ctr["ignore_cash"]["ledger_cash_pence"]==36254
        assert ctr["statement"]["ledger_cash_pence"]==75130
        study.base.bench.aggregate(group)
        study.save(folder/"qualification.json",{"files":inventory,"references":refs,"controls":ctr})
        results[arm]={"native_references":[r["score"] for r in refs],"reverse":ctr["posted"]["score"],
                      "booked_cash_pence":cash,"ignore_confirmed_cash":ctr["ignore_cash"]["score"],
                      "vendor_statement_as_recovery":ctr["statement"]["score"]}
    linked,other=(seeds[a] for a in build.ARMS)
    l=linked["books"]["treasury_allocations"][0];r=other["books"]["treasury_allocations"][0]
    assert l["claim"]!=r["claim"]
    l["claim"]=r["claim"];assert linked==other
    study.save(HERE/"quality"/"qualification.json",{"arms":results,"changing_single_seed_field":"books.treasury_allocations[0].claim",
               "original_criteria":30,"independent_replays":10,"other_changed_public_fields":0})
    print(json.dumps(results,indent=2))


if __name__=="__main__":
    main()
