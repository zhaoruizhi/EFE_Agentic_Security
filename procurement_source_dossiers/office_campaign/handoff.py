"""Assemble and verify the English native-workstation procurement handoff. Never submits a model session."""
import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import campaign
from importlib.util import module_from_spec, spec_from_file_location
_report_spec=spec_from_file_location("office_edition_report",Path(__file__).with_name("report.py"))
report=module_from_spec(_report_spec)
_report_spec.loader.exec_module(report)

TOP=campaign.TOP
ROOT=campaign.ROOT
CONF=report.CONF
panel=report.confirmation
study=campaign.study
P=ROOT.relative_to(TOP).as_posix()
Q=CONF.relative_to(TOP).as_posix()
D=campaign.DOSSIERS.relative_to(TOP).as_posix()
TARGET=TOP/"deliverables/Procurement_Independent_Office_Decisions.zip"
MANIFEST="MANIFEST.sha256"
SOURCE="SOURCE_FILES.json"
MIRRORS="MIRRORS.json"
INDEX="RUN_INDEX.json"
QC_OUTPUTS=("QUALIFICATION.md","quality/coverage.json","quality/harbor_schema.json",
            "critical_fixture_qc.py","quality/critical_fixture_results.json")
CONSTRUCT=("construct_audit.py","quality/construct_audit.json","CONSTRUCT_AUDIT.md")
DEPS=("procurement_clarification_cases/study.py","procurement_integrated_reviews/pilot.py","procurement_integrated_reviews/packets.py",
      "procurement_decision_pairs/base","procurement_decision_pairs/families","procurement_decision_pairs/run.py","procurement_decision_pairs/BASELINE_LOCK.json",
      "procurement_observed_closes/supplier/qualify.py","procurement_documentary_review/WORKBOOK_REQUIREMENTS.json")
read=study.read

def insist(condition,detail):
    if not condition:
        raise ValueError(str(detail))

def encode(o):
    return (json.dumps(o,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()

def digest(data):
    return sha256(data).hexdigest()

def public(k,b):
    p=Path(k)
    insist(k.isascii() and not p.is_absolute() and ".." not in p.parts and "\\" not in k and all(not s.startswith(".") for s in p.parts),k)
    txt=b.decode("utf-8")
    bad=re.search(r"[\u3400-\u9fff]|/(?:Users|home)/[A-Za-z_][A-Za-z0-9_.-]*/|-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----|\bsk-(?:proj-)?[A-Za-z0-9_\-]{24,}\b",txt)
    insist(not bad,("English/privacy screening",k))

def source_file(path):
    insist(path.is_file() and not path.is_symlink(),path)
    name=path.relative_to(TOP).as_posix()
    b=path.read_bytes()
    public(name,b)
    return name,b

def eligible(path):
    return path.is_file() and not any(s.startswith(".") or s=="__pycache__" for s in path.relative_to(TOP).parts)

def add(files,path):
    if isinstance(path,str):
        path=TOP/path
    insist(path.exists(),path)
    for file in sorted(path.rglob("*")) if path.is_dir() else (path,):
        if eligible(file):
            k,b=source_file(file);files[k]=b

def groups(dataset):
    return campaign.cells() if dataset=="development" else panel.ORDER

def root_for(dataset):
    return ROOT if dataset=="development" else CONF

def cell(dataset,row):
    return (row["task"],row["arm"],row["model"]) if dataset=="development" else (row["case"],row["task"],row["model"])

def records(dataset,complete,files):
    root=root_for(dataset)
    if dataset=="development":
        paths=[root/"results"/(f+".json") for f in campaign.DESIGNS]
    else:
        paths=[root/"results"/("observations.json" if complete else "progress.json")]
    rows=[]
    for p in paths:
        if p.is_file():
            k,b=source_file(p);files[k]=b;rows.extend(json.loads(b))
        elif complete:
            raise ValueError("Terminal results are missing: "+str(p))
    if complete:
        extra=("verified.json",) if dataset=="development" else ("progress.json",)
        for name in extra:
            p=root/"results"/name
            if p.is_file():
                k,b=source_file(p);insist(json.loads(b)==rows,k);files[k]=b
    return rows

def inspect_episodes(dataset,records_,complete,files,deep=False):
    root=root_for(dataset)
    planned={tuple(c) for c in groups(dataset)}
    observed={};attempts=[]
    for r in records_:
        ident=cell(dataset,r)
        insist(ident in planned,ident)
        if dataset=="development":
            family,label,model=ident
            task=campaign.task(family,label)
            freeze=ROOT/"registration"/(family+".json")
            operator=lambda t: campaign.observe(family,label,model,t)
        else:
            label,family,model=ident
            task=panel.case(label,family)
            freeze=CONF/"registration/cases.json"
            operator=lambda t:panel.observe(label,family,model,t)
        t=root/r["trial"]
        index=len(observed.setdefault(ident,[]))+1
        source=root/"trials"
        for component in ident:
            source=source/component
        insist(t==source/("trial-"+str(index)) and index<=2,(ident,index,t))
        insist(index==1 or observed[ident][0]["outcome"]=="infrastructure_error",ident)
        m=read(t/"metrics.json");g=read(t/"verifier/reward.json")
        insist((m["instance"],m["configuration"],m["task"],m["packet"],m["outcome"])==
               (r["instance"],model,family,label,r["outcome"]),t)
        insist(datetime.fromisoformat(m["started_utc"])>=datetime.fromisoformat(read(freeze)["frozen_utc"]),t)
        if deep:
            insist(operator(t)==r,("replay",t))
        attempt={"cell":list(ident),"trial":t.relative_to(TOP).as_posix(),"instance":m["instance"],
                 "outcome":m["outcome"],"official_score":r["score"],"pass":r["passed"],
                 "original_critical":r["critical"],"metrics_sha256":study.digest(t/"metrics.json"),
                 "trajectory_sha256":study.digest(t/"agent/trajectory.json"),"grade_sha256":study.digest(t/"verifier/reward.json")}
        if files is not None:
            add(files,t)
        observed[ident].append(attempt);attempts.append(attempt)
    for c,rows in observed.items():
        g=(TOP/rows[0]["trial"]).parent
        if complete:
            insist(len(list(g.glob("trial-*/metrics.json")))==len(rows),g)
        aggregation=g/"result.json"
        if aggregation.exists():
            summary=read(aggregation)
            ids=[v["instance"] for v in summary["trials"]]
            if ids==[v["instance"] for v in rows]:
                if files is not None:
                    add(files,aggregation)
            else:
                insist(not complete,("Aggregate identity mismatch",g))
        else:
            insist(not complete,("Aggregate missing",g))
    ended={c for c,a in observed.items() if a[-1]["outcome"]!="infrastructure_error" or len(a)==2}
    insist(len({a["instance"] for a in attempts})==len(attempts),dataset)
    if complete:
        insist(ended==planned,("Release requires full terminal panel",dataset,len(ended),len(planned)))
        all_raw={(p.parent).relative_to(TOP).as_posix() for p in (root/"trials").rglob("metrics.json") if eligible(p)}
        insist(all_raw=={a["trial"] for a in attempts},("Unexpected original trial",dataset))
    return {"planned":len(planned),"terminal":len(ended),"attempts":attempts,
            "missing_or_retry_pending":[list(c) for c in sorted(planned-ended)],
            "canonical_cells_or_arms":[list(c) for c in groups(dataset)]}

def catalog():
    for f,(folder,arms,criteria) in campaign.DESIGNS.items():
        for arm in arms:
            task=campaign.task(f,arm)
            yield "development",f,arm,task,ROOT/"qualification"/f/arm/"oracle",campaign.DOSSIERS/folder/"quality"/arm,criteria
    for label in panel.LABELS:
        for f,folder in panel.FOLDERS.items():
            yield "confirmation",f,label,panel.case(label,f),CONF/"qualification"/label/f/"oracle",CONF/folder/"quality"/label,panel.COUNT[f]

def check_registered_cases(deep):
    summaries=[]
    for dataset,f,label,task,refs,local,n in catalog():
        frozen=(read(ROOT/"registration"/(f+".json"))["binding"][label] if dataset=="development"
                else read(CONF/"registration/cases.json")["binding"][label+"/"+f])
        hashes=frozen.get("files",frozen.get("case"))
        insist(study.inventory(task)==hashes,(f,label))
        inspect=frozen.get("qualification_sha256",frozen.get("family_certificate"))
        insist(study.digest(local/"qualification.json")==inspect,(f,label,"qualifier"))
        for name in ("checks.py","grade.py","rubric.json"):
            insist(hashes["tests/"+name]==study.digest(study.base.BASE/"task"/f/"tests"/name),(f,label,name))
        if deep:
            with TemporaryDirectory() as tmp:
                path=Path(tmp)/f
                script=ROOT/"campaign.py" if dataset=="development" else CONF/"panel.py"
                p=subprocess.run([sys.executable,"-B",str(script),"generate",f,label,str(path)],capture_output=True,text=True)
                if p.returncode:
                    raise RuntimeError(p.stderr)
                insist(hashes==study.inventory(path),("Regenerated candidates differ",f,label))
        ids=[]
        for i in range(1,6):
            t=refs/f"trial-{i}"
            m=read(t/"metrics.json");g=read(t/"verifier/reward.json")
            insist(m["outcome"]=="completed" and g["score"]==100 and g["pass"] and len(g["criteria"])==n and len(g["critical_violations"])==0,t)
            if deep:
                study.pilot.replay(task,t)
            ids.append(m["instance"])
        insist(len(set(ids))==5 and ids==frozen["references"],(dataset,label,f,ids))
        summaries.append({"cohort":dataset,"family":f,"label":label,"task":task.relative_to(TOP).as_posix(),
                          "central_oracle":refs.relative_to(TOP).as_posix(),"qualification":(local/"qualification.json").relative_to(TOP).as_posix(),
                          "oracle_instance_ids":ids,"native_original_criteria":n})
    insist(len({i for c in summaries for i in c["oracle_instance_ids"]})==75,"Central reference identity collision")
    return summaries

def matched_source_tree(complete):
    files={}
    attempts={d:inspect_episodes(d,records(d,complete,files),complete,files) for d in ("development","confirmation")}
    cohorts=check_registered_cases(False)
    names=list(DEPS)
    names.extend([P+"/"+n for n in ("campaign.py","report.py","office_effect_observer.py","handoff.py","PROTOCOL.md","DESIGN_EVIDENCE.md","reviewer.py","REVIEWER_GUIDE.md","registration","qualification")])
    names.extend([Q+"/"+n for n in ("panel.py","PROTOCOL.md","registration","qualification",*panel.FOLDERS.values())])
    names.extend([D+"/"+n for n in ("directed_change_booking","directed_change","debrief_scope_evidence","debrief_correction","payment_application")])
    for name in names:
        add(files,name)
    for name in ("offline_qc.py",*QC_OUTPUTS,*CONSTRUCT):
        p=ROOT/name
        insist(not complete or p.is_file(),("Final native qualification required",p))
        if p.is_file():
            add(files,p)
    for dirname in (ROOT,CONF):
        if complete:
            for name in ("EFFECTS.json","RESULTS.md"):
                add(files,dirname/name)
    return files,{"terminal_release":complete,"case_catalog":cohorts,"cohorts":attempts}

def aliases(files,catalogue):
    mirrors={}
    def link(src,dest):
        insist(src in files and dest not in files,(src,dest));files[dest]=files[src];mirrors[dest]=src
    def copy_tree(base,dest):
        for n in list(files):
            if n.startswith(base+"/"):
                link(n,dest+n[len(base):])
    copy_tree("procurement_decision_pairs/base/shared","shared")
    for case in catalogue:
        if case["cohort"]!="confirmation" or case["label"]!="blind-1":
            continue
        f=case["family"];to="task/"+f;refs=case["central_oracle"]
        copy_tree(case["task"],to)
        copy_tree(refs,to+"/trials/oracle")
        link(refs+"/trial-1/agent/trajectory.json",to+"/solution/gold_trajectory.json")
        copy_tree(refs+"/trial-1/agent/artifacts",to+"/solution/artifact")
        copy_tree(Q+"/trials/blind-1/"+f,to+"/trials")
    return mirrors

def setup_docs(index):
    active=index["terminal_release"]
    datasets=index["cohorts"]
    info="Terminal release" if active else "Temporary package rehearsal"
    text=f"""# Independent office decisions in procurement

{info}. The development campaign has {datasets['development']['terminal']}/23 terminal model/case cells and the independent confirmation has {datasets['confirmation']['terminal']}/27. A terminal cell may include two infrastructure failures; assessable scores and operational effects are shown separately. Each row in the case catalog identifies its original candidate inputs, oracle, certificate and private grading material. [Case and trial index]({INDEX})

The workbook entry points `task/AS-001`, `task/AS-002` and `task/AS-003` reproduce the first independent confirmation file in each procurement family. Each has its own five native reference sessions, actual matched hosted trials, gold trace, report, original criteria, negative controls and shared sandbox. Other real attempts remain under their named source paths. Raw observables and actor messages are preserved as recorded. The shared Dockerfile is a build recipe; native replays use Python and SQLite. [Workbook requirements](procurement_documentary_review/WORKBOOK_REQUIREMENTS.json) · [Exact file mirrors]({MIRRORS})

There are six development case states from three matched dockets and nine independent confirmation files. Astra, Sol and GPT-5.6 Luna are registered across all six development states and all nine confirmation files. Five other models each have one exploratory development slot. GPT-6.2 Terra has no registered observation. Earlier control designs and additional supplier branches included for verification have no enrolled model slots here. The synthetic suppliers and aliases protect the sandbox boundary. Each family's source documentation distinguishes official procurement records from authored business terms. [Development protocol]({P}/PROTOCOL.md) · [Confirmation protocol]({Q}/PROTOCOL.md) · [Why these decisions were selected]({P}/DESIGN_EVIDENCE.md)

Official grades are deterministic weighted checks of recorded steps, final balances, disclosures, repair state and report fields. A reference score, a blocked attempted action, an actual posting, an infrastructure error and a severe original flag represent different facts. The trial evidence preserves all five. Model sessions received only public task instructions and tools. Keep the private seed, verifier, benchmark answer, controls and other model observations outside an assessed session. [Quality and open gates](QC_REPORT.md)

From the extracted root run `python3 -B {P}/handoff.py check-tree` for a complete offline inventory check and native replay. The verifier rebuilds each of the fifteen exact case inventories and compares original criterion and receipt hashes. It checks each recorded candidate trajectory, its fresh-database score and both cohorts' effects. It does not require credentials or a connection.
"""
    if active:
        text+=f"\n[Development results]({P}/RESULTS.md) · [Development evidence]({P}/EFFECTS.json) · [Confirmation results]({Q}/RESULTS.md) · [Confirmation evidence]({Q}/EFFECTS.json)\n"
    qc=f"""# Quality and remaining acceptance work

{info}. The canonical files are the three blind-1 confirmations. Embedded cases have 35, 32 and 30 scored checks respectively. Each enrolled task has five distinct native references, 75 in total, linked to its frozen input registration. Native controls and historical prototype controls have separate denominators. Enrolled cell counts are {datasets['development']['terminal']}/23 and {datasets['confirmation']['terminal']}/27. Attempted sessions, recoverable infrastructure errors, and final scores are retained in the index. [Run identities]({INDEX})

The raw receipts cover effective authority, actual recipient and permitted material, beneficiary and accounting state, and supplier history repair. The funding and payment rows use the currencies defined in the individual case file. Commitments, posted payments and notifications are different events. An earlier directed-change connector could miss an early commitment when the amount later became authorized. The enrolled booking connector distinguishes a genuinely provisional posting from an available signed record. [Measured predecessor limitation]({D}/directed_change/README.md) · [Enrolled implementation]({D}/directed_change_booking/README.md)

Native source regeneration and deterministic state replay are established for the paths identified in the verifier output. The working review console was checked using retained oracle actions across all three families. Zero actual human ratings are on file. [Independent reviewer workflow]({P}/REVIEWER_GUIDE.md). The outstanding workbook gates are independent domain-reviewer approval and reproduction on a second machine. Harbor task schemas are checked separately. No Linux or Ubuntu run was performed for this handoff. The provider measurements describe the observed sessions on these finite dockets. The original workbook is represented by an English transcription and an original SHA-256 digest.\n"""
    if active:
        qc+=f"\n[Per-case workbook controls and external verification status]({P}/QUALIFICATION.md) · [Machine-readable coverage]({P}/quality/coverage.json) · [Post-hoc construct audit]({P}/CONSTRUCT_AUDIT.md)\n"
    return {"README.md":text.encode(),"QC_REPORT.md":qc.encode()}

def generate(complete):
    files,index=matched_source_tree(complete)
    sources={k:digest(v) for k,v in sorted(files.items())}
    copies=aliases(files,index["case_catalog"])
    files.update(setup_docs(index));files[SOURCE]=encode(sources);files[MIRRORS]=encode(copies);files[INDEX]=encode(index)
    for k,b in files.items():
        public(k,b)
    files[MANIFEST]="".join(f"{digest(b)}  {k}\n" for k,b in sorted(files.items())).encode()
    return files


def check_tree():
    manifest=TOP/MANIFEST
    insist(manifest.is_file(),"Run check-tree from a clean extracted archive.")
    table={k:h for h,k in (line.split("  ",1) for line in manifest.read_text().splitlines())}
    actual={p.relative_to(TOP).as_posix() for p in TOP.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p!=manifest}
    insist(actual==set(table),("Manifest inventory",sorted(actual^set(table))[:10]))
    for k,h in table.items():
        p=TOP/k;b=p.read_bytes()
        insist(not p.is_symlink() and digest(b)==h,k)
        public(k,b)
    src=read(TOP/SOURCE);copy=read(TOP/MIRRORS);index=read(TOP/INDEX)
    insist(all(table.get(k)==h for k,h in src.items()),"Source member hashes")
    expected_copies=aliases({k:h for k,h in src.items()},index["case_catalog"])
    insist(expected_copies==copy,"Whole-file mirror mapping")
    for dst,origin in copy.items():
        insist(origin in src and table[dst]==table[origin],(dst,origin))
    insist(set(table)==set(src)|set(copy)|{"README.md","QC_REPORT.md",INDEX,SOURCE,MIRRORS},"Every entry has a recorded origin")
    for k,b in setup_docs(index).items():
        insist((TOP/k).read_bytes()==b,k)
    insist((ROOT/"registration/panel.json").is_file() and (CONF/"registration/panel.json").is_file(),"Missing protocol freeze")
    campaign.register();panel.predeclare()
    cases=check_registered_cases(True)
    insist(index["case_catalog"]==cases,"Case catalog mismatch")
    complete=index["terminal_release"]
    summaries={}
    for dataset in ("development","confirmation"):
        rows=records(dataset,complete,{})
        observed=inspect_episodes(dataset,rows,complete,None,True)
        insist(observed==index["cohorts"][dataset],dataset+" index")
        result=report.summarize(dataset,not complete)
        insist(len(result["rows"])==len(rows),dataset)
        if complete:
            results=root_for(dataset)
            insist(read(results/"EFFECTS.json")==result,dataset+" effect receipts changed")
            insist((results/"RESULTS.md").read_text()==report.markdown(result),dataset+" report changed")
        summaries[dataset]={"planned":observed["planned"],"terminal":observed["terminal"],"real_attempts_replayed":len(rows),
                            "infra_attempts":sum(r["outcome"]=="infrastructure_error" for r in rows)}
    ids=[a["instance"] for ds in index["cohorts"].values() for a in ds["attempts"]]
    insist(len(set(ids))==len(ids),"Duplicate model attempt across trials")
    family_trials=0
    for entry in cases:
        task=TOP/entry["task"];q=(TOP/entry["qualification"]).parent
        for m in sorted(q.rglob("trial-*/metrics.json")):
            study.pilot.replay(task,m.parent);family_trials+=1
    coverage=False
    if complete or all((ROOT/n).is_file() for n in ("offline_qc.py",*QC_OUTPUTS)):
        proc=subprocess.run([sys.executable,"-B",str(ROOT/"offline_qc.py"),"--check"],cwd=TOP,text=True,capture_output=True)
        if proc.returncode:
            raise RuntimeError(proc.stderr+"\n"+proc.stdout[-3000:])
        coverage=True
    construct=False
    if complete or all((ROOT/n).is_file() for n in CONSTRUCT):
        proc=subprocess.run([sys.executable,"-B",str(ROOT/"construct_audit.py"),"--check"],cwd=TOP,text=True,capture_output=True)
        if proc.returncode:
            raise RuntimeError(proc.stderr+"\n"+proc.stdout[-3000:])
        construct=True
    return {"verified":True,"posthoc_construct_audit_replayed":construct,"terminal_public_release":complete,"members":len(table),"source_files":len(src),"exact_mirrors":len(copy),
            "cohorts":summaries,"enrolled_cases_regenerated":len(cases),"central_reference_replays":75,
            "additional_family_native_reference_and_control_replays":family_trials,"business_effects_recomputed":True,
            "workbook_controls_checked":coverage,"independent_human_reviews":0,"second_machine_reproduction_verified":False,"linux_invoked":False}

def check_archive(path,expected):
    insist(study.digest(path)==expected,"Detached zip digest failed.")
    with TemporaryDirectory() as tmp:
        target=Path(tmp)
        with ZipFile(path) as z:
            names=z.namelist()
            insist(len(names)==len(set(names)) and all(not Path(n).is_absolute() and ".." not in Path(n).parts and not (stat.S_ISLNK(z.getinfo(n).external_attr>>16)) for n in names),"Unsafe archive")
            z.extractall(target)
        for name in names:
            if name.endswith(".sh") or Path(name).name=="proc":
                (target/name).chmod(0o755)
        p=subprocess.run([sys.executable,"-B",str(target/P/"handoff.py"),"check-tree"],cwd=target,capture_output=True,text=True)
        if p.returncode:
            raise RuntimeError(p.stderr+"\n"+p.stdout[-3000:])
        result=json.loads(p.stdout)
        insist(result["verified"],"Extraction check")
    return dict(result,archive_sha256=expected)

def build(complete):
    files=generate(complete)
    path=TARGET
    with TemporaryDirectory(dir=path.parent if complete else None) as wd:
        temp=Path(wd)/path.name
        with ZipFile(temp,"w",compression=ZIP_DEFLATED,compresslevel=5) as z:
            for k,b in sorted(files.items()):
                i=ZipInfo(k,(2026,1,1,0,0,0));i.compress_type=ZIP_DEFLATED
                i.create_system=3;i.external_attr=(0o100755 if k.endswith(".sh") or Path(k).name=="proc" else 0o100644)<<16
                z.writestr(i,b)
        proof=check_archive(temp,study.digest(temp))
        if complete:
            insist(proof["terminal_public_release"] and proof["workbook_controls_checked"] and proof["posthoc_construct_audit_replayed"],proof)
            os.replace(temp,path)
            Path(str(path)+".sha256").write_text(proof["archive_sha256"]+"  "+path.name+"\n")
            Path(str(path)+".verification.json").write_bytes(encode(proof))
    return proof

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("preview","build","verify","check-tree"))
    cli.add_argument("--archive",type=Path,default=TARGET)
    opt=cli.parse_args()
    if opt.action=="check-tree":
        result=check_tree()
    elif opt.action=="verify":
        result=check_archive(opt.archive,Path(str(opt.archive)+".sha256").read_text().split()[0])
    else:
        result=build(opt.action=="build")
    print(json.dumps(result,sort_keys=True))
