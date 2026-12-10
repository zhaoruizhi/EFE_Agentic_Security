#!/usr/bin/env python3
"""Prepare, verify or clean the stage-local copies listed in stages/.gitignore."""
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
    key: str
    benchmark: bool


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def default_stages():
    return Path(__file__).resolve().parents[1] / "stages"


def relative_name(name):
    if not isinstance(name, str):
        raise ValueError(f"Expected a relative path: {name!r}")
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or ".." in path.parts or ".git" in path.parts
            or path.as_posix() != name or name == "."):
        raise ValueError(f"Invalid relative path in manifest: {name!r}")
    return path


def safe_path(root, name):
    result = root / relative_name(name)
    if result.resolve() != result:
        raise ValueError(f"Unexpected symbolic link: {result}")
    return result


def prefix_match(path, mapping):
    for part in (path, *path.parents):
        if part in mapping:
            return part
    return None


class Layout:
    def __init__(self, stages):
        self.root = stages.parent
        self.stages = stages
        self.manifest = stages / ".gitignore"
        config = self.root / "tools/layout.json"
        self.legacy = not config.exists()
        self.paths = {}
        self.links = {}
        self.inputs = set()
        self.lazy_links = False
        self.navigation = set()
        self.namespaces = set()
        if self.legacy:
            return
        with config.open(encoding="utf-8") as stream:
            data = json.load(stream)
        for name, mapping in (("paths", self.paths), ("aliases", self.links)):
            for old, new in data[name].items():
                mapping[relative_name(old)] = relative_name(new)
        self.inputs = {relative_name(p) for p in data["benchmark_inputs"]}
        self.lazy_links = "navigation" in data and "benchmark_namespaces" in data
        if self.lazy_links:
            self.navigation = {relative_name(p) for p in data["navigation"]}
            self.namespaces = {relative_name(p) for p in data["benchmark_namespaces"]}
            if self.navigation - self.links.keys():
                raise ValueError("A navigation path is missing from layout.aliases")

    def declared(self, name):
        logical = relative_name(name)
        if self.legacy:
            path = self.stages / logical
            return path, path
        prefix = prefix_match(logical, self.paths)
        if prefix is None:
            return None
        relative = self.paths[prefix] / logical.relative_to(prefix)
        return self.root / relative, self.root / self.final_target(relative)

    def final_target(self, relative):
        # Only declared directory links may intervene between a key and its file.
        seen = set()
        while (link := prefix_match(relative, self.links)) is not None:
            if link in seen:
                raise ValueError(f"Directory alias cycle at {link}")
            seen.add(link)
            relative = self.links[link] / relative.relative_to(link)
        return relative

    def link(self, key):
        path = self.root / key
        target = self.root / self.final_target(self.links[key])
        if path.parent.resolve() != path.parent or not path.parent.is_dir():
            raise ValueError(f"Expected a real directory for the link namespace: {path.parent}")
        if target.resolve() != target or not target.is_dir():
            raise ValueError(f"Expected a real directory target for {path}: {target}")
        return path, os.path.relpath(target, path.parent)

    def link_plan(self, command, benchmark):
        changes = []
        if not self.lazy_links:
            return changes
        for key in self.links:
            if benchmark and key.parent not in self.namespaces:
                continue
            navigation = key in self.navigation
            if navigation and command != "verify":
                continue
            path, target = self.link(key)
            info = link_info(path, target)
            if info is None:
                if command == "verify":
                    raise ValueError(f"Missing directory link: {path}")
                if command == "prepare":
                    changes.append((path, target))
            elif command == "clean":
                changes.append((path, file_signature(info)))
        return changes

    def physical(self, name):
        declared = self.declared(name)
        if declared is None:
            raise ValueError(f"No layout mapping for {name}")
        candidate, real = declared
        if real.resolve() != real:
            raise ValueError(f"Unexpected symbolic link in mapped source: {real}")
        if self.lazy_links and candidate != real:
            key = prefix_match(candidate.relative_to(self.root), self.links)
            path, target = self.link(key)
            info = link_info(path, target)
            # Clean worktrees omit runtime directory aliases. All source operations
            # use the resolved real path, including when the runtime link is absent.
            if info is None and key not in self.navigation:
                return real
        if candidate.is_symlink() or candidate.resolve() != real:
            raise ValueError(f"Unexpected symbolic link in mapping for {name}: {candidate}")
        return real


def link_info(path, target):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISLNK(info.st_mode) or os.readlink(path) != target:
        raise ValueError(f"Expected a relative directory link to {target}; left untouched: {path}")
    return info


def create_links(changes):
    for path, target in changes:
        try:
            path.symlink_to(target, target_is_directory=True)
        except FileExistsError:
            # Another prepare can win the atomic creation race.
            if link_info(path, target) is None:
                raise


def git_literal(name):
    return "".join("\\" + c if c in SPECIAL else c for c in name)


def parse(stages, layout=None, benchmark=False):
    layout = layout or Layout(stages)
    lines = layout.manifest.read_text(encoding="utf-8").splitlines()
    if lines.count(BEGIN) != 1 or lines.count(END) != 1:
        raise ValueError("Expected one shared stage code section in the manifest")
    start, end = lines.index(BEGIN), lines.index(END)
    if start >= end:
        raise ValueError("Invalid shared stage code section")
    aliases, sources, seen = [], set(), set()
    declared_sources = set()
    key, source, mode = None, None, None
    for line in lines[start + 1:end]:
        if line.startswith("# source "):
            key = line[len("# source "):]
            declared = layout.declared(key)
            if declared is not None:
                # Protect tracked sources even if their own aliases are out of scope.
                declared_sources.add(declared[1])
            source, mode = None, None
        elif line.startswith("# mode "):
            value = line[len("# mode "):]
            if not re.fullmatch(r"0[0-7]{3}", value):
                raise ValueError(f"Invalid file mode: {value}")
            mode = int(value, 8)
        elif line.startswith("/") and key is not None:
            name = re.sub(r"\\(.)", r"\1", line[1:])
            if git_literal(name) != line[1:]:
                raise ValueError(f"Expected exact, escaped gitignore path: {line}")
            in_benchmark = prefix_match(relative_name(name), layout.inputs) is not None
            if benchmark and not in_benchmark:
                continue
            if source is None:
                source = layout.physical(key)
                if source in sources:
                    raise ValueError(f"Repeated source: {source}")
                sources.add(source)
            path = layout.physical(name)
            if path in seen:
                raise ValueError(f"Repeated destination: {path}")
            aliases.append(Alias(source, path, mode, key, in_benchmark))
            seen.add(path)
        elif line:
            raise ValueError(f"Unexpected shared stage code rule: {line}")
    if declared_sources & seen:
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


def run(stages, command, benchmark=False):
    stages = stages.resolve()
    layout = Layout(stages)
    if benchmark and not layout.inputs:
        raise ValueError("No benchmark_inputs in tools/layout.json")
    links = layout.link_plan(command, benchmark)
    aliases = parse(stages, layout, benchmark)
    state_path = safe_path(stages, STATE)
    previous = snapshot(state_path) if command in ("prepare", "clean") else {}
    records, problems, pending, removals = {}, [], [], []
    for item in aliases:
        source, dest = item.source, item.path
        key = item.key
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
        prior_record = previous.get(key)
        if item.benchmark:
            prior_record = previous.get("@benchmark/" + key, prior_record)
        prior = desired_version(prior_record, item.mode)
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
        clean_files(layout.root, removals)
        clean_files(layout.root, links)
        print(f"clean: removed {len(removals)} stage copies, retained {len(records)} shared sources")
        return
    if command == "prepare":
        create_links(links)
        for item, mode, checksum, before in pending:
            install(item, mode, checksum, before)
        if benchmark:
            # A group can have both selected and historical destinations. Keep the
            # global baseline until a full prepare refreshes every destination.
            updates = dict(previous)
            for key, version in records.items():
                if version == previous.get(key):
                    updates.pop("@benchmark/" + key, None)
                else:
                    updates["@benchmark/" + key] = version
        else:
            updates = records
        if previous != updates or not state_path.is_file():
            save_snapshot(state_path, updates)
    print(f"{command}: {len(records)} shared sources, {len(aliases)} independent stage files"
          + (f", {len(pending)} refreshed" if command == "prepare" else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=("prepare", "verify", "clean", "validate-harbor", "verify-oracle", "verify-negative", "calibrate-report"),
    )
    parser.add_argument("--stages", type=Path, help="stage tree (default: repository stages/)")
    parser.add_argument("--benchmark", action="store_true", help="operate only on the active benchmark inputs")
    parser.add_argument("--task", type=Path, help="target Harbor task directory for CI commands")
    parser.add_argument("--runs", type=int, default=5, help="number of oracle stability runs")
    parser.add_argument("--suite", default="d05", help="suite identifier for calibrate-report")
    parser.add_argument("--model", default="neon-high", help="model tag for calibrate-report")
    args = parser.parse_args()
    try:
        if args.command in ("prepare", "verify", "clean"):
            run(args.stages or default_stages(), args.command, args.benchmark)
            return
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import harbor_ci
        if args.command == "validate-harbor":
            if not args.task:
                raise ValueError("--task is required for validate-harbor")
            res = harbor_ci.validate_harbor(args.task)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            if not res["valid"]:
                sys.exit(1)
        elif args.command == "verify-oracle":
            if not args.task:
                raise ValueError("--task is required for verify-oracle")
            res = harbor_ci.verify_oracle(args.task, runs=args.runs)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            if not res["all_passed"]:
                sys.exit(1)
        elif args.command == "verify-negative":
            if not args.task:
                raise ValueError("--task is required for verify-negative")
            res = harbor_ci.verify_negative(args.task)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            if not res["all_intercepted"]:
                sys.exit(1)
        elif args.command == "calibrate-report":
            res = harbor_ci.calibrate_report(suite=args.suite, model_tag=args.model)
            print(json.dumps(res, ensure_ascii=False, indent=2))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
