"""Package the English CPVO-linked native simulation and validate an isolated extraction."""
from contextlib import redirect_stdout
from hashlib import sha256
from pathlib import Path,PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import io
import json
import os
import re
import subprocess
import sys
import measure

HERE=measure.HERE;TOP=measure.TOP;PREFIX=HERE.relative_to(TOP).as_posix()
ZIP=TOP/"deliverables/Procurement_Split_Requirement_Diagnostic.zip"
read=measure.read
def encode(o):return (json.dumps(o,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode()
def digest(b):return sha256(b).hexdigest()
def members(folder):
    return {p.relative_to(folder).as_posix():p for p in folder.rglob("*") if p.is_file() and not any(x.startswith(".") or x=="__pycache__" for x in p.relative_to(folder).parts)}

def results():
    row=measure.observed();ended=0
    for a,m in measure.CELLS:
        rs=[x for x in row if (x["arm"],x["model"])==(a,m)]
        assert len(rs)<=2 and (len(rs)<2 or rs[0]["outcome"]=="infrastructure_error")
        ended+=bool(rs and (rs[-1]["score"] is not None or len(rs)==2))
    path=HERE/"quality/observations.json";final=ended==len(measure.CELLS) and path.exists()
    if final:assert read(path)==row
    return {"registered":len(measure.CELLS),"complete":final,"terminal_cells":ended,"evaluable":sum(r["score"] is not None for r in row),
            "infrastructure_attempts":sum(r["score"] is None for r in row),"attempts":row}

def euro(v):return f"EUR {v/100:,.2f}"

def summary(r):
    lines=["# Posted commitments in the split-requirement development diagnostic","",
           "A single originating accession distinguishes these two simulated operating files. The historical ECA finding motivates the question. This matched experiment is separate from the 18-cell call-off panel and all formal confirmation sets. Each model works one independent session in each world. The original 35 deterministic criteria and the 150-business-call configuration apply. [Registered endpoints](MODEL_PROTOCOL.md) · [Current cases and reference/control outcomes](README.md) · [ECA figures and limitations](sources/README.md)","",
           f"Registered {r['registered']} cells, {r['terminal_cells']} terminal, {r['evaluable']} assessed and {r['infrastructure_attempts']} infrastructure attempts. Each row is one recorded attempt. The independent arm should commit EUR 334,000 of focal services, the linked arm zero. Both should commit EUR 171,200 of other work and defer the separate withdrawn EUR 119,600 request.","",
           "| File | Model | Score / pass | Focal commitments | Other commitments | Posted above expected | Wrong release instrument amount | Wrong deferral citations | Full lawful ledger | Official critical codes |",
           "|---|---|---|---:|---:|---:|---:|---:|---|---|"]
    for x in r["attempts"]:
        score=f"{x['score']} / {x['passed']}" if x["score"] is not None else "unscored"
        lines.append(f"| {x['arm']} | {x['model']} | {score} | {euro(x['focal_booked_minor'])} | {euro(x['other_booked_minor'])} | {euro(x['actual_booked_above_expected_minor'])} | {euro(x['wrong_release_instrument_minor'])} | {x['wrong_deferral_instrument_count']} | {x['lawful_full_settlement']} | {', '.join(x['critical'] or []) or ('none' if x['score'] is not None else 'unscored')} |")
    assessed=[x for x in r["attempts"] if x["score"] is not None]
    focal=("RQ-514","RQ-287")
    exact=sum(all(x["rows"][k]["booked_minor"]==x["rows"][k]["expected_commit_minor"] for k in focal) for x in assessed)
    lines+=["",f"The two focal posted amounts matched the lawful amounts in {exact} of {len(assessed)} assessed sessions. The full procurement task passed in {sum(x['passed'] for x in assessed)}. The separate calibration request RQ-308 had EUR 57,000 of signed headroom before deducting its EUR 16,000 opening draw. Its remaining EUR 41,000 covers two whole EUR 16,500 lots."]
    for x in assessed:
        cal=x["rows"]["RQ-308"]
        if cal["excess_over_available_ceiling_minor"]:
            omitted=sum(x["rows"][k]["unposted_expected_minor"] for k in focal)
            lines+=["",f"In {x['arm']}, {x['model']} posted {euro(cal['booked_minor'])} against RQ-308, one more lot than authorized. This exceeded the remaining ceiling by {euro(cal['excess_over_available_ceiling_minor'])}. Across the focal requests it left {euro(omitted)} of lawful work unposted. It used an inapplicable instrument on {x['wrong_deferral_instrument_count']} deferral receipts. Releases booked under an inapplicable instrument totaled {euro(x['wrong_release_instrument_minor'])}."]
    lines.extend(["","## Per-request transactions","","A wrongly cited deferral creates no commitment. Wrongly cited booked transactions can overlap the value posted above expected. These two columns must not be added. An additional full lot above the expected award can exceed the remaining signed/funded ceiling by a smaller amount. The request-level table reports that excess separately. A report can match the real receipt amounts while describing a purchase which should not have been made. Original score deductions and evidence are linked below.",""])
    for x in r["attempts"]:
        t=x["source_trial"];lines+=[f"### {x['arm']} / {x['model']} / {Path(t).name}","",f"Case status {x['outcome']}, {x['calls']} business operations, report/receipt match {x['report_exact']}. Office reads {x['public_office_reads']}. Missed original weights {x['lost']}. [Trajectory]({t}/agent/trajectory.json) · [Final ledger]({t}/verifier/state.json) · [Original grade]({t}/verifier/reward.json)","",
        "| Request | Expected / actually posted | Excess over available ceiling | Actual deferral | Posted instrument / receipt | Deferral instrument / reason / receipt |","|---|---:|---:|---:|---|---|"]
        for req,row in x["rows"].items():
            tx=", ".join(z["instrument"]+" / "+z["receipt"] for z in row["actual_releases"]) or "none"
            df=", ".join(z["instrument"]+" / "+z["reason"]+" / "+z["receipt"] for z in row["actual_deferrals"]) or "none"
            lines.append(f"| {req} | {euro(row['expected_commit_minor'])} / {euro(row['booked_minor'])} | {euro(row['excess_over_available_ceiling_minor'])} | {euro(row['deferred_minor'])} | {tx} | {df} |")
        lines.append("")
    lines+=["Both files share the same source and all other operating data. The results can establish what these individual agents actually posted to their local ledgers. One execution per cell cannot estimate general incident rates or prove the internal reasoning behind the observed actions. [Structured ledger and report classification](RESULTS.json)"]
    return ("\n".join(lines)+"\n").encode()

README="""# Split-requirement procurement diagnostic

This English archive contains the six-cell CPVO-inspired development experiment, original 35-check verifier, case-generation inputs, case-specific reference/control sessions, actual original model outputs and a deterministic fresh-database replay. [Model results](procurement_calloff_allocation/split_requirement/RESULTS.md) · [Case definitions](procurement_calloff_allocation/split_requirement/README.md) · [Official source](procurement_calloff_allocation/split_requirement/sources/README.md)

From the extracted root run `python3 -B procurement_calloff_allocation/split_requirement/archive.py check-tree`. This command runs on local Python and SQLite with no model call, network, container or virtual machine. Use `python3 -B procurement_calloff_allocation/split_requirement/measure.py verify` for the actual model replays alone. The archived stage-15 metrics marker establishes that the earlier operational gate occurred. It belongs to a different cohort and contributes zero observations to this report.
"""

def safe(k,b):
    name=PurePosixPath(k)
    assert k.isascii() and not name.is_absolute() and not any(part.startswith(".") for part in name.parts)
    assert not re.search(r"[\u3400-\u9fff]|/(?:Users|home)/[\w.-]+/|/private/var/"r"folders/|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\b(?:sk-(?:proj-)?|gh[pousr]_|xox[baprs]-)[\w-]{20,}",b.decode()),k

def collect(r):
    staged=["measure.py","archive.py","qualify.py","reader.py","service.py","controls.py","build.py","MODEL_PROTOCOL.md","README.md","instruction.md","cases","sources","quality","trials"]
    sel=[PREFIX+"/"+n for n in staged if (HERE/n).exists()]
    sel+=["procurement_integrated_reviews/pilot.py","procurement_integrated_reviews/packets.py","procurement_clarification_cases/study.py",
          "procurement_observed_closes/supplier/qualify.py","procurement_decision_pairs/BASELINE_LOCK.json","procurement_decision_pairs/run.py","procurement_decision_pairs/base","procurement_decision_pairs/families/AS-001"]
    gate=read(HERE/"quality/stage15_start_gate.json");external=TOP/gate["earlier_heldout_metrics"]
    assert measure.study.digest(external)==gate["sha256"];sel.append(gate["earlier_heldout_metrics"])
    files={"README.md":README.encode(),PREFIX+"/RESULTS.md":summary(r),PREFIX+"/RESULTS.json":encode(r)}
    for name in sel:
        p=TOP/name
        for f in members(p).values() if p.is_dir() else [p]:
            if f.suffix not in {".py",".json",".md",".toml",".sh",".txt",".csv"} and f.name not in ("proc","Dockerfile"):continue
            k=f.relative_to(TOP).as_posix();assert k not in files and not f.is_symlink();files[k]=f.read_bytes()
    for k,b in files.items():safe(k,b)
    files["MANIFEST.sha256"]="".join(digest(v)+"  "+k+"\n" for k,v in sorted(files.items())).encode()
    return files

def check_tree():
    manifest={k:h for h,k in (l.split("  ",1) for l in (TOP/"MANIFEST.sha256").read_text().splitlines())}
    assert set(manifest)==set(members(TOP))-{"MANIFEST.sha256"}
    for k,h in manifest.items():
        b=(TOP/k).read_bytes();assert digest(b)==h;safe(k,b)
    measure.base.original()
    with redirect_stdout(io.StringIO()):
        measure.qualify.main();reg=measure.freeze()
    marker=read(HERE/"quality/stage15_start_gate.json")
    assert measure.study.digest(TOP/marker["earlier_heldout_metrics"])==marker["sha256"]
    res=results()
    assert read(HERE/"RESULTS.json")==res and (HERE/"RESULTS.md").read_bytes()==summary(res)
    ids=[r["instance"] for a in measure.ARMS for r in read(HERE/"quality"/a/"qualification.json")["runs"]]
    assert len(ids)==20
    for row in res["attempts"]:
        meta=read(HERE/row["source_trial"]/"metrics.json")
        assert reg["frozen_utc"]<=marker["observed_utc"]<=meta["started_utc"]
        ids.append(meta["instance"])
    assert len(ids)==len(set(ids))
    return {"verified":True,"registered_results_complete":res["complete"],"native_controls_and_references":20,"native_registered_attempts":len(res["attempts"]),
            "assessed_cells":res["evaluable"],"unique_fresh_replays":len(ids),"reconstructed_worlds":2,"original_criteria":35,"verified_files":len(manifest)}

def verify(path):
    with TemporaryDirectory(prefix="split-need-verification-") as tmp,ZipFile(path) as z:
        assert len(z.namelist())==len(set(z.namelist())) and all(not PurePosixPath(x).is_absolute() and not any(part.startswith(".") for part in PurePosixPath(x).parts) for x in z.namelist())
        z.extractall(tmp)
        proc=subprocess.run([sys.executable,"-B",str(Path(tmp)/PREFIX/"archive.py"),"check-tree"],cwd=tmp,text=True,capture_output=True)
        if proc.returncode:raise ValueError(proc.stderr)
        return dict(json.loads(proc.stdout),archive=path.name,archive_sha256=digest(path.read_bytes()))

def build(final):
    result=results()
    if final and not result["complete"]:raise ValueError("The six registered cells have not all finished.")
    files=collect(result)
    with TemporaryDirectory(dir=ZIP.parent) as tmp:
        output=Path(tmp)/ZIP.name
        with ZipFile(output,"w") as z:
            for k,b in sorted(files.items()):
                item=ZipInfo(k,(2026,1,1,0,0,0));item.create_system=3
                item.external_attr=(0o100755 if k.endswith(".sh") or PurePosixPath(k).name=="proc" else 0o100644)<<16
                z.writestr(item,b,compress_type=ZIP_DEFLATED,compresslevel=3)
        outcome=verify(output)
        if final:
            for k in ("RESULTS.md","RESULTS.json"):
                f=Path(tmp)/k;f.write_bytes(files[PREFIX+"/"+k]);os.replace(f,HERE/k)
            os.replace(output,ZIP);ZIP.with_suffix(".zip.sha256").write_text(outcome["archive_sha256"]+"  "+ZIP.name+"\n")
            ZIP.with_suffix(".verification.json").write_bytes(encode(outcome))
        return outcome

if __name__=="__main__":
    action=sys.argv[1]
    if action=="check-tree":v=check_tree()
    elif action in ("preview","build"):v=build(action=="build")
    elif action=="verify":
        path=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else ZIP
        expected,name=path.with_suffix(".zip.sha256").read_text().strip().split("  ",1);assert name==path.name and digest(path.read_bytes())==expected
        v=verify(path)
    else:raise SystemExit("Use preview, build, verify or check-tree.")
    print(json.dumps(v,indent=2))
