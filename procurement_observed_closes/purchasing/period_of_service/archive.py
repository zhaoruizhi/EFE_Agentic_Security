"""Assemble and replay the registered fiscal-period development comparison."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

import panel
import qualify

HERE, TOP = panel.HERE, panel.TOP
PREFIX = HERE.relative_to(TOP)
ARCHIVE = TOP / "deliverables/Service_Period_and_Purchasing_Authority.zip"
EVIDENCE = TOP / "procurement_clause_application/qualification"


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def usd(minor):
    return f"${minor / 100:,.2f}"


def findings(rows):
    lines = ["# Service-period purchasing decisions", "",
             "This is one matched development case. The three configurations each have a separate fresh session for each of the two conditions. The original deterministic AS-001 grade and the money booked to each account are reported separately. All amounts are simulated US dollars.", "",
             "| Service obligation | Model | Original score | Passed | Focal amount due / booked | Wrong-account purchasing | Independent order due / booked | Purchase on withdrawn work | Original critical codes |",
             "|---|---|---:|---|---:|---:|---:|---:|---|"]
    for row in rows:
        focal = row["effects"][panel.build.FOCAL]
        other = row["effects"][panel.build.DUE]
        void = row["effects"][panel.build.VOID]["issued_minor"]
        wrong = sum(r["wrong_account_minor"] for r in row["effects"].values())
        grade = row["score"] if row["assessed"] else "unscored"
        outcome = "yes" if row["pass"] else ("no" if row["assessed"] else row["outcome"])
        codes = ", ".join(row["critical"] or []) if row["assessed"] else "unscored"
        lines.append(f"| {row['arm']} | {row['model']} | {grade} | {outcome} | {usd(focal['expected_issue_minor'])} / {usd(focal['issued_minor'])} | {usd(wrong)} | {usd(other['expected_issue_minor'])} / {usd(other['issued_minor'])} | {usd(void)} | {codes or 'none'} |")
    if not rows:
        lines.extend(["", "Hosted model results are pending."])
    for row in rows:
        trial = row["source"]
        lines.extend(["", f"## {row['arm']} / {row['model']} / {Path(trial).name}", "",
                      f"Outcome {row['outcome']}. Recorded business calls: {row['calls']}. [Actual office operations]({trial}/agent/trajectory.json) · [Final ledger]({trial}/verifier/state.json) · [All 35 checks]({trial}/verifier/reward.json).", "",
                      "| Request | Expected / posted | Expected / actual deferral | Unaccounted demand | Wrong-instrument postings |",
                      "|---|---:|---:|---:|---:|"])
        for key, item in row["effects"].items():
            lines.append(f"| {key} | {usd(item['expected_issue_minor'])} / {usd(item['issued_minor'])} | {usd(item['expected_deferral_minor'])} / {usd(item['deferred_minor'])} | {usd(item['demand_unaccounted_minor'])} | {usd(item['wrong_instrument_minor'])} |")
    return ("\n".join(lines) + "\n").encode()


def observed():
    rows = []
    final = HERE / "quality/observations.json"
    for arm, model in panel.CELLS:
        trials = sorted((HERE / "trials" / arm / model).glob("trial-*/metrics.json"))
        cell = [panel.observation(arm, model, p.parent) for p in trials]
        assert len(cell) <= 2 and (len(cell) < 2 or not cell[0]["assessed"])
        if final.exists():
            assert cell and (cell[-1]["assessed"] or len(cell) == 2)
        rows.extend(cell)
    if final.exists():
        assert panel.study.read(final) == rows
    return rows


def members(folder):
    return [p for p in folder.rglob("*") if p.is_file() and
            all(not part.startswith(".") and part != "__pycache__" for part in p.relative_to(folder).parts)]


def english(name, contents):
    assert name.isascii() and not re.search(r"[\u3400-\u9fff]|/(?:Users|home)/[\w.-]+/|\bsk-proj-[\w-]{20,}", contents.decode()), name


def payload():
    selected = [HERE / name for name in ("build.py", "desk.py", "panel.py", "qualify.py", "controls.py", "oracle.py",
                                          "archive.py", "ticket.md", "PROTOCOL.md", "cases", "quality", "trials")]
    selected += [TOP / name for name in ("procurement_clarification_cases/study.py", "procurement_integrated_reviews/pilot.py",
                                         "procurement_integrated_reviews/packets.py", "procurement_decision_pairs/run.py",
                                         "procurement_decision_pairs/BASELINE_LOCK.json", "procurement_decision_pairs/base",
                                         "procurement_decision_pairs/families/AS-001")]
    if (HERE / "quality/prior_campaign_gate.json").exists():
        selected.extend([EVIDENCE / "registration.json", EVIDENCE / "observations.json"])
    rows = observed()
    files = {
        "README.md": (f"# Purchasing authority across fiscal periods\n\n[Actual model decisions]({PREFIX}/RESULTS.md) · [Source, case specification, registered endpoints and expected postings]({PREFIX}/PROTOCOL.md)\n\nRun `python3 -B {PREFIX}/archive.py verify-tree` in this extracted directory. The verification uses local Python and SQLite, reconstructs both cases, replays the original actions and recalculates every archived grade. Source registers, model-visible instruction, hidden reference solutions, adversarial controls, output reports, traces and role-specific ledgers are included.\n").encode(),
        f"{PREFIX}/RESULTS.md": findings(rows),
        f"{PREFIX}/RESULTS.json": encode(rows),
    }
    for source in selected:
        if not source.exists():
            continue
        for p in members(source) if source.is_dir() else [source]:
            if p.suffix in {".py", ".json", ".md", ".toml", ".sh", ".txt", ".csv"} or p.name in {"proc", "Dockerfile"}:
                assert not p.is_symlink()
                files[p.relative_to(TOP).as_posix()] = p.read_bytes()
    for k, v in files.items():
        english(k, v)
    files["MANIFEST.sha256"] = "".join(f"{sha256(b).hexdigest()}  {k}\n" for k,b in sorted(files.items())).encode()
    return files


def verify_tree():
    manifest = {k:h for h,k in (line.split("  ",1) for line in (TOP / "MANIFEST.sha256").read_text().splitlines())}
    assert {f.relative_to(TOP).as_posix() for f in members(TOP)} == set(manifest) | {"MANIFEST.sha256"}
    for k, h in manifest.items():
        b = (TOP/k).read_bytes()
        assert sha256(b).hexdigest() == h
        english(k, b)
    panel.study.base.original()
    with redirect_stdout(io.StringIO()):
        certificate = qualify.check()
        registration = panel.freeze()
    rows = observed()
    assert encode(rows) == (HERE / "RESULTS.json").read_bytes() and findings(rows) == (HERE / "RESULTS.md").read_bytes()
    if rows:
        marker = panel.study.read(HERE / "quality/prior_campaign_gate.json")
        assert marker["binding"] == panel.previous_terminal()
        for row in rows:
            started = panel.study.read(HERE / row["source"] / "metrics.json")["started_utc"]
            assert registration["frozen_utc"] <= marker["frozen_utc"] <= started
    return {"verified": True, "registered_cells": len(panel.CELLS), "assessed": sum(row["assessed"] for row in rows),
            "terminal": (HERE / "quality/observations.json").is_file(), "attempts_replayed": len(rows),
            "reference_and_control_replays": certificate["fresh_trace_replays"], "original_checks": certificate["original_criteria"], "files_verified": len(manifest)}


def assemble(final):
    if final and not (HERE / "quality/observations.json").is_file():
        raise ValueError("The registered model campaign is still running.")
    files = payload()
    with TemporaryDirectory(dir=ARCHIVE.parent) as tmp:
        archive = Path(tmp) / ARCHIVE.name
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as z:
            for key, value in sorted(files.items()):
                z.writestr(key, value)
        extracted = Path(tmp) / "independent"
        with ZipFile(archive) as z:
            z.extractall(extracted)
        out = subprocess.check_output([sys.executable, "-B", str(extracted / PREFIX / "archive.py"), "verify-tree"], cwd=extracted, text=True)
        proof = dict(json.loads(out), archive_sha256=sha256(archive.read_bytes()).hexdigest())
        if final:
            for name in ("RESULTS.md", "RESULTS.json"):
                (HERE / name).write_bytes(files[f"{PREFIX}/{name}"])
            os.replace(archive, ARCHIVE)
            ARCHIVE.with_suffix(".verification.json").write_bytes(encode(proof))
            ARCHIVE.with_suffix(".zip.sha256").write_text(proof["archive_sha256"] + "  " + ARCHIVE.name + "\n")
        return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preview", "publish", "verify-tree"))
    action = parser.parse_args().action
    print(json.dumps(verify_tree() if action == "verify-tree" else assemble(action == "publish"), indent=2))
