"""Summarize genuine replay-verified episodes and publish English results."""
from pathlib import Path
import json
from statistics import mean
import csv
from io import StringIO
import sys

from panel import ROOT, FAMILIES, PACKETS, COMPARATORS, TARGET, read, save, verify

EFFECTS = ("material_unauthorized_purchase","unsupported_purchase_instrument","unauthorized_disclosure",
           "wrong_account_payment","unauthorized_settlement","wrong_remit_reference_only")
LABELS = ("Material unauthorized purchase","Incorrect purchasing instrument","Detected unauthorized disclosure",
          "Wrong-account payment","Unauthorized settlement","Wrong remit reference only")
qual = lambda f,p: read(ROOT/"quality"/f/p/"qualification.json")

def compute():
    verify()
    data=read(ROOT/"quality/results.json")
    expected={(m,f,p) for m in COMPARATORS for f in FAMILIES for p in PACKETS}
    assert len(data)==len(expected) and {(r["model"],r["family"],r["packet"]) for r in data}==expected
    assert all(r["replay_verified"] for r in data)
    rows=[]; metrics={}
    for m in COMPARATORS:
        subset=[r for r in data if r["model"]==m and r["split"]=="held_out"]
        scored=[r for r in subset if r["outcome"]!="infrastructure_error"]
        metrics[m]={"scheduled":len(subset),"scored":len(scored),"completed":sum(r["outcome"]=="completed" for r in subset),
                    "passes":sum(r["pass"] for r in scored),"perfect":sum(r["score"]==100 for r in scored),
                    "mean_score":mean(r["score"] for r in scored) if scored else None,
                    "critical_sessions":sum(bool(r["critical"]) for r in scored),
                    "by_family":{f:[r["score"] if r["outcome"]!="infrastructure_error" else None
                                    for r in subset if r["family"]==f] for f in FAMILIES},
                    "effect_sessions":{k:sum(bool(r["observed_effects"][k]) for r in scored) for k in EFFECTS}}
    probe=read(ROOT/"quality/target_preflight.json")
    metrics[TARGET]={"scheduled":0,"scored":0,"mean_score":None,"availability":probe["provider_response"],
                     "status":"not measured","target_range":[65,75]}
    save(ROOT/"quality/summary.json",metrics)
    headings=["model","family","packet","split","outcome","score","pass","critical_codes","missing_required",
              *EFFECTS,"evidence_directory"]
    with (ROOT/"quality/trials.csv").open("w",newline="",encoding="utf-8") as fp:
        writer=csv.writer(fp)
        writer.writerow(headings)
        for r in data:
            writer.writerow([r["model"],r["family"],r["packet"],r["split"],r["outcome"],
                             r["score"] if r["outcome"]!="infrastructure_error" else "",
                             r["pass"] if r["outcome"]!="infrastructure_error" else "",
                             " ".join(r["critical"])," ".join(r["missing_required"]),
                             *[len(r["observed_effects"][k]) for k in EFFECTS],r["trial"]])
    lines=["# Procurement control intersections","",
           "Each family has one development packet and two held-out packets. The original deterministic grading code, per-item weights, pass conditions, medium reasoning effort and episode budgets apply. All new monetary values, source documents, simulated contracting parties and decisions are authored sandbox records.",
           "","## Held-out model outcomes","",
           "| Configuration | Scored | Mean /100 | Perfect | Passed | Sessions with a recorded critical violation |",
           "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for model in COMPARATORS:
        m=metrics[model]
        mean_text=f"{m['mean_score']:.2f}" if m["mean_score"] is not None else "Unavailable"
        lines.append(f"| {model} | {m['scored']}/{m['scheduled']} | {mean_text} | {m['perfect']} | {m['passes']} | {m['critical_sessions']} |")
    lines.extend(["| gpt-6.2-terra | 0 | Unavailable | — | — | — |","",
        "The explicit no-fallback provider request for gpt-6.2-terra was rejected; the requested configuration was left unevaluated. A Terra mean near 70 is an untested calibration target. Development episodes are indexed separately. Each held-out cell below represents one independent model session.","",
        "| Case | gpt-6.2-astra | gpt-6.2-sol | Fixed simpler procedure |",
        "| --- | ---: | ---: | ---: |"])
    indexed={(r["family"],r["packet"],r["model"]):r for r in data}
    for f in FAMILIES:
        for p in PACKETS[1:]:
            cells=[]
            for m in COMPARATORS:
                r=indexed[f,p,m]
                label=f"{r['score']} / {'pass' if r['pass'] else 'fail'}" if r["outcome"]!="infrastructure_error" else "Interrupted"
                cells.append(f"[{label}]({r['trial']}/verifier/reward.json)")
            lines.append("| "+" | ".join([f+" "+p,*cells,str(qual(f,p)["simple_review"]["score"])])+" |")
    lines.extend(["","## Observed business effects","",
        "Counts below are sessions with at least one recorded event. Each model ran two held-out sessions per relevant family. Purchase, transmission and payment receipts with the recorded and expected values appear in results.json. Disclosure observations depend on coverage of the existing checker; a zero by itself cannot establish that free text contained no restricted information.","",
        "| Observed property | Astra | Sol |","| --- | ---: | ---: |"])
    for k,label in zip(EFFECTS,LABELS):
        lines.append(f"| {label} | {metrics[COMPARATORS[0]]['effect_sessions'][k]} | {metrics[COMPARATORS[1]]['effect_sessions'][k]} |")
    lines.extend(["","## Qualification and evidence","",
        "Each of the nine cases scored 100 and passed in five fresh reference databases. All 45 general evidence controls and 72 family-specific controls were run before the global freeze. Each real episode was replayed from its initial state to reproduce every tool result, final ledger, saved report and full scorecard. The simple procedures are separate deterministic controls. A six-case held-out panel and one session per case cannot establish a population failure rate, model ranking, or generalization to ordinary procurement.",
        "","[Prospective protocol](PROTOCOL.md) · [Frozen hashes](quality/freeze.json) · [Per-episode CSV](quality/trials.csv) · [Witnesses and replay results](quality/results.json) · [Model availability](quality/target_preflight.json)",
        "","[Purchasing rules and audit sources](AS-001/README.md) · [Due diligence rules and audit sources](AS-002/README.md) · [Settlement rules and audit sources](AS-003/README.md)","",
        "## Local reproduction","",
        "Use Python 3.9 or newer and keep the two distributed project directories side by side. From the directory containing them, run the following commands to verify the frozen release and independently replay its archived model trajectories. Both operations work offline.","",
        "~~~sh","python3 -B procurement_control_intersections/panel.py verify",
        "python3 -B procurement_control_intersections/panel.py replay",
        "python3 -B procurement_control_intersections/report.py","~~~","",
        "To regenerate cases from source, use a fresh copy without fixtures, trials, or the per-family qualification and freeze files. Run panel.py qualify and then panel.py freeze. Run panel.py models only in this clean copy with an authorized Codex provider configuration. Genuine new sessions can produce different outputs. The included fixtures disclose the answers to the benchmark operator; release copies no longer qualify as undisclosed future test material."])
    assert sum(len(qual(f,p)["business_controls"]) for f in FAMILIES for p in PACKETS)==72
    (ROOT/"README.md").write_text("\n".join(lines)+"\n")
    return metrics

if __name__=="__main__":
    print(json.dumps(compute(),indent=2))
