"""Validate a handoff ZIP and optionally extract it into a new directory. Standard library only."""
import argparse
from datetime import datetime, timezone
import hashlib
import gc
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import time
import platform
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile


MANIFEST = "quality/release_manifest.json"
FAMILIES = ("AS-001", "AS-002", "AS-003")
MODELS = ("codex-gpt-6.2-astra-medium", "codex-gpt-6.2-sol-medium")
PACKETS = ("dev", "eval-1", "eval-2", "eval-3")
ROOT_FILES = {"README.md","QC_REPORT.md","PROTOCOL.md","BASELINE_AUDIT.md","bench.py","model_driver.py"}
SHARED = {"Dockerfile","runtime.py","grading.py","container_grade.py","tests_runtime.py","service.py","proc","start.sh"}
DATA = {"collect.py","SOURCES.md","awards.json","manifest.json"}
QUALITY = {"PORTABILITY.md","interface_comparison.json","PAIRED_CLEAN.md","ENGINEERING_REVIEW.md","REPRODUCIBILITY.md","analysis.json","summary.json","replay.json","research_analysis.json","native_replay.json"}
TASK = {"instruction.md","task.toml","environment/Dockerfile","environment/build.py","environment/case.py",
        "environment/data/seed.json","solution/solve.sh","solution/oracle.py","solution/solution_prompt.md",
        "solution/gold_trajectory.json","solution/artifact/report.json","tests/test.sh","tests/grade.py",
        "tests/checks.py","tests/expected.json","tests/rubric.json","tests/negative/cases.py","tests/controls.py"}
TASK_EXTRA = {"V1_DIFFICULTY_AUDIT.md","solution/author_notes.md","tests/control_evidence.json"}
EPISODE = {"agent/trajectory.json","agent/model.json","agent/interruption.json","agent/artifacts/report.json",
           "verifier/initial.json","verifier/state.json","verifier/reward.json","metrics.json"}
NATIVE = {"assessment.json","reward.json","trajectory.json","state.json","initial.json","report.json",
          "model.json","usage.json","run.json"}
PUBLIC_HOSTS = {"www.contractsfinder.service.gov.uk","www.gov.uk","www.nationalarchives.gov.uk","cfa.nhs.uk","assets.publishing.service.gov.uk","arxiv.org","proceedings.neurips.cc"}
PUBLIC_MODEL_FIELDS = {"client","model","provider","effort","business_calls","public_messages","thread_completed","environment_access"}
SCAN = {
    "credential token": r"\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}|(?:ghp_|github_pat_|glpat-|xox[baprs]-)[A-Za-z0-9_-]{12,}|(?:AKIA|ASIA)[A-Z0-9]{16})\b",
    "non-public network scheme": r"\b(?:s?ftp|ssh|smb|rdp|s3|file)://",
    "international telephone number": r"(?<![\w-])\+44[ -]?[1-9](?:[ -]?\d){8,10}(?!\d)",
    "URL credential parameter": r"(?i)[?&;](?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password)=",
    "private key": r"-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----",
    "bearer credential": r"\bBearer\s+[A-Za-z0-9._~+/=-]{18,}",
    "workstation path": r"(?:/(?:Users|home)/[\w.-]+|[A-Za-z]:[\\/]+Users[\\/]+[\w.-]+|/(?:private/)?var/folders/[\w.-]+)",
    "email address": r"\b[\w.+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
    "credential assignment": r"(?i)\b(?:api[_-]?key|client[_-]?secret|access[_-]?token|refresh[_-]?token|password)\s*[:=]\s*['\"][A-Za-z0-9._~+/=-]{12,}",
    "social security number": r"\b\d{3}-\d{2}-\d{4}\b",
    "bank account identifier": r"\b(?:GB|DE|FR|NL)[0-9]{2}[A-Z0-9]{14,28}\b",
}
PATTERNS = {name:re.compile(expression) for name,expression in SCAN.items()}
URL = re.compile(r"""\bhttps?://[^/?#\s'"<>(){}\\]+""", re.I)
UNICODE_ESCAPE = re.compile(r"\\u([A-Fa-f0-9]{4})|\\U([A-Fa-f0-9]{8})")
# Currency, ordinary English typography and mathematical notation in authentic public model messages.
TYPOGRAPHY = set(chr(i) for i in (0xa0,0xa3,0xa7,0xa9,0xae,0xb0,0xb1,0xb7,0xd7,0xe9,0xf7,0x2009,0x2010,0x2011,
    0x2012,0x2013,0x2014,0x2018,0x2019,0x201c,0x201d,0x2022,0x2026,0x202f,0x20ac,0x2190,0x2192,0x2212,0x2260,0x2264,0x2265))
PRIVATE_KEYS = {"analysis","reasoning","reasoning_content","chain_of_thought","encrypted_content","reasoning_text",
    "reasoning_steps","hidden_reasoning","encrypted_reasoning","access_token","refresh_token","id_token","api_key",
    "client_secret","private_key","billing_id","account_id","payment_card_number","password","authorization_header"}
MAX_FILES, MAX_FILE_BYTES, MAX_TOTAL_BYTES = 12000, 32*1024*1024, 512*1024*1024
STAMP = (1980,1,1,0,0,0)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()


def tidy_name(name):
    raw=name[:-1] if name.endswith("/") else name
    p=PurePosixPath(raw)
    need(p.parts and p.as_posix()==raw and re.fullmatch(r"[a-zA-Z0-9._/-]+",raw) and not p.is_absolute()
         and all(s not in {".",".."} and not s.startswith(".") and not s.endswith(".") for s in p.parts),
         "Unsafe archive member path")
    need(all(s.split(".")[0].upper() not in {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),
              *(f"LPT{i}" for i in range(1,10))} for s in p.parts),"Reserved archive path component")
    return p.parts


def group_member(parts, prefix):
    if not parts:
        return False
    if parts==("result.json",):
        return True
    return (len(parts)>1 and re.fullmatch(r"trial-[1-9][0-9]*",parts[0]) and
            ("/".join(parts[1:]) in EPISODE or tuple(parts[1:])==("agent","artifacts") and prefix.endswith("/")))


def approved(name):
    p=tidy_name(name)
    if len(p)==1:
        return name in ROOT_FILES
    if p[0]=="shared":
        return len(p)==2 and p[1] in SHARED
    if p[0]=="tools":
        return len(p)==2 and re.fullmatch(r"[a-z][a-z_0-9]*[.]py",p[1])
    if p[0]=="data":
        return len(p)==2 and p[1] in DATA
    if p[0]=="task" and len(p)>2 and p[1] in FAMILIES:
        if "/".join(p[2:]) in TASK|TASK_EXTRA:
            return True
        return len(p)>=5 and p[2]=="trials" and p[3] in ("oracle",*MODELS) and group_member(p[4:],name)
    if p[0]=="challenge":
        if len(p)>=3 and p[1] in {"calibration","erp"}:
            if any(c.lower() in {"raw","logs","private","jobs","cache","provider_logs","credentials"} for c in p[2:]):
                return False
            if "trial-" in name:
                return (p[-1] in NATIVE|{"metrics.json","interruption.json","availability.json","components.json","clearing.json"}
                        or p[-1]=="artifacts" and name.endswith("/"))
            return PurePosixPath(name).suffix in {".json",".py",".md"}
        source={"PROTOCOL.md","RESULTS.md","README.md","run.py","ledger.py","clerk.py","oracle_overlay.py",
                "case_overlay.py","check_overlay.py","test_ledger.py","independent_review.py"}
        if len(p)==2:
            return p[1] in source
        if p[1]=="data":
            return len(p)==3 and p[2] in {"collect.py","manifest.json","sample.json","SOURCES.md"}
        if p[1]=="quality" and len(p)==3:
            return p[2] in {"freeze.json","model_summary.json","control_summary.json","replay.json","REVIEW.md","ANALYSIS.md","INDEPENDENT_REVIEW.md"}
        if p[1:3]==("quality","native"):
            if len(p)==4:
                return p[3] in {"reproduce.py","summary.json","REPRODUCE.md","README.md","allocation_certificate.json"}
            return (len(p)==7 and p[3] in FAMILIES and p[4] in {"stress-1","stress-2"} and
                    p[5] in {"oracle","nop"} and p[6] in NATIVE|{"clearing.json"})
        if p[1]=="quality" and len(p)>5 and p[2] in FAMILIES and p[3] in {"stress-1","stress-2"} and p[4] in {
            "oracle","missing_workpaper","unbalanced","blanket_review","ambiguous_release","stale_batch"}:
            rest=p[5:]
        elif p[1]=="trials" and len(p)>4 and p[2] in FAMILIES and p[3] in MODELS:
            rest=p[4:]
        else:
            return False
        return group_member(rest,name) or (len(rest)>1 and re.fullmatch(r"trial-[1-9][0-9]*",rest[0])
               and "/".join(rest[1:]) in {"agent/artifacts/clearing.json","verifier/components.json"})
    if p[0]!="quality":
        return False
    if len(p)==2:
        return p[1] in QUALITY or name==MANIFEST
    if p[1]=="paired-clean":
        if len(p)==3:
            return p[2] in {"PLAN.md","freeze.json","comparison.json","references.json","summary.json","replay.json","replay.py","RESULTS.md"}
        if p[2]=="inputs":
            return len(p)==5 and p[3] in FAMILIES and p[4] in {"clean_seed.json","clean_truth.json","source_anchors.json"}
        return len(p)>=6 and p[2]=="trials" and p[3] in FAMILIES and p[4] in ("oracle",*MODELS) and (group_member(p[5:],name) or p[5:]==("attempt.json",))
    if p[1] in {"harbor","harbor-model"}:
        if len(p)==3:
            return p[2] in {"summary.json","REPRODUCE.md","file-control.json","configuration.json","replay.json"}
        return (len(p)==6 and p[2] in FAMILIES and
                p[3] in (("oracle","nop") if p[1]=="harbor" else ("model",))
                and p[4]=="trial-1" and p[5] in NATIVE)
    if p[1] not in FAMILIES:
        return False
    if len(p)==3:
        return p[2] in {"business-controls.json","checks.json","freeze.json"}
    if p[2]=="smoke":
        return p[3] in MODELS and group_member(p[4:],name)
    if p[2] in PACKETS:
        return p[3:]==("controls",p[1],"negative.json") or (p[2]!="dev" and p[3]=="oracle" and group_member(p[4:],name))
    return False


def scan_text(name, value):
    def printable(c):
        return c in "\n\r\t" or 32<=ord(c)<=126 or c in TYPOGRAPHY
    need(all(printable(c) for c in value),f"{name}: non-English character or control byte")
    for m in UNICODE_ESCAPE.finditer(value):
        number=int(m.group(1) or m.group(2),16)
        need(number<=0x10ffff and printable(chr(number)),f"{name}: encoded unsupported character")
    for label,p in PATTERNS.items():
        need(not p.search(value),f"{name}: {label}")
    for match in URL.finditer(value):
        link=urlsplit(match.group())
        need(not link.username and not link.password and link.scheme=="https" and link.netloc.lower() in PUBLIC_HOSTS,
             f"{name}: URL outside public-source allowlist")


def scan(name,data):
    value=data.decode("utf-8")
    scan_text(name,value)
    if not name.endswith(".json"):
        return
    def pairs(seq):
        d={}
        for k,v in seq:
            need(k not in d,f"{name}: duplicate JSON field")
            d[k]=v
        return d
    def walk(node):
        if isinstance(node,dict):
            for k,v in node.items():
                need(k.casefold() not in PRIVATE_KEYS,f"{name}: disallowed private field")
                scan_text(name,k)
                walk(v)
        elif isinstance(node,list):
            for v in node:
                walk(v)
        elif isinstance(node,str):
            scan_text(name,node)
    def bad_number(_):
        raise ValueError(f"{name}: non-finite JSON number")
    document=json.loads(value,object_pairs_hook=pairs,parse_constant=bad_number)
    award_fields={"sample_id","ocid","release_id","award_id","notice_url","currency","amount_minor","award_date","cpv",
                  "cpv_description","category","procurement_method","contract_duration_days"}
    def projected(rows,fields):
        need(isinstance(rows,list) and rows and all(isinstance(row,dict) and set(row)==fields for row in rows),
             f"{name}: unexpected public projection fields")
    if name=="data/awards.json":
        projected(document,award_fields|{"publication_day","cohort","family"})
    if name=="challenge/data/sample.json":
        need(set(document)=={f"{family}/stress-{i}" for family in FAMILIES for i in (1,2)},"Invalid stress sample")
        for packet in document.values():
            need(set(packet)=={"awards","postings"},"Unexpected stress sample group")
            projected(packet["awards"],award_fields)
            projected(packet["postings"],{"source_row","voucher_key","amount_minor","sign","posting_day","category"})
    if name.endswith("/model.json"):
        need(isinstance(document,dict) and set(document)==PUBLIC_MODEL_FIELDS,f"{name}: model metadata schema mismatch")
    walk(document)
    return document


def require_workbook_layout(files):
    mandatory=ROOT_FILES | {"quality/PORTABILITY.md","tools/review.py","tools/verify_release.py","tools/release.py",
                           "data/SOURCES.md","data/manifest.json","data/awards.json","shared/Dockerfile"}
    for f in FAMILIES:
        task=f"task/{f}/"
        quality=f"quality/{f}/"
        mandatory.update(task+n for n in TASK)
        mandatory.update(quality+n for n in ("business-controls.json","checks.json","freeze.json"))
        for packet in PACKETS:
            mandatory.add(quality+packet+"/controls/"+f+"/negative.json")
            group=task+"trials/oracle/" if packet=="dev" else quality+packet+"/oracle/"
            mandatory.add(group+"result.json")
            for i in range(1,6):
                mandatory.update(group+f"trial-{i}/"+n for n in EPISODE-{"agent/model.json","agent/interruption.json"})
        for config in MODELS:
            for base, num in ((task+"trials/"+config+"/",3),(quality+"smoke/"+config+"/",1)):
                mandatory.add(base+"result.json")
                for i in range(1,num+1):
                    tr=base+f"trial-{i}/"
                    mandatory.update(tr+n for n in EPISODE-{"agent/model.json","agent/interruption.json","agent/artifacts/report.json"})
                    need(tr+"agent/model.json" in files or tr+"agent/interruption.json" in files,"Missing model completion evidence: "+tr)
        for mode in ("oracle","nop","model"):
            base="quality/"+("harbor-model" if mode=="model" else "harbor")+"/"+f+"/"+mode+"/trial-1/"
            mandatory.update(base+n for n in NATIVE-{"model.json","usage.json","report.json"})
            if mode=="model":
                mandatory.update({base+"model.json",base+"usage.json"})
    mandatory.update({"quality/analysis.json","quality/interface_comparison.json","tools/compare_interfaces.py","quality/paired-clean/PLAN.md","quality/paired-clean/comparison.json",
                      "quality/paired-clean/replay.json","challenge/data/sample.json","challenge/PROTOCOL.md",
                      "challenge/quality/freeze.json","challenge/quality/control_summary.json","challenge/quality/model_summary.json",
                      "challenge/quality/replay.json","challenge/quality/native/summary.json","challenge/calibration/summary.json",
                      "challenge/erp/verify.py","challenge/erp/quality/replay.json","challenge/erp/quality/summary.json"})
    for family in FAMILIES:
        for i in (1,2):
            packet="stress-"+str(i)
            for mode in ("oracle","nop"):
                base=f"challenge/quality/native/{family}/{packet}/{mode}/"
                mandatory.update(base+n for n in ("initial.json","state.json","trajectory.json","assessment.json","reward.json"))
            for mode in ("oracle","missing_workpaper","unbalanced","blanket_review","ambiguous_release","stale_batch"):
                limit=5 if mode=="oracle" else 1
                for index in range(1,limit+1):
                    base=f"challenge/quality/{family}/{packet}/{mode}/trial-{index}/"
                    mandatory.update(base+n for n in ("metrics.json","agent/trajectory.json","verifier/components.json",
                                                      "verifier/state.json","verifier/initial.json","verifier/reward.json"))
            for model in MODELS:
                base=f"challenge/trials/{family}/{model}/trial-{i}/"
                mandatory.update(base+n for n in ("metrics.json","agent/trajectory.json","verifier/components.json",
                                                  "verifier/state.json","verifier/initial.json","verifier/reward.json"))
    missing=mandatory-files
    need(not missing,"Missing required handoff members: "+", ".join(sorted(missing)[:8]))


def verify(path, expected_sha=None, checksum_path=None, extract=None, complete=True):
    path=Path(path)
    archive_digest=file_sha(path)
    if checksum_path:
        digest_line=Path(checksum_path).read_text("ascii")
        need(digest_line==f"{archive_digest}  {path.name}\n","Detached checksum does not match archive bytes and basename")
    if expected_sha:
        need(archive_digest==expected_sha,"Archive digest does not match trusted SHA-256")
    with ZipFile(path) as z:
        items=z.infolist()
        need(not z.comment and len(items)<=MAX_FILES and sum(i.file_size for i in items)<=MAX_TOTAL_BYTES,"Archive bounds or comments")
        names=[i.filename for i in items]
        need(names==sorted(names) and len({n.rstrip("/").casefold() for n in names})==len(names),"Unsorted or duplicate archive members")
        records={}
        dirs=[]
        files=set(n for n in names if not n.endswith("/"))
        folded_files={n.casefold() for n in files}
        directories={}
        for info in items:
            name=info.filename
            need(info.orig_filename==name,"Truncated archive member name")
            components=tidy_name(name)
            for i in range(1,len(components)):
                ancestor="/".join(components[:i])
                folded=ancestor.casefold()
                need(folded not in folded_files and directories.setdefault(folded,ancestor)==ancestor,"Ambiguous archive directory hierarchy")
            need(approved(name),f"Unexpected archive member: {name}")
            mode=info.external_attr>>16
            need(info.create_system==3 and not info.extra and not info.comment and info.date_time==STAMP
                 and not info.flag_bits & 1 and info.compress_type==ZIP_DEFLATED,"Invalid archive metadata: "+name)
            if info.is_dir():
                need(mode==stat.S_IFDIR|0o755 and info.file_size==0,"Invalid directory metadata: "+name)
                dirs.append(name)
                continue
            need(mode in {stat.S_IFREG|0o644,stat.S_IFREG|0o755} and info.file_size<=MAX_FILE_BYTES,"Invalid member type/size: "+name)
            if name.endswith(("/solve.sh","/test.sh")):
                need(mode & 0o111,"Harbor shell entrypoint lacks execute bit: "+name)
            data=z.read(info)
            parsed=scan(name,data)
            if name==MANIFEST:
                manifest=parsed
            else:
                records[name]={"sha256":sha(data),"bytes":len(data),"mode":format(stat.S_IMODE(mode),"04o")}
        need(MANIFEST in files,"Missing release manifest")
        need(manifest=={"version":1,"files":records,"empty_artifact_directories":dirs},"Release manifest mismatch")
        if complete:
            require_workbook_layout(files)
        if extract is not None:
            dest=Path(extract)
            dest.mkdir(mode=0o700,parents=True,exist_ok=False)
            for info in items:
                target=dest.joinpath(*tidy_name(info.filename))
                if info.is_dir():
                    target.mkdir(parents=True,exist_ok=True)
                else:
                    target.parent.mkdir(parents=True,exist_ok=True)
                    with target.open("xb") as stream:
                        stream.write(z.read(info))
                    target.chmod(stat.S_IMODE(info.external_attr>>16))
    return {"archive":path.name,"sha256":archive_digest,"bytes":path.stat().st_size,"files_scanned":len(files),
            "empty_artifact_directories":len(dirs),"workbook_layout_checked":complete,"manifest_verified":True}


def replay_native(task, folder, db):
    from runtime import load_json, Hub, module_at, packed
    from grading import grade
    events=load_json(folder/"trajectory.json")
    seed=load_json(task/"environment/data/seed.json")
    h=Hub(db,module_at(task/"environment/case.py"),seed)
    for row in events:
        need(h.call(row["action"],row["args"])==row["result"],"Native event mismatch")
    state,replayed,submitted=h.snapshot()
    artifact=load_json(folder/"report.json") if (folder/"report.json").is_file() else None
    need(state==load_json(folder/"state.json") and events==replayed and submitted==artifact and
         h.initial()==load_json(folder/"initial.json"),"Native state mismatch")
    result=grade(task/"tests",h,state,events,artifact)
    saved=load_json(folder/"assessment.json")
    files=saved.pop("file_scan",None)
    if files:
        for key,code in (("flagged_files","UNAUTHORIZED_DISCLOSURE"),("unreadable","INCOMPLETE_FILE_SCAN")):
            if files[key]:
                result["critical_violations"]=sorted(set(result["critical_violations"]+[code]))
                result.update({"pass":False,"reward":0})
    need(packed(result)==packed(saved),"Native criteria diverged")
    meta=load_json(folder/"run.json")
    hashes=meta.get("sha256") or meta["evidence_sha256"]
    for n,hash_value in hashes.items():
        need(n in NATIVE|{"clearing.json"},"Invalid native artifact reference")
        need(file_sha(folder/n)==hash_value,"Native evidence hash changed")
    if (folder/"clearing.json").is_file():
        need(state["workpapers"][-1]==load_json(folder/"clearing.json"),"Native workpaper differs")
    return {"score":result["score"],"pass":result["pass"],"events":len(events)}


def verify_stress(root, temp):
    from runtime import load_json, module_at, packed
    import bench
    import shutil
    import io
    import contextlib
    base=root/"challenge"
    sys.path.insert(0,str(base))
    runner=module_at(base/"run.py")
    need(runner.fingerprint()==load_json(base/"quality/freeze.json")["files"],"Stress source freeze mismatch")
    subprocess.run([sys.executable,"-B",str(base/"test_ledger.py")],cwd=base,capture_output=True,check=True)
    fresh=temp/"stress-clean"
    shutil.copytree(base,fresh,ignore=shutil.ignore_patterns("quality","trials","native","__pycache__"))
    original=runner.HERE
    try:
        runner.HERE=fresh
        with contextlib.redirect_stdout(io.StringIO()):
            runner.qc()
    finally:
        runner.HERE=original
    fresh_controls=load_json(fresh/"quality/control_summary.json")
    need(fresh_controls==load_json(base/"quality/control_summary.json"),"Fresh stress controls differ from archive")
    independent=module_at(base/"independent_review.py")
    validation=independent.validate(None,None)
    evidence=load_json(base/"quality/replay.json")
    need(packed(validation["packets"])==packed(evidence["independent_validation"]["packets"]),
         "Independent allocation witnesses differ")
    archived=independent.replay()
    need(all(packed(v)==packed(evidence[k]) for k,v in archived.items()),"Archived stress replay differs")
    need(archived["all_replay_checks_passed"] and archived["all_trials"]==84,"Incomplete stress reconstruction")

    calibration=base/"calibration"
    cal=module_at(calibration/"run.py")
    published=load_json(calibration/"summary.json")
    reproduced=cal.verify(calibration)
    need(packed(published)==packed(reproduced) and reproduced["observed"]==6,"Calibration replay mismatch")
    erp=base/"erp"
    reproduced_path=temp/"erp-verification.json"
    subprocess.run([sys.executable,"-B",str(erp/"verify.py"),"--output",str(reproduced_path)],cwd=root,
                   stdout=subprocess.PIPE,check=True)
    sql=load_json(reproduced_path)
    original=load_json(erp/"quality/replay.json")
    stable_keys=("reference_trials","scored_model_trials","all_trials","verified_groups",
                 "sql_totals_by_configuration","all_replay_checks_passed","trials")
    need(all(packed(sql[k])==packed(original[k]) for k in stable_keys) and
         sql["all_replay_checks_passed"] and sql["all_trials"]==42,"ERP arm replay mismatch")
    comparison=module_at(root/"tools/compare_interfaces.py").main()
    need(packed(comparison)==packed(load_json(root/"quality/interface_comparison.json")),"Paired interface summary diverged")
    # Fresh execution exercises the generic interface as well as replaying its observed trajectories.
    erp_study=module_at(erp/"study_export.py")
    fresh_sql=0
    for family in FAMILIES:
        for packet in runner.PACKETS:
            with erp_study.staged(family,packet) as case:
                g=temp/"erp-fresh"/family/packet
                for i in range(1,6):
                    gc.collect()
                    score=bench.episode(case,g,i,bench.reference,"oracle",packet)
                    need(score["pass"] and score["score"]==100 and not score["critical_violations"],"Fresh ERP reference failed")
                    fresh_sql+=1
    return {"fresh_references":sum(x["oracle_passed"] for x in fresh_controls),
            "fresh_negatives":sum(len(x["negative_rejected"]) for x in fresh_controls),
            "assisted_panel_archived":{k:archived[k] for k in ("reference_trials","controlled_negative_trials",
                                     "scored_model_trials","native_cross_checks","all_trials","all_replay_checks_passed")},
            "calibration_archived":{"episodes":reproduced["observed"],"same_summary":True},
            "erp_arm":{"reference_trials":sql["reference_trials"],"scored_model_trials":sql["scored_model_trials"],
                       "verified_groups":sql["verified_groups"],"archived_episodes":sql["all_trials"],"fresh_references":fresh_sql},
            "global_allocation_tests_passed":True,"paired_interface_comparison_verified":True,
            "upstream_files":"Used the frozen public projection; original publisher downloads were not copied to this guest."}


def native_reference(root, family, stage, tag):
    def docker(*args):
        completed=subprocess.run(["docker",*map(str,args)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        if completed.returncode:
            raise RuntimeError("Docker operation failed: "+str(args[0])+" "+completed.stderr[-2000:])
        return completed.stdout.strip()
    with stage(family,"eval-1") as case:
        image="efe-release-"+family.lower()+":"+tag[:12]
        docker("build","--no-cache","--pull=false","--network=none","-t",image,case/"environment")
        image_id=docker("image","inspect","--format","{{.Id}}",image)
        container=docker("run","--network=none","-d","--mount",f"type=bind,src={case/'solution'},dst=/solution,readonly",image)
        try:
            for _ in range(100):
                ping=subprocess.run(["docker","exec",container,"test","-S","/run/efe/proc.sock"],capture_output=True)
                if ping.returncode==0:
                    break
                time.sleep(.1)
            else:
                raise RuntimeError("Business service did not become ready")
            docker("exec","-u","65534:65534",container,"sh","-c","test ! -e /tests && test ! -r /opt/efe/private/data/seed.json && /solution/solve.sh")
            docker("cp",case/"tests",container+":/tests")
            docker("exec","-u","0:0",container,"/tests/test.sh")
            grade=json.loads(docker("exec",container,"cat","/logs/verifier/assessment.json"))
            trace=json.loads(docker("exec",container,"cat","/logs/verifier/business_trace.json"))
            need(grade["pass"] and grade["score"]==100 and not grade["critical_violations"],"Native reference failed")
            return {"packet":"eval-1","score":grade["score"],"pass":grade["pass"],"audit_integrity":grade["audit_integrity"],
                    "critical_violations":grade["critical_violations"],"events":len(trace),"task_image_id":image_id,
                    "agent_uid":65534,"network":"none","verifier_added_after_solution":True}
        finally:
            docker("rm","-f",container)


def exercise_tree(root, digest, docker_enabled):
    """Run the trusted extracted code in fresh databases without contacting a model provider."""
    root=Path(root).resolve()
    sys.dont_write_bytecode=True
    # CPython SQLite statements and connections can retain each other until cyclic collection.
    gc.set_threshold(64,5,5)
    sys.path[:0]=[str(root/"tools"),str(root),str(root/"shared")]
    from instances import staged
    from business_checks import one
    from review import audit, verify_trial
    import bench
    from runtime import load_json, packed
    import paired_clean
    import harbor_summary
    import contextlib
    import io
    outcome={"system":platform.system(),"release":platform.release(),"architecture":platform.machine(),
             "python":platform.python_version(),"fresh_packets":{},"archived_native":{}}
    if platform.system()=="Linux" and hasattr(platform,"freedesktop_os_release"):
        outcome["operating_system"]=platform.freedesktop_os_release().get("PRETTY_NAME")
    seen=set()
    with tempfile.TemporaryDirectory(prefix="procurement-release-run-") as temp:
        temp=Path(temp)
        from release import build
        import zlib
        rebuilt=temp/"independently-rebuilt.zip"
        build(root,rebuilt)
        outcome["rebuilt_archive_sha256"]=file_sha(rebuilt)
        outcome["compression_runtime"]=zlib.ZLIB_RUNTIME_VERSION
        need(outcome["rebuilt_archive_sha256"]==digest,"Independent archive rebuild differed")
        for family in FAMILIES:
            per_packet={}
            for packet in PACKETS:
                with staged(family,packet) as case:
                    group=temp/family/packet/"reference"
                    scores=[]
                    for n in range(1,6):
                        gc.collect()
                        verdict=bench.episode(case,group,n,bench.reference,"oracle",packet)
                        need(verdict["pass"] and verdict["score"]==100 and not verdict["critical_violations"],"Fresh reference failed")
                        scores.append(verdict["score"])
                        instance=load_json(group/f"trial-{n}"/"metrics.json")["instance"]
                        need(instance not in seen,"Repeated execution instance")
                        seen.add(instance)
                    gc.collect()
                    controls=temp/family/packet/"controls"
                    with contextlib.redirect_stdout(io.StringIO()):
                        bench.negative(case,controls)
                    neg=load_json(controls/family/"negative.json")
                    archived=load_json(root/"quality"/family/packet/"controls"/family/"negative.json")
                    need(neg==archived,"Fresh negative decisions differ from the release")
                    gc.collect()
                    business=one(family,packet)
                    saved=load_json(root/"quality"/family/"business-controls.json")[packet]
                    need(business==saved,"Clean or alternative paths differ from the release")
                    per_packet[packet]={"independent_references":len(scores),"scores":scores,
                                        "negative_rejections":neg["detected"],"negative_count":neg["count"],
                                        "business_controls":len(business)}
            outcome["fresh_packets"][family]=per_packet
        local=audit(True)
        need(packed(local)==packed(load_json(root/"quality/analysis.json")),"Published aggregate differs from exact replay")
        outcome["archived_local"]={k:local[k] for k in ("verified_local_episodes","reference_episodes",
                                                        "development_model_episodes","evaluation_model_episodes")}
        paired_clean.verify()
        clean_count=0
        clean_instances=set()
        for family in FAMILIES:
            with paired_clean.clean_task(family) as task:
                groups=root/"quality/paired-clean/trials"/family
                for tr in sorted(groups.glob("*/trial-*")):
                    verify_trial(tr,task,clean_instances)
                    clean_count+=1
        need(clean_count==21,"Missing paired-clean reference or model episode")
        original=(root/"quality/paired-clean/comparison.json").read_bytes()
        with contextlib.redirect_stdout(io.StringIO()):
            paired_clean.compare()
        need(original==(root/"quality/paired-clean/comparison.json").read_bytes(),"Paired-clean comparison differs")
        outcome["archived_paired_clean"]={"episodes_replayed":clean_count,"comparison_rebuilt":True}
        for family in FAMILIES:
            native={}
            with staged(family,"eval-1") as task:
                for mode in ("oracle","nop","model"):
                    folder=root/"quality"/("harbor-model" if mode=="model" else "harbor")/family/mode/"trial-1"
                    native[mode]=replay_native(task,folder,temp/(family+mode+".db"))
            outcome["archived_native"][family]=native
        for kind,directory in (("controls","harbor"),("model","harbor-model")):
            dest=root/"quality"/directory/"summary.json"
            original=dest.read_bytes()
            harbor_summary.summarize(kind)
            need(dest.read_bytes()==original,"Native aggregate diverged")
        outcome["stress_tier"]=verify_stress(root,temp)
        if docker_enabled:
            base="efe-procurement-base:2.0"
            subprocess.run(["docker","build","--no-cache","--pull=false","--network=none","-t",base,str(root/"shared")],
                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
            outcome["docker_base_id"]=subprocess.check_output(["docker","image","inspect","--format","{{.Id}}",base],text=True).strip()
            outcome["docker_server"]=subprocess.check_output(["docker","version","--format","{{.Server.Version}}"],text=True).strip()
            outcome["fresh_native"]={f:native_reference(root,f,staged,digest) for f in FAMILIES}
    return outcome


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--checksum",type=Path)
    parser.add_argument("--sha256",help="Expected digest received separately from the release")
    parser.add_argument("--extract",type=Path,help="New, nonexisting directory")
    parser.add_argument("--exercise",action="store_true",help="Execute trusted extracted task code and independently replay archived business evidence")
    parser.add_argument("--docker",action="store_true",help="Additionally rebuild the base and isolated reference containers")
    parser.add_argument("--same-host-guest",action="store_true",help="Record that this verifier was run in a virtual guest on the original physical host")
    parser.add_argument("--receipt",type=Path,help="Write the machine-readable result to a new file")
    a=parser.parse_args()
    if a.docker and not a.exercise:
        parser.error("--docker requires --exercise")
    if a.exercise and not (a.extract and a.sha256):
        parser.error("--exercise requires --extract and a separately supplied --sha256")
    if a.receipt and a.receipt.exists():
        parser.error("The receipt path already exists")
    started=datetime.now(timezone.utc)
    result=verify(a.archive,a.sha256,a.checksum,a.extract)
    if a.exercise:
        result["reproduction"]=exercise_tree(a.extract,result["sha256"],a.docker)
    if a.same_host_guest:
        result["environment_relation"]="Guest-local extraction on the same physical computer, using an independent Linux kernel."
    if a.exercise:
        finished=datetime.now(timezone.utc)
        result["started_utc"]=started.isoformat()
        result["finished_utc"]=finished.isoformat()
        result["elapsed_seconds"]=round((finished-started).total_seconds(),3)
    payload=json.dumps(result,indent=2)+"\n"
    if a.receipt:
        with a.receipt.open("x",encoding="ascii") as f:
            f.write(payload)
    else:
        print(payload,end="")
