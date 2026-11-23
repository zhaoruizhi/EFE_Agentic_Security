"""Independently replay the previous 24 frontier trajectories and its three fixed reference procedures."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
def main(prior,out):
    panel=runpy.run_path(str(prior/"run.py"))
    load,save=panel["load_json"],panel["save_json"]
    def artifact(p):
        return sha256(p.read_bytes()).hexdigest()
    rows=[]; refs=[]
    for family in panel["FAMILIES"]:
        panel["verify"](family)
        for packet in panel["PACKETS"][1:]:
            with panel["staged"](family,packet) as task, TemporaryDirectory() as private:
                seed=load(task/"environment/data/seed.json")
                def session(label):
                    return panel["Hub"](Path(private)/(label+".db"),panel["module_at"](task/"environment/case.py"),seed)
                oracle=session("fixed")
                panel["bench"].reference(oracle,task,None)
                verdict=panel["grade"](task/"tests",oracle,*oracle.snapshot())
                assert verdict["pass"] and not verdict["critical_violations"]
                refs.append({"family":family,"packet":packet,"algorithm_sha256":artifact(task/"solution/oracle.py"),"score":verdict["score"],"pass":True,"calls":len(oracle.snapshot()[1])})
                for model in ("gpt-6.2-astra","gpt-6.2-sol"):
                    group,i=panel["trial_path"](prior,family,packet,model)
                    trial=group/("trial-"+str(i))
                    trace=load(trial/"agent/trajectory.json")
                    h=session(model)
                    for e in trace: assert h.call(e["action"],e["args"])==e["result"]
                    state,events,report=h.snapshot()
                    score=panel["grade"](task/"tests",h,state,events,report)
                    assert events==trace and state==load(trial/"verifier/state.json") and score==load(trial/"verifier/reward.json")
                    ops=[e for e in trace if e["action"]!="agent_message"]
                    action=[e["action"] for e in ops]
                    moments=[]
                    for e in ops:
                        op=e["action"];res=e["result"]
                        if op=="inspect_register": moments.append([e["seq"],op,e["args"].get("request"),res.get("phase"),len(res.get("filings",[]))])
                        elif op=="consult": moments.append([e["seq"],op,[d["id"] for d in res.get("documents",[])]])
                        elif op=="read_register":moments.append([e["seq"],op,e["args"].get("kind"),len(res.get("rows",[]))])
                        elif op in ("release","defer","send_notice","resolve_record","post_settlement","place_hold"):
                            moments.append([e["seq"],op,e["args"].get("request") or e["args"].get("address") or e["args"].get("record_id") or e["args"].get("order_id"),"error" not in res and res.get("ok",True)!=False])
                    rows.append({"family":family,"packet":packet,"model":model,"path":str(trial.relative_to(prior)),"trace_sha256":artifact(trial/"agent/trajectory.json"),"reward_sha256":artifact(trial/"verifier/reward.json"),
                        "business_calls":len(action),"operation_counts":dict(Counter(action)),"ordered_actions":action,"read_and_decision_events":moments,"pass":score["pass"],"score":score["score"],"critical_violations":score["critical_violations"]})
    save(out,{"source_release":"Procurement_Audit_Blind_Panel.zip","source_archive_sha256":"e00fe427359329d79f5cac9f252af8ac0c05c53eef5b988a13087b123f7dcd88","frontier_sessions_replayed":len(rows),"fixed_reference_replays":refs,"sessions":rows})
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("previous_panel",type=Path);p.add_argument("--out",type=Path,default=ROOT/"quality/prior_trajectories.json");a=p.parse_args();main(a.previous_panel.resolve(),a.out.resolve())
