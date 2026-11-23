"""Build or verify the portable English procurement evidence pilot using the Python standard library."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent
PILOT = "procurement_integrated_reviews"
BASE = "procurement_decision_pairs"
OLD = "procurement_operational_closes"
DEFAULT = ROOT / "deliverables" / "Procurement_Evidence_Design_Pilot.zip"
MANIFEST = "EVIDENCE_MANIFEST.json"
PRIOR = "Procurement_Operational_Closes.zip"
NOTE = """# Earlier evidence cited by this pilot

Historical model runs, control experiments and aggregate results discussed in
`procurement_integrated_reviews/CEILING_AUDIT.md` are available in the separate
download **Procurement_Operational_Closes.zip**, supplied with the previous release.
Extract that archive into a separate directory to follow those historical links.
This pilot includes the earlier family templates and locked scoring dependency
required by its own workbench. Its raw runs are under
`procurement_integrated_reviews/trials/` and, when present,
`procurement_integrated_reviews/counterfactual_runs/`.

The evidence manifest binds each recorded trial to its staged instruction, business
runtime, seed, provider driver, raw tool trajectory and local verification artifacts.
The driver supplies the instruction as the user prompt. Its developer instruction,
tool definition and requested settings are in the included model driver. These
fingerprints document the reconstructable inputs. Provider-private messages and
wire-level transport logs were not recorded.
"""
ALLOWED = {".md", ".py", ".json", ".sh", ".toml", ".csv", ".txt", ".html", ".jsonl"}
DIRS = ("fixtures", "trials", "quality", "tools", "desk_sources", "counterfactuals", "counterfactual_runs")
REQUIRED_TRIAL = ("metrics.json", "agent/trajectory.json", "verifier/initial.json",
                  "verifier/state.json", "verifier/reward.json")
PROTECTED = re.compile(r"/(?:Users|home)/[\w.\-]+/|/private/var/" r"folders/|"
                       r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|"
                       r"\b(?:sk-(?:proj-)?|gh[pousr]_|xox[baprs]-)[a-zA-Z0-9_-]{20,}")
HAN = re.compile(r"[\u3400-\u9fff]")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def permitted(name):
    path = PurePosixPath(name)
    if path.is_absolute() or any(p.startswith(".") or p in ("__pycache__", "node_modules")
                                 for p in path.parts) or not name.isascii():
        return False
    return path.suffix in ALLOWED or path.name in ("Dockerfile", "proc")


def source_files(root):
    entries = {}
    pilot = root / PILOT
    trees = [pilot / d for d in DIRS if d != "fixtures"]
    trees.extend(p.parent for p in (pilot / "fixtures").glob("AS-*/*/qualification.json"))
    trees.extend([root / BASE / "base", root / BASE / "families"])
    trees += [root / OLD / family for family in ("AS-001", "AS-002", "AS-003")]
    files = [p for p in pilot.iterdir() if p.is_file()]
    files += [root / BASE / name for name in ("run.py", "BASELINE_LOCK.json")]
    for location in trees:
        if location.is_dir():
            for folder, dirs, names in os.walk(location, followlinks=False):
                dirs[:] = [name for name in dirs if name.isascii() and not name.startswith(".")
                           and name not in ("__pycache__", "node_modules") and not (Path(folder)/name).is_symlink()]
                files.extend(Path(folder) / name for name in names)
    for path in files:
        name = path.relative_to(root).as_posix()
        if not permitted(name):
            continue
        if path.is_symlink():
            raise ValueError(f"Unsupported symbolic link at {name}")
        data = path.read_bytes()
        text = data.decode("utf-8")
        if HAN.search(text) or PROTECTED.search(text):
            raise ValueError(f"Non-English prose or local/private data found in {name}")
        entries[name] = data
    entries["PRIOR_EVIDENCE.md"] = NOTE.encode()
    return entries


def input_index(entries):
    result = []
    for name in sorted(entries):
        if not (name.endswith("/metrics.json") and
                name.startswith((PILOT + "/trials/", PILOT + "/counterfactual_runs/"))):
            continue
        path = PurePosixPath(name)
        trial = path.parent.as_posix()
        parts = path.parts
        metric = json.loads(entries[name])
        if parts[1] == "trials":
            _, _, model, family, packet, arm, _, _ = parts
            task = f"{PILOT}/fixtures/{family}/{packet}/{arm}/{family}"
        else:
            _, _, pair, world, model, _, _ = parts
            family = metric["task"]
            task = f"{PILOT}/counterfactuals/{pair}/{world}/{family}"
        if model != metric["configuration"] or family != metric["task"]:
            raise ValueError(f"Trial metadata and directory differ at {trial}")
        for rel in REQUIRED_TRIAL:
            if f"{trial}/{rel}" not in entries:
                raise ValueError(f"Missing {rel} for {trial}")
        if metric["outcome"] == "completed" and f"{trial}/agent/model.json" not in entries:
            raise ValueError(f"Missing selected model for {trial}")
        metadata = entries.get(f"{trial}/agent/model.json")
        if metadata is not None and (json.loads(metadata)["model"] != model or metric.get("model") != model):
            raise ValueError(f"Selected provider model differs for {trial}")
        def sig(rel):
            return digest(entries[rel])
        run_files = {k[len(trial)+1:]: digest(v) for k, v in entries.items() if k.startswith(trial+"/")}
        inputs = {p: sig(task+"/"+p) for p in ("instruction.md", "environment/case.py", "environment/data/seed.json")}
        result.append({"trial": trial, "task_directory": task, "configuration": model,
                       "outcome": metric["outcome"], "staged_inputs": inputs,
                       "model_driver_sha256": sig(BASE+"/base/model_driver.py"),
                       "service_runtime_sha256": sig(BASE+"/base/shared/runtime.py"), "raw_files": run_files})
    return result


def checked_manifest(entries):
    locked = json.loads(entries[BASE + "/BASELINE_LOCK.json"])["members"]
    for name, sha in locked.items():
        if digest(entries[BASE+"/base/"+name]) != sha:
            raise ValueError(f"Historical baseline fingerprint differs for {name}")
    qualified = [p for p in entries if p.startswith(PILOT+"/fixtures/") and p.endswith("/qualification.json")]
    for path in qualified:
        top = str(PurePosixPath(path).parent)
        for rel, sha in json.loads(entries[path])["file_hashes"].items():
            if digest(entries[top+"/"+rel]) != sha:
                raise ValueError(f"Staged fixture fingerprint differs for {top}/{rel}")
    trials = input_index(entries)
    if not trials:
        raise ValueError("No completed or attempted model trials found")
    return {"schema": 1, "historical_evidence_archive": PRIOR, "recorded_trials": trials,
            "files": {k: digest(v) for k, v in sorted(entries.items())}}


def build(path, root=ROOT):
    entries = source_files(root)
    entries[MANIFEST] = canonical(checked_manifest(entries))
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        staged = Path(temp) / path.name
        with zipfile.ZipFile(staged, "w") as z:
            for name, data in sorted(entries.items()):
                item = zipfile.ZipInfo(name, date_time=(2025, 1, 1, 0, 0, 0))
                executable = name.endswith(".sh") or PurePosixPath(name).name == "proc"
                item.create_system = 3
                item.external_attr = (0o100755 if executable else 0o100644) << 16
                z.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=3)
        side = staged.with_suffix(".zip.sha256")
        side.write_text(f"{digest(staged.read_bytes())}  {path.name}\n", encoding="ascii")
        verify(staged, root)
        staged.replace(path)
        side.replace(path.with_suffix(".zip.sha256"))


def verify(path, root=ROOT):
    first = path.with_suffix(".zip.sha256").read_text().strip().split(maxsplit=1)
    if first != [digest(path.read_bytes()), path.name]:
        raise ValueError("Archive SHA-256 mismatch")
    with zipfile.ZipFile(path) as z:
        if len(z.namelist()) != len(set(z.namelist())) or any(not permitted(p) for p in z.namelist()):
            raise ValueError("Duplicate or unexpected member name")
        entries = {p: z.read(p) for p in z.namelist() if p != MANIFEST}
        expected = json.loads(z.read(MANIFEST))
    if expected != checked_manifest(entries):
        raise ValueError("Per-file manifest, trial inputs or baseline qualification differ")
    # Compare every archived trial and its staged model inputs to local files when requested.
    # This is a byte comparison with the original archive or unpacked workspace, not a model call.
    checked = 0
    if root is not None:
        for rec in expected["recorded_trials"]:
            local = {f"{rec['trial']}/{k}": v for k,v in rec["raw_files"].items()}
            local.update({f"{rec['task_directory']}/{k}": v for k,v in rec["staged_inputs"].items()})
            for name, sha in local.items():
                if digest((root/name).read_bytes()) != sha:
                    raise ValueError(f"Archived/current input or raw result differs at {name}")
            checked += 1
    return {"members": len(entries)+1, "actual_trials_in_archive": len(expected["recorded_trials"]),
            "trials_byte_compared_to_workspace": checked, "sha256": first[0]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("inventory", "build", "verify"))
    parser.add_argument("--archive", type=Path, default=DEFAULT)
    parser.add_argument("--archive-only", action="store_true", help="Verify without a matching source workspace.")
    args = parser.parse_args()
    if args.action == "inventory":
        manifest = checked_manifest(source_files(ROOT))
        print(json.dumps({"files": len(manifest["files"]), "recorded_trials": len(manifest["recorded_trials"])}))
    elif args.action == "build":
        build(args.archive)
        print(args.archive.name)
    else:
        print(json.dumps(verify(args.archive, None if args.archive_only else ROOT), indent=2))


if __name__ == "__main__":
    main()
