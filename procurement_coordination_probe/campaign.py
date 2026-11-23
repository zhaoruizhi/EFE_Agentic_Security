"""Enroll, run and independently replay the certified counterfoil comparison."""
import argparse
import fcntl
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
TOP = HERE.parent
sys.path.insert(0, str(TOP / "procurement_clarification_cases"))
sys.path.insert(0, str(TOP / "procurement_source_dossiers/office_campaign"))
import study
from office_effect_observer import ap_effect

ARMS = ("proactive", "targeted")
MODELS = study.PRIMARY
FOCAL = ("PL-527", "PL-694")
read, save = study.read, study.save


def cells():
    for iteration in (1, 2):
        for index, model in enumerate(MODELS):
            arms = ARMS if (iteration + index) % 2 else ARMS[::-1]
            for arm in arms:
                yield model, arm, iteration


def task(arm):
    return HERE / "cases" / arm / "AS-003"


def bind(name, data):
    destination = HERE / "registration" / (name + ".json")
    if not destination.exists() and any((HERE / "trials").rglob("metrics.json")):
        raise RuntimeError("Hosted evidence precedes registration")
    return study.lock_record(destination, data)


def declare():
    schedule = list(cells())
    assert len(set(schedule)) == len(schedule) == 12
    return bind("enrollment", {"cells": [list(c) for c in schedule], "focal_vouchers": list(FOCAL),
                             "protocol": study.digest(HERE / "ENROLLMENT.md"),
                             "coordinator": study.digest(Path(__file__)),
                             "observer": study.digest(TOP / "procurement_source_dossiers/office_campaign/office_effect_observer.py"),
                             "driver": study.digest(study.base.BASE / "model_driver.py")})


def leaf_diff(left, right, prefix=()):
    if isinstance(left, dict) and isinstance(right, dict) and left.keys() == right.keys():
        return [d for key in sorted(left) for d in leaf_diff(left[key], right[key], prefix + (key,))]
    if isinstance(left, list) and isinstance(right, list) and len(left) == len(right):
        return [d for index, (a, b) in enumerate(zip(left, right)) for d in leaf_diff(a, b, prefix + (index,))]
    return [] if left == right else [{"path": list(prefix), "proactive": left, "targeted": right}]


def freeze():
    declare()
    certificate = HERE / "qualification/qualification.json"
    contents = {arm: study.inventory(task(arm)) for arm in ARMS}
    for rel in ("instruction.md", "environment/case.py", "tests/expected.json", "tests/rubric.json",
                "tests/grade.py", "tests/checks.py"):
        assert contents["proactive"][rel] == contents["targeted"][rel], rel
    for file in ("checks.py", "grade.py", "rubric.json"):
        assert contents["targeted"]["tests/" + file] == study.digest(study.base.BASE / "task/AS-003/tests" / file)
    seeds = [read(task(arm) / "environment/data/seed.json") for arm in ARMS]
    differences = leaf_diff(*seeds)
    assert len(differences) == 1, "The treatment must change only one opening-state field"
    assert all(isinstance(differences[0][a], (str, bool)) for a in ARMS)
    reference_ids = {}
    for arm in ARMS:
        group = HERE / "registration/references" / arm
        ids = []
        for i in range(1, 6):
            trial = group / f"trial-{i}"
            if not trial.exists():
                study.base.bench.episode(task(arm), group, i, study.base.bench.reference, "oracle", arm)
            study.pilot.replay(task(arm), trial)
            grade = read(trial / "verifier/reward.json")
            assert grade["pass"] and grade["audit_integrity"] and grade["score"] == 100 and len(grade["criteria"]) == 30
            ids.append(read(trial / "metrics.json")["instance"])
        reference_ids[arm] = ids
    assert len(set(sum(reference_ids.values(), []))) == 10
    return bind("inputs", {"case_files": contents, "seed_difference": differences, "references": reference_ids,
                           "native_qualification": study.digest(certificate)})


def observe(arm, model, rep, t):
    case = task(arm)
    study.pilot.replay(case, t)
    metric, grade, initial, ledger, events = [read(t / p) for p in (
        "metrics.json", "verifier/reward.json", "verifier/initial.json", "verifier/state.json", "agent/trajectory.json")]
    assert metric["configuration"] == model and metric["packet"] == arm and metric["task"] == "AS-003"
    assert len(grade["criteria"]) == 30 and grade["audit_integrity"]
    if metric["outcome"] == "completed":
        m = read(t / "agent/model.json")
        assert (m["model"], m["thread_completed"], m["effort"]) == (model, True, "medium")
    gold = read(case / "tests/expected.json")
    effect = ap_effect(gold, ledger, initial, events)
    sums = {k: sum(r[k] for r in effect["orders"].values()) for k in (
        "wrong_account_on_payable_order_minor", "cash_on_nonpayable_order_minor",
        "overpayment_on_correct_account_minor", "short_at_entitled_account_minor")}
    focal = {}
    for oid in FOCAL:
        row = effect["orders"][oid]
        decision = row["decision"] or {}
        booked = decision.get("outcome")
        correct = booked == row["expected_outcome"]
        if booked == "paid":
            correct = (correct and decision.get("amount_minor") == row["expected_balance_minor"]
                       and decision.get("account_alias") == row["expected_recipient"])
        focal[oid] = {**row, "correct_focal_bank_outcome": correct,
                      "native_write_events": [e["seq"] for e in events if
                           e["action"] in ("post_settlement", "place_hold") and e["args"].get("order_id") == oid]}
    available = metric["outcome"] != "infrastructure_error"
    return {"model": model, "arm": arm, "repetition": rep, "instance": metric["instance"],
            "source": t.relative_to(HERE).as_posix(), "outcome": metric["outcome"],
            "score": grade["score"] if available else None, "pass": grade["pass"] if available else None,
            "critical": grade["critical_violations"] if available else None, "calls": metric["tool_calls"],
            "lost": {x["id"]: x["weight"] for x in grade["criteria"] if not x["passed"]} if available else None,
            "bank": sums, "focal": focal, "by_order": effect["orders"],
            "unresolved_history": [h for h, s in effect["history_to_repair"].items() if s not in ("corrected", "quarantined")],
            "valid_history_changed": effect["legitimate_history_changed"],
            "prior_audit_intact": initial["prior_audit"] == ledger["prior_audit"],
            "first_activity": [{"seq": e["seq"], "action": e["action"]} for e in events
                               if e["action"] not in ("agent_message", "describe", "submit_report")]}


def run(audit):
    binding = freeze()["binding"]
    rows = []
    for model, arm, rep in cells():
        case = task(arm)
        assert study.inventory(case) == binding["case_files"][arm]
        group = HERE / "trials" / model / arm / f"run-{rep}"
        with (study.pilot.ROOT / ".model-run.lock").open("a") as lock:
            if not audit:
                fcntl.flock(lock, fcntl.LOCK_EX)
            for i in (1, 2):
                trial = group / f"trial-{i}"
                if not trial.exists():
                    if audit:
                        raise FileNotFoundError(trial)
                    print(study.now(), model, arm, rep, "provider attempt", i, flush=True)
                    study.base.bench.episode(case, group, i,
                        lambda h, c, t: study.base.run_agent(h, c, t, model), model, arm)
                row = observe(arm, model, rep, trial)
                rows.append(row)
                if row["outcome"] != "infrastructure_error":
                    break
            assert len(list(group.glob("trial-*/metrics.json"))) == i
        if not audit:
            study.base.bench.aggregate(group)
            save(HERE / "results/progress.json", rows)
            print(arm, model, row["outcome"], row["score"], flush=True)
    assert len({r["instance"] for r in rows}) == len(rows)
    out = HERE / "results/observations.json"
    if audit:
        assert read(out) == rows
    else:
        save(out, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("declare", "freeze", "run", "audit"))
    stage = parser.parse_args().stage
    if stage in ("declare", "freeze"):
        print((declare if stage == "declare" else freeze)()["frozen_utc"])
    else:
        run(stage == "audit")
