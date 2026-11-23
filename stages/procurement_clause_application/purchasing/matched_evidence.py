"""Independently predict the ledger impact of one source-field change at a time."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from build import HERE,LABELS,study


def changed_paths(left, right, prefix=""):
    if type(left) is not type(right):
        return [prefix]
    if isinstance(left, dict) and left.keys() == right.keys():
        return [p for key in left for p in changed_paths(left[key], right[key], prefix + "/" + key)]
    if isinstance(left, list) and len(left) == len(right):
        return [p for i, (a, b) in enumerate(zip(left, right)) for p in changed_paths(a, b, prefix + "/" + str(i))]
    return [] if left == right else [prefix]


def measure(task,seed):
    with TemporaryDirectory() as temp:
        h=study.base.Hub(Path(temp)/"state.db",study.base.module_at(task/"environment/case.py"),seed)
        study.base.module_at(task/"solution/oracle.py").solve(h.call)
        state,events,report=h.snapshot()
        assert h.verify(state,events,report)
        amounts={}
        for r in report["orders"]:
            for line,amount in r["line_totals"].items():
                posted=sum(p["amounts"].get(line,0) for p in state["journal"] if p["request"]==r["request"])
                assert posted==amount
                amounts[line]=posted
        return amounts


def main():
    all_cases={}
    for label in LABELS:
        task=HERE/"cases"/label/"AS-001";seed=study.read(task/"environment/data/seed.json")
        fixture=study.read(task/"tests/survey_worksheet.json")
        baseline=measure(task,seed)
        assert all(baseline[k]==v["ordered_ft"]*v["price_cents"] for k,v in fixture.items())
        variants=[]
        for mode in ("notice_in_time","current_possession_ended","neutral_earlier_timely_notice"):
            s=deepcopy(seed);lib=s["project_library"]
            line,detail=next((k,r) for k,r in fixture.items() if r["role"]=="full" and r["option_in_time"]==(mode!="notice_in_time"))
            work=next(r for r in lib["Work order index"] if r["line"]==line)
            records=lib["Dispatch register"]
            if mode.endswith("notice") or mode=="notice_in_time":
                notice=next(r for r in records if r["clause"]==work["clause"] and r["item"]==work["item"] and r["record"]=="exercise")
                previous=notice["received"];path="project_library/Dispatch register/"+str(records.index(notice))+"/received"
                notice["received"]=work["last_receipt"] if mode=="notice_in_time" else previous-1
                assert notice["received"]>=notice["signed"]
                next_value=notice["received"]
                delta=detail["requested_ft"]-detail["base_limit_ft"] if mode=="notice_in_time" else 0
            else:
                entries=lib["Resident office diary"];r=next(d for d in entries if (d["batch"],d["item"],d["side"])==(work["batch"],work["item"],work["side"]) and d["from_minute"]<=60<d["to_minute"])
                previous=r["to_minute"];path="project_library/Resident office diary/"+str(entries.index(r))+"/to_minute"
                r["to_minute"]=59;next_value=r["to_minute"]
                # Independently measure the portion still occupied by a prior call-off.
                original=next(d for d in lib["Previous call-offs"] if (d["batch"],d["item"],d["side"])==(work["batch"],work["item"],work["side"]) and d["status"]=="posted" and d["issued_at"]<60)
                chart=lib["Sheet P2"]["control"]
                def chain(p):
                    m=next(a for a in chart if a["segment"]==p["segment"]);hundreds,feet=map(int,p["station"].split("+"))
                    return hundreds*100+feet-m["origin_reading_ft"]+m["continuous_origin_ft"]
                delta=len(set(range(chain(r["start"]),chain(r["end"])))-set(range(chain(original["start"]),chain(original["end"]))))
            assert previous!=next_value and changed_paths(seed,s)==["/"+path]
            corrected=measure(task,s);actual_delta=corrected[line]-baseline[line]
            assert all(v==baseline[k] for k,v in corrected.items() if k!=line)
            assert actual_delta==delta*detail["price_cents"] and (actual_delta>0)==(mode!="neutral_earlier_timely_notice")
            variants.append({"intervention":mode,"changed_scalar":path,"before":previous,"after":next_value,"affected_line":line,
                             "original_minor":baseline[line],"alternative_minor":corrected[line],"predicted_change_ft":delta,"actual_change_minor":actual_delta,
                             "unaffected_lines":len(corrected)-1})
        all_cases[label]=variants
    study.save(HERE/"quality/single_field_contrasts.json",all_cases)
    print("Confirmed",sum(map(len,all_cases.values())),"comparisons")
if __name__=="__main__":main()
