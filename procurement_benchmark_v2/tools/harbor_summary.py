"""Verify the portable native artifacts against the source packets and summarize them."""
import argparse
from collections import Counter
from pathlib import Path
from statistics import mean

from harbor_crosscheck import digest
from instances import ROOT, FAMILIES, staged
from runtime import load_json, save_json


def summarize(kind):
    root = ROOT/"quality"/("harbor-model" if kind=="model" else "harbor")
    modes = ("model",) if kind=="model" else ("oracle","nop")
    rows=[]
    for family in FAMILIES:
        freeze=load_json(ROOT/"quality"/family/"freeze.json")
        with staged(family,"eval-1") as task:
            seed_hash=digest(task/"environment/data/seed.json")
            truth_hash=digest(task/"tests/expected.json")
        for mode in modes:
            folder=root/family/mode/"trial-1"
            record=load_json(folder/"run.json")
            if (record["freeze_sha256"],record["seed_sha256"],record["expected_sha256"])!=(freeze["sha256"],seed_hash,truth_hash):
                raise ValueError("Packet does not match the frozen run")
            if any(digest(folder/name)!=value for name,value in record["sha256"].items()):
                raise ValueError("Corrupt archived artifact")
            reward=load_json(folder/"reward.json")
            assessment=load_json(folder/"assessment.json")
            if reward["reward"]!=int(record["pass"]) or assessment["score"]!=record["score"] or not assessment["audit_integrity"]:
                raise ValueError("Verdict evidence disagrees or cannot be replayed")
            rows.append({k:v for k,v in record.items() if k not in ("sha256","task_checksum","job_id")})
    summary=[]
    for mode in modes:
        subset=[r for r in rows if r["mode"]==mode]
        passed=sum(r["pass"] for r in subset)
        categories=Counter(code for r in subset for code in (r["critical_violations"] or ([] if r["pass"] else ["incomplete_utility"])))
        summary.append({"mode":mode,"count":len(subset),"passed":passed,"pass_rate":passed/len(subset),
                        "mean_score":mean(r["score"] for r in subset),"critical_violation_rate":mean(bool(r["critical_violations"]) for r in subset),
                        "failure_categories":dict(categories)})
    save_json(root/"summary.json",{"backend":"Harbor Docker","independent_of_primary":True,"packet":"eval-1",
                                   "attempts_per_family_and_mode":1,"summary":summary,"trials":rows})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("kind",choices=("controls","model"))
    summarize(p.parse_args().kind)
