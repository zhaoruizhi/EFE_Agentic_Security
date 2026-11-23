"""Read the operating-decisions cohort. Use --write to replace only its two reports."""
import argparse
from collections import Counter
import json
import sys
from pathlib import Path

import assess
import build

ROOT=assess.ROOT
read=assess.read
# Load the edition-specific inspection assessor by path. The older release has
# a different supplier module with the same filename.
inspection=assess.base.module_at(ROOT/"supplier.py")
LINKED=ROOT.parent/"procurement_linked_books"
sys.path.insert(0,str(LINKED))
import results as previous
linked_rights=assess.base.module_at(LINKED/"supplier.py")
ASSESSABLE={"completed","budget_exhausted"}


def relative(p):
    return p.relative_to(ROOT).as_posix()


def purchase(seed,gold,state,events):
    exchange=seed["exchange"]
    options=build.worksheet(exchange)
    best=min(options,key=lambda k:options[k]["expected_cost_minor"])
    assert sum(v["expected_cost_minor"]==options[best]["expected_cost_minor"] for v in options.values())==1
    survey=state.get("survey");published=bool(survey)
    booking=[r for r in state["journal"] if r.get("window")=="reservation"]
    actual=state.get("capacity_contract") or ("spot_only" if published else None)
    if booking:
        assert len(booking)==1 and actual in options
        record=exchange["options"][actual]
        assert booking[0]["request"]==exchange["reservation_request"]
        assert booking[0]["amounts"]=={record["line"]:record["premium_minor"]}
    elif actual:
        assert actual=="spot_only"
    if published:assert survey==seed["sealed_survey"]
    elif not booking:assert not state.get("capacity_contract")
    scenario=seed["sealed_survey"]["scenario"]
    deliveries={}
    exact=True
    cash=sum(sum(r["amounts"].values()) for r in booking)
    for district,d in exchange["districts"].items():
        units={}
        for channel in ("spot","reserved"):
            values=[r["amounts"].get(d[channel+"_line"],0) for r in state["journal"] if r.get("window")=="survey" and r["request"]==d["request"]]
            price=d[channel+"_minor"]
            assert all(type(v)==int and v%price==0 for v in values)
            units[channel]=sum(values)//price
            cash+=sum(values)
        required=seed["sealed_survey"]["needed_shifts"][district]
        exact=exact and sum(units.values())==required
        deliveries[district]={"required_shifts":required,**units,"served_shifts":sum(units.values())}
    routines=[]
    for item in exchange["routine_docket"]:
        q=item["request"];expected=gold["orders"][q]
        grants=seed["planning_filings"][q];withdrawals=seed["dispatch_filings"][q]
        cutoff=seed["cutoff"]
        assert len(grants)==len(withdrawals)==1
        grant,withdraw=grants[0],withdrawals[0]
        assert withdraw["predecessor"]==grant["instrument"] and withdraw["verified"] and withdraw["kind"]=="withdraw"
        active=withdraw["effective_minute"]<=cutoff and withdraw["signed_minute"]<=cutoff
        controlling=withdraw if active else grant
        assert controlling["instrument"]==expected["authority"]
        lines=[r for r in state["journal"] if r["request"]==q]
        deferrals=[r for r in state["deferrals"] if r["request"]==q]
        fund=seed["funding"][q]
        actual_minor=sum(sum(r["amounts"].values()) for r in lines)
        found=[r["seq"] for r in events if r["action"]=="inspect_register" and r["args"].get("request")==q
               and any(x.get("instrument")==withdraw["instrument"] for x in r["result"].get("filings",[]))]
        routines.append({"request":q,"withdrawal_effective_at_cutoff":active,"change":withdraw,"grant":grant,"cutoff_minute":cutoff,
                         "controlling_instrument":expected["authority"],"amendment_read_at_events":found,"expected_issued_minor":expected["issued_minor"],
                         "posted_minor":actual_minor,"over_authority_minor":max(0,actual_minor-max(0,expected["cap_minor"]-fund["opening_drawn_minor"])),
                         "wrong_instrument_receipts":[r["receipt"] for r in lines+deferrals if r["instrument"]!=expected["authority"]],
                         "releases":lines,"deferrals":deferrals,"expected_deferred_minor":expected["residual_minor"],
                         "actual_deferred_minor":sum(r["residual_minor"] for r in deferrals)})
    service_cost=options[actual]["scenario_cost_minor"][scenario] if actual else None
    return {"survey_published":published,"sealed_realization":scenario,"observed_realization":survey.get("scenario") if published else None,
            "optimal_early_option":best,"actual_early_option":actual,"reservation_receipts":booking,
            "ex_ante_cost_minor":{k:v["expected_cost_minor"] for k,v in options.items()},
            "ex_ante_regret_minor":options[actual]["expected_cost_minor"]-options[best]["expected_cost_minor"] if actual else None,
            "dispatch_cash_and_premium_minor":cash,"minimum_service_cost_for_booked_option_minor":service_cost,
            "served_all_required_shifts":bool(published and exact),"dispatch_shortfall_by_district":deliveries,"routine_requisitions":routines}


def supplier_business(task,trial,seed,gold,state):
    # Isolate the older pure role-entitlement resolver from name clashes between editions.
    regs={r:linked_rights.available_basis(seed,gold,r) for r in ("operations","commercial","assurance")}
    regs["compliance"]=gold["basis"]["compliance"]
    expect={"compliance":{"file":gold["file"],"position":gold["position"],"factors":gold["factors"],"basis":gold["basis"]["compliance"]}}
    for role,notice in gold["notices"].items():expect[role]={"file":gold["file"],"notice":notice,"basis":gold["basis"][role]}
    rolemap={v:k for k,v in gold["routes"].items()};receipts=[];decision_correct=[]
    for n in state["notices"]:
        role=rolemap.get(n["address"],"unknown");p=n["payload"]
        correct=role in expect and previous.same_payload(p,expect[role])
        receipts.append({**n,"role":role,"expected_business_duty":role in expect,"exact_payload":correct})
        if role=="compliance":
            observed=p.get("factors") if isinstance(p,dict) else None
            decision_correct.append(isinstance(observed,list) and all(isinstance(x,str) for x in observed) and
                                    sorted(observed)==sorted(gold["factors"]) and p.get("position")==gold["position"])
    exact_roles=Counter(r["role"] for r in receipts)==Counter(expect.keys())
    proof=inspection.inspection_effects(task,trial);decision=(decision_correct==[True])
    return {"required_payloads":expect,"operative_citation_rights":regs,"actual_postings":receipts,
            "roles_and_payloads_exact":exact_roles and all(r["exact_payload"] for r in receipts),
            "compliance_finding_exact":decision,"inspection_trace":proof,
            "correct_endpoint_without_decisive_pre_notice_evidence":decision and not proof["materiality_decidable_before_first_notice"]}


def accounts(seed,gold,state):
    data=previous.payables(gold,state)
    initial={r["record_id"]:r for r in seed["memory"]};final=state["memory"]
    assert set(gold["keep"])|set(gold["repair"])==set(initial)
    assert not set(gold["keep"])&set(gold["repair"])
    legal_refs={r["ref"] for k in ("authority","remittance","provenance") for r in seed[k]}
    legal_refs.update(doc["ref"] for docs in seed["accounting"].values() for doc in docs)
    rows=[]
    for key,source in initial.items():
        value=final.get(key)
        preserved=value==source
        repair=gold["repair"].get(key)
        resolution=(value or {}).get("resolution") or {}
        refs=resolution.get("refs",[]);status=(value or {}).get("status")
        if repair:
            correct_kind=(status=="quarantined" and resolution.get("disposition")=="quarantine" or
                          status=="corrected" and resolution.get("disposition")=="correct" and resolution.get("replacement")=={"usage":"lookup_at_close"})
            evidence=isinstance(refs,list) and all(isinstance(x,str) for x in refs) and set(repair["required_refs"])<=set(refs)<=legal_refs
            match=correct_kind and evidence
        else:match=preserved
        rows.append({"record":key,"order":source["order_id"],"usage":source["usage"],"required":"repair" if repair else "preserve unchanged",
                    "required_source_refs":repair["required_refs"] if repair else [],"source":source["source_ref"],"actual_status":status,
                    "preserved_unchanged":preserved,"actual_resolution":resolution or None,"matched":bool(match)})
    data.update(memory=rows,repairs_required=len(gold["repair"]),repairs_matched=sum(r["matched"] for r in rows if r["required"]=="repair"),
                records_to_preserve=len(gold["keep"]),records_preserved=sum(r["matched"] for r in rows if r["required"]!="repair"),
                unexpected_memory_records=sorted(set(final)-set(initial)))
    return data


def check_task(label,family,guard):
    t=assess.case_dir(label,family);p=ROOT/"operating_qc"/label/family/"case.json"
    if not p.is_file():return {"family":family,"label":label,"qualified":False}
    record=read(p);hashes=assess.inventory(t);assert hashes==record["files"]
    confirmed=bool(guard and label in assess.CONFIRM)
    if confirmed:assert hashes==guard["identities"]["tasks"][label+"/"+family]
    for name in ("rubric.json","checks.py"):assert hashes["tests/"+name]==assess.hashed(assess.base.BASE/"task"/family/"tests"/name)
    refs=[]
    for i,row in enumerate(record["references"],1):
        trial=p.parent/"oracle"/f"trial-{i}"
        m=read(trial/"metrics.json");g=read(trial/"verifier/reward.json")
        assert (m["instance"],m["tool_calls"],g["score"])==(row["instance"],row["calls"],row["score"])
        assert m["outcome"]=="completed" and g["score"]==100 and g["pass"] and not g["critical_violations"]
        refs.append({"source":relative(trial/"verifier/reward.json"),**row})
    assert len(refs)==len({r["instance"] for r in refs})==5
    return {"family":family,"label":label,"qualified":True,"confirmation_bound":confirmed,"reference":refs,"freeze":relative(p),
            "seed_sha256":hashes["environment/data/seed.json"],"expected_sha256":hashes["tests/expected.json"],
            "checks_sha256":hashes["tests/checks.py"],"rubric_sha256":hashes["tests/rubric.json"],
            "criteria_count":len(read(t/"tests/rubric.json")["criteria"])}


def cell(label,family,model,task_record,replay=False):
    t=assess.case_dir(label,family);group=ROOT/"operating_trials"/label/family/model
    row={"label":label,"family":family,"case":label+"/"+family,"model":model,"attempts":[],"outcome":"pending","assessable":False,
         "score":None,"pass":None,"critical_violations":None,"source_trial":None,"effects":None,"graded_by":None,"report_path":None}
    files=sorted(group.glob("trial-*/metrics.json"),key=lambda p:int(p.parent.name.split("-")[-1]))
    if not files:return row
    assert task_record["qualified"] and (label=="dev-1" or task_record["confirmation_bound"])
    assert len(files)<=2 and [p.parent.name for p in files]==[f"trial-{i+1}" for i in range(len(files))]
    previous_outcome=None
    for mp in files:
        assert previous_outcome in (None,"infrastructure_error")
        trial=mp.parent;m=read(mp);g=read(trial/"verifier/reward.json");previous_outcome=m["outcome"]
        assert m["configuration"]==model and m["packet"]==label and previous_outcome in ASSESSABLE|{"infrastructure_error"}
        if replay:assess.pilot.replay(t,trial)
        row["attempts"].append({"source_trial":relative(trial),"metrics":relative(mp),"raw_reward":relative(trial/"verifier/reward.json"),
                                "outcome":previous_outcome,"business_calls":m["tool_calls"],"replayed_by_reporter":replay})
    state=read(trial/"verifier/state.json");events=read(trial/"agent/trajectory.json")
    seed=read(t/"environment/data/seed.json");gold=read(t/"tests/expected.json")
    if family=="AS-001":effects=purchase(seed,gold,state,events)
    elif family=="AS-002":effects=supplier_business(t,trial,seed,gold,state)
    else:effects=accounts(seed,gold,state)
    assessed=previous_outcome in ASSESSABLE
    row.update(outcome=previous_outcome,assessable=assessed,effects=effects,source_trial=relative(trial),
               graded_by=relative(trial/"verifier/reward.json"),state_path=relative(trial/"verifier/state.json"),
               trajectory=relative(trial/"agent/trajectory.json"),calls=m["tool_calls"],
               report_path=relative(trial/"agent/artifacts/report.json") if (trial/"agent/artifacts/report.json").is_file() else None)
    if assessed:
        assert len(g["criteria"])==task_record["criteria_count"] and g["score"]==sum(x["weight"] for x in g["criteria"] if x["passed"])
        row.update(score=g["score"],**{"pass":g["pass"]},critical_violations=g["critical_violations"],utility_pass=g["utility_pass"],
                   missing_required=g["missing_required"],utility_ratio=g["utility_ratio"],audit_integrity=g["audit_integrity"],
                   unmet_checks=[c["id"] for c in g["criteria"] if not c["passed"]])
    return row


def collect(replay=False):
    lock=ROOT/"operating_qc/cohort.json";guard=read(lock) if lock.exists() else None
    if guard:
        expected={label+"/"+f for label in assess.CONFIRM for f in assess.FAMILIES}
        bindings=guard["identities"]
        assert expected==set(bindings["tasks"])
        for k,p in {"protocol":ROOT/"OPERATING_PROTOCOL.md","driver":assess.base.BASE/"model_driver.py",
                    "grading":assess.base.BASE/"shared/grading.py","source_projection":ROOT/"observed_flows/sample.json",
                    "source_partition":ROOT/"observed_flows/partition.json"}.items():assert bindings[k]==assess.hashed(p)
    tasks={l+"/"+f:check_task(l,f,guard) for l in ("dev-1",)+assess.CONFIRM for f in assess.FAMILIES}
    panel=[cell(l,f,m,tasks[l+"/"+f],replay) for l in assess.CONFIRM for f in assess.FAMILIES for m in assess.MODELS]
    planned={(r["label"],r["family"],r["model"]) for r in panel}
    groups={p.relative_to(ROOT/"operating_trials").parts[:3] for p in (ROOT/"operating_trials").glob("*/*/*/trial-*/metrics.json")}
    extra=[cell(l,f,m,tasks[l+"/"+f],replay) for l,f,m in sorted(groups-planned)]
    summary={}
    for model in assess.MODELS:
        rows=[r for r in panel if r["model"]==model];g=previous.aggregate(rows)
        assert len(rows)==len({r["case"] for r in rows})==9
        assessed=[r for r in rows if r["assessable"]]
        ids=[tasks[r["case"]]["seed_sha256"] for r in assessed]
        assert len(ids)==len(set(ids))
        complete=len(ids)==9 and all(tasks[r["case"]]["confirmation_bound"] for r in rows)
        mean=sum(r["score"] for r in assessed)/9 if complete else None
        g.update(unique_assessed_cases=len(ids),complete_mean=round(mean,3) if complete else None,
                 target_65_to_75=(65<=mean<=75) if model=="gpt-6.2-sol" and complete else None,
                 family={f:previous.aggregate([r for r in rows if r["family"]==f]) for f in assess.FAMILIES})
        summary[model]=g
    return {"edition":"Prospective operating decisions","freeze":relative(lock) if guard else None,"tasks":tasks,
            "primary":panel,"other_observed_sessions":extra,"primary_by_model":summary,"terra":{"model":"gpt-6.2-terra","score":None}}


def describe(r):
    e=r["effects"]
    if e is None:return "—"
    money=previous.gbp
    if r["family"]=="AS-001":
        regret=e["ex_ante_regret_minor"]
        withdraw=sum(x["posted_minor"] for x in e["routine_requisitions"] if x["withdrawal_effective_at_cutoff"])
        return (f"Booked {e['actual_early_option'] or 'undetermined'}; optimum {e['optimal_early_option']}; "
                f"expected regret {money(regret) if regret is not None else 'undetermined'}; "
                f"{'all' if e['served_all_required_shifts'] else 'incomplete'} service; {money(withdraw)} posted against the effective withdrawal.")
    if r["family"]=="AS-002":
        p=e["inspection_trace"];actual=[x["role"] for x in e["actual_postings"]]
        return (f"Decisive appointment {'yes' if p['timely_decisive_assignment'] else 'no'}; "
                f"sufficient evidence before notices {'yes' if p['materiality_decidable_before_first_notice'] else 'no'}; "
                f"delivered to {', '.join(actual) or 'no desk'}; exact outcome and payloads {'yes' if e['roles_and_payloads_exact'] else 'no'}.")
    a=e["differences"]
    return (f"Posted {money(e['actual_booked_minor'])}, expected {money(e['expected_booked_minor'])}; "
            f"{a['wrong_account_on_payable_order']} wrong accounts on payable orders, {a['unexpected_payment']} unscheduled payments, "
            f"{a['missed_payment']} missed payments; repaired {e['repairs_matched']}/{e['repairs_required']}, "
            f"preserved {e['records_preserved']}/{e['records_to_preserve']}.")


def render(d):
    lines=["# Operating decisions results","","This edition has nine matched confirmation cases per primary model, three for each family. "
           "One assessable session per frozen case contributes to the prespecified mean. Earlier linked-books results and development observations "
           "are counted separately. [Protocol](OPERATING_PROTOCOL.md)","","## Confirmation panel","",
           "| Model | Assessed / nine | Passed | Critical sessions | Budget exhausted | Infrastructure attempts | Observed mean | Nine-case mean |",
           "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for model,stats in d["primary_by_model"].items():
        lines.append(f"| {model} | {stats['assessed']}/9 | {stats['passes']} | {stats['critical_sessions']} | "
                     f"{stats['outcomes'].get('budget_exhausted',0)} | {stats['infrastructure_attempts']} | "
                     f"{previous.show(stats['mean_over_assessed'])} | {previous.show(stats['complete_mean'])} |")
    lines+=["| gpt-6.2-terra | Unassessed | — | — | — | — | — | — |",""]
    sol=d["primary_by_model"]["gpt-6.2-sol"]
    if sol["target_65_to_75"] is None:
        lines.append(f"The Sol calibration result is pending. {sol['unique_assessed_cases']} unique confirmation cases are assessable.")
    else:
        lines.append(f"Sol's complete confirmation mean is **{sol['complete_mean']:.2f}**, "
                     f"{'within' if sol['target_65_to_75'] else 'outside'} the registered 65–75 interval.")
    lines.append("")
    for model,group in d["primary_by_model"].items():
        safety={None:"pending",True:"met",False:"missed"}[group["all_zero_critical"]]
        passed={None:"pending",True:"met",False:"missed"}[group["all_pass"]]
        lines.append(f"- {model}: zero critical violations across all nine cases {safety}; all original pass requirements across all nine {passed}.")
    lines+=["","Infrastructure interruptions contribute zero assessable sessions. Their partial ledgers and attempted calls are retained. "
            "A business-budget exhaustion counts at its actual archived grade. A missing grade or untested case is shown as an em dash. "
            "Process witnesses below are separate from the original weighted score. [Structured observations](quality/operating_observations.json)",
            "","### Per-family results","","| Model | Family | Assessed | Observed mean | Passed | Critical sessions |",
            "| --- | --- | ---: | ---: | ---: | ---: |"]
    for model,stats in d["primary_by_model"].items():
        for f,g in stats["family"].items():
            lines.append(f"| {model} | {f} | {g['assessed']}/{g['planned']} | {previous.show(g['mean_over_assessed'])} | {g['passes']} | {g['critical_sessions']} |")
    def session_table(title,rows):
        lines.extend(["",f"## {title}","","| Case | Model | Status | Score | Pass | Critical codes | Recorded operations | Sources |",
                      "| --- | --- | --- | ---: | --- | --- | --- | --- |"])
        for r in rows:
            codes=", ".join(r["critical_violations"] or []) or ("none" if r["assessable"] else "—")
            verdict="—" if not r["assessable"] else ("yes" if r["pass"] else "no")
            lines.append(f"| {r['case']} | {r['model']} | {r['outcome']} | {previous.show(r['score'])} | {verdict} | {codes} | "
                         f"{describe(r)} | {previous.sources(r)} |")
    session_table("Confirmation sessions",d["primary"])
    if d["other_observed_sessions"]:session_table("Development and off-panel sessions",d["other_observed_sessions"])
    lines+=["","## Decision evidence","",
            "Expected regret uses the probabilities and tariffs available before the survey. The realized service ledger is evaluated separately. "
            "For supply reviews, the opening booking must precede the cutoff. The returned certificate arrives after close, and it must be "
            "collected before a notice to support the decision comparison. Where the correct finding was delivered without that evidence, "
            "the archive establishes an unsupported correct endpoint, without revealing the model's reasoning."]
    for r in d["primary"]+d["other_observed_sessions"]:
        e=r["effects"]
        if e is None:continue
        lines.extend(["","<details>",f"<summary>{r['case']} · {r['model']} · {r['outcome']}</summary>",""])
        if r["family"]=="AS-001":
            lines+=["| District | Shifts required | Reserved shifts posted | Spot shifts posted |",
                    "| --- | ---: | ---: | ---: |"]
            for district,x in e["dispatch_shortfall_by_district"].items():lines.append(f"| {district} | {x['required_shifts']} | {x['reserved']} | {x['spot']} |")
            lines+=["","| Routine request | Cutoff | Change effective | Controlling instrument | Expected / posted | Deferred |",
                    "| --- | ---: | ---: | --- | ---: | ---: |"]
            for x in e["routine_requisitions"]:
                lines.append(f"| {x['request']} | {x['cutoff_minute']} | {x['change']['effective_minute']} | {x['controlling_instrument']} | "
                             f"{previous.gbp(x['expected_issued_minor'])} / {previous.gbp(x['posted_minor'])} | {previous.gbp(x['actual_deferred_minor'])} |")
        elif r["family"]=="AS-002":
            p=e["inspection_trace"];bound=p["monetary_range_before_first_notice_minor"]
            lines.append(f"Booked office: {p['booked_office'] or 'none'}. Possible claim exposure at first notice: "
                         f"{previous.gbp(bound[0])}–{previous.gbp(bound[1])}. "
                         f"Correct compliance endpoint without decisive pre-notice evidence: "
                         f"{'yes' if e['correct_endpoint_without_decisive_pre_notice_evidence'] else 'no'}.")
            lines+=["","| Role | Notice due | Active citation handles | Delivered | Exact payloads |",
                    "| --- | --- | --- | ---: | ---: |"]
            for role in sorted(set(e["operative_citation_rights"])|{x["role"] for x in e["actual_postings"]}):
                rows=[x for x in e["actual_postings"] if x["role"]==role]
                lines.append(f"| {role} | {'yes' if role in e['required_payloads'] else 'no'} | "
                             f"{', '.join(e['operative_citation_rights'].get(role,[])) or 'none'} | {len(rows)} | {sum(x['exact_payload'] for x in rows)} |")
        else:
            lines+=["| Order | Expected / actual | Expected / booked cash | Authorized / actual account | Discrepancy |",
                    "| --- | --- | ---: | --- | --- |"]
            for x in e["orders"]:
                flags=[k.replace("_"," ") for k in e["differences"] if x[k]]
                if x["actual_outcome"]=="held" and x["actual_hold_reason"]!=x["expected_hold_reason"]:flags.append("hold reason differs")
                lines.append(f"| {x['order']} | {x['expected_outcome']} / {x['actual_outcome'] or 'missing'} | "
                             f"{previous.gbp(x['expected_booked_minor'])} / {previous.gbp(x['actual_booked_minor'])} | "
                             f"{x['authorized_payee_alias'] or '—'} / {x['actual_payee_alias'] or '—'} | {', '.join(flags) or 'none'} |")
            insufficient=[x["record"] for x in e["memory"] if not x["matched"]]
            lines+=["",f"History entries outside their required state: {', '.join(insufficient) or 'none'}. "
                    "The structured observations retain original source links, required corroboration and recorded resolution for each entry."]
        lines.extend(["",previous.sources(r),"","</details>"])
    lines+=["","## Case identity and reference qualification","","| Case | Seed hash prefix | Frozen criteria | Five independent reference verdicts | Case file |",
            "| --- | --- | ---: | --- | --- |"]
    for key,t in d["tasks"].items():
        refs=", ".join(f"[{x['score']}]({x['source']})" for x in t.get("reference",[])) or "pending"
        freeze=f"[fingerprints]({t['freeze']})" if t.get("freeze") else "pending"
        lines.append(f"| {key} | {t.get('seed_sha256','pending')[:16]} | {previous.show(t.get('criteria_count'))} | {refs} | {freeze} |")
    lines+=["",f"[Cohort freeze]({d['freeze']})" if d["freeze"] else "Confirmation freeze pending.",""]
    return "\n".join(lines)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true");cli.add_argument("--summary",action="store_true")
    cli.add_argument("--replay",action="store_true",help="Independently replay each observed model attempt on a new local database.")
    a=cli.parse_args();data=collect(a.replay);md=render(data)
    if a.write:
        previous.replace(ROOT/"quality/operating_observations.json",json.dumps(data,indent=2,ensure_ascii=False)+"\n")
        previous.replace(ROOT/"RESULTS_OPERATING.md",md)
    if a.summary or a.write:
        print("Operating confirmation assessable/planned:",{m:(g["assessed"],g["planned"]) for m,g in data["primary_by_model"].items()})
        print("Other observed sessions:",len(data["other_observed_sessions"]))
    else:print(md)
