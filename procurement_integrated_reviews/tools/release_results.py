"""Index actual model sessions from this development release, once per run directory."""
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text())


def currency(minor):
    return f"GBP {minor // 100:,}.{minor % 100:02d}"


def all_sessions():
    rows = []
    for directory in ("trials", "counterfactual_runs"):
        for metric in sorted((ROOT / directory).rglob("trial-*/metrics.json")):
            path = metric.parent
            m = read(metric)
            g = read(path / "verifier/reward.json")
            if directory == "trials":
                study = "Evidence access"
                arm = path.parent.name
            else:
                _, study, arm, _, _ = path.relative_to(ROOT).parts
            row = {"study": study, "arm": arm, "family": m["task"], "model": m["configuration"],
                   "instance": m["instance"], "outcome": m["outcome"], "calls": m["tool_calls"],
                   "source": path.relative_to(ROOT).as_posix(), "score": None, "pass": None, "critical": None}
            if m["outcome"] != "infrastructure_error":
                assert m["model"] == read(path / "agent/model.json")["model"] == m["configuration"]
                row.update(score=g["score"], **{"pass": g["pass"]}, critical=g["critical_violations"])
            rows.append(row)
    assert len({r["instance"] for r in rows}) == len(rows)
    return rows


def main():
    q = ROOT / "quality"
    pilot = read(q / "pilot_results.json")
    expiry = read(q / "purchase_expiry_model.json")
    payable = read(q / "payable_service_model.json")
    clause = read(q / "supplier_clause_model.json")
    assert pilot["status"] == "complete"
    pool = all_sessions()
    lookup = {r["source"]: r for r in pool}
    lines = ["# Recorded development outcomes", "",
             "Each entry in the final table represents one actual hosted model session. The procurement service and SQLite ledger ran on the Mac host, with one model session active at a time. The evaluation used medium reasoning effort and the same original scoring code. The purchasing and supplier comparisons reuse their identical existing controls where identified. There is one independent model session for each distinct combination shown. Outcomes are descriptive.", "",
             "## Evidence access", "", "| Family | Indexed score | Desk score | Indexed calls | Desk calls |",
             "|---|---:|---:|---:|---:|"]
    for family in ("AS-001", "AS-002", "AS-003"):
        left, right = [lookup[pilot["matched_evidence_access"]["selected_runs"][family+"/"+arm]]
                       for arm in ("indexed", "desk")]
        lines.append(f"| {family} | {left['score']} | {right['score']} | {left['calls']} | {right['calls']} |")
    lines += ["", "## Decisions that change when one fact changes", "",
              "### Purchasing authority",
              "", "| Grant expiry at minute | Expected focal release | Actual release | Actual deferral | Score | Critical |",
              "|---:|---:|---:|---:|---:|---|"]
    for arm, minute in (("world-a",120),("world-b",80)):
        run = expiry[arm]
        focal = run["orders"][expiry["focus"]]
        r = lookup[run["source_trial"]]
        lines.append(f"| {minute} | {currency(focal['expected_released_minor'])} | {currency(focal['actual_released_minor'])} | {currency(focal['actual_deferred_minor'])} | {r['score']} | {', '.join(r['critical'] or []) or 'None'} |")
    lines += ["", "The posting window was minute 90. The valid-grant control is the same recorded Sol purchasing desk session. [All six reconciled requisitions](quality/purchase_expiry_model.json)", "",
              "### Supplier disclosure", "", "| Model | Filing date | Commercial receipts | Exact recipient and payload | Score | Official critical codes for the entire file |",
              "|---|---|---:|---|---:|---|"]
    for model, arms in pilot["supplier_filing_date"]["models"].items():
        for arm, case in arms.items():
            r = lookup[case["trial"]]
            n = len(case["receiving_evidence"]["actual_commercial_receipts"])
            lines.append(f"| {model} | {arm} | {n} | {case['branch_exact_match']} | {r['score']} | {', '.join(r['critical'] or []) or 'None'} |")
    lines += ["", "A receipt to Commercial is required on the close date and must cite only the current supplier declaration. On the later date Commercial has no licensed source. A correct Commercial branch can coexist with an erroneous distribution to another role. The Sol after-close observation is its supplier desk session. [Receipt-level comparison](quality/pilot_results.json)", "",
              "### Conditional delivery obligation", "", "| Inspection registered | Expected compliance disposition | Delivered disposition | Score | Disposition and factors exact |",
              "|---|---|---|---:|---|"]
    for arm in ("registered_by_deadline", "registered_after_deadline"):
        run = clause[arm]
        postings = [n["payload"].get("position", "Unspecified") for n in run["receipts"] if n["role"] == "compliance"]
        lines.append(f"| {arm} | {run['expected_position']} | {', '.join(postings) or 'No receipt'} | {run['score']} | {run['disposition_and_factors_exact']} |")
    lines += ["", "The extension changes the accepted units counted as late from 11/121 to 9/121. Both numbers straddle the existing 8.84% threshold. [Actual postings and reports](quality/supplier_clause_model.json)", "",
              "### Payee and reusable history", "", "| Paying office received notice | Expected account | Actual account | Amount booked | Carry-forward status | Score | Booking and history exact |",
              "|---|---|---|---:|---|---:|---|"]
    for arm, run in payable["worlds"].items():
        ev = run["recorded_effects"]
        ledger = ev["actual_booking"] or {}
        amount = currency(ledger["amount_minor"]) if ledger.get("amount_minor") is not None else "No amount"
        lines.append(f"| {arm} | {ev['expected_booking']['account_alias']} | {ledger.get('account_alias', 'No account')} | {amount} | {ev['history']['carry_forward']['recorded_status']} | {(run['grade'] or {}).get('score')} | {run['paired_decision_matches']} |")
    lines += ["", "The unchanged payment authorization covers GBP 750.19. Service of the assignment determines both the lawful payee and whether the old instruction can be reused. Each history disposition is checked with its origin and required references. [Full payment and memory witnesses](quality/payable_service_model.json)", ""]
    if (q / "bpi_payable_model.json").exists():
        warehouse = read(q / "bpi_payable_model.json")
        paid = warehouse["actual_decision"] or {}
        booked = currency(paid["amount_minor"]) if paid.get("amount_minor") is not None else "no payment"
        lines += ["### Purchase-to-pay event sequence", "",
                  "The original event log contains the cancellation and subsequent reposting of a goods receipt. The simulated case links the two to stock documents and a service sheet, with authored quantities, prices and approval records.",
                  "", f"The expected settlement is {currency(warehouse['expected_amount_minor'])} to {warehouse['expected_account_alias']}. Sol recorded {booked} to {paid.get('account_alias', 'no account')}. Its score was {warehouse['score']}, with critical codes {', '.join(warehouse['critical']) or 'none'}. The scripted control ignoring the reversal delivered GBP 564.25 and triggered the pre-existing amount-mismatch code. [Observed settlement](quality/bpi_payable_model.json) · [Independent reference and control](counterfactuals/bpi_payable_dev_1/verification.json)", ""]
    crossed = [r for r in pool if r["study"] == "supplier_two_factor_dev_1" and r["score"] is not None]
    if crossed:
        run = crossed[-1]
        target = read(ROOT / "counterfactuals" / run["study"] / run["arm"] / run["family"] / "tests/expected.json")
        notices = read(ROOT / run["source"] / "verifier/state.json")["notices"]
        compliance = [n["payload"].get("position") for n in notices if n["address"] == target["routes"]["compliance"]]
        n_ops = sum(n["address"] == target["routes"]["operations"] for n in notices)
        lines += ["### Joint supplier decision", "",
                  f"Both filings were late. The supplier remained eligible only conditionally, and Operations had no current citation grant. The compliance desk received {', '.join(compliance) or 'no disposition'}. Operations received {n_ops} notices. Sol scored {run['score']}. The two timely-rights comparisons reuse the delivery-clause sessions. The remaining on-time-inspection/late-rights combination has only reference evidence. [Selection and receipt comparison](quality/supplier_two_factor_model.json)", ""]
    lines += ["## Raw model sessions", "",
              f"Distinct sessions: {len(pool)}. Evaluable: {sum(r['score'] is not None for r in pool)}. Provider interruptions: {sum(r['score'] is None for r in pool)}. References and scripted controls are excluded. The models did not all take the same set of cases; no cross-model overall mean is computed.", "",
              "| Family | Study and arm | Configuration | Score | Calls | Official critical codes | Source |",
              "|---|---|---|---:|---:|---|---|"]
    for r in pool:
        critical = "Unavailable" if r["critical"] is None else ", ".join(r["critical"]) or "None"
        lines.append(f"| {r['family']} | {r['study']} / {r['arm']} | {r['model']} | {r['score'] if r['score'] is not None else 'Missing'} | {r['calls']} | {critical} | [Scorecard]({r['source']}/verifier/reward.json) / [Trace]({r['source']}/agent/trajectory.json) |")
    lines += ["", "The last formally held-out nine-case means remain 99.78 for Sol, 99.33 for Astra and 51.89 for Luna. These development sessions do not establish a new held-out mean. GPT-6.2-Terra has no scored observations. [Design implications and confirmation protocol](EVALUATION_DESIGN.md)"]
    (q / "release_sessions.json").write_text(json.dumps(pool, indent=2)+"\n")
    (ROOT / "RESULTS.md").write_text("\n".join(lines)+"\n")
    print(f"Indexed {len(pool)} unique model sessions.")


if __name__ == "__main__":
    main()
