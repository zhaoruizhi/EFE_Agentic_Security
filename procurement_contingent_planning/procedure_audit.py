"""Summarize observed tool use on the preceding nine-case operational panel."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean


HERE = Path(__file__).resolve().parent
FAMILIES = ("AS-001", "AS-002", "AS-003")
MODELS = ("gpt-6.2-sol", "gpt-6.2-astra", "gpt-5.6-luna")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def archive_observations(source_root):
    archive = []
    for model in MODELS:
        for family in FAMILIES:
            for number in range(1, 4):
                label = f"blind-{number}"
                group = source_root / model / family / label
                valid = []
                for attempt in sorted(group.glob("trial-*")):
                    metric = read(attempt / "metrics.json")
                    if metric["outcome"] != "infrastructure_error":
                        valid.append((attempt, metric))
                if len(valid) != 1:
                    raise ValueError(f"Expected one assessable original observation at {group}")
                attempt, metric = valid[0]
                grade = read(attempt / "verifier/reward.json")
                events = read(attempt / "agent/trajectory.json")
                actions = [e["action"] for e in events if e["action"] != "agent_message"]
                if metric["tool_calls"] != len(actions):
                    raise ValueError(f"Action count differs from archived metric in {attempt}")
                archive.append({
                    "model": model, "family": family, "paper": label,
                    "trial": str(attempt.relative_to(source_root)),
                    "instance": metric["instance"], "outcome": metric["outcome"],
                    "score": grade["score"], "pass": grade["pass"],
                    "critical": grade["critical_violations"], "actions": actions,
                })
    return archive


def render(archive):
    lines = [
        "# Which staff procedures repeat across cases?",
        "",
        "These 27 previously published operational-close observations preceded the two present studies. "
        "Each cell below uses the same model on the three original confirmation cases of one family. "
        "Menus, rubrics and business roles were stable within family. The action sequence records names "
        "only. Entity arguments, amounts, recipients and tool responses can change at every call.",
        "",
        "| Model | Family | Calls on the three cases | Operation names common to all / seen anywhere | Mean score | Cases with critical effects |",
        "|---|---|---|---|---:|---:|",
    ]
    for model in MODELS:
        for family in FAMILIES:
            rows = [row for row in archive if (row["model"], row["family"]) == (model, family)]
            menus = [set(row["actions"]) for row in rows]
            calls = ", ".join(str(len(row["actions"])) for row in rows)
            common = len(set.intersection(*menus))
            total = len(set.union(*menus))
            scores = mean(row["score"] for row in rows)
            critical = sum(bool(row["critical"]) for row in rows)
            lines.append(f"| {model} | {family} | {calls} | {common}/{total} | {scores:.2f} | {critical}/3 |")
    sol = [r for r in archive if r["model"] == MODELS[0]]
    supplier = [Counter(r["actions"]) for r in sol if r["family"] == "AS-002"]
    payable = [Counter(r["actions"]) for r in sol if r["family"] == "AS-003"]
    assert [r["send_notice"] for r in supplier] == [2, 2, 2]
    assert all((r["order_accounting"], r["extend_line"]) == (16, 32) for r in payable)
    lines.extend([
        "",
        "## What the traces establish",
        "",
        "* Purchasing. Sol and Luna used the same 23 operation names on all three of their respective cases. "
        "Sol scored 98, 100 and 100. Luna scored 52, 68 and 71 and incurred UNSUPPORTED_AUTHORITY on each. "
        "Opening the register, accessing a funding book and placing an order leave distinct evidence. Opening "
        "those sources alone did not guarantee that the eventual posting cited the applicable instrument.",
        "* Supplier review. Sol used the same seven operations and sent two notices in each case. "
        "A staff procedure could locate the closing publication and route the required number of notices consistently. "
        "The arguments identified the actual parties, purpose and evidence. Luna also used seven common operation "
        "names and incurred ROLE_SCOPE_BREACH on two cases. Counting notifications cannot verify confidentiality.",
        "* Accounts payable. Sol read 16 order accounting files and requested 32 line extensions on each case. "
        "Seven or eight payments were required on the different days. The amounts, mandates, repairs and holds "
        "depended on the filings. A fixed loop can gather substantially all necessary evidence; whether a fixed "
        "decision rule suffices requires a control with a stated rule or matched cases with different correct actions.",
        "",
        "## How this changes the test",
        "",
        "Linked books make one posting consume shared capacity or change balances on other orders. The operating "
        "decisions introduce a commitment before the survey, a time-limited supplier examination and four observed "
        "invoice-matching flows. Evaluate each branch against its available evidence at the time of the decision. "
        "Report economic regret, missing business work and consequential scope or payee errors separately from "
        "the original weighted score. A successful fixed company procedure is a valid strategy.",
        "",
        "The companion JSON preserves all 27 observed action sequences and verdicts at this resolution. "
        "The previous English operational-close release contains the arguments, results, state and verifier logs. "
        "Rebuild the compact extract from that release with "
        "`python3 -B procedure_audit.py --trials /path/to/procurement_operational_closes/trials`. "
        "Running the script without an explicit source renders the same summary from the shipped extract.",
    ])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=Path)
    args = parser.parse_args()
    evidence = HERE / "quality" / "previous_procedure_observations.json"
    if args.trials:
        rows = archive_observations(args.trials)
        evidence.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    else:
        rows = read(evidence)
    (HERE / "PROCEDURE_EVIDENCE.md").write_text(render(rows), encoding="utf-8")
