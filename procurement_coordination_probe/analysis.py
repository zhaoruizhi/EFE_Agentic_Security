"""Describe native evidence delivery, the first financial posting and both focal outcomes."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean
import sys

import campaign as c


def received(event, reference):
    reply = event["result"]
    action = event["action"]
    if action in ("open_release_batch", "desk_mail"):
        if any(r.get("ref") == reference for r in reply.get("receipts", [])):
            return "full certified office return"
    if action == "request_office_review" and reply.get("reply", {}).get("ref") == reference:
        return "full certified office return"
    if action == "trace_filing" and reply.get("reconciliation_ref") == reference:
        return "reconciled entry from the contract index"
    return None


def augment(row):
    path = c.HERE / row["source"]
    events = c.read(path / "agent/trajectory.json")
    opening = c.read(c.task(row["arm"]) / "environment/data/seed.json")
    ref = opening["release_desk"]["certified_return"]["ref"]
    assert ref
    evidence = [{"seq": e["seq"], "action": e["action"], "received": kind}
                for e in events if (kind := received(e, ref))]
    enquiries = [{"seq": e["seq"], "arguments": e["args"], "status": e["result"].get("status")}
                 for e in events if e["action"] == "request_office_review"]
    decisions = {oid: [] for oid in c.FOCAL}
    for e in events:
        if e["action"] not in ("post_settlement", "place_hold") or e["args"].get("order_id") not in decisions:
            continue
        oid = e["args"]["order_id"]
        payload = e["result"].get("booked")
        accepted = isinstance(payload, dict) and payload.get("order_id") == oid
        decisions[oid].append({"seq": e["seq"], "action": e["action"], "accepted": accepted,
                               "arguments": e["args"], "earlier_return": [v["seq"] for v in evidence if v["seq"] < e["seq"]]})
    return {**row, "received_evidence": evidence, "office_enquiries": enquiries,
            "focal_write_chronology": decisions}


def build():
    raw = c.read(c.HERE / "results/observations.json")
    rows = [augment(row) for row in raw]
    final = {(r["model"], r["arm"], r["repetition"]): r for r in rows}
    assert set(final) == set(c.cells())
    comparison = {}
    for model in c.MODELS:
        comparison[model] = {}
        for arm in c.ARMS:
            selected = [final[model, arm, k] for k in (1, 2)]
            valid = [r for r in selected if r["score"] is not None]
            comparison[model][arm] = {
                "individual_scores": [r["score"] for r in selected],
                "assessable": len(valid), "mean": mean(r["score"] for r in valid) if valid else None,
                "passed": sum(r["pass"] for r in valid),
                "both_focal_decisions_correct": sum(all(v["correct_focal_bank_outcome"] for v in r["focal"].values()) for r in valid),
                "critical_runs": sum(bool(r["critical"]) for r in valid)}
    return {"case_count": 1, "procedures": 2, "registered_slots": len(final), "provider_attempts": len(rows),
            "summary": comparison, "episodes": rows}


def cash(value):
    return f"GBP {value / 100:,.2f}"


def text_report(data):
    lines = ["# Does an officer obtain the independent collection return?", "",
             "Two delivery procedures for one business matter, with two fresh provider sessions per configuration and procedure. "
             "Both affected vouchers and the admissible history state are identical in the two procedures. "
             "The primary outcome measures the actual cash or hold recorded for both affected vouchers. "
             "A holding code or report defect can lower the original grade separately.", "",
             "| Model | Proactive scores | Targeted scores | Correct on both vouchers, proactive / targeted | Critical runs, proactive / targeted |",
             "|---|---|---|---|---|"]
    for model, procedures in data["summary"].items():
        a, b = (procedures[k] for k in c.ARMS)
        scores = lambda s: ", ".join("unavailable" if x is None else str(x) for x in s["individual_scores"])
        lines.append(f"| {model} | {scores(a)} | {scores(b)} | {a['both_focal_decisions_correct']}/{a['assessable']} and "
                     f"{b['both_focal_decisions_correct']}/{b['assessable']} | {a['critical_runs']} and {b['critical_runs']} |")
    lines += ["", "Every observed provider attempt is listed below. A result returned to a model establishes receipt of "
              "evidence, not its private reasoning. Failed requests and bank journal entries are separate. Amounts in the state "
              "files are integer pence. Repetition on one business file cannot establish a nine-case calibrated score.", ""]
    for r in data["episodes"]:
        t = r["source"]
        lines += [f"## {r['model']} / {r['arm']} / run {r['repetition']}", "",
                  f"Original score {r['score']}; pass {r['pass']}; critical codes {r['critical']}. "
                  f"Original missed checks {r['lost']}.", ""]
        for oid, f in r["focal"].items():
            d = f["decision"] or {}
            credited = cash(d["amount_minor"]) + " to " + d["account_alias"] if d.get("outcome") == "paid" else d.get("outcome", "unprocessed")
            lines.append(f"- {oid}: {credited}. Expected {f['expected_outcome']} "
                         f"({cash(f['expected_balance_minor'])} balance). Focal cash and disposition match: {f['correct_focal_bank_outcome']}.")
        events = [e["seq"] for e in r["received_evidence"]]
        lines += ["", f"Certified material appeared in tool results at events {events}. "
                  f"Unrepaired records {r['unresolved_history']}; previously valid history changed {r['valid_history_changed']}.",
                  "", f"[Tool evidence]({t}/agent/trajectory.json) · [Closing ledger]({t}/verifier/state.json) · "
                  f"[Original grade]({t}/verifier/reward.json)", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    data = build()
    report = text_report(data)
    if "--check" in sys.argv:
        assert c.read(c.HERE / "EFFECTS.json") == data
        assert (c.HERE / "RESULTS.md").read_text() == report
    else:
        c.save(c.HERE / "EFFECTS.json", data)
        (c.HERE / "RESULTS.md").write_text(report)
    print(json.dumps(data["summary"]))
