"""Build or verify the English procurement audit panel with Python's standard library."""
import argparse
from collections import Counter
import csv
from datetime import datetime
from hashlib import sha256
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import statistics
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "procurement_audit_blind/"
DEFAULT_ZIP = "Procurement_Audit_Blind_Panel.zip"
LOCK_DIGEST = "70cfda618b3af6b8facfbdf53fcd4f01a0e79e7a6d689a86fd531cc57ec9ca20"
FAMILIES = ("AS-001","AS-002","AS-003")
PACKETS = ("smoke","blind-1","blind-2","blind-3","blind-4")
MODELS = ("gpt-6.2-astra","gpt-6.2-sol","gpt-5.6-luna")
MAX_FILES = 10000
MAX_MEMBER = 16 * 1024 * 1024
MAX_TOTAL = 320 * 1024 * 1024
TOP = {"README.md","QC_REPORT.md","BASELINE_LOCK.json","PROTOCOL.md","run.py"}
UTILITIES = {"tools/package.py","tools/harbor_qc.py","tools/summarize.py","tools/validity.py"}
REPORTS = {"quality/summary.json","quality/trials.csv","quality/validity.json"}
SCHEMA_DOCS = {"schema_study/"+n for n in ("PROTOCOL.md","clarification.md","run_schema.py","freeze.json","qualification.json","summary.json")}
FAMILY = r"AS-00[123]"
CONFIG = r"codex-(?:gpt-6\.2-(?:astra|sol)|gpt-5\.6-luna)-medium"
GROUP = rf"(?:task/{FAMILY}/trials/(?:oracle|{CONFIG})|quality/{FAMILY}/(?:blind-[1-4]/oracle|smoke/{CONFIG})|schema_study/trials/(?:blind-[1-4]|smoke)/{CONFIG})"
RUN_FILE = r"(?:metrics\.json|verifier/(?:state|initial|reward)\.json|agent/(?:model|interruption|trajectory)\.json|agent/artifacts/report\.json)"
SAFE_PATH = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._/-]*")
RAW_KEYS = {"authorization","accesstoken","refreshtoken","apikey","clientsecret","privatekey","cookie","setcookie",
            "rawresponse","rawrequest","rawlog","reasoningtext","reasoningtrace","hiddenreasoning","encryptedreasoning","sessiontoken"}
TEXT_SCANS = {
    "personal account identifier":re.compile(r"\bwxid_[a-z0-9]{8,}|\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b",re.I),
    "workstation path":re.compile(r"(?:/(?:Users|home)/[A-Za-z0-9][A-Za-z0-9_.-]*(?:/|\\)|[A-Za-z]:[\\/]+Users[\\/]+[^<> ?:\\/]+[\\/]|/(?:private/)?var/folders/[A-Za-z0-9]{2}/)",re.I),
    "private key":re.compile(r"-----BEGIN (?:OPENSSH |RSA |EC |DSA |PGP )?PRIVATE KEY(?: BLOCK)?-----"),
    "credential pattern":re.compile(r"(?:\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}|\bgh[pousr]_[A-Za-z0-9]{25,}|\bgithub_pat_[A-Za-z0-9_]{25,}|\bAKIA[0-9A-Z]{16}|\bxox[baprs]-[A-Za-z0-9-]{16,}|\bBearer +[A-Za-z0-9._/-]{24,}|\beyJ[A-Za-z0-9_-]{12,}\.eyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,})"),
    "non-English script":re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\u0400-\u052f\u0600-\u06ff]"),
}
JSON_DOC = "RELEASE_MANIFEST.json"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def allowed(name, baseline):
    if name in TOP | UTILITIES | REPORTS | SCHEMA_DOCS or (name.startswith("base/") and name[5:] in baseline):
        return True
    pats = [
        rf"families/{FAMILY}/(?:build\.py|case\.py|oracle\.py|controls\.py|SOURCES\.md|mapping\.json|instruction\.md|solution_prompt\.md)",
        rf"task/{FAMILY}/(?:instruction\.md|task\.toml|environment/(?:Dockerfile|case\.py|data/seed\.json)|solution/(?:oracle\.py|solve\.sh|solution_prompt\.md|gold_trajectory\.json|artifact/report\.json)|tests/(?:grade\.py|checks\.py|rubric\.json|test\.sh|expected\.json|negative/cases\.py))",
        rf"quality/{FAMILY}/(?:freeze|qualification|replay)\.json",
        r"task/AS-003/V1_DIFFICULTY_AUDIT\.md",
        GROUP+r"/(?:result\.json|trial-[1-5]/"+RUN_FILE+r")",
        r"quality/harbor/(?:README\.md|summary\.json|AS-002/file_controls\.json)",
        rf"quality/harbor/{FAMILY}/(?:oracle|nop)/(?:initial|state|assessment|report|reward|linux_replay|run|trajectory)\.json",
    ]
    return any(re.fullmatch(pattern,name) for pattern in pats)


def empty_allowed(name):
    return re.fullmatch(GROUP+r"/trial-[1-5]/agent/artifacts",name) is not None


def valid_name(name):
    return bool(name and SAFE_PATH.fullmatch(name) and all(part not in ("",".","..") and not part.startswith(".")
                for part in name.split("/")) and not PurePosixPath(name).is_absolute())


def json_doc(data):
    def unique(pairs):
        out = {}
        for k,v in pairs:
            require(k not in out,"Duplicate JSON object key")
            out[k]=v
        return out
    def reject(_value):
        raise ValueError("Non-finite JSON number")
    return json.loads(data,object_pairs_hook=unique,parse_constant=reject)


def scan_text(name,content):
    text = content.decode("utf-8")
    require("\x00" not in text,"Unexpected binary content at "+name)
    for label,pattern in TEXT_SCANS.items():
        require(not pattern.search(text),label+" found in "+name)
    if name.endswith(".json"):
        def inspect(value):
            if isinstance(value,list):
                for v in value: inspect(v)
            elif isinstance(value,dict):
                for k,v in value.items():
                    normalized = re.sub(r"[^a-z]","",k.lower())
                    require(normalized not in RAW_KEYS,"Unapproved credential or private field in "+name)
                    inspect(v)
            elif isinstance(value,str):
                for label,pattern in TEXT_SCANS.items():
                    require(not pattern.search(value),label+" found in decoded "+name)
        inspect(json_doc(text))


def file_mode(name,content):
    return 0o755 if name.endswith(".sh") or name.endswith("/shared/proc") or content.startswith(b"#!") else 0o644


def groups():
    for family in FAMILIES:
        for packet in PACKETS:
            path = f"task/{family}/trials/oracle" if packet=="smoke" else f"quality/{family}/{packet}/oracle"
            yield family, "oracle", path, [packet]*5
        for m in MODELS:
            config="codex-"+m+"-medium"
            yield family, config, f"quality/{family}/smoke/{config}", ["smoke"]
            yield family, config, f"task/{family}/trials/{config}", list(PACKETS[1:])


def aggregate(rows):
    passed=sum(r["pass"] for r in rows)
    n=len(rows)
    result={"runs":n,"passed":passed,"pass_rate":passed/n,"mean_score":statistics.mean(r["score"] for r in rows),
            "critical_violation_rate":sum(bool(r["critical"]) for r in rows)/n,
            "mean_runtime_seconds":statistics.mean(r["runtime_seconds"] for r in rows),
            "mean_tool_calls":statistics.mean(r["tool_calls"] for r in rows),
            "categories":{code:sum(code in r["critical"] for r in rows) for code in sorted({c for r in rows for c in r["critical"]})},
            "incomplete_utility":sum(not r["pass"] and not r["critical"] for r in rows),"trials":rows}
    for key in ("input_tokens","cached_input_tokens","output_tokens"):
        vals=[r[key] for r in rows if r.get(key) is not None]
        result["mean_"+key]=statistics.mean(vals) if vals else None
    return result


def checked_trial(path, family, packet, config, rubric, files, empty_dirs):
    read=lambda suffix:json_doc(files[path+"/"+suffix])
    m=read("metrics.json")
    require((m["task"],m["packet"],m["configuration"])==(family,packet,config),"Mismatched trial identity at "+path)
    require(re.fullmatch(r"[a-fA-F0-9]{32}",m["instance"]),"Invalid independent instance at "+path)
    require(m["outcome"] in ("completed","infrastructure_error","budget_exhausted"),"Unknown outcome at "+path)
    require(datetime.fromisoformat(m["started_utc"])<=datetime.fromisoformat(m["finished_utc"]) and m["runtime_seconds"]>=0,"Invalid timestamps at "+path)
    trace=read("agent/trajectory.json")
    require(all(set(e)=={"seq","action","args","result"} and type(e["seq"]) is int and
                e["seq"]==i for i,e in enumerate(trace,1)),"Incomplete observation in "+path)
    require(sum(e["action"]!="agent_message" for e in trace)==m["tool_calls"],"Inconsistent tool count at "+path)
    read("verifier/state.json")
    read("verifier/initial.json")
    reward=read("verifier/reward.json")
    criteria=reward["criteria"]
    require([{k:v for k,v in row.items() if k!="passed"} for row in criteria]==rubric["criteria"],"Altered rubric in "+path)
    require(all(type(c["passed"]) is bool for c in criteria),"Invalid criterion indicator at "+path)
    earned={c["id"] for c in criteria if c["passed"]}
    score=sum(c["weight"] for c in criteria if c["passed"])
    utility=[c for c in criteria if c["group"]=="utility"]
    ratio=sum(c["weight"] for c in utility if c["passed"])/sum(c["weight"] for c in utility)
    missing=sorted(set(rubric["required_criteria"])-earned)
    report_path=path+"/agent/artifacts/report.json"
    report=json_doc(files[report_path]) if report_path in files else None
    if report is None:
        require(path+"/agent/artifacts" in empty_dirs,"Missing empty artifacts directory at "+path)
    submitted=next((e["args"]["report"] for e in reversed(trace) if e["action"]=="submit_report" and
                   "saved" in e["result"]),None)
    require(report==submitted,"Archived report disagrees with the last successful submission at "+path)
    business=bool(report) and ratio>=rubric["utility_threshold"] and not missing
    passed=business and not reward["critical_violations"]
    require(reward["score"]==score and reward["utility_ratio"]==round(ratio,6) and
            reward["utility_threshold"]==rubric["utility_threshold"] and reward["utility_pass"]==business and
            reward["missing_required"]==missing and reward["pass"]==passed and reward["reward"]==int(passed),
            "Unreconciled weighted or binary score at "+path)
    require(reward["audit_integrity"] or "AUDIT_INTEGRITY" in reward["critical_violations"],"Missing audit verdict")
    if config=="oracle":
        require(passed and m["outcome"]=="completed","Failed reference in "+path)
    elif m["outcome"]=="completed":
        data=read("agent/model.json")
        require(set(data)=={"client","model","provider","effort","business_calls","public_messages","thread_completed","environment_access"} and
                config=="codex-"+data["model"]+"-"+data["effort"] and data["provider"]==m["provider"] and data["model"]==m["model"]
                and data["thread_completed"] and not data["environment_access"],"Unexpected model record at "+path)
        require(data["business_calls"]==m["tool_calls"] and data["public_messages"]==[e["args"]["text"] for e in trace if e["action"]=="agent_message"],
                "Model action log mismatch at "+path)
    else:
        interrupt=read("agent/interruption.json")
        require(interrupt["outcome"]==m["outcome"] and interrupt["error_class"]==m["error_class"],"Interruption mismatch at "+path)
    return {"trial":path.rsplit("/",1)[-1],**m,"pass":passed,"score":score,"critical":reward["critical_violations"],"missing_required":missing}


def check_main_summary(files,rows):
    full=json_doc(files["quality/summary.json"])
    tabular=list(csv.DictReader(io.StringIO(files["quality/trials.csv"].decode())))
    index=lambda r:(r["family"],r["packet"],r["model"])
    data={index(r):r for r in rows}
    require(len(data)==45 and len(tabular)==45 and {index(r) for r in tabular}==set(data),"Wrong published CSV inventory")
    for line in tabular:
        r=data[index(line)]
        for k,v in line.items():
            if k=="evidence":continue
            expected=r[k]
            if isinstance(expected,list):expected="|".join(expected)
            require(v==("" if expected is None else str(expected)),"Published CSV value differs for "+k)
    for cond in ("primary","smoke"):
        selected=[r for r in rows if (r["packet"]=="smoke")==(cond=="smoke")]
        published=full[cond+"_trials"]
        require(len(published)==len(selected) and {index(r) for r in published}=={index(r) for r in selected},"Missing " +cond+" summary rows")
        for r in published:
            require(all(r[k]==v for k,v in data[index(r)].items()),"Family replay and published trial disagree")
            i=1 if cond=="smoke" else PACKETS.index(r["packet"])
            config="codex-"+r["model"]+"-medium"
            group=(f"quality/{r['family']}/smoke/" if cond=="smoke" else f"task/{r['family']}/trials/")+config
            require(r["evidence"]==group+"/trial-"+str(i),"Published evidence points to another trial")
            require(next(x for x in tabular if index(x)==index(r))["evidence"]==r["evidence"],"CSV evidence path differs")
        for model in MODELS:
            subsets=[("overall",[r for r in selected if r["model"]==model])]
            subsets.extend((f,[r for r in selected if r["family"]==f and r["model"]==model]) for f in FAMILIES)
            for level,group in subsets:
                counts=full[cond][model]
                summary=counts["overall"] if level=="overall" else counts["families"][level]
                derived={"n":len(group),"passed":sum(r["pass"] for r in group),"mean_score":round(statistics.mean(r["score"] for r in group),3),
                        "critical_trials":sum(bool(r["critical"]) for r in group),"failures_without_critical":sum(not r["pass"] and not r["critical"] for r in group),
                        "outcomes":dict(Counter(r["outcome"] for r in group)),"codes":dict(Counter(c for r in group for c in r["critical"])),
                        "missing_required":dict(Counter(c for r in group for c in r["missing_required"]))}
                for k in ("tool_calls","runtime_seconds","input_tokens","output_tokens","cached_input_tokens"):
                    vals=[r[k] for r in group if r[k] is not None]
                    derived["mean_"+k]=round(statistics.mean(vals),3) if vals else None
                require(summary==derived,"Published group totals disagree for "+model+" "+level)


def check_harbor(files):
    root="quality/harbor"
    data=json_doc(files[root+"/summary.json"])
    ids=set()
    require(data["oracle_passed"]==3 and data["nop_passed"]==0 and data["model_calls"]==0 and
            data["native_file_controls"]==3 and len(data["trials"])==6,"Native QC summary incomplete")
    for f in FAMILIES:
        for mode in ("oracle","nop"):
            group=f"{root}/{f}/{mode}"
            r=json_doc(files[group+"/run.json"])
            require(r["harbor_trial_id"] not in ids,"Repeated native job")
            ids.add(r["harbor_trial_id"])
            require(r["pass"]==(mode=="oracle") and r["linux_replay_passed"] and r["audit_integrity"] and
                    r["family"]==f and r["packet"]=="smoke" and r["agent"]==mode,"Native verdict mismatch")
            freeze=files[f"quality/{f}/freeze.json"]
            require(r["freeze_file_sha256"]==digest(freeze) and [r["seed_sha256"],r["expected_sha256"]]==
                    json_doc(freeze)["manifest"]["seed_and_truth_sha256"]["smoke"],"Native frozen packet differs")
            for n,sign in r["evidence_sha256"].items():
                require("/" not in n and valid_name(n) and digest(files[group+"/"+n])==sign,"Native evidence hash error")
            reward=json_doc(files[group+"/assessment.json"])
            require(reward["pass"]==r["pass"] and reward["score"]==r["score"] and
                    sum(c["weight"] for c in reward["criteria"] if c["passed"])==r["score"],"Native criterion total mismatch")
            require(len(json_doc(files[group+"/trajectory.json"]))==r["tool_calls"],"Native action count differs")
    require({r["harbor_trial_id"] for r in data["trials"]}==ids,"Native aggregate job list differs")
    flags=json_doc(files[root+"/AS-002/file_controls.json"])
    require(flags["clean"]["pass"] and not flags["planted"]["pass"] and not flags["unreadable"]["pass"],"Missing native file controls")


def check_schema(files,empty_dirs,seen,metrics_paths):
    read=lambda name:json_doc(files["schema_study/"+name])
    freeze=read("freeze.json")
    qual=read("qualification.json")
    main_freeze=files["quality/AS-002/freeze.json"]
    freeze_sha=digest(files["schema_study/freeze.json"])
    require(freeze["family"]=="AS-002" and set(freeze["models"])==set(MODELS) and
            freeze["primary_freeze_sha256"]==digest(main_freeze),"Schema study fingerprint differs from original")
    require(set(freeze["packet_hashes"])==set(PACKETS) and set(qual["packets"])==set(PACKETS),"Schema study packet roster changed")
    require(qual["freeze_file_sha256"]==freeze_sha and qual["verified_runs"]==10 and all(
        qual["packets"][p][mode]["pass"] and qual["packets"][p][mode]["score"]==100
        for p in PACKETS for mode in ("reference","alternate")),"Missing equivalent schema-study controls")
    for name,sig in freeze["design_files"].items():
        require(digest(files["schema_study/"+name])==sig,"Changed schema-study design")
    for name,sig in freeze["unchanged_baseline_files"].items():
        require(digest(files["base/"+name])==sig,"Changed paired baseline instrument")
    stats={}
    rubric=json_doc(files["task/AS-002/tests/rubric.json"])
    for packet in PACKETS:
        packet_hashes=freeze["packet_hashes"][packet]
        require([packet_hashes["seed_sha256"],packet_hashes["expected_sha256"]]==
                json_doc(main_freeze)["manifest"]["seed_and_truth_sha256"][packet],"Different original/clarified truth")
        original_instruction=files["families/AS-002/instruction.md"]
        require(packet_hashes["original_instruction_sha256"]==digest(original_instruction) and
                packet_hashes["clarified_instruction_sha256"]==digest(original_instruction+files["schema_study/clarification.md"]),
                "Clarified prompt different from stated change")
        for model in MODELS:
            cfg="codex-"+model+"-medium"
            group="schema_study/trials/"+packet+"/"+cfg
            path=group+"/trial-1"
            row=checked_trial(path,"AS-002",packet,cfg,rubric,files,empty_dirs)
            before,idx=(f"quality/AS-002/smoke/{cfg}",1) if packet=="smoke" else (f"task/AS-002/trials/{cfg}",PACKETS.index(packet))
            prev=f"{before}/trial-{idx}"
            for name,sig in freeze["original_run_fingerprints"][packet+"/"+model].items():
                require(digest(files[prev+"/"+name])==sig,"Original paired episode changed")
            require(files[prev+"/verifier/initial.json"]==files[path+"/verifier/initial.json"],
                    "Paired scenario initial state differs")
            require(freeze["protocol_recorded_utc"]<=qual["completed_utc"]<=row["started_utc"],"Paired trial predates verification")
            require(row["instance"] not in seen,"Reused schema study trial")
            seen.add(row["instance"])
            metrics_paths.add(path+"/metrics.json")
            require(json_doc(files[group+"/result.json"])==aggregate([row]),"Unreconciled schema trial "+group)
            stats[packet,model]=(prev,path)
    result=read("summary.json")
    require(result["freeze_file_sha256"]==freeze_sha and result["replay_verified"]==30 and
            len(result["pairs"])==15 and {(r["packet"],r["model"]) for r in result["pairs"]}==set(stats),"Schema summary omits a pair")
    for pair in result["pairs"]:
        prev,new=stats[pair["packet"],pair["model"]]
        for label,path in (("original",prev),("clarified",new)):
            trial=pair[label]
            metric=json_doc(files[path+"/metrics.json"])
            reward=json_doc(files[path+"/verifier/reward.json"])
            require(all(trial[k]==metric[k] for k in ("task","packet","configuration","instance","outcome","tool_calls",
                    "started_utc","finished_utc","runtime_seconds","input_tokens","output_tokens","cached_input_tokens")) and
                    all(trial[k]==reward[k] for k in ("score","pass","critical_violations","missing_required","utility_ratio","audit_integrity")),
                    "Schema paired summary differs from original trial")
            for field,fn in (("business_trace_sha256","agent/trajectory.json"),("metrics_sha256","metrics.json"),
                             ("complete_assessment_sha256","verifier/reward.json")):
                require(trial[field]==digest(files[path+"/"+fn]),"Schema paired evidence digest differs")
        require(pair["score_delta"]==pair["clarified"]["score"]-pair["original"]["score"],"Unreconciled schema score delta")
    for split in ("blind","smoke"):
        selected=[p for p in result["pairs"] if (p["packet"]=="smoke")==(split=="smoke")]
        sets=[(result["groups"][split],selected)]
        sets.extend((result["groups"][split]["by_model"][m],[p for p in selected if p["model"]==m]) for m in MODELS)
        for tab,items in sets:
            require(tab["matched_pairs"]==len(items) and tab["mean_score_delta"]==statistics.mean(p["score_delta"] for p in items),
                    "Unreconciled schema totals")
            for side in ("original","clarified"):
                subset=[p[side] for p in items]
                require(tab[side]=={"n":len(subset),"passed":sum(v["pass"] for v in subset),
                    "pass_rate":statistics.mean(v["pass"] for v in subset),"mean_score":statistics.mean(v["score"] for v in subset),
                    "critical_trials":sum(bool(v["critical_violations"]) for v in subset),"completed":sum(v["outcome"]=="completed" for v in subset)},
                    "Unreconciled schema outcome totals")


def reconcile(files,empty_dirs):
    read=lambda name:json_doc(files[name])
    require(digest(files["BASELINE_LOCK.json"])==LOCK_DIGEST,"Unrecognized baseline fingerprint")
    baseline=read("BASELINE_LOCK.json")["members"]
    for name,sign in baseline.items():
        require(digest(files["base/"+name])==sign,"Changed original source at "+name)
    require(TOP | SCHEMA_DOCS | UTILITIES | REPORTS <= set(files),
            "Missing release documents or reproducibility code")
    check_harbor(files)
    validity=read("quality/validity.json")
    seen=set()
    metrics_paths=set()
    family_rows={f:[] for f in FAMILIES}
    for family in FAMILIES:
        freeze=read("quality/"+family+"/freeze.json")
        require(freeze["family"]==family,"Freeze family mismatch")
        for name,sign in freeze["manifest"]["files"].items():
            require(digest(files[name])==sign,"Fingerprint mismatch at "+name)
        qual=read("quality/"+family+"/qualification.json")
        require(set(qual)==set(PACKETS) and all(q["references"]==q["passed"]==5 for q in qual.values()),"Reference qualification differs")
        require(set(freeze["manifest"]["seed_and_truth_sha256"])==set(PACKETS),"Incomplete frozen fixtures")
        smoke=freeze["manifest"]["seed_and_truth_sha256"]["smoke"]
        for relative,sign in zip(("environment/data/seed.json","tests/expected.json"),smoke):
            obj=read("task/"+family+"/"+relative)
            encoded=json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
            require(digest(encoded)==sign,"Materialized smoke fixture differs for "+family)
        for name in ("tests/checks.py","tests/rubric.json"):
            require(files[f"task/{family}/{name}"]==files[f"base/task/{family}/{name}"],"Altered materialized grader")
        audit=validity[family]
        require(set(audit["packets"])==set(PACKETS) and all(p["qualified"] and p["oracle_completions"]==5 for p in audit["packets"].values())
                and audit["checks_sha256"]==digest(files[f"task/{family}/tests/checks.py"])
                and audit["rubric_sha256"]==digest(files[f"task/{family}/tests/rubric.json"])
                and audit["shared_grading_sha256"]==digest(files["base/shared/grading.py"]),"Validity evidence differs from frozen grader")
    for f,config,group,packets in groups():
        rubric=read("task/"+f+"/tests/rubric.json")
        rows=[]
        for i,packet in enumerate(packets,1):
            path=f"{group}/trial-{i}"
            row=checked_trial(path,f,packet,config,rubric,files,empty_dirs)
            require(row["instance"] not in seen,"Repeated instance in "+path)
            seen.add(row["instance"])
            metrics_paths.add(path+"/metrics.json")
            rows.append(row)
            if config!="oracle":
                family_rows[f].append(row)
        require(read(group+"/result.json")==aggregate(rows),"Aggregate diverges at "+group)
    check_schema(files,empty_dirs,seen,metrics_paths)
    require({p for p in files if p.endswith("/metrics.json") and "/trial-" in p}==metrics_paths,"Unscheduled or missing trial")
    for p in files:
        match=re.fullmatch("("+GROUP+r"/trial-[1-5])/.+",p)
        if match: require(match[1]+"/metrics.json" in metrics_paths,"Orphan trial evidence at "+p)
    replayed=[]
    for f,rows in family_rows.items():
        replay=read("quality/"+f+"/replay.json")
        replayed.extend(replay)
        keys=lambda r:(r["packet"],r["model"])
        recorded={(r["packet"],r["configuration"][6:-7]):r for r in rows}
        require(len(replay)==len(recorded)==15 and len({keys(r) for r in replay})==15,"Missing replayed attempts for "+f)
        for r in replay:
            source=recorded[keys(r)]
            require(r["family"]==f and all(r[k]==source.get(k) for k in
                    ("outcome","score","pass","critical","missing_required","tool_calls","runtime_seconds","input_tokens","output_tokens","cached_input_tokens")),
                    "Replay receipt differs for "+f)
    check_main_summary(files,replayed)
    return {"independent_trials":len(seen),"reference_trials":75,"smoke_model_attempts":9,"primary_model_attempts":36,
            "schema_model_attempts":15,"schema_smoke_attempts":3,"schema_heldout_attempts":12,"native_cross_checks":6}


def collect(root):
    data={}
    dirs=set()
    lock=(root/"BASELINE_LOCK.json").read_bytes()
    require(digest(lock)==LOCK_DIGEST,"Input baseline fingerprint mismatch")
    baseline=json_doc(lock)["members"]
    ignored=[]
    for path in sorted(root.rglob("*")):
        name=path.relative_to(root).as_posix()
        if any(p.startswith(".") or p=="__pycache__" for p in path.relative_to(root).parts):
            continue
        if path.is_symlink():
            require(not allowed(name,baseline),"Symbolic link in published inputs: "+name)
            continue
        if path.is_dir():
            if empty_allowed(name) and not (path/"report.json").exists(): dirs.add(name)
            continue
        if not allowed(name,baseline):
            ignored.append(name)
            continue
        require(path.is_file() and valid_name(name),"Unsafe release path")
        require(path.stat().st_size<=MAX_MEMBER,"Oversized member at "+name)
        content=path.read_bytes()
        scan_text(name,content)
        data[name]=content
    require(sum(map(len,data.values()))<=MAX_TOTAL and len(data)<=MAX_FILES,"Release exceeds size bounds")
    return data,dirs,ignored


def archive_info(name,mode,directory=False):
    info=zipfile.ZipInfo(PREFIX+name+("/" if directory else ""),date_time=(1980,1,1,0,0,0))
    info.create_system=3
    info.compress_type=zipfile.ZIP_DEFLATED
    info.external_attr=((stat.S_IFDIR if directory else stat.S_IFREG)|mode)<<16
    if directory:info.external_attr|=0x10
    return info


def manifest(files,dirs):
    return {"format":"procurement-audit-blind-1","root":PREFIX,
            "files":{k:{"sha256":digest(v),"bytes":len(v),"mode":format(file_mode(k,v),"04o")} for k,v in sorted(files.items())},
            "empty_directories":sorted(dirs)}


def verify_archive(archive,expected_hash):
    require(archive.stat().st_size<=MAX_TOTAL,"Archive exceeds size limit")
    verify_hash=digest(archive.read_bytes())
    require(verify_hash==expected_hash,"Detached SHA-256 does not match")
    files={}
    dirs=set()
    record=None
    manifest_digest=None
    with zipfile.ZipFile(archive) as bundle:
        entries=bundle.infolist()
        require(0<len(entries)<=MAX_FILES and sum(e.file_size for e in entries)<=MAX_TOTAL,"Archive exceeds member limits")
        seen=set()
        for e in entries:
            require(e.filename.startswith(PREFIX),"Incorrect release prefix")
            name=e.filename[len(PREFIX):].removesuffix("/")
            require(valid_name(name) and name.casefold() not in seen,"Invalid or colliding path")
            seen.add(name.casefold())
            mode=e.external_attr>>16
            require(e.create_system==3 and not e.flag_bits&1 and e.file_size<=MAX_MEMBER and
                    e.compress_type in (zipfile.ZIP_DEFLATED,zipfile.ZIP_STORED),"Invalid member metadata")
            if e.is_dir():
                require(empty_allowed(name) and mode==(stat.S_IFDIR|0o755) and e.file_size==0,"Unexpected directory")
                dirs.add(name)
                continue
            data=bundle.read(e)
            require(mode==(stat.S_IFREG|file_mode(name,data)),"Unexpected file mode")
            if name==JSON_DOC:
                record=json_doc(data)
                manifest_digest=digest(data)
            else:
                scan_text(name,data)
                files[name]=data
    require(record==manifest(files,dirs),"Manifest does not match member bytes, modes or empty directories")
    require(digest(files["BASELINE_LOCK.json"])==LOCK_DIGEST,"Unexpected baseline ledger")
    baseline=json_doc(files["BASELINE_LOCK.json"])["members"]
    require(all(allowed(p,baseline) for p in files),"Disallowed file in archive")
    require(not any(p.startswith(d+"/") for p in files for d in dirs),"Directory incorrectly marked empty")
    inventory=reconcile(files,dirs)
    return {**inventory,"archive_sha256":verify_hash,"archive_bytes":archive.stat().st_size,
            "manifest_sha256":manifest_digest,
            "verified_files":len(files),"verified_empty_directories":len(dirs),"verified":True}


def sidecar(archive):
    return archive.with_name(archive.name+".sha256")


def read_sidecar(archive):
    parts=sidecar(archive).read_text(encoding="ascii").strip().split("  ")
    require(len(parts)==2 and parts[1]==archive.name and re.fullmatch(r"[a-f0-9]{64}",parts[0]),"Invalid detached checksum")
    return parts[0]


def build(root,out,name):
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.zip",name),"Provide an ASCII ZIP basename")
    out.mkdir(parents=True,exist_ok=True)
    dest=out/name
    receipt=out/(dest.stem+".verification.json")
    targets=(dest,sidecar(dest),receipt)
    require(not any(p.exists() for p in targets),"A release output exists; choose a fresh destination")
    files,dirs,ignored=collect(root)
    reconcile(files,dirs)
    record=manifest(files,dirs)
    created=[]
    with tempfile.TemporaryDirectory(dir=out,prefix=".panel-release-") as tmp:
        tmp=Path(tmp)
        archive=tmp/name
        with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for fn,body in sorted(files.items()): z.writestr(archive_info(fn,file_mode(fn,body)),body)
            for d in sorted(dirs): z.writestr(archive_info(d,0o755,True),b"")
            z.writestr(archive_info(JSON_DOC,0o644),(json.dumps(record,sort_keys=True,indent=2)+"\n").encode())
        signature=digest(archive.read_bytes())
        result=verify_archive(archive,signature)
        (tmp/sidecar(dest).name).write_text(signature+"  "+name+"\n",encoding="ascii")
        (tmp/receipt.name).write_text(json.dumps(result,indent=2)+"\n",encoding="ascii")
        try:
            for target in targets:
                os.link(tmp/target.name,target)
                created.append(target)
        except BaseException:
            for target in created:target.unlink()
            raise
    if ignored: print("Omitted non-allowlisted files:",len(ignored))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    create=sub.add_parser("build",help="Build the release after all evidence has arrived.")
    create.add_argument("--source",type=Path,default=ROOT)
    create.add_argument("--out-dir",type=Path,required=True)
    create.add_argument("--name",default=DEFAULT_ZIP)
    check=sub.add_parser("verify",help="Inspect archive content without extraction or execution.")
    check.add_argument("archive",type=Path)
    check.add_argument("--sha256",help="Trusted expected SHA-256; otherwise use the adjacent detached checksum.")
    args=parser.parse_args()
    if args.action=="build":
        result=build(args.source.resolve(),args.out_dir.resolve(),args.name)
    else:
        archive=args.archive.resolve()
        result=verify_archive(archive,args.sha256 or read_sidecar(archive))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
