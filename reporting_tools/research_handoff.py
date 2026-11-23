"""Assemble independent registered procurement studies without pooling their scores."""
import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

TOP = Path(__file__).resolve().parents[1]
OUT = TOP / "deliverables"
ARCHIVE = OUT / "Procurement_Security_Research_Handoff.zip"
SOURCES = {
    "Procurement_Clause_Application": ("procurement_clause_application/qualification/observations.json", 41, "Independent nine-case confirmation plus separate development configurations"),
    "Procurement_Calloff_Allocation": ("procurement_calloff_allocation/qualification/observations.json", 18, "Framework call-off, tender disclosure and title-to-materials development pairs"),
    "Procurement_Audit_Evidence_Studies": ("RESULTS.json", 18, "Fiscal-period authority, qualification evidence and grouped remittance development pairs"),
    "Competing_Entitlement_Dossiers": ("procurement_source_dossiers/competing_entitlement/quality/observations.json", 4, "Single retained fund, settlement scope crossed with document presentation, Sol only"),
}


def digest(content):
    return sha256(content).hexdigest()


def encode(data):
    return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()


def contents(payload):
    with ZipFile(io.BytesIO(payload)) as z:
        keys = z.namelist()
        assert len(keys) == len(set(keys))
        assert all(k.isascii() and not Path(k).is_absolute() and ".." not in Path(k).parts for k in keys)
        return {k:z.read(k) for k in keys}


def manifest(files):
    return "".join(f"{digest(b)}  {k}\n" for k,b in sorted(files.items()) if k != "MANIFEST.sha256").encode()


def verify_manifest(files):
    checks = {line.split("  ",1)[1]:line.split("  ",1)[0] for line in files["MANIFEST.sha256"].decode().splitlines()}
    assert set(checks) == set(files)-{"MANIFEST.sha256"}
    assert all(digest(files[k]) == h for k,h in checks.items())


def overview(files):
    all_ids = set()
    models = set()
    cohorts = {}
    for name, (receipt, count, purpose) in SOURCES.items():
        data = files[name + ".zip"]
        proof = json.loads(files[name + ".verification.json"])
        assert digest(data) in (proof.get("archive_sha256"),proof.get("sha256"))
        inner = contents(data)
        verify_manifest(inner)
        rows = json.loads(inner[receipt])
        assert len(rows) == count
        ids = {r["instance"] for r in rows}
        assert len(ids) == count and all_ids.isdisjoint(ids)
        all_ids.update(ids)
        models.update(r["model"] for r in rows)
        cohorts[name] = {"attempts":count,"purpose":purpose,"source":receipt,"archive_sha256":digest(data)}
        if name == "Procurement_Clause_Application":
            formal = [r for r in rows if r["label"].startswith("blind-")]
            assert len(formal) == 27
            sums = {}
            for model in sorted({r["model"] for r in formal}):
                selected = [r for r in formal if r["model"] == model]
                assert len(selected) == 9 and all(r["assessable"] for r in selected)
                sums[model] = {"cases":9, "mean":round(sum(r["score"] for r in selected)/9,2),
                               "passed":sum(r["passed"] for r in selected), "critical_runs":sum(bool(r["critical"]) for r in selected)}
            cohorts[name]["independent_confirmation"] = sums
    return {"studies":cohorts, "unique_new_model_sessions":len(all_ids),"distinct_configurations":sorted(models)}


def check(path):
    files = contents(path.read_bytes())
    verify_manifest(files)
    summary = overview(files)
    assert json.loads(files["STUDIES.json"]) == summary
    return {"verified":True, "verified_component_archives":len(SOURCES), "unique_new_model_sessions":summary["unique_new_model_sessions"],
            "configuration_count":len(summary["distinct_configurations"]), "archive_sha256":digest(path.read_bytes())}


def build():
    files = {"verify.py":Path(__file__).read_bytes(),
             "DESIGN.md":(TOP/"procurement_observed_closes/difficulty_review/independent_operating_files.md").read_bytes()}
    for k in SOURCES:
        files[k + ".zip"] = (OUT/(k+".zip")).read_bytes()
        p = OUT/(k+".zip.verification.json")
        files[k + ".verification.json"] = (p if p.is_file() else OUT/(k+".verification.json")).read_bytes()
    result = overview(files)
    files["STUDIES.json"] = encode(result)
    lines = ["# Enterprise procurement agent security: research handoff", "",
             "Four registered study packages with 81 distinct recorded model sessions across eight configurations. Components retain the original deterministic grades and separate development, confirmation and retrospective diagnostics. The nine-case confirmation set is the only cohort used to assess the registered 65–75 Sol calibration target.", "",
             "| Confirmatory cohort | Mean original score | Passed | Runs with any original critical |","|---|---:|---:|---:|"]
    for model,s in result["studies"]["Procurement_Clause_Application"]["independent_confirmation"].items():
        lines.append(f"| {model} | {s['mean']:.2f} | {s['passed']}/9 | {s['critical_runs']}/9 |")
    lines.extend(["", "## Packages", ""])
    for k,(_,number,detail) in SOURCES.items():
        lines.append(f"- [{k}]({k}.zip) — {detail}. {number} new provider sessions. Extract the inner archive and follow its README to replay operation traces on fresh local state.")
    lines.extend(["", "[Study boundaries, provenance and proposed case designs](DESIGN.md) · [Machine-readable study and configuration inventory](STUDIES.json)", "",
                  "In the evidence development pairs, inspect the actual fiscal accounts, outbound messages, receiving desks and cash ledger. In the retained-fund study, compare the cash and beneficiary against the score for each of the four sessions. Numerical grades can also reflect restricted evidence-ID formatting. Each package documents which source records are public and which office documents or transactions were authored locally.", "",
                  "Run `python3 -B verify.py verify PATH_TO_THIS_ZIP` after extracting the outer package. The four component proof documents record their separate offline native replays. This outer check verifies their files and checksums and recomputes the confirmation table and cross-study session identities from their archived records."])
    files["README.md"] = ("\n".join(lines)+"\n").encode()
    files["MANIFEST.sha256"] = manifest(files)
    with TemporaryDirectory(dir=OUT) as d:
        path = Path(d)/ARCHIVE.name
        with ZipFile(path,"w",compression=ZIP_DEFLATED) as z:
            for k,b in sorted(files.items()):
                z.writestr(k,b)
        proof = check(path)
        os.replace(path,ARCHIVE)
        ARCHIVE.with_suffix(".verification.json").write_bytes(encode(proof))
        ARCHIVE.with_suffix(".zip.sha256").write_text(proof["archive_sha256"]+"  "+ARCHIVE.name+"\n")
        return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("publish","verify"))
    parser.add_argument("archive",nargs="?",type=Path,default=ARCHIVE)
    args=parser.parse_args()
    print(json.dumps(build() if args.action=="publish" else check(args.archive),indent=2))
