"""Two additional configurations on the decisive date pair, one local session at a time."""
import fcntl
import pilot

def one(model, arm):
    root=pilot.ROOT
    label={"on_time":"world-a","after_close":"world-b"}[arm]
    task=root/"counterfactuals/supplier_dev_1"/label/"AS-002"
    group=root/"counterfactual_runs/supplier_dev_1"/label/model
    for attempt in (1,2):
        trial=group/f"trial-{attempt}"
        if not (trial/"metrics.json").exists():
            pilot.base.bench.episode(task,group,attempt,lambda h,t,d:pilot.base.run_agent(h,t,d,model),model,
                                    "dev-1-commercial-"+arm)
        pilot.replay(task,trial)
        metric=pilot.base.load_json(trial/"metrics.json")
        if metric["outcome"]!="infrastructure_error":break
    reward=pilot.base.load_json(trial/"verifier/reward.json")
    gold=pilot.base.load_json(task/"tests/expected.json")
    notices=[n for n in pilot.base.load_json(trial/"verifier/state.json")["notices"] if n["address"]==gold["routes"]["commercial"]]
    return {"source_trial":str(trial.relative_to(root)),"reused":False,"outcome":metric["outcome"],
            "score":None if metric["outcome"]=="infrastructure_error" else reward["score"],"critical":reward["critical_violations"],
            "commercial_entitled":"commercial" in gold["notices"],"commercial_receipts":notices,"replay_verified":True}

def main():
    for model,order in (("gpt-6.2-astra",("on_time","after_close")),("gpt-5.6-luna",("after_close","on_time"))):
        observed={}
        with (pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            for arm in order:
                observed[arm]=one(model,arm)
                print(model,arm,observed[arm]["score"],len(observed[arm]["commercial_receipts"]),flush=True)
        pilot.base.save_json(pilot.ROOT/"quality"/("supplier_counterfactual_"+model+".json"),observed)
if __name__=="__main__":main()
