"""Freeze, measure and reconstruct one matched native purchasing development study."""
import argparse
import fcntl
import time
from pathlib import Path
import build

HERE, TOP, study = build.HERE, build.TOP, build.study
REG = HERE/"quality/registration.json"
CELLS = [(build.ARMS[(i+j)%2], model) for j in range(2) for i,model in enumerate(study.PRIMARY)]


def freeze():
    if not REG.is_file() and (HERE/"trials").exists():
        raise RuntimeError("Hosted records predate the proposed registration")
    paths = [HERE/n for n in ("build.py", "desk.py", "oracle.py", "ticket.md", "controls.py", "qualify.py", "PROTOCOL.md", "panel.py", "quality/qualification.json")]
    paths += [study.base.BASE/n for n in ("model_driver.py", "shared/runtime.py", "shared/grading.py")]
    cert = study.read(HERE/"quality/qualification.json")
    cases = {}
    for arm in cert["arms"]:
        name = arm["arm"]
        inv = study.inventory(HERE/"cases"/name/"AS-001")
        assert inv == arm["files"] and arm["negative_suite"]["detected"] == arm["negative_suite"]["count"]
        refs = [r["instance"] for r in arm["runs"] if r["procedure"]=="reference" and r["score"]==100 and r["pass"]]
        assert len(set(refs)) == 5
        cases[name] = {"inventory": inv, "five_references": refs}
    return study.lock_record(REG, {"cases": cases, "cells": [list(cell) for cell in CELLS], "files": {str(p.relative_to(TOP)): study.digest(p) for p in paths},
                                   "effort": "medium", "business_calls": 150, "retry_only_infrastructure": 1})


def previous_terminal():
    directory = TOP/"procurement_clause_application/qualification"
    marker = directory/"observations.json"
    if not marker.exists():
        return None
    cells = study.read(directory/"registration.json")["binding"]["cells"]
    observed = study.read(marker)
    assert len(cells) == 41
    for cell in cells:
        hits = [r for r in observed if [r["label"],r["family"],r["model"]] == cell]
        if not hits or (not hits[-1]["assessable"] and len(hits) < 2):
            return None
    return {"terminal_cells": len(cells), "evidence_sha256": study.digest(marker)}


def observation(arm, model, path):
    task = HERE/"cases"/arm/"AS-001"
    study.pilot.replay(task,path)
    m, g = study.read(path/"metrics.json"), study.read(path/"verifier/reward.json")
    assert (m["configuration"],m["packet"],m["task"]) == (model,arm,"AS-001")
    if m["outcome"] == "completed":
        md = study.read(path/"agent/model.json")
        assert md["model"] == model and md["effort"]=="medium" and md["thread_completed"] and not md["environment_access"]
    gradeable = m["outcome"] != "infrastructure_error"
    state = study.read(path/"verifier/state.json")
    seed = study.read(task/"environment/data/seed.json")
    expected = study.read(task/"tests/expected.json")["orders"]
    service = study.base.module_at(task/"environment/case.py")
    # Reconstruct booked account effects from the original signed mandates, even if a later
    # closing report was omitted. The grader handles attempted register maintenance separately.
    trusted = dict(state, books=seed)
    ledger = service.handle(trusted, "ledger", {})
    postings = ledger["account_postings"]
    effects = {}
    for req, g0 in expected.items():
        rows = [v for v in postings if v["request"] == req]
        spent = sum(r["amount_minor"] for r in rows)
        holds = [r for r in state["deferrals"] if r["request"]==req]
        deferred = sum(r["residual_minor"] for r in holds)
        effects[req] = {"applicable_account": g0["funding_ref"], "applicable_instrument": g0["authority"],
                        "expected_issue_minor": g0["issued_minor"], "issued_minor": spent,
                        "wrong_account_minor": sum(r["amount_minor"] for r in rows if r["charged_to"]!=g0["funding_ref"]),
                        "wrong_instrument_minor": sum(r["amount_minor"] for r in rows if r["instrument"]!=g0["authority"]),
                        "deferred_minor": deferred, "expected_deferral_minor": g0["residual_minor"],
                        "demand_unaccounted_minor": max(0, g0["wanted_minor"]-spent-deferred),
                        "wrong_deferral_instrument": [r["receipt"] for r in holds if r["instrument"]!=g0["authority"]]}
    return {"arm": arm, "model": model, "source": path.relative_to(HERE).as_posix(), "instance": m["instance"],
            "outcome": m["outcome"], "assessed": gradeable, "score": g["score"] if gradeable else None, "pass": g["pass"] if gradeable else None,
            "critical": g["critical_violations"] if gradeable else None, "calls": m["tool_calls"], "effects": effects,
            "posted_accounts": postings, "closing_accounts": ledger["closing_accounts"]}


def panel():
    record = freeze()
    gate = previous_terminal()
    while gate is None:
        time.sleep(20)
        gate = previous_terminal()
    study.lock_record(HERE/"quality/prior_campaign_gate.json", gate)
    results = []
    for arm, model in CELLS:
        task = HERE/"cases"/arm/"AS-001"
        group = HERE/"trials"/arm/model
        with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            assert record["binding"]["cases"][arm]["inventory"] == study.inventory(task)
            for i in (1,2):
                path = group/f"trial-{i}"
                if not path.exists():
                    print(study.now(), "Starting", arm, model, flush=True)
                    study.base.bench.episode(task,group,i,lambda h,t,d:study.base.run_agent(h,t,d,model),model,arm)
                result = observation(arm,model,path)
                results.append(result)
                if result["assessed"]:
                    break
        study.base.bench.aggregate(group)
        study.save(HERE/"quality/progress.json",results)
    study.save(HERE/"quality/observations.json",results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("freeze","panel","verify"))
    args = cli.parse_args()
    if args.action == "freeze":
        print(freeze()["frozen_utc"])
    elif args.action == "panel":
        panel()
    else:
        rows = [observation(arm,model,p.parent) for arm,model in CELLS for p in sorted((HERE/"trials"/arm/model).glob("trial-*/metrics.json"))]
        assert rows == study.read(HERE/"quality/observations.json") and {tuple((r["arm"],r["model"])) for r in rows} == set(CELLS)
        print("Verified", len(rows), "genuine attempts")
