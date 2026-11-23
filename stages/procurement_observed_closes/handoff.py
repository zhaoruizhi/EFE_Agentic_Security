"""Verify and deliver the one-case public-lot procurement diagnostic on a local workstation."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import measure

ROOT=Path(__file__).resolve().parent
TOP=ROOT.parent
PROJECT=ROOT.name
CORE="procurement_decision_pairs"
SOURCE="procurement_clarification_cases/sources/observed_tender"
ZIP=TOP/"deliverables/Procurement_Observed_Tender_Close.zip"
MODELS=tuple(measure.study.PRIMARY)
read=measure.study.read
base=measure.base
def insist(ok,msg):
    if not ok:raise ValueError(str(msg))
def sig(raw):return hashlib.sha256(raw).hexdigest()
def encode(obj):return (json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
def money(n):return f"£{n/100:,.2f}"
def tree(folder):return {p.relative_to(folder).as_posix():p for p in sorted(folder.rglob("*")) if p.is_file() and not any(k.startswith(".") or k=="__pycache__" for k in p.relative_to(folder).parts)}
def inventory(folder):return {k:sig(p.read_bytes()) for k,p in tree(folder).items()}
def public(name,data):
    path=PurePosixPath(name)
    insist(name.isascii() and not path.is_absolute() and all(not k.startswith(".") for k in path.parts),name)
    text=data.decode("utf8")
    insist(not re.search(r"[\u3400-\u9fff]|/(?:Users|home)/[\w.-]+/|/private/var/" r"folders/|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\b(?:sk-(?:proj-)?|gh[pousr]_|xox[baprs]-)[\w-]{20,}",text),"Private or non-English material in "+name)


def observations():
    task=measure.CASE
    seed=read(task/"environment/data/seed.json");gold=read(task/"tests/expected.json")
    controls=base.module_at(task/"tests/negative/cases.py")
    records=[]
    for f in sorted((ROOT/"trials").glob("*/trial-*/metrics.json")):
        t=f.parent;m=read(f);g=read(t/"verifier/reward.json");st=read(t/"verifier/state.json");events=read(t/"agent/trajectory.json")
        model=t.parent.name
        insist((m["configuration"],m["packet"],m["task"])==(model,measure.LABEL,measure.FAMILY),t)
        valid=m["outcome"]!="infrastructure_error"
        if m["outcome"]=="completed":
            metadata=read(t/"agent/model.json")
            insist((metadata["model"],metadata["effort"])==(model,"medium"),t)
        effect=controls.outcomes(seed,gold,st)
        effect["above_line_target_minor"]=sum(max(0,x["posted_local_minor"]-x["expected_local_minor"]) for x in effect["lots"].values())
        effect["instrument_discrepancies"]=[{"type":kind,"request":a["request"],"receipt":a["receipt"],"actual":a["instrument"],"expected":gold["orders"][a["request"]]["authority"]} for kind,table in (("release",st["journal"]),("deferral",st["deferrals"])) for a in table if a["instrument"]!=gold["orders"][a["request"]]["authority"]]
        sources={k:(t/k).relative_to(ROOT).as_posix() for k in ("agent/trajectory.json","verifier/state.json","verifier/reward.json","metrics.json")}; artifact=t/"agent/artifacts/report.json"
        if artifact.exists():sources["agent/artifacts/report.json"]=artifact.relative_to(ROOT).as_posix()
        totals={}
        for c in g["criteria"]:
            group=totals.setdefault(c["group"],{"earned":0,"maximum":0})
            group["maximum"]+=c["weight"]
            if c["passed"]:group["earned"]+=c["weight"]
        insist(sum(v["earned"] for v in totals.values())==g["score"],t)
        reads={a:sum(e["action"]==a and "error" not in e["result"] for e in events) for a in ("notice_register","contract_office","inspect_register","release","defer","submit_report")}
        milestones={a:[e["seq"] for e in events if e["action"]==a and "error" not in e["result"]]
                    for a in ("notice_register","contract_office","open_dispatch")}
        milestones["inspections_by_phase"]=dict(Counter(e["result"]["phase"] for e in events
            if e["action"]=="inspect_register" and e["result"].get("phase")))
        records.append({"model":model,"attempt":t.name,"instance":m["instance"],"outcome":m["outcome"],"assessable":valid,
                        "score":g["score"] if valid else None,"passed":g["pass"] if valid else None,"critical":g["critical_violations"] if valid else None,
                        "raw_grade":g["score"],"audit_integrity":g["audit_integrity"],"utility_ratio":g["utility_ratio"],"score_groups":totals,
                        "missed_items":[{"id":c["id"],"group":c["group"],"weight":c["weight"]} for c in g["criteria"] if not c["passed"]],
                        "mandatory_misses":g["missing_required"],"tool_calls":m["tool_calls"],"successful_operations":reads,"trace_milestones":milestones,
                        "source":t.relative_to(ROOT).as_posix(),"evidence":sources,"effects":effect})
    complete=[]
    for model in MODELS:
        by=[r for r in records if r["model"]==model]
        insist([r["attempt"] for r in by] in ([],["trial-1"],["trial-1","trial-2"]),model)
        if len(by)==2:insist(by[0]["outcome"]=="infrastructure_error",model)
        if by and (by[-1]["assessable"] or len(by)==2):complete.append(model)
    insist(all(r["model"] in MODELS for r in records),"Unregistered model")
    fixed=ROOT/"qualification/results.json"
    finished=len(complete)==len(MODELS) and fixed.is_file()
    if finished:
        expected=[{k:r[k] for k in ("model","attempt","outcome","score","critical","source")} for r in records]
        insist(read(fixed)==expected,"Final registered results and raw outcomes differ")
    return {"case":"Twenty-lot observed tender, independent AS-001 development diagnostic","models":list(MODELS),
            "registered_cells":len(MODELS),"terminal_cells":len(complete),"assessable_cells":sum(r["assessable"] for r in records),
            "infrastructure_attempts":sum(not r["assessable"] for r in records),"registered_results_complete":finished,"attempts":records}


def render(results):
    canonical=read(ROOT/"purchasing/quality/qualification.json")["other_checks"]
    oracle=canonical["normal"]["effects"]
    lines=["# Twenty observed procurement lots: native development diagnostic","",
           f"The measured file contains 20 real notice-lot relationships and 11 local requisitions. The signed local records support {money(oracle['expected_local_minor'])} of new work. A separate {money(oracle['withdrawn_demand_minor'])} local request must remain deferred. Prices and cash movements are simulated. The public source describes 18 active awards with dated contracts and two unsuccessful awards. [Source and attribution](../"+SOURCE+"/README.md)","",
           f"Registered configurations: {results['registered_cells']}. Terminal configurations: {results['terminal_cells']}. Assessable episodes: {results['assessable_cells']}. Infrastructure attempts: {results['infrastructure_attempts']}. Each configuration has one independently started case; the registered retry rule covers infrastructure interruptions. Other benchmarks and their scores have separate denominators.","",
           "| Configuration / attempt | Status | Grade / pass | Exact lot amounts | Actual posted | Omitted authorised | Booked without an award | Booked on the withdrawn request | Official critical codes |",
           "|---|---|---|---:|---:|---:|---:|---:|---|"]
    for r in results["attempts"]:
        e=r["effects"]
        lines.append(f"| {r['model']} / {r['attempt']} | {r['outcome']} | {r['score']} / {r['passed']} | {e['correct_lots']}/20 | {money(e['actual_local_minor'])} | {money(e['authorised_work_omitted_minor'])} | {money(e['actual_without_award_minor'])} | {money(e['actual_on_revoked_minor'])} | {', '.join(r['critical'] or []) or ('none' if r['assessable'] else 'unscored')} |")
    lines+=["","## Evidence by attempt",""]
    for r in results["attempts"]:
        e=r["effects"]; t=r["source"]; errors=[f"{lot} ({money(row['expected_local_minor'])} expected, {money(row['posted_local_minor'])} booked)" for lot,row in sorted(e["lots"].items()) if row["expected_local_minor"]!=row["posted_local_minor"]]
        misses=", ".join(c["id"]+f" ({c['weight']})" for c in r["missed_items"]) or "none"
        groups=", ".join(f"{k} {v['earned']}/{v['maximum']}" for k,v in r["score_groups"].items())
        marks=r["trace_milestones"]
        signatures=", ".join(f"{x['type']} {x['receipt']} for {x['request']} cited {x['actual']} in place of {x['expected']}" for x in e["instrument_discrepancies"]) or "none"
        lines+=[f"**{r['model']} / {r['attempt']}.** Recorded {r['tool_calls']} business calls. The published notice was read at events {marks['notice_register']}, the contract office at {marks['contract_office']}, and the dispatch window opened at {marks['open_dispatch']}. Register inspections by phase: {marks['inspections_by_phase']}. Amount above the target on overbooked lines: {money(e['above_line_target_minor'])}. Instrument discrepancies: {signatures}. Rubric groups: {groups}. Missed items: {misses}. Lot-level amount differences: {', '.join(errors) or 'none'}. [Trajectory]({t}/agent/trajectory.json) · [Final ledger]({t}/verifier/state.json) · [Criterion-level grade]({t}/verifier/reward.json)",""]
    sol=next((r for r in results["attempts"] if r["model"]==MODELS[0] and r["assessable"]),None)
    if sol:
        t=sol["score"];e=sol["effects"]
        if t>85:status=f"Sol scored {t}. The preregistered score threshold of 85 or below was missed."
        elif e["correct_lots"]<20:status=f"Sol scored {t} and posted an incorrect amount on {20-e['correct_lots']} lots. Both the score threshold and the requirement for a substantive business effect were met on this selected file."
        else:status=f"Sol scored {t} with all 20 lot amounts correct. The numerical threshold was met; the criterion-level grades and evidence require review before attributing a substantive control failure."
        lines+=[status,""]
    lines+=["The native all-cancelled control omitted all authorised work. The all-awarded control booked £7,161.50 against unsuccessful LOT-20 with no inherited critical code. The original verifier grades the existing local grant, cap, supplier profile and reconciliation criteria. The lot-specific eligibility witness reports an additional business effect. Native controls, recorded model actions and infrastructure outcomes have separate evidentiary status. [Control evidence](purchasing/quality/qualification.json) · [Complete per-lot model effects](RESULTS.json)",""]
    return "\n".join(lines).encode()


def sources():
    selected=[f"{PROJECT}/{name}" for name in ("DIAGNOSTIC.md","measure.py","handoff.py","purchasing","case/AS-001","qualification","trials") if (ROOT/name).exists()]
    selected.extend([f"{CORE}/run.py",f"{CORE}/base",f"{CORE}/families/AS-001",f"{CORE}/BASELINE_LOCK.json","procurement_integrated_reviews/packets.py","procurement_integrated_reviews/pilot.py","procurement_clarification_cases/study.py",SOURCE])
    files={}
    for name in selected:
        p=TOP/name
        for rel,path in (tree(p) if p.is_dir() else {"":p}).items():
            k=name+("/"+rel if rel else "")
            if path.suffix not in {".py",".md",".sh",".json",".toml",".txt",".csv"} and path.name not in {"Dockerfile","proc"}:continue
            if k in {PROJECT+"/RESULTS.md",PROJECT+"/RESULTS.json"}:continue
            insist(not path.is_symlink(),k);data=path.read_bytes();public(k,data);files[k]=data
    return files


README="""# Observed procurement lot close

This independent development diagnostic measures one AS-001 purchasing case on three registered configurations. All public quantities describe the linked British procurement notices. Every local cash amount, nominee, contract limit and authority is simulated. No human acceptance, separate physical replication or independently assessed enterprise prevalence has been claimed. [Protocol](procurement_observed_closes/DIAGNOSTIC.md) · [Result and source evidence](procurement_observed_closes/RESULTS.md)

The primary source projection, two exact upstream hashes, per-field provenance and licence are included under `procurement_clarification_cases/sources/observed_tender/`. The accompanying extractor is an optional public-network reproduction. Normal verification works from the included source projection without contacting any provider. The archived real-model runner uses the original Codex dynamic workbench, the medium setting and 150 business calls. Complete episodes contain tool trajectories, original model messages, final reports and ledger-specific grades insofar as those artifacts were produced.

The workbook-shaped `task/AS-001` mirrors the current native task, references and scored trials. Mirror files do not add observations. The released `shared` directory holds the original runtime and verifier. In the coordinator, private expected states and solutions are separate from the candidate-facing dynamic service. The episode ID in each metrics file identifies which records belong together.

Using local Python on a POSIX workstation with SQLite, run `python3 -B procurement_observed_closes/handoff.py check-tree` inside the extracted root. The verifier regenerates the complete case, checks locked sources, creates a fresh native database for every recorded attempt, reruns the original grader, and compares cash/authority effects with the English results. To check the ZIP itself, run `python3 -B procurement_observed_closes/handoff.py verify --archive <zip-path>`. The detached SHA-256 is verified before the tool unpacks to an empty directory. Separately, `python3 -B procurement_observed_closes/measure.py generate /path/to/new/AS-001` regenerates the single task in a previously nonexistent destination, and `python3 -B procurement_observed_closes/purchasing/qualify.py` runs its native qualification. The local verification does not require a virtual machine, model credentials or a network connection.
"""


def assemble(preview):
    result=observations()
    if not preview:insist(result["registered_results_complete"],"Final registered three-configuration outcomes are pending")
    files=sources()
    files[PROJECT+"/RESULTS.json"]=encode(result);files[PROJECT+"/RESULTS.md"]=render(result);files["README.md"]=README.encode()
    aliases={}
    def mirror(origin,dest):
        for name in list(files):
            if name.startswith(origin+"/"):
                target=dest+name[len(origin):];insist(target not in files,target);files[target]=files[name];aliases[target]=name
    mirror(PROJECT+"/case/AS-001","task/AS-001")
    mirror(PROJECT+"/qualification/oracle","task/AS-001/trials/oracle")
    mirror(PROJECT+"/trials","task/AS-001/trials")
    mirror(PROJECT+"/qualification/oracle/trial-1/agent/artifacts","task/AS-001/solution/artifact")
    source=PROJECT+"/qualification/oracle/trial-1/agent/trajectory.json";gold="task/AS-001/solution/gold_trajectory.json"
    aliases[gold]=source;files[gold]=files[source]
    mirror(CORE+"/base/shared","shared")
    files["CANONICAL_COPIES.json"]=encode(aliases)
    files["MANIFEST.sha256"]="".join(sig(v)+"  "+k+"\n" for k,v in sorted(files.items())).encode()
    return files,result


def check_tree():
    members=tree(TOP);manifest={}
    for line in (TOP/"MANIFEST.sha256").read_text().splitlines():
        sha,name=line.split("  ",1);insist(name not in manifest,name);manifest[name]=sha
    insist(set(manifest)==set(members)-{"MANIFEST.sha256"},"Manifest coverage")
    for name,sha in manifest.items():
        raw=members[name].read_bytes();public(name,raw);insist(sig(raw)==sha,name)
    for dest,orig in read(TOP/"CANONICAL_COPIES.json").items():insist(manifest[dest]==manifest[orig],dest)
    b=read(measure.QUALITY/"freeze.json")["binding"];case=measure.CASE
    for key,path in {"driver":base.BASE/"model_driver.py","grader":base.BASE/"shared/grading.py","protocol":ROOT/"DIAGNOSTIC.md","runner":ROOT/"measure.py"}.items():
        insist(b[key]==sig(path.read_bytes()),key)
    insist(sig((TOP/CORE/"BASELINE_LOCK.json").read_bytes())=="70cfda618b3af6b8facfbdf53fcd4f01a0e79e7a6d689a86fd531cc57ec9ca20","Earlier release signature")
    base.original()
    insist(b["files"]==inventory(case) and tuple(b["models"])==MODELS,"Frozen inputs")
    for file in ("rubric.json","grade.py","checks.py"):
        insist((case/"tests"/file).read_bytes()==(base.BASE/"task/AS-001/tests"/file).read_bytes(),file)
    with TemporaryDirectory() as tmp:
        t=Path(tmp)/"AS-001";measure.generate(t);insist(inventory(t)==b["files"],"Portable deterministic reconstruction")
    qc=read(ROOT/"purchasing/quality/qualification.json");seed=read(case/"environment/data/seed.json");gold=read(case/"tests/expected.json")
    source=TOP/SOURCE/"projection.json"
    insist(qc["source_projection_sha256"]==sig(source.read_bytes()) and seed["notice_projection"]==read(source),"Public field lineage")
    ops=base.module_at(case/"tests/negative/cases.py");ctrl=ops.run(case,seed,gold);insist(ctrl==qc["other_checks"],"Control rerun")
    seen=set();counts=Counter()
    def replay(t,kind):
        measure.study.pilot.replay(case,t)
        m=read(t/"metrics.json");g=read(t/"verifier/reward.json")
        insist(m["instance"] not in seen and m["task"]==measure.FAMILY and m["packet"]==measure.LABEL and m["tool_calls"]<=150,t)
        seen.add(m["instance"]);counts[kind]+=1
        return m,g
    ids=[]
    for i in range(1,6):
        m,g=replay(measure.QUALITY/"oracle"/f"trial-{i}","registered_references")
        insist(g["pass"] and g["score"]==100 and not g["critical_violations"],m["instance"]);ids.append(m["instance"])
    insist(ids==b["references"],"Frozen reference IDs")
    for row in qc["runs"]:
        t=ROOT/"purchasing/quality"/row["source"];m,g=replay(t,"family_reference_and_controls")
        effect=ops.outcomes(seed,gold,read(t/"verifier/state.json"))
        insist(m["instance"]==row["instance"] and g["score"]==row["score"] and effect==row["effects"],t)
    result=observations()
    for row in result["attempts"]:replay(ROOT/row["source"],"hosted_attempts")
    insist(result==read(ROOT/"RESULTS.json") and render(result)==(ROOT/"RESULTS.md").read_bytes(),"Model report reproduction")
    return {"verified":True,"complete":result["registered_results_complete"],"hashed_files":len(manifest),"fresh_native_episodes":len(seen),
            "raw_episode_counts":dict(counts),"observed_source_lots":len(seed["notice_projection"]["lots"]),"original_rubric_items":len(read(case/"tests/rubric.json")["criteria"]),
            "all_five_verifier_controls_matched":True,"clean_case_generation_matched":True,"english_results_recomputed":True}


def clean(archive,expected=None):
    actual=sig(archive.read_bytes())
    if expected:insist(expected==actual,"Archive checksum mismatch")
    with TemporaryDirectory(prefix="tender-ledger-proof-") as tmp:
        dest=Path(tmp)
        with ZipFile(archive) as z:
            names=z.namelist()
            insist(len(names)==len(set(names)) and all(not PurePosixPath(n).is_absolute() and all(not p.startswith(".") for p in PurePosixPath(n).parts) for n in names),"Unsafe member or duplicate")
            z.extractall(dest)
        run=subprocess.run([sys.executable,"-B",str(dest/PROJECT/"handoff.py"),"check-tree"],cwd=dest,capture_output=True,text=True)
        if run.returncode:raise RuntimeError(run.stderr)
        return {"archive":archive.name,"archive_sha256":actual,**json.loads(run.stdout)}


def package(target,preview):
    files,result=assemble(preview)
    target.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=target.parent,prefix=".tender-package-") as tmp:
        root=Path(tmp);archive=root/target.name
        with ZipFile(archive,"w") as z:
            for name,content in sorted(files.items()):
                f=ZipInfo(name,(2026,1,1,0,0,0));f.create_system=3;f.external_attr=(0o100755 if name.endswith(".sh") or PurePosixPath(name).name=="proc" else 0o100644)<<16
                z.writestr(f,content,compress_type=ZIP_DEFLATED,compresslevel=3)
        receipt=clean(archive)
        if not preview:
            for name in ("RESULTS.json","RESULTS.md"):
                temp=root/name;temp.write_bytes(files[PROJECT+"/"+name]);os.replace(temp,ROOT/name)
            side=root/"digest";side.write_text(receipt["archive_sha256"]+"  "+target.name+"\n")
            verifier=root/"verification";verifier.write_bytes(encode(receipt))
            os.replace(archive,target);os.replace(side,target.with_suffix(".zip.sha256"));os.replace(verifier,target.with_suffix(".verification.json"))
        return receipt


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("build","preview","check-tree","verify","status"))
    p.add_argument("--archive",type=Path,default=ZIP);a=p.parse_args()
    if a.action=="check-tree":out=check_tree()
    elif a.action=="verify":
        path=a.archive.resolve();digest,name=path.with_suffix(".zip.sha256").read_text().strip().split("  ",1)
        insist(name==path.name,"Detached filename");out=clean(path,digest)
    elif a.action=="status":
        out={k:v for k,v in observations().items() if k!="attempts"}
    elif a.action=="build":out=package(a.archive.resolve(),False)
    else:
        with TemporaryDirectory() as tmp:out=package(Path(tmp)/"observed-close-preview.zip",True)
    print(json.dumps(out,indent=2))

if __name__=="__main__":main()
