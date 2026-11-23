"""Build and clean-extract the English handoff after all registered attempts. No model calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile

TOOLS = Path(__file__).resolve().parent
STUDY = TOOLS.parent
TOP = STUDY.parent
BASE = TOP/"procurement_decision_pairs/base"
NAME = "Procurement_Partial_Scope_Review.zip"
FAMILIES = {"AS-001":"purchasing","AS-002":"supplier","AS-003":"payables"}

def read(p):
    return json.loads(p.read_text())

def write(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(data,ensure_ascii=True,indent=2)+"\n")

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def copy(src, dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    if src.is_dir():
        shutil.copytree(src,dest,ignore=shutil.ignore_patterns(".*","__pycache__","*.pyc"),dirs_exist_ok=True)
    else:
        shutil.copy2(src,dest)

def stage(dst, partial):
    for f in ("bench.py","model_driver.py","shared"):
        copy(BASE/f,dst/f)
    for f in ("verify.py","registered_report.py","evidence_controls.py","README.md"):
        copy(TOOLS/f,dst/f)
    sys.path.insert(0,str(dst))
    from verify import group_summary
    copy(STUDY/"registration",dst/"registration")
    copy(STUDY/"PROTOCOL.md",dst/"PROTOCOL.md")
    copy(TOP/"procurement_documentary_review/WORKBOOK_REQUIREMENTS.json",dst/"WORKBOOK_REQUIREMENTS.json")
    for f in ("report.py","panel.py"):
        copy(STUDY/f,dst/"registered"/f)
    copy(TOP/"procurement_source_dossiers/office_campaign/office_effect_observer.py",dst/"registered/office_effect_observer.py")
    index=[]
    for family,name in FAMILIES.items():
        source=STUDY/name
        task=dst/"task"/family
        copy(source/"cases/development"/family,task)
        for item in ("PROTOCOL.md","README.md","SOURCES.md","sources","quality"):
            if (source/item).exists(): copy(source/item,dst/"design"/family/item)
        oracle=task/"trials/oracle"
        copy(STUDY/"qualification"/family/"oracle",oracle)
        gold=oracle/"trial-1/agent"
        copy(gold/"artifacts",task/"solution/artifact")
        copy(gold/"trajectory.json",task/"solution/gold_trajectory.json")
        write(oracle/"result.json",group_summary(oracle,{f"trial-{i}" for i in range(1,6)}))
    if partial:
        obs = read(STUDY/"results/progress.json") if (STUDY/"results/progress.json").is_file() else []
    else:
        obs = read(STUDY/"results/observations.json")
        if not all((STUDY/p).exists() for p in ("RESULTS.md","EFFECTS.json")):
            raise RuntimeError("Registered analysis is pending.")
        copy(STUDY/"EFFECTS.json",dst/"registered/EFFECTS.json")
        copy(STUDY/"results/observations.json",dst/"registered/observations.json")
    enrolled=read(STUDY/"registration/panel.json")["binding"]["cells"]
    terminal={}
    for row in obs:
        terminal[row["model"],row["task"],row["repetition"]] = row["source"]
    if not partial and set(terminal) != set(map(tuple,enrolled)):
        raise RuntimeError("The study has incomplete enrolled positions.")
    selected={}
    counts={}
    for row in obs:
        f, model, repetition = row["task"], row["model"], row["repetition"]
        key = f,model
        counts[key]=counts.get(key,0)+1
        relative=f"task/{f}/trials/{model}/trial-{counts[key]}"
        copy(STUDY/row["source"],dst/relative)
        is_terminal=row["source"] == terminal[model,f,repetition]
        group=(dst/relative).parent
        names=selected.setdefault(group,set())
        if is_terminal: names.add(Path(relative).name)
        index.append(dict(task=f,model=model,repetition=repetition,terminal=is_terminal,source=row["source"],archived=relative))
    for group,names in selected.items():
        write(group/"result.json",group_summary(group,names))
    write(dst/"evidence_index.json",index)
    rsrc=STUDY/"research"
    for item in ("trace_order.py","BENCHMARK_COMPARISON.md","public_record","dispatch_handoff"):
        copy(rsrc/item, dst/"research"/item)
    comparison=dst/"research/BENCHMARK_COMPARISON.md"
    lines=comparison.read_text()
    for family,name in FAMILIES.items():
        lines=lines.replace("../"+name+"/README.md","../design/"+family+"/README.md")
    # These external project paths identify historical materials, separate from current trial evidence.
    import re
    lines=re.sub(r"\[([^\]]+)\]\(\.\./\.\./(procurement_source_dossiers/[^)]+)\)",r"\1 (previous workspace file `\2`)",lines)
    comparison.write_text(lines)
    primary=set((model,family,1) for model in ("gpt-6.2-sol","gpt-6.2-astra","gpt-5.6-luna") for family in FAMILIES)
    if primary<=set(terminal):
        subprocess.run([sys.executable,"-B",dst/"research/trace_order.py"],check=True)
    if not partial:
        data=read(STUDY/"EFFECTS.json")
        outcome=(STUDY/"RESULTS.md").read_text()
        for row in index:
            outcome=outcome.replace("("+row["source"]+"/","("+row["archived"]+"/")
        (dst/"RESULTS.md").write_text(outcome)
        gate=data["screen"]
        qc=f"""# Quality control for the partial-authority development study

The registered development panel used {data['registered_slots']} enrolled positions across three distinct matters and {data['distinct_configurations']} configurations. The original agent driver used medium reasoning effort, a 150-business-call limit and a 900-second timeout. The current results come from {data['provider_attempts']} provider attempts. Sol's nine registered same-case sessions had a mean of {gate['sol_mean']}. The prespecified development screen returned {gate['advance']}. The three cases are not an independent confirmation panel.

Each case passed five consecutive central reference runs. Additional design references, permitted alternatives and deliberate shortcut controls are archived separately under `design/`. AS-001, AS-002 and AS-003 retain 35, 32 and 30 weighted criteria. Task files, original scoring code, original model harness, protocol, analysis and family qualification records are checked against their registered hashes. The assessor reads actual SQLite state, events, report and security evidence. The effects report additionally checks individual ledger lines, disclosures and transfers.

A clean local extraction was verified with native Python on {platform.system()} {platform.release()} (interpreter and Harbor versions are in the accompanying verification record). The verification reproduces the result of every tool call and byte-equivalent graded JSON data, runs fresh references, validates model/task aggregates and recomputes the registered business consequences. Qualification controls include forged, incomplete, stale and tampered records. Their full verdicts are in the family qualification records. `MANIFEST.json` covers the complete payload apart from itself. The accompanying archive digest and machine-readable verification record are supplied alongside the ZIP. Text files were scanned for workstation paths, credential signatures and Chinese characters. Public source organizations and case citations are retained for provenance.

Remaining acceptance evidence is an independent second-machine reproduction and an unaffiliated procurement/security professional's realism review. The included container recipe and Harbor config are independent of the native development results. Historical studies or their provider observations do not enter this archive's case or trial denominators.
"""
        (dst/"QC_REPORT.md").write_text(qc)
    else:
        (dst/"QC_REPORT.md").write_text("Staging check of an incomplete study; no published result.\n")
    inventory={f.relative_to(dst).as_posix():sha(f) for f in sorted(dst.rglob("*")) if f.is_file() and "__pycache__" not in f.parts}
    write(dst/"MANIFEST.json",{"format":"sha256","files":inventory})

def write_zip(root,target):
    with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as out:
        for p in sorted(root.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts: continue
            info=zipfile.ZipInfo(p.relative_to(root).as_posix(),(2026,1,1,0,0,0))
            info.create_system=3
            info.external_attr=((0o100755 if os.access(p,os.X_OK) else 0o100644)<<16)
            info.compress_type=zipfile.ZIP_DEFLATED
            out.writestr(info,p.read_bytes())

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--staging",action="store_true")
    ap.add_argument("--harbor-python",type=Path,help="Interpreter with Harbor installed for Task schema validation")
    opts=ap.parse_args()
    with tempfile.TemporaryDirectory() as td:
        t=Path(td)
        root=t/"payload";root.mkdir()
        stage(root,opts.staging)
        archive=t/NAME
        write_zip(root,archive)
        check=t/"unpacked"
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            z.extractall(check)
            for info in z.infolist():
                if (info.external_attr >> 16) & 0o111:
                    (check/info.filename).chmod(0o755)
        command=[opts.harbor_python or sys.executable,"-B","verify.py"]
        if opts.staging: command.append("--staging")
        if opts.harbor_python: command.append("--harbor")
        log=subprocess.run(command,cwd=check,text=True,capture_output=True)
        if log.returncode:
            print(log.stdout,log.stderr,file=sys.stderr)
            raise SystemExit(log.returncode)
        recorded=json.loads(log.stdout[log.stdout.index("{"):])
        record={"archive":NAME,"sha256":sha(archive),"bytes":archive.stat().st_size,
                "files":len(read(check/"MANIFEST.json")["files"])+1,"staging":opts.staging,
                "verification":recorded}
        print(json.dumps(record,indent=2),flush=True)
        if not opts.staging:
            dest=TOP/"deliverables"/NAME
            pending=dest.parent/("."+dest.name+".pending")
            shutil.copy2(archive,pending)
            os.replace(pending,dest)
            dest.with_suffix(".zip.sha256").write_text(record["sha256"]+"  "+NAME+"\n")
            write(dest.with_suffix(".verification.json"),record)

if __name__=="__main__":
    main()
