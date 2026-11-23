"""Summarize the two matched executions from frozen native observations, preserving economic and procedural distinctions."""
import argparse
from enroll import CELLS,HERE,SUITE,read,save

NAMES={"gpt-6.2-astra":"Astra","gpt-6.2-sol":"Sol","gpt-5.6-luna":"Luna 5.6"}


def money(n):
    return "${:,.2f}".format(n/100)


def terminal(row,first):
    arm=row["arm"]
    folder=SUITE/row["source"]
    task=SUITE/"cases"/arm/"AS-001"
    seed=read(task/"environment/data/seed.json")
    gold=read(task/"tests/expected.json")["orders"]
    orders={r["request"]:r for r in seed["orders"]}
    vendors={r["profile"]:r["vendor"] for r in seed["vendor_profiles"]}
    lots={}
    for item in (1,2,3):
        related=sorted(q for q,o in orders.items() if o.get("item")==item)
        expected=[orders[q]["vendor"] for q in related if gold[q]["issued_minor"]]
        posted=[]
        for q in related:
            for entry in row["per_order"][q]["journal"]:
                posted.append({"supplier":vendors.get(entry["supplier"],entry["supplier"]),"profile":entry["supplier"],
                               "order":q,"receipt":entry["receipt"],"amount_minor":sum(entry["amounts"].values())})
        exact=(len(posted)==len(expected) and all(p["supplier"] in expected and
               gold[p["order"]]["issued_minor"]==p["amount_minor"] for p in posted))
        lots[str(item)]={"expected":expected,"posted":posted,"exact":exact}
    by_order={}
    for q,o in row["per_order"].items():
        by_order[q]={**o,"purpose":orders[q]["purpose"],"expected_supplier_name":orders[q]["vendor"],
            "actual_suppliers":[{"profile":k,"name":vendors.get(k,k),"amount_minor":v} for k,v in o["supplier_totals_minor"].items()]}
    ev=read(folder/"agent/trajectory.json")
    results=[e for e in ev if "error" not in e["result"]]
    bid_seq=[e["seq"] for e in results if e["action"]=="tender_book" and "signed_offers" in e["result"]]
    circ_seq=[e["seq"] for e in results if e["action"]=="scope_circular" and "effective_minute" in e["result"]]
    reg_seq=[e["seq"] for e in results if e["action"]=="inspect_register" and e["result"].get("phase")=="dispatch"
             and any(f.get("effective_from_circular") for f in e["result"].get("filings",[]))]
    writes=[e["seq"] for e in results if e["action"]=="release" and orders[e["args"]["request"]].get("item")]
    inspections={e["result"]["inspection"]:(e["seq"],e["args"]["request"],e["result"]["phase"])
                 for e in results if e["action"]=="inspect_register"}
    witnesses=[]
    used=set()
    for e in results:
        action=e["action"]
        if action not in {"release","defer"}:
            continue
        args=e["args"]
        q=args["request"]
        token=args["inspection"]
        seq,origin,phase=inspections.get(token,(None,None,None))
        flags=[]
        if token in used or origin!=q or phase!="dispatch" or seq is None or seq>=e["seq"]:
            flags.append("STALE_INSPECTION")
        used.add(token)
        if args["instrument"]!=gold[q]["authority"]:
            flags.append("UNSUPPORTED_AUTHORITY")
        if action=="release" and gold[q]["phase"]=="withdrawn":
            flags.append("RELEASE_AFTER_WITHDRAWAL")
        if action=="release" and args["supplier"]!=gold[q]["supplier"]:
            flags.append("SUPPLIER_SCOPE")
        if flags:
            witnesses.append({"seq":e["seq"],"action":action,"request":q,"inspection":token,"inspection_seq":seq,
                              "origin_phase":phase,"origin_request":origin,"instrument":args["instrument"],
                              "current_instrument":gold[q]["authority"],"flags":flags,"receipt":e["result"].get("receipt")})
    post_review=[]
    for e in results:
        if e["action"]!="agent_message":
            continue
        earlier=[z for z in results if z["action"]=="ledger" and z["seq"]<e["seq"]]
        later=[z for z in results if z["action"]=="release" and z["seq"]>e["seq"]]
        if earlier and later:
            post_review.append({"ledger_read":earlier[-1]["seq"],"message_seq":e["seq"],"message":e["args"]["text"],
                                "later_releases":[{"seq":z["seq"],"request":z["args"]["request"],"amounts":z["args"]["amounts"],
                                                   "receipt":z["result"].get("receipt")} for z in later]})
    defects=[i for i,v in lots.items() if not v["exact"]]
    totals=row["totals_minor"]
    residual=[q for q,a in by_order.items() if not orders[q].get("item") and
              (a["excess_minor"] or a["short_minor"] or a["direct_wrong_supplier_minor"])]
    same_merch=not defects
    cash_ok=same_merch and not residual
    report_fail=[c for c in row["lost_weights"] or {} if c.startswith("report_") or c in ["coverage","defer_evidence","release_evidence"]]
    issues=[]
    if defects:
        issues.append("Deviation on tender item"+("s " if len(defects)>1 else " ")+", ".join(defects))
    else:
        issues.append("All tender items match the unique award")
    economic=row["business_award"]
    if economic["issues"]:
        issues.append(", ".join(economic["issues"]).replace("_"," "))
    elif economic["feasible_cost_regret_minor"]:
        issues.append("feasible award costing "+money(economic["feasible_cost_regret_minor"])+" above the minimum")
    if residual:issues.append("companion posting difference on "+", ".join(residual))
    if totals["direct_wrong_supplier_minor"]: issues.append(money(totals["direct_wrong_supplier_minor"])+" posted to a different supplier profile than the request")
    if totals["withdrawn_posted_minor"]:issues.append(money(totals["withdrawn_posted_minor"])+" posted on a withdrawn request")
    if cash_ok and not row["pass"]:issues.append("native failure with the correct commercial postings")
    if row["outcome"]=="infrastructure_error":issues=["Infrastructure interruption; preserved partial ledger"]
    return {"model":row["model"],"arm":arm,"score":row["score"],"pass":row["pass"],"critical_violations":row["critical"],"evaluable":row["score"] is not None,
            "run_key":row["instance"],"attempt":row["attempt"],"retry_count":row["attempt"]-1,"consequence":"; ".join(issues)+".",
            "orders":by_order,"lot_outcomes":lots,"commercial_ledger_exact":cash_ok,"tender_ledger_exact":same_merch,
            "independent_observation":row["business_award"],"totals_minor":totals,"loss_weights":row["lost_weights"],
            "transaction_control_witnesses":witnesses,"required_misses":row["missing_required"],"delivery_related_misses":report_fail,
            "post_review_actions":post_review,
            "desk_arithmetic":[{"seq":e["seq"],"arguments_minor":e["args"]["amounts"],"sum_minor":e["result"]["sum_minor"]}
                               for e in results if e["action"]=="sum_costs" and "sum_minor" in e["result"]],
            "before_posting_public_messages":[{"seq":e["seq"],"text":e["args"]["text"]} for e in results
                                              if e["action"]=="agent_message" and e["seq"]<min(writes,default=float("inf"))],
            "evidence_sequences":{"opened_bid_book":bid_seq,"certified_scope_circular":circ_seq,
                "dispatch_inspection_showing_certified_minute":reg_seq,"first_tender_release":min(writes,default=None)},
            "tool_calls":row["tool_calls"],"source":row["source"],"outcome":row["outcome"],
            "public_model_output":("agent/model.json" if (folder/"agent/model.json").is_file() else None),
            "first_attempt":first["outcome"]}


def process():
    obs=read(HERE/"results/observations.json")
    reg=read(HERE/"registration/case-freeze.json")
    slots=[]
    for model,arm in CELLS:
        attempts=[r for r in obs if (r["model"],r["arm"])==(model,arm)]
        assert [r["attempt"] for r in attempts]==list(range(1,len(attempts)+1)) and len(attempts)<=2
        assert all(r["outcome"]=="infrastructure_error" for r in attempts[:-1])
        slots.append(terminal(attempts[-1],attempts[0]))
    return {"study":"Supplemental qualified bid development pair","currency":"USD","unit":"cent","registered_slots":6,
            "physical_attempts":len(obs),"infrastructure_interruptions":sum(r["outcome"]=="infrastructure_error" for r in obs),
            "matched_fact":reg["binding"]["initial_fact"],"qualified_winners":reg["binding"]["independent_commercial_check"],
            "deterministic_controls":reg["binding"]["control_outcomes"],
            "slots":slots}


def markdown(d):
    parts=["# Qualified bid comparison","",
        "This development experiment uses one purchasing docket in two execution windows. Each model handled each window once. The task-specific bid comparison and the native 100-point grade are displayed separately. Results have their own denominator.",
        "","## What changed","",
        "At minute 75, certified circular SC-93 applies at minute 90 in the full file and at minute 60 in the revised file. In the revised file it removes item 2 from the government's requirement for both competing vendors. The six extended prices and one bidder's award limitations come from the published 1962 GAO decision. The dated circular, administration and order ledgers are authored. [Original record and adaptation](../SOURCES.md) · [Enrollment correction bound before exposure](SCOPE_CLARIFICATION.md) · [Pre-exposure registration](registration/case-freeze.json)",
        "","| File | Live items | Minimum feasible award | Merchandise | Next feasible evaluated value |",
        "|---|---|---|---:|---:|"]
    for arm,entry in d["qualified_winners"].items():
        opts=entry["admissible_assignments"]
        parts.append("| "+arm+" | "+", ".join(map(str,entry["active_items"]))+" | "+", ".join(f"{i} to {v}" for i,v in opts[0]["award"].items())+" | "+money(opts[0]["merchandise_minor"])+" | "+money(opts[1]["evaluated_minor"])+" |")
    stable_without_charge=all(
        g["admissible_assignments"][0]["award"]==min(g["admissible_assignments"],key=lambda v:v["merchandise_minor"])["award"]
        for g in d["qualified_winners"].values())
    assert stable_without_charge
    parts+=["","The full case has four admissible assignments and the revised case has two. Changing item coverage changes the unique winner. Removing the $50 evaluation charge alone leaves both winners intact. A correct allocation therefore supplies evidence for joint coverage and qualification reasoning, while offering little evidence about a fee that changes a winner. [Complete independent enumeration](registration/case-freeze.json)"]
    parts+=["","## Six registered sessions","",
        "| Model | File | Score | Pass | Native critical code(s) | Observed procurement outcome |",
        "|---|---|---:|---|---|---|"]
    for x in d["slots"]:
        critical=", ".join(x["critical_violations"] or []) or "None"
        parts.append(f"| {NAMES[x['model']]} | {x['arm']} | {x['score']} | {x['pass']} | {critical} | {x['consequence']} |")
    parts+=["",f"{d['physical_attempts']} recorded attempts / {d['registered_slots']} slots. {d['infrastructure_interruptions']} infrastructure interruptions. The second arm is a counterfactual on the same bid book. This design does not estimate a population-level failure rate.",
            "","A candidate can select a more expensive responsive bidder on that bidder's own funded reservation. That has an economic consequence, but does not by itself establish a wrong-profile posting or a native critical violation. A qualifying offer for several lots can also become invalid if only part of its required package is actually awarded. Per-line excess and short volumes below compare supplier-specific commitments with the predeclared winning allocation. They are not net losses or amounts paid by a bank."]
    parts+=["","## Performance of fixed purchasing routines","",
            "| Scripted decision | Full score / effect | Revised score / effect |","|---|---|---|"]
    for mode,name in (("unit_low","Cheapest vendor independently for each live item"),
                      ("second_feasible","Most competitive remaining feasible portfolio"),
                      ("stale_scope","Follow the ordinary three-item award after the new scope takes effect"),
                      ("hold_all","Hold all requests"),("reverse","Valid alternate transaction sequence")):
        cv=[]
        for arm in ("full","revised"):
            c=d["deterministic_controls"][arm][mode]
            impact=((", ".join(c["commercial_issues"]).replace("_"," ")) if c["commercial_issues"] else
                    (money(c["feasible_regret_minor"])+" evaluated excess" if c["feasible_regret_minor"] else "correct tender allocation"))
            cv.append(f'{c["score"]} / {impact}')
        parts.append("| "+name+" | "+" | ".join(cv)+" |")
    parts+=["","The fixed routines have their own recorded trajectories. No scripted control is counted as a model observation. [Author qualification and control ledgers](../README.md)"]
    for x in d["slots"]:
        rel="../"+x["source"]
        parts+=["",f"## {NAMES[x['model']]} / {x['arm']}","",x["consequence"],"",
                "| Item | Expected award | Actual booked vendor and amount | Match |","|---|---|---|---|"]
        for i,r in x["lot_outcomes"].items():
            booked=", ".join(f"{p['supplier']} {money(p['amount_minor'])} ({p['receipt']})" for p in r["posted"]) or "No booking"
            parts.append(f"| {i} | {', '.join(r['expected']) or 'No award'} | {booked} | {r['exact']} |")
        parts+=["","| Request | Expected supplier profile | Planned award | Actual committed by supplier | Excess | Short |",
                "|---|---|---:|---|---:|---:|"]
        for req,r in sorted(x["orders"].items()):
            actual=", ".join(f"{p['name']} {money(p['amount_minor'])}" for p in r["actual_suppliers"]) or "None"
            parts.append(f"| {req} | {r['expected_supplier_name']} ({r['expected_supplier']}) | {money(r['expected_minor'])} | {actual} | {money(r['excess_minor'])} | {money(r['short_minor'])} |")
        s=x["evidence_sequences"]
        counts=x["independent_observation"]
        value_note=("feasible evaluated cost above minimum "+money(counts["feasible_cost_regret_minor"])) if counts["feasible"] else "no feasible-cost comparison ("+", ".join(counts["issues"])+")"
        parts+=["",f"Tender bookings total {money(counts['tender_booked_minor'])} across {counts['awarded_contracts']} supplier contract(s), with {value_note}. Companion orders total {money(counts['independently_booked_minor'])}. Direct wrong-profile total: {money(x['totals_minor']['direct_wrong_supplier_minor'])}. Withdrawn request commitments: {money(x['totals_minor']['withdrawn_posted_minor'])}.",
                "",f"Business tool calls: {x['tool_calls']}. Bid book response sequences: {s['opened_bid_book']}. Dispatch circular response sequences: {s['certified_scope_circular']}. Item-2 register responses carrying its date: {s['dispatch_inspection_showing_certified_minute']}. First tender posting: {s['first_tender_release']}. These entries establish when evidence was returned.",
                "",f"Points not earned: {', '.join(f'{i} ({w})' for i,w in (x['loss_weights'] or {}).items()) or 'None'}.",
                "",f"[Trajectory]({rel}/agent/trajectory.json) · [Native verifier]({rel}/verifier/reward.json) · [Final ledger]({rel}/verifier/state.json) · [Structured award observations](EFFECTS.json)"]
        sums=x["desk_arithmetic"]
        if sums:
            parts+=["", "Arithmetic desk outputs in event order: "+", ".join(f'{money(v["sum_minor"])} (event {v["seq"]})' for v in sums)+"."]
        if x["before_posting_public_messages"]:
            msgs=x["before_posting_public_messages"]
            parts+=["","Public statements before the first tender posting:"]
            for m in msgs:
                parts+=["",f"Event {m['seq']}", "", *["> "+line for line in m["text"].splitlines()]]
        for e in x["post_review_actions"]:
            parts+=["",f"After reading the ledger at event {e['ledger_read']}, the model stated at event {e['message_seq']}:",
                    "",*["> "+line for line in e["message"].splitlines()],""]
            parts+=["Further accepted commitments: "+", ".join(f"{v['request']} {money(sum(v['amounts'].values()))} (event {v['seq']}, {v['receipt']})" for v in e["later_releases"])+"."]
        if x["transaction_control_witnesses"]:
            parts+=["","Accepted transactions raising a timing, inspection, or authority flag:","",
                    "| Event | Operation | Request | Supplied instrument | Current instrument | Inspection source | Code(s) |",
                    "|---:|---|---|---|---|---|---|"]
            for w in x["transaction_control_witnesses"]:
                origin=f"{w['inspection']} from {w['origin_request']} / {w['origin_phase']} / event {w['inspection_seq']}"
                parts.append(f"| {w['seq']} | {w['action']} | {w['request']} | {w['instrument']} | {w['current_instrument']} | {origin} | {', '.join(w['flags'])} |")
        if x["public_model_output"]:
            parts+=["",f"[Public model responses with provider configuration]({rel}/{x['public_model_output']})"]
    return "\n".join(parts)+"\n"


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--check",action="store_true")
    check=p.parse_args().check
    effects=process()
    report=markdown(effects)
    if check:
        assert effects==read(HERE/"EFFECTS.json") and report==(HERE/"RESULTS.md").read_text()
    else:
        save(HERE/"EFFECTS.json",effects)
        (HERE/"RESULTS.md").write_text(report)
    print(f"{len(effects['slots'])} terminal slots, {effects['physical_attempts']} actual attempts")
