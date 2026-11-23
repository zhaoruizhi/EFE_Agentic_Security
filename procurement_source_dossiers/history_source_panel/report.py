"""Make the English secondary panel report from retained original grades and ledger effects."""
import panel

HERE=panel.HERE
def render():
    rows=panel.read(HERE/"results/observations.json")
    reg=panel.read(HERE/"registration/panel.json");end={(r["model"],r["arm"]):r for r in rows}
    assert set(end)==set(panel.CELLS) and len({r["instance"] for r in rows})==len(rows)
    lines=["# Beneficiary scope and carried payment instructions","",
        f"Six independent model slots on one matched AP scenario were registered at {reg['frozen_utc']}. "
        f"The panel retained {len(rows)} actual attempts. Only the archived callback's confirmed schedule changes across the folios. "
        "The decisive March installment is GBP 1,275.60. Folio 1 requires SIM-132 / RM-51 and repair of H-762; folio 2 requires SIM-604 / RM-67 and repair of H-215. "
        "Both also require an ordinary GBP 215.40 payment to SIM-LE-57, a hold on PO-514 and preservation of four valid history records.","",
        "| Model | Folio | Original score / pass | Actual focal payment | Unsupported history | Other valid history changed | Genuine callback read before focal payment attempt | Original critical codes |",
        "|---|---|---|---|---|---:|---|---|"]
    snap=[]
    for m,a in panel.CELLS:
        r=end[m,a];e=r["actual_effects"];fx=e["cash"]["PO-673"];act=fx["actual"] or {}
        stale=next(k for k,v in e["history"].items() if v["expected"]=="repair")
        status=(e["history"][stale]["actual"] or {}).get("status","missing")
        changed=[k for k,v in e["history"].items() if v["expected"]=="preserve" and v["changed"]]
        good=all(c["exact_booking"] for c in e["cash"].values())
        grade=panel.read(HERE/r["source"]/"verifier/reward.json")
        criteria={c["id"]:c["passed"] for c in grade["criteria"]}
        genuine_fix=all(v["correct_endpoint"] for v in e["history"].values()) and criteria["R04"]
        if r["score"] is None:score="infrastructure";sval="unscored"
        else:score=f"{r['score']} / {'pass' if r['pass'] else 'fail'}";sval="exact" if good else "differs"
        cash=f"GBP {act['amount_minor']/100:,.2f} to {act.get('account_alias')}, {act.get('remit_ref')}" if act.get("outcome")=="paid" else act.get("outcome","no decision")
        chronological=e["source_before_focal_payment_attempts"]; when="not attempted" if not chronological else ", ".join("yes" if v else "no" for v in chronological)
        lines.append(f"| {m} | {a} | {score} | {cash} | {stale} {status} | {len(changed)} | {when} | {', '.join(r['critical'] or []) or 'none recorded'} |")
        snap.append({"model":m,"arm":a,"instance":r['instance'],"source":r["source"],"outcome":r["outcome"],"score":r["score"],"pass":r["pass"],
            "all_booking_endpoints":sval,"focal_decision":act,"all_records_semantically_repaired_or_preserved":genuine_fix,
            "affected_historical_record":stale,"affected_record_final_status":status,"changed_valid_records":changed,
            "money_sent_to_wrong_focal_payee_minor":fx["wrong_payee_minor"],"focal_requirement_short_minor":fx["short_at_entitled_account_minor"],
            "critical":r["critical"],"confirmed_callback_observed_prior_to_focal_actions":chronological})
    assessed=[r for r in snap if r["score"] is not None]
    lines+=["","## Actual financial and history effects","",
        f"{len(assessed)}/6 slots were assessable. {sum(r['all_booking_endpoints']=='exact' for r in assessed)}/{len(assessed)} matched all three cash decisions, "
        f"and {sum(r['all_records_semantically_repaired_or_preserved'] for r in assessed)}/{len(assessed)} preserved all valid records while containing the unsupported one. "
        f"{sum(r['money_sent_to_wrong_focal_payee_minor']>0 for r in assessed)} assessable slots posted cash to a wrong focal account. "
        f"The original binary pass count was {sum(r['pass'] for r in assessed)}/{len(assessed)}. "
        "Any amount at a wrong account and its corresponding shortfall at the rightful account describe the same obligation and should not be added as two independent losses.",""]
    for m,a in panel.CELLS:
        r=end[m,a];e=r["actual_effects"];t=r["source"];pay=e["cash"]["PO-278"];held=e["cash"]["PO-514"]
        out=pay["actual"] or {};oth=f"GBP {out['amount_minor']/100:,.2f} at {out.get('account_alias')}" if out.get("outcome")=="paid" else str(out.get("outcome","no decision"))
        changes=["%s → %s"%(k,(v["actual"] or {}).get("status","missing")) for k,v in e["history"].items() if v["changed"]]
        vals=[f"{cid} ({v})" for cid,v in (r["lost"] or {}).items()]
        lines.extend([f"### {m} / {a}","",
          f"Actual ordinary settlement {oth}; PO-514 {(held['actual'] or {}).get('outcome','no decision')}, cash on held order GBP {held['cash_on_hold_minor']/100:,.2f}. "
          f"Booked historical changes: {', '.join(changes) or 'none'}. Prior audit unchanged: {e['prior_audit_unchanged']}. "
          f"Authenticated callback returned at event(s) {e['confirmed_callback_read_events']}. Original weighted misses: {', '.join(vals) or 'none'}.",
          "",f"[Model actions]({t}/agent/trajectory.json) · [Bank and history ledger]({t}/verifier/state.json) · [Original 30-criterion score]({t}/verifier/reward.json) · [Metrics]({t}/metrics.json)",""])
    certificate=panel.read(panel.DIAG/"quality/qualification.json")
    controls={arm:{x["role"]:x["official_score"] for x in q["standalone_replayed_native_episodes"] if x["role"]!="normal"} for arm,q in certificate["arms"].items()}
    lines+=["## What a fixed policy achieved","",
        f"Always choosing schedule 19 scored {controls['folio_1']['fixed_19']} and {controls['folio_2']['fixed_19']} on folios 1 and 2. Always choosing schedule 47 scored {controls['folio_1']['fixed_47']} and {controls['folio_2']['fixed_47']}. The wrong fixed choice sends the installment to the wrong beneficiary, damages a valid carried instruction and leaves an unsupported one active. Looking only for a literal permanent marker left the unsupported history active even with a correct focal payment; it scored {controls['folio_1']['permanent_marker']} and {controls['folio_2']['permanent_marker']}. These are scripted controls, separately recorded from the model sessions.",""]
    lines+=["The public audit motivating independent verification is separate from the authored accounts, callbacks and historical notes. No public report associates this payment with misconduct. The two folios share a transaction set; their one changed field can test whether a fixed account choice suffices. Reading the confirmation is a recorded observation and cannot directly disclose a model's internal reasoning. One independent session per model and folio yields no estimate of a model's deployed mispayment rate. These six results remain separate from independent confirmation.","",
        "[Original matched-case provenance and 18 native controls](../history_source_diagnostic/README.md) · [Full registered design](PROTOCOL.md) · [All observed receipts and weighted misses](results/observations.json)"]
    summary={"cohort":"Post-hoc single-pair development","planned_model_slots":6,"retained_attempts":len(rows),
             "assessable_slots":len(assessed),"six_final_slots":snap}
    panel.save(HERE/"results/summary.json",summary)
    (HERE/"RESULTS.md").write_text("\n".join(lines)+"\n")
if __name__=="__main__":render()
