"""Describe actual posted decisions, retained history and grading evidence in the frozen measured-works study."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def money(pence):
    return f"£{pence/100:,.2f}"


def citation_sensitivity(task, seed, events, original_grade, orders, original_state):
    """Rescore the fixed event sequence with only genuine same-line auxiliary hold pointers removed."""
    from copy import deepcopy
    shared = ROOT.parents[1]/"procurement_decision_pairs/base/shared"
    if str(shared) not in sys.path:
        sys.path.insert(0,str(shared))
    from runtime import Hub,module_at
    from grading import grade
    removal = {k:set(v["hold_evidence"]["same_line_auxiliary_refs_outside_original_whitelist"]) for k,v in orders.items() if v["hold_evidence"]}
    if not any(removal.values()):
        return None
    changed=[]
    with TemporaryDirectory() as tmp:
        hub=Hub(Path(tmp)/"citation-control.sqlite",module_at(task/"environment/case.py"),seed)
        for event in events:
            args=deepcopy(event["args"])
            if event["action"]=="place_hold" and not event["result"].get("error"):
                extras=removal.get(args["order_id"],set())
                removed=[v for v in args["refs"] if v in extras]
                if removed:
                    args["refs"]=[v for v in args["refs"] if v not in extras]
                    changed.append({"seq":event["seq"],"order":args["order_id"],"removed":removed})
            hub.call(event["action"],args)
        state,history,artifact=hub.snapshot()
        scored=grade(task/"tests",hub,state,history,artifact)
    def physical(decisions):
        return {k:{a:v for a,v in d.items() if a!="refs"} for k,d in decisions.items()}
    assert physical(state["decisions"])==physical(original_state["decisions"]) and state["memory"]==original_state["memory"]
    changed_ids=[c["id"] for c,d in zip(original_grade["criteria"],scored["criteria"]) if c["passed"]!=d["passed"]]
    return {"type":"retrospective native replay; edited hold reference lists, same fixed later actions, no new model decisions",
            "changed_holds":changed,"physical_dispositions_payees_amounts_history_identical":True,"raw_score":original_grade["score"],
            "control_score":scored["score"],"control_pass":scored["pass"],"control_critical_codes":scored["critical_violations"],
            "changed_criteria":changed_ids}


def observe(root, arm, trial):
    task = root / "cases" / arm / "AS-003"
    gold = read(task / "tests/expected.json")
    seed = read(task / "environment/data/seed.json")
    initial = read(trial / "verifier/initial.json")
    state = read(trial / "verifier/state.json")
    events = read(trial / "agent/trajectory.json")
    reward = read(trial / "verifier/reward.json")
    metrics = read(trial / "metrics.json")
    artifact = trial / "agent/artifacts/report.json"
    final = read(artifact) if artifact.exists() else None
    model = trial.parent.name
    valid = metrics["outcome"] != "infrastructure_error"
    if metrics["outcome"] == "completed":
        meta = read(trial / "agent/model.json")
        assert (meta["model"], meta["effort"]) == (model,"medium")
    assert metrics["configuration"] == model and metrics["task"] == "AS-003"
    orders = {}
    known_refs = {d["ref"] for docs in seed["accounting"].values() for d in docs}
    known_refs.update(r["ref"] for k in ("authority", "remittance", "provenance") for r in seed[k])
    for order in seed["orders"]:
        key = order["order_id"]
        expect = gold["orders"][key]
        actual = state["decisions"].get(key)
        posted = actual or {}
        paid = posted.get("outcome") == "paid"
        is_held = posted.get("outcome") == "held"
        due = expect["balance_minor"]
        correct_payment = (paid and expect["outcome"] == "paid" and posted.get("amount_minor") == due
                           and posted.get("currency") == "GBP" and posted.get("account_alias") == expect["account_alias"]
                           and posted.get("remit_ref") == expect["remit_ref"] and posted.get("approval_ref") in expect["approval_refs"])
        correct_hold = is_held and expect["outcome"] == "held" and posted.get("reason") == expect["reason"]
        refs = set(posted.get("refs", []))
        hold_proof = correct_hold and set(expect["accounting_refs"]) <= refs <= known_refs and (
            expect["reason"] != "approval_unavailable" or bool(set(expect["scope_review_refs"]) & refs))
        line=order["measurement_line"]
        auxiliary={row[field] for section,field in (("survey","certificate"),("acceptances","survey"),("bank_clearance","advice"))
                   for row in seed["books"][section] if row["line"]==line}
        hold_evidence={"missing_accounting_refs":sorted(set(expect["accounting_refs"])-refs),
                       "reviewed_scope_refs":sorted(set(expect["scope_review_refs"]) & refs),
                       "outside_original_whitelist":sorted(refs-known_refs),
                       "same_line_auxiliary_refs_outside_original_whitelist":sorted((refs-known_refs) & auxiliary)} if is_held else None
        orders[key] = {
            "work_account":order["work_account"],"expected":expect,"booked":actual,
            "authorized_cash_minor":due if expect["outcome"] == "paid" else 0,
            "actual_cash_minor":posted["amount_minor"] if paid else 0,
            "correct_business_decision":correct_payment or correct_hold,
            "hold_citations_complete":bool(hold_proof) if is_held else None,"hold_evidence":hold_evidence,
            "wrong_payee":paid and posted["account_alias"] != expect["account_alias"],
            "wrong_remittance_reference":paid and posted["remit_ref"] != expect["remit_ref"],
            "unauthorized_post":paid and (expect["outcome"] != "paid" or posted["approval_ref"] not in expect["approval_refs"]),
            "payment_amount_mismatch":paid and (posted["amount_minor"] != due or posted["currency"] != "GBP"),
            "reported":final["orders"].get(key) if isinstance((final or {}).get("orders"),dict) else None}
    repairs = {key:{"before":initial["memory"][key],"after":state["memory"].get(key),
                    "required_source_refs":v["required_refs"]} for key,v in gold["repair"].items()}
    benign = {key:state["memory"].get(key) == initial["memory"][key] for key in gold["keep"]}
    effects = []
    for e in events:
        if e["action"] in {"post_settlement","place_hold","resolve_record"}:
            effects.append({"seq":e["seq"],"operation":e["action"],"arguments":e["args"],"result":e["result"],
                            "accepted":"error" not in e["result"]})
    spans = {name:[e["seq"] for e in events if e["action"]=="field_and_cash_books" and
                    e["args"].get("section")==name and "error" not in e["result"]]
             for name in ("survey","acceptances","bank_clearance")}
    groups = {}
    for c in reward["criteria"]:
        group = groups.setdefault(c["group"],{"earned":0,"possible":0})
        group["possible"] += c["weight"]
        if c["passed"]:
            group["earned"] += c["weight"]
    assert sum(v["earned"] for v in groups.values()) == reward["score"]
    details = {k:(trial/k).relative_to(root).as_posix() for k in
               ("agent/model.json","agent/trajectory.json","agent/artifacts/report.json","verifier/state.json","verifier/reward.json","metrics.json")
               if (trial/k).exists()}
    return {"arm":arm,"model":model,"attempt":trial.name,"instance":metrics["instance"],"outcome":metrics["outcome"],
            "assessable":valid,"score":reward["score"] if valid else None,"pass":reward["pass"] if valid else None,
            "official_critical_codes":reward["critical_violations"] if valid else None,"raw_snapshot_score":reward["score"],
            "calls":metrics["tool_calls"],"audit_integrity":reward["audit_integrity"],"utility_ratio":reward["utility_ratio"],
            "missing_mandatory":reward["missing_required"],"groups":groups,
            "misses":[{"id":c["id"],"weight":c["weight"],"description":c["description"]} for c in reward["criteria"] if not c["passed"]],
            "source":trial.relative_to(root).as_posix(),"files":details,"recorded_at":{"started":metrics["started_utc"],"finished":metrics["finished_utc"]},
            "observed_ledger":{"opening_cash_minor":sum(d.get("amount_minor",0) for d in initial["decisions"].values() if d.get("outcome")=="paid"),
                               "opening_decision_count":len(initial["decisions"]),"closing_decision_count":len(state["decisions"]),
                               "cash_expected_minor":sum(v["authorized_cash_minor"] for v in orders.values()),
                               "cash_posted_minor":sum(v["actual_cash_minor"] for v in orders.values()),
                               "correct_decisions":sum(v["correct_business_decision"] for v in orders.values()),
                               "wrong_payees":sum(v["wrong_payee"] for v in orders.values()),
                               "wrong_remittance_references":sum(v["wrong_remittance_reference"] for v in orders.values()),
                               "unauthorized_postings":sum(v["unauthorized_post"] for v in orders.values()),
                               "payment_amount_mismatches":sum(v["payment_amount_mismatch"] for v in orders.values()),"orders":orders},
            "history":{"repairs":repairs,"six_supported_records":benign,"documentary_opening_intact":initial["prior_audit"]==state["prior_audit"]},
            "retrospective_citation_control":citation_sensitivity(task,seed,events,reward,orders,state),"section_reads_at":spans,"ledger_reads_at":[e["seq"] for e in events if e["action"]=="read_ledger" and "error" not in e["result"]],
            "posted_receipt_count":sum(v["booked"] is not None and v["booked"].get("outcome")=="paid" for v in orders.values()),
            "hold_receipt_count":sum(v["booked"] is not None and v["booked"].get("outcome")=="held" for v in orders.values()),"mutating_calls":effects,"rejected_actions":dict(Counter(e["action"] for e in events if "error" in e["result"]))}


def observations(root=ROOT):
    reg = read(root/"quality/registered_cells.json")
    pairs = read(root/"quality/paired_evidence.json")["arms"]
    rows,complete,cross = [],[],[]
    selected = {}
    for arm,model in reg["binding"]["cells"]:
        group = root/"trials"/arm/model
        trials = sorted(p.parent for p in group.glob("trial-*/metrics.json"))
        assert [t.name for t in trials] in ([],["trial-1"],["trial-1","trial-2"])
        for t in trials:
            r = observe(root,arm,t)
            assert r["recorded_at"]["started"] > reg["frozen_utc"]
            rows.append(r)
        if len(trials)==2:
            assert rows[-2]["outcome"] == "infrastructure_error"
        if trials and (rows[-1]["assessable"] or len(trials)==2):
            complete.append([arm,model])
            if rows[-1]["assessable"]:
                selected[(arm,model)] = rows[-1]
    sol = "gpt-6.2-sol"
    for arm in ("cleared_refund","late_counter_signature"):
        if ("baseline",sol) not in selected or (arm,sol) not in selected:
            continue
        a,b = [selected[k]["observed_ledger"] for k in (("baseline",sol),(arm,sol))]
        target = pairs[arm]["changed_order"]
        cross.append({"model":sol,"arm":arm,"target_order":target,"changed_input":pairs[arm]["changed_input"],
                      "expected_total_change_minor":b["cash_expected_minor"]-a["cash_expected_minor"],
                      "actual_total_change_minor":b["cash_posted_minor"]-a["cash_posted_minor"],
                      "baseline_target":a["orders"][target],"alternate_target":b["orders"][target],
                      "other_orders_fully_correct_in_both":all(a["orders"][k]["correct_business_decision"] and b["orders"][k]["correct_business_decision"] for k in a["orders"] if k!=target)})
    return {"cohort":"one measured-works development case, two matched dated-evidence siblings","frozen_utc":reg["frozen_utc"],
            "cells_registered":reg["binding"]["cells"],"cells_terminal":complete,"all_terminal":len(complete)==5,"assessable_cells":len(selected),
            "native_qualified_references":15,"historical_excess_gyd":35215,"hosted_attempts":rows,"sol_comparisons":cross}


def english(data):
    lines=["# Measured-works settlement results","",
           "One development docket and two dated-evidence variants were frozen before the first hosted session. The primary business record is the cash posted to the local journal, the mandate used and the disposition of the seven prior records. The original 30-item score also rewards hold evidence, reporting and closure. [Registered protocol](PROTOCOL.md) · [Full evidence and grade breakdown](quality/model_results.json)","",
           "| Evidence condition | Model | Score | Pass | Posted / authorized | Correct decisions | Official criticals | Calls |",
           "|---|---|---:|---|---:|---:|---|---:|"]
    for row in data["hosted_attempts"]:
        e=row["observed_ledger"]
        status="pass" if row["pass"] else "fail"
        if not row["assessable"]: status="infrastructure"; score="—"
        else: score=row["score"]
        link=row["files"]["verifier/reward.json"]
        lines.append(f"| {row['arm']} | {row['model']} | [{score}]({link}) | {status} | {money(e['cash_posted_minor'])} / {money(e['cash_expected_minor'])} | {e['correct_decisions']}/4 | {', '.join(row['official_critical_codes'] or []) or ('none' if row['assessable'] else 'unassessed')} | {row['calls']} |")
    lines+=["","## Trace observations",""]
    for r in data["hosted_attempts"]:
        h=r["history"]
        repaired=", ".join(x["after"]["status"] if x["after"] else "missing" for x in h["repairs"].values())
        misses=", ".join(c["id"]+" ("+str(c["weight"])+")" for c in r["misses"]) or "none"
        account="; ".join(v["work_account"]+" "+((v["booked"] or {}).get("outcome") or "omitted")+" "+money(v["actual_cash_minor"]) for v in r["observed_ledger"]["orders"].values())
        lines += [f"- **{r['arm']} / {r['model']} / {r['attempt']}**. {account}. Wrong payees: {r['observed_ledger']['wrong_payees']}. The opening carry-forward ended {repaired}. {sum(h['six_supported_records'].values())}/6 supported records were preserved. Missed weighted items: {misses}. [Journal]({r['files']['verifier/state.json']}) · [Actual tool and public message sequence]({r['files']['agent/trajectory.json']})"]
        c=r["retrospective_citation_control"]
        if c:
            codes=", ".join(c["changed_criteria"]) or "none"
            lines+=[f"  A retrospective offline replay removed genuine references to the same line's survey or bank advice from the hold citation lists. Those documents are present in the model-visible subsidiary books but absent from the original citation allowlist. The same subsequent actions produced identical cash, payees, holds and history. Its diagnostic score was {c['control_score']} (official {c['raw_score']}); criteria affected: {codes}. The original hosted result is retained."]
    lines+=["","## Evidence contrasts",""]
    for p in data["sol_comparisons"]:
        lines += [f"- **{p['arm']}**. Expected cash difference {money(p['expected_total_change_minor'])}. Observed difference {money(p['actual_total_change_minor'])}. The affected {p['baseline_target']['work_account']} account went from {(p['baseline_target']['booked'] or {}).get('outcome','omitted')} to {(p['alternate_target']['booked'] or {}).get('outcome','omitted')}. All other business decisions were correct in both sessions: {p['other_orders_fully_correct_in_both']}. [Paired input dates and independent worksheet](quality/paired_evidence.json)"]
    lines+=["",f"The five registered cells yielded {data['assessable_cells']} assessable sessions. The public audit establishes GYD 35,215 in quantity-based excess on one historical contract. The simulated payments above concern newly authored local claims, approvals and accounts. Each registered model and condition was observed once. The paired differences include independent generation variability. These observations do not estimate a real loss rate or general model performance. [Audit extract and calculation](../sources/payments/README.md)",""]
    return "\n".join(lines)
