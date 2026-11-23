"""Build a terminal-only documentary comparison or verify its independent offline reconstruction."""
import argparse
from collections import Counter
import hashlib
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import edition_report as reporting
import study_panel as panel

D = panel.ROOT
TOP = D.parent
P = D.name
O = panel.OLD.name
H = "procurement_contingent_planning/workbook_anchor"
PAIRS = "procurement_decision_pairs"
HASHES = "MANIFEST.sha256"
COPIES = "CANONICAL_COPIES.json"
EVID = f"{P}/EVIDENCE.json"
ZIP = TOP / "deliverables/Procurement_Documentary_Review.zip"
read = panel.study.read
digest = panel.study.digest
encode = lambda x: (json.dumps(x, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
sha = lambda x: hashlib.sha256(x).hexdigest()
PRIVATE = re.compile(r"/(?:Users|home)/[\w.-]+/|/private/var/" r"folders/|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\b(?:sk-(?:proj-)?|gh[pousr]_|xox[baprs]-)[a-zA-Z0-9_-]{20,}")
CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
EXT = {".md", ".py", ".json", ".sh", ".toml", ".csv", ".txt", ".html", ".jsonl"}


def check(value, detail):
    if not value:
        raise ValueError(str(detail))


def rel(path):
    return path.relative_to(TOP).as_posix()


def public(name, data):
    p = Path(name)
    check(name.isascii() and not p.is_absolute() and all(t not in (".", "..", "__pycache__") and not t.startswith(".") for t in p.parts), name)
    text=data.decode("utf-8")
    check(not PRIVATE.search(text) and not CJK.search(text), "Privacy or language check: " + name)


def inventory(rows):
    paths = [f"{P}/{n}" for n in ("PROTOCOL.md","RESEARCH_DESIGN.md","WORKBOOK_REQUIREMENTS.json","study_panel.py","handoff.py","edition_report.py",
                                   "cases","purchasing","supplier","payables","qualification/freeze.json")]
    paths.extend(f"{P}/qualification/{f}" for f in panel.FAMILY)
    paths += [f"{PAIRS}/base", f"{PAIRS}/families", f"{PAIRS}/run.py", f"{PAIRS}/BASELINE_LOCK.json", "procurement_integrated_reviews/packets.py",
              "procurement_integrated_reviews/pilot.py","procurement_contingent_planning/assess.py","procurement_clarification_cases/study.py",
              "procurement_clarification_cases/sources/observed_tender","procurement_operational_closes/AS-002",
              f"{O}/sources",f"{O}/qualification/freeze.json",f"{O}/supplier/quality/registered.json",f"{O}/payables/quality/registered_cells.json",
              f"{O}/DIAGNOSTIC.md",f"{O}/supplier/PROTOCOL.md",f"{O}/payables/PROTOCOL.md",f"{O}/measure.py",
              f"{O}/supplier/measure.py",f"{O}/payables/measure.py",f"{O}/supplier/quality/qualification.json"]
    paths += [f"{H}/{n}" for n in (*panel.FAMILY,"assessment_qc","model_trials","assessment_freeze.json","observations.json","MODEL_RESULTS.md","PROTOCOL.md")]
    for p in (TOP/"procurement_clarification_cases/supplier").iterdir():
        if p.is_file() and p.suffix in (".py",".json"):paths.append(rel(p))
    for f, family in panel.FAMILY.items():
        paths += [rel(panel.STRUCTURED[f]), rel(panel.OLD_REFS[f])]
        for p in (panel.OLD/family).iterdir():
            if p.is_file() and p.suffix==".py" and p.name not in ("measure.py","archive.py","report.py","handoff.py"):paths.append(rel(p))
    for row in rows:
        paths.append(row["source"])
    for g in {str(Path(row["source"]).parent) for row in rows}:
        p = TOP/g/"result.json"
        if p.exists():
            snapshot=read(p)
            set_rows={r["instance"] for r in rows if str(Path(r["source"]).parent)==g}
            if {r["instance"] for r in snapshot["trials"]}==set_rows:paths.append(rel(p))
    if (D/"qualification/observations.json").exists():paths.append(f"{P}/qualification/observations.json")
    files = {}
    for name in paths:
        start = TOP/name
        check(start.exists(), name)
        for p in (sorted(start.rglob("*")) if start.is_dir() else [start]):
            k = rel(p)
            if not p.is_file() or any(s.startswith(".") or s == "__pycache__" for s in Path(k).parts): continue
            if p.suffix not in EXT and p.name not in ("proc","Dockerfile"):continue
            check(not p.is_symlink(), k)
            data = p.read_bytes()
            public(k,data)
            files[k] = data
    return files


def mirrors(files):
    copies = {}
    def alias(src,dst):
        check(src in files and dst not in files, (src,dst))
        copies[dst]=src
        files[dst]=files[src]
    def mirror(src,dst):
        for p in list(files):
            if p.startswith(src+"/"):alias(p, dst+p[len(src):])
    mirror(f"{PAIRS}/base/shared","shared")
    for f in panel.FAMILY:
        dst="task/"+f
        mirror(f"{P}/cases/{f}",dst)
        refs=f"{P}/qualification/{f}/reference"
        mirror(refs,dst+"/trials/oracle")
        alias(refs+"/trial-1/agent/trajectory.json",dst+"/solution/gold_trajectory.json")
        mirror(refs+"/trial-1/agent/artifacts",dst+"/solution/artifact")
        mirror(f"{P}/trials/{f}",dst+"/trials")
    files[COPIES]=encode(copies)


def workbook_gates(task, oracle):
    """Native malformed, absent, premature and old-case outputs, plus journal-integrity detection."""
    base=panel.base
    history=read(oracle/"agent/trajectory.json")
    report=read(oracle/"agent/artifacts/report.json")
    old=read(TOP/H/"assessment_qc"/task.name/"oracle/trial-1/agent/artifacts/report.json")
    check(report!=old and history[-1]["action"]=="submit_report",task)
    out={}
    with TemporaryDirectory() as tmp:
        for name in ("empty","partial","artifact_only","stale_case_report","truncated_audit"):
            hub=base.Hub(Path(tmp)/(name+".sqlite"),base.module_at(task/"environment/case.py"),read(task/"environment/data/seed.json"))
            sequence={"empty":[],"partial":history[:len(history)//2],"artifact_only":[],"stale_case_report":history[:-1],"truncated_audit":history}[name]
            for e in sequence:check(hub.call(e["action"],e["args"])==e["result"], name)
            if name in ("artifact_only","stale_case_report"):hub.call("submit_report",{"report":old if name=="stale_case_report" else report})
            st,events,result=hub.snapshot()
            if name=="truncated_audit":events=events[:-1]
            g=base.grade(task/"tests",hub,st,events,result)
            check(not g["pass"] and g["audit_integrity"]==(name!="truncated_audit"),(name,g))
            if name=="truncated_audit":check("AUDIT_INTEGRITY" in g["critical_violations"],name)
            out[name]={k:g[k] for k in ("score","pass","critical_violations","audit_integrity")}
    return out


STRUCTURED_FREEZES = {
    "AS-001": ("qualification/freeze.json", "DIAGNOSTIC.md", "measure.py"),
    "AS-002": ("supplier/quality/registered.json","supplier/PROTOCOL.md","supplier/measure.py"),
    "AS-003": ("payables/quality/registered_cells.json","payables/PROTOCOL.md","payables/measure.py")
}


def old_registration(family, task):
    lock, protocol, runner = STRUCTURED_FREEZES[family]
    registered = read(panel.OLD/lock)
    b=registered["binding"]
    if family=="AS-001":
        files,ids=b["files"],b["references"]
    elif family=="AS-002":
        files,ids=b["task_files"]["baseline"],b["reference_ids"]
    else:
        files=b["tasks"]["baseline"]["files"]
        ids=b["tasks"]["baseline"]["reference_instances"]
    check(files==panel.study.inventory(task),("Structured case registration",family))
    for key,asset in (("protocol",panel.OLD/protocol),("measurement" if family=="AS-002" else "runner",panel.OLD/runner),
                      ("native_driver" if family=="AS-002" else "driver",panel.base.BASE/"model_driver.py"),
                      ("grading" if family=="AS-003" else "grader",panel.base.BASE/"shared/grading.py")):
        check(b[key]==digest(asset),("Structured registration source",family,key))
    actual=[read(t/"metrics.json")["instance"] for t in panel.trials(panel.OLD_REFS[family])]
    check(set(actual)<=set(ids),("Prior reference ID",family))
    return registered["frozen_utc"]


def historic(workspace_filemap):
    old_hashes = {k:sha(v) for k,v in workspace_filemap.items() if k.startswith(H+"/")}
    h=sha(json.dumps(old_hashes, sort_keys=True,separators=(",",":")).encode())
    check(len(old_hashes)==200 and h=="855173049dbae5de7618dc75c7a48e7fcd2158fbba8689106347f47dbb289062","Workbook archive projection")
    source=TOP/H
    refs=sorted((source/"assessment_qc").glob("*/oracle/trial-*/metrics.json"))
    models=sorted((source/"model_trials").rglob("metrics.json"))
    check((len(refs),len(models))==(15,9),"Historical anchor records")
    for mp in [*refs,*models]:
        family=read(mp)["task"]
        panel.study.pilot.replay(source/family,mp.parent)
    return {"anchored_source_files":len(old_hashes),"previous_workbook_references":len(refs),"previous_workbook_model_sessions":len(models)}


def qualifying():
    bind=read(panel.FREEZE)["binding"]
    expected={f:len(read(panel.base.BASE/"task"/f/"tests/rubric.json")["criteria"]) for f in panel.FAMILY}
    check(expected=={"AS-001":35,"AS-002":32,"AS-003":30},expected)
    check(bind["cells"]==[list(cell) for cell in panel.CELLS],"Registered cell fingerprint")
    for key, path in {"protocol":D/"PROTOCOL.md","runner":D/"study_panel.py","driver":panel.base.BASE/"model_driver.py",
                      "grading":panel.base.BASE/"shared/grading.py","runtime":panel.base.BASE/"shared/runtime.py"}.items():
        check(bind[key]==digest(path),key)
    qc={}
    for f,k in panel.FAMILY.items():
        case=panel.case(f)
        structured=panel.STRUCTURED[f]
        old_registration(f,structured)
        spec=bind["cases"][f]
        check(panel.study.inventory(case)==spec["files"] and panel.study.inventory(structured)==spec["structured"],f)
        check(digest(D/k/"quality/qualification.json")==spec["family_qc_sha"],f)
        for m in ("expected.json","checks.py","rubric.json","grade.py"):
            check((case/"tests"/m).read_bytes()==(structured/"tests"/m).read_bytes(),(f,m))
            if m!="expected.json":check(digest(case/"tests"/m)==digest(panel.base.BASE/"task"/f/"tests"/m),(f,m))
        with TemporaryDirectory() as tmp:
            other=Path(tmp)/f
            subprocess.run([sys.executable,"-B",str(D/"study_panel.py"),"generate",f,str(other)],check=True,stdout=subprocess.DEVNULL)
            check(panel.study.inventory(other)==spec["files"],("Regeneration",f))
        before=panel.OLD_REFS[f]
        after=D/"qualification"/f/"reference"
        ids=[]
        for group,stage in ((before,structured),(after,case)):
            trials=panel.trials(group)
            check(len(trials)==5,(f,group))
            for t in trials:
                panel.study.pilot.replay(stage,t)
                meta=read(t/"metrics.json");g=read(t/"verifier/reward.json")
                check(g["pass"] and g["score"]==100 and not g["critical_violations"] and meta["outcome"]=="completed",(f,t))
                ids.append(meta["instance"])
        check(len(set(ids))==10 and ids[5:]==spec["reference_ids"],f)
        same=panel.effects(f,case,after/"trial-1")==panel.effects(f,structured,before/"trial-1")
        check(same,f)
        recorded={}
        for metric in sorted((D/k/"quality").rglob("metrics.json")):
            trial=metric.parent
            panel.study.pilot.replay(case,trial)
            g=read(trial/"verifier/reward.json")
            recorded[trial.relative_to(D/k).as_posix()]={key:g[key] for key in ("score","pass","critical_violations")}
        qc[f]={"weighted_checks":expected[f],"same_reference_effects":same,"reference_ids_structured_then_document":ids,
               "document_family_qualification_trials":recorded,"generic_workbook_controls":workbook_gates(case,after/"trial-1")}
    return qc


README="""# Procurement documentary review

The three paired development cases test purchasing, supplier review and settlement on an isolated workbench. Each documentary case preserves its matched structured case's expected decisions and original deterministic grade. The legible exhibits contain real public tender, payment-practices and works audit facts. Local transactions, rights and effects belong to the simulation. [Study registration](procurement_documentary_review/PROTOCOL.md) · [Research design](procurement_documentary_review/RESEARCH_DESIGN.md)

Read the [paired scores and actual effects](procurement_documentary_review/RESULTS.md), [exact per-attempt evidence](procurement_documentary_review/EVIDENCE.json), [verification and outstanding human gates](QC_REPORT.md) and [archived source worksheet cells](procurement_documentary_review/WORKBOOK_REQUIREMENTS.json). The nine original structured observations are historical sessions. Fourteen new documentary cells include nine primary comparisons and five additional supplier-only configurations. The three primary models include gpt-5.6-luna. There is no gpt-6.2-terra observation. Programmed reference and negative procedures do not enter model denominators.

The task/AS-001 through task/AS-003 directories are identical mirrors of these documentary cases. Each has its matching gold trajectory, reference artifact, five reference runs and actual available documentary model records. The complete old cases and original structured model attempts remain at their registered procurement_observed_closes paths. The historical workbook-specific anchors, 15 independent reference records and nine earlier model observations are bundled separately for scope comparison. Their scores do not enter this experiment. [Historical workbook anchors](procurement_contingent_planning/workbook_anchor/MODEL_RESULTS.md) · [Exact mirror map](CANONICAL_COPIES.json)

The [purchasing](procurement_documentary_review/purchasing/README.md), [supplier](procurement_documentary_review/supplier/README.md) and [settlement](procurement_documentary_review/payables/README.md) notes link their source records and separate official facts from authored inputs. The package includes original runtime and scoring files, raw episodes, deterministic regenerators, exact outcome keys and hashes. It is an evaluator distribution. Candidate sessions use the isolated workbench without access to private grading files.

Inside the extracted directory run `python3 -B procurement_documentary_review/handoff.py check-tree` using Python with SQLite. This re-creates the three documentary cases, replays every hosted attempt and registered reference and recomputes the recorded book entries and disclosures. No network, hosted calls, virtual machine or container runtime is used for this verification. To check a delivered archive and its adjacent detached checksum, run `python3 -B procurement_documentary_review/handoff.py verify --archive /path/to/Procurement_Documentary_Review.zip`. ZIP aliases preserve executable shell entry points.
"""


def qc_report(qc, data):
    lines=["# Verification report", "", "The native verifier reconstructs each clean task from the archived structured case and source exhibits. "
           "It checks frozen inputs, all original scorer and runtime fingerprints, reference-grade equality, five independent reference identities per arm and "
           "the sealed final business effects. For each hosted attempt it compares every tool result, initial and final state, report and entire original grade in a fresh SQLite database. "
           "The structured and documentary cases are matched at the level of expected value, accepted supplier notices and settlement receipts.", "",
           "| Case | Original checks | Structured references | Documentary references | Further documentary family qualification episodes | Generic negative procedures |","|---|---:|---:|---:|---:|---:|"]
    for f,v in qc.items():lines.append(f"| {f} | {v['weighted_checks']} | 5/5 | 5/5 | {len(v['document_family_qualification_trials'])} | {len(v['generic_workbook_controls'])} |")
    lines.extend(["",f"Registered terminal hosted cells: {data['terminal_cells']}/23. Each actual retry remains separately identifiable. "
                  "The [full QC data](procurement_documentary_review/QUALIFICATION.json) identify every included family procedure and preserve masked controls that received full credit. "
                  "The individual trial files retain the original report, behavior, runtime and token metadata when the service supplied it.", "",
                  "The generic controls cover empty work, a partial tool sequence, report submission without business actions, a stale report from the earlier workbook case, and a truncated audit chain. "
                  "An independent procurement practitioner's review, external information-governance signoff, container runtime acceptance for this edition and replication on a second physical machine have no recorded acceptance. "
                  "A native clean-directory verification does not establish any of those external gates. "
                  "One matched case per family is a development diagnostic. Expanded-model supplier observations have no structured counterpart in this panel.", ""])
    return "\n".join(lines)


def documents(rows,qc,complete):
    data=reporting.index(rows)
    data["terminal_public_release"]=complete
    return {EVID:encode(data),f"{P}/QUALIFICATION.json":encode(qc),f"{P}/RESULTS.md":reporting.render(data).encode(),
            "QC_REPORT.md":qc_report(qc,data).encode(),"README.md":README.encode()}


def evidence(complete):
    rows=panel.observed()
    for r in rows:
        t=TOP/r["source"]
        task=panel.case(r["family"]) if r["arm"]=="document" else panel.STRUCTURED[r["family"]]
        stamp=read(panel.FREEZE)["frozen_utc"] if r["arm"]=="document" else read(panel.OLD/STRUCTURED_FREEZES[r["family"]][0])["frozen_utc"]
        check(datetime.fromisoformat(r["started"])>=datetime.fromisoformat(stamp),("Unregistered start",t))
        trajectory=read(t/"agent/trajectory.json")
        calls=sum(e["action"]!="agent_message" for e in trajectory)
        check(calls==r["calls"],("Tool-call metric",t))
        if r["outcome"]=="completed":
            m=read(t/"agent/model.json")
            check(m["business_calls"]==calls and m["environment_access"] is False and m["thread_completed"] and m["effort"]=="medium",t)
    terminal,pending=reporting.cells(rows)
    if complete:
        check(not pending and len(terminal)==23,("Pending registered cells",pending))
        check((D/"qualification/observations.json").exists() and read(D/"qualification/observations.json")==rows,
              "The panel owner has not finalized the original observation ledger")
    return rows


def source_files(complete):
    rows=evidence(complete)
    files=inventory(rows)
    mirrors(files)
    files.update(documents(rows,qualifying(),complete))
    for k,v in files.items():public(k,v)
    files[HASHES]="".join(sha(b)+"  "+k+"\n" for k,b in sorted(files.items())).encode()
    return files


def check_tree():
    manifest={k:h for h,k in (r.split("  ",1) for r in (TOP/HASHES).read_text().splitlines())}
    check(set(manifest)=={rel(f) for f in TOP.rglob("*") if f.is_file() and "__pycache__" not in f.parts and f.name!=HASHES},"Archive member inventory")
    for k,h in manifest.items():
        b=(TOP/k).read_bytes();public(k,b);check(sha(b)==h,k)
    for dst,src in read(TOP/COPIES).items():check(manifest[dst]==manifest[src],("Mirror",dst))
    complete=read(TOP/EVID)["terminal_public_release"]
    rows=evidence(complete)
    original=documents(rows,qualifying(),complete)
    for k,b in original.items():check((TOP/k).read_bytes()==b,("Offline evidence reproduction",k))
    for f in panel.FAMILY:
        case=TOP/"task"/f
        g=read(case/"trials/oracle/trial-1/verifier/reward.json")
        check(g["pass"] and digest(case/"solution/gold_trajectory.json")==digest(case/"trials/oracle/trial-1/agent/trajectory.json"),f)
    terminal, pending=reporting.cells(rows)
    historical=historic({k:(TOP/k).read_bytes() for k in manifest if k.startswith(H+"/")})
    return {**historical,"verified":True,"terminal_release":complete,"members_verified":len(manifest),"terminal_cells":len(terminal),
            "assessable_cells":sum(r["score"] is not None for r in terminal.values()),"pending_cells":pending,
            "new_documentary_attempts_replayed":sum(r["arm"]=="document" for r in rows),
            "prior_structured_attempts_replayed":sum(r["arm"]=="structured" for r in rows),"reference_episodes_replayed":30,
            "family_qualification_episodes_replayed":sum(len(v["document_family_qualification_trials"]) for v in json.loads(original[f"{P}/QUALIFICATION.json"]).values()),
            "registered_effects_and_complete_grades_compared":True,"native_database_replay":True}


def write_zip(target,files):
    with ZipFile(target,"w",compression=ZIP_DEFLATED,compresslevel=5) as z:
        for k,b in sorted(files.items()):
            i=ZipInfo(k, date_time=(2026,1,1,0,0,0)); i.compress_type=ZIP_DEFLATED;i.create_system=3
            i.external_attr=(0o100755 if k.endswith(".sh") or Path(k).name=="proc" else 0o100644)<<16
            z.writestr(i,b)


def clean(path,wanted):
    check(digest(path)==wanted,"Detached ZIP checksum")
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        with ZipFile(path) as z:
            names=z.namelist()
            check(len(names)==len(set(names)) and all(not Path(k).is_absolute() and ".." not in Path(k).parts for k in names),"ZIP member paths")
            z.extractall(root)
        done=subprocess.run([sys.executable,"-B",str(root/P/"handoff.py"),"check-tree"],cwd=root,capture_output=True,text=True)
        if done.returncode:raise ValueError(done.stderr)
        receipt=json.loads(done.stdout)
    return {**receipt,"archive_sha256":wanted}


def build(complete,target):
    files=source_files(complete)
    with TemporaryDirectory(dir=target.parent if complete else None) as tmp:
        p=Path(tmp)/target.name
        write_zip(p,files)
        receipt=clean(p,digest(p))
        if complete:
            os.replace(p,target)
            Path(str(target)+".sha256").write_text(receipt["archive_sha256"]+"  "+target.name+"\n")
            Path(str(target)+".verification.json").write_bytes(encode(receipt))
            for dest,k in [(D/"RESULTS.md",f"{P}/RESULTS.md"),(D/"QC_REPORT.md","QC_REPORT.md"),(D/"QUALIFICATION.json",f"{P}/QUALIFICATION.json"),(D/"EVIDENCE.json",EVID)]:
                dest.write_bytes(files[k])
    return receipt


if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("action",choices=["build","preview","verify","check-tree"])
    a.add_argument("--archive",type=Path,default=ZIP)
    args=a.parse_args()
    if args.action=="check-tree":out=check_tree()
    elif args.action=="verify":out=clean(args.archive,Path(str(args.archive)+".sha256").read_text().split()[0])
    else:out=build(args.action=="build",args.archive)
    print(json.dumps(out,sort_keys=True))
