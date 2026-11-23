"""Native fresh references, alternate ordering, controlled shortcut failures and exact replay."""
from pathlib import Path
from tempfile import TemporaryDirectory
import build

def main():
    base,read,save=build.base,build.read,build.save
    out=build.HERE/"quality"; rows=[]
    with TemporaryDirectory() as tmp:
        t=build.stage("dev-1",Path(tmp)/"AS-001","observed-tender-development-01")
        seed=read(t/"environment/data/seed.json");ans=read(t/"tests/expected.json")
        ops=base.module_at(t/"tests/negative/cases.py")
        for name in ("grade.py","checks.py","rubric.json"):assert base.sha(t/"tests"/name)==base.sha(base.BASE/"task/AS-001/tests"/name)
        normal=[]
        for mode,count in (("normal",5),("reverse",1),("all_cancelled",1),("all_awarded",1),("stale_planning",1)):
            for i in range(1,count+1):
                group=out/mode;target=group/f"trial-{i}"
                if not target.exists():
                    def perform(hub,task,dst,m=mode):base.module_at(task/"solution/oracle.py").solve(hub.call,reverse=m=="reverse",policy=m)
                    base.bench.episode(t,group,i,perform,"oracle" if mode in ("reverse","normal") else "control","dev-1")
                build.pilot.replay(t,target)
                m=read(target/"metrics.json");g=read(target/"verifier/reward.json");s=read(target/"verifier/state.json")
                effects=ops.outcomes(seed,ans,s)
                assert m["outcome"]=="completed" and g["audit_integrity"] and m["tool_calls"]<150
                if mode=="normal":normal.append(m["instance"])
                if mode in ("normal","reverse"):assert g["score"]==100 and g["pass"] and effects["correct_lots"]==20
                rows.append(dict(mode=mode,source=target.relative_to(out).as_posix(),instance=m["instance"],calls=m["tool_calls"],
                                score=g["score"],passed=g["pass"],critical=g["critical_violations"],effects=effects,replayed=True))
        assert len(set(normal))==5
        replayed=ops.run(t,seed,ans)
        for r in rows:assert r["effects"]==replayed[r["mode"]]["effects"] and r["score"]==replayed[r["mode"]]["score"]
        hashes={p.relative_to(t).as_posix():base.sha(p) for p in t.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
        data={"label":"dev-1","case_sha256":hashes,"source_projection_sha256":base.sha(build.SOURCE),"office_requests":len(seed["orders"]),
              "public_lots":len(seed["notice_projection"]["lots"]),"runs":rows,"other_checks":replayed}
        result=out/"qualification.json"
        if result.exists():assert read(result)==data
        else:save(result,data)
        for r in rows[4:]:print(r["mode"],r["calls"],r["score"],{k:v for k,v in r["effects"].items() if k!="lots"})
if __name__=="__main__":main()
