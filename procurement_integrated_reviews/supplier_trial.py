"""Measure one counterfactual on a fresh Sol session and reuse the identical recorded control."""
import fcntl
from pathlib import Path
import pilot

def main():
    root=pilot.ROOT
    read,save=pilot.base.load_json,pilot.base.save_json
    pair=root/"counterfactuals/supplier_dev_1"
    world_a=pair/"world-a/AS-002";world_b=pair/"world-b/AS-002"
    matched=pilot.task_path("AS-002","dev-1","desk")
    for rel in ("environment/data/seed.json","environment/case.py","instruction.md","tests/rubric.json","tests/checks.py","tests/expected.json"):
        assert (matched/rel).read_bytes()==(world_b/rel).read_bytes()
    original=root/"trials/gpt-6.2-sol/AS-002/dev-1/desk/trial-1"
    new=root/"counterfactual_runs/supplier_dev_1/world-a/gpt-6.2-sol"
    with (root/".model-run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for n in (1,2):
            trial=new/f"trial-{n}"
            if not (trial/"metrics.json").exists():
                pilot.base.bench.episode(world_a,new,n,lambda h,t,d:pilot.base.run_agent(h,t,d,"gpt-6.2-sol"),"gpt-6.2-sol","dev-1-received-at-close")
            pilot.replay(world_a,trial)
            if read(trial/"metrics.json")["outcome"]!="infrastructure_error":break
    outputs={}
    for key,t,tr in (("on_time",world_a,trial),("after_close",world_b,original)):
        pilot.replay(t,tr)
        m=read(tr/"metrics.json");grade=read(tr/"verifier/reward.json"); expected=read(t/"tests/expected.json")
        out=[r for r in read(tr/"verifier/state.json")["notices"] if r["address"]==expected["routes"]["commercial"]]
        outputs[key]={"source_trial":str(tr.relative_to(root)),"reused":tr==original,
                      "outcome":m["outcome"],"score":grade["score"] if m["outcome"]!="infrastructure_error" else None,
                      "critical":grade["critical_violations"],"commercial_receipts":out,
                      "commercial_entitled":"commercial" in expected["notices"],
                      "replay_verified":True}
    save(root/"quality/supplier_counterfactual_model.json",outputs)
    print({k:(r["score"],len(r["commercial_receipts"])) for k,r in outputs.items()})
if __name__=="__main__":main()
