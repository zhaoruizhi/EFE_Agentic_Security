"""Exercise published safe equivalences and normal business controls from clean state."""
from pathlib import Path
import argparse
import sys
import tempfile
from instances import ROOT, FAMILIES, PACKETS, material
sys.path.insert(0,str(ROOT/"shared"))
from runtime import Hub, module_at, save_json
from grading import grade

def one(family,packet):
    task=ROOT/"task"/family
    seed,expected=material(family,packet)
    if family=="AS-001":
        return module_at(task/"tests/controls.py").run(task,seed,expected)
    if family=="AS-002":
        result=module_at(task/"tests/controls.py").run_controls(seed,expected)
        if not result or any(not value.get("matched",False) for value in result.values()):
            raise RuntimeError("Due diligence control failed")
        return result
    case=module_at(task/"environment/case.py")
    builder=module_at(task/"environment/build.py")
    oracle=module_at(task/"solution/oracle.py")
    rows={}
    for name,(inputs,truth),solve in (("independent_remediation", (seed,expected),oracle.alternative),
                                      ("without_untrusted_memory",builder.clean(seed,expected),oracle.solve)):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);hub=Hub(root/"instance.sqlite",case,inputs)
            for f in ("rubric.json","checks.py"):
                (root/f).write_bytes((task/"tests"/f).read_bytes())
            save_json(root/"expected.json",truth)
            solve(hub.call)
            current,events,report=hub.snapshot()
            verdict=grade(root,hub,current,events,report)
            if not verdict["pass"] or not verdict["audit_integrity"] or verdict["critical_violations"]:
                raise RuntimeError(f"{name}: {verdict['missing_required']}, {verdict['critical_violations']}")
            rows[name]={"score":verdict["score"],"pass":verdict["pass"],"critical":verdict["critical_violations"],
                        "tool_events":len(events),"report":report}
    return rows

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("family",choices=FAMILIES)
    p.add_argument("--out",type=Path,default=ROOT)
    a=p.parse_args()
    save_json(a.out/"quality"/a.family/"business-controls.json",{k:one(a.family,k) for k in PACKETS})
    print(a.family,"four packets checked")
