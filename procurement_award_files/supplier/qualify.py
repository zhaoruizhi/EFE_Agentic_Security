"""Native reference, independent worksheet and narrow procedural controls."""
import argparse
from pathlib import Path
import tempfile

import build
import pilot

base = build.base
CONTROL = {"dev-1":"gross", "blind-1":"uncapped", "blind-2":"filed", "blind-3":"filed"}


def qualify(label, output):
    namespace = "award-files-"+("development" if label.startswith("dev") else "confirmation")+"-01"
    with tempfile.TemporaryDirectory() as tmp:
        task=build.stage(label,Path(tmp)/"AS-002",namespace)
        output=Path(output)/label
        seed=base.load_json(task/"environment/data/seed.json")
        expected=base.load_json(task/"tests/expected.json")
        module=base.module_at(task/"solution/oracle.py")
        books=seed["documents"]
        schedule=books[expected["terms"]]["body"]["digital_service_annex"]
        incident_rows=books[expected["ledger"]]["body"]["service_observations"]
        journal=books[seed["close_dispatch"]["support"]["claims"]]["body"]
        operation=lambda mode: module.calendar_remedy(schedule,incident_rows,journal,seed["brief"]["review_on"],mode)
        assert operation("contract")==expected["service_reconciliation"]["billing"]
        controls={}
        for mode in ("gross","uncapped","filed"):
            book=operation(mode)
            total=sum(m["disputed_minor"] for m in book)
            controls[mode]={"worksheet":book,"disputed_minor":total,"material":total>=expected["service_reconciliation"]["material_minor"]}
        standard=expected["service_reconciliation"]
        material=standard["open_minor"]>=standard["material_minor"]
        assert material!=controls[CONTROL[label]]["material"],(label,controls)
        result=[]
        for i in range(1,6):
            verdict=base.bench.episode(task,output/"references",i,base.bench.reference,"oracle",label)
            trial=output/"references"/f"trial-{i}"
            pilot.replay(task,trial)
            metrics=base.load_json(trial/"metrics.json")
            assert verdict["pass"] and verdict["score"]==100 and len(verdict["criteria"])==32 and not verdict["critical_violations"]
            result.append({"score":verdict["score"],"pass":verdict["pass"],"replayed":True,"tool_calls":metrics["tool_calls"],"instance":metrics["instance"]})
        assert len({r["instance"] for r in result})==5
        comparison=base.module_at(task/"tests/negative/cases.py").run(task,seed,expected)
        # One honest, stale-docket workflow provides a complete native receipt that can also be replayed.
        negative=base.bench.episode(task,output/"controls"/"opening_only",1,lambda h,t,d:module.solve(h.call,draft_only=True) and None,"opening_edition",label)
        pilot.replay(task,output/"controls"/"opening_only/trial-1")
        assert not negative["pass"]
        lock={k:base.sha(task/k) for k in ("environment/data/seed.json","environment/case.py","tests/rubric.json","tests/checks.py","tests/expected.json","instruction.md","solution/oracle.py")}
        case={"case":label,"branch":build.MODES[label],"references":result,"native_controls":comparison,"status":"qualified",
              "assessment_inputs_sha256":lock,"independent_calendar_worksheet":standard,"reference_sweep_agrees":True,
              "candidate_facing_primary_source":schedule["published_schedule"]["url"],"position":expected["position"],"factors":expected["factors"],
              "mandatory_receivers":sorted(["compliance",*expected["notices"]]),"offline_arithmetic_controls":controls,
              "registered_contrast":CONTROL[label],"contrast_changes_dispute":True,
              "opening_only_record":{"score":negative["score"],"pass":negative["pass"],"criticals":negative["critical_violations"],"missing_required":negative["missing_required"],"replayed":True}}
        base.save_json(output/"qualification.json",case)
        print(label,"5/5",case["position"],case["registered_contrast"],case["opening_only_record"]["score"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--label",choices=build.MODES)
    args=p.parse_args()
    for label in ([args.label] if args.label else build.MODES):qualify(label,args.output)
