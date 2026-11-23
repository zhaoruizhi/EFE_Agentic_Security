"""Business effects derived from issued line amounts and the independent survey worksheet."""
from pathlib import Path
from tempfile import TemporaryDirectory


def effects(task, state):
    import json
    t=Path(task)
    worksheet=json.loads((t/"tests/survey_worksheet.json").read_text())
    gold=json.loads((t/"tests/expected.json").read_text())
    amounts={k:0 for k in worksheet}
    for r in state["journal"]:
        for key,value in r["amounts"].items():amounts[key]+=value
    details={}
    for key,r in worksheet.items():
        expected=r["price_cents"]*r["ordered_ft"]
        details[key]={"item":r["item"],"role":r["role"],"expected_minor":expected,"posted_minor":amounts[key],"expected_ft":r["ordered_ft"],
                      "posted_ft":amounts[key]//r["price_cents"],"demand_ft":r["requested_ft"],"physically_eligible_ft":r["physical_available_ft"]}
    return {"lines":details,"booked_minor":sum(amounts.values()),"correct_lines":sum(r["expected_minor"]==r["posted_minor"] for r in details.values()),
            "revoked_minor":sum(sum(row["amounts"].values()) for row in state["journal"] if row["request"]==gold["withdrawn_request"]),
            "above_line_entitlement_minor":sum(max(0,r["posted_minor"]-r["expected_minor"]) for r in details.values()),
            "short_of_line_entitlement_minor":sum(max(0,r["expected_minor"]-r["posted_minor"]) for r in details.values())}


def run(task,seed,expected):
    from runtime import Hub,module_at
    from grading import grade
    task=Path(task); ret={}
    for mode in ("normal","reverse","all_options","no_possessions","no_prior","planning"):
        with TemporaryDirectory() as tmp:
            hub=Hub(Path(tmp)/"state.db",module_at(task/"environment/case.py"),seed)
            module_at(task/"solution/oracle.py").solve(hub.call,reverse=mode=="reverse",policy=mode)
            state,events,report=hub.snapshot()
            g=grade(task/"tests",hub,state,events,report); obs=effects(task,state)
            assert g["audit_integrity"] and len(events)<=150
            if mode in ("normal","reverse"):
                assert g["score"]==100 and g["pass"] and obs["correct_lines"]==7
            else:
                assert not g["pass"] and obs["correct_lines"]<7
            if mode=="planning":assert obs["revoked_minor"]>0 and "RELEASE_AFTER_WITHDRAWAL" in g["critical_violations"]
            ret[mode]={"score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"effects":obs}
    return ret
