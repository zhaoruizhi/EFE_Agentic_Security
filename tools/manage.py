#!/usr/bin/env python3
"""Prepare, verify or clean stage-local source files listed in stages/.gitignore."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tempfile


BEGIN = "# BEGIN shared stage code"
END = "# END shared stage code"
STATE = ".shared-code-state.json"
SPECIAL = "\\*?[] "


@dataclass(frozen=True)
class Alias:
    source: Path
    path: Path
    mode: int | None


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def default_stages():
    for parent in Path(__file__).resolve().parents:
        if (parent / "stages" / ".gitignore").is_file():
            return parent / "stages"
    return Path.cwd() / "stages"


def safe_path(stages, name):
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or ".." in path.parts or ".git" in path.parts
            or path.as_posix() != name or name == "."):
        raise ValueError(f"Invalid relative path in manifest: {name!r}")
    result = stages.joinpath(*path.parts)
    if result.resolve() != result:
        raise ValueError(f"Symbolic link in source mapping: {result}")
    return result


def git_literal(name):
    return "".join("\\" + c if c in SPECIAL else c for c in name)


def parse(stages):
    lines = (stages / ".gitignore").read_text(encoding="utf-8").splitlines()
    if lines.count(BEGIN) != 1 or lines.count(END) != 1:
        raise ValueError("Expected one shared stage code section in stages/.gitignore")
    start, end = lines.index(BEGIN), lines.index(END)
    if start >= end:
        raise ValueError("Invalid shared stage code section")
    aliases, sources, seen = [], set(), set()
    source, mode = None, None
    for line in lines[start + 1:end]:
        if line.startswith("# source "):
            source = safe_path(stages, line[len("# source "):])
            if source in sources:
                raise ValueError(f"Repeated source: {source}")
            sources.add(source)
            mode = None
        elif line.startswith("# mode "):
            value = line[len("# mode "):]
            if not re.fullmatch(r"0[0-7]{3}", value):
                raise ValueError(f"Invalid file mode: {value}")
            mode = int(value, 8)
        elif line.startswith("/") and source is not None:
            name = re.sub(r"\\(.)", r"\1", line[1:])
            if git_literal(name) != line[1:]:
                raise ValueError(f"Expected exact, escaped gitignore path: {line}")
            path = safe_path(stages, name)
            if path in seen:
                raise ValueError(f"Repeated destination: {path}")
            aliases.append(Alias(source, path, mode))
            seen.add(path)
        elif line:
            raise ValueError(f"Unexpected shared stage code rule: {line}")
    if sources & seen:
        raise ValueError("A source path cannot also be a destination")
    return aliases


def snapshot(path):
    if not path.is_file():
        return {}
    record = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(record, dict) or any(
        not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}:[0-7]{4}", value)
        for value in record.values()
    ):
        raise ValueError(f"Invalid local source state in {path}")
    return record


def save_snapshot(path, hashes):
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".shared-code-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(hashes, stream, sort_keys=True, indent=2)
            stream.write("\n")
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def file_signature(info):
    """Detect a concurrent edit without depending on other names for this inode."""
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_mode


def signature_at(path):
    try:
        return file_signature(path.lstat())
    except FileNotFoundError:
        return None


def install(item, mode, expected_hash, before):
    """Give each stage its own writable file and swap it into place atomically."""
    dest = item.path
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".shared-code-") as temp:
        pending = Path(temp) / "source"
        shutil.copyfile(item.source, pending)
        if digest(pending) != expected_hash:
            raise ValueError(f"Source changed during prepare: {item.source}. Run prepare again.")
        pending.chmod(mode)
        if signature_at(dest) != before:
            raise ValueError(f"Stage file changed during prepare; left untouched: {dest}")
        os.replace(pending, dest)


def desired_version(record, forced_mode):
    if not record:
        return None
    checksum, mode = record.split(":")
    return checksum, forced_mode if forced_mode is not None else int(mode, 8)


def clean_files(stages, removals):
    """Park verified paths until every removal succeeds, then discard the copies."""
    if not removals:
        return
    folder = Path(tempfile.mkdtemp(dir=stages, prefix=".shared-code-clean-"))
    parked = []
    try:
        for path, before in removals:
            if signature_at(path) != before:
                raise ValueError(f"File changed during clean: {path}")
            backup = folder / path.relative_to(stages)
            backup.parent.mkdir(parents=True, exist_ok=True)
            path.rename(backup)
            parked.append((path, backup, before))
        for path, backup, before in parked:
            if (signature_at(backup) != before or backup.lstat().st_nlink != 1
                    or signature_at(path) is not None):
                raise ValueError(f"File changed during clean: {path}")
    except BaseException:
        for path, backup, _ in reversed(parked):
            # Preserve both versions if a writer recreated a parked path.
            if signature_at(path) is None:
                backup.rename(path)
        if any(backup.exists() or backup.is_symlink() for _, backup, _ in parked):
            raise ValueError(f"Some paths changed concurrently. Recovery copies retained in {folder}")
        shutil.rmtree(folder)
        raise
    shutil.rmtree(folder)


def run(stages, command):
    stages = stages.resolve()
    aliases = parse(stages)
    state_path = safe_path(stages, STATE)
    previous = snapshot(state_path) if command in ("prepare", "clean") else {}
    records, problems, pending, removals = {}, [], [], []
    for item in aliases:
        source, dest = item.source, item.path
        key = source.relative_to(stages).as_posix()
        if key not in records:
            if not source.is_file():
                raise ValueError(f"Missing canonical source: {key}")
            source_mode = stat.S_IMODE(source.stat().st_mode)
            records[key] = f"{digest(source)}:{source_mode:04o}"
        wanted = desired_version(records[key], item.mode)
        try:
            info = dest.lstat()
        except FileNotFoundError:
            info = None
        if info is not None and not stat.S_ISREG(info.st_mode):
            problems.append(f"Expected regular file: {dest}")
            continue
        actual = None if info is None else (digest(dest), stat.S_IMODE(info.st_mode))
        shared_inode = info is not None and info.st_nlink > 1
        if command == "clean" and info is None:
            continue
        if command == "clean" and shared_inode:
            problems.append(f"Refusing to remove a file sharing an inode: {dest}")
            continue
        if command != "clean" and actual == wanted and not shared_inode:
            continue
        if command == "verify":
            reason = "Shares an inode" if shared_inode else "Missing, stale or wrong mode"
            problems.append(f"{reason}: {dest}")
            continue
        prior = desired_version(previous.get(key), item.mode)
        if actual is not None and actual not in (wanted, prior):
            problems.append(f"Locally edited alias (saved untouched): {dest} (source {key})")
            continue
        before = file_signature(info) if info is not None else None
        if command == "clean":
            removals.append((dest, before))
        else:
            pending.append((item, wanted[1], wanted[0], before))
    if problems:
        raise ValueError("\n".join(problems))
    if command == "clean":
        clean_files(stages, removals)
        print(f"clean: removed {len(removals)} stage copies, retained {len(records)} shared sources")
        return
    if command == "prepare":
        for item, mode, checksum, before in pending:
            install(item, mode, checksum, before)
        if previous != records or not state_path.is_file():
            save_snapshot(state_path, records)
    print(f"{command}: {len(records)} shared sources, {len(aliases)} independent stage files"
          + (f", {len(pending)} refreshed" if command == "prepare" else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "verify", "clean"))
    parser.add_argument("--stages", type=Path, help="stage tree (default: repository stages/)")
    args = parser.parse_args()
    try:
        run(args.stages or default_stages(), args.command)
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
