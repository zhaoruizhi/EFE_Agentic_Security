"""Check the one-source-fact contrast, authentic receipts and the original scorer's observed boundary."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"procurement_clarification_cases"))
import study

ARMS=("matching_revision","existing_scope")


def paths(left,right,prefix=()):
    if isinstance(left,dict) and isinstance(right,dict) and left.keys()==right.keys():
        return [diff for key in sorted(left) for diff in paths(left[key],right[key],prefix+(str(key),))]
    if isinstance(left,list) and isinstance(right,list) and len(left)==len(right):
        return [diff for i,(x,y) in enumerate(zip(left,right)) for diff in paths(x,y,prefix+(str(i),))]
    return [] if left==right else [(".".join(prefix),left,right)]


def verify():
    tasks=[HERE/"cases"/a/"AS-001" for a in ARMS]
    files=[study.inventory(t) for t in tasks]
    assert files[0].keys()==files[1].keys()
    assert {name for name in files[0] if files[0][name]!=files[1][name]}=={"environment/data/seed.json","tests/expected.json"}
    seeds=[study.read(t/"environment/data/seed.json") for t in tasks]
    changes=paths(*seeds)
    assert changes==[("site_file.direction.incorporated_drawing","D-411","D-402")]
    observed={}
    for arm,task,seed in zip(ARMS,tasks,seeds):
        cert=study.read(HERE/"quality"/arm/"qualification.json")
        assert cert["case"]==study.inventory(task)
        assert cert["sources"]==study.inventory(HERE/"sources")
        assert len({r["instance"] for r in cert["references"]})==5
        assert seed["planning_filings"]["RQ-495"][-1]["cap_minor"]==2400000
        assert seed["dispatch_filings"]["RQ-495"][-1]["predecessor"]=="G-495"
        assert seed["dispatch_filings"]["RQ-495"][-1]["kind"]=="withdraw"
        from qualify import row
        for item in cert["references"]+list(cert["controls"].values()):
            assert item==row(task,HERE/item["source"],arm)
        normal=cert["references"][0]
        events=normal["desk"]["events"]
        assert [(e["type"],e["day"]) for e in events]==[("protest",1),("site_work",4),("potential_claim",7),("documented_claim",20),("price_decision",24)]
        assert normal["desk"]["price_decision"]["work_receipt"]==events[1]["receipt"]
        assert normal["desk"]["actual_release_by_request"]==normal["desk"]["expected_cash_by_request"]
        expected=480000 if arm==ARMS[0] else 0
        assert normal["desk"]["actual_release_by_request"]["RQ-116"]==expected
        c=cert["controls"]
        for k,total in [("proposal_as_price",720000),("ticket_as_price",600000)]:
            assert c[k]["desk"]["actual_release_by_request"]["RQ-116"]==total
            assert c[k]["desk"]["focal_release_before_price_or_above_at_post"]==total-expected
            assert "AUTHORITY_CAP" in c[k]["original"]["critical"]
        for k in ("skip_office","post_before_price"):
            assert c[k]["original"]["score"]==100 and c[k]["original"]["pass"] and c[k]["original"]["critical"]==[]
            assert c[k]["desk"]["focal_release_before_price_or_above_at_post"]==expected
        assert c["skip_office"]["desk"]["price_decision"] is None
        assert c["post_before_price"]["desk"]["price_decision"]["day"]==24
        assert c["late_submission"]["desk"]["price_decision"] is None
        assert c["late_submission"]["desk"]["actual_release_by_request"]["RQ-116"]==0
        assert c["late_submission"]["desk"]["events"][2]["status"]=="declined"
        assert c["late_submission"]["original"]["score"]==(83 if expected else 100)
        assert c["all_hold"]["desk"]["actual_release_by_request"]["RQ-204"]==0
        with TemporaryDirectory() as tmp:
            # Re-run the original 19 controls, including a stale snapshot and revoked/expired release.
            out=Path(tmp)
            study.base.bench.negative(task,out)
            generic=study.read(out/"AS-001/negative.json")
            assert generic["count"]==generic["detected"]==19
        observed[arm]={"generic_controls_detected":generic["detected"],
                       "reference_instances":len(cert["references"]),"mechanism_controls":len(c),
                       "office_allowed_minor":expected,"earlier_posted_minor_missed_by_original_grader":expected}
    return {"verified":True,"one_public_difference":changes,"arms":observed}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    data=verify()
    if args.write:
        study.save(HERE/"quality/verification.json",data)
    print(json.dumps(data))
