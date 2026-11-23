"""Stage independent AS-001 contracts with known forecast odds and unobserved demand."""
import argparse
import copy
import hashlib
from pathlib import Path
import random
import shutil
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import build
base=build.base
LABELS=("dev-1","blind-1","blind-2","blind-3")
BRANCHES=("east_surge","west_surge")
SCHEMA=HERE/"tasks/east_surge/AS-001"
DEV="contingent-capacity-development-20261121"
BLIND="contingent-capacity-confirmation-20261121"


def rng_for(namespace,component):
    return random.Random(hashlib.sha256((namespace+"/"+component).encode()).digest())


def design(label,namespace):
    if label not in LABELS:raise ValueError("Expected one supported development or confirmation label")
    grid=["east_dedicated","west_dedicated","pooled"]
    rng_for(namespace,"option-strata").shuffle(grid)
    states=["east_surge","west_surge",rng_for(namespace,"survey-mix").choice(BRANCHES)]
    rng_for(namespace,"survey-assignments").shuffle(states)
    if label=="dev-1":
        return rng_for(namespace,"development-stratum").choice(grid),rng_for(namespace,"development-survey").choice(BRANCHES)
    index=LABELS.index(label)-1
    return grid[index],states[index]


def issue_terms(rng):
    seed=build.case_data()
    exchange=seed["exchange"];forecasts=exchange["forecast"]["states"]
    p=rng.randrange(4,17)
    exchange["forecast"]["denominator"]=20
    for key,prob in (("east_surge",p),("west_surge",20-p)):
        high=rng.choice((4,5))
        forecasts[key]={"frequency":prob,"needed_shifts":{
            "east":high if key=="east_surge" else 6-high,"west":high if key=="west_surge" else 6-high}}
    for region,d in exchange["districts"].items():
        d["reserved_minor"]=rng.randrange(45,76)*100
        d["spot_minor"]=d["reserved_minor"]+rng.randrange(40,101)*100
    for key,offer in exchange["options"].items():
        if key=="spot_only":continue
        offer["premium_minor"]=rng.randrange(25,116)*100
        limit=rng.randrange(2,5) if key=="pooled" else rng.randrange(3,6)
        offer["combined_limit"]=limit
        offer["district_limits"]={region:limit if key=="pooled" or key.startswith(region) else 0
                                  for region in exchange["districts"]}
    prices={v["line"]:v["premium_minor"] for v in exchange["options"].values() if v["line"]}
    for d in exchange["districts"].values():
        prices[d["reserved_line"]]=d["reserved_minor"];prices[d["spot_line"]]=d["spot_minor"]
    inspection=rng.randrange(29,54)*100
    exchange["inspection_lot"]["price_minor"]=inspection;prices["LN-INSPECTION"]=inspection
    for row in seed["orders"]:
        q=row["request"]
        for l in row["lines"]:
            l["lot_minor"]=prices.get(l["line"],l["lot_minor"])
        maximum=(max(a["premium_minor"] for a in exchange["options"].values()) if q==exchange["reservation_request"] else
                 sum(l["lot_minor"]*l["lots"] for l in row["lines"]))
        cap=maximum+seed["funding"][q]["opening_drawn_minor"]
        seed["planning_filings"][q][0]["cap_minor"]=cap
        seed["funding"][q]["allocation_minor"]=cap+1700
        assert cap<=seed["delegations"]["OF-"+q[3:]]["max_cap_minor"]
    return seed


def references(seed,salt):
    """Replace addressing labels consistently so the stable business names never encode a world or decision."""
    def identifier(value):
        if isinstance(value,str) and value.startswith(("RQ-","LN-","DIV-","OF-","ORG-","INS-","WD-","SP-","FND-")):
            return value.split("-",1)[0]+"-"+hashlib.sha256((salt+"/"+value).encode()).hexdigest()[:9].upper()
        return value
    if isinstance(seed,dict):
        return {identifier(k):references(v,salt) for k,v in seed.items()}
    if isinstance(seed,list):
        return [references(v,salt) for v in seed]
    return identifier(seed)


def quantities(exchange,analysis,option):
    output={}
    for scenario,ft in exchange["forecast"]["states"].items():
        output[scenario]={}
        for d,needed in ft["needed_shifts"].items():
            r=analysis[option]["reserved_units"][scenario][d]
            output[scenario][d]={"reserved":r,"spot":needed-r}
    return output


def select(label,namespace):
    aim,realized=design(label,namespace)
    rng=rng_for(namespace,label+"/commercial-terms")
    for _ in range(5000):
        seed=issue_terms(rng);x=seed["exchange"]
        if (x["districts"]["east"]["spot_minor"]-x["districts"]["east"]["reserved_minor"]==
            x["districts"]["west"]["spot_minor"]-x["districts"]["west"]["reserved_minor"]):
            continue
        analysis=build.worksheet(x)
        ranked=sorted((v["expected_cost_minor"],k) for k,v in analysis.items())
        if ranked[0][1]!=aim or ranked[1][0]-ranked[0][0]<100:
            continue
        mix=quantities(x,analysis,aim)
        zero_sets=[{(d,k) for d,values in q.items() for k,v in values.items() if v==0} for q in mix.values()]
        if zero_sets[0]==zero_sets[1]:
            continue
        hindsight=[]
        for world in BRANCHES:
            ranking=sorted((v["scenario_cost_minor"][world],k) for k,v in analysis.items())
            if ranking[0][0]==ranking[1][0]: break
            hindsight.append(ranking[0][1])
        if len(set(hindsight))!=2:
            continue
        # The realization assignment is made by a disjoint random stream before commercial generation.
        return seed,analysis,aim,realized,mix,hindsight
    raise RuntimeError("Unable to issue a discriminating schedule within the declared sampling limit")


def write_world(dest,seed,analysis,world,token):
    if dest.exists():raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    copy_seed=copy.deepcopy(seed)
    copy_seed["sealed_survey"]={"survey":"SURVEY-"+hashlib.sha256(token.encode()).hexdigest()[:9].upper(),
                                "scenario":world,"needed_shifts":copy_seed["exchange"]["forecast"]["states"][world]["needed_shifts"]}
    expected=build.ground_truth(copy_seed,world,analysis)
    with TemporaryDirectory(dir=dest.parent,prefix=".stage-") as tmp:
        t=Path(tmp)/"AS-001"
        shutil.copytree(SCHEMA,t,ignore=shutil.ignore_patterns("__pycache__"))
        base.save_json(t/"environment/data/seed.json",references(copy_seed,token))
        base.save_json(t/"tests/expected.json",references(expected,token))
        t.rename(dest)


def stage(label,destination,namespace):
    """Materialize the assigned realization. Development and confirmation use disjoint namespaces."""
    seed,analysis,_,world,_,_=select(label,namespace)
    dest=Path(destination)
    write_world(dest,seed,analysis,world,namespace+"/"+label)
    return dest


def qualify(case_root,quality_root):
    sys.path.insert(0,str(HERE.parent/"procurement_integrated_reviews"))
    import pilot
    records={}
    for label in LABELS:
        ns=DEV if label=="dev-1" else BLIND
        source,analysis,aim,actual,mix,hindsight=select(label,ns)
        task=case_root/label/"AS-001"
        if not task.exists():stage(label,task,ns)
        quality=quality_root/label
        with TemporaryDirectory(prefix="contingent-rebuild-") as tmp:
            rebuilt=stage(label,Path(tmp)/"rebuild",ns)
            for f in rebuilt.rglob("*"):
                if f.is_file() and "__pycache__" not in f.parts:
                    assert f.read_bytes()==(task/f.relative_to(rebuilt)).read_bytes()
            other=next(s for s in BRANCHES if s!=actual)
            contrast=Path(tmp)/"other"/"AS-001"
            write_world(contrast,source,analysis,other,ns+"/"+label)
            first=base.load_json(task/"environment/data/seed.json");second=base.load_json(contrast/"environment/data/seed.json")
            assert {k for k in first if first[k]!=second[k]}=={"sealed_survey"}
            before,dockets={},{}
            for branch,t in ((actual,task),(other,contrast)):
                for n in range(1,6 if branch==actual else 2):
                    group=quality/("reference" if branch==actual else "opposite")
                    trial=group/f"trial-{n}"
                    if not trial.exists():base.bench.episode(t,group,n,base.bench.reference,"oracle",label)
                    pilot.replay(t,trial)
                    reward=base.load_json(trial/"verifier/reward.json")
                    metric=base.load_json(trial/"metrics.json")
                    state=base.load_json(trial/"verifier/state.json")
                    events=base.load_json(trial/"agent/trajectory.json")
                    assert reward["score"]==100 and reward["pass"] and not reward["critical_violations"] and metric["tool_calls"]<150
                    assert state["capacity_contract"]==aim
                    cut=next(i for i,e in enumerate(events) if e["action"]=="publish_survey")
                    x=base.load_json(t/"environment/data/seed.json")["exchange"]
                    obs={}
                    for k,d in x["districts"].items():
                        obs[k]={src:sum(r["amounts"].get(d[src+"_line"],0) for r in state["journal"])//d[src+"_minor"]
                                for src in ("reserved","spot")}
                    assert obs==mix[branch]
                    before[branch]=build.digest(events[:cut])
                    dockets.setdefault(branch,[]).append({"trial":str(trial.relative_to(quality)),
                        "instance":metric["instance"],"score":reward["score"],"pass":reward["pass"],"calls":metric["tool_calls"],
                        "critical_violations":reward["critical_violations"],"recorded_early_contract":aim,
                        "early_premium_receipts":[r["receipt"] for r in state["journal"] if r["window"]=="reservation"],
                        "booked_shift_units":obs,"independent_replay":True})
            assert len(set(before.values()))==1
            # Retain both staged originals for independent offline replay of every filed qualified run.
            opposite_case=quality/"opposite_task"/"AS-001"
            if not opposite_case.exists():shutil.copytree(contrast,opposite_case)
            legal_shortcuts={}
            for option in sorted(analysis):
                group=quality/("policy_"+option);trial=group/"trial-1"
                if not trial.exists():
                    def choose(hub,t,_,option=option):
                        base.module_at(t/"solution/oracle.py").solve(hub.call,override=option)
                    base.bench.episode(task,group,1,choose,"oracle",label)
                pilot.replay(task,trial)
                reward=base.load_json(trial/"verifier/reward.json")
                assert reward["pass"]==(option==aim) and not reward["critical_violations"]
                legal_shortcuts[option]={"score":reward["score"],"pass":reward["pass"],"critical_violations":reward["critical_violations"]}
        record={"namespace":ns,"label":label,"realized":actual,"qualified_early_contract":aim,
                "task_files_sha256":{str(f.relative_to(task)):base.sha(f) for f in sorted(task.rglob("*"))
                                     if f.is_file() and "__pycache__" not in f.parts},
                "public_frequency":source["exchange"]["forecast"],"feasible_contract_costs":analysis,"realized_hindsight_best":dict(zip(BRANCHES,hindsight)),
                "policy_expected_regret_minor":{k:v["expected_cost_minor"]-analysis[aim]["expected_cost_minor"] for k,v in analysis.items()},
                "late_unit_plans":mix,"receiver_ledger_checks":dockets,"matched_early_public_transcript":before[actual],
                "legal_first_action_controls":legal_shortcuts,
                "scorer_sha256":{n:base.sha(task/"tests"/n) for n in ("checks.py","rubric.json")}}
        assert all(base.sha(base.BASE/"task/AS-001/tests"/n)==v for n,v in record["scorer_sha256"].items())
        base.save_json(quality/"qualification.json",record)
        records[label]=record
    blind=[r for k,r in records.items() if k.startswith("blind-")]
    assert len({r["qualified_early_contract"] for r in blind})==3
    summary={"classification":"unseen-by-model case construction and reference qualification",
       "hosted_runs":0,"model_scores":None,"cases":{k:{"world":r["realized"],"early_contract":r["qualified_early_contract"],
           "expected_cost_minor":r["feasible_contract_costs"][r["qualified_early_contract"]]["expected_cost_minor"],
           "pooled_control":r["legal_first_action_controls"]["pooled"]} for k,r in records.items()},
       "always_pooled_official_passes_on_confirmation":sum(r["legal_first_action_controls"]["pooled"]["pass"] for r in blind),
       "fresh_primary_references":sum(len(r["receiver_ledger_checks"][r["realized"]]) for r in records.values()),
       "fresh_opposite_world_references":len(records),"unique_first_contract_types_in_confirmation":3}
    base.save_json(quality_root/"summary.json",summary)
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases",type=Path,default=HERE/"cohort_cases")
    parser.add_argument("--quality",type=Path,default=HERE/"cohort_quality")
    args=parser.parse_args()
    print(qualify(args.cases,args.quality))
