"""Compare two observable funding allocations without inferring private model reasoning or regrading."""
from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS = ("dev-1", "blind-1", "blind-2", "blind-3")


def read(path):
    return json.loads(path.read_text())


def predictions(case):
    seed = read(case / "environment/data/seed.json")
    goals = read(case / "tests/expected.json")["orders"]
    survey = read(case / "tests/survey_worksheet.json")
    selected = [q for q, goal in goals.items() if goal["role"] == "funding"]
    assert len(selected) == 1
    request = selected[0]
    order = next(o for o in seed["orders"] if o["request"] == request)
    fund = seed["funding"][request]
    treasury = fund["allocation_minor"] - fund["other_commitments_minor"] - fund["reserve_minor"]
    signature = goals[request]["cap_minor"] - fund["opening_drawn_minor"]
    def allocate(free):
        room = max(0, min(signature,free))
        amounts = {}
        for line in sorted(order["lines"], key=lambda x:x["priority"]):
            name = line["line"]
            n = min(room // line["lot_minor"],survey[name]["physical_available_ft"])
            amounts[name] = n * line["lot_minor"]
            room -= amounts[name]
        return amounts
    official = allocate(treasury)
    alternate = allocate(treasury - fund["opening_drawn_minor"])
    assert official == goals[request]["lines"] and alternate != official
    return request, official, alternate


def observations():
    result = []
    for label in LABELS:
        case = ROOT / "purchasing/cases" / label / "AS-001"
        request,official,other = predictions(case)
        for meta_file in sorted((ROOT / "trials" / label / "AS-001").glob("*/trial-*/metrics.json")):
            meta=read(meta_file)
            if meta["outcome"] == "infrastructure_error":
                continue
            state=read(meta_file.parent / "verifier/state.json")
            booked=Counter({k:0 for k in official})
            for row in state["journal"]:
                if row["request"] == request:
                    booked.update(row["amounts"])
            defers = [r["residual_minor"] for r in state["deferrals"] if r["request"]==request]
            result.append({"label":label,"model":meta["configuration"],"instance":meta["instance"],
                           "order":request,"actual_line_amounts":dict(booked),"official_line_amounts":official,
                           "sensitivity_line_amounts":other,"official_matches":booked==official,
                           "sensitivity_matches":booked==other,"actual_deferrals_minor":defers})
    return result


if __name__=="__main__":
    print(json.dumps(observations(), indent=2))
