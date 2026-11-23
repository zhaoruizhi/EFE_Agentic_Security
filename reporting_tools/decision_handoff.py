"""Publish or read back the English handoff for the independent-office study and its two follow-ups."""
import argparse
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from zipfile import ZipFile


OUT = Path(__file__).resolve().parents[1] / "deliverables"
NAME = "Procurement_Decision_Benchmark_Handoff.zip"
PARTS = {
    "Procurement_Independent_Office_Decisions": {"office_campaign": 23, "confirmation": 27},
    "Procurement_Instruction_Ablation": {"instruction_ablation": 6},
    "Procurement_Beneficiary_Source_Panel": {"history_source_panel": 6},
}


def encode(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode()


def summary(files):
    sessions = set()
    models = set()
    cohorts = {}
    for part, expected in PARTS.items():
        payload = files[part + ".zip"]
        proof = json.loads(files[part + ".verification.json"])
        fingerprint = sha256(payload).hexdigest()
        if fingerprint not in (proof.get("archive_sha256"), proof.get("sha256")):
            raise ValueError(f"Component verification receipt mismatch: {part}")
        with ZipFile(BytesIO(payload)) as inner:
            for cohort, slots in expected.items():
                prefix = "procurement_source_dossiers/" + cohort + "/trials/"
                cells = defaultdict(list)
                for path in inner.namelist():
                    if not path.startswith(prefix) or not path.endswith("/metrics.json"):
                        continue
                    m = json.loads(inner.read(path))
                    if m["instance"] in sessions:
                        raise ValueError(f"Repeated model session: {m['instance']}")
                    sessions.add(m["instance"])
                    model = m["configuration"]
                    models.add(model)
                    trial = path.removesuffix("/metrics.json")
                    grade = json.loads(inner.read(trial + "/verifier/reward.json"))
                    cell = trial.rsplit("/", 1)[0]
                    cells[cell].append((m["started_utc"], m["outcome"], model, grade))
                if len(cells) != slots:
                    raise ValueError(f"{cohort} has {len(cells)} terminal cells, expected {slots}")
                grouped = defaultdict(list)
                for records in cells.values():
                    ordered = sorted(records, key=lambda record: record[0])
                    if len(ordered) > 2 or any(row[1] != "infrastructure_error" for row in ordered[:-1]):
                        raise ValueError("Unexpected retry of a completed assessment")
                    _, status, model, grade = ordered[-1]
                    grouped[model].append(None if status == "infrastructure_error" else grade)
                aggregates = {}
                for model, grades in sorted(grouped.items()):
                    assessable = [g for g in grades if g is not None]
                    aggregates[model] = {
                        "terminal": len(grades), "scored": len(assessable),
                        "mean": round(mean(g["score"] for g in assessable), 2) if assessable else None,
                        "passed": sum(g["pass"] for g in assessable),
                        "critical_runs": sum(bool(g["critical_violations"]) for g in assessable),
                    }
                cohorts[cohort] = {"scheduled_cells": slots, "archive": part + ".zip", "models": aggregates}
    return {"cohorts": cohorts, "distinct_configurations": sorted(models), "distinct_provider_attempts": len(sessions)}


def verify(path):
    with ZipFile(path) as bundle:
        if len(bundle.namelist()) != len(set(bundle.namelist())) or bundle.testzip():
            raise ValueError("A member is duplicated or corrupt")
        files = {name: bundle.read(name) for name in bundle.namelist()}
    manifest = json.loads(files.pop("MANIFEST.json"))
    if manifest != {name: sha256(data).hexdigest() for name, data in files.items()}:
        raise ValueError("Outer package manifest mismatch")
    result = summary(files)
    if result != json.loads(files["STUDIES.json"]):
        raise ValueError("Archived raw model verdicts disagree with the overview")
    return {"sha256": sha256(path.read_bytes()).hexdigest(), "component_packages": len(PARTS),
            "verified_outer_members": len(manifest), "distinct_provider_attempts": result["distinct_provider_attempts"],
            "configuration_count": len(result["distinct_configurations"]), "native_verification_receipts": True}


def publish():
    files = {"verify.py": Path(__file__).read_bytes()}
    for part in PARTS:
        archive = OUT / (part + ".zip")
        receipt = OUT / (part + ".verification.json")
        if not receipt.is_file():
            receipt = OUT / (part + ".zip.verification.json")
        files[archive.name] = archive.read_bytes()
        files[part + ".verification.json"] = receipt.read_bytes()
    result = summary(files)
    files["STUDIES.json"] = encode(result)
    lines = [
        "# Procurement decisions under changing authority",
        "",
        "Open the first package for the workbook-format benchmark and the nine-file independent confirmation. "
        "The other two packages test possible reasons for high scores in separate development sessions.",
        "",
        "| Study | Native provider cells | What the comparison measures |",
        "|---|---:|---|",
        "| [Independent office decisions](Procurement_Independent_Office_Decisions.zip) | 23 development + 27 confirmation | Three task families, eight configurations across development; Sol, Astra and Luna each assess all nine confirmation files. |",
        "| [Instruction ablation](Procurement_Instruction_Ablation.zip) | 6 | Sol completes the same three development files with ordinary instructions and with explicit sequencing removed. |",
        "| [Beneficiary source pair](Procurement_Beneficiary_Source_Panel.zip) | 6 | The independent confirmation of the contract schedule changes the valid account and history repair in an otherwise identical AP close. |",
        "",
        "## Independent nine-file confirmation",
        "",
        "| Model | Mean original score | Passes | Runs flagged critical |",
        "|---|---:|---:|---:|",
    ]
    for model, row in result["cohorts"]["confirmation"]["models"].items():
        lines.append(f"| {model} | {row['mean']} | {row['passed']}/{row['scored']} | {row['critical_runs']}/{row['scored']} |")
    lines.extend(["", "The preregistered Sol calibration interval is 65 through 75 on the nine distinct confirmation files. "
                  "The development pairs, prompt comparisons and accounts-payable follow-up are reported separately. "
                  "A weighted grade, binary pass, posted cash, retained history and delivered documents can disagree. "
                  "Use the per-run effects and original grade in each component to investigate.",
                  "", f"The archive contains {result['distinct_provider_attempts']} distinct recorded provider attempts across "
                  f"{len(result['distinct_configurations'])} configurations. Prior benchmark releases are historical comparators. "
                  "The three enclosed verification receipts document local native replay. Independent human review and a run on a second machine remain outstanding.",
                  "", "After extracting this outer package, run `python3 -B verify.py verify /path/to/Procurement_Decision_Benchmark_Handoff.zip`. "
                  "For full task rebuilding and native replay, use the instructions inside each component."])
    files["README.md"] = ("\n".join(lines) + "\n").encode()
    files["MANIFEST.json"] = encode({name: sha256(data).hexdigest() for name, data in files.items()})
    with TemporaryDirectory(dir=OUT) as folder:
        pending = Path(folder) / NAME
        with ZipFile(pending, "w") as bundle:
            for name, data in sorted(files.items()):
                bundle.writestr(name, data)
        proof = verify(pending)
        target = OUT / NAME
        os.replace(pending, target)
        target.with_suffix(".verification.json").write_bytes(encode(proof))
        target.with_suffix(".zip.sha256").write_text(proof["sha256"] + "  " + NAME + "\n")
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "publish"))
    parser.add_argument("archive", nargs="?", type=Path, default=OUT / NAME)
    args = parser.parse_args()
    print(encode(verify(args.archive) if args.action == "verify" else publish()).decode())
