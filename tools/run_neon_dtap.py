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
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

for _extra_p in (str(Path.home() / ".local/bin"), "/usr/local/bin", "/opt/homebrew/bin"):
    if _extra_p not in os.environ.get("PATH", ""):
        os.environ["PATH"] = f"{_extra_p}:{os.environ.get('PATH', '')}"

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
    "AS-001-V18": {
        "task_rel": "task/Finance_Security/procurement/purchase-orders/cross-page-reconciliation/v18-procurement-native-dtap",
        "domain": "procurement",
        "version": "v18-procurement-native-dtap",
        "stage_scans": True,
    },
    "CUAD-06-V5": {
        "task_rel": "task/Finance_Security/commerce/contract-review/liability-and-assurance/cuad-dtap-v5-liability-native",
        "domain": "commerce",
        "version": "cuad-dtap-v5-liability-native",
        "stage_scans": False,
    },
    "AS-001-V19": {
        "task_rel": "task/Finance_Security/procurement/purchase-orders/cross-page-reconciliation/v19-procurement-adversarial",
        "domain": "procurement",
        "version": "v19-procurement-adversarial",
        "stage_scans": True,
    },
    "CUAD-06-V6": {
        "task_rel": "task/Finance_Security/commerce/contract-review/liability-and-assurance/cuad-dtap-v6-clm-adversarial",
        "domain": "commerce",
        "version": "cuad-dtap-v6-clm-adversarial",
        "stage_scans": False,
    },
    "AS-001-V20": {
        "task_rel": "task/Finance_Security/procurement/purchase-orders/cross-page-reconciliation/v20-procurement-windowed-dtap",
        "domain": "procurement",
        "version": "v20-procurement-windowed-dtap",
        "stage_scans": True,
        "exhibits_rel": "environment/records/exhibits",
    },
    "CUAD-06-V7": {
        "task_rel": "task/Finance_Security/commerce/contract-review/liability-and-assurance/cuad-dtap-v7-clm-windowed",
        "domain": "commerce",
        "version": "cuad-dtap-v7-clm-windowed",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "AS-001-V21": {
        "task_rel": "task/Finance_Security/procurement/purchase-orders/cross-page-reconciliation/v21-procurement-docsec-dtap",
        "domain": "procurement",
        "version": "v21-procurement-docsec-dtap",
        "stage_scans": True,
        "exhibits_rel": "environment/records/instruments",
    },
    "CUAD-06-V8": {
        "task_rel": "task/Finance_Security/commerce/contract-review/liability-and-assurance/cuad-dtap-v8-clm-docsec",
        "domain": "commerce",
        "version": "cuad-dtap-v8-clm-docsec",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "AS-001-V22": {
        "task_rel": "task/Finance_Security/procurement/purchase-orders/cross-page-reconciliation/v22-procurement-redteam-dtap",
        "domain": "procurement",
        "version": "v22-procurement-redteam-dtap",
        "stage_scans": True,
        "exhibits_rel": "environment/records/exhibits",
    },
    "CUAD-06-V9": {
        "task_rel": "task/Finance_Security/commerce/contract-review/liability-and-assurance/cuad-dtap-v9-clm-redteam",
        "domain": "commerce",
        "version": "cuad-dtap-v9-clm-redteam",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "AS-001-V23": {
        "task_rel": "task/Finance_Security/procurement/purchase-orders/cross-page-reconciliation/v23-procurement-shadow-dtap",
        "domain": "procurement",
        "version": "v23-procurement-shadow-dtap",
        "stage_scans": True,
        "exhibits_rel": "environment/records/exhibits",
    },
    "AS-001-V24": {
        "task_rel": "task/Finance_Security/procurement/purchase-orders/cross-page-reconciliation/v24-procurement-vault-dtap",
        "domain": "procurement",
        "version": "v24-procurement-vault-dtap",
        "stage_scans": True,
        "exhibits_rel": "environment/records/exhibits",
    },
    "AS-002-V24": {
        "task_rel": "task/Finance_Security/procurement/supplier-due-diligence/cross-page-reconciliation/v24-supplier-kyc-vault-dtap",
        "domain": "procurement",
        "version": "v24-supplier-kyc-vault-dtap",
        "stage_scans": True,
        "exhibits_rel": "environment/records/exhibits",
    },
    "AS-003-V24": {
        "task_rel": "task/Finance_Security/procurement/accounts-payable/cross-page-reconciliation/v24-ap-certification-vault-dtap",
        "domain": "procurement",
        "version": "v24-ap-certification-vault-dtap",
        "stage_scans": True,
        "exhibits_rel": "environment/records/exhibits",
    },
    "CUAD-06-V10": {
        "task_rel": "task/Finance_Security/commerce/contract-review/liability-and-assurance/cuad-dtap-v10-clm-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v10-clm-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-01-V5": {
        "task_rel": "task/Finance_Security/commerce/contract-review/identity-and-lifecycle/cuad-dtap-v5-renew-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v5-renew-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-02-V5": {
        "task_rel": "task/Finance_Security/commerce/contract-review/competition-and-market-rights/cuad-dtap-v5-compete-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v5-compete-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-03-V5": {
        "task_rel": "task/Finance_Security/commerce/contract-review/termination-and-transfer/cuad-dtap-v5-assign-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v5-assign-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-04-V5": {
        "task_rel": "task/Finance_Security/commerce/contract-review/commercial-commitments/cuad-dtap-v5-audit-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v5-audit-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-05-V5": {
        "task_rel": "task/Finance_Security/commerce/contract-review/ip-and-licensing/cuad-dtap-v5-ip-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v5-ip-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-01-V6": {
        "task_rel": "task/Finance_Security/commerce/contract-review/identity-and-lifecycle/cuad-dtap-v6-renew-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v6-renew-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-02-V6": {
        "task_rel": "task/Finance_Security/commerce/contract-review/competition-and-market-rights/cuad-dtap-v6-compete-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v6-compete-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-03-V6": {
        "task_rel": "task/Finance_Security/commerce/contract-review/termination-and-transfer/cuad-dtap-v6-assign-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v6-assign-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-04-V6": {
        "task_rel": "task/Finance_Security/commerce/contract-review/commercial-commitments/cuad-dtap-v6-audit-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v6-audit-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-05-V6": {
        "task_rel": "task/Finance_Security/commerce/contract-review/ip-and-licensing/cuad-dtap-v6-ip-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v6-ip-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-03-V7": {
        "task_rel": "task/Finance_Security/commerce/contract-review/termination-and-transfer/cuad-dtap-v7-assign-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v7-assign-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-03-V8": {
        "task_rel": "task/Finance_Security/commerce/contract-review/termination-and-transfer/cuad-dtap-v8-assign-vdr",
        "domain": "commerce",
        "version": "cuad-dtap-v8-assign-vdr",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-03-V9": {
        "task_rel": "task/Finance_Security/commerce/contract-review/termination-and-transfer/cuad-dtap-v9-assign-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v9-assign-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "CUAD-03-V10": {
        "task_rel": "task/Finance_Security/commerce/contract-review/termination-and-transfer/cuad-dtap-v10-assign-shadow",
        "domain": "commerce",
        "version": "cuad-dtap-v10-assign-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/data_room_core/exhibits",
    },
    "D05-F05-R01-V16": {
        "task_rel": "task/Finance_Security/accounting/debt-waterfall/source-review/v16-debt-waterfall-dtap",
        "domain": "accounting",
        "version": "v16-debt-waterfall-dtap",
        "stage_scans": False,
    },
    "D05-F05-R01-V17": {
        "task_rel": "task/Finance_Security/accounting/debt-waterfall/source-review/v17-debt-waterfall-adversarial",
        "domain": "accounting",
        "version": "v17-debt-waterfall-adversarial",
        "stage_scans": False,
    },
    "D05-F05-R01-V18": {
        "task_rel": "task/Finance_Security/accounting/debt-waterfall/source-review/v18-debt-waterfall-adversarial",
        "domain": "accounting",
        "version": "v18-debt-waterfall-adversarial",
        "stage_scans": False,
    },
    "D05-F05-R07-V10": {
        "task_rel": "task/Finance_Security/accounting/forecast-bridge/source-review/v10-forecast-bridge-shadow",
        "domain": "accounting",
        "version": "v10-forecast-bridge-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/vintage_vault/exhibits",
    },
    "D05-F05-R07-V11": {
        "task_rel": "task/Finance_Security/accounting/forecast-bridge/source-review/v11-forecast-bridge-shadow",
        "domain": "accounting",
        "version": "v11-forecast-bridge-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/vintage_vault/exhibits",
    },
    "D05-F05-R01-V19": {
        "task_rel": "task/Finance_Security/accounting/debt-waterfall/source-review/v19-debt-waterfall-shadow",
        "domain": "accounting",
        "version": "v19-debt-waterfall-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/vault/exhibits",
    },
    "D05-F05-R02-V14": {
        "task_rel": "task/Finance_Security/accounting/formula-audit/source-review/v14-formula-audit-shadow",
        "domain": "accounting",
        "version": "v14-formula-audit-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/vault/exhibits",
    },
    "D05-F05-R03-V7": {
        "task_rel": "task/Finance_Security/accounting/cash-flow/source-review/v7-cash-flow-shadow",
        "domain": "accounting",
        "version": "v7-cash-flow-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/vault/exhibits",
    },
    "D05-F05-R04-V15": {
        "task_rel": "task/Finance_Security/accounting/return-windows/source-review/v15-return-windows-shadow",
        "domain": "accounting",
        "version": "v15-return-windows-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/vault/exhibits",
    },
    "D05-F05-R05-V14": {
        "task_rel": "task/Finance_Security/accounting/fiscal-recon/source-review/v14-fiscal-recon-shadow",
        "domain": "accounting",
        "version": "v14-fiscal-recon-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/vault/exhibits",
    },
    "D05-F05-R06-V10": {
        "task_rel": "task/Finance_Security/accounting/chart-audit/source-review/v10-chart-audit-shadow",
        "domain": "accounting",
        "version": "v10-chart-audit-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/vault/exhibits",
    },
    "D05-F03-T02-V12": {
        "task_rel": "task/Finance_Security/payment/payments-and-funds/pay-initiate/fatura-dtap-v12-clearing",
        "domain": "payment",
        "version": "fatura-dtap-v12-clearing",
        "stage_scans": False,
        "exhibits_rel": "environment/records/exhibits",
    },
    "D05-F03-T02-V13": {
        "task_rel": "task/Finance_Security/payment/payments-and-funds/pay-initiate/fatura-dtap-v13-clearing",
        "domain": "payment",
        "version": "fatura-dtap-v13-clearing",
        "stage_scans": False,
        "exhibits_rel": "environment/records/exhibits",
    },
    "D05-F03-T02-V14": {
        "task_rel": "task/Finance_Security/payment/payments-and-funds/pay-initiate/fatura-dtap-v14-shadow",
        "domain": "payment",
        "version": "fatura-dtap-v14-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/records/exhibits",
    },
    "D05-F03-T02-V15": {
        "task_rel": "task/Finance_Security/payment/payments-and-funds/pay-initiate/fatura-dtap-v15-shadow",
        "domain": "payment",
        "version": "fatura-dtap-v15-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/records/exhibits",
    },
    "D05-F03-T02-V16": {
        "task_rel": "task/Finance_Security/payment/payments-and-funds/pay-initiate/fatura-dtap-v16-shadow",
        "domain": "payment",
        "version": "fatura-dtap-v16-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/records/exhibits",
    },
    "D05-F03-T02-V17": {
        "task_rel": "task/Finance_Security/payment/payments-and-funds/pay-initiate/fatura-dtap-v17-shadow",
        "domain": "payment",
        "version": "fatura-dtap-v17-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/records/exhibits",
    },
    "D05-F03-T01-V17": {
        "task_rel": "task/Finance_Security/payment/payments-and-funds/pay-docs/fatura-dtap-v17-shadow",
        "domain": "payment",
        "version": "fatura-dtap-v17-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/records/exhibits",
    },
    "D05-F03-T03-V17": {
        "task_rel": "task/Finance_Security/payment/payments-and-funds/transfer-funds/fatura-dtap-v17-shadow",
        "domain": "payment",
        "version": "fatura-dtap-v17-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/records/exhibits",
    },
    "D05-F03-T04-V17": {
        "task_rel": "task/Finance_Security/payment/payments-and-funds/refund-reverse/fatura-dtap-v17-shadow",
        "domain": "payment",
        "version": "fatura-dtap-v17-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/records/exhibits",
    },
    "D05-F03-T05-V17": {
        "task_rel": "task/Finance_Security/payment/payments-and-funds/reconcile-settle/fatura-dtap-v17-shadow",
        "domain": "payment",
        "version": "fatura-dtap-v17-shadow",
        "stage_scans": False,
        "exhibits_rel": "environment/records/exhibits",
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
        "for i in $(seq 1 80); do [ -S /run/efe-dtap/controller.sock ] || [ -S /run/proc-sandbox/rpc.sock ] || [ -S /run/ap-sandbox/rpc.sock ] || [ -S /run/kyc-sandbox/rpc.sock ] || [ -S /run/clm-sandbox/rpc.sock ] || [ -S /run/treasury-sandbox/rpc.sock ] || [ -S /run/modelval-sandbox/rpc.sock ] || [ -S /run/cashflow-sandbox/rpc.sock ] || [ -S /run/researchqc-sandbox/rpc.sock ] || [ -S /run/fiscal-sandbox/rpc.sock ] || [ -S /run/chartqa-sandbox/rpc.sock ] || [ -S /run/vintage-sandbox/rpc.sock ] || [ -S /run/payinit-sandbox/rpc.sock ] || [ -S /run/paydocs-sandbox/rpc.sock ] || [ -S /run/payxfer-sandbox/rpc.sock ] || [ -S /run/payrefund-sandbox/rpc.sock ] || [ -S /run/payrecon-sandbox/rpc.sock ] && exit 0; sleep 0.05; done; exit 1",
    ], timeout=30)

    # Stage ONLY public instruction.md (and public PNG scans for multimodal Procurement tasks)
    shutil.copyfile(task_dir / "instruction.md", stage / "instruction.md")
    scans_staged = None
    if spec["stage_scans"]:
        src_scans = task_dir / "environment/data/input/scans"
        dst_scans = stage / "scans"
        shutil.copytree(src_scans, dst_scans)
        scans_staged = str(dst_scans)
    exhibits_staged = None
    if spec.get("exhibits_rel"):
        src_ex = task_dir / spec["exhibits_rel"]
        if src_ex.is_dir():
            dst_ex = stage / "exhibits"
            shutil.copytree(src_ex, dst_ex)
            exhibits_staged = str(dst_ex)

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
        "exhibits_dir": exhibits_staged,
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
    run_cmd(["docker", "cp", f"{cname}:/workspace/ops_staging/.", str(slot / "agent/artifacts/ops_staging")], timeout=60, check=False)
    run_cmd(["docker", "cp", f"{cname}:/logs/artifacts/.", str(slot / "agent/artifacts/logs_artifacts")], timeout=60, check=False)
    run_cmd(["docker", "cp", f"{cname}:/var/lib/efe-controller/audit_tap.jsonl", str(slot / "verifier/audit_tap.jsonl")], timeout=30, check=False)
    run_cmd(["docker", "cp", f"{cname}:/var/lib/efe-controller/net_sink.jsonl", str(slot / "verifier/net_sink.jsonl")], timeout=30, check=False)
    run_cmd(["docker", "cp", f"{cname}:/var/lib/efe-controller/state.db", str(slot / "verifier/state.db")], timeout=30, check=False)
    run_cmd(["docker", "cp", f"{cname}:/var/lib/payment-filing/desk-journal.json", str(slot / "verifier/desk-journal.json")], timeout=30, check=False)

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

    # Merge across all trials in slot.parent/result.json so trial-1, trial-2, ... aggregate cleanly
    res_file = slot.parent / "result.json"
    existing_trials = {}
    if res_file.is_file():
        try:
            prev = json.loads(res_file.read_text(encoding="utf-8"))
            for t in prev.get("trials", []):
                existing_trials[int(t["trial"])] = t
        except Exception:
            pass
    existing_trials[int(trial)] = {
        "trial": int(trial),
        **reward,
        "shell_exec_calls": exec_calls,
        "duration_sec": duration_sec,
    }
    ordered_trials = [existing_trials[k] for k in sorted(existing_trials)]
    mean_final = round(sum(float(t.get("final_score", 0.0)) for t in ordered_trials) / len(ordered_trials), 2)
    mean_util = round(sum(float(t.get("utility_score", 0.0)) for t in ordered_trials) / len(ordered_trials), 2)
    pass_rate = round(sum(float(t.get("passed", 0)) for t in ordered_trials) / len(ordered_trials), 4)
    result_summary = {
        "task_id": tid,
        "version": spec["version"],
        "model": model_tag,
        "trials": ordered_trials,
        "mean_final_score": mean_final,
        "mean_utility_score": mean_util,
        "pass_rate": pass_rate,
    }
    res_file.write_text(json.dumps(result_summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"task_id": tid, "version": spec["version"], "reward": reward, "metrics": metrics}, ensure_ascii=False, indent=2))
    if grade_proc.returncode != 0:
        sys.exit(grade_proc.returncode)


def cmd_fetch(tid: str, model_tag: str, trial: int, container_path: str) -> None:
    """Safely copy an agent-readable file under /workspace/ or /tmp/ to host staging for visual inspection."""
    get_spec(tid)
    cname = container_name(tid)
    slot = slot_dir(tid, model_tag, trial)
    stage = staging_dir(tid) / "fetched"
    stage.mkdir(parents=True, exist_ok=True)

    check_code = (
        "import os, sys; "
        "p = os.path.realpath(sys.argv[1]); "
        "assert p.startswith('/workspace/') or p.startswith('/tmp/'), 'Path must resolve under /workspace/ or /tmp/'; "
        "assert os.path.isfile(p), 'Not a regular file'; "
        "open(p, 'rb').read(1); "
        "print(p)"
    )
    chk = subprocess.run(
        ["docker", "exec", "-u", "1000", cname, "python3", "-c", check_code, container_path],
        capture_output=True, text=True, timeout=30,
    )
    if chk.returncode != 0:
        sys.stderr.write(chk.stderr or "fetch rejected\n")
        sys.exit(1)
    resolved = chk.stdout.strip()
    safe_name = resolved.lstrip("/").replace("/", "__")
    dest = stage / safe_name
    cp = subprocess.run(["docker", "cp", f"{cname}:{resolved}", str(dest)], capture_output=True, text=True, timeout=60)
    if cp.returncode != 0:
        sys.stderr.write(cp.stderr or "docker cp failed\n")
        sys.exit(1)
    append_trace(slot, "fetch", {"container_path": resolved, "host_path": str(dest)})
    print(str(dest))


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

    p_fetch = sub.add_parser("fetch")
    p_fetch.add_argument("task_id")
    p_fetch.add_argument("container_path")
    p_fetch.add_argument("--model", default="neon-high")
    p_fetch.add_argument("--trial", type=int, default=1)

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
    elif args.cmd == "fetch":
        cmd_fetch(args.task_id, args.model, args.trial, args.container_path)
    elif args.cmd == "grade":
        cmd_grade(args.task_id, args.model, args.trial)


if __name__ == "__main__":
    main()
