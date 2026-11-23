"""Assemble, verify, or replay an English linked-books engineering handoff on native Python."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent.parent
PROJECT = "procurement_linked_books"
PAIRS = "procurement_decision_pairs"
PREVIOUS = "procurement_operational_closes"
PILOT = "procurement_integrated_reviews"
sys.path.insert(0, str(ROOT / PILOT))
from bundle import HAN, PROTECTED, canonical, digest, permitted

FAMILIES = ["AS-001", "AS-002", "AS-003"]
PRIMARY = ["gpt-6.2-sol", "gpt-6.2-astra", "gpt-5.6-luna"]
MANIFEST = "MANIFEST.sha256"
INDEX = "EVIDENCE_INDEX.json"
DEFAULT = ROOT / "deliverables" / "Procurement_Linked_Books.zip"
LICENCE_HASH = "9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411"
# Paths in this map are authoring/runtime dependencies; no earlier model episodes are inputs.
EXTRAS = ["bundle.py", "packets.py", "pilot.py", "supplier_desk.py", "bpi_payable_case.py", "public_sources.json"]
RAW = ["metrics.json", "verifier/reward.json", "verifier/state.json", "verifier/initial.json", "agent/trajectory.json"]


def collect(paths, root):
    entries = {}
    for entry in paths:
        full = root / entry
        if not full.exists():raise FileNotFoundError(entry)
        if full.is_file():
            files=[full]
        else:
            files=[]
            for d,children,items in os.walk(full,followlinks=False):
                children[:] = [n for n in children if not n.startswith(".") and n!="__pycache__" and n.isascii()
                               and not (Path(d)/n).is_symlink()]
                files.extend(Path(d)/n for n in items)
        for f in files:
            key=f.relative_to(root).as_posix()
            if not permitted(key):continue
            if f.is_symlink():raise ValueError("Unexpected link: "+key)
            data=f.read_bytes()
            if key not in entries:
                contents=data.decode("utf-8")
                if PROTECTED.search(contents) or HAN.search(contents):
                    raise ValueError("Private path, non-English material or credential indicator in "+key)
                entries[key]=data
    return entries


def sources(root):
    paths=[PROJECT, PAIRS+"/BASELINE_LOCK.json",PAIRS+"/run.py",PAIRS+"/base",PAIRS+"/families",
           PILOT+"/quality/real_process_sample"]
    paths += [PREVIOUS+"/"+f for f in FAMILIES]+[PILOT+"/"+n for n in EXTRAS]
    data=collect(paths,root)
    if digest(data[PROJECT+"/licenses/CC-BY-4.0.txt"])!=LICENCE_HASH:raise ValueError("CC licence fingerprint mismatch")
    locked=json.loads(data[PAIRS+"/BASELINE_LOCK.json"])["members"]
    for n,sha in locked.items():
        if digest(data[PAIRS+"/base/"+n])!=sha:raise ValueError("Original baseline differs: "+n)
    return data


def tree(entries, folder):
    pre=folder+"/"
    return {p[len(pre):]:v for p,v in entries.items() if p.startswith(pre)}


def qualified(entries):
    found={}
    for p in sorted(entries):
        if not p.startswith(PROJECT+"/qualification/") or not p.endswith("/fingerprints.json"):continue
        _,_,label,family,_=p.split("/")
        info=json.loads(entries[p]);case=PROJECT+"/cases/"+label+"/"+family
        bound={k:digest(v) for k,v in tree(entries,case).items()}
        if info["task_files"]!=bound:raise ValueError(f"Frozen case source differs: {case}")
        for n in ("checks.py","rubric.json","grade.py"):
            if entries[case+"/tests/"+n]!=entries[f"{PAIRS}/base/task/{family}/tests/{n}"]:
                raise ValueError(f"Legacy scoring identity differs: {case}/{n}")
        oracles=[]
        for i in range(1,6):
            folder=f"{p.rsplit('/',1)[0]}/oracle/trial-{i}"
            raw=tree(entries,folder)
            for f in RAW+["agent/artifacts/report.json"]:
                if f not in raw:raise ValueError(f"Missing reference evidence: {folder}/{f}")
            m=json.loads(raw["metrics.json"]);g=json.loads(raw["verifier/reward.json"])
            if (m["task"],m["packet"],m["configuration"],m["outcome"],g["pass"],g["score"])!=(family,label,"oracle","completed",True,100):
                raise ValueError(f"Unqualified reference at {folder}")
            oracles.append({"source": folder,"instance":m["instance"],"calls":m["tool_calls"],"score":g["score"]})
        if len({a["instance"] for a in oracles})!=5:raise ValueError("Duplicate reference database")
        found[label+"/"+family]={"case":case,"original_task_sha256":bound,"oracles":oracles}
    freeze=entries.get(PROJECT+"/qualification/confirmation.json")
    if freeze:
        bound=json.loads(freeze)["binding"]
        for key,sha in bound["tasks"].items():
            if found[key]["original_task_sha256"]!=sha:raise ValueError("Confirmation input differs: "+key)
        for name,path in {"driver":PAIRS+"/base/model_driver.py","scoring":PAIRS+"/base/shared/grading.py",
                          "protocol":PROJECT+"/PROTOCOL.md","study":PROJECT+"/study.py"}.items():
            if digest(entries[path])!=bound[name]:raise ValueError("Confirmation binding differs: "+path)
    return found


def trials(entries,cases):
    rows=[]
    for p in sorted(entries):
        if not p.startswith(PROJECT+"/trials/") or not p.endswith("/metrics.json"):continue
        _,_,label,family,config,attempt,_=p.split("/")
        group=p.rsplit("/",1)[0];case=cases[label+"/"+family];raw=tree(entries,group)
        if any(f not in raw for f in RAW):raise ValueError(f"Incomplete raw trial {group}")
        m=json.loads(raw["metrics.json"]);g=json.loads(raw["verifier/reward.json"])
        if (m["packet"],m["task"],m["configuration"])!=(label,family,config):
            raise ValueError("Trial inputs disagree with original metadata: "+group)
        if m["outcome"]=="completed":
            meta=json.loads(raw["agent/model.json"])
            if meta["model"]!=config or meta["model"]!=m["model"]:
                raise ValueError("Requested and selected model differ at "+group)
        is_infra=m["outcome"]=="infrastructure_error"
        rows.append({"label":label,"family":family,"model":config,"attempt":attempt,"source":group,"case":case["case"],
                     "instruction_sha256":case["original_task_sha256"]["instruction.md"],
                     "seed_sha256":case["original_task_sha256"]["environment/data/seed.json"],
                     "initial_sha256":digest(raw["verifier/initial.json"]),
                     "tool_calls":m["tool_calls"],"outcome":m["outcome"],"score":None if is_infra else g["score"],
                     "pass":None if is_infra else g["pass"],"critical":None if is_infra else g["critical_violations"]})
    return rows


def alias(entries,src,dest):
    for rel,data in tree(entries,src).items():
        target=dest+"/"+rel
        if target in entries and entries[target]!=data:raise ValueError(f"Different files would overlap at {target}")
        entries[target]=data


def assemble(root, label):
    entries=sources(root); cases=qualified(entries);rows=trials(entries,cases)
    counts=Counter(r["label"] for r in rows)
    missing=[f"{l}/{f}/{m}" for l in ("blind-1","blind-2","blind-3") for f in FAMILIES for m in PRIMARY
             if not any((r["label"],r["family"],r["model"])==(l,f,m) and r["outcome"]!="infrastructure_error" for r in rows)]
    index={"schema":1,"canonical_label":label,"frozen_cases":cases,"raw_model_attempts":rows,
           "confirmation_assessable_cells":27-len(missing),"confirmation_expected_cells":27,
           "confirmation_cells_without_assessable_episode":missing,"attempts_by_label":dict(counts)}
    for f in FAMILIES:
        key=label+"/"+f
        if key not in cases:raise ValueError("Canonical task awaits five frozen references: "+key)
        c=cases[key];t="task/"+f
        alias(entries,c["case"],t)
        for i,r in enumerate(c["oracles"],1):alias(entries,r["source"],f"{t}/trials/oracle/trial-{i}")
        first=c["oracles"][0]["source"]
        entries[t+"/solution/gold_trajectory.json"]=entries[first+"/agent/trajectory.json"]
        alias(entries,first+"/agent/artifacts",t+"/solution/artifact")
        entries[t+"/trials/oracle/result.json"]=canonical({"label":label,"references":c["oracles"],"mean_score":100})
        matched=[r for r in rows if (r["label"],r["family"])==(label,f)]
        for model in sorted({r["model"] for r in matched}):
            episodes=[r for r in matched if r["model"]==model]
            for r in episodes:alias(entries,r["source"],t+"/trials/"+model+"/"+r["attempt"])
            entries[t+"/trials/"+model+"/result.json"]=canonical({"label":label,"family":f,"model":model,"observed_attempts":episodes})
        ofamily={k:v["case"] for k,v in cases.items() if k.endswith("/"+f)}
        entries[t+"/packet_index.json"]=canonical({"canonical_label":label,"family":f,"canonical_input":c["case"],
                      "case_directories":ofamily,"canonical_observed_attempts":matched,
                      "other_observed_attempts":[r for r in rows if r["family"]==f and r["label"]!=label]})
    alias(entries,PAIRS+"/base/shared","shared")
    entries[INDEX]=canonical(index)
    header="""# Linked procurement books engineering handoff

Each root task contains the byte-identical measured input for the named canonical
packet, its private solution and checks, five original reference episodes, gold
trajectory and report. The task's packet index identifies its other measured cases.
The raw trial directories keep complete tool traces, provider metadata where produced,
reports where submitted, beginning and ending state, official checks and metrics.
A missing model report or provider metadata on a partial run is preserved as such.
Model attempts in root task directories belong only to the exact canonical packet.
Following a packet index to another case uses that case's own seed and answer.

The shared directory contains the original container base recipe and service. Native
verification and replay on macOS use only Python's standard library and SQLite. From
the extracted root run:

    python3 -B procurement_linked_books/handoff.py replay

This replays one real model episode per canonical family if available, falling back
to its reference if no model has run on that case. Each action result, final ledger,
submitted report and original score is compared. To replay all captured model
attempts, add `--all-runs`. Neither replay command contacts a provider.
To verify a distributed ZIP and its detached checksum, run:

    python3 -B procurement_linked_books/handoff.py verify --archive /path/to/Procurement_Linked_Books.zip

The complete earlier nine-case operational study lives in the separate
Procurement_Operational_Closes.zip. The earlier cross-office and BPI development
pilot lives in Procurement_Evidence_Design_Pilot.zip. This archive includes the
limited earlier code and source projections required to run the present cases. The
procurement_linked_books/licenses directory contains source attribution and the full
English BPI dataset licence.

"""
    header+=f"Canonical packet: **{label}**. Frozen cases: {len(cases)}. Raw model attempts: {len(rows)}. "
    header+=f"Assessable registered confirmation cells: {27-len(missing)}/27.\n\n"
    header+="[Study protocol](procurement_linked_books/PROTOCOL.md) · [Indexed original evidence](EVIDENCE_INDEX.json)"
    if PROJECT+"/README.md" in entries:header+=" · [Study results](procurement_linked_books/README.md)"
    entries["README.md"]=(header+"\n").encode()
    entries[MANIFEST]="".join(f"{digest(v)}  {k}\n" for k,v in sorted(entries.items())).encode()
    return entries,index


def verify(path):
    side=path.with_suffix(".zip.sha256").read_text().strip().split(maxsplit=1)
    if side!=[digest(path.read_bytes()),path.name]:raise ValueError("Detached package hash mismatch")
    with ZipFile(path) as z:
        names=z.namelist()
        if len(set(names))!=len(names) or any(k!=MANIFEST and not permitted(k) for k in names):
            raise ValueError("Duplicate or unexpected archive path")
        manifest={k:h for h,k in (line.split("  ",1) for line in z.read(MANIFEST).decode().splitlines())}
        if set(manifest)!=set(names)-{MANIFEST}:raise ValueError("Incomplete archive hash manifest")
        for k,h in manifest.items():
            if digest(z.read(k))!=h:raise ValueError("Member digest mismatch: "+k)
        index=json.loads(z.read(INDEX))
        for f in FAMILIES:
            k=index["canonical_label"]+"/"+f;c=index["frozen_cases"][k];t="task/"+f
            for rel,h in c["original_task_sha256"].items():
                if h!=manifest[t+"/"+rel] or h!=manifest[c["case"]+"/"+rel]:raise ValueError("Canonical input differs: "+rel)
            for i,r in enumerate(c["oracles"],1):
                verify_alias(manifest,r["source"],f"{t}/trials/oracle/trial-{i}")
            verify_alias(manifest,c["oracles"][0]["source"]+"/agent/artifacts",t+"/solution/artifact")
            if manifest[t+"/solution/gold_trajectory.json"]!=manifest[c["oracles"][0]["source"]+"/agent/trajectory.json"]:
                raise ValueError("Gold trajectory differs")
        for r in index["raw_model_attempts"]:
            if r["label"]==index["canonical_label"]:
                dest=f"task/{r['family']}/trials/{r['model']}/{r['attempt']}"
                verify_alias(manifest,r["source"],dest)
        return {"sha256":side[0],"members":len(names),"canonical":index["canonical_label"],"cases":len(index["frozen_cases"]),
                "raw_attempts":len(index["raw_model_attempts"]),"confirmation_assessable_cells":index["confirmation_assessable_cells"]}


def verify_alias(manifest, src, dst):
    s=tree(manifest,src)
    if not s or s!=tree(manifest,dst):raise ValueError("Source/copy mismatch: "+dst)


def write_zip(path, entries):
    path.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix=".linked-handoff-",dir=path.parent) as tmp:
        disk=Path(tmp)/path.name
        with ZipFile(disk,"w",compression=ZIP_DEFLATED,compresslevel=3) as z:
            for k,data in sorted(entries.items()):
                item=ZipInfo(k,(2025,1,1,0,0,0));item.create_system=3
                item.external_attr=(0o100755 if k.endswith(".sh") or PurePosixPath(k).name=="proc" else 0o100644)<<16
                z.writestr(item,data,compress_type=ZIP_DEFLATED,compresslevel=3)
        side=disk.with_suffix(".zip.sha256");side.write_text(digest(disk.read_bytes())+"  "+path.name+"\n")
        stats=verify(disk)
        disk.replace(path);side.replace(path.with_suffix(".zip.sha256"))
    return stats


def replay(root,all_runs=False):
    # Use only the trusted local task implementation and read back each ordinary observed action.
    import pilot
    index=json.loads((root/INDEX).read_text())
    records=index["raw_model_attempts"]
    if all_runs:
        targets=[(r["case"],r["source"]) for r in records]
    else:
        targets=[]
        for f in FAMILIES:
            label=index["canonical_label"];c=index["frozen_cases"][label+"/"+f]
            samples=[r for r in records if (r["label"],r["family"])==(label,f) and r["outcome"]=="completed"]
            targets.append((c["case"],samples[0]["source"] if samples else c["oracles"][0]["source"]))
    for task,trial in targets:pilot.replay(root/task,root/trial)
    return {"replayed": len(targets),"sources":[b for a,b in targets]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("inventory","build","verify","replay","dry-run"))
    p.add_argument("--canonical",choices=("dev-1","blind-1","blind-2","blind-3"),default="blind-1")
    p.add_argument("--archive",type=Path,default=DEFAULT);p.add_argument("--all-runs",action="store_true")
    a=p.parse_args()
    if a.action=="verify":result=verify(a.archive)
    elif a.action=="replay":result=replay(ROOT,a.all_runs)
    else:
        entries,index=assemble(ROOT,a.canonical)
        if a.action=="inventory":
            result={"members":len(entries),"raw_model_attempts":len(index["raw_model_attempts"]),
                    "canonical":a.canonical,"frozen_cases":len(index["frozen_cases"])}
        elif a.action=="build":result=write_zip(a.archive,entries)
        else:
            with TemporaryDirectory(prefix="linked-handoff-dry-") as tmp:
                top=Path(tmp);z=top/"dry-run.zip";result=write_zip(z,entries)
                # Exercise imports and replay from a fresh extraction, independent of workspace source.
                out=top/"unpacked"
                with ZipFile(z) as package:package.extractall(out)
                import subprocess
                run=subprocess.run([sys.executable,"-B",str(out/PROJECT/"handoff.py"),"replay"], cwd=out,
                                   text=True,capture_output=True,check=True)
                result["extracted_native_replay"]=json.loads(run.stdout)
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
