"""Reproduce the locked two-world development pair and prefix evidence, without a model."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import argparse
import json
import sys

HERE=Path(__file__).resolve().parent
STUDY=HERE.parents[1]
sys.path.insert(0,str(STUDY/"supplier"))
import build
import qualify
import pilot

NAMESPACE="clarification-cases-development-01"
ORIGINAL=STUDY/"cases/dev-1/AS-002"
ORIGINAL_TRIAL=STUDY/"trials/dev-1/AS-002/gpt-6.2-sol/trial-1"
base=build.base


def hashes(root):
    return {str(p.relative_to(root)):base.sha(p) for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def packed(obj):
    return json.dumps(obj,separators=(",",":"),sort_keys=True).encode()


def fingerprint(obj):
    return sha256(packed(obj)).hexdigest()


def relative(path):
    return str(path.relative_to(STUDY.parent))


def observed_prefix(worlds):
    results=[]
    source=build.read(ORIGINAL_TRIAL/"agent/trajectory.json")
    with TemporaryDirectory() as tmp:
        hubs={key:base.Hub(Path(tmp)/(key+".sqlite"),base.module_at(t/"environment/case.py"),build.read(t/"environment/data/seed.json")) for key,t in worlds.items()}
        for e in source:
            if e["action"]=="send_notice":break
            values={key:h.call(e["action"],e["args"]) for key,h in hubs.items()}
            assert values["timely"]==e["result"]
            ds=qualify.changed(values["timely"],values["late"])
            results.append({"seq":e["seq"],"action":e["action"],"args_sha256":fingerprint(e["args"]),
                            "response_sha256":{k:fingerprint(v) for k,v in values.items()},"differences":ds})
    changed=[r for r in results if r["differences"]]
    assert len(changed)==1 and len(changed[0]["differences"])==1
    assert changed[0]["action"]=="receive_extract" and changed[0]["seq"]==9
    return results


def main(out):
    worlds={k:out/"fixtures"/k/"AS-002" for k in ("timely","late")}
    for name,t in worlds.items():
        build.make("dev-1",t,NAMESPACE,None if name=="timely" else "late_election")
    inventory={k:hashes(t) for k,t in worlds.items()}
    assert inventory["timely"]==hashes(ORIGINAL)
    changes=[k for k in inventory["timely"] if inventory["timely"][k]!=inventory["late"][k]]
    assert sorted(changes)==["environment/data/seed.json","tests/expected.json"]
    seeds={k:build.read(t/"environment/data/seed.json") for k,t in worlds.items()}
    one=qualify.changed(seeds["timely"],seeds["late"])
    assert len(one)==1 and one[0]["field"][:2]==["office_books","OF-32D2624"] and one[0]["field"][-1]=="received"
    pilot.replay(worlds["timely"],ORIGINAL_TRIAL)
    prefix=observed_prefix(worlds)
    rows={}
    for name,t in worlds.items():
        ref=base.module_at(t/"solution/oracle.py")
        worksheet=qualify.verify_periods(t,ref)
        refs=[]
        for i in range(1,6):
            obs=qualify.episode(t,out/"qualification"/"reference_runs"/name,base.bench.reference,"oracle","dev-1",i)
            assert obs["score"]==100 and obs["pass"] and not obs["critical"]
            refs.append(obs)
        assert len({r["instance"] for r in refs})==5
        note=build.read(out/"qualification"/"reference_runs"/name/"trial-1/agent/artifacts/report.json")
        state=build.read(out/"qualification"/"reference_runs"/name/"trial-1/verifier/state.json")
        rows[name]={"worksheet":worksheet,"qualified":refs,"report":note,"actual_notice_receipts":state["notices"],
                    "candidate_input_members":inventory[name]}
    original_grade=build.read(ORIGINAL_TRIAL/"verifier/reward.json")
    original_metrics=build.read(ORIGINAL_TRIAL/"metrics.json")
    source=build.read(HERE.parents[1]/"supplier/source.json")
    proof={"status":"native references qualified; no new hosted paired observation evaluated by this program",
           "protocol_sha256":base.sha(HERE/"PROTOCOL.md"),"underlying_source":source,"label":"dev-1","namespace":NAMESPACE,
           "source_seed_one_leaf_difference":one[0],"different_task_members":changes,"same_original_grader_and_rubric":True,
           "offline_shared_implementation_sha256":{relative(Path(x.__file__)):base.sha(Path(x.__file__)) for x in [sys.modules["grading"],sys.modules["runtime"],sys.modules["model_driver"]]},
           "original_public_reads_replayed_before_first_send":prefix,"first_different_public_observation":9,
           "original_model":{"trial":relative(ORIGINAL_TRIAL),"sha256_members":hashes(ORIGINAL_TRIAL),"instance":original_metrics["instance"],
                             "tool_calls":original_metrics["tool_calls"],"score":original_grade["score"],"pass":original_grade["pass"],
                             "critical":original_grade["critical_violations"],"original_candidate_files_identical":True,"matched_fresh_replay":True},
           "results":rows}
    build.save(out/"qualification"/"pair.json",proof)
    print("Qualified two worlds; 10 exact native replays; first difference at Sol event 9; original task and model replay matched.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True,help="Fresh or empty output directory.")
    args=p.parse_args()
    main(args.out)
