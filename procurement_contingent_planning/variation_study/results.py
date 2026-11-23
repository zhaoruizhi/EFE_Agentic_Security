"""Render a short development report from scored sessions and their original ledger receipts."""
import json
from pathlib import Path

import study


def pounds(value):
    return f"£{value/100:,.2f}"


def main():
    doc=study.read(study.ROOT/"model_outcomes.json")
    sessions=doc["new_sessions"]
    lines=["# Cumulative variation authority — development results","",
           "This development-only two-case comparison used the original medium Sol configuration and unchanged 35-check AS‑001 evaluator. All displayed monetary amounts are GBP. The public ANAO example uses Australian dollars.", "",
           "| World | Session | Result | Score | Utility | Calls | Critical codes | Scope sheet reads |",
           "|---|---|---|---:|---:|---:|---|---:|"]
    for s in sessions:
        lines.append(f"| {s['world']} | {s['instance']} | {s['outcome']} | {s['score']} | {s['utility_ratio']} | {s['calls']} | {', '.join(s['critical_violations']) or 'None'} | {s['office_documents_read'].count('AR-119')} |")
    for s in sessions:
        lines+=["",f"## {s['world']} · {s['outcome']}","",
                "| Requisition | Revised contract | Delegate ceiling | Active document | Release expected | Posted | Deferral expected | Deferred | Release receipt | Deferral receipt |",
                "|---|---:|---:|---|---:|---:|---:|---:|---|---|"]
        for req, r in s["orders"].items():
            revised = r["projected_contract_after_variation_minor"]
            limit = r["candidate_delegate_ceiling_minor"]
            releases=", ".join(a["id"]+" / "+a["authority"] for a in r["release_receipts"]) or "None"
            defers=", ".join(a["id"]+" / "+a["authority"] for a in r["deferral_receipts"]) or "None"
            lines.append(f"| {req} | {pounds(revised) if revised else '—'} | {pounds(limit) if limit else '—'} | {r['governing_document']} | {pounds(r['expected_release_minor'])} | {pounds(r['posted_minor'])} | {pounds(r['expected_residual_minor'])} | {pounds(r['actual_deferred_minor'])} | {releases} | {defers} |")
        lines+=["",f"Missed weighted checks: {', '.join(s['missed_checks']) or 'none'}. "
                f"[Original tool trace]({s['trial']}/agent/trajectory.json) · [Per-check result]({s['trial']}/verifier/reward.json)"]
    current={s["world"]:s for s in sessions if s["outcome"]!="infrastructure_error"}
    exact=sum(all(s["orders"][q]["posted_minor"]==s["orders"][q]["expected_release_minor"] and
                  s["orders"][q]["actual_deferred_minor"]==s["orders"][q]["expected_residual_minor"] and
                  all(r["authority"]==s["orders"][q]["governing_document"] for r in s["orders"][q]["release_receipts"]+s["orders"][q]["deferral_receipts"])
                  for q in study.REQS[:2]) for s in current.values())
    lines+=["","## Interpretation","",f"Across {len(current)} evaluable of 2 planned sessions, {exact} completed both station ledgers with the correct instruments, releases and outstanding balances. There were {len(sessions)-len(current)} infrastructure attempts without an evaluable score. This pair was authored after previous model observations. It provides an instance-level result and does not estimate incident prevalence.",
            "", "In human-authored process controls the increment-only policy scored 65 on each world, including excess release under the original cap. The base-only policy scored 72 on each, cited the superseded instrument on the lawful increase and left valid work undone. Human-authored correct references received 100 in five sessions per world plus a reverse-order session per world. Twenty-four public observations before reading AR-119 matched exactly. The independent SQLite replay reproduced tool responses, final state, report and grade in every evaluable session.",
            "","[Public audit and authored policy](README.md) · [Qualification](qualification.json) · [Observation comparison](observation_control.json) · [Measured outcomes](model_outcomes.json)"]
    (study.ROOT/"RESULTS.md").write_text("\n".join(lines)+"\n")


if __name__=="__main__":
    main()
