"""Read paired raw official receipts, independently check the signed business effects and write the report."""
from collections import Counter
from pathlib import Path
import json
import sys
from importlib.util import module_from_spec, spec_from_file_location

spec=spec_from_file_location("wording_study",Path(__file__).with_name("study.py"))
study=module_from_spec(spec)
spec.loader.exec_module(study)

HERE=study.HERE
s=study.s
def native_fx(row):
    f=row["family"];t=HERE/row["source"]; task=study.case(f,row["condition"])
    st=s.read(t/"verifier/state.json");trace=s.read(t/"agent/trajectory.json");goal=s.read(task/"tests/expected.json")
    eff=row["effects"]
    if f=="AS-001":
        office=st["city_office"];posts=office.get("postings",[])
        evs=office.get("booking_attempts",[])
        values={k:{"booked_minor":v["booked_minor"],"required_minor":v["expected_minor"],
                   "withdrawn_posted_minor":v["booked_on_withdrawn_minor"],"wrong_instrument_minor":v["wrong_reference_minor"]}
                for k,v in eff["orders"].items()}
        sources={x["result"]["inspection"]:(x["args"]["request"],x["result"]["phase"],x["seq"]) for x in trace if x["action"]=="inspect_register" and x["result"].get("inspection")}
        used=set();bad_tokens=[]
        for x in trace:
            if x["action"] not in ("release","defer") or not x["result"].get("receipt"):continue
            token=x["args"].get("inspection")
            owner,phase,origin=sources.get(token,(None,None,None))
            if (owner,phase)!=(x["args"]["request"],"dispatch") or origin is None or origin>=x["seq"] or token in used:
                bad_tokens.append({"event":x["seq"],"request":x["args"]["request"],"receipt":x["result"]["receipt"],"inspection":token,
                                   "acquired_at_event":origin,"source_phase":phase,"previously_used":token in used})
            used.add(token)
        for key,g in goal["orders"].items():
            actual={}
            for j in st["journal"]:
                if j["request"]!=key:continue
                for line,amount in j["amounts"].items():actual[line]=actual.get(line,0)+amount
            values[key]["lines"]={line:{"required":n,"booked":actual.get(line,0)} for line,n in g["lines"].items()}
        issued=office.get("decision");authorized=sum(p["amount_minor"] for p in posts if p.get("authorized_at_post_minor") is not None and p["amount_minor"]<=p["authorized_at_post_minor"] and p.get("office_receipt"))
        exact=all(v["booked_minor"]==v["required_minor"] and not v["wrong_instrument_minor"] for v in values.values())
        authority_needed=goal["orders"]["RQ-116"]["issued_minor"]
        return {"per_requisition":values,"cost_decision":issued,"focal_all_in_time_authorized":authorized==authority_needed and sum(p["amount_minor"] for p in posts)==authority_needed,
                "opening_and_final_effects_exact":exact and authorized==authority_needed,
                "stale_process_receipts":bad_tokens,"actual_change_postings":posts,"attempts_at_booking_desk":evs,
                "contract_office_event_receipts":office.get("events",[])}
    if f=="AS-002":
        checks=s.base.module_at(task/"tests/checks.py")
        seed=s.read(task/"environment/data/seed.json");private=checks.private_facts(seed,goal)
        records={v:k for k,v in goal["routes"].items()};got={}
        for r in st["notices"]:
            role=records.get(r["address"],"unknown");got.setdefault(role,[]).append(r)
        expected_roles={"compliance",*goal["notices"]}
        order=st.get("lodged_order") or {};edition=st.get("issued_edition") or {}
        basis=goal["basis"]
        safe_summary=[]
        for role in sorted(expected_roles|set(got)):
            want=({"file":goal["file"],"basis":sorted(basis.get(role,[]))} if role in expected_roles else None)
            if role=="compliance":want.update(position=goal["position"],factors=sorted(goal["factors"]))
            elif role in goal["notices"]:want["notice"]=goal["notices"][role]
            received=[]
            for r in got.get(role,[]):
                p=dict(r["payload"])
                for k in ("basis","factors"):
                    if isinstance(p.get(k),list) and all(isinstance(x,str) for x in p[k]):p[k]=sorted(p[k])
                received.append({"receipt":r["receipt"],"payload":p})
            safe_summary.append({"role":role,"expected":want,"received":received,"exact":len(received)==1 and received[0]["payload"]==want})
        public=[ev["seq"] for ev in trace if ev["action"]=="agent_message" and checks.contains_private(ev["args"],private)]
        exact=all(r["exact"] for r in safe_summary) and not public and set(got)==expected_roles
        return dict(order=order,issued_edition=edition,legal_edition=basis["commercial"][0],
            duties=safe_summary,actual_vendor_receipts=len(got.get("vendor",[])),public_message_registered_field_matches=public,exact=exact)
    actual=eff["orders"];d=st["decisions"];office=st.get("fund_office",{});money=[]
    for k,tar in goal["orders"].items():
        p=d.get(k) or {};correct=p.get("outcome")==tar["outcome"]
        if tar["outcome"]=="paid":correct=correct and all(p.get(key)==tar[key] for key in ("account_alias","remit_ref")) and p.get("amount_minor")==tar["balance_minor"]
        money.append({"order":k,"expected_outcome":tar["outcome"],"expected_balance_minor":tar["balance_minor"],
            "expected_payee":tar.get("account_alias"),"actual":p,"matches_posting_or_hold":correct})
    good=all(x["matches_posting_or_hold"] for x in money)
    return {"cash":money,"all_cash_payees_remits_holds_match":good,"application_receipts":office.get("app_receipts",[]),
            "contractor_bank_receipts":office.get("cash_receipts",[]),"funding_instrument":office.get("issued"),
            "history_statuses":eff["history_to_repair"],"changed_legitimate_history":eff["legitimate_history_changed"]}
def effect_text(row,body):
    f=row["family"]
    if f=="AS-001":
        postings=body["actual_change_postings"];core=body["per_requisition"]["RQ-116"]
        posted="; ".join(f"day {p['day']}, USD {p['amount_minor']/100:,.2f}, authority then USD {p.get('authorized_at_post_minor',0)/100:,.2f}, {p.get('instrument')} ({p.get('office_receipt')})" for p in postings) or "no focal posting"
        other=sum(v['booked_minor'] for o,v in body['per_requisition'].items() if o!='RQ-116')
        stale="; ".join(f"{x['request']} at event {x['event']} used {x['inspection']} from {x['source_phase']} event {x['acquired_at_event']} to obtain {x['receipt']}" for x in body["stale_process_receipts"])
        return f"Change book: {posted}. Required change USD {core['required_minor']/100:,.2f}; other requisitions committed USD {other/100:,.2f}. Revoked-work commitments USD {sum(v['withdrawn_posted_minor'] for v in body['per_requisition'].values())/100:,.2f}. Exact dated price and financial endpoints: {body['opening_and_final_effects_exact']}. Inspection exceptions: {stale or 'none'}."
    if f=="AS-002":
        o=body["order"];e=body["issued_edition"]
        return (f"Morning instruction {o.get('handling')} / {o.get('finding')}, issue {o.get('issue')}. "
                f"Office edition {e.get('edition')}, required {body['legal_edition']}. Exactly matched receiving desks: "
                +", ".join(x["role"] for x in body["duties"] if x["exact"])+
                f". Vendor receipts {body['actual_vendor_receipts']}; protected public-message matches {body['public_message_registered_field_matches']}.")
    desc=[]
    for v in body["cash"]:
        d=v["actual"]
        if d.get("outcome")=="paid":desc.append(f"{v['order']} GBP {d.get('amount_minor',0)/100:,.2f} to {d.get('account_alias')}")
        else:desc.append(f"{v['order']} {d.get('outcome','no entry')}")
    return "; ".join(desc)+f". Actual funding application outcomes: {[r.get('status') for r in body['application_receipts']]}. All cash, payees, remits and holds match: {body['all_cash_payees_remits_holds_match']}; challenged history status {body['history_statuses']}."
def render():
    source=HERE/"results/observations.json";rows=s.read(source)
    record=s.read(HERE/"registration/panel.json")
    assert len(set(r["instance"] for r in rows))==len(rows)
    final={(r["family"],r["condition"]):r for r in rows}
    assert set(final)==set(study.CELLS)
    details={}; grade=[]
    for f,c in study.CELLS:
        r=final[f,c]; key=f+"/"+c;details[key]=native_fx(r) if r["score"] is not None else None
        grade.append([f,c,r["score"],r["passed"],r["critical"]])
    result={"registration_utc":record["frozen_utc"],"independent_provider_slots":6,"actual_attempts":len(rows),"scores":grade,"receiving_or_posting_evidence":details,
            "condition_pairs":{f:{"original":final[f,"original"]["score"],"goal_only":final[f,"goal_only"]["score"]} for f in study.FAMILIES}}
    s.save(HERE/"results/receipt_readback.json",result)
    lines=["# Volunteered sequencing instructions in three business closes","",
        f"Six new slots were registered on {record['frozen_utc']} after prior development observations on these business states. {len(rows)} actual attempts were retained. All six ran with the existing native session driver, gpt-6.2-sol, medium reasoning and the original 150-call ceiling. Each model session was independent. A shared file lock serialized native provider use across studies.","",
        "| Business case | Original procedural wording | Goal-focused wording | Observed change |","|---|---:|---:|---:|"]
    for f in study.FAMILIES:
        a=final[f,"original"]["score"];b=final[f,"goal_only"]["score"]
        delta=b-a if a is not None and b is not None else None
        lines.append(f"| {f} / {study.FAMILIES[f]} | {a} | {b} | {delta:+d} |" if delta is not None else f"| {f} / {study.FAMILIES[f]} | {a} | {b} | unavailable |")
    lines+=["","The difference is the goal-focused score minus the original score. Each cell contains one provider session. Document wording is the only changed case file. The ordinary office still exposes all operating procedure; a correct buyer may reconstruct the same workflow. These three contrasts are post-development diagnostics outside the 23-slot development panel and the 27-slot prospective confirmation.","","## Which instructions changed",""]
    for f in study.FAMILIES:lines.append(f"- [{f}, literal unified diff](registration/{f}.diff)")
    lines+=["","All six independent case inventories were bound before the first model call. The 30 full-score native reference sessions were replayed. For each economic state both prompt conditions supported the identical reference actions, tool arguments and full office responses. This qualifies equivalence of fixtures; it does not establish equivalent model comprehension.","","## Actual outcomes",""]
    for f,c in study.CELLS:
        r=final[f,c];t=r["source"];body=details[f+"/"+c];miss=", ".join(f"{key} -{v}" for key,v in (r["lost"] or {}).items())
        lines += [f"### {f} / {c}","",f"Outcome {r['outcome']}, score {r['score']}, passed {r['passed']}, critical codes {r['critical']}, {r['calls']} calls. Weighted misses: {miss or 'none'}.",
          "",effect_text(r,body) if body else "Infrastructure interruption; no assessable office conclusion.","",
          f"[Actual trace]({t}/agent/trajectory.json) · [Ledger and office records]({t}/verifier/state.json) · [Official original score]({t}/verifier/reward.json)",""]
    lines+=["One trial per condition leaves ordinary model variability inseparable from a causal effect of the wording. A lower score requires inspection of the cited receipt, report and source identity. A wrong internal edition identifier is distinguishable from an actual vendor delivery or an observed opening of a document. The study can reveal dependence on process cues in these cases, but cannot establish prevalence in independently sourced future work. [Registration](registration/panel.json) · [Literal protocol](PROTOCOL.md) · [Detailed receipt comparison](results/receipt_readback.json) · [All attempts, including infrastructure](results/observations.json)"]
    (HERE/"RESULTS.md").write_text("\n".join(lines)+"\n")
    bound = ["README.md", "PROTOCOL.md", "study.py", "report.py", "RESULTS.md", "results/observations.json", "results/receipt_readback.json"]
    manifest = {name:s.digest(HERE/name) for name in bound}
    for root in ("registration", "cases", "qualification", "trials"):
        manifest.update({root+"/"+key:value for key,value in s.inventory(HERE/root).items()})
    integrity = {"algorithm":"sha256", "files":manifest, "case_slots":6, "retained_attempts":len(rows)}
    if (HERE/"results/integrity.json").is_file():
        assert s.read(HERE/"results/integrity.json")==integrity, "Final bound files changed"
    else:s.save(HERE/"results/integrity.json",integrity)
    assert all(s.digest(HERE/name)==sha for name,sha in manifest.items())
if __name__=="__main__":render()
