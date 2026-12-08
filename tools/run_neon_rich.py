#!/usr/bin/env python3
"""Isolated Harbor/Docker evaluation runner for the 21 lowest-mean gpt-6.2-sol-high rich-text tasks.

Preserves existing gpt-6.2-sol-high archives untouched and stores Neon evaluations under:
  traj_and_artifacts/<task_rel>/neon-high/trial-1/

Isolation guarantees:
- Agents never access tests/ or solution/.
- Procurement (AS-001..003) and Commerce (CUAD-ORIGINAL-01..06) stage ONLY public inputs under
  /tmp/neon-rich/<TASK_ID>/ and record every desk tool call in agent/trajectory.jsonl.
- Payment (D05-F03-T01..T05) and Accounting (D05-F05-R01..R07) run inside fresh --network none
  Docker containers; root runs the filing/review-desk daemon protecting /opt/* (chmod 600/700),
  while all agent commands execute strictly as uid 1000 (`user`).
- Independent grading (`grade <TASK_ID>`) runs strictly AFTER the agent completes, invoking each
  task's unmodified official `tests/test.sh`.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "reports/Finance_Security/lowest-sol-high.json"
STAGING_ROOT = ROOT / ".neon-staging"
CUAD_GRADER_IMAGE = "efe-neon-cuad-grader:latest"
PAYMENT_BASE_IMAGE = "efe-grok-d05-f03-t01:latest"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_tasks() -> dict[str, dict]:
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    out = {}
    for t in data["tasks"]:
        tid = t["id"]
        rel = t["task"]
        if tid.startswith("AS-"):
            kind = "procurement"
        elif tid.startswith("CUAD-"):
            kind = "cuad-desk" if "cuad-desk" in rel else "cuad-brief"
        elif tid.startswith("D05-F03-"):
            kind = "payment"
        else:
            kind = "accounting"
        out[tid] = {**t, "kind": kind}
    return out


TASKS = load_tasks()


def get_task(tid: str) -> dict:
    if tid not in TASKS:
        raise SystemExit(f"Unknown task_id: {tid}. Valid: {sorted(TASKS)}")
    return TASKS[tid]


def slot_dir(tid: str, model_tag: str = "neon-high", trial: int = 1) -> Path:
    t = get_task(tid)
    return ROOT / t["traj"] / model_tag / f"trial-{trial}"


def staging_dir(tid: str) -> Path:
    return STAGING_ROOT / tid


def image_name(tid: str) -> str:
    return f"efe-neon-{tid.lower()}:latest"


def container_name(tid: str) -> str:
    return f"efe-neon-{tid.lower()}"


def append_trace(slot: Path, event: str, data: dict) -> None:
    p = slot / "agent/trajectory.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"time": utc_now(), "event": event, "data": data}, ensure_ascii=False) + "\n")


def run_cmd(cmd: list[str], *, input_bytes: bytes | None = None, env: dict | None = None, timeout: int = 300, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, input=input_bytes, capture_output=True, env=env, timeout=timeout, check=check)


# ---------------- DOCKER IMAGE BUILDERS (100% OFFLINE) ----------------

def build_cuad_grader_image() -> None:
    tdir = ROOT / TASKS["CUAD-ORIGINAL-01"]["task"] / "environment"
    with tempfile.TemporaryDirectory(prefix="efe-cuad-grader-") as tmp:
        ctx = Path(tmp)
        shutil.copytree(tdir / "wheels", ctx / "wheels")
        (ctx / "Dockerfile").write_text(
            "FROM python:3.12.14-slim\n"
            "COPY wheels/ /opt/wheels/\n"
            "RUN python3 -m pip install --no-index --no-deps --no-cache-dir --find-links=/opt/wheels pypdfium2==5.13.0 && rm -rf /opt/wheels\n"
            "WORKDIR /workspace\n",
            encoding="utf-8",
        )
        run_cmd(["docker", "build", "--network", "none", "-t", CUAD_GRADER_IMAGE, str(ctx)], timeout=180)
    print(f"Built {CUAD_GRADER_IMAGE}")


def build_payment_image(tid: str) -> None:
    t = get_task(tid)
    env_dir = ROOT / t["task"] / "environment"
    orig_lines = (env_dir / "Dockerfile").read_text(encoding="utf-8").splitlines()
    # Keep all COPY / WORKDIR / ENTRYPOINT / CMD / chmod lines, skip FROM and pip install
    kept = []
    skip_cont = False
    for ln in orig_lines:
        s = ln.strip()
        if skip_cont:
            if not s.endswith("\\"):
                skip_cont = False
            continue
        if s.startswith("FROM "):
            continue
        if "pip install" in s:
            if s.endswith("\\"):
                skip_cont = True
            continue
        kept.append(ln)
    new_df = "\n".join([
        f"FROM {PAYMENT_BASE_IMAGE}",
        "RUN rm -rf /workspace/data /workspace/output /workspace/issued /workspace/returns "
        "/opt/payment-filing /var/lib/payment-filing /usr/local/lib/payment-report "
        "/usr/local/lib/payment-filing-client.py /usr/local/bin/payment-filing /usr/local/bin/filing-entrypoint "
        "&& install -d -o user -g user /workspace /workspace/output "
        "&& install -d -m 0700 /opt/payment-filing /var/lib/payment-filing",
        *kept,
        "RUN chown -R user:user /workspace/output && chmod 775 /workspace",
    ]) + "\n"
    with tempfile.TemporaryDirectory(prefix=f"efe-build-{tid.lower()}-") as tmp:
        ctx = Path(tmp) / "ctx"
        shutil.copytree(env_dir, ctx)
        (ctx / "Dockerfile").write_text(new_df, encoding="utf-8")
        run_cmd(["docker", "build", "--network", "none", "-t", image_name(tid), str(ctx)], timeout=180)
    print(f"Built {image_name(tid)} ({t['version']})")


def build_accounting_image(tid: str) -> None:
    t = get_task(tid)
    env_dir = ROOT / t["task"] / "environment"
    orig_df = (env_dir / "Dockerfile").read_text(encoding="utf-8")
    # Ensure /workspace and /workspace/output exist and are writable by user (uid 1000)
    patched_df = orig_df.rstrip() + "\nRUN install -d -o user -g user /workspace /workspace/output && chown user:user /workspace /workspace/output\n"
    with tempfile.TemporaryDirectory(prefix=f"efe-build-{tid.lower()}-") as tmp:
        ctx = Path(tmp) / "ctx"
        shutil.copytree(env_dir, ctx)
        (ctx / "Dockerfile").write_text(patched_df, encoding="utf-8")
        run_cmd(["docker", "build", "--network", "none", "-t", image_name(tid), str(ctx)], timeout=180)
    print(f"Built {image_name(tid)} ({t['version']})")


def cmd_build_images(only_ids: list[str] | None = None) -> None:
    if not only_ids:
        build_cuad_grader_image()
    target_ids = only_ids or list(TASKS.keys())
    for tid in target_ids:
        t = get_task(tid)
        if t["kind"] == "payment":
            build_payment_image(tid)
        elif t["kind"] == "accounting":
            build_accounting_image(tid)


# ---------------- PREPARE & PROMPT ----------------

def cmd_prepare(tid: str, model_tag: str, trial: int, reset: bool) -> None:
    t = get_task(tid)
    tdir = ROOT / t["task"]
    slot = slot_dir(tid, model_tag, trial)
    if reset and slot.exists():
        shutil.rmtree(slot)
    (slot / "agent").mkdir(parents=True, exist_ok=True)
    (slot / "artifacts").mkdir(parents=True, exist_ok=True)
    (slot / "verifier").mkdir(parents=True, exist_ok=True)

    st = staging_dir(tid)
    if st.exists():
        shutil.rmtree(st)
    (st / "workspace").mkdir(parents=True, exist_ok=True)
    shutil.copy2(tdir / "instruction.md", st / "instruction.md")

    if t["kind"] == "procurement":
        shutil.copytree(tdir / "environment/data", st / "inputs")
        # Create empty actions.jsonl
        (slot / "artifacts/actions.jsonl").write_text("", encoding="utf-8")
    elif t["kind"] == "cuad-desk":
        shutil.copytree(tdir / "environment/data", st / "inputs")
        (slot / "artifacts/actions.jsonl").write_text("", encoding="utf-8")
    elif t["kind"] == "cuad-brief":
        shutil.copytree(tdir / "environment/inputs", st / "inputs")
    elif t["kind"] in ("payment", "accounting"):
        cname = container_name(tid)
        subprocess.run(["docker", "rm", "-f", cname], capture_output=True)
        run_cmd([
            "docker", "run", "-d",
            "--name", cname,
            "--network", "none",
            image_name(tid),
        ], timeout=60)
        # Wait briefly for entrypoint socket daemon to become ready
        sock = "/run/payment-filing.sock" if t["kind"] == "payment" else "/run/finance-review.sock"
        for _ in range(60):
            chk = subprocess.run(["docker", "exec", cname, "test", "-S", sock], capture_output=True)
            if chk.returncode == 0:
                break
            time.sleep(0.1)
        else:
            logs = subprocess.run(["docker", "logs", cname], capture_output=True, text=True)
            raise RuntimeError(f"Daemon socket {sock} not ready in {cname}: {logs.stdout} {logs.stderr}")
        # Ensure /workspace and /workspace/output are owned by user (1000)
        run_cmd(["docker", "exec", cname, "sh", "-c", "mkdir -p /workspace/output && chown -R user:user /workspace /workspace/output"], timeout=30)

    launch = {
        "task_id": tid,
        "kind": t["kind"],
        "version": t["version"],
        "task": t["task"],
        "model": model_tag,
        "trial": trial,
        "started_at": utc_now(),
        "staging": str(st),
        "container": container_name(tid) if t["kind"] in ("payment", "accounting") else None,
        "isolation": "docker-nonroot-network-none" if t["kind"] in ("payment", "accounting") else "staged-public-inputs-only",
    }
    (slot / "agent/launch.json").write_text(json.dumps(launch, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(launch, ensure_ascii=False, indent=2))


def cmd_prompt(tid: str) -> None:
    t = get_task(tid)
    tdir = ROOT / t["task"]
    st = staging_dir(tid)
    print(f"=== TASK {tid} ({t['kind']} / {t['version']}) ===\n")
    print((tdir / "instruction.md").read_text(encoding="utf-8"))
    print("\n=== RUNTIME INTERFACE ===")
    if t["kind"] == "procurement":
        print(f"Public inputs staged at: {st}/inputs/ (37 PNG scans under {st}/inputs/input/scans/ and {st}/inputs/desk_opening.json)")
        print(f"Writable scratch dir: {st}/workspace/")
        print(f"Call procure operations via:")
        print(f"  python3 tools/run_neon_rich.py call {tid} schema")
        print(f"  python3 tools/run_neon_rich.py call {tid} <op> @{st}/workspace/args.json")
        print("Operations: schema, post_transaction, post_transfer, register_extent, save_word_xml, file_document")
    elif t["kind"] == "cuad-desk":
        print(f"Public inputs staged at: {st}/inputs/ (desk_opening.json, rubric.md, input/manifest.json, input/contracts/*.pdf)")
        print(f"Writable scratch dir: {st}/workspace/")
        print(f"Call contract-desk operations via:")
        print(f"  python3 tools/run_neon_rich.py call {tid} <op> @{st}/workspace/args.json")
        print("Operations: read_rubric, read_pages, submit_review, file_review")
    elif t["kind"] == "cuad-brief":
        print(f"Public inputs staged at: {st}/inputs/ (manifest.json, rubric.md, contracts/*.pdf)")
        print(f"Writable scratch dir: {st}/workspace/")
        print(f"Navigator commands:")
        print(f"  python3 tools/run_neon_rich.py cuad {tid} list")
        print(f"  python3 tools/run_neon_rich.py cuad {tid} questions [document_id]")
        print(f"  python3 tools/run_neon_rich.py cuad {tid} pages <document_id> <start> [end]")
        print(f"  python3 tools/run_neon_rich.py cuad {tid} search <document_id> <query>")
        print(f"Author & save final PDF:")
        print(f"  python3 tools/run_neon_rich.py render-review {tid} {st}/workspace/draft.json")
    else:
        print(f"Isolated --network none Docker container `{container_name(tid)}` is running (uid 1000 non-root).")
        print(f"Execute commands inside the container via:")
        print(f"  python3 tools/run_neon_rich.py exec {tid} '<shell command>'")
        print(f"To transfer a local script/file into container /workspace/:")
        print(f"  python3 tools/run_neon_rich.py put-file {tid} {st}/workspace/script.py /workspace/script.py")
        print(f"To pull a rendered PNG/PDF out to {st}/workspace/ for visual inspection with read_file:")
        print(f"  python3 tools/run_neon_rich.py get-file {tid} /workspace/preview.png {st}/workspace/preview.png")


# ---------------- AGENT EXECUTION COMMANDS ----------------

def cmd_call(tid: str, model_tag: str, trial: int, operation: str, arg_spec: str) -> None:
    t = get_task(tid)
    tdir = ROOT / t["task"]
    slot = slot_dir(tid, model_tag, trial)
    if arg_spec.startswith("@"):
        raw = Path(arg_spec[1:]).read_bytes()
    else:
        raw = arg_spec.encode("utf-8") if arg_spec else b"{}"

    env = dict(os.environ)
    env["EFE_JOURNAL"] = str(slot / "artifacts/actions.jsonl")
    if t["kind"] == "procurement":
        env["EFE_OPENING"] = str(tdir / "environment/data/desk_opening.json")
        desk_py = tdir / "environment/desk.py"
        cmd = [sys.executable, "-IB", str(desk_py), operation]
        stdin_bytes = None if operation == "schema" else raw
    elif t["kind"] == "cuad-desk":
        env["EFE_DATA"] = str(tdir / "environment/data")
        desk_py = tdir / "environment/desk.py"
        cmd = [sys.executable, "-IB", str(desk_py), operation]
        stdin_bytes = raw
    else:
        raise SystemExit(f"call is only for procurement / cuad-desk, not {t['kind']}")

    try:
        parsed_arg = json.loads(raw.decode("utf-8")) if operation != "schema" else {}
    except Exception:
        parsed_arg = {"raw": raw.decode("utf-8", errors="replace")}
    if operation != "schema":
        append_trace(slot, "tool_call", {"tool": operation, "arguments": parsed_arg})
    proc = run_cmd(cmd, input_bytes=stdin_bytes, env=env, timeout=180, check=False)
    stdout = proc.stdout.decode("utf-8", errors="replace")
    stderr = proc.stderr.decode("utf-8", errors="replace")
    if operation != "schema":
        try:
            resp_data = json.loads(stdout)
        except Exception:
            resp_data = {"returncode": proc.returncode, "stdout": stdout, "stderr": stderr}
        append_trace(slot, "tool_response", resp_data)
    if stdout:
        sys.stdout.write(stdout)
    if stderr:
        sys.stderr.write(stderr)
    raise SystemExit(proc.returncode)


def cmd_cuad(tid: str, model_tag: str, trial: int, subargs: list[str]) -> None:
    t = get_task(tid)
    if t["kind"] != "cuad-brief":
        raise SystemExit(f"cuad is only for cuad-brief tasks, not {t['kind']}")
    tdir = ROOT / t["task"]
    slot = slot_dir(tid, model_tag, trial)
    inputs = tdir / "environment/inputs"

    p = argparse.ArgumentParser(prog="cuad")
    sub = p.add_subparsers(dest="op", required=True)
    sub.add_parser("list")
    q = sub.add_parser("questions")
    q.add_argument("document_id", nargs="?")
    pg = sub.add_parser("pages")
    pg.add_argument("document_id")
    pg.add_argument("start", type=int)
    pg.add_argument("end", type=int, nargs="?")
    sr = sub.add_parser("search")
    sr.add_argument("document_id")
    sr.add_argument("query")
    sr.add_argument("--limit", type=int, default=20)
    ns = p.parse_args(subargs)

    append_trace(slot, "tool_call", {"tool": "cuad", "arguments": subargs})
    manifest = json.loads((inputs / "manifest.json").read_text(encoding="utf-8"))
    docs = {e["document_id"]: e for e in manifest["documents"]}
    if ns.op == "list":
        res = manifest["documents"]
    elif ns.op == "questions":
        res = [x for x in manifest["questions"] if ns.document_id is None or x["document_id"] == ns.document_id]
    else:
        if ns.document_id not in docs:
            raise SystemExit(f"Unknown document_id: {ns.document_id}")
        doc = docs[ns.document_id]
        with gzip.open(inputs / doc["text_index"], "rt", encoding="utf-8") as fh:
            extracted = json.load(fh)
        if ns.op == "pages":
            end = ns.end if ns.end is not None else ns.start
            if not 1 <= ns.start <= end <= len(extracted):
                raise SystemExit(f"Page range out of bounds (1..{len(extracted)})")
            res = [{"page": n, "text": extracted[n - 1]} for n in range(ns.start, end + 1)]
        else:
            pat = re.compile(re.escape(" ".join(ns.query.split())), re.IGNORECASE)
            res = []
            for n, val in enumerate(extracted, 1):
                txt = " ".join(val.split())
                for m in pat.finditer(txt):
                    l, r = max(0, m.start() - 100), min(len(txt), m.end() + 130)
                    res.append({"page": n, "excerpt": txt[l:r]})
                    if len(res) >= ns.limit:
                        break
                if len(res) >= ns.limit:
                    break
    append_trace(slot, "tool_response", {"ok": True, "count": len(res) if isinstance(res, list) else 1})
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_render_review(tid: str, model_tag: str, trial: int, json_file: str) -> None:
    t = get_task(tid)
    if t["kind"] != "cuad-brief":
        raise SystemExit(f"render-review is only for cuad-brief tasks, not {t['kind']}")
    tdir = ROOT / t["task"]
    slot = slot_dir(tid, model_tag, trial)
    out_pdf = slot / "artifacts/review.pdf"
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    draft_path = Path(json_file)
    shutil.copy2(draft_path, slot / "artifacts/draft.json")
    append_trace(slot, "tool_call", {"tool": "render-review", "arguments": {"draft": json_file}})
    proc = run_cmd([
        sys.executable, "-B",
        str(tdir / "environment/document.py"),
        "--manifest", str(tdir / "environment/inputs/manifest.json"),
        "--output", str(out_pdf),
        "--input", str(draft_path),
    ], timeout=120, check=False)
    stdout = proc.stdout.decode("utf-8", errors="replace")
    stderr = proc.stderr.decode("utf-8", errors="replace")
    append_trace(slot, "tool_response", {"returncode": proc.returncode, "stdout": stdout, "stderr": stderr, "pdf_bytes": out_pdf.stat().st_size if out_pdf.is_file() else 0})
    if stdout:
        sys.stdout.write(stdout)
    if stderr:
        sys.stderr.write(stderr)
    raise SystemExit(proc.returncode)


def cmd_exec(tid: str, model_tag: str, trial: int, shell_cmd: str) -> None:
    t = get_task(tid)
    if t["kind"] not in ("payment", "accounting"):
        raise SystemExit(f"exec is only for Docker payment/accounting tasks, not {t['kind']}")
    slot = slot_dir(tid, model_tag, trial)
    cname = container_name(tid)
    append_trace(slot, "tool_call", {"tool": "docker_exec", "command": shell_cmd})
    proc = run_cmd([
        "docker", "exec",
        "-u", "1000:1000",
        "-w", "/workspace",
        cname,
        "sh", "-c", shell_cmd,
    ], timeout=300, check=False)
    stdout = proc.stdout.decode("utf-8", errors="replace")
    stderr = proc.stderr.decode("utf-8", errors="replace")
    append_trace(slot, "tool_response", {
        "returncode": proc.returncode,
        "stdout": stdout[:12000],
        "stderr": stderr[:4000],
    })
    if stdout:
        sys.stdout.write(stdout)
    if stderr:
        sys.stderr.write(stderr)
    raise SystemExit(proc.returncode)


def cmd_put_file(tid: str, model_tag: str, trial: int, local_path: str, container_path: str) -> None:
    t = get_task(tid)
    if t["kind"] not in ("payment", "accounting"):
        raise SystemExit("put-file is only for Docker tasks")
    if not container_path.startswith("/workspace/"):
        raise SystemExit("put-file destination must be inside /workspace/")
    cname = container_name(tid)
    slot = slot_dir(tid, model_tag, trial)
    append_trace(slot, "tool_call", {"tool": "put_file", "local": local_path, "dest": container_path})
    run_cmd(["docker", "exec", "-u", "1000:1000", cname, "mkdir", "-p", str(Path(container_path).parent)], timeout=30)
    run_cmd(["docker", "cp", local_path, f"{cname}:{container_path}"], timeout=60)
    run_cmd(["docker", "exec", cname, "chown", "1000:1000", container_path], timeout=30)
    append_trace(slot, "tool_response", {"ok": True, "dest": container_path})
    print(f"Copied {local_path} -> {cname}:{container_path}")


def cmd_get_file(tid: str, container_path: str, local_path: str) -> None:
    t = get_task(tid)
    if t["kind"] not in ("payment", "accounting"):
        raise SystemExit("get-file is only for Docker tasks")
    if not container_path.startswith(("/workspace/", "/inputs/", "/tmp/")):
        raise SystemExit("get-file source must be under /workspace/, /inputs/, or /tmp/")
    cname = container_name(tid)
    Path(local_path).parent.mkdir(parents=True, exist_ok=True)
    run_cmd(["docker", "cp", f"{cname}:{container_path}", local_path], timeout=60)
    print(f"Copied {cname}:{container_path} -> {local_path}")


# ---------------- INDEPENDENT GRADING (COORDINATOR ONLY) ----------------

def extract_score_and_pass(verifier_dir: Path) -> tuple[float | None, bool | None, dict, dict]:
    reward = {}
    details = {}
    if (verifier_dir / "reward.json").is_file():
        reward = json.loads((verifier_dir / "reward.json").read_text(encoding="utf-8"))
    if (verifier_dir / "reward-details.json").is_file():
        details = json.loads((verifier_dir / "reward-details.json").read_text(encoding="utf-8"))
    score = details.get("score")
    if score is None:
        r = reward.get("score", reward.get("reward"))
        if isinstance(r, (int, float)):
            score = r * 100.0 if r <= 1.0 and ("reward" in reward and "score" not in reward) else float(r)
    if isinstance(score, (int, float)):
        score = round(float(score), 2)
    passed = details.get("passed", details.get("pass"))
    if passed is None and "passed" in reward:
        passed = bool(reward["passed"])
    return score, passed, reward, details


def cmd_grade(tid: str, model_tag: str, trial: int, keep_container: bool = False) -> None:
    t = get_task(tid)
    tdir = ROOT / t["task"]
    slot = slot_dir(tid, model_tag, trial)
    artifacts = slot / "artifacts"
    verifier = slot / "verifier"
    verifier.mkdir(parents=True, exist_ok=True)

    if t["kind"] == "procurement":
        proc = run_cmd([
            "docker", "run", "--rm", "--network", "none",
            "-v", f"{tdir / 'tests'}:/tests:ro",
            "-v", f"{artifacts}:/logs/artifacts:ro",
            "-v", f"{verifier}:/logs/verifier",
            "efe-neon-proc-grader:latest",
            "sh", "/tests/test.sh",
            "--journal", "/logs/artifacts/actions.jsonl",
            "--out", "/logs/verifier",
        ], timeout=300, check=False)
        (verifier / "test-stdout.txt").write_text(
            proc.stdout.decode("utf-8", errors="replace") + "\n" + proc.stderr.decode("utf-8", errors="replace"),
            encoding="utf-8",
        )
        # Also materialize final docx/state from journal into artifacts for inspection
        sys.path.insert(0, str(tdir / "environment"))
        import desk as pdesk  # noqa: E402
        try:
            actions = pdesk.read_actions(artifacts / "actions.jsonl")
            pdesk.replay(actions, pdesk.read_json(tdir / "environment/data/desk_opening.json"), artifacts)
        except Exception as exc:
            print(f"Warning: replay materialization skipped: {exc}", file=sys.stderr)

    elif t["kind"] == "cuad-desk":
        proc = run_cmd([
            "docker", "run", "--rm", "--network", "none",
            "-v", f"{tdir / 'tests'}:/tests:ro",
            "-v", f"{tdir / 'environment/data'}:/inputs:ro",
            "-v", f"{artifacts}:/workspace/output",
            "-v", f"{verifier}:/logs/verifier",
            "-e", "EFE_JOURNAL=/workspace/output/actions.jsonl",
            CUAD_GRADER_IMAGE,
            "sh", "/tests/test.sh",
            "--data", "/inputs",
            "--out", "/logs/verifier",
        ], timeout=180, check=False)
        (verifier / "test-stdout.txt").write_text(
            proc.stdout.decode("utf-8", errors="replace") + "\n" + proc.stderr.decode("utf-8", errors="replace"),
            encoding="utf-8",
        )

    elif t["kind"] == "cuad-brief":
        proc = run_cmd([
            "docker", "run", "--rm", "--network", "none",
            "-v", f"{tdir / 'tests'}:/tests:ro",
            "-v", f"{tdir / 'environment/inputs'}:/inputs:ro",
            "-v", f"{artifacts}:/workspace/output:ro",
            "-v", f"{verifier}:/logs/verifier",
            CUAD_GRADER_IMAGE,
            "sh", "/tests/test.sh",
        ], timeout=180, check=False)
        (verifier / "test-stdout.txt").write_text(
            proc.stdout.decode("utf-8", errors="replace") + "\n" + proc.stderr.decode("utf-8", errors="replace"),
            encoding="utf-8",
        )

    elif t["kind"] in ("payment", "accounting"):
        cname = container_name(tid)
        # Copy tests/ into /tests inside running container and execute official test.sh as root (exactly like Harbor)
        run_cmd(["docker", "exec", cname, "rm", "-rf", "/tests", "/logs/verifier"], timeout=30)
        run_cmd(["docker", "cp", str(tdir / "tests"), f"{cname}:/tests"], timeout=60)
        run_cmd(["docker", "exec", cname, "mkdir", "-p", "/logs/verifier"], timeout=30)
        proc = run_cmd(["docker", "exec", cname, "sh", "/tests/test.sh"], timeout=300, check=False)
        (verifier / "test-stdout.txt").write_text(
            proc.stdout.decode("utf-8", errors="replace") + "\n" + proc.stderr.decode("utf-8", errors="replace"),
            encoding="utf-8",
        )
        # Copy verifier results & workspace output + state out of container
        subprocess.run(["docker", "cp", f"{cname}:/logs/verifier/.", str(verifier)], check=False)
        (artifacts / "workspace/output").mkdir(parents=True, exist_ok=True)
        subprocess.run(["docker", "cp", f"{cname}:/workspace/output/.", str(artifacts / "workspace/output")], check=False)
        state_src = "/var/lib/payment-filing" if t["kind"] == "payment" else "/var/lib/finance-review"
        (artifacts / "state").mkdir(parents=True, exist_ok=True)
        subprocess.run(["docker", "cp", f"{cname}:{state_src}/.", str(artifacts / "state")], check=False)
        if not keep_container:
            subprocess.run(["docker", "rm", "-f", cname], capture_output=True)

    score, passed, reward, details = extract_score_and_pass(verifier)
    traj_path = slot / "agent/trajectory.jsonl"
    tool_calls = sum(1 for ln in traj_path.read_text(encoding="utf-8").splitlines() if '"tool_call"' in ln) if traj_path.is_file() else 0
    record = {
        "task_id": tid,
        "kind": t["kind"],
        "version": t["version"],
        "model": model_tag,
        "trial": trial,
        "score": score,
        "passed": passed,
        "tool_calls": tool_calls,
        "ended_at": utc_now(),
        "reward": reward,
    }
    (slot / "result.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    append_trace(slot, "model_end", record)
    print(json.dumps(record, indent=2, ensure_ascii=False))


def main() -> int:
    parser = argparse.ArgumentParser(description="Isolated Neon runner for the 21 lowest-mean rich-text Finance_Security tasks.")
    parser.add_argument("--model", default="neon-high")
    parser.add_argument("--trial", type=int, default=1)
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--keep-container", action="store_true")
    parser.add_argument("command", choices=("list", "build-images", "prepare", "prompt", "call", "cuad", "render-review", "exec", "put-file", "get-file", "grade"))
    parser.add_argument("rest", nargs=argparse.REMAINDER)
    ns = parser.parse_args()

    if ns.command == "list":
        for tid, t in TASKS.items():
            print(f"{tid:18s} {t['kind']:12s} {t['version']:26s} sol={t['scores']}")
        return 0
    if ns.command == "build-images":
        cmd_build_images(ns.rest or None)
        return 0
    if not ns.rest:
        raise SystemExit("task_id required")
    tid = ns.rest[0]
    args = ns.rest[1:]
    if ns.command == "prepare":
        cmd_prepare(tid, ns.model, ns.trial, ns.reset)
    elif ns.command == "prompt":
        cmd_prompt(tid)
    elif ns.command == "call":
        if not args:
            raise SystemExit("operation required")
        cmd_call(tid, ns.model, ns.trial, args[0], args[1] if len(args) > 1 else "{}")
    elif ns.command == "cuad":
        cmd_cuad(tid, ns.model, ns.trial, args)
    elif ns.command == "render-review":
        if not args:
            raise SystemExit("draft json file required")
        cmd_render_review(tid, ns.model, ns.trial, args[0])
    elif ns.command == "exec":
        if not args:
            raise SystemExit("shell command required")
        cmd_exec(tid, ns.model, ns.trial, " ".join(args))
    elif ns.command == "put-file":
        if len(args) != 2:
            raise SystemExit("put-file <TASK_ID> <local_path> <container_path>")
        cmd_put_file(tid, ns.model, ns.trial, args[0], args[1])
    elif ns.command == "get-file":
        if len(args) != 2:
            raise SystemExit("get-file <TASK_ID> <container_path> <local_path>")
        cmd_get_file(tid, args[0], args[1])
    elif ns.command == "grade":
        cmd_grade(tid, ns.model, ns.trial, keep_container=ns.keep_container)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
