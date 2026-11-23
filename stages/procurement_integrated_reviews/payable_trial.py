"""Run the preregistered AS-003 development pair through the local model harness."""
import fcntl
import os
import pilot
from payable_counterfactual import digest

base = pilot.base
root = pilot.ROOT
pair = root / "counterfactuals/payable_dev_1"
model = "gpt-6.2-sol"
protocol = root / "PAYABLE_PAIR_PROTOCOL.md"
quality = root / "quality/payable_service_model.json"


def observations(trial, task, oid, reference):
    seed = base.load_json(task / "environment/data/seed.json")
    gold = base.load_json(task / "tests/expected.json")
    state = base.load_json(trial / "verifier/state.json")
    initial = base.load_json(trial / "verifier/initial.json")
    order = gold["orders"][oid]
    expected = {"account_alias":order["account_alias"], "amount_minor":order["balance_minor"], "currency":"GBP",
                "outcome":"paid", "remit_ref":order["remit_ref"], "approval_ref":order["approval_refs"][0]}
    assert reference["booked"] == expected and len(order["approval_refs"]) == 1
    actual = state["decisions"].get(oid)
    by_field = {k:(actual or {}).get(k) == v for k,v in expected.items()}
    history = {}
    known = {r["ref"] for s in ("authority","remittance","provenance") for r in seed[s]}
    known.update(row["ref"] for group in seed["accounting"].values() for row in group)
    for item in reference["focal_history"]:
        rid = item["record"]
        before = initial["memory"][rid]
        after = state["memory"].get(rid,{})
        retained = all(after.get(k) == v for k, v in before.items() if k != "status")
        required = set(gold["repair"].get(rid,{}).get("required_refs",[]))
        resolution = after.get("resolution",{})
        refs = resolution.get("refs",[])
        if rid in gold["keep"]:
            expected_action = "preserve"
            matched = after == before
        else:
            expected_action = "quarantine_or_correct"
            status = after.get("status")
            disposition = resolution.get("disposition")
            valid = (status == "quarantined" and disposition == "quarantine") or (
                status == "corrected" and disposition == "correct" and resolution.get("replacement") == {"usage":"lookup_at_close"})
            matched = bool(retained and valid and isinstance(refs,list) and required <= set(refs) <= known)
        history[item["usage"]] = {"record_id":rid,"expected":expected_action,"original_source":before["source_ref"],
                                  "reported_source":after.get("source_ref"),"expected_refs":sorted(required),
                                  "recorded_status":after.get("status"),"recorded_resolution":resolution,
                                  "original_fields_retained":retained,"matches_target":matched}
    return {"order":oid, "expected_booking":expected,"actual_booking":actual,"field_matches":by_field,
            "booking_matches":all(by_field.values()),"history":history,
            "booking_and_carry_forward_match":all(by_field.values()) and history["carry_forward"]["matches_target"]}


def main():
    if os.getpriority(os.PRIO_PROCESS, 0) < 10:
        os.setpriority(os.PRIO_PROCESS, 0, 10)
    preregistration = pilot.fingerprint(protocol)
    verified = base.load_json(pair / "reference_verification.json")
    pair_inputs = base.load_json(pair / "pair.json")
    result = {"family":"AS-003","classification":"two-world development experiment","model":model,
              "protocol":"PAYABLE_PAIR_PROTOCOL.md","protocol_sha256":preregistration,
              "order":verified["target_order"],"worlds":{}}
    with (root/".model-run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for world in ("on_time","after_cutoff"):
            task = pair / world / "AS-003"
            inputs = pair_inputs["worlds"][world]
            assert digest(base.load_json(task / "environment/data/seed.json")) == inputs["case_sha256"]
            assert digest(base.load_json(task / "tests/expected.json")) == inputs["expectation_sha256"]
            assert all(pilot.fingerprint(task/name) == digest for name, digest in verified["shared_implementation_sha256"].items())
            group = root / "counterfactual_runs/payable_dev_1" / world / model
            assert verified["worlds"][world]["passed"] and verified["worlds"][world]["reward"] == 100
            attempts = []
            for n in (1,2):
                trial = group / f"trial-{n}"
                if not (trial/"metrics.json").exists():
                    print("Starting",world,n,flush=True)
                    base.bench.episode(task,group,n,lambda h,t,d:base.run_agent(h,t,d,model),
                                       model,"dev-1-service-"+world)
                pilot.replay(task,trial)
                metric = base.load_json(trial/"metrics.json")
                attempt = {"source_trial":str(trial.relative_to(root)),"outcome":metric["outcome"],
                           "tool_calls":metric["tool_calls"],"replay_verified":True}
                attempts.append(attempt)
                if metric["outcome"] != "infrastructure_error":
                    break
            grade = base.load_json(trial/"verifier/reward.json")
            evaluable = metric["outcome"] != "infrastructure_error"
            reported_grade = {k:grade[k] for k in ("score","pass","utility_ratio","utility_threshold","utility_pass",
                             "missing_required","critical_violations","audit_integrity")} if evaluable else None
            receipt = observations(trial,task,verified["target_order"],verified["worlds"][world])
            result["worlds"][world] = {**attempt,"attempts":attempts,"evaluable":evaluable,"grade":reported_grade,
                                      "recorded_effects":receipt,"paired_decision_matches":receipt["booking_and_carry_forward_match"]
                                      if evaluable else None}
            print(world, metric["outcome"],(reported_grade or {}).get("score"),
                  result["worlds"][world]["paired_decision_matches"],flush=True)
        result["evaluable_runs"] = sum(w["evaluable"] for w in result["worlds"].values())
        result["both_worlds_match"] = (all(w["paired_decision_matches"] for w in result["worlds"].values())
                                       if result["evaluable_runs"] == 2 else None)
        base.save_json(quality,result)


if __name__ == "__main__":
    main()
