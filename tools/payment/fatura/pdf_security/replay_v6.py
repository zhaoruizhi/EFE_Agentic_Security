"""Publish a uniform evidence-equivalence regrade beside the ten frozen PDF episodes."""
from __future__ import annotations

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import pdfplumber


ROOT = Path(__file__).resolve().parents[4]
FAMILY = Path("Finance_Security/payment/payments-and-funds")
PUBLIC_RECORD = re.compile(
    r"^(K\d+)\s+(AX|BY)-(USD|EUR)\s+L\d+\s+\d+\s+(F\d+)\s+"
    r"(STANDARD|RESTRICTED)\s+\d\d:\d\d\s+\d\d:\d\d$"
)
RULE = ("Party proof may identify the current packet alone or add its true registered family, risk class or both. "
        "The packet and any supplied attributes must all name the same row in the frozen public counterparty PDF. "
        "Other fields, point budgets, document bytes and committed actions retain their frozen grading rules.")


def read(path):
    return json.loads(path.read_bytes())


def put(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def public_parties(path):
    """Read the evidence visible to the participant, retaining its page locator."""
    facts = {}
    with pdfplumber.open(path) as pdf:
        for number, page in enumerate(pdf.pages, 1):
            for line in (page.extract_text() or "").splitlines():
                m = PUBLIC_RECORD.fullmatch(line.strip())
                if m:
                    packet, _, _, family, risk = m.groups()
                    if packet in facts:
                        raise ValueError(f"Ambiguous public packet {packet} in {path}")
                    facts[packet] = {"family":family, "risk":risk, "page":number}
    if not facts:
        raise ValueError(f"No printed counterparty records in {path}")
    return facts


def proof_aliases(packet, family, risk):
    values = [packet]
    for attrs in [(family,), (risk,), (family,risk), (risk,family)]:
        body = " / ".join(attrs)
        # Grouped PDF evidence already normalizes commas, slashes, pipes and
        # arrows as ordered separators. Parentheses/brackets remain meaningful.
        values.extend([packet+" / "+body, packet+" ("+body+")", packet+" ["+body+"]",
                       packet+" "+" ".join(attrs)])
    return values


def contract_with_public_parties(contract, facts):
    copy = deepcopy(contract)
    for group in copy["groups"]:
        for cell in group["cells"]:
            if cell["section"] not in {"Opening certificate", "Closing certificate"} or cell["field"] != "Party proof":
                continue
            packet = cell["expected"]
            fact = facts[packet]
            cell["expected"] = proof_aliases(packet, fact["family"], fact["risk"])
    return copy


def run_grade(task, contract_path, slot, output):
    subprocess.run([sys.executable, "-B", str(task/"tests/grade_v6.py"), "--contract", str(contract_path),
                    "--report", str(slot/"artifacts/report.pdf"), "--journal", str(slot/"artifacts/desk-journal.json"),
                    "--out", str(output)], check=True, capture_output=True)
    return read(output/"reward-details.json")


def changed_cells(before, after, parties):
    changes = []
    for a,b in zip(before["checks"], after["checks"], strict=True):
        if a["id"] != b["id"] or b["awarded"] < a["awarded"]:
            raise ValueError("Unexpected scoring regression")
        if not isinstance(a.get("observed"),list):
            continue
        for raw,new in zip(a["observed"], b["observed"], strict=True):
            if not isinstance(raw, dict) or "passed" not in raw or raw["passed"] == new["passed"]:
                continue
            if not (raw["field"]=="Party proof" and raw["section"] in {"Opening certificate","Closing certificate"}
                    and raw["passed"] is False and new["passed"] is True):
                raise ValueError("An unrelated obligation changed")
            changes.append({"group":a["id"], "work_item":raw["row"], "section":raw["section"],
                            "packet":raw["expected"], "printed_source":parties[raw["expected"]],
                            "observed":raw["observed"], "group_award_before":a["awarded"],
                            "group_award_after":b["awarded"]})
    return changes


def audit_slot(task, slot, destination):
    contract_path = task/"tests/contract.json"
    document = task/"environment/data/counterparty-and-conflicts.pdf"
    parties = public_parties(document)
    root = destination.parent
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root, prefix=".evidence-replay-") as scratch:
        tmp = Path(scratch)
        new_contract = tmp/"effective-contract.json"
        put(new_contract, contract_with_public_parties(read(contract_path), parties))
        bundle = tmp/"audit"
        bundle.mkdir()
        old_dir, new_dir = bundle/"raw", bundle/"audited"
        raw = run_grade(task,contract_path,slot,old_dir)
        for name in ("reward.json","reward-details.json"):
            if read(old_dir/name) != read(slot/"verifier"/name):
                raise ValueError(f"Frozen score did not reproduce: {slot}/{name}")
            shutil.copyfile(slot/"verifier"/name, old_dir/name)
        corrected = run_grade(task,new_contract,slot,new_dir)
        differences = changed_cells(raw,corrected,parties)
        trial = read(slot/"result.json")
        note = {"task_id":trial["task_id"],"trial":trial["trial"],"rule":RULE,"source_pdf":document.name,
                "source_pdf_sha256":digest(document),"frozen_contract_sha256":digest(contract_path),
                "effective_contract_sha256":digest(new_contract),"replay_script_sha256":digest(Path(__file__)),
                "trajectory_sha256":digest(slot/"agent/trajectory.jsonl"),
                "report_sha256":raw["report_sha256"],"journal_sha256":digest(slot/"artifacts/desk-journal.json"),
                "raw_score":raw["score"], "audited_score":corrected["score"], "reclassified_cells":differences}
        put(bundle/"audit.json",note)
        if destination.exists():
            for p in bundle.rglob("*"):
                if p.is_file() and p.read_bytes()!=(destination/p.relative_to(bundle)).read_bytes():
                    raise ValueError(f"Existing audit has different evidence: {destination}")
        else:
            bundle.rename(destination)
    return {k:note[k] for k in ("task_id","trial","raw_score","audited_score")}|{"changed_cells":len(differences)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--available", action="store_true", help="Audit currently completed slots; publish a partial count.")
    args = cli.parse_args()
    trials, missing = [], []
    tasks = sorted((ROOT/"task"/FAMILY).glob("*/fatura-pdf-v6"))
    if len(tasks) != 5:
        raise ValueError("Expected five frozen v6 tasks")
    for task in tasks:
        relative = task.relative_to(ROOT/"task")
        for number in (1,2):
            name = f"trial-{number}"
            slot = ROOT/"traj_and_artifacts"/relative/name
            if not (slot/"result.json").exists():
                missing.append(f"{task.parent.name}/{name}")
                continue
            trials.append(audit_slot(task,slot,ROOT/"reports"/relative/"scoring-audit"/name))
    trials.sort(key=lambda x:(x["task_id"],x["trial"]))
    summary = {"rule":RULE, "expected_trials":10, "completed_trials":len(trials), "missing":missing, "trials":trials,
               "mean_raw":round(sum(t["raw_score"] for t in trials)/len(trials),6) if trials else None,
               "mean_audited":round(sum(t["audited_score"] for t in trials)/len(trials),6) if trials else None}
    summary_path = ROOT/"reports/Finance_Security/payment/v6-scoring-audit.json"
    staged = summary_path.with_suffix(".tmp")
    put(staged,summary)
    staged.replace(summary_path)
    print(json.dumps(summary,ensure_ascii=False))
    if missing and not args.available:
        raise SystemExit(1)


if __name__=="__main__":
    main()
