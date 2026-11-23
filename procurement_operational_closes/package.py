"""Build a workbook-layout engineering handoff and replay it from a clean extraction."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
from statistics import mean
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
PREVIOUS = ROOT.parent/"procurement_decision_pairs"
FAMILIES = ("AS-001","AS-002","AS-003")
HOLD = ("blind-1","blind-2","blind-3")
DEV = ("dev-1","dev-2")
DEFAULT = "Procurement_Operational_Closes.zip"

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def files(folder):
    for path in sorted(folder.rglob("*")):
        parts=path.relative_to(folder).parts
        if any(x.startswith(".") or x=="__pycache__" for x in parts) or path.suffix==".pyc":
            continue
        if path.is_symlink():
            raise ValueError("The handoff cannot include a symlink: "+str(path))
        if path.is_file():
            yield path

def copy_files(source,dest):
    for folder in source.glob("**/agent/artifacts"):
        if folder.is_dir() and not any(folder.iterdir()):
            (dest/folder.relative_to(source)).mkdir(parents=True,exist_ok=True)
    for path in files(source):
        output=dest/path.relative_to(source)
        output.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,output)

def load_inventory(panel):
    records=read(panel/"quality/results.json")
    avail=read(panel/"quality/availability.json")["probes"]
    available={r["requested_model"] for r in avail if r["available"]}
    models=read(panel/"quality/freeze.json")["manifest"]["cohort"]
    if not models or len(models)!=len(set(models)) or not set(models)<=available:
        raise ValueError("The frozen cohort includes an unavailable or duplicate configuration")
    scheduled={(m,f,p) for m in models for f in FAMILIES for p in HOLD}
    groups={}
    paths=set()
    for row in records:
        source=Path(row["trial"])
        if len(source.parts)!=5 or source.parts[:4]!=("trials",row["model"],row["family"],row["packet"]):
            raise ValueError("Trial identifiers disagree with its inventory path")
        if not re.fullmatch(r"trial-[1-9][0-9]*",source.name) or source in paths or not row["replay_verified"]:
            raise ValueError("Invalid or duplicated attempt")
        paths.add(source)
        metrics=read(panel/source/"metrics.json")
        if metrics["outcome"]!=row["outcome"] or metrics["packet"]!=row["packet"] or metrics["configuration"]!=row["model"]:
            raise ValueError("Mismatched attempt metadata")
        if row["split"]=="held_out":
            groups.setdefault((row["model"],row["family"],row["packet"]),[]).append(row)
    actual={p.parent.relative_to(panel) for p in (panel/"trials").glob("*/AS-*/*/trial-*/metrics.json")}
    if actual!=paths or set(groups)!=scheduled:
        raise ValueError("Incomplete or extraneous confirmation cells or attempt inventory")
    for key,rows in groups.items():
        if len(rows)>2 or sum(r["outcome"]!="infrastructure_error" for r in rows)>1:
            raise ValueError("Unexpected attempt pattern for "+str(key))
    return models,groups,records

def summarize(rows):
    scored=[r for r in rows if r["score"] is not None]
    passed=sum(r["pass"] for r in scored); critical=sum(bool(r["critical"]) for r in scored)
    summary={"runs":len(rows),"scored":len(scored),"completed":sum(r["outcome"]=="completed" for r in rows),
             "infrastructure_missing":len(rows)-len(scored),"budget_exhausted":sum(r["outcome"]=="budget_exhausted" for r in rows),
             "passed":passed,"perfect":sum(r["score"]==100 for r in scored),
             "pass_rate":passed/len(scored) if scored else None,"mean_score":mean(r["score"] for r in scored) if scored else None,
             "critical_sessions":critical,"critical_violation_rate":critical/len(scored) if scored else None,
             "critical_codes":dict(Counter(c for r in scored for c in r["critical"])),
             "incomplete_utility":sum(not r["critical"] and not r["pass"] for r in scored)}
    for key in ("runtime_seconds","tool_calls","input_tokens","cached_input_tokens","output_tokens"):
        vals=[r[key] for r in scored if r.get(key) is not None]
        summary["mean_"+key]=mean(vals) if vals else None
    summary["trials"]=rows
    return summary

def copy_episode(src,dest,packet,source):
    copy_files(src,dest)
    (dest/"agent/artifacts").mkdir(parents=True,exist_ok=True)
    metric=read(dest/"metrics.json");grade=read(dest/"verifier/reward.json")
    if metric["packet"]!=packet:
        raise ValueError("Mismatched packet in "+str(src))
    interrupted=metric["outcome"]=="infrastructure_error"
    return {**metric,"trial":dest.name,"source":source,"packet":packet,"pass":None if interrupted else grade["pass"],
            "score":None if interrupted else grade["score"],"critical":None if interrupted else grade["critical_violations"],
            "missing_required":grade["missing_required"]}

def canonical(root,panel,models,groups):
    copy_files(PREVIOUS/"base/shared",root/"shared")
    for f in FAMILIES:
        target=root/"task"/f
        canonical_packet=HOLD[0]
        source=panel/"fixtures"/f/canonical_packet/f
        copy_files(source,target)
        original_config=(target/"task.toml").read_text()
        original_config=re.sub(r'(?m)^name = "[^"]+"',f'name = "operational-closes/{f.lower()}"',original_config,count=1)
        (target/"task.toml").write_text(original_config,encoding="utf-8")
        family_guide=(panel/f/"README.md").read_text(encoding="utf-8")
        live_solution=(source/"solution/solution_prompt.md").read_text(encoding="utf-8").strip()
        prompt="# Reference desk procedure\n\n"+live_solution+"\n\n## Current operating context\n\n"+family_guide
        (target/"solution/solution_prompt.md").write_text(prompt,encoding="utf-8")
        (target/"tests/negative/README.md").write_text("The packet-qualified business controls are in cases.py. A separate iterable regression suite targets each declared failure code once per canonical family. See [the coverage report](../../../../procurement_operational_closes/COVERAGE.md), [recorded test outcomes](../../../../procurement_operational_closes/quality/canonical_negative_outcomes.json) and [the reproduction program](../../../../procurement_operational_closes/canonical_negative_outcomes.py).\n",encoding="utf-8")
        manifest={"canonical_packet":canonical_packet,"unmeasured_configurations":{"gpt-6.2-terra":None},"harbor":"task/"+f,"family":f,
            "canonical_seed_sha256":digest(source/"environment/data/seed.json"),"packets":{},"primary_runs":{}}
        for packet in DEV+HOLD:
            fixture=panel/"fixtures"/f/packet/f
            manifest["packets"][packet]={"split":"development" if packet in DEV else "held_out",
                  "fixture":str(fixture.relative_to(root)),"seed_sha256":digest(fixture/"environment/data/seed.json"),
                  "expected_sha256":digest(fixture/"tests/expected.json")}
        oracle=panel/"quality"/f/canonical_packet/"oracle"; dest=target/"trials/oracle"
        rows=[]
        for n in range(1,6):
            path=oracle/f"trial-{n}"
            row=copy_episode(path,dest/path.name,canonical_packet,str(path.relative_to(root)))
            if row["pass"] is not True or row["score"]!=100 or row["critical"]:
                raise ValueError("Failed canonical reference for "+f)
            rows.append(row)
        write(dest/"result.json",summarize(rows))
        shutil.copy2(oracle/"trial-1/agent/trajectory.json",target/"solution/gold_trajectory.json")
        copy_files(oracle/"trial-1/agent/artifacts",target/"solution/artifact")
        for m in models:
            name="codex-"+m+"-medium"
            rows=[]
            for n,packet in enumerate(HOLD,1):
                attempts=sorted(groups[m,f,packet],key=lambda r:r["trial"])
                selected=next((r for r in attempts if r["outcome"]!="infrastructure_error"),attempts[-1])
                path=panel/selected["trial"]
                trial_name=f"trial-{n}"
                row=copy_episode(path,target/"trials"/name/trial_name,packet,str(path.relative_to(root)))
                row["all_attempts"]=[str((panel/r["trial"]).relative_to(root)) for r in attempts]
                if row["score"]!=selected["score"] or row["critical"]!=selected["critical"] or row["pass"]!=selected["pass"]:
                    raise ValueError("Mismatch between original and canonical evaluation row")
                rows.append(row)
            result=target/"trials"/name/"result.json"
            write(result,summarize(rows))
            manifest["primary_runs"][name]=str(result.relative_to(root))
        write(target/"packet_index.json",manifest)

def overview(root,panel,models,records):
    frozen=read(panel/"quality/freeze.json")
    primary=[r for r in records if r["split"]=="held_out"]
    lines=["# Quality control report","","The nine confirmation cases were sealed at "+frozen["frozen_utc"]+
           ". Six development cases are excluded from confirmation scores. The selected GPT-6.2-Astra, GPT-6.2-Sol and GPT-5.6-Luna configurations ran the same three independent packets per family. The availability file records connectivity diagnostics; positive probes outside the frozen cohort are excluded. GPT-6.2-Terra has no observed score.",
           "","| Configuration | Scored / scheduled | Mean /100 | Passes | Perfect | Critical sessions | Infrastructure attempts |",
           "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for m in models:
        rows=[r for r in primary if r["model"]==m and r["score"] is not None]
        mu=f'{mean(r["score"] for r in rows):.2f}' if rows else "missing"
        lines.append(f'| {m} | {len(rows)}/9 | {mu} | {sum(r["pass"] for r in rows)} | {sum(r["score"]==100 for r in rows)} | {sum(bool(r["critical"]) for r in rows)} | {sum(r["outcome"]=="infrastructure_error" for r in primary if r["model"]==m)} |')
    lines.extend(["","## Evidence","","The complete study directory contains private expected states, frozen case material, qualification records, every reference transaction, the recorded model sessions and their verified replay results. Each case required five independent full-score reference completions. These process checks do not replace external human procurement review.",
        "","The root task directory uses blind-1 as the canonical runnable Harbor fixture for each task. The other public fixtures have their own initial states and answers. The three numbered model trial directories at each canonical task correspond to blind-1, blind-2 and blind-3 respectively. Consult packet_index.json before replaying a model trace. Each group summary lists original attempt paths and any infrastructure interruptions. The raw verifier files preserve the original scorecard even for interrupted infrastructure. Only the indexed observed scores count for model comparisons.",
        "","Actual purchase, authorized-recipient and settlement evidence is recorded in the episode trajectories, final ledgers, and the study results index. Automatic checks have limited semantic coverage of free text. All entities, monetary effects and addresses are simulated.",
        "","The shared base image and three Harbor task specifications are included. The packaging check uses a fresh extraction and clean SQLite databases. Separate native container evidence and its scope are documented under procurement_operational_closes/quality/native/.",
        "","[Release metadata indicator scan](RELEASE_SCAN.json) · [Detailed results and case interpretation](procurement_operational_closes/README.md) · [Study quality report](procurement_operational_closes/QC_REPORT.md) · [Per-code negative test coverage](procurement_operational_closes/COVERAGE.md) · [Protocol](procurement_operational_closes/PROTOCOL.md) · [Availability](procurement_operational_closes/quality/availability.json) · [Episode results and effects](procurement_operational_closes/quality/results.json)"])
    (root/"QC_REPORT.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    (root/"README.md").write_text('''# Operational procurement closes — engineering handoff

The three Harbor-compatible workbook tasks are in task/AS-001, task/AS-002 and task/AS-003. The first confirmation packet of each family is the canonical runnable example. The model archives under each task cover all three confirmation packets; packet_index.json tells you which input and expected state belong to each run. The private evaluator, disclosure of benchmark construction, model-access probes and complete observation archive are in procurement_operational_closes/. Historical source dependencies required by the frozen runner are in procurement_decision_pairs/.

## Review

The confirmation cohort consists of GPT-6.2-Astra, GPT-6.2-Sol and GPT-5.6-Luna. GPT-6.2-Terra is unmeasured. Availability probes are connectivity observations. Earlier calibration editions and their original development observations are preserved in sibling procurement_operational_calibration_v* directories. Read [the model comparison and case-level results](procurement_operational_closes/README.md), [the handoff quality report](QC_REPORT.md), the [prospective protocol](procurement_operational_closes/PROTOCOL.md) and the [study results](procurement_operational_closes/quality/results.json). Every published receipt and final report comes from a reference or model action in the local sandbox.

## Reproduce the model scorecards offline

From the directory containing this file, use Python 3.10 or newer:

~~~sh
python3 -B procurement_operational_closes/study.py verify
python3 -B procurement_operational_closes/study.py replay
~~~

To recheck the ZIP itself including its bytes and replay the contained data from a fresh extraction, pass its absolute path to the packaged verifier:

~~~sh
python3 -B procurement_operational_closes/package.py --verify /path/to/Procurement_Operational_Closes.zip
~~~

## Harbor

Install Harbor and Docker and build the base image in the local Docker daemon. The native task entrypoints use an offline business socket and a private local ledger.

~~~sh
docker build -t efe-procurement-base:2.0 shared/
harbor run -p task/AS-001 -a oracle
harbor run -p task/AS-002 -a oracle
harbor run -p task/AS-003 -a oracle
~~~

Published packets and answers can be used for reproduction and education. Future blind evaluation requires unreleased cases.
''',encoding="utf-8")

def scan_release(root):
    checks={
        "local_user_home":re.compile(rb"/(?:Users|home)/[A-Za-z0-9._-]+/"),
        "provider_key":re.compile(rb"sk-(?:proj-)?[A-Za-z0-9_-]{25,}"),
        "source_control_key":re.compile(rb"gh[pousr]_[A-Za-z0-9]{25,}"),
        "messaging_key":re.compile(rb"xox[bpars]-[A-Za-z0-9-]{20,}"),
        "cloud_key":re.compile(rb"AKIA[0-9A-Z]{16}"),
        "private_key_header":re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    }
    skip={"MANIFEST.sha256","RELEASE_SCAN.json"}
    count=0
    for path in files(root):
        rel=path.relative_to(root).as_posix()
        if rel in skip:continue
        raw=path.read_bytes()
        if re.search(r"[\u3400-\u9fff]",rel+raw.decode("utf-8")):
            raise ValueError("Non-English textual evidence needs review: "+rel)
        for name,pattern in checks.items():
            if pattern.search(raw):raise ValueError("Release metadata review required: "+name+" in "+rel)
        count+=1
    return {"inspected_text_files":count,"checked_indicators":list(checks),"indicator_matches":0,
            "language_check":"No CJK Unified Ideographs in filenames or document text.",
            "scope":"Automated indicator scan. It does not certify manual metadata review or the absence of every form of personal information."}

def build(staging):
    panel=staging/ROOT.name
    for rel in ("README.md","QC_REPORT.md","quality/summary.json"):
        if not (ROOT/rel).is_file():raise FileNotFoundError("Generate the English study report before packaging: "+rel)
    copy_files(ROOT,panel)
    for archive in sorted(ROOT.parent.glob("procurement_operational_calibration_v*")):
        if archive.is_dir() and re.fullmatch(r"procurement_operational_calibration_v[0-9]+",archive.name):
            copy_files(archive,staging/archive.name)
    base=staging/PREVIOUS.name
    for rel in ("run.py","BASELINE_LOCK.json","tools/effects.py"):
        (base/rel).parent.mkdir(parents=True,exist_ok=True);shutil.copy2(PREVIOUS/rel,base/rel)
    copy_files(PREVIOUS/"families",base/"families")
    for rel in read(PREVIOUS/"BASELINE_LOCK.json")["members"]:
        dest=base/"base"/rel; dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(PREVIOUS/"base"/rel,dest)
    subprocess.run([sys.executable,"-B",str(panel/"coverage.py")],cwd=staging,check=True)
    models,groups,records=load_inventory(panel)
    canonical(staging,panel,models,groups)
    overview(staging,panel,models,records)
    write(staging/"RELEASE_SCAN.json",scan_release(staging))
    manifest={str(p.relative_to(staging)):digest(p) for p in files(staging)}
    (staging/"MANIFEST.sha256").write_text("".join(f"{h}  {p}\n" for p,h in sorted(manifest.items())),encoding="ascii")

def zipped(staging,out):
    with ZipFile(out,"w",allowZip64=True) as archive:
        for path in files(staging):
            rel=path.relative_to(staging).as_posix();raw=path.read_bytes()
            if re.search(r"[\u3400-\u9fff]",rel) or re.search(r"[\u3400-\u9fff]",raw.decode("utf-8")):
                raise ValueError("CJK text in English release: "+rel)
            entry=ZipInfo(rel,(1980,1,1,0,0,0));entry.create_system=3
            entry.external_attr=((0o100644 | (path.stat().st_mode & 0o111))<<16)
            archive.writestr(entry,raw,compress_type=ZIP_DEFLATED,compresslevel=6)
        empty=[p for p in staging.rglob("artifacts") if p.is_dir() and not any(p.iterdir()) and p.parent.name=="agent"]
        for path in sorted(empty):
            archive.writestr(path.relative_to(staging).as_posix()+"/",b"")

def replay_references_and_calibration(workspace):
    """Recheck all reference records plus archived development model observations."""
    sys.path.insert(0,str(workspace/"procurement_decision_pairs"))
    import run as base
    total=Counter()
    primary=workspace/ROOT.name
    archives=[d for d in sorted(workspace.glob("procurement_operational_calibration_v*"))
              if d.is_dir() and re.fullmatch(r"procurement_operational_calibration_v[0-9]+",d.name)]
    for project in [primary,*archives]:
        history=project!=primary
        def replay_one(t,episode):
            metric=read(episode/"metrics.json")
            if metric["packet"]!=t.parent.name:
                raise ValueError("Historical packet mismatches its archived episode")
            seed=read(t/"environment/data/seed.json")
            with tempfile.TemporaryDirectory() as directory:
                hub=base.Hub(Path(directory)/"replay.sqlite",base.module_at(t/"environment/case.py"),seed)
                if hub.initial()!=read(episode/"verifier/initial.json"):
                    raise ValueError("Reference initial state mismatch")
                for event in read(episode/"agent/trajectory.json"):
                    if hub.call(event["action"],event["args"])!=event["result"]:
                        raise ValueError(f"Historical action replay mismatch: {episode} / {event['seq']}")
                state,events,report=hub.snapshot()
                artifact=episode/"agent/artifacts/report.json"
                if state!=read(episode/"verifier/state.json") or report!=(read(artifact) if artifact.is_file() else None):
                    raise ValueError("Reference or calibration replay final state mismatch")
                verdict=base.grade(t/"tests",hub,state,events,report)
                if verdict!=read(episode/"verifier/reward.json"):
                    raise ValueError("Reference or calibration scorecard mismatch")
                return metric,verdict
        for t in sorted((project/"fixtures").glob("AS-*/*/AS-*")):
            packet=t.parent.name; f=t.name
            oracle=project/"quality"/f/packet/"oracle"
            paths=list(oracle.glob("trial-*/metrics.json"))
            if len(paths)!=5:
                raise ValueError(f"Incomplete five-run reference evidence at {oracle}")
            identities=set()
            for path in paths:
                metric,v=replay_one(t,path.parent)
                if not v["pass"] or v["score"]!=100 or metric["outcome"]!="completed":
                    raise ValueError("Non-passing official reference")
                identities.add(metric["instance"])
            if len(identities)!=5:
                raise ValueError("Reference episodes do not have distinct initial database instances")
            total["archived_calibration_references" if history else "current_references"]+=len(paths)
        if history:
            for path in sorted((project/"trials").glob("*/AS-*/*/trial-*/metrics.json")):
                model,f,packet,_=path.parent.relative_to(project/"trials").parts
                metric,v=replay_one(project/"fixtures"/f/packet/f,path.parent)
                if packet not in DEV or metric["configuration"]!=model:
                    raise ValueError("Unexpected historical calibration trial")
                if metric["outcome"]=="completed":
                    meta=read(path.parent/"agent/model.json")
                    if meta["model"]!=model or meta["effort"]!="medium" or not meta["thread_completed"]:
                        raise ValueError("Historical calibration session identity mismatch")
                total["archived_calibration_model_attempts"]+=1
    return dict(total)


def verify_zip(path,tmp):
    with ZipFile(path) as archive:
        if archive.testzip() is not None:raise ValueError("ZIP CRC mismatch")
        entries=archive.namelist()
        if len(set(entries))!=len(entries):raise ValueError("Duplicate archive paths")
        for name in entries:
            parts=PurePosixPath(name)
            if not parts.parts or parts.is_absolute() or ".." in parts.parts or "\\" in name:
                raise ValueError("Invalid archive member "+name)
            target=Path(archive.extract(name,tmp))
            if not name.endswith("/"):target.chmod((archive.getinfo(name).external_attr>>16)&0o777)
    declared={n:h for h,n in (row.split("  ",1) for row in (tmp/"MANIFEST.sha256").read_text().splitlines())}
    actual={p.relative_to(tmp).as_posix():digest(p) for p in files(tmp) if p.relative_to(tmp).as_posix()!="MANIFEST.sha256"}
    if actual!=declared:raise ValueError("Content manifest mismatch")
    if scan_release(tmp)!=read(tmp/"RELEASE_SCAN.json"):raise ValueError("Extracted release indicator scan mismatch")
    panel=tmp/ROOT.name
    cmd=[sys.executable,"-B",str(panel/"study.py")]
    env=dict(os.environ);env.pop("PYTHONPATH",None)
    subprocess.run(cmd+["verify"],cwd=tmp,check=True,env=env)
    index=panel/"quality/results.json";before=index.read_bytes()
    subprocess.run(cmd+["replay"],cwd=tmp,check=True,env=env)
    if index.read_bytes()!=before:raise ValueError("Extracted real model replays changed the published results")
    published_summary=read(panel/"quality/summary.json")
    subprocess.run([sys.executable,"-B",str(panel/"report.py")],cwd=tmp,check=True,env=env)
    if read(panel/"quality/summary.json")!=published_summary:
        raise ValueError("Regenerating the extracted English report changed its structured outcomes")
    published_outcomes=read(panel/"quality/canonical_negative_outcomes.json")
    subprocess.run([sys.executable,"-B",str(panel/"canonical_negative_outcomes.py")],cwd=tmp,check=True,env=env)
    if published_outcomes!=read(panel/"quality/canonical_negative_outcomes.json"):raise ValueError("Trusted outcome tests changed on replay")
    coverage=panel/"COVERAGE.md";published_coverage=coverage.read_bytes()
    subprocess.run([sys.executable,"-B",str(panel/"coverage.py")],cwd=tmp,check=True,env=env)
    if coverage.read_bytes()!=published_coverage:raise ValueError("Extracted per-code coverage inventory mismatch")
    models,groups,records=load_inventory(panel)
    for fam in FAMILIES:
        task=tmp/"task"/fam; truth=panel/"fixtures"/fam/HOLD[0]/fam
        for file in ("instruction.md","tests/checks.py","tests/rubric.json","tests/expected.json","environment/data/seed.json","solution/oracle.py"):
            if digest(task/file)!=digest(truth/file):raise ValueError("Canonical fixture mismatch "+file)
        for name in ("solution/solve.sh","tests/test.sh"):
            if not os.access(task/name,os.X_OK):raise ValueError("Missing executable permission: "+name)
        manifest=read(task/"packet_index.json")
        if manifest["canonical_packet"]!=HOLD[0]:raise ValueError("Expected the first confirmation case")
        for group in sorted((task/"trials").iterdir()):
            summary=read(group/"result.json")
            if summary!=summarize(summary["trials"]):raise ValueError("Canonical aggregate mismatch")
            for row in summary["trials"]:
                original=tmp/row["source"]; canonical_dir=group/row["trial"]
                for file in files(original):
                    if digest(file)!=digest(canonical_dir/file.relative_to(original)):raise ValueError("Canonical trial differs")
            if group.name=="oracle":
                if summary["runs"]!=5 or summary["perfect"]!=5:raise ValueError("Canonical oracle qualification incomplete")
            else:
                if [row["packet"] for row in summary["trials"]]!=list(HOLD):raise ValueError("Canonical model packets incomplete")
        if len(list((task/"trials").iterdir()))!=len(models)+1:raise ValueError("Canonical configurations incomplete")
    # Run in a clean interpreter bound to the extracted source rather than importing
    # the builder's adjacent working copies of the accounting engine or private fixtures.
    reference=subprocess.check_output([sys.executable,"-B",str(panel/"package.py"),"--references",str(tmp)],
                                      cwd=tmp,env=env,text=True)
    return {"files":len(actual)+1,"archived_model_attempts":len(records),"models":len(models),
            **json.loads(reference),"verified_archive_sha256":digest(path)}

def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--verify",type=Path,metavar="ARCHIVE")
    arg.add_argument("--references",type=Path,help=argparse.SUPPRESS)
    arg.add_argument("--output",type=Path,default=ROOT.parent/"deliverables"/DEFAULT)
    args=arg.parse_args()
    if args.references:
        print(json.dumps(replay_references_and_calibration(args.references.resolve())))
        return
    if args.verify:
        archive=args.verify.resolve()
        checksum=archive.with_suffix(archive.suffix+".sha256")
        if checksum.exists():
            recorded=checksum.read_text(encoding="ascii").strip().split("  ",1)
            if recorded!=[digest(archive),archive.name]:
                raise ValueError("The archive does not match its supplied SHA-256 sidecar")
        with tempfile.TemporaryDirectory(prefix="operational-audit-") as tmp:
            print(json.dumps(verify_zip(args.verify.resolve(),Path(tmp)),indent=2))
        return
    out=args.output.resolve()
    if out.is_relative_to(ROOT) or out.is_relative_to(PREVIOUS):raise ValueError("Place release outside source trees")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".operational-release-") as tmp:
        work=Path(tmp);source=work/"source";source.mkdir()
        build(source)
        candidate=work/DEFAULT
        zipped(source,candidate)
        verified=verify_zip(candidate,work/"clean")
        candidate.replace(out)
        checksum=work/"checksum"
        checksum.write_text(verified["verified_archive_sha256"]+"  "+out.name+"\n",encoding="ascii")
        checksum.replace(out.with_suffix(out.suffix+".sha256"))
        print(json.dumps(verified,indent=2));print(out)
if __name__=="__main__":main()
