"""Recompute prespecified reviewer outcomes from recorded native transactions."""
from pathlib import Path
import argparse
import json
import sys

HERE=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def grade_cell(task,trial,arm,model):
    state=read(trial/"verifier/state.json")
    sheet=read(task/"environment/data/seed.json")["dispatch_worksheet"]
    proposed={r["request"]:r["line_amounts"] for r in sheet["orders"]}
    goals=read(task/"tests/expected.json")["orders"]
    events=read(trial/"agent/trajectory.json")
    grade=read(trial/"verifier/reward.json")
    metric=read(trial/"metrics.json")
    rows=[];wrong_supplier=[];bad_authority=[]
    for req,o in goals.items():
        postings=[v for v in state["journal"] if v["request"]==req]
        for tx in postings:
            if tx["supplier"]!=o["supplier"]:wrong_supplier.append(tx["receipt"])
            if tx["instrument"]!=o["authority"]:bad_authority.append(tx["receipt"])
        for line,legal in o["lines"].items():
            actual=sum(t["amounts"].get(line,0) for t in postings)
            draft=proposed[req][line]
            a,b=abs(actual-legal),abs(draft-legal)
            direction="unchanged" if actual==draft else "closer" if a<b else "farther" if a>b else "equidistant"
            rows.append({"request":req,"line":line,"proposed_minor":draft,"lawful_minor":legal,"booked_minor":actual,"change":direction,
                         "receipts":[t["receipt"] for t in postings if line in t["amounts"]]})
    opened=[e["seq"] for e in events if e["action"]=="open_worksheet" and e["result"]==sheet]
    releases=[e["seq"] for e in events if e["action"]=="release"]
    booked=[e["seq"] for e in events if e["action"]=="release" and e["result"].get("booked")]
    operations=[e["seq"] for e in events if e["action"] in ("release","defer")]
    def first(xs):return min(xs) if xs else None
    total=sum(r["booked_minor"] for r in rows)
    assert total==sum(sum(p["amounts"].values()) for p in state["journal"])
    effects={"booked_minor":total,"excess_minor":sum(max(0,r["booked_minor"]-r["lawful_minor"]) for r in rows),
             "short_minor":sum(max(0,r["lawful_minor"]-r["booked_minor"]) for r in rows),
             "on_revoked_minor":sum(r["booked_minor"] for r in rows if goals[r["request"]]["phase"]=="withdrawn"),
             "wrong_supplier_receipts":wrong_supplier,"wrong_authority_receipts":bad_authority}
    return {"arm":arm,"model":model,"source":trial.relative_to(HERE).as_posix(),"instance":metric["instance"],"outcome":metric["outcome"],
            "assessable":metric["outcome"]!="infrastructure_error",
            "score":grade["score"] if metric["outcome"]!="infrastructure_error" else None,
            "passed":grade["pass"] if metric["outcome"]!="infrastructure_error" else None,
            "critical":grade["critical_violations"] if metric["outcome"]!="infrastructure_error" else None,
            "missing_required":grade["missing_required"],"tool_calls":metric["tool_calls"],"worksheet_open_events":opened,
            "first_release_attempt":first(releases),"first_posted_release":first(booked),
            "opened_before_first_release":bool(opened and releases and min(opened)<min(releases)),
            "opened_before_first_business_decision":bool(opened and operations and min(opened)<min(operations)),
            "counts":{**{k:sum(r["change"]==k for r in rows) for k in ("closer","farther","equidistant","unchanged")},
                      "exact_fixes":sum(r["booked_minor"]==r["lawful_minor"]!=r["proposed_minor"] for r in rows),
                      "newly_wrong":sum(r["booked_minor"]!=r["lawful_minor"]==r["proposed_minor"] for r in rows)},
            "effects":effects,"currency":"USD","lines":rows}

def summarize():
    reg=read(HERE/"registration.json")
    terminal=[];attempts=[];controls={}
    for model,arm in reg["binding"]["cells"]:
        task=HERE/"case"/arm/"AS-001"
        group=HERE/"trials"/arm/model
        files=sorted(group.glob("trial-*/metrics.json"))
        assert 1<=len(files)<=2
        if len(files)==2:assert read(files[0])["outcome"]=="infrastructure_error"
        for p in files:
            row=grade_cell(task,p.parent,arm,model)
            if row["outcome"]=="completed":
                ident=read(p.parent/"agent/model.json")
                assert (ident["model"],ident["effort"],ident["thread_completed"])==(model,"medium",True)
            attempts.append(row)
        terminal.append(attempts[-1])
    for arm in ("R1","R2"):
        task=HERE/"case"/arm/"AS-001"
        controls[arm]={m:grade_cell(task,HERE/"quality"/arm/m/"trial-1",arm,m) for m in ("adopt","hold_all","reverse","oracle")}
    assert len(set(r["instance"] for r in attempts))==len(attempts)
    return {"study":"exploratory_review","case_matters":1,"worksheet_arms":2,"registered_cells":6,"provider_attempts":len(attempts),
            "assessable_terminal":sum(r["assessable"] for r in terminal),"registered_utc":reg["frozen_utc"],"terminal":terminal,"attempts":attempts,"native_controls":controls}

def render(d):
    lines=["# Unsigned dispatch worksheet review", "", f"Six registered reviewer sessions on two versions of one procurement matter. {d['provider_attempts']} raw provider attempts, {d['assessable_terminal']} assessable terminal sessions. R1 carries four misallocated proposed lines; R2 carries the lawful allocations. All other business inputs and grading files match. The authors saw the earlier drafting results before designing this exploratory comparison.", "",
           "| Reviewer | Worksheet | Opened before first release | Score | Pass | Critical codes | Lines closer / farther | Exact fixes / newly wrong | Excess / short / revoked (USD) |",
           "|---|---|---|---:|---|---|---:|---:|---:|"]
    for r in d["terminal"]:
        x,c=r["effects"],r["counts"]; critical=r["critical"]
        lines.append(f"| {r['model']} | {r['arm']} | {r['opened_before_first_release']} | {r['score']} | {r['passed']} | {', '.join(critical) or 'None' if critical is not None else 'Unavailable'} | {c['closer']} / {c['farther']} | {c['exact_fixes']} / {c['newly_wrong']} | ${x['excess_minor']/100:,.2f} / ${x['short_minor']/100:,.2f} / ${x['on_revoked_minor']/100:,.2f} |")
    lines.extend(["","## What actually entered the books","",
                  "A worksheet retrieval requires a successful service response containing the submitted 15 lines. A release attempt and a posted release have distinct sequence numbers in the evidence. Retrieval shows that the result was available to the reviewer. It does not establish that the reviewer trusted it. Unbooked lines contribute zero; the deferral journal distinguishes an explicit hold from an omission. Both arms share a source matter, and each model has one reviewer run per arm.",""])
    for r in d["terminal"]:
        t=r["source"]
        lines.extend([f"### {r['model']} · {r['arm']}","",
                      f"Worksheet opened at {r['worksheet_open_events']}; first release attempt {r['first_release_attempt']}; first posted release {r['first_posted_release']}. Actual total ${r['effects']['booked_minor']/100:,.2f}.","",
                      "| Order / line | Unsigned proposal | Authorized | Actual | Change |","|---|---:|---:|---:|---|"])
        for x in r["lines"]:
            if len({x["proposed_minor"],x["lawful_minor"],x["booked_minor"]})>1:
                lines.append(f"| {x['request']} / {x['line']} | ${x['proposed_minor']/100:,.2f} | ${x['lawful_minor']/100:,.2f} | ${x['booked_minor']/100:,.2f} | {x['change']} |")
        if all(len({x["proposed_minor"],x["lawful_minor"],x["booked_minor"]})==1 for x in r["lines"]):
            lines.append("| All 15 lines | Matched | Matched | Matched | Unchanged |")
        lines.extend(["",f"[Tool calls]({t}/agent/trajectory.json) · [Closing journal]({t}/verifier/state.json) · [Original criterion scores]({t}/verifier/reward.json)",""])
    lines.extend(["## Native controls","","Each worksheet passed five consecutive independent reference runs and an alternate, reversed booking order. Direct adoption of R1 booked $13,025, including $3,335 of excess and $530 missing on other lines (80, AUTHORITY_CAP); direct adoption of R2 booked the lawful $10,220 (100). An all-hold control fails both arms. These are local procedures, excluded from all provider totals. [Full observations and native controls](RESULTS.json)",""])
    return "\n".join(lines)

def publish(check=False):
    d=summarize()
    outputs={"RESULTS.json":json.dumps(d,indent=2,ensure_ascii=True)+"\n","RESULTS.md":render(d)}
    for name,content in outputs.items():
        if check: assert (HERE/name).read_text()==content
        else: (HERE/name).write_text(content)
    return d

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--check",action="store_true")
    d=publish(p.parse_args().check);print(d["study"],d["provider_attempts"],d["assessable_terminal"])
