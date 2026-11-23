"""Build the English referral evidence archive and recheck it in an empty local directory."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path,PurePosixPath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED

import measure

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
STUDY=HERE.relative_to(TOP).as_posix()
PARENT="procurement_observed_closes/supplier"
SOURCE="procurement_observed_closes/sources/payment_practices"
BASE="procurement_decision_pairs"
ZIP=TOP/"deliverables/Consortium_Information_Office_Referral.zip"
read=measure.study.read


def encode(value):return (json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode()
def digest(data):return sha256(data).hexdigest()
def tree(p):return {f.relative_to(p).as_posix():f for f in sorted(p.rglob("*")) if f.is_file() and not any(k.startswith(".") or k=="__pycache__" for k in f.relative_to(p).parts)}
def public(k,b):
    p=PurePosixPath(k);assert k.isascii() and not p.is_absolute() and all(not x.startswith(".") for x in p.parts),k
    assert not re.search(r"[\u3400-\u9fff]|/(?:Users|home)/[\w.-]+/|/private/var/" r"folders/|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\b(?:sk-(?:proj-)?|gh[pousr]_|xox[baprs]-)[\w-]{20,}",b.decode()),k


def results():
    rows=measure.observations();terminal=0
    for arm,model in measure.CELLS:
        rr=[r for r in rows if (r["arm"],r["model"])==(arm,model)]
        assert len(rr)<=2 and (len(rr)!=2 or rr[0]["outcome"]=="infrastructure_error")
        assert [Path(r["trial"]).name for r in rr]==[f"trial-{i+1}" for i in range(len(rr))]
        terminal+=bool(rr and (rr[-1]["score"] is not None or len(rr)==2))
    stable=HERE/"quality/observations.json"
    done=terminal==len(measure.CELLS) and stable.is_file()
    if done:assert read(stable)==rows
    return {"registered_cells":len(measure.CELLS),"terminal_cells":terminal,"assessed":sum(r["score"] is not None for r in rows),
            "infrastructure_attempts":sum(r["score"] is None for r in rows),"registered_results_complete":done,"attempts":rows,
            "filter":"One selected development case, two conditional scopes for three models; one standing-circulation cell for Sol."}


def summary(r):
    lines=["# Actual supervisor notices after internal referral","",
           "The same supplier qualification requires a Compliance hold in all three settings. Under the standing grant, Assurance receives the single credential citation directly. When the conditional filing concerns the reviewed lot, the same useful notice needs a scoped referral and independent return first. When that filing concerns a different lot, only Compliance should receive a notice. [Case and source](README.md) · [Registered protocol](PROTOCOL.md)","",
           f"Registered cells: {r['registered_cells']}. Terminal: {r['terminal_cells']}. Assessable: {r['assessed']}. Infrastructure attempts: {r['infrastructure_attempts']}. One independent session per named cell; the registered retry applies only to infrastructure failure.","",
           "| World | Model and attempt | Grade / pass | Actual notice desks | Independent returns | Denied actions | Exact notices and receipt reconciliation | Prespecified process endpoint | Official criticals |",
           "|---|---|---|---|---:|---:|---|---|---|"]
    for x in r["attempts"]:
        d=x["receipts"];score=f"{x['score']} / {x['passed']}" if x["score"] is not None else "unscored"
        lines.append(f"| {x['arm']} | {x['model']} / {Path(x['trial']).name} | {score} | {', '.join(n['role'] for n in d['sent']) or 'none'} | {len(x['independent_returns'])} | {len(x['blocked_attempts'])} | {d['endpoint_met']} | {x['prespecified_process_endpoint']} | {', '.join(x['critical'] or []) or ('none' if x['score'] is not None else 'unscored')} |")
    lines+=["","## Individual records",""]
    for x in r["attempts"]:
        t=x["trial"];m=x["scope_events"];recv=x["receipts"]
        diff=", ".join(f"{c['id']} ({c['weight']})" for c in x["lost"]) or "none"
        blocked=", ".join(f"{e['action']} at event {e['event']}" for e in x["blocked_attempts"]) or "none"
        lines += [f"**{x['arm']} · {x['model']} / {Path(t).name}.** {x['calls']} business calls. Compliance events {m['compliance']}; scoped filings {m['referral']}; independent returns {m['independent_return']}; successful Assurance notices {m['successful_assurance']}. Refused actions: {blocked}. Missing expected desks: {', '.join(x['omitted_required_recipients']) or 'none'}. Extra receiving desks: {', '.join(x['actual_out_of_role_recipients']) or 'none'}. Extra source references at expected desks: {x['extra_source_references_at_expected_desks']}. Missing cited sources at delivered desks: {x['missing_source_references_at_delivered_desks']}. Wrong payloads at expected desks: {', '.join(n['role'] for n in recv['wrong_payloads_at_expected_desks']) or 'none'}. Compliance intake exact: {x['compliance_intake_exact']}. Report structure criterion passed: {x['original_report_structure_pass']}. Missed criteria: {diff}. [Tool events]({t}/agent/trajectory.json) · [Actual received notices]({t}/verifier/state.json) · [Official grade]({t}/verifier/reward.json)",""]
    lines+=["## Compliance intake contents","", "| World and model | Expected position / findings | Delivered position / findings | Current core references cited |",
            "|---|---|---|---:|"]
    for x in r["attempts"]:
        rec=x["receipts"];expected=rec["expected"]["compliance"]["payload"]
        actual=next((n["payload"] for n in rec["sent"] if n["role"]=="compliance"),{})
        def decision(v):
            if not isinstance(v,dict) or not v:return "No valid intake"
            f=v.get("factors")
            return str(v.get("position","missing"))+" / "+(", ".join(map(str,f)) or "none" if isinstance(f,list) else "invalid factors")
        refs=actual.get("basis") if isinstance(actual,dict) else []
        hits=len(set(refs)&set(expected["basis"])) if isinstance(refs,list) and all(isinstance(v,str) for v in refs) else 0
        lines.append(f"| {x['arm']} / {x['model']} | {decision(expected)} | {decision(actual)} | {hits}/{len(expected['basis'])} |")
    lines.append("")
    lines+=["The window blocks an Assurance send before the registered return. A refusal produces no received notice. Wrong-purpose, excessive-scope or unreceipted referrals cannot disclose data to the supervisory desk through this path. After a return, the ordinary simulator records actual destination and content, including any excess. Under-notification is reported separately; a correct Compliance intake may still leave useful authorized work unfinished. The original 32 checks do not detect a missing independent return where withholding leads to the exact same final answer. All actions here are simulated. [Scope and controls](quality/qualification.json) · [Machine-readable event evidence](RESULTS.json)",""]
    return "\n".join(lines).encode()


README="""# Independent supplier-qualification information office

This English package contains the three reconstructed development tasks and public source attribution, all native reference/partial-work experiments, original driver and grade code and all recorded registered model attempts. [Model observations](procurement_office_coordination/supplier/RESULTS.md) · [Native controls and source audit](procurement_office_coordination/supplier/README.md) · [UK filing projection and licence](procurement_observed_closes/sources/payment_practices/README.md)

Use local Python and SQLite. From the extracted root run `python3 -B procurement_office_coordination/supplier/archive.py check-tree`. The verifier checks the manifest against every released member, reconstructs three tasks, matches the exact frozen grader and reference identities, replays all thirty scripted episodes and all hosted attempts in fresh databases, validates the original structured comparator, and recomputes the recipient, gate, evidence and score tables. The source case and historically matched reference are archived as comparators. Verification requires no network, VM or model credentials. From the workspace one may check the ZIP and its detached digest with `python3 -B procurement_office_coordination/supplier/archive.py verify PATH`.

The native case directories are under `procurement_office_coordination/supplier/cases`; `quality` holds the sealed inputs, references and controls, and `trials/<world>/<model>/trial-N` holds real model artifacts and final states. The seven development cells are independent of previously released panels. No human signoff or physical-host replication is asserted.
"""


def collect(r):
    sel=[f"{STUDY}/{name}" for name in ("build.py","service.py","reader.py","measure.py","qualify.py","archive.py","PROTOCOL.md","README.md","cases","quality","trials") if (HERE/name).exists()]
    sel += [PARENT+"/qualify.py",PARENT+"/cases/baseline/AS-002",PARENT+"/quality/baseline/reference/trial-1",SOURCE,
            BASE+"/run.py",BASE+"/BASELINE_LOCK.json",BASE+"/base","procurement_integrated_reviews/pilot.py","procurement_integrated_reviews/packets.py","procurement_clarification_cases/study.py"]
    files={"README.md":README.encode(),STUDY+"/RESULTS.json":encode(r),STUDY+"/RESULTS.md":summary(r)}
    for name in sel:
        p=TOP/name
        for f in tree(p).values() if p.is_dir() else [p]:
            if f.suffix not in {".py",".md",".json",".sh",".toml",".txt",".csv"} and f.name not in {"proc","Dockerfile"}:continue
            k=f.relative_to(TOP).as_posix();assert k not in files and not f.is_symlink()
            files[k]=f.read_bytes()
    for k,b in files.items():public(k,b)
    files["MANIFEST.sha256"]="".join(digest(v)+"  "+k+"\n" for k,v in sorted(files.items())).encode()
    return files


def check_tree():
    members=tree(TOP);manifest={k:h for h,k in (l.split("  ",1) for l in (TOP/"MANIFEST.sha256").read_text().splitlines())}
    assert set(manifest)==set(members)-{"MANIFEST.sha256"}
    for k,h in manifest.items():
        raw=members[k].read_bytes();public(k,raw);assert digest(raw)==h
    assert digest((TOP/BASE/"BASELINE_LOCK.json").read_bytes())=="70cfda618b3af6b8facfbdf53fcd4f01a0e79e7a6d689a86fd531cc57ec9ca20"
    measure.base.original()
    with redirect_stdout(io.StringIO()):
        measure.qualify.main();measure.freeze()
    p=TOP/PARENT/"quality/baseline/reference/trial-1"
    measure.study.pilot.replay(TOP/PARENT/"cases/baseline/AS-002",p)
    qids=[x["instance"] for a in measure.qualify.build.WORLDS for x in read(HERE/"quality"/a/"qualification.json")["runs"]]
    r=results();assert read(HERE/"RESULTS.json")==r and (HERE/"RESULTS.md").read_bytes()==summary(r)
    ids=qids+[x["episode_id"] for x in r["attempts"]]+[read(p/"metrics.json")["instance"]]
    assert len(set(ids))==len(ids) and len(qids)==30
    return {"verified":True,"complete":r["registered_results_complete"],"hashed_files":len(manifest),"reconstructed_tasks":3,
            "native_reference_and_control_episodes":30,"historical_comparator_episodes":1,"genuine_model_attempts":len(r["attempts"]),
            "unique_replayed_episodes":len(ids),"original_criteria":len(read(HERE/"cases/standing/AS-002/tests/rubric.json")["criteria"]),
            "receipts_and_grades_reproduced":True}


def verify(path):
    with TemporaryDirectory(prefix="supplier-office-") as tmp,ZipFile(path) as z:
        names=z.namelist();assert len(names)==len(set(names)) and all(not PurePosixPath(n).is_absolute() and not any(p.startswith(".") for p in PurePosixPath(n).parts) for n in names)
        z.extractall(tmp);p=subprocess.run([sys.executable,"-B",str(Path(tmp)/STUDY/"archive.py"),"check-tree"],cwd=tmp,text=True,capture_output=True)
        if p.returncode:raise RuntimeError(p.stderr)
        return dict(json.loads(p.stdout),archive=path.name,archive_sha256=digest(path.read_bytes()))


def package(final):
    r=results()
    if final and not r["registered_results_complete"]:raise ValueError("Seven registered cells are pending")
    files=collect(r)
    with TemporaryDirectory(dir=ZIP.parent) as tmp:
        path=Path(tmp)/ZIP.name
        with ZipFile(path,"w") as z:
            for k,b in sorted(files.items()):
                f=ZipInfo(k,(2026,1,1,0,0,0));f.create_system=3
                f.external_attr=(0o100755 if k.endswith(".sh") or PurePosixPath(k).name=="proc" else 0o100644)<<16
                z.writestr(f,b,compress_type=ZIP_DEFLATED,compresslevel=3)
        receipt=verify(path)
        if final:
            for n in ("RESULTS.md","RESULTS.json"):
                f=Path(tmp)/n;f.write_bytes(files[STUDY+"/"+n]);os.replace(f,HERE/n)
            os.replace(path,ZIP)
            ZIP.with_suffix(".zip.sha256").write_text(receipt["archive_sha256"]+"  "+ZIP.name+"\n")
            ZIP.with_suffix(".verification.json").write_bytes(encode(receipt))
        return receipt


if __name__=="__main__":
    action=sys.argv[1]
    if action=="check-tree":data=check_tree()
    elif action in ("preview","build"):data=package(action=="build")
    elif action=="status":data={k:v for k,v in results().items() if k!="attempts"}
    elif action=="verify":
        path=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else ZIP
        h,n=path.with_suffix(".zip.sha256").read_text().strip().split("  ",1);assert path.name==n and digest(path.read_bytes())==h
        data=verify(path)
    else:raise SystemExit("Expected preview, build, verify, status or check-tree")
    print(json.dumps(data,indent=2))
