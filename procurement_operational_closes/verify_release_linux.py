"""Replay an operational procurement ZIP in the task-owned Lima guest and bind the result to its SHA-256."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
from statistics import mean
import subprocess
import sys
import tempfile
from time import monotonic
from zipfile import ZipFile


PANEL = "procurement_operational_closes"
LOCK_SHA = "70cfda618b3af6b8facfbdf53fcd4f01a0e79e7a6d689a86fd531cc57ec9ca20"
FAMILIES = ("AS-001", "AS-002", "AS-003")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as stream:
        hasher = sha256()
        for block in iter(lambda: stream.read(2 ** 20), b""):
            hasher.update(block)
    return hasher.hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def grade_files(root):
    dependencies = root / "procurement_decision_pairs"
    lock = dependencies / "BASELINE_LOCK.json"
    check(digest(lock) == LOCK_SHA, "Baseline lock differs from the original locked release.")
    members = read(lock)["members"]
    for name, signature in members.items():
        check(digest(dependencies / "base" / name) == signature, name)
    for name in members:
        if name.startswith("shared/"):
            check(digest(root / name) == members[name], name)
    count = 0
    for family in FAMILIES:
        projects = [root / PANEL, *sorted(root.glob("procurement_operational_calibration_v[0-9]*"))]
        tasks = [root / "task" / family]
        for project in projects:
            tasks.extend(sorted((project / "fixtures" / family).glob("*/" + family)))
        for task in tasks:
            for name in ["checks.py", "rubric.json", "grade.py", "test.sh"]:
                check(digest(task / "tests" / name) == members[f"task/{family}/tests/{name}"], str(task / name))
                count += 1
    return {"baseline_lock_sha256": LOCK_SHA, "locked_dependency_files": len(members),
            "canonical_and_packet_grader_files": count,
            "shared_grader_sha256": members["shared/grading.py"],
            "container_grader_sha256": members["shared/container_grade.py"]}


def raw_scores(project):
    cells = defaultdict(dict)
    for path in sorted((project / "trials").glob("*/AS-*/*/trial-*/metrics.json")):
        model, family, packet, _ = path.parent.relative_to(project / "trials").parts
        metadata = read(path)
        check(metadata["configuration"] == model and metadata["packet"] == packet, str(path))
        if metadata["outcome"] == "infrastructure_error":
            continue
        grade = read(path.parent / "verifier/reward.json")
        key = family + "/" + packet
        check(key not in cells[model], "Multiple scored attempts for " + key)
        cells[model][key] = {"score": grade["score"], "pass": grade["pass"], "critical": grade["critical_violations"],
                             "instance": metadata["instance"], "trace_sha256": digest(path.parent / "agent/trajectory.json")}
    return cells


def aggregates(root):
    project = root / PANEL
    summary = read(project / "quality/summary.json")
    current = raw_scores(project)
    output = {}
    for model in summary["cohort"]:
        output[model] = {}
        for split, prefix in (("primary", "blind-"), ("development", "dev-")):
            matches = {k: r for k, r in current[model].items() if k.split("/")[1].startswith(prefix)}
            values = [v["score"] for v in matches.values()]
            results = {"assessable": len(values), "mean": mean(values) if values else None,
                       "passed": sum(r["pass"] for r in matches.values()),
                       "critical_sessions": sum(bool(r["critical"]) for r in matches.values())}
            claims = summary[split][model]
            check(results["mean"] == claims["score"]["mean"] and all(
                results[k] == claims[k] for k in ["assessable", "passed", "critical_sessions"]),
                f"Independent {model} {split} aggregate differs from reported value.")
            output[model][split] = results
    historical = {}
    for record in summary["historical_development"]:
        archive = root / record["version"]
        check(archive.parent == root and re.fullmatch("procurement_operational_calibration_v[0-9]+", archive.name),
              "Invalid historical calibration path")
        cells = raw_scores(archive)
        retained = read(archive / "quality/retained.json")
        for row in retained["results"]:
            captured = cells[row["model"]][row["family"] + "/" + row["packet"]]
            check(all(captured[k] == row[k] for k in ["score", "critical", "instance", "trace_sha256"]),
                  "Calibration record disagrees with replay on the source trial.")
        scores = {k: v["score"] for k, v in cells["gpt-6.2-sol"].items()}
        check(scores == record["sol_scores"] and mean(scores.values()) == record["mean"] == retained["mean_score"],
              "Historical development scores or mean differ.")
        historical[archive.name] = {"model": "gpt-6.2-sol", "n": len(scores), "mean": mean(scores.values())}
    archives = {p.name for p in root.glob("procurement_operational_calibration_v[0-9]*") if p.is_dir()}
    check(set(historical) == archives, "Historical calibration inventory is incomplete.")
    return {"models": output, "historical_development": historical}


def guest(args):
    check(platform.system() == "Linux" and os.geteuid() != 0, "Use an unprivileged Linux account.")
    interfaces = sorted(name for _, name in socket.if_nameindex())
    check(interfaces == ["lo"], "Verification needs its own offline network namespace.")
    report = {"system": platform.system(), "machine": platform.machine(), "python": platform.python_version(),
              "guest_distribution": platform.freedesktop_os_release().get("PRETTY_NAME"),
              "network_namespace_interfaces": interfaces, "new_model_calls": 0}
    if args.probe:
        print(json.dumps(report))
        return
    start = monotonic()
    archive = args.archive.resolve()
    archive_hash = digest(archive)
    check(archive_hash == args.expected_sha, "Guest ZIP SHA-256 does not match host.")
    with tempfile.TemporaryDirectory(prefix="procurement-release-") as tmp:
        workspace = Path(tmp)
        bootstrap = workspace / "bootstrap" / PANEL / "package.py"
        bootstrap.parent.mkdir(parents=True)
        with ZipFile(archive) as z:
            bootstrap.write_bytes(z.read(PANEL + "/package.py"))
        spec = importlib.util.spec_from_file_location("release_verifier", bootstrap)
        package = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(package)
        extraction = workspace / "extracted"
        verification = package.verify_zip(archive, extraction)
        check(verification["verified_archive_sha256"] == archive_hash, "Replayed ZIP digest differs.")
        report.update(archive_sha256=archive_hash, archive_bytes=archive.stat().st_size,
                      manifest_sha256=digest(extraction / "MANIFEST.sha256"), replay=verification,
                      base_grading=grade_files(extraction), aggregates=aggregates(extraction))
    report["verified_utc"] = datetime.now(timezone.utc).isoformat()
    report["elapsed_seconds"] = round(monotonic() - start, 2)
    print(json.dumps(report))


def host(args):
    lima = args.limactl or shutil.which("limactl") or "/tmp/efe-lima-bin-20261120/bin/limactl"
    env = dict(os.environ)
    env.setdefault("LIMA_HOME", "/tmp/efe-containers-20261120")
    def run(*cmd):
        return subprocess.check_output([lima, *map(str, cmd)], env=env, text=True)
    def shell(*cmd):
        return run("shell", "--workdir", "/tmp", "efe", "--", *cmd)
    folder = shell("mktemp", "-d", "/tmp/efe-procurement-release.XXXXXXXX").strip()
    check(re.fullmatch(r"/tmp/efe-procurement-release\.[A-Za-z0-9]{8}", folder), "Unexpected guest scratch path.")
    try:
        run("copy", Path(__file__).resolve(), "efe:" + folder + "/verify.py")
        cmd = ["python3", "-I", "-B", folder + "/verify.py", "--guest"]
        if args.probe:
            cmd.append("--probe")
        else:
            archive = args.archive.resolve()
            archive_hash = digest(archive)
            sidecar = archive.with_suffix(archive.suffix + ".sha256")
            check(sidecar.read_text().strip().split("  ") == [archive_hash, archive.name],
                  "ZIP bytes disagree with published SHA-256 sidecar.")
            run("copy", archive, "efe:" + folder + "/release.zip")
            cmd.extend([folder + "/release.zip", "--expected-sha", archive_hash])
        uid, gid = shell("id", "-u").strip(), shell("id", "-g").strip()
        # The elevation creates a temporary network namespace. The Python process runs at the user's uid/gid.
        output = shell("sudo", "-n", "unshare", "--net", "--setgid=" + gid, "--setuid=" + uid, "--", *cmd)
        evidence = json.loads(output.splitlines()[-1])
        if args.probe:
            print(json.dumps(evidence, indent=2))
            return
        check(evidence["archive_sha256"] == archive_hash, "Verification returned an unexpected archive SHA-256.")
        evidence.update(archive=archive.name, host_relation="Ubuntu Lima guest on the same physical host")
        dest = args.output or archive.with_suffix(".linux-verification.json")
        with tempfile.NamedTemporaryFile("w", dir=dest.parent, delete=False, encoding="utf-8") as f:
            json.dump(evidence, f, indent=2)
            f.write("\n")
        Path(f.name).replace(dest)
        print(dest.resolve())
    finally:
        shell("rm", "-r", "--", folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?")
    parser.add_argument("--probe", action="store_true", help="Verify guest transfer and offline runtime only.")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--limactl")
    parser.add_argument("--guest", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--expected-sha", help=argparse.SUPPRESS)
    options = parser.parse_args()
    if not options.probe and not options.archive:
        parser.error("an archive is required for release verification")
    (guest if options.guest else host)(options)
