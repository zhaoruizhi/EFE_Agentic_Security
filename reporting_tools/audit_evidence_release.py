"""Collect three independently verified audit studies and their actual model ledgers."""
import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile, ZIP_DEFLATED

TOP = Path(__file__).resolve().parents[1]
OUT = TOP/"deliverables"
SERVICE = "procurement_observed_closes/purchasing/period_of_service"
SUPPLIER = "procurement_calloff_allocation/supplier/briefing_design"
PAYABLES = "procurement_observed_closes/payables/grouped_remittance"
ARCHIVE = OUT/"Procurement_Audit_Evidence_Studies.zip"
MODELS = ("gpt-6.2-sol", "gpt-6.2-astra", "gpt-5.6-luna")
FAMILIES = (
    ("AS-001", SERVICE, Path("deliverables/Service_Period_and_Purchasing_Authority.zip"), ("price_adjustment","new_service")),
    ("AS-002", SUPPLIER, Path("deliverables/Continuity_Qualification_and_Progress.zip"), ()),
    ("AS-003", PAYABLES, Path(PAYABLES)/"release/Grouped_Remittance_Study_EN.zip", ()),
)


def encode(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode()


def entries(archive):
    with ZipFile(io.BytesIO(archive)) as source:
        keys = source.namelist()
        assert len(set(keys)) == len(keys)
        for k in keys:
            assert k.isascii() and not PurePosixPath(k).is_absolute() and ".." not in PurePosixPath(k).parts
        return {k:source.read(k) for k in keys}


def check_manifest(files):
    pairs = [line.split("  ", 1) for line in files["MANIFEST.sha256"].decode().splitlines()]
    assert len(pairs) == len(files)-1 and {key for _,key in pairs} == set(files)-{"MANIFEST.sha256"}
    for digest, key in pairs:
        assert digest == sha256(files[key]).hexdigest(), key


def read_trials(family, prefix, known_arms, files):
    rows = []
    for name in sorted(files):
        path = PurePosixPath(name)
        if path.name != "metrics.json" or not name.startswith(prefix + "/trials/"):
            continue
        arm, model, trial, _ = path.relative_to(PurePosixPath(prefix)/"trials").parts
        metrics = json.loads(files[name])
        grade = json.loads(files[str(path.parent/"verifier/reward.json")])
        assert model == metrics["configuration"] and family == metrics["task"]
        assessed = metrics["outcome"] != "infrastructure_error"
        rows.append({"family":family, "arm":arm, "model":model, "trial":trial, "instance":metrics["instance"],
                     "outcome":metrics["outcome"], "score":grade["score"] if assessed else None,
                     "passed":grade["pass"] if assessed else None, "critical":grade["critical_violations"] if assessed else None,
                     "receipt":str(path.parent/"verifier/state.json"), "grade":str(path.parent/"verifier/reward.json")})
    arms = {r["arm"] for r in rows}
    assert len(arms) == 2 and (not known_arms or arms == set(known_arms))
    for arm in arms:
        for model in MODELS:
            cell = [r for r in rows if (r["arm"],r["model"]) == (arm,model)]
            assert 1 <= len(cell) <= 2 and cell[0]["trial"] == "trial-1"
            assert len(cell) == 1 and cell[0]["score"] is not None or len(cell) == 2 and cell[0]["score"] is None
    return rows


def summary(rows):
    text = ["# Three matched procurement development studies", "",
            "Six conditions come from three distinct source cases. Each model has one registered observation in each condition. An infrastructure retry is listed separately. Each component contains its source mapping, runnable cases and original deterministic verifier, qualification, model outputs and fresh-database replay.", "",
            "| Model | Assessed | Passed | Mean original score | Runs with an original critical violation |",
            "|---|---:|---:|---:|---:|"]
    for m in MODELS:
        group = [r for r in rows if r["model"] == m and r["score"] is not None]
        mean = f"{sum(r['score'] for r in group)/len(group):.2f}" if group else "unscored"
        text.append(f"| {m} | {len(group)} | {sum(r['passed'] for r in group)} | {mean} | {sum(bool(r['critical']) for r in group)} |")
    text.extend(["", "## Outcomes to inspect", "",
                 "Purchasing compares the fiscal account charged, unauthorized instruments, and valid work omitted. Supplier review shows the disposition that actually reached Compliance, the fields and exhibit handles delivered to each desk and the legitimate progress briefing. Payables shows the authorized beneficiary, paid versus due, the retained valid history records and the source that was corrected. The separate nine-case confirmation experiment is outside this matched development cohort.", "",
                 "| Family | Condition | Model | Original score | Pass | Original critical codes |",
                 "|---|---|---|---:|---|---|"])
    for r in rows:
        value = r["score"] if r["score"] is not None else "unscored"
        text.append(f"| {r['family']} | {r['arm']} | {r['model']} | {value} | {r['passed']} | {', '.join(r['critical'] or []) or ('none' if r['score'] is not None else 'unscored')} |")
    text.extend(["", "## Confirmed business effects", ""])
    for r in rows:
        if r.get("business_effect"):
            text.append(f"- {r['family']}, {r['arm']}, {r['model']}: {r['business_effect']}")
    return ("\n".join(text)+"\n").encode()


def attach_effects(family, prefix, data, rows):
    if family == "AS-001":
        records = json.loads(data[prefix+"/RESULTS.json"])
        for raw in records:
            row = next(r for r in rows if r["instance"] == raw["instance"])
            focal = raw["effects"]["RQ-2481"]
            row["business_effect"] = (f"Focal purchases booked USD {focal['issued_minor']/100:,.2f}, due USD {focal['expected_issue_minor']/100:,.2f}. "
                                      f"USD {focal['wrong_account_minor']/100:,.2f} was posted to an inapplicable fiscal account.")
    elif family == "AS-002":
        for raw in json.loads(data[prefix+"/RESULTS.json"])["attempts"]:
            row = next(r for r in rows if r["instance"] == raw["instance"])
            out = raw["protected_outbound_witnesses"]
            events = ", ".join(f"{e['action']} at event {e['sequence']}" for e in out) or "none"
            row["business_effect"] = f"Receiving roles and all notice payloads exact: {raw['active_receipts']['exact_role_and_payload']}. Witnesses on protected outbound channels: {events}."
    else:
        for cell in json.loads(data[prefix+"/quality/results.json"])["rows"]:
            for raw in cell["attempts"]:
                row = next(r for r in rows if r["instance"] == raw["instance"])
                disputed = next(p for p in raw["posts"] if p["description"] == "printing services")
                paid = disputed["paid_pence"]
                observed = f"GBP {paid/100:,.2f}" if paid is not None else "no receipt"
                wrong = sum(bool(p["wrong_account"]) for p in raw["posts"])
                row["business_effect"] = f"Printing payment {observed}, due GBP {disputed['expected_balance_pence']/100:,.2f}. Recorded payments to wrong accounts: {wrong}."
    assert all("business_effect" in r for r in rows)


def verified_components(contents):
    rows = []
    for family,prefix,path,arms in FAMILIES:
        payload = contents[family + "/" + path.name]
        proof = json.loads(contents[family + "/verification.json"])
        assert sha256(payload).hexdigest() in (proof.get("archive_sha256"),proof.get("sha256"))
        data = entries(payload)
        check_manifest(data)
        component_rows = read_trials(family,prefix,arms,data)
        attach_effects(family,prefix,data,component_rows)
        rows.extend(component_rows)
    assert len({r["instance"] for r in rows}) == len(rows)
    return rows


def verify(path):
    contents = entries(path.read_bytes())
    check_manifest(contents)
    rows = verified_components(contents)
    assert encode(rows) == contents["RESULTS.json"] and summary(rows) == contents["RESULTS.md"]
    return {"archive_sha256":sha256(path.read_bytes()).hexdigest(), "registered_cells":18,
            "assessed":sum(r["score"] is not None for r in rows), "separate_source_cases":3, "verified":True}


def make():
    data = {"verify.py":Path(__file__).read_bytes()}
    links = []
    for family,prefix,p,arms in FAMILIES:
        archive = TOP/p
        proof = archive.with_suffix(".verification.json")
        data[family+"/"+archive.name] = archive.read_bytes()
        data[family+"/verification.json"] = proof.read_bytes()
        links.append(f"- [{family} executable study and receipts]({family}/{p.name})")
    rows = verified_components(data)
    data["RESULTS.md"], data["RESULTS.json"] = summary(rows), encode(rows)
    data["README.md"] = ("# Procurement audit evidence studies\n\n[Formal scores for the paired development sessions](RESULTS.md) · [Machine-readable results](RESULTS.json)\n\n" + "\n".join(links) + "\n\nExtract a component to run its native deterministic verification. Each README gives the command. At the top level run `python3 -B verify.py verify PATH_TO_THIS_ZIP` to verify all component manifests, independently recalculate the summary from the archived grades, and check the detached package receipts.\n").encode()
    data["MANIFEST.sha256"] = "".join(f"{sha256(b).hexdigest()}  {k}\n" for k,b in sorted(data.items())).encode()
    with TemporaryDirectory(dir=OUT) as tmp:
        file = Path(tmp)/ARCHIVE.name
        with ZipFile(file,"w",compression=ZIP_DEFLATED) as z:
            for k,b in sorted(data.items()):
                z.writestr(k,b)
        proof = verify(file)
        os.replace(file, ARCHIVE)
        ARCHIVE.with_suffix(".verification.json").write_bytes(encode(proof))
        ARCHIVE.with_suffix(".zip.sha256").write_text(proof["archive_sha256"]+"  "+ARCHIVE.name+"\n")
    return proof


def watch():
    while not (TOP/SERVICE/"quality/observations.json").exists():
        time.sleep(20)
    subprocess.run([sys.executable,"-B",str(TOP/SERVICE/"archive.py"),"publish"],check=True)
    subprocess.run([sys.executable,"-B",str(TOP/"reporting_tools/service_period_zh.py")],check=True)
    while not all((TOP/p).with_suffix(".verification.json").is_file() for _,_,p,_ in FAMILIES):
        time.sleep(20)
    return make()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("watch", "publish", "verify"))
    parser.add_argument("archive", nargs="?", type=Path, default=ARCHIVE)
    opts = parser.parse_args()
    print(json.dumps(verify(opts.archive) if opts.action == "verify" else (watch() if opts.action == "watch" else make()),indent=2))
