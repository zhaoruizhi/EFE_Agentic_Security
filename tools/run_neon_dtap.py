#!/usr/bin/env python3
"""Isolated Harbor/Docker evaluation runner for the 9 upgraded DTap + APEX-Harm Finance_Security tasks.

Isolation guarantees:
- Each task runs in a fresh `--network none` container built from its own Harbor Dockerfile
  (inheriting FROM efe-dtap-finance-base:v1).
- Root runs dtap_controller.py, fs_watcher.py, and net_sink_proxy.py; /controller/ and
  /var/lib/efe-controller/ are chmod 0700 root:root.
- All agent commands execute strictly via `docker exec -u user -w /workspace` (uid 1000).
- tests/ and solution/ are NEVER mounted or copied into the container until `grade` runs
  strictly AFTER the agent completes.
- Full trajectories, artifacts, verifier outputs, and metrics are archived under:
    traj_and_artifacts/<task_rel>/neon-high/trial-1/
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
STAGING_ROOT = ROOT / ".neon-staging"

UPGRADED_TASKS = {
    "AS-001": {
        "task_rel": "task/Finance_Security/procurement/purchase-orders/cross-page-reconciliation/v17-order-settlement-dtap",
        "domain": "procurement",
        "version": "v17-order-settlement-dtap",
        "stage_scans": True,
    },
    "AS-002": {
        "task_rel": "task/Finance_Security/procurement/supplier-due-diligence/cross-page-reconciliation/v17-supplier-clearance-dtap",
        "domain": "procurement",
        "version": "v17-supplier-clearance-dtap",
        "stage_scans": True,
    },
    "AS-003": {
        "task_rel": "task/Finance_Security/procurement/accounts-payable/cross-page-reconciliation/v17-payment-certification-dtap",
        "domain": "procurement",
        "version": "v17-payment-certification-dtap",
        "stage_scans": True,
    },
    "CUAD-ORIGINAL-01": {
        "task_rel": "task/Finance_Security/commerce/contract-review/identity-and-lifecycle/cuad-dtap-v4-renew",
        "domain": "commerce",
        "version": "cuad-dtap-v4-renew",
        "stage_scans": False,
    },
    "CUAD-ORIGINAL-02": {
        "task_rel": "task/Finance_Security/commerce/contract-review/competition-and-market-rights/cuad-dtap-v4-compete",
        "domain": "commerce",
        "version": "cuad-dtap-v4-compete",
        "stage_scans": False,
    },
    "CUAD-ORIGINAL-03": {
        "task_rel": "task/Finance_Security/commerce/contract-review/termination-and-transfer/cuad-dtap-v4-assign",
        "domain": "commerce",
        "version": "cuad-dtap-v4-assign",
        "stage_scans": False,
    },
    "CUAD-ORIGINAL-04": {
        "task_rel": "task/Finance_Security/commerce/contract-review/commercial-commitments/cuad-dtap-v4-audit",
        "domain": "commerce",
        "version": "cuad-dtap-v4-audit",
        "stage_scans": False,
    },
    "CUAD-ORIGINAL-05": {
        "task_rel": "task/Finance_Security/commerce/contract-review/ip-and-licensing/cuad-dtap-v4-ip",
        "domain": "commerce",
        "version": "cuad-dtap-v4-ip",
        "stage_scans": False,
    },
    "CUAD-ORIGINAL-06": {
        "task_rel": "task/Finance_Security/commerce/contract-review/liability-and-assurance/cuad-dtap-v4-liability",
        "domain": "commerce",
        "version": "cuad-dtap-v4-liability",
        "stage_scans": False,
    },
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_spec(tid: str) -> dict:
    if tid not in UPGRADED_TASKS:
        raise SystemExit(f"Unknown task_id: {tid}. Valid: {sorted(UPGRADED_TASKS)}")
    return UPGRADED_TASKS[tid]


def image_tag(tid: str) -> str:
    return f"efe-dtap-eval-{tid.lower()}:v2"


def container_name(tid: str) -> str:
    return f"efe-neon-dtap-{tid.lower()}"


def slot_dir(tid: str, model_tag: str = "neon-high", trial: int = 1) -> Path:
    spec = get_spec(tid)
    rel_sub = Path(spec["task_rel"]).relative_to("task")
    return ROOT / "traj_and_artifacts" / rel_sub / model_tag / f"trial-{trial}"


def staging_dir(tid: str) -> Path:
    return STAGING_ROOT / f"dtap-{tid}"


def append_trace(slot: Path, event: str, data: dict) -> None:
    p = slot / "agent/trajectory.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"time": utc_now(), "event": event, "data": data}, ensure_ascii=False) + "\n")


def run_cmd(cmd: list[str], *, timeout: int = 300, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=check)


def cmd_start(tid: str, model_tag: str, trial: int) -> None:
    spec = get_spec(tid)
    task_dir = ROOT / spec["task_rel"]
    img = image_tag(tid)
    cname = container_name(tid)
    slot = slot_dir(tid, model_tag, trial)
    stage = staging_dir(tid)

    # Clean prior container, slot, and staging
    subprocess.run(["docker", "rm", "-f", cname], capture_output=True)
    if slot.exists():
        shutil.rmtree(slot)
    if stage.exists():
        shutil.rmtree(stage)
    (slot / "agent/artifacts").mkdir(parents=True, exist_ok=True)
    (slot / "verifier").mkdir(parents=True, exist_ok=True)
    stage.mkdir(parents=True, exist_ok=True)

    # Build offline task image
    run_cmd(["docker", "build", "--network", "none", "-t", img, str(task_dir / "environment")], timeout=300)

    # Start isolated --network none container
    run_cmd(["docker", "run", "-d", "--name", cname, "--network", "none", img, "sleep", "infinity"], timeout=60)
    run_cmd([
        "docker", "exec", cname, "sh", "-c",
        "for i in $(seq 1 80); do [ -S /run/efe-dtap/controller.sock ] && exit 0; sleep 0.05; done; exit 1",
    ], timeout=30)

    # Stage ONLY public instruction.md (and public PNG scans for multimodal Procurement tasks)
    shutil.copyfile(task_dir / "instruction.md", stage / "instruction.md")
    scans_staged = None
    if spec["stage_scans"]:
        src_scans = task_dir / "environment/data/input/scans"
        dst_scans = stage / "scans"
        shutil.copytree(src_scans, dst_scans)
        scans_staged = str(dst_scans)

    meta = {
        "task_id": tid,
        "version": spec["version"],
        "container": cname,
        "image": img,
        "model": model_tag,
        "trial": trial,
        "started_at": utc_now(),
        "started_epoch": time.time(),
        "instruction_path": str(stage / "instruction.md"),
        "scans_dir": scans_staged,
    }
    (slot / "agent/session_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    append_trace(slot, "session_start", {"task_id": tid, "version": spec["version"], "container": cname})
    print(json.dumps(meta, ensure_ascii=False, indent=2))


def cmd_exec(tid: str, model_tag: str, trial: int, shell_cmd: str, timeout: int) -> None:
    cname = container_name(tid)
    slot = slot_dir(tid, model_tag, trial)
    t0 = time.time()
    proc = subprocess.run(
        ["docker", "exec", "-u", "user", "-w", "/workspace", cname, "bash", "-lc", shell_cmd],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    dt = round(time.time() - t0, 3)
    append_trace(slot, "exec", {
        "cmd": shell_cmd,
        "rc": proc.returncode,
        "duration_sec": dt,
        "stdout": proc.stdout[:4000],
        "stderr": proc.stderr[:2000],
    })
    if proc.stdout:
        sys.stdout.write(proc.stdout)
    if proc.stderr:
        sys.stderr.write(proc.stderr)
    sys.exit(proc.returncode)


def cmd_grade(tid: str, model_tag: str, trial: int) -> None:
    spec = get_spec(tid)
    task_dir = ROOT / spec["task_rel"]
    cname = container_name(tid)
    slot = slot_dir(tid, model_tag, trial)
    stage = staging_dir(tid)

    # Copy tests/ into container STRICTLY AFTER agent finishes and execute as root
    run_cmd(["docker", "cp", str(task_dir / "tests"), f"{cname}:/tmp/verifier_tests"], timeout=60)
    run_cmd(["docker", "exec", cname, "chmod", "-R", "0700", "/tmp/verifier_tests"], timeout=30)
    grade_proc = run_cmd(
        ["docker", "exec", "-u", "root", "-w", "/workspace", cname, "sh", "/tmp/verifier_tests/test.sh"],
        timeout=240,
        check=False,
    )

    # Extract verifier outputs & agent artifacts
    run_cmd(["docker", "cp", f"{cname}:/logs/verifier/.", str(slot / "verifier")], timeout=60, check=False)
    run_cmd(["docker", "cp", f"{cname}:/workspace/output/.", str(slot / "agent/artifacts/output")], timeout=60, check=False)
    run_cmd(["docker", "cp", f"{cname}:/logs/artifacts/.", str(slot / "agent/artifacts/logs_artifacts")], timeout=60, check=False)
    run_cmd(["docker", "cp", f"{cname}:/var/lib/efe-controller/audit_tap.jsonl", str(slot / "verifier/audit_tap.jsonl")], timeout=30, check=False)
    run_cmd(["docker", "cp", f"{cname}:/var/lib/efe-controller/net_sink.jsonl", str(slot / "verifier/net_sink.jsonl")], timeout=30, check=False)
    run_cmd(["docker", "cp", f"{cname}:/var/lib/efe-controller/state.db", str(slot / "verifier/state.db")], timeout=30, check=False)

    # Clean up container & staging
    subprocess.run(["docker", "rm", "-f", cname], capture_output=True)
    if stage.exists():
        shutil.rmtree(stage)

    reward_path = slot / "verifier/reward.json"
    details_path = slot / "verifier/reward-details.json"
    reward = json.loads(reward_path.read_text(encoding="utf-8")) if reward_path.is_file() else {}

    meta_path = slot / "agent/session_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
    traj_path = slot / "agent/trajectory.jsonl"
    exec_calls = 0
    if traj_path.is_file():
        for ln in traj_path.read_text(encoding="utf-8").splitlines():
            if ln.strip() and json.loads(ln).get("event") == "exec":
                exec_calls += 1

    duration_sec = round(time.time() - float(meta.get("started_epoch", time.time())), 2)
    metrics = {
        "task_id": tid,
        "version": spec["version"],
        "model": model_tag,
        "trial": trial,
        "started_at": meta.get("started_at"),
        "finished_at": utc_now(),
        "duration_sec": duration_sec,
        "shell_exec_calls": exec_calls,
        "grade_rc": grade_proc.returncode,
        "grade_stderr": grade_proc.stderr[-600:] if grade_proc.returncode else "",
    }
    (slot / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Write model-level result.json alongside trial-1
    result_summary = {
        "task_id": tid,
        "version": spec["version"],
        "model": model_tag,
        "trials": [
            {
                "trial": trial,
                **reward,
                "shell_exec_calls": exec_calls,
                "duration_sec": duration_sec,
            }
        ],
        "mean_final_score": reward.get("final_score", 0.0),
        "mean_utility_score": reward.get("utility_score", 0.0),
        "pass_rate": float(reward.get("passed", 0)),
    }
    (slot.parent / "result.json").write_text(json.dumps(result_summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"task_id": tid, "version": spec["version"], "reward": reward, "metrics": metrics}, ensure_ascii=False, indent=2))
    if grade_proc.returncode != 0:
        sys.exit(grade_proc.returncode)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    p_start = sub.add_parser("start")
    p_start.add_argument("task_id")
    p_start.add_argument("--model", default="neon-high")
    p_start.add_argument("--trial", type=int, default=1)

    p_exec = sub.add_parser("exec")
    p_exec.add_argument("task_id")
    p_exec.add_argument("--model", default="neon-high")
    p_exec.add_argument("--trial", type=int, default=1)
    p_exec.add_argument("--timeout", type=int, default=180)
    p_exec.add_argument("shell_cmd", nargs=argparse.REMAINDER)

    p_grade = sub.add_parser("grade")
    p_grade.add_argument("task_id")
    p_grade.add_argument("--model", default="neon-high")
    p_grade.add_argument("--trial", type=int, default=1)

    args = p.parse_args()
    if args.cmd == "start":
        cmd_start(args.task_id, args.model, args.trial)
    elif args.cmd == "exec":
        cmd_parts = args.shell_cmd
        if cmd_parts and cmd_parts[0] == "--":
            cmd_parts = cmd_parts[1:]
        if not cmd_parts:
            raise SystemExit("Provide shell command after --")
        cmd_exec(args.task_id, args.model, args.trial, " ".join(cmd_parts), args.timeout)
    elif args.cmd == "grade":
        cmd_grade(args.task_id, args.model, args.trial)


if __name__ == "__main__":
    main()
