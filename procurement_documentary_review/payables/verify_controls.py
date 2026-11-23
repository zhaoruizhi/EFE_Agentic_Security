"""Archive and independently replay the standard alternatives in addition to five canonical references."""
from pathlib import Path
import build

HERE=Path(__file__).resolve().parent
task=HERE/"case/AS-003"
quality=HERE/"quality"
base=build.study.base


def weak_citations(hub,task,run):
    ref=base.module_at(task/"solution/oracle.py")
    def restricted(action,args=None):
        if action=="place_hold":
            args={**args,"refs":args["refs"][:1]}
        return hub.call(action,args)
    ref.solve(restricted)


def reversed_order(hub,task,run):
    base.module_at(task/"solution/oracle.py").alternative(hub.call)


def empty(hub,task,run):
    pass


def main():
    prior=build.read(quality/"qualification.json")
    out=[]
    for name,fn in (("reverse",reversed_order),("incomplete_hold_citations",weak_citations),("empty",empty)):
        dest=quality/"controls"/name
        trial=dest/"trial-1"
        if not trial.exists():
            base.bench.episode(task,dest,1,fn,name,"dev-1")
        build.study.pilot.replay(task,trial)
        before=prior["controls"][name]
        g=build.read(trial/"verifier/reward.json")
        state=build.read(trial/"verifier/state.json")
        m=build.read(trial/"metrics.json")
        assert before["score"]==g["score"] and before["critical"]==g["critical_violations"]
        assert before["order_decisions"]==state["decisions"] and before["missing_required"]==g["missing_required"]
        out.append({"procedure":name,"score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"calls":m["tool_calls"],
                    "instance":m["instance"],"replayed":True,"source":trial.relative_to(HERE).as_posix()})
    assert len({r["instance"] for r in out})==3 and not {r["instance"] for r in out}.intersection(r["instance"] for r in prior["references"])
    build.save(quality/"control_replays.json",out)
    print([(r["procedure"],r["score"]) for r in out])


if __name__=="__main__":
    main()
