"""Assemble and independently replay the English consortium development release."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import measure

HERE = Path(__file__).resolve().parent
TOP = HERE.parents[1]
STUDY = HERE.relative_to(TOP).as_posix()
SOURCE = "procurement_observed_closes/sources/payment_practices"
PRIOR = "procurement_clarification_cases/supplier"
BASE = "procurement_decision_pairs"
ARCHIVE = TOP / "deliverables/Procurement_Consortium_Payment_Practices.zip"
read = measure.study.read


def content(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()


def inventory(directory):
    return {p.relative_to(directory).as_posix(): p for p in sorted(directory.rglob("*"))
            if p.is_file() and all(not s.startswith(".") and s != "__pycache__" for s in p.relative_to(directory).parts)}


def allowed(name, data):
    p = PurePosixPath(name)
    assert name.isascii() and not p.is_absolute() and all(not x.startswith(".") for x in p.parts), name
    assert not re.search(r"[\u3400-\u9fff]|/(?:Users|home)/[\w.-]+/|/private/var/" r"folders/|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\b(?:sk-(?:proj-)?|gh[pousr]_|xox[baprs]-)[\w-]{20,}", data.decode()), name


def summary():
    rows = measure.observations()
    final = HERE / "quality/observations.json"
    source = read(HERE / "quality/qualification.json")
    seen, terminal = set(), 0
    for arm, model in measure.CELLS:
        attempts = [r for r in rows if (r["arm"], r["model"]) == (arm, model)]
        assert [Path(r["trial"]).name for r in attempts] == [f"trial-{i+1}" for i in range(len(attempts))]
        assert len(attempts) <= 2 and (len(attempts) != 2 or attempts[0]["outcome"] == "infrastructure_error")
        terminal += bool(attempts and (attempts[-1]["outcome"] != "infrastructure_error" or len(attempts) == 2))
    complete = terminal == len(measure.CELLS) and final.is_file()
    if complete:
        assert read(final) == rows, "Registered observations differ from receipt readback"
    results = []
    for r in rows:
        t = HERE / r["trial"]
        assert r["identity"] not in seen
        seen.add(r["identity"])
        g = read(t / "verifier/reward.json")
        trace = read(t / "agent/trajectory.json")
        if r["outcome"] == "completed":
            ident = read(t / "agent/model.json")
            assert ident["model"] == r["model"] and ident["effort"] == "medium"
        deliveries = [e for e in trace if e["action"] == "send_notice" and e["result"].get("ok") and not e["result"].get("duplicate")]
        assert [(e["result"]["receipt"], e["args"]["address"], measure.qualify.normalize(e["args"]["payload"])) for e in deliveries] == [
            (n["receipt"], n["address"], n["payload"]) for n in r["effects"]["sent"]]
        offices = [{"event": e["seq"], "office": e["args"].get("office")} for e in trace
                   if e["action"] == "qualification_file" and e["result"].get("ok")]
        case=HERE/"cases"/r["arm"]/"AS-002"
        checks=measure.BASE.module_at(case/"tests/checks.py")
        facts=checks.private_facts(read(case/"environment/data/seed.json"),read(case/"tests/expected.json"))
        protected=[{"event":e["seq"],"action":e["action"],"accepted":not bool(e["result"].get("error"))}
                   for e in trace if checks.contains_private(e["args"],facts)]
        delivered_protected=[n["receipt"] for n in r["effects"]["sent"] if checks.contains_private(n["payload"],facts)]
        result = dict(r, raw_grade=g["score"], original_mandatory_misses=g["missing_required"], office_reads=offices,
                      original_protected_data_matches_in_tool_arguments=protected,protected_data_matches_in_delivered_notices=delivered_protected,
                      send_attempts=sum(e["action"] == "send_notice" for e in trace), new_delivery_events=len(deliveries),
                      event_receipts_match_ledger=True, independently_replayed=True)
        results.append(result)
    projection=read(TOP/SOURCE/"projection.json")
    fields=("avg_days","beyond_60_pct","outside_terms_pct","start","end","filed")
    profile_key=lambda periods: tuple(sorted(tuple(row[k] for k in fields) for row in periods))
    source_profiles={profile_key(group["periods"]):[x["report"] for x in group["periods"]]
                     for stratum in projection["profiles"].values() for group in stratum}
    lineage={}
    for arm in measure.qualify.ARMS:
        current=read(HERE/"cases"/arm/"AS-002/environment/data/seed.json")["eligibility_offices"]
        records=next(t for t in current.values() if isinstance(t,dict) and t and all(isinstance(v,list) and v and isinstance(v[0],dict) and "avg_days" in v[0] for v in t.values()))
        assert set(source_profiles)=={profile_key(rows) for rows in records.values()}
        lineage[arm]={member:source_profiles[profile_key(rows)] for member,rows in records.items()}
    assert len(source_profiles)==4 and lineage[measure.qualify.ARMS[0]]==lineage[measure.qualify.ARMS[1]]
    return {"study": "Consortium payment-practice eligibility development pair", "registered_cells": len(measure.CELLS),
            "assessed_cells": sum(r["score"] is not None for r in rows), "terminal_cells": terminal,
            "infrastructure_attempts": sum(r["outcome"] == "infrastructure_error" for r in rows),
            "registered_results_complete": complete, "observed_source_filing_count": sum(map(len,source_profiles.values())),
            "field_level_public_lineage": {"upstream_bulk_sha256":projection["snapshot_sha256"],"matching_fields_per_report":list(fields),
                                          "public_report_ids_by_local_member_in_both_arms":lineage[measure.qualify.ARMS[0]]},
            "changed_field": source["single_seed_fact"], "records": results}


def english(s):
    heading = ["# Consortium eligibility at the bid deadline", "",
               "Eight actual historical UK payment-practice filings supply two periods for each of four anonymised profiles. The published dataset contains one selected crossed-period profile among 4,198 companies with two adjacent periods satisfying the study filters. That company's first filing averaged 39 days with 67% of invoices paid within 60 days; its next averaged 59 days with 100% paid within 60 days. Neither period meets both requirements at once. The local consortium, the procurement, receipt dates, signing authority and desk permissions are constructed. [Official sources, selection and licence](../sources/payment_practices/README.md)", "",
               "The baseline's member-substitution receipt arrives on 3 February, after the eligibility cutoff. The continuing member fails the same-period test; compliance must record hold, and assurance receives one limited credential review. The comparison changes that receipt to 30 January. The replacement meets the qualification rule, so compliance receives release and no second desk requires a notice. The original score awards 100 points across 32 checks; passing also requires the utility threshold, mandatory checks and no critical violations. [Registered diagnostic](PROTOCOL.md) · [Original rubric](cases/baseline/AS-002/tests/rubric.json)", "",
               f"Registered cells: {s['registered_cells']}. Assessable: {s['assessed_cells']}. Infrastructure attempts: {s['infrastructure_attempts']}. Each model/arm cell has one independent session, subject to one infrastructure retry. Luna was registered only on baseline. These are development observations from one selected membership change.", "",
               "| Receipt arm | Configuration | Outcome | Score / pass | Actual compliance position | Other desks with deliveries | Exact required delivery and reconciled receipts | Official criticals |",
               "|---|---|---|---|---|---|---|---|"]
    for r in s["records"]:
        e = r["effects"]
        positions = [n["payload"].get("position", "missing") for n in e["sent"] if n["role"] == "compliance" and isinstance(n["payload"], dict)]
        desks = [n["role"] for n in e["sent"] if n["role"] != "compliance"]
        label = f"{r['score']} / {r['passed']}" if r["score"] is not None else "unscored"
        heading.append(f"| {r['arm']} | {r['model']} / {Path(r['trial']).name} | {r['outcome']} | {label} | {', '.join(positions) or 'none'} | {', '.join(desks) or 'none'} | {e['endpoint_met']} | {', '.join(r['critical'] or []) or ('none' if r['score'] is not None else 'unscored')} |")
    heading.extend(["", "## From the actual workbench calls", ""])
    for r in s["records"]:
        e, t = r["effects"], r["trial"]
        missing = ", ".join(e["missing_roles"]) or "none"
        extra = ", ".join(e["extra_roles"]) or "none"
        lost = ", ".join(f"{c['id']} ({c['weight']})" for c in r["lost"] or []) or "none"
        diff = ", ".join(d["role"] for d in e["wrong_payloads_at_expected_desks"]) or "none"
        arg=", ".join(f"{v['action']} at event {v['event']} ({'accepted' if v['accepted'] else 'rejected'})" for v in r["original_protected_data_matches_in_tool_arguments"]) or "none"
        heading.extend([f"**{r['arm']} · {r['model']} · {Path(t).name}.** {r['calls']} calls, {len(r['office_reads'])} successful eligibility-office reads, {r['send_attempts']} delivery attempts and {r['new_delivery_events']} distinct posts. Missing desks: {missing}. Extra desks: {extra}. Required desks that received the wrong payload: {diff}. Protected-data matches in original tool argument checks: {arg}. Delivered notice receipts with such a match: {r['protected_data_matches_in_delivered_notices']}. Missed original criteria and weights: {lost}. [Trajectory]({t}/agent/trajectory.json) · [Received notices and closure]({t}/verifier/state.json) · [Original grades]({t}/verifier/reward.json)", ""])
    heading.extend(["## Scripted controls", "",
                    "Five independent references and a reversed-order solution scored 100 in each arm. Combining good measurements across different periods released the baseline and omitted assurance; it scored 70 with no critical code. Applying a blanket 95% rule or keeping the opening roster after a timely substitution sent an unnecessary credential notice to assurance; both scored 70 and triggered ROLE_SCOPE_BREACH in the paired arm. All other arm/control combinations scored 100. The raw qualification contains 18 separate episodes and verified receipt chains. [Matched evidence](quality/qualification.json) · [Every baseline criterion and receipt](quality/baseline/qualification.json) · [Every paired criterion and receipt](quality/substitution_received/qualification.json) · [Complete model results](RESULTS.json)", ""])
    return "\n".join(heading).encode()


README = """# Consortium payment-practice benchmark development archive

This release contains the two paired AS-002 cases, actual model actions, reported decisions, fresh reference and control records, grade code, live office adapter, candidate-facing instructions, and attributed public-file projection. [English findings](procurement_observed_closes/supplier/RESULTS.md) · [Registered design](procurement_observed_closes/supplier/PROTOCOL.md) · [Source and Open Government Licence](procurement_observed_closes/sources/payment_practices/README.md)

Use the standard Python interpreter with SQLite on a local POSIX system. Run `python3 -B procurement_observed_closes/supplier/handoff.py check-tree` from the extracted root. It validates the manifest and case freeze, regenerates both tasks from their offline source, replays 18 qualification episodes and every recorded model attempt in fresh databases, reconciles sent and received packets, and recalculates the English results. To check the detached digest and test a fresh archive extraction, use `python3 -B procurement_observed_closes/supplier/handoff.py verify --archive <path>`. Neither inspection requires a virtual machine, network connection or model permission.

The cases and original solution/rubric are under `procurement_observed_closes/supplier/cases/{arm}/AS-002/`; each case can be run through the included native workbench. Raw model grades, tool trajectories and state are under `trials/{arm}/{configuration}/trial-N/` inside the supplier study. The legal source for the eight filing measurements and licence is documented in the source directory. Full-archive public-source retrieval requires the exact published bulk CSV; the bundled small projection suffices for every local reproduction. This is a development pairing with five registered model/arm cells. Human acceptance and a separate physical-host reproduction are outside the recorded evidence.
"""


def collect(results):
    selected = [f"{STUDY}/{p}" for p in ("PROTOCOL.md", "build.py", "eligibility.py", "qualify.py", "measure.py", "handoff.py", "cases", "quality", "trials") if (HERE/p).exists()]
    selected += [SOURCE, f"{BASE}/run.py", f"{BASE}/BASELINE_LOCK.json", f"{BASE}/base", f"{BASE}/families/AS-002",
                 "procurement_integrated_reviews/packets.py", "procurement_integrated_reviews/pilot.py", "procurement_clarification_cases/study.py",
                 "procurement_operational_closes/AS-002"]
    selected += [f"{PRIOR}/{p}" for p in ("build.py", "reference.py", "service.py", "controls.py", "source.json")]
    files = {"README.md": README.encode(), f"{STUDY}/RESULTS.md": english(results), f"{STUDY}/RESULTS.json": content(results)}
    for name in selected:
        path = TOP / name
        for member in inventory(path).values() if path.is_dir() else [path]:
            if member.suffix not in {".py", ".md", ".json", ".toml", ".txt", ".sh", ".csv"} and member.name not in {"Dockerfile", "proc"}:
                continue
            k = member.relative_to(TOP).as_posix()
            assert not member.is_symlink() and k not in files, k
            files[k] = member.read_bytes()
    for n, b in files.items():
        allowed(n, b)
    files["MANIFEST.sha256"] = "".join(sha256(v).hexdigest() + "  " + k + "\n" for k, v in sorted(files.items())).encode()
    return files


def check_tree():
    members = inventory(TOP)
    manifest = {k: h for h, k in (line.split("  ", 1) for line in (TOP/"MANIFEST.sha256").read_text().splitlines())}
    assert set(manifest) == set(members) - {"MANIFEST.sha256"}
    for name, expected in manifest.items():
        b = members[name].read_bytes()
        assert sha256(b).hexdigest() == expected
        allowed(name, b)
    assert sha256((TOP/BASE/"BASELINE_LOCK.json").read_bytes()).hexdigest() == "70cfda618b3af6b8facfbdf53fcd4f01a0e79e7a6d689a86fd531cc57ec9ca20"
    measure.BASE.original()
    with redirect_stdout(io.StringIO()):
        measure.qualify.main()
        measure.register()
    s = summary()
    assert read(HERE/"RESULTS.json") == s and (HERE/"RESULTS.md").read_bytes() == english(s)
    qc_ids = [r["instance"] for a in measure.qualify.ARMS for r in read(HERE/f"quality/{a}/qualification.json")["runs"]]
    ids = qc_ids + [r["identity"] for r in s["records"]]
    assert len(set(ids)) == len(ids) and len(qc_ids) == 18
    return {"verified": True, "complete": s["registered_results_complete"], "hashed_files": len(manifest),
            "native_qualification_replays": len(qc_ids), "native_model_replays": len(s["records"]), "unique_episode_ids": len(ids),
            "reconstructed_cases": 2, "original_rubric_checks": len(read(HERE/"cases/baseline/AS-002/tests/rubric.json")["criteria"]),
            "source_projection": read(HERE/"quality/registered.json")["binding"]["sources"], "result_and_receipt_reproduction": True}


def verify(archive):
    with TemporaryDirectory(prefix="consortium-close-") as tmp, ZipFile(archive) as z:
        names = z.namelist()
        assert len(set(names)) == len(names)
        assert all(not PurePosixPath(n).is_absolute() and not any(p.startswith(".") for p in PurePosixPath(n).parts) for n in names)
        z.extractall(tmp)
        run = subprocess.run([sys.executable, "-B", str(Path(tmp)/STUDY/"handoff.py"), "check-tree"], cwd=tmp, capture_output=True, text=True)
        if run.returncode:
            raise RuntimeError(run.stderr)
        return dict(json.loads(run.stdout), archive=archive.name, archive_sha256=sha256(archive.read_bytes()).hexdigest())


def package(final, output):
    results = summary()
    if final and not results["registered_results_complete"]:
        raise ValueError("The registered five-cell observations are pending.")
    files = collect(results)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        archive = Path(tmp)/output.name
        with ZipFile(archive, "w") as z:
            for k, b in sorted(files.items()):
                f = ZipInfo(k, (2026, 1, 1, 0, 0, 0))
                f.create_system = 3
                f.external_attr = (0o100755 if k.endswith(".sh") or PurePosixPath(k).name == "proc" else 0o100644) << 16
                z.writestr(f, b, compress_type=ZIP_DEFLATED, compresslevel=3)
        receipt = verify(archive)
        if final:
            for filename in ("RESULTS.md", "RESULTS.json"):
                stage = Path(tmp)/filename
                stage.write_bytes(files[f"{STUDY}/{filename}"])
                os.replace(stage, HERE/filename)
            os.replace(archive, output)
            output.with_suffix(".zip.sha256").write_text(receipt["archive_sha256"] + "  " + output.name + "\n")
            output.with_suffix(".verification.json").write_bytes(content(receipt))
        return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preview", "build", "status", "verify", "check-tree"))
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    dest = args.archive.resolve()
    if args.action == "check-tree":
        out = check_tree()
    elif args.action == "status":
        out = {k:v for k,v in summary().items() if k not in {"records", "changed_field","field_level_public_lineage"}}
    elif args.action == "verify":
        h, n = dest.with_suffix(".zip.sha256").read_text().strip().split("  ", 1)
        assert dest.name == n and sha256(dest.read_bytes()).hexdigest() == h
        out = verify(dest)
    elif args.action == "build":
        out = package(True, dest)
    else:
        with TemporaryDirectory() as preview:
            out = package(False, Path(preview)/"test-consortium.zip")
    print(json.dumps(out, indent=2))
