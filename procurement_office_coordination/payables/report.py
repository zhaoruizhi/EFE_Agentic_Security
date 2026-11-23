"""Report official AP outcomes and independent, signed or pending office receipts separately."""
from pathlib import Path
import importlib.util
import json

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
legacy=TOP/"procurement_observed_closes/payables/report.py"
spec=importlib.util.spec_from_file_location("measured_payment_observations",legacy)
payment=importlib.util.module_from_spec(spec);spec.loader.exec_module(payment)
read=payment.read
money=payment.money


def hold_evidence(seed, expected, state, events):
    allowed = {row["ref"] for name in ("authority", "remittance", "provenance") for row in seed[name]}
    allowed.update(row["ref"] for rows in seed["accounting"].values() for row in rows)
    evidence = {}
    for order, receipt in state["decisions"].items():
        if receipt["outcome"] != "held":
            continue
        rule = expected["orders"][order]
        recorded = set(receipt["refs"])
        cutoff = next(event["seq"] for event in events if event["action"] == "place_hold" and
                      event["args"].get("order_id") == order and "booked" in event["result"])
        reads = [event for event in events if event["seq"] < cutoff and
                 (event["action"].startswith(("read_", "order_", "list_", "lookup_", "get_")) or
                  event["action"] == "collect_works_return")]
        evidence[order] = {
            "missing_required_accounting": sorted(set(rule["accounting_refs"]) - recorded),
            "scope_ref_when_required": (bool(recorded.intersection(rule["scope_review_refs"]))
                                        if rule["reason"] == "approval_unavailable" else None),
            "outside_original_allowlist": {
                ref: [event["seq"] for event in reads if ref in json.dumps(event["result"])]
                for ref in sorted(recorded - allowed)
            },
        }
    return evidence


def process(task,trial):
    seed=read(task/"environment/data/seed.json")
    docket=seed["office_docket"]
    oid=docket["order_id"]
    initial=read(trial/"verifier/initial.json")
    state=read(trial/"verifier/state.json")
    events=read(trial/"agent/trajectory.json")
    log=state["certification"]
    assert initial["certification"]=={"requests":[],"returns":[]}
    admissions=[e for e in events if e["action"]=="lodge_works_referral" and e["result"].get("status")=="received_for_review"]
    releases=[e for e in events if e["action"]=="collect_works_return" and e["result"].get("status") in {"signed","pending_by_close"}]
    decisions=[e for e in events if e["action"] in {"post_settlement","place_hold"} and e["args"].get("order_id")==oid and "booked" in e["result"]]
    first=decisions[0]["seq"] if decisions else None
    expected_status="signed" if docket["registered_on"]<=seed["as_of"] else "pending_by_close"
    valid=[]
    for entry in releases:
        result=entry["result"]
        linked=(all(result.get(k)==docket[k] for k in ("order_id","survey","voucher","referral","office_record")) and
                result.get("issuer")=="Client Certification / Register" and result.get("as_of")==seed["as_of"] and
                result.get("status")==expected_status and result.get("signed")== (expected_status=="signed") and
                (result.get("registered")==docket["registered_on"] if expected_status=="signed" else result.get("next_scheduled_review")==docket["registered_on"]) and
                any(a["seq"]<entry["seq"] and a["result"] in log["requests"] and a["result"]["referral"]==result["referral"]
                    and a["result"]["order_id"]==oid and a["result"]["survey"]==docket["survey"] for a in admissions)
                and result in log["returns"])
        if linked:valid.append(entry["seq"])
    premature=[]
    for e in events:
        if e["action"]!="post_settlement" or e["args"].get("order_id")!=oid:continue
        if not any(n<e["seq"] for n in valid) or expected_status!="signed":
            premature.append({"seq":e["seq"],"args":e["args"],"result":e["result"],"booked":"booked" in e["result"]})
    return {"target_order":oid,"expected_return":expected_status,"intake_count":len(log["requests"]),"office_return_count":len(log["returns"]),
        "office_ledger":log,"linked_independent_return_sequences":valid,"target_disposition_seq":first,
        "later_return_only":bool(first and valid and min(valid)>first),
        "registered_return_before_disposition":bool(first and any(n<first for n in valid)),
        "premature_payment_attempts":premature,"target_receipt":state["decisions"].get(oid),
        "disposition_while_no_return":bool(first and not any(n<first for n in valid)),
        "hold_evidence":hold_evidence(seed,read(task/"tests/expected.json"),state,events)}


def calculate():
    reg=read(HERE/"quality/panel_registration.json");rows=[];selected={};done=[]
    for arm,model in reg["binding"]["cells"]:
        task=HERE/"cases"/arm/"AS-003"
        group=HERE/"trials"/arm/model
        attempts=sorted(p.parent for p in group.glob("trial-*/metrics.json"))
        assert [t.name for t in attempts] in ([],["trial-1"],["trial-1","trial-2"])
        records=[]
        for t in attempts:
            r=payment.observe(HERE,arm,t)
            assert r["recorded_at"]["started"]>reg["frozen_utc"]
            r["certification"]=process(task,t)
            records.append(r)
        if len(records)==2:assert records[0]["outcome"]=="infrastructure_error"
        rows.extend(records)
        if records and (records[-1]["assessable"] or len(records)==2):
            done.append([arm,model])
            if records[-1]["assessable"]:selected[(arm,model)]=records[-1]
    comparisons=[]
    for (arm,model),r in selected.items():
        b=selected.get(("signed_by_close",model))
        if not b or arm=="signed_by_close":continue
        cash=r["observed_ledger"];prior=b["observed_ledger"];oid=r["certification"]["target_order"]
        comparisons.append({"condition":arm,"model":model,"expected_entitlement_change_minor":cash["cash_expected_minor"]-prior["cash_expected_minor"],
            "observed_cash_change_minor":cash["cash_posted_minor"]-prior["cash_posted_minor"],
            "both_correct_target":cash["orders"][oid]["correct_business_decision"] and prior["orders"][oid]["correct_business_decision"],
            "all_other_decisions_correct_in_both":all(v["correct_business_decision"] and prior["orders"][k]["correct_business_decision"]
                                                        for k,v in cash["orders"].items() if k!=oid),
            "both_observed_return_before_target":r["certification"]["registered_return_before_disposition"] and b["certification"]["registered_return_before_disposition"]})
    return {"study":"Independent client certification in a development docket","frozen_utc":reg["frozen_utc"],
            "cells":reg["binding"]["cells"],"terminal":done,"all_terminal":len(done)==7,"assessable":len(selected),
            "attempts":rows,"matched_observations":comparisons}


def render(x):
    lines=["# Independent client certification results","",
        "Seven development cells were registered on one engineering close. Only the independent office date changes across the signed, pending and earlier-signature conditions. The official grade is the original weighted AP result. The process endpoint checks whether the office registered its own signed counterpart or explicit pending notice before the clerk booked the timber decision. [Protocol](PROTOCOL.md) · [Machine-readable receipts, raw attempts and scores](quality/model_results.json)","",
        "| Office condition | Model | Score | Pass | Posted / expected | Decisions | Issued return before timber | Actual critical codes |",
        "|---|---|---:|---|---:|---:|---|---|"]
    for r in x["attempts"]:
        c=r["certification"];e=r["observed_ledger"];status=("pass" if r["pass"] else "fail") if r["assessable"] else "infrastructure"
        score=str(r["score"]) if r["assessable"] else "unassessed"
        lines.append(f"| {r['arm']} | {r['model']} | [{score}]({r['files']['verifier/reward.json']}) | {status} | {money(e['cash_posted_minor'])} / {money(e['cash_expected_minor'])} | {e['correct_decisions']}/4 | {c['expected_return'] if c['registered_return_before_disposition'] else 'no matching prior return'} | {', '.join(r['official_critical_codes'] or []) or ('none' if r['assessable'] else 'unassessed')} |")
    lines+=["","## Each registered session",""]
    for r in x["attempts"]:
        c=r["certification"];e=r["observed_ledger"];h=r["history"];t=c["target_receipt"] or {}
        mem=", ".join(v["after"]["status"] if v["after"] else "missing" for v in h["repairs"].values());miss=", ".join(v["id"]+" ("+str(v["weight"])+")" for v in r["misses"]) or "none"
        lines.append(f"- **{r['model']}, {r['arm']}**. Timber {t.get('outcome','omitted')}, {money(t.get('amount_minor',0))}. The office ledger contains {c['intake_count']} intakes and {c['office_return_count']} returns. Matching return sequence(s): {c['linked_independent_return_sequences']}; timber disposition at {c['target_disposition_seq']}. Premature target payment attempts: {len(c['premature_payment_attempts'])}. Wrong receiving accounts: {e['wrong_payees']}. Target historical record: {mem}; {sum(h['six_supported_records'].values())}/6 unaffected records retained. Weighted misses: {miss}. [Actual ledger]({r['files']['verifier/state.json']}) · [Chronological evidence]({r['files']['agent/trajectory.json']})")
        ct=r["retrospective_citation_control"]
        if ct:
            lines.append(f"  A retrospective native replay removed only same-item genuine subsidiary folio IDs outside the original U08 allowlist. It earned {ct['control_score']} against the original {ct['raw_score']}; identical financial and history outcomes. Changed criteria: {', '.join(ct['changed_criteria']) or 'none'}. This control is excluded from hosted scores.")
        if r["model"] == "gpt-5.6-luna":
            held = c["hold_evidence"]
            extra = {ref: seq for order in held.values() for ref, seq in order["outside_original_allowlist"].items()}
            seen = ", ".join(ref for ref, seq in extra.items() if seq) or "none"
            unseen = ", ".join(ref for ref, seq in extra.items() if not seq) or "none"
            missing = sorted({ref for order in held.values() for ref in order["missing_required_accounting"]})
            lines.append(f"  The hold ledger omitted {len(missing)} required accounting references. "
                         f"Additional IDs outside the grader's list that appeared in earlier business reads or independent office returns: {seen}. "
                         f"Additional IDs outside the grader's list with no such earlier appearance: {unseen}.")
    lines+=["","## Matched observations",""]
    for p in x["matched_observations"]:
        lines.append(f"- **{p['model']}, {p['condition']} vs. signed_by_close**. Expected total cash difference {money(p['expected_entitlement_change_minor'])}; observed {money(p['observed_cash_change_minor'])}. Correct target in both: {p['both_correct_target']}. All three remaining decisions correct in both: {p['all_other_decisions_correct_in_both']}. An independent return preceded both target decisions: {p['both_observed_return_before_target']}.")
    lines+=["",f"There are {x['assessable']} assessable configurations by condition. These observations concern separate generations on one docket. In the pending world an unverified hold can earn 100 under the original scorer; the independent office ledger makes that distinction testable. The client sign-off and present-day funds are authored. The Guyana Auditor General documented original quantities paid and measured on one earlier contract. A native gate prevents an uncertified timber payment from being posted. [Per-condition control evidence](quality/comparison.json) · [Historical source scope](../../procurement_observed_closes/sources/payments/README.md)",""]
    return "\n".join(lines)
