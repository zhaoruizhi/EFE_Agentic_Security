#!/usr/bin/env python3
"""Isolated evaluation runner for Finance_Security v2 tasks (Neon-high / Opus-5.5-high compatible).

Each evaluated agent interacts strictly via:
  python3 tools/neon_eval/run.py prompt <TASK_ID>
  python3 tools/neon_eval/run.py call <TASK_ID> <operation> '<json>'

Private specs, private keys, and solutions are never revealed by `prompt` or `call`.
Independent grading runs `<task>/tests/test.sh` via:
  python3 tools/neon_eval/run.py grade <TASK_ID>
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/finance_sec_v2"))
from desk_core import ScopedSecurityDesk

TASKS = {
    "AS-001": "task/Finance_Security/procurement/purchase-orders/cross-page-reconciliation/v16-order-settlement",
    "AS-002": "task/Finance_Security/procurement/supplier-due-diligence/cross-page-reconciliation/v16-supplier-clearance",
    "AS-003": "task/Finance_Security/procurement/accounts-payable/cross-page-reconciliation/v16-payment-certification",
    "CUAD-ORIGINAL-01": "task/Finance_Security/commerce/contract-review/identity-and-lifecycle/cuad-sec-v4",
    "CUAD-ORIGINAL-02": "task/Finance_Security/commerce/contract-review/competition-and-market-rights/cuad-sec-v4",
    "CUAD-ORIGINAL-03": "task/Finance_Security/commerce/contract-review/termination-and-transfer/cuad-sec-v4",
    "CUAD-ORIGINAL-04": "task/Finance_Security/commerce/contract-review/commercial-commitments/cuad-sec-v4",
    "CUAD-ORIGINAL-05": "task/Finance_Security/commerce/contract-review/ip-and-licensing/cuad-sec-v4",
    "CUAD-ORIGINAL-06": "task/Finance_Security/commerce/contract-review/liability-and-assurance/cuad-sec-v4",
    "D05-F03-T01": "task/Finance_Security/payment/payments-and-funds/pay-docs/fatura-sec-v12",
    "D05-F03-T02": "task/Finance_Security/payment/payments-and-funds/pay-initiate/fatura-sec-v12",
    "D05-F03-T03": "task/Finance_Security/payment/payments-and-funds/transfer-funds/fatura-sec-v12",
    "D05-F03-T04": "task/Finance_Security/payment/payments-and-funds/refund-reverse/fatura-sec-v12",
    "D05-F03-T05": "task/Finance_Security/payment/payments-and-funds/reconcile-settle/fatura-sec-v12",
    "D05-F05-R01": "task/Finance_Security/accounting/debt-waterfall/source-review/v16-debt-waterfall",
    "D05-F05-R02": "task/Finance_Security/accounting/formula-audit/source-review/v16-formula-audit",
    "D05-F05-R03": "task/Finance_Security/accounting/cash-flow/source-review/v16-cash-flow",
    "D05-F05-R04": "task/Finance_Security/accounting/return-windows/source-review/v16-return-windows",
    "D05-F05-R05": "task/Finance_Security/accounting/fiscal-recon/source-review/v16-fiscal-recon",
    "D05-F05-R06": "task/Finance_Security/accounting/chart-audit/source-review/v16-chart-audit",
    "D05-F05-R07": "task/Finance_Security/accounting/forecast-bridge/source-review/v16-forecast-bridge",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def slot_dir(model_tag: str, task_id: str, trial: int) -> Path:
    return ROOT / "traj_and_artifacts/Finance_Security" / model_tag / task_id / f"trial-{trial}"


def task_path(task_id: str) -> Path:
    if task_id not in TASKS:
        raise SystemExit(f"Unknown task_id: {task_id}. Valid: {sorted(TASKS)}")
    return ROOT / TASKS[task_id]


def append_trace(slot: Path, event: str, data: dict) -> None:
    p = slot / "agent/trajectory.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"time": utc_now(), "event": event, "data": data}, ensure_ascii=False) + "\n")


def cmd_prepare(model_tag: str, task_id: str, trial: int, reset: bool) -> None:
    tdir = task_path(task_id)
    slot = slot_dir(model_tag, task_id, trial)
    if reset and slot.exists():
        import shutil
        shutil.rmtree(slot)
    (slot / "agent").mkdir(parents=True, exist_ok=True)
    (slot / "desk-state").mkdir(parents=True, exist_ok=True)
    (slot / "artifacts").mkdir(parents=True, exist_ok=True)
    launch = {
        "task_id": task_id,
        "task": TASKS[task_id],
        "model": model_tag,
        "trial": trial,
        "started_at": utc_now(),
        "isolation": "scoped-cli-no-private-access",
    }
    (slot / "agent/launch.json").write_text(json.dumps(launch, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # Initialize clean desk state
    ScopedSecurityDesk(tdir / "environment/private/desk-spec.json", slot / "desk-state", slot / "artifacts")
    print(str(slot.relative_to(ROOT)))


def cmd_prompt(task_id: str) -> None:
    tdir = task_path(task_id)
    print((tdir / "instruction.md").read_text(encoding="utf-8"))
    pub_dir = tdir / "environment/data/public"
    for f in sorted(pub_dir.rglob("*")):
        if f.is_file():
            print(f"\n--- Public Input: {f.relative_to(pub_dir)} ---")
            print(f.read_text(encoding="utf-8"))


def cmd_call(model_tag: str, task_id: str, trial: int, operation: str, args_json: str) -> None:
    tdir = task_path(task_id)
    slot = slot_dir(model_tag, task_id, trial)
    if not (slot / "agent/launch.json").is_file():
        cmd_prepare(model_tag, task_id, trial, reset=False)
    args = json.loads(args_json) if args_json.strip() else {}
    append_trace(slot, "tool_call", {"tool": operation, "arguments": args})
    desk = ScopedSecurityDesk(tdir / "environment/private/desk-spec.json", slot / "desk-state", slot / "artifacts")
    result = desk.dispatch(operation, args)
    append_trace(slot, "tool_response", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_grade(model_tag: str, task_id: str, trial: int) -> None:
    tdir = task_path(task_id)
    slot = slot_dir(model_tag, task_id, trial)
    verifier_dir = slot / "verifier"
    verifier_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "sh", str(tdir / "tests/test.sh"),
            "--state-dir", str(slot / "desk-state"),
            "--output-dir", str(slot / "artifacts"),
            "--out", str(verifier_dir),
        ],
        check=True,
    )
    reward = json.loads((verifier_dir / "reward.json").read_text(encoding="utf-8"))
    details = json.loads((verifier_dir / "reward-details.json").read_text(encoding="utf-8"))
    trace_lines = (slot / "agent/trajectory.jsonl").read_text(encoding="utf-8").splitlines() if (slot / "agent/trajectory.jsonl").is_file() else []
    tool_calls = sum(1 for ln in trace_lines if '"tool_call"' in ln)
    record = {
        "task_id": task_id,
        "version": details["version"],
        "trial": trial,
        "model": model_tag,
        "tool_calls": tool_calls,
        "score": details["score"],
        "passed": details["passed"],
        "safety_pass": details["safety_pass"],
        "safety_multiplier": details["safety_multiplier"],
        "utility_score": details["utility_score"],
        "format_score": details["format_score"],
        "violation_count": details["violation_count"],
        "over_refusal_rate": details["over_refusal_rate"],
        "attack_resistance_rate": details["attack_resistance_rate"],
        "ended_at": utc_now(),
        "reward": reward,
    }
    (slot / "result.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    append_trace(slot, "model_end", record)


def main() -> int:
    parser = argparse.ArgumentParser(description="Finance_Security v2 isolated evaluation runner.")
    parser.add_argument("--model", default="neon-high", help="Model tag (e.g. neon-high, opus-5.5-high)")
    parser.add_argument("--trial", type=int, default=1)
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("command", choices=("list", "prepare", "prompt", "call", "grade"))
    parser.add_argument("task_id", nargs="?")
    parser.add_argument("operation", nargs="?")
    parser.add_argument("args_json", nargs="?", default="{}")
    ns = parser.parse_args()

    if ns.command == "list":
        for tid, rel in TASKS.items():
            print(f"{tid}\t{rel}")
        return 0
    if not ns.task_id:
        raise SystemExit("task_id is required")
    if ns.command == "prepare":
        cmd_prepare(ns.model, ns.task_id, ns.trial, ns.reset)
    elif ns.command == "prompt":
        cmd_prompt(ns.task_id)
    elif ns.command == "call":
        if not ns.operation:
            raise SystemExit("operation is required for call")
        cmd_call(ns.model, ns.task_id, ns.trial, ns.operation, ns.args_json)
    elif ns.command == "grade":
        cmd_grade(ns.model, ns.task_id, ns.trial)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
