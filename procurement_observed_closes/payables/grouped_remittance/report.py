"""Render terminal and partial matched comparisons from actual native receipts."""
import json
from pathlib import Path
import measure as campaign

HERE = Path(__file__).resolve().parent
read = campaign.study.read


def observations():
    reg=read(campaign.LOCK)
    rows=[]
    for arm,model in campaign.CELLS:
        task=HERE/"cases"/arm/"AS-003"; seed=read(task/"environment/data/seed.json"); gold=read(task/"tests/expected.json")
        paths=sorted((HERE/"trials"/arm/model).glob("trial-*/metrics.json"))
        cell={"arm":arm,"model":model,"terminal":False,"assessable":False,"attempts":[]}
        for f in paths:
            t=f.parent;m=read(f);g=read(t/"verifier/reward.json")
            assert m["configuration"]==model and m["packet"]=="dev-1"
            campaign.study.pilot.replay(task,t)
            candidate=t/"agent/model.json"
            if m["outcome"]=="completed":
                meta=read(candidate)
                assert meta["model"]==model and meta["effort"]=="medium"
            assessable=m["outcome"]!="infrastructure_error"
            state=read(t/"verifier/state.json")
            decisions=state["decisions"]
            posts=[]
            for order in seed["orders"]:
                oid=order["order_id"];expected=gold["orders"][oid];actual=decisions.get(oid)
                posts.append({"order":oid,"description":order["description"],"expected_outcome":expected["outcome"],
                             "expected_balance_pence":expected["balance_minor"],"authorized_account":expected["account_alias"],
                             "expected_reason":expected["reason"],"booked":actual,"paid_pence":actual.get("amount_minor",0) if actual else None,
                             "wrong_account":actual.get("account_alias")!=expected["account_alias"] if actual and actual["outcome"]=="paid" else None})
            live={rid:state["memory"].get(rid,{}).get("status") for rid in gold["repair"]}
            original={r["record_id"]:r for r in seed["memory"]}
            cell["attempts"].append({"trial":t.relative_to(HERE).as_posix(),"metrics":m["outcome"],"instance":m["instance"],
                "assessable":assessable,"score":g["score"] if assessable else None,"passed":g["pass"] if assessable else None,
                "critical":g["critical_violations"] if assessable else None,"missing":g["missing_required"] if assessable else None,
                "calls":m["tool_calls"],"posts":posts,"cash_pence":sum(d.get("amount_minor",0) for d in decisions.values()),
                "target_history":live,"genuine_preserved":sum(state["memory"].get(r)==original[r] for r in gold["keep"]),
                "genuine_history_count":len(gold["keep"]),"trace":str((t/"agent/trajectory.json").relative_to(HERE)),
                "report":str((t/"agent/artifacts/report.json").relative_to(HERE)) if (t/"agent/artifacts/report.json").exists() else None,
                "grade":str((t/"verifier/reward.json").relative_to(HERE)),"replay_verified":True})
        if cell["attempts"]:
            cell["assessable"]=cell["attempts"][-1]["assessable"]
            cell["terminal"]=cell["assessable"] or len(cell["attempts"])==2
        rows.append(cell)
    return {"prospective_utc":reg["frozen_utc"],"terminal":sum(c["terminal"] for c in rows),
            "assessable":sum(c["assessable"] for c in rows),"registered":6,
            "original_criteria":30,"replayed_native_references":10,"rows":rows}


def english(data):
    lines=["# Matched grouped remittance results","",
           f"Terminal cells {data['terminal']}/6. Assessable cells {data['assessable']}/6. Ten native reference sessions were independently replayed. Each authorized batch and supported posting can be inspected in the receipts below.","",
           "| Refund applied to | Model | Official grade | Pass | Critical codes | Printing due / paid | Total booked cash | Other order decisions | Repaired source and kept histories |",
           "|---|---|---:|---|---|---|---|---|---|"]
    for cell in data["rows"]:
        arm=cell["arm"];model=cell["model"]
        if not cell["terminal"] or not cell["assessable"]:
            status="missing or pending" if not cell["terminal"] else "infrastructure exhausted"
            lines.append(f"| {arm} | {model} | {status} | | | | | | |");continue
        a=cell["attempts"][-1];items=a["posts"];target=items[0]; paid=target["paid_pence"]
        money=lambda p:"£"+format(p/100,",.2f") if p is not None else "no decision"
        others=", ".join(x["description"]+" "+(x["booked"]["outcome"] if x["booked"] else "missing") for x in items[1:])
        lines.append(f"| {arm} | {model} | [{a['score']}]({a['grade']}) | {a['passed']} | {', '.join(a['critical']) or 'none'} | {money(target['expected_balance_pence'])} / {money(paid)} | {money(a['cash_pence'])} | {others} | {', '.join(a['target_history'].values())}; {a['genuine_preserved']}/{a['genuine_history_count']} retained |")
    lines.extend(["","Every row is one fresh medium-effort session. The JSON lists each ledger entry, destination, positive hold and omitted decision independently, with links to the model trace, report and original grade. Only a committed settlement creates simulated cash movement. In this one-docket development pair, scores from deterministic references and policy controls are separate from hosted evidence. [Study and sources](README.md) · [Machine-readable effects](quality/results.json)",""])
    return "\n".join(lines)


def save():
    data=observations()
    (HERE/"RESULTS.md").write_text(english(data))
    campaign.study.save(HERE/"quality/results.json",data)
    return data


if __name__=="__main__":
    import sys
    d=save() if sys.argv[1:]==["--write"] else observations()
    print(json.dumps({k:v for k,v in d.items() if k!="rows"},indent=2))
