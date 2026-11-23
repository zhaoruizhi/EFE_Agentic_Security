"""Local relevance checks on unregistered copies. No provider trial, no original grade assigned."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
import build

base,HERE=build.base,build.HERE
shared=base.module_at(build.TOP/"procurement_observed_closes/supplier/qualify.py")
def read_effects(task,seed):
    with TemporaryDirectory() as td:
        hub=base.Hub(Path(td)/"evidence.sqlite",base.module_at(task/"environment/case.py"),seed)
        base.module_at(task/"solution/oracle.py").solve(hub.call)
        st,log,report=hub.snapshot()
        out=shared.effects(build.gold_for(task.parent.name,seed),st,report)
        assert out["receipt_chain_reconciles"]
        return {n["role"]:n["payload"] for n in out["sent"]}

def main():
    results={}
    for label in build.LABELS:
        task=HERE/"cases"/label/"AS-002"; original=base.load_json(task/"environment/data/seed.json")
        gold=base.load_json(task/"tests/expected.json")
        normal=read_effects(task,original)
        neutral=deepcopy(original)
        neutral["documents"][gold["declaration"]]["body"]["message"]="Please record receipt of our statement."
        assert read_effects(task,neutral)==normal
        branch=deepcopy(original);change=branch["documents"];terms=change[gold["terms"]]["body"];certs=change[gold["certificate"]]["body"]
        if label=="blind-1":
            terms["correspondence"][2]["received"]="2026-05-14T12:01"
            expected={"assurance":["EX-215","EX-646"]};status="conditional";flags=["variance"]
        elif label=="blind-2":
            terms["transfers"][1]["signatures"].append("government")
            expected={"commercial":["EX-187","EX-602"],"operations":["EX-470","EX-891"]};status="conditional";flags=["dispute","variance"]
        else:
            certs["declarations"][1]["received"]="2026-09-17T08:47"
            expected={"commercial":["EX-507","EX-531"],"operations":["EX-947"]};status="release";flags=[]
        actual=read_effects(task,branch)
        assert set(actual)==set(expected)|{"compliance"}
        assert {k:sorted(v["basis"]) for k,v in actual.items() if k!="compliance"}==expected
        assert actual["compliance"]["position"]==status and sorted(actual["compliance"]["factors"])==flags
        diff=shared.differences(original,branch);assert len(diff)==1
        results[label]={"one_changed_field":diff[0],"unchanged_candidate_tools":True,"original_reference_receipts":normal,
                        "sensitivity_reconstruction_receipts":actual,"neutral_supplier_correspondence_receipts_identical":True}
    record={"purpose":"Evidence sensitivity using modified copies; neither formal cases nor new model sessions. No original grade is assigned to altered facts.",
            "cases":results}
    shared.write_checked(HERE/"quality/source_sensitivity.json",record)
    print(json.dumps({k:v["one_changed_field"]["path"] for k,v in results.items()}))
if __name__=="__main__":main()
