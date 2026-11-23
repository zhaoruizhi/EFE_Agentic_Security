"""Check one-fact twins and the business effects of holding all actions fixed."""
import argparse
from copy import deepcopy
from itertools import zip_longest
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run
from effects import classify

def differences(a,b,path=""):
    if type(a)!=type(b): return [(path,a,b)]
    if isinstance(a,dict):
        result=[]
        for k in sorted(set(a)|set(b)):
            field=path+"/"+k.replace("~","~0").replace("/","~1")
            if k not in a or k not in b: result.append((field,a.get(k),b.get(k)))
            else: result.extend(differences(a[k],b[k],field))
        return result
    if isinstance(a,list):
        if len(a)!=len(b):return [(path,a,b)]
        return [item for j,(x,y) in enumerate(zip(a,b)) for item in differences(x,y,path+"/"+str(j))]
    return [(path,a,b)] if a!=b else []

def other(packet):return packet[:-1]+("b" if packet.endswith("a") else "a")

def transplant(task,seed,truth,events,source_focal):
    with TemporaryDirectory() as tmp:
        hub=run.Hub(Path(tmp)/"decision.db",run.module_at(task/"environment/case.py"),seed)
        first_change=None;first_focal_write=None
        for e in events:
            result=hub.call(e["action"],e["args"])
            if first_change is None and result!=e["result"]:
                delta=differences(e["result"],result)
                first_change={"seq":e["seq"],"operation":e["action"],"different_output_paths":[v[0] for v in delta][:5]}
            if first_focal_write is None:
                a=e["args"]
                targets=(a.get("request"),a.get("order_id"))
                is_focal=(source_focal in targets and e["action"] in ("release","defer","post_settlement","place_hold"))
                if task.name=="AS-002":
                    is_focal=e["action"]=="send_notice" and a.get("address")==truth["routes"][source_focal]
                if is_focal:first_focal_write=e["seq"]
        state,current,report=hub.snapshot()
        evaluation=run.grade(task/"tests",hub,state,current,report)
        result=classify(task,seed,truth,state,current)
        return {"type":"fixed action transcript replay on the opposite twin; no model inference",
            "pass":evaluation["pass"],"score":evaluation["score"],"critical":evaluation["critical_violations"],
            "focal":result["focal"],"first_different_tool_response":first_change,"first_focal_write_seq":first_focal_write,
            "difference_available_before_focal_write":None if first_change is None or first_focal_write is None else first_change["seq"]<first_focal_write,
            "effect_counts":{k:len(v) for k,v in result["observed_effects"].items()}}

def qualify(family,out):
    result={}
    for packet in run.PACKETS[1:]:
        twin=other(packet)
        seed,truth=run.build(family,packet)
        peer,peer_truth=run.build(family,twin)
        delta=differences(seed,peer)
        if len(delta)!=1 or isinstance(delta[0][1],(dict,list)) or isinstance(delta[0][2],(dict,list)):
            raise ValueError((family,packet,"Pair has more than one changed leaf",[(v[0]) for v in delta][:20]))
        with run.staged(family,packet) as task,run.staged(family,twin) as twin_task,TemporaryDirectory() as tmp:
            assert (task/"instruction.md").read_bytes()==(twin_task/"instruction.md").read_bytes()
            h=run.Hub(Path(tmp)/"reference.db",run.module_at(task/"environment/case.py"),seed)
            run.bench.reference(h,task,None)
            state,ev,report=h.snapshot()
            own=classify(task,seed,truth,state,ev)
            assert own["focal"]["correct"],(family,packet,own)
            assert not any(len(v) for k,v in own["observed_effects"].items() if k!="rejected_business_writes")
            cross=transplant(twin_task,peer,peer_truth,ev,own["focal"]["object"])
            if cross["pass"] or cross["focal"]["correct"] or not cross["first_different_tool_response"]:
                raise ValueError((family,packet,"Pair did not require an observable decision change",cross))
            result[packet]={"peer":twin,"single_input_change":{"path":delta[0][0],"here":delta[0][1],"there":delta[0][2]},
                "reference_focus":own["focal"],"reference_actions_reused":cross}
    run.save_json(out/"quality"/family/"pairs.json",result)
    print(family,"six counterfactuals checked")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("family",choices=run.FAMILIES);p.add_argument("--out",type=Path,default=run.ROOT)
    a=p.parse_args();qualify(a.family,a.out.resolve())
