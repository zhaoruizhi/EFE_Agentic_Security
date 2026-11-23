"""Build and validate a portable, English evaluator distribution, including recorded model work."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


PANEL = Path(__file__).resolve().parent
WORKSPACE = PANEL.parent
BASE = WORKSPACE / "procurement_decision_pairs"
FAMILIES = {"AS-001", "AS-002", "AS-003"}
PACKETS = {"dev", "blind-1", "blind-2"}
ARCHIVE_NAME = "Procurement_Control_Intersections.zip"
CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
SCRIPT_MODE = stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def visible_files(directory):
    for path in directory.rglob("*"):
        parts = path.relative_to(directory).parts
        if any(p.startswith(".") or p == "__pycache__" for p in parts) or path.suffix == ".pyc":
            continue
        if path.is_symlink():
            raise ValueError(f"Symbolic link outside the release format: {path}")
        if path.is_file():
            yield path


def members():
    files = set(visible_files(PANEL))
    lock = read_json(BASE / "BASELINE_LOCK.json")["members"]
    files.update(BASE / "base" / name for name in lock)
    files.update(visible_files(BASE / "families"))
    files.update(BASE / name for name in ("tools/effects.py", "run.py", "BASELINE_LOCK.json"))
    return sorted(files)


def write_archive(output, sources):
    with ZipFile(output, "w", allowZip64=True) as archive:
        for path in sources:
            name = path.relative_to(WORKSPACE).as_posix()
            data = path.read_bytes()
            if CJK.search(name) or CJK.search(data.decode("utf-8")):
                raise ValueError(f"Unexpected non-English CJK content in {name}")
            entry = ZipInfo(name, date_time=(1980,1,1,0,0,0))
            entry.create_system = 3
            mode = SCRIPT_MODE | (path.stat().st_mode & 0o111)
            entry.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=6)


def check_records(root):
    records = read_json(root / "quality/results.json")
    if not records:
        raise ValueError("A release requires replayed observations")
    models = list(dict.fromkeys(r["model"] for r in records))
    expected = {(model, family, packet) for model in models for family in FAMILIES for packet in PACKETS}
    actual = {(r["model"],r["family"],r["packet"]) for r in records}
    if expected != actual or len(records) != len(expected):
        raise ValueError("Incomplete or duplicate episode inventory")
    locations = set()
    for r in records:
        trial = Path("trials",r["model"],r["family"],r["packet"],"trial-1")
        folder = root / trial
        if r["trial"] != trial.as_posix() or not r["replay_verified"]:
            raise ValueError(f"Unverified episode in {trial}")
        locations.add(folder / "metrics.json")
        metrics = read_json(folder / "metrics.json")
        if metrics["outcome"] != r["outcome"]:
            raise ValueError(f"Episode status differs in {trial}")
        for name in ("agent/trajectory.json","verifier/initial.json","verifier/state.json","verifier/reward.json"):
            if not (folder / name).is_file():
                raise FileNotFoundError(folder / name)
        if metrics["outcome"] == "completed":
            meta = read_json(folder / "agent/model.json")
            if meta["model"] != r["model"] or meta["effort"] != "medium" or not meta["thread_completed"]:
                raise ValueError(f"Model identity differs in {trial}")
    if locations != set((root / "trials").rglob("metrics.json")):
        raise ValueError("Results omit archived model work")
    return models


def verify_archive(archive_path, sources, temp):
    root = temp / PANEL.name
    with ZipFile(archive_path) as archive:
        expected_names = [p.relative_to(WORKSPACE).as_posix() for p in sources]
        if archive.namelist() != expected_names or archive.testzip() is not None:
            raise ValueError("Archive inventory or CRC check failed")
        for source, name in zip(sources,expected_names):
            if archive.read(name) != source.read_bytes():
                raise ValueError(f"Archived bytes differ for {name}")
            target = Path(archive.extract(name,temp))
            target.chmod(archive.getinfo(name).external_attr >> 16 & 0o777)
    models = check_records(root)
    original = (root / "quality/results.json").read_bytes()
    environment = dict(os.environ)
    environment.pop("PYTHONPATH", None)
    cmd = [sys.executable,"-B",str(root / "panel.py")]
    subprocess.run(cmd + ["verify"], cwd=temp, env=environment, check=True)
    subprocess.run(cmd + ["replay","--models",*models], cwd=temp, env=environment, check=True)
    if (root / "quality/results.json").read_bytes() != original:
        raise ValueError("Clean replay changed the archived episode observations")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=WORKSPACE / "deliverables" / ARCHIVE_NAME)
    args = parser.parse_args()
    output = args.output.expanduser().resolve()
    if output.suffix != ".zip" or output.is_relative_to(PANEL) or output.is_relative_to(BASE):
        parser.error("Write a .zip outside both source trees")
    check_records(PANEL)
    if not (PANEL / "README.md").is_file():
        raise FileNotFoundError("The release README is missing")
    sources = members()
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="control-intersections-",dir=output.parent) as tmp:
        tmp = Path(tmp)
        candidate = tmp / ARCHIVE_NAME
        write_archive(candidate, sources)
        verify_archive(candidate, sources, tmp / "clean")
        checksum = hashlib.sha256(candidate.read_bytes()).hexdigest()
        candidate.replace(output)
        print(f"{len(sources)} files validated; SHA-256 {checksum}")
        print(output)


if __name__ == "__main__":
    main()
