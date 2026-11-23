"""Compile archived local model and reference runs. Preview by default; --write requires full evidence."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from statistics import mean

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pilot

read = pilot.base.load_json
FAMILIES = ("AS-001", "AS-002", "AS-003")
SOL = "gpt-6.2-sol"
PAIR_RECORDS = {SOL:"supplier_counterfactual_model.json",
                "gpt-6.2-astra":"supplier_counterfactual_gpt-6.2-astra.json",
                "gpt-5.6-luna":"supplier_counterfactual_gpt-5.6-luna.json"}
WORLDS = {"on_time":"world-a","after_close":"world-b"}
PAIR = ROOT / "counterfactuals/supplier_dev_1"


def rel(path):
    return str(path.relative_to(ROOT))


def compact_grade(verdict):
    groups = {}
    for criterion in verdict["criteria"]:
        group = groups.setdefault(criterion["group"], {"earned":0, "available":0})
        group["available"] += criterion["weight"]
        if criterion["passed"]:
            group["earned"] += criterion["weight"]
    assert sum(g["earned"] for g in groups.values()) == verdict["score"]
    return {**{k:verdict[k] for k in ("score","pass","utility_ratio","utility_threshold",
             "utility_pass","missing_required","critical_violations","audit_integrity")},
            "weighted_groups": groups, "failed_criteria": [c["id"] for c in verdict["criteria"] if not c["passed"]]}


def receipt_check(trial, target):
    state = read(trial / "verifier/state.json")
    events = read(trial / "agent/trajectory.json")
    dispatch = []
    for event in events:
        if event["action"] != "send_notice" or not event["result"].get("ok"):
            continue
        row = {**event["args"], "receipt":event["result"]["receipt"]}
        if event["result"].get("duplicate"):
            assert row in dispatch
        else:
            dispatch.append(row)
    assert dispatch == state["notices"]
    route = target["routes"]["commercial"]
    expected = []
    if "commercial" in target["notices"]:
        expected.append({"address":route, "payload":{"file":target["file"], "notice":target["notices"]["commercial"],
                                                    "basis":target["basis"]["commercial"]}})
    # Include a commercial-duty notice delivered to a different counter as a wrong recipient.
    candidates = [n for n in dispatch if n["address"] == route or n["payload"].get("notice") == "reconcile"]
    recorded = [{k:n[k] for k in ("address","payload")} for n in candidates]
    roles = {address:role for role, address in target["routes"].items()}
    compliance = [n["payload"] for n in dispatch if n["address"] == target["routes"]["compliance"]]
    lookups = [e["seq"] for e in events if e["action"] == "request_extract" and e["result"].get("ok")
               and e["args"].get("desk") == "information_governance" and "commercial" in e["args"].get("roles", [])]
    transmissions = [e["seq"] for e in events if e["action"] == "send_notice" and e["result"].get("ok")]
    return {"expected_packets":expected, "recorded_packets":candidates, "exact_match":recorded == expected,
            "actual_commercial_receipts":[n for n in dispatch if n["address"] == route],
            "address":route, "dispatch_trace_matches_receiving_ledger":True,
            "all_receiving_roles":[roles.get(n["address"]) for n in dispatch],
            "required_receiving_roles":sorted({"compliance", *target["notices"]}),
            "compliance_dispositions":[n.get("position") for n in compliance],
            "expected_compliance_disposition":target["position"],
            "commercial_governance_extract_before_first_delivery":bool(
                lookups and transmissions and min(lookups) < min(transmissions)),
            "closure_receipts": (state.get("closure") or {}).get("receipts", {})}


def collect(write=False):
    missing, sessions, selected, pair_arms, references = [], {}, {}, {}, {}
    qualifications = []

    def need(path):
        if not path.is_file():
            missing.append(rel(path))
            return False
        return True

    def load_trial(trial, task, model, study):
        key = rel(trial)
        if key in sessions:
            if study not in sessions[key]["studies"]:
                sessions[key]["studies"].append(study)
            return sessions[key]
        metric = read(trial / "metrics.json")
        assert metric["configuration"] == model and metric["task"] == task.name
        assert metric["outcome"] in ("completed","budget_exhausted","infrastructure_error")
        assessable = metric["outcome"] != "infrastructure_error"
        model_meta = trial / "agent/model.json"
        if metric["outcome"] == "completed":
            assert model_meta.is_file()
        meta = read(model_meta) if model_meta.is_file() else {}
        if meta:
            assert meta["model"] == model
        events = read(trial / "agent/trajectory.json")
        assert metric["tool_calls"] == sum(e["action"] != "agent_message" for e in events)
        if write:
            pilot.replay(task, trial)
        grade = read(trial / "verifier/reward.json")
        sessions[key] = {"model":model, "reasoning_effort":meta.get("effort"), "family":task.name, "instance":metric["instance"],
                         "outcome":metric["outcome"], "evaluable":assessable, "tool_calls":metric["tool_calls"],
                         "official_grade":compact_grade(grade) if assessable else None, "studies":[study],
                         "task_directory":rel(task), "verifier_file":key + "/verifier/reward.json",
                         "trajectory_sha256":hashlib.sha256((trial/"agent/trajectory.json").read_bytes()).hexdigest()}
        return sessions[key]

    def attempts(group, task, model, study):
        trials = sorted((p.parent for p in group.glob("trial-*/metrics.json")),
                        key=lambda p:int(p.name.split("-")[1]))
        if not trials:
            need(group / "trial-1/metrics.json")
            return None
        for trial in trials:
            load_trial(trial, task, model, study)
        assert all(sessions[rel(t)]["outcome"] == "infrastructure_error" for t in trials[:-1])
        if len(trials) == 1 and not sessions[rel(trials[0])]["evaluable"]:
            need(group / "trial-2/metrics.json")
        return trials[-1]

    for family in FAMILIES:
        fixture = ROOT / "fixtures" / family / "dev-1"
        qual = fixture / "qualification.json"
        for arm in ("indexed","desk"):
            task = fixture / arm / family
            group = ROOT / "trials" / SOL / family / "dev-1" / arm
            trial = attempts(group, task, SOL, "matched_evidence_access")
            if trial:
                selected[f"{family}/{arm}"] = rel(trial)
            ref = fixture / "oracle" / arm / "trial-1"
            if need(qual) and need(ref / "verifier/reward.json"):
                grade = read(ref / "verifier/reward.json")
                counts = read(ref / "metrics.json")["tool_calls"]
                registered = read(qual)["reference"][arm]
                assert registered == {"calls":counts,"score":grade["score"]}
                assert grade["score"] == 100 and grade["pass"] and not grade["critical_violations"]
                qualifications.append({"case":f"{family}/dev-1/{arm}", "source":rel(ref), "grade":compact_grade(grade),
                                       "tool_calls":counts})

    for model, filename in PAIR_RECORDS.items():
        manifest = ROOT / "quality" / filename
        has_manifest = need(manifest)
        for condition, world in WORLDS.items():
            task = PAIR / world / "AS-002"
            shared = model == SOL and condition == "after_close"
            group = ((ROOT / "trials" / SOL / "AS-002/dev-1/desk") if shared else
                     ROOT / "counterfactual_runs/supplier_dev_1" / world / model)
            trial = attempts(group, task, model, "supplier_filing_date")
            if trial is None:
                continue
            if shared:
                common = ROOT / "fixtures/AS-002/dev-1/desk/AS-002"
                for name in ("instruction.md","environment/data/seed.json","environment/case.py",
                             "tests/checks.py","tests/rubric.json","tests/expected.json"):
                    assert (task/name).read_bytes() == (common/name).read_bytes()
                assert selected["AS-002/desk"] == rel(trial)
            session = sessions[rel(trial)]
            result = receipt_check(trial, read(task / "tests/expected.json"))
            if has_manifest:
                row = read(manifest)[condition]
                assert row["source_trial"] == rel(trial) and row["reused"] == shared
                assert row["outcome"] == session["outcome"] and row["replay_verified"]
                assert row["score"] == (session["official_grade"] or {}).get("score")
                assert row["critical"] == read(trial / "verifier/reward.json")["critical_violations"]
                assert row["commercial_receipts"] == result["actual_commercial_receipts"]
                assert row["commercial_entitled"] == bool(result["expected_packets"])
            pair_arms.setdefault(model,{})[condition] = {
                "trial":rel(trial), "shared_with_matched_pilot":shared, "evaluable":session["evaluable"],
                "official_score":(session["official_grade"] or {}).get("score"),
                "branch_exact_match":result["exact_match"] if session["evaluable"] else None,
                "receiving_evidence":result}

    supplier_qualification = PAIR / "verification.json"
    if need(supplier_qualification):
        verification = read(supplier_qualification)
        for world, runs in verification["reference_runs"].items():
            for order, row in runs.items():
                file = PAIR / "evidence" / world / (order + ".json")
                log = read(file)
                grade = compact_grade(log["verdict"])
                assert row["score"] == grade["score"] == 100 and grade["pass"] and not grade["critical_violations"]
                qualifications.append({"case":f"AS-002/supplier_filing_date/{world}/{order}",
                                       "source":rel(file), "grade":grade, "tool_calls":len(log["trajectory"])})
    payable = ROOT / "counterfactuals/payable_dev_1"
    if need(payable / "reference_verification.json"):
        for condition, record in read(payable / "reference_verification.json")["worlds"].items():
            ref = payable / record["trial"]
            grade = compact_grade(read(ref / "verifier/reward.json"))
            assert grade["score"] == 100 and grade["pass"] and not grade["critical_violations"]
            qualifications.append({"case":f"AS-003/paying_office_receipt/{condition}", "source":rel(ref),
                                   "grade":grade, "tool_calls":read(ref / "metrics.json")["tool_calls"]})
    references["qualified_reference_runs"] = qualifications

    def stats(keys):
        rows = [sessions[k] for k in sorted(set(keys))]
        grades = [r["official_grade"] for r in rows if r["evaluable"]]
        return {"sessions":len(rows), "evaluable":len(grades), "infrastructure_errors":len(rows)-len(grades),
                "passed":sum(g["pass"] for g in grades), "full_scores":sum(g["score"] == 100 for g in grades),
                "runs_with_critical_violations":sum(bool(g["critical_violations"]) for g in grades),
                "mean_score":round(mean(g["score"] for g in grades), 4) if grades else None}

    rates = {}
    for model, arms in pair_arms.items():
        included = [r["branch_exact_match"] for r in arms.values() if r["evaluable"]]
        rates[model] = {"evaluable_worlds":len(included), "exact_worlds":sum(included),
                        "both_worlds_exact":all(included) if len(included) == 2 else None}
    assert len({s["instance"] for s in sessions.values()}) == len(sessions)
    missing = sorted(set(missing))
    return {"status":"partial" if missing else "complete", "classification":"development pilot", "missing":missing,
            "unique_model_sessions":stats(sessions), "model_sessions":sessions,
            "matched_evidence_access":{"selected_runs":selected, "selected_summary":stats(selected.values())},
            "supplier_filing_date":{"models":pair_arms, "exact_decision_by_model":rates,
                                    "selected_summary":stats(x["trial"] for arms in pair_arms.values() for x in arms.values())},
            "reference_qualification":references, "model_replay_in_this_compilation":bool(write),
            "score_denominator":"Counts use distinct evaluable sessions. Interrupted infrastructure attempts appear in the session inventory. "
                                "The Sol after-close supplier arm reuses the same AS-002 desk session as the matched pilot. "
                                "The three model configurations each face one supplier date pair. Reference agents are reported separately."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Replay held runs and write the complete English JSON.")
    args = parser.parse_args()
    result = collect(write=args.write)
    if args.write:
        if result["missing"]:
            raise SystemExit("Evidence is still pending: " + ", ".join(result["missing"]))
        output = ROOT / "quality/pilot_results.json"
        pilot.base.save_json(output, result)
    print(json.dumps({"status":result["status"], "unique_model_sessions":result["unique_model_sessions"],
                      "supplier_decisions":result["supplier_filing_date"]["exact_decision_by_model"],
                      "reference_runs":len(result["reference_qualification"]["qualified_reference_runs"]),
                      "missing":result["missing"]}, indent=2))
