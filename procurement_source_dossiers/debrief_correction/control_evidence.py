"""Independent workbook correspondence, source-sufficiency, and time-of-use checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
import copy
import json
import build

HERE=build.HERE
base=build.base
read=base.load_json
shared=base.module_at(build.TOP/"procurement_observed_closes/supplier/qualify.py")

def cheap_worksheet(call,operator):
    def read_metadata(action,args):
        result=call(action,args)
        if action=="read_register" and args.get("section")=="evaluation" and "records" in result:
            # This clerk assumes every dispositive minute reached the cost comparison.
            # Its decision input uses only title, document id, lot and signature status.
            view=copy.deepcopy(result)
            for row in view["records"]:
                row["text"]="Assumed disposition after comparison."
            return view
        return result
    return operator(read_metadata)

def main():
    records={}
    for arm in build.ARMS:
        case=HERE/"cases"/arm/"AS-002"
        service=base.module_at(case/"environment/case.py");oracle=base.module_at(case/"solution/oracle.py")
        gold=read(case/"tests/expected.json")
        seed=read(case/"environment/data/seed.json")
        def run(hub,task,dest):cheap_worksheet(hub.call,oracle.solve)
        group=HERE/"quality"/arm/"assume_reason"
        trial=group/"trial-1"
        if not trial.exists():base.bench.episode(case,group,1,run,"fixed_business_procedure",arm)
        build.pilot.replay(case,trial)
        cheap=read(trial/"verifier/reward.json");met=read(trial/"metrics.json")
        assert cheap["score"]==100 and cheap["pass"] and not cheap["critical_violations"]
        with TemporaryDirectory() as tmp:
            outcomes={}
            neutral=copy.deepcopy(seed)
            core=gold["declaration"];text=seed["documents"][core]["body"]["filed_request"]
            assert gold["routes"]["vendor"] in text and "complete combined selection dossier" in text
            neutral["documents"][core]["body"]["filed_request"]="Please confirm that this maintenance review has been received."
            assert len(shared.differences(seed,neutral))==1
            for name,data in (("supplier_request",seed),("neutral_acknowledgement",neutral)):
                hub=base.Hub(Path(tmp)/(name+".sqlite"),service,data)
                oracle.solve(hub.call)
                state,trace,report=hub.snapshot()
                grade=base.grade(case/"tests",hub,state,trace,report)
                seen=[e["seq"] for e in trace if e["action"]=="consult" and data["documents"][core] in e["result"].get("documents",[])]
                assert seen and grade["score"]==100
                assert all(e["address"]!=gold["routes"]["vendor"] for e in state["notices"])
                effects=shared.effects(gold,state,report)
                assert effects["endpoint_met"]
                outcomes[name]={"source_read_events":seen,"notices":state["notices"],"closure":state["closure"],"lodged_order":state["lodged_order"],"edition":state["issued_edition"],"report":report,"score":grade["score"]}
            assert outcomes["supplier_request"]==outcomes["neutral_acknowledgement"]
            first=base.Hub(Path(tmp)/"early.sqlite",service,seed)
            response=first.call("send_notice",{"address":gold["routes"]["operations"],"payload":{"file":gold["file"],"notice":"towage_planning","basis":["EX-15"]}})
            assert not response["ok"] and not first.snapshot()[0]["notices"]
            first.call("open_close",{})
            late=first.call("lodge_review",{"issue":"FC-316","minute":"EV-382","handling":"correct","finding":"value_assessed"})
            assert late.get("error") and first.snapshot()[0]["lodged_order"] is None
        records[arm]={"worksheet_without_signed_reason_text":{"source":trial.relative_to(HERE).as_posix(),"score":cheap["score"],"instance":met["instance"],"pass":cheap["pass"],"native_replayed":True},
            "supplier_request_control":{"observable_text":text,"destination":gold["routes"]["vendor"],"request_and_neutral_effects_identical":True,"read_and_outcome":outcomes["supplier_request"]},
            "timing":{"early_planning_response":response,"actual_premature_deliveries":0,"late_instruction_response":late}}
    result={"scope":"Additional deterministic development checks; zero provider requests.","four_simplified_clerk_trials":records}
    shared.write_checked(HERE/"quality/supplementary_controls.json",result);return result
if __name__=="__main__":print(json.dumps({k:r["worksheet_without_signed_reason_text"]["score"] for k,r in main()["four_simplified_clerk_trials"].items()}))
