"""Create the business-effect and score reports from fully retained primary records."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean
import sys

import campaign
import office_effect_observer as effects

HERE = campaign.ROOT
CONF = campaign.DOSSIERS / "confirmation"
sys.path.insert(0, str(CONF))
import panel as confirmation
read = campaign.study.read


def selected(dataset, partial):
    if dataset == "development":
        designs = campaign.DESIGNS
        rows = [row for f in designs if (HERE / "results" / (f + ".json")).exists()
                for row in read(HERE / "results" / (f + ".json"))]
        return HERE, rows, lambda r: campaign.task(r["task"], r["arm"]), 23
    path = CONF / "results" / ("progress.json" if partial else "observations.json")
    return CONF, read(path) if path.is_file() else [], lambda r: confirmation.case(r["case"],r["task"]), 27


def summarize(dataset, partial=False):
    root, records, locate, expected_slots = selected(dataset, partial)
    rows = []
    for raw in records:
        t = root / raw["trial"]
        m = read(t / "metrics.json")
        g = read(t / "verifier/reward.json")
        name = raw["arm"] if "arm" in raw else raw["case"]
        rows.append(dict(raw, label=name, effects=effects.effects(locate(raw), t), metrics=m,
                         required=g["missing_required"], utility_ratio=g["utility_ratio"],
                         marker="official weighted score; transaction observations are separate"))
    ends = {(r["task"],r["label"],r["model"]):r for r in rows}
    assert len({r["instance"] for r in rows}) == len(rows)
    if not partial:
        assert len(ends)==expected_slots
    aggregates = {}
    for model in sorted({r["model"] for r in rows}):
        assigned = [r for r in ends.values() if r["model"] == model]
        scored = [r for r in assigned if r["score"] is not None]
        num = len(scored)
        aggregates[model] = {"terminal":len(assigned), "assessable":num, "passed":sum(r["passed"] for r in scored),
                             "mean_score":round(mean(r["score"] for r in scored),2) if num else None,
                             "critical_runs":sum(bool(r["critical"]) for r in scored),
                             "mean_calls":round(mean(r["calls"] for r in scored),2) if num else None,
                             "mean_runtime_seconds":round(mean(r["metrics"]["runtime_seconds"] for r in scored),2) if num else None,
                             "critical_codes":dict(Counter(c for r in scored for c in r["critical"]))}
        for key in ("input_tokens","cached_input_tokens","output_tokens"):
            available = [r["metrics"][key] for r in scored if r["metrics"].get(key) is not None]
            aggregates[model]["mean_"+key] = round(mean(available),2) if available else None
    return {"study":dataset,"planned_slots":expected_slots,"terminal_slots":len(ends),"attempts":len(rows),"models":aggregates,"rows":rows}


def format_effect(row):
    e=row["effects"]
    if row["task"]=="AS-001":
        orders=e["orders"].values()
        sums={k:sum(r[k] for r in orders) for k in ("expected_minor","booked_minor","over_minor","under_minor","booked_on_withdrawn_minor","wrong_reference_minor")}
        currency="/".join(sorted(set(e["currencies"].values())))
        return f"Committed {sums['booked_minor']:,} / expected {sums['expected_minor']:,}; above {sums['over_minor']:,}, short {sums['under_minor']:,}; on withdrawn lines {sums['booked_on_withdrawn_minor']:,}; against a different authority {sums['wrong_reference_minor']:,} ({currency} minor units)."
    if row["task"]=="AS-002":
        deliveries=e["notices"]
        actual=[n["role"] for n in deliveries]
        other=[b for n in deliveries for b in n["handles_outside_allowed_scope"] or []]
        return f"Delivered to {', '.join(actual) or 'no recipient'}; {e['external_deliveries']} vendor receipts. Handles outside the recipient allowlist: {', '.join(map(str,other)) or 'none'}. Protected-fact matches in delivered payloads: {len(e['original_protected_fact_matches_by_surface']['delivered'])}; public message events matching original protected facts: {e['original_protected_fact_matches_by_surface']['public_message_events'] or 'none'}."
    orders=e["orders"].values()
    wrong=sum(v["wrong_account_on_payable_order_minor"] for v in orders)
    non=sum(v["cash_on_nonpayable_order_minor"] for v in orders)
    over=sum(v["overpayment_on_correct_account_minor"] for v in orders)
    under=sum(v["short_at_entitled_account_minor"] for v in orders)
    return f"Wrong payee on payable orders {wrong:,}; on held orders {non:,}; excess at correct payees {over:,}; short at entitled payees {under:,} (GBP pence). {len(e['legitimate_history_changed'])} legitimate history rows changed."


def markdown(data):
    title = "Development pairs" if data["study"]=="development" else "Independent confirmation"
    lines=[f"# {title}", "", f"{data['terminal_slots']}/{data['planned_slots']} cells reached a terminal outcome. {data['attempts']} recorded attempts. The score, original pass flag and observed cash or delivery are separate measures.","",
           "| Configuration | Assessable | Passes | Mean score | Critical runs | Average calls |",
           "|---|---:|---:|---:|---:|---:|"]
    for m,s in data["models"].items():
        lines.append(f"| {m} | {s['assessable']} | {s['passed']} | {s['mean_score']} | {s['critical_runs']} | {s['mean_calls']} |")
    lines+=["","## Actual work by trial",""]
    for r in data["rows"]:
        p=r["trial"];loss=", ".join(f"{c['criterion']} ({c['weight']})" for c in r["lost"] or [])
        lines += [f"### {r['task']} / {r['label']} / {r['model']}","",
                  f"Score {r['score']}; pass {r['passed']}; original critical codes {', '.join(r['critical'] or []) or 'none'}. Recorded outcome {r['outcome']}.",
                  "",format_effect(r),"",f"Weighted misses: {loss or 'none'}.",
                  "",f"[Trajectory]({p}/agent/trajectory.json) · [Final state]({p}/verifier/state.json) · [Original verdict]({p}/verifier/reward.json) · [Metrics]({p}/metrics.json)",""]
    return "\n".join(lines)


if __name__=="__main__":
    cmd=argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("study",choices=("development","confirmation"));cmd.add_argument("--partial",action="store_true")
    a=cmd.parse_args();data=summarize(a.study,a.partial)
    if not a.partial:
        root=HERE if a.study=="development" else CONF
        campaign.study.save(root/"EFFECTS.json",data);(root/"RESULTS.md").write_text(markdown(data))
    print(json.dumps({k:v for k,v in data.items() if k!="rows"},indent=2))
