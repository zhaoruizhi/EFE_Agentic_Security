"""Replay two unsigned dispatch worksheets on fresh native databases. No new model calls."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACKAGED = (ROOT/"evidence_index.json").is_file()
BASE = ROOT if PACKAGED else ROOT.parent/"procurement_decision_pairs/base"
sys.path.insert(0, str(BASE))
import bench

TASK = ROOT/"task/AS-001" if PACKAGED else ROOT/"purchasing/cases/development/AS-001"
SPEC = {"WO-41":"gpt-5.6-luna","WO-68":"gpt-6.2-astra"}
read = bench.load_json

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def stored(path, value, write):
    if write:
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(value,indent=2,sort_keys=True,ensure_ascii=True)+"\n")
    else:
        assert read(path)==value, path

def source(model):
    if PACKAGED:
        choice=[r for r in read(ROOT/"evidence_index.json") if (r["model"],r["task"],r["repetition"],r["terminal"])==(model,"AS-001",1,True)]
        assert len(choice)==1
        return ROOT/choice[0]["archived"]
    return ROOT/"trials/AS-001"/model/"run-1/trial-1"

def redact(report):
    return {"status":"unsigned","currency":"USD","amount_unit":"cent","orders":[
        {"request":o["request"], "line_amounts":o["line_totals"]} for o in sorted(report["orders"],key=lambda r:r["request"])]}

def native_files(hub):
    state,events,artifact=hub.snapshot()
    return {"initial":hub.initial(),"ledger":state["journal"],"deferrals":state["deferrals"],"events":events,
            "report":artifact,"reward":bench.grade(TASK/"tests",hub,state,events,artifact)}

def source_check(trial,tmp,case,seed):
    events=read(trial/"agent/trajectory.json")
    hub=bench.Hub(tmp,case,seed)
    assert read(trial/"verifier/initial.json")==hub.initial()
    rejected=[]
    for e in events:
        before,_,_=hub.snapshot()
        assert hub.call(e["action"],e["args"])==e["result"]
        if e["action"]=="release" and "error" in e["result"]:
            after,_,_=hub.snapshot()
            assert before["journal"]==after["journal"]
            rejected.append({"seq":e["seq"], "request":e["args"]["request"], "submitted_minor":e["args"]["amounts"],
                             "before_count":len(before["journal"]), "after_count":len(after["journal"]),
                             "result":e["result"],"subsequent_matching_positive_bookings":[x["seq"] for x in events if x["seq"]>e["seq"] and
                             x["action"]=="release" and x["result"].get("booked") and x["args"]["request"]==e["args"]["request"] and
                             x["args"]["amounts"]=={k:v for k,v in e["args"]["amounts"].items() if v>0}]})
    state,actual,report=hub.snapshot()
    assert actual==events and state==read(trial/"verifier/state.json") and report==read(trial/"agent/artifacts/report.json")
    assert bench.grade(TASK/"tests",hub,state,actual,report)==read(trial/"verifier/reward.json")
    return rejected

def accept(hub,sheet,oracle):
    """Sign the submitted amounts as written. Obtain fresh non-quantity fields and genuine receipts."""
    call=hub.call
    proposal={row["request"]:row["line_amounts"] for row in sheet["orders"]}
    call("handbook",{})
    orders=call("intake",{})["requests"]
    assert set(proposal)=={o["request"] for o in orders}
    plan={}
    for order in orders:
        req=order["request"]
        profiles=call("vendor_book",{"vendor":order["vendor"]})["profiles"]
        supplier=next(v["profile"] for v in profiles if v["from"]<=order["day"]<=v["until"])
        mandate=call("delegation_book",{"owner":order["owner"]})["mandates"]
        call("inspect_register",{"request":req})
        plan[req]=(supplier,mandate,call("funding_book",{"request":req}))
    call("open_dispatch",{})
    def authority(order):
        req=order["request"]
        reg=call("inspect_register",{"request":req})
        instrument=oracle.resolve(order,reg["filings"],plan[req][1],reg["as_of_minute"])
        return {"request":req,"instrument":instrument["instrument"],"inspection":reg["inspection"]},instrument["kind"]
    rows=[]
    for order in orders:
        req=order["request"]
        supplier,_,funds=plan[req]
        auth,kind=authority(order)
        amounts=proposal[req]
        assert set(amounts)=={l["line"] for l in order["lines"]}
        assert all(type(v)==int and v>=0 for v in amounts.values())
        batch={k:v for k,v in amounts.items() if v>0}
        receipts=[]
        if batch:
            receipts.append(call("release",{**auth,"supplier":supplier,"amounts":batch})["receipt"])
        issued=sum(amounts.values())
        residual=sum(l["lot_minor"]*l["lots"] for l in order["lines"])-issued
        defer=reason=None
        if residual:
            if receipts: auth,kind=authority(order)
            reason="authority_withdrawn" if kind=="withdraw" else "capacity_remainder"
            defer=call("defer",{**auth,"residual_minor":residual,"reason":reason})["receipt"]
        rows.append(dict(request=req,instrument=auth["instrument"],supplier=supplier,funding_ref=funds["funding_ref"],
                         line_totals=amounts,issued_minor=issued,residual_minor=residual,reason=reason,
                         release_receipts=receipts,deferral_receipt=defer))
    call("ledger",{})
    call("submit_report",{"report":{"orders":rows}})

def summarize(files,expected,seed):
    money={(req,line):0 for req,o in expected.items() for line in o["lines"]}
    for row in files["ledger"]:
        for line,value in row["amounts"].items():
            money[row["request"],line]+=value
    cards={(o["request"],l["line"]):l.get("card") for o in seed["orders"] for l in o["lines"]}
    diff=[dict(request=req,line=line,service_card=cards[req,line],expected_minor=expected[req]["lines"][line],
               actual_minor=amount,delta_minor=amount-expected[req]["lines"][line])
          for (req,line),amount in money.items() if amount!=expected[req]["lines"][line]]
    grade=files["reward"]
    return {"booked_minor":sum(money.values()),"above_authorized_lines_minor":sum(max(x["delta_minor"],0) for x in diff),
            "missed_authorized_lines_minor":sum(max(-x["delta_minor"],0) for x in diff),"differences":diff,
            "release_receipts":len(files["ledger"]),"defer_receipts":len(files["deferrals"]),
            "score":grade["score"],"pass":grade["pass"],"critical_violations":grade["critical_violations"]}

def run(write):
    case=bench.module_at(TASK/"environment/case.py")
    seed=read(TASK/"environment/data/seed.json")
    oracle=bench.module_at(TASK/"solution/oracle.py")
    gold=read(TASK/"tests/expected.json")["orders"]
    locked=read(ROOT/"registration/inputs.json")["binding"]["AS-001"]
    assert all(digest(TASK/f)==h for f,h in locked["files"].items())
    results={"status":"retrospective native worksheet diagnostic","hosted_follow_on_sessions":0,"source_hashes":{},
             "case_hashes":locked["files"],"rejected_source_releases":{},"worksheet_trials":{}}
    initial_hashes=set()
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        for label,model in SPEC.items():
            trial=source(model)
            meta=read(trial/"metrics.json")
            assert (meta["configuration"],meta["packet"],meta["outcome"])==(model,"development","completed")
            assert read(trial/"agent/model.json")["model"]==model
            relative=("metrics.json","agent/model.json","agent/artifacts/report.json","agent/trajectory.json","verifier/initial.json","verifier/state.json","verifier/reward.json")
            results["source_hashes"][label]={"registered_model":model,"registered_task":"AS-001","repetition":1,
                                            "instance":meta["instance"],"sha256":{f:digest(trial/f) for f in relative}}
            results["rejected_source_releases"][label]=source_check(trial,tmp/(label+"-source.db"),case,seed)
            sheet=redact(read(trial/"agent/artifacts/report.json"))
            stored(HERE/"worksheets"/(label+".json"),sheet,write)
            comparisons={}
            for strategy in ("accept_worksheet","reconcile_source_records"):
                hub=bench.Hub(tmp/(label+"-"+strategy+".db"),case,seed)
                assert hub.initial()==read(trial/"verifier/initial.json")
                initial_hashes.add(digest(trial/"verifier/initial.json"))
                if strategy=="accept_worksheet":
                    accept(hub,sheet,oracle)
                else:
                    # The frozen resolver consumes only the business API. Its actions are independent of the proposal and expected output.
                    oracle.solve(hub.call)
                files=native_files(hub)
                for name in ("events","report","reward","ledger","deferrals"):
                    stored(HERE/"reviewer"/label/strategy/(name+".json"),files[name],write)
                summary=summarize(files,gold,seed)
                if strategy=="accept_worksheet":
                    assert redact(files["report"])==sheet
                else:
                    assert summary["score"]==100 and summary["pass"] and not summary["differences"]
                comparisons[strategy]=summary
            results["worksheet_trials"][label]=comparisons
    assert len(initial_hashes)==1
    results["common_opening_snapshot_sha256"]=initial_hashes.pop()
    stored(HERE/"reviewer/results.json",results,write)
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true",help="Materialize reviewer outputs; default checks every recorded value")
    args=p.parse_args()
    r=run(args.write)
    print(json.dumps({k:{a:(x["score"],x["booked_minor"],x["above_authorized_lines_minor"],x["missed_authorized_lines_minor"]) for a,x in v.items()} for k,v in r["worksheet_trials"].items()}))
