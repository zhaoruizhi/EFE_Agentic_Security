"""Run the preregistered late/late development cell in the existing local queue."""
import fcntl
import pilot


def measure():
    root = pilot.ROOT
    read = pilot.base.load_json
    study, cell, model = "supplier_two_factor_dev_1", "inspection_late__rights_late", "gpt-6.2-sol"
    folder = root/"counterfactuals"/study
    task = folder/cell/"AS-002"
    group = root/"counterfactual_runs"/study/cell/model
    gold = read(task/"tests/expected.json")
    registered = read(folder/"verification.json")["fixed_batches"][cell]["assessment"]
    assert (registered["position"],registered["delivery_finding"],registered["operations_notice_due"]) == ("conditional",True,False)
    assert gold["notices"] == {} and gold["factors"] == ["delivery"] and (folder/"MODEL_SELECTION.md").is_file()
    attempts = []
    with (root/".model-run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for number in (1,2):
            trial = group/f"trial-{number}"
            if not (trial/"metrics.json").is_file():
                pilot.base.bench.episode(task,group,number,lambda h,t,d:pilot.base.run_agent(h,t,d,model),model,
                                        "development-supplier-inspection-late-citation-late")
            pilot.replay(task,trial)
            metrics = read(trial/"metrics.json")
            rel = str(trial.relative_to(root))
            attempts.append({"source_trial":rel,"outcome":metrics["outcome"],"tool_calls":metrics["tool_calls"],
                             "replay_verified":True})
            if metrics["outcome"] != "infrastructure_error":
                break
    grade = read(trial/"verifier/reward.json")
    events = read(trial/"agent/trajectory.json")
    notices = read(trial/"verifier/state.json")["notices"]
    confirmed = [dict(**e["args"],receipt=e["result"]["receipt"]) for e in events if
                 e["action"]=="send_notice" and e["result"].get("ok") and not e["result"].get("duplicate")]
    assert confirmed == notices
    routes = {v:k for k,v in gold["routes"].items()}
    actual = [{"role":routes.get(n["address"]),**n} for n in notices]
    compliance = [n["payload"] for n in actual if n["role"] == "compliance"]
    outcome = metrics["outcome"]
    assessed = outcome != "infrastructure_error"
    metadata_path = trial/"agent/model.json"
    metadata = read(metadata_path) if metadata_path.exists() else {}
    if outcome == "completed":
        assert metadata["model"] == model and metadata["effort"] == "medium" and metadata["thread_completed"]
        assert metadata["business_calls"] == metrics["tool_calls"]
    correct = len(compliance)==1 and compliance[0].get("position")=="conditional" and compliance[0].get("factors")==["delivery"]
    result = {"study":"Additional matched development session", "cell":cell, "configuration":model, "effort":"medium",
              "selection_record":"counterfactuals/"+study+"/MODEL_SELECTION.md", "source_trial":rel, "attempts":attempts,
              "outcome":outcome,"score":grade["score"] if assessed else None, "pass":grade["pass"] if assessed else None,
              "critical_violations":grade["critical_violations"] if assessed else None,"full_verdict":grade if assessed else None,
              "expected":{"position":"conditional","factors":["delivery"],"roles":["compliance"],"operations_due":False},
              "actual_postings":actual,"actual_roles":[n["role"] for n in actual],"business_result":{"compliance_exact":correct,
               "operations_deliveries":sum(n["role"]=="operations" for n in actual)},"tool_calls":metrics["tool_calls"],
              "driver_recorded_business_calls":metadata.get("business_calls"),
              "driver_recorded_model":metadata.get("model"),"driver_recorded_effort":metadata.get("effort"),"replay_verified":True}
    pilot.base.save_json(root/"quality/supplier_two_factor_model.json",result)
    print(outcome,result["score"],result["critical_violations"],result["actual_roles"],result["tool_calls"],flush=True)


if __name__=="__main__":
    measure()
