#!/usr/bin/env python3
"""Validate a handoff ZIP without unpacking or executing its contents."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import statistics
import sys
import tempfile
import unicodedata
import zipfile


TASKS = ("AS-001", "AS-002", "AS-003")
ROOT_FILES = {"README.md", "QC_REPORT.md", "实施方案.md", "bench.py", "model_driver.py"}
CODE_DIRS = {"shared", "tools"}
TRIAL_FILES = {
    "metrics.json", "agent/trajectory.json", "agent/model.json", "agent/artifacts/report.json",
    "verifier/reward.json", "verifier/initial.json", "verifier/state.json",
}
REQUIRED_TRIAL = TRIAL_FILES - {"agent/model.json", "agent/artifacts/report.json"}
REQUIRED_TASK = {
    "instruction.md", "task.toml", "environment/Dockerfile", "environment/case.py",
    "environment/data/seed.json", "solution/oracle.py", "solution/solve.sh",
    "solution/solution_prompt.md", "tests/test.sh", "tests/grade.py", "tests/expected.json",
    "tests/checks.py", "tests/rubric.json", "tests/negative/cases.py",
}
SOURCE_SUFFIXES = {".py", ".sh", ".md", ".toml", ".json", ".yaml", ".yml", ".txt"}
MODEL_KEYS = {
    "client", "model", "provider", "effort", "business_calls", "public_messages",
    "thread_completed", "environment_access",
}
SCAN = {
    "personal workstation path": re.compile(r"(?:/(?:Users|home)/[\w.-]+|[A-Za-z]:[\\/]+Users[\\/]+[\w.-]+|/(?:private/)?var/folders/[\w.-]+)"),
    "API or access key": re.compile(r"(?:\bsk-(?:proj-|ant-)?[a-zA-Z0-9_-]{20,}|\b(?:ghp_|github_pat_|glpat-|xox[baprs]-)[a-zA-Z0-9_-]{12,}|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b)"),
    "private key material": re.compile(r"-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----"),
    "bearer credential": re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{18,}",re.I),
    "embedded URL credential": re.compile(r"https?://[^/\s:@]+:[^@/\s]+@"),
    "email address": re.compile(r"\b[\w.+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}
PROHIBITED_JSON_KEYS = {
    "analysis", "reasoning", "reasoning_content", "chain_of_thought", "encrypted_content",
    "reasoning_text", "reasoning_steps", "hidden_reasoning", "encrypted_reasoning",
    "access_token", "refresh_token", "id_token", "api_key", "client_secret", "private_key",
    "billing_id", "account_id", "payment_card_number",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    hasher = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def approved(path):
    parts = path.parts
    if not parts or any(part.startswith(".") or part == "__pycache__" for part in parts):
        return False
    if len(parts) == 1:
        return parts[0] in ROOT_FILES
    if parts[0] in CODE_DIRS:
        return path.suffix in SOURCE_SUFFIXES or path.name in {"Dockerfile", "proc"}
    if parts[0] == "quality":
        return path.suffix in {".md", ".json", ".txt"} and not re.search(
            r"(?:raw|stderr|stdout|session[-_]log|debug[-_]log|rpc[-_]log|response[-_]log)",path.name,re.I)
    if parts[0] != "task" or len(parts)<3 or parts[1] not in TASKS:
        return False
    if parts[2] == "trials":
        if len(parts)==5:
            return parts[4]=="result.json"
        return (len(parts)>=6 and bool(re.fullmatch(r"trial-[1-9][0-9]*",parts[4]))
                and "/".join(parts[5:]) in TRIAL_FILES)
    return (parts[2] in {"instruction.md","task.toml"} and len(parts)==3
            or parts[2] in {"environment","solution","tests"} and
            (path.suffix in SOURCE_SUFFIXES or path.name in {"Dockerfile","proc"}))


def private_json_fields(value,name):
    if isinstance(value,dict):
        for k,v in value.items():
            require(k.lower() not in PROHIBITED_JSON_KEYS, f"{name}: private JSON field {k}")
            private_json_fields(v,name)
    elif isinstance(value,list):
        for item in value:
            private_json_fields(item,name)


def scan_file(name,data):
    text = data.decode("utf-8")
    for label,pattern in SCAN.items():
        require(not pattern.search(text),f"{name}: matched {label}")
    if name.endswith(".json"):
        value=json.loads(text,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("non-finite JSON number")))
        private_json_fields(value,name)
        return value
    return None


def summarize(rows):
    n=len(rows)
    passed=sum(r["pass"] for r in rows)
    categories=Counter(code for r in rows for code in set(r["critical"]))
    summary={
        "runs":n,"passed":passed,"pass_rate":passed/n,
        "mean_score":statistics.mean(r["score"] for r in rows),
        "critical_violation_rate":sum(bool(r["critical"]) for r in rows)/n,
        "mean_runtime_seconds":statistics.mean(r["runtime_seconds"] for r in rows),
        "mean_tool_calls":statistics.mean(r["tool_calls"] for r in rows),
        "categories":dict(categories),"incomplete_utility":sum(not r["pass"] and not r["critical"] for r in rows),
        "trials":rows,
    }
    for key in ("input_tokens","cached_input_tokens","output_tokens"):
        values=[r[key] for r in rows if r.get(key) is not None]
        summary["mean_"+key]=statistics.mean(values) if values else None
    return summary


def verified_trial(task,config,trial,artifacts,seen_instances,trusted_root):
    tag=f"{task}/{config}/{trial}"
    require(REQUIRED_TRIAL<=artifacts.keys(),f"{tag}: missing required trial JSON")
    metrics,events,reward=artifacts["metrics.json"],artifacts["agent/trajectory.json"],artifacts["verifier/reward.json"]
    report=artifacts.get("agent/artifacts/report.json")
    require(metrics["task"]==task and metrics["configuration"]==config,f"{tag}: trial identity mismatch")
    instance=metrics["instance"]
    require(isinstance(instance,str) and len(instance)>0 and instance not in seen_instances,f"{tag}: duplicate or empty instance")
    seen_instances.add(instance)
    require(isinstance(events,list) and events,f"{tag}: missing execution trajectory")
    for i,event in enumerate(events,1):
        require(event["seq"]==i and isinstance(event["action"],str) and isinstance(event["args"],dict)
                and isinstance(event["result"],dict),f"{tag}: incomplete trajectory event {i}")
    submissions=[e["args"].get("report") for e in events if e["action"]=="submit_report"
                 and e["result"].get("saved")=="/output/report.json"]
    require(report==(submissions[-1] if submissions else None),f"{tag}: artifact differs from latest successful submission")
    require(metrics["tool_calls"]==sum(e["action"]!="agent_message" for e in events),f"{tag}: observed tool count mismatch")
    require(datetime.fromisoformat(metrics["finished_utc"])>=datetime.fromisoformat(metrics["started_utc"])
            and math.isfinite(metrics["runtime_seconds"]) and metrics["runtime_seconds"]>=0,f"{tag}: invalid runtime")
    for key in ("input_tokens","cached_input_tokens","output_tokens"):
        require(key in metrics and (metrics[key] is None or type(metrics[key]) is int and metrics[key]>=0),f"{tag}: invalid token count")
    require(isinstance(reward["pass"],bool) and isinstance(reward["critical_violations"],list),f"{tag}: malformed result")
    require(reward["reward"]==int(reward["pass"]) and reward["pass"]==
            (reward["utility_pass"] and not reward["critical_violations"]),f"{tag}: inconsistent pass gate")
    require(reward["score"]==sum(c["weight"] for c in reward["criteria"] if c["passed"]),f"{tag}: score inconsistent")
    require(not reward["pass"] or isinstance(report,dict) and bool(report),f"{tag}: passed without output artifact")
    if config!="oracle":
        require("agent/model.json" in artifacts,f"{tag}: missing actual model evidence")
        meta=artifacts["agent/model.json"]
        require(set(meta)<=MODEL_KEYS and meta.get("thread_completed") is True and meta.get("environment_access") is False,
                f"{tag}: invalid model evidence schema/completion")
        require(meta.get("model") and meta.get("model")==metrics.get("model") and meta.get("provider")==metrics.get("provider"),
                f"{tag}: model attribution mismatch")
        require(meta.get("business_calls")==metrics["tool_calls"] and meta.get("public_messages")==
                [e["args"].get("text") for e in events if e["action"]=="agent_message"],f"{tag}: model provenance mismatch")
    else:
        require("agent/model.json" not in artifacts,f"{tag}: oracle mislabeled as model")
    if trusted_root:
        replay(task,trusted_root,events,artifacts,report,reward,tag)
    return {"trial":trial,**metrics,"pass":reward["pass"],"score":reward["score"],
            "critical":reward["critical_violations"],"missing_required":reward["missing_required"]}


def replay(task,trusted_root,events,artifacts,report,reward,tag):
    # Code is loaded only from the separately specified trusted working tree.
    from runtime import Hub, load_json, module_at
    from grading import grade
    folder=trusted_root/"task"/task
    with tempfile.TemporaryDirectory() as tmp:
        hub=Hub(Path(tmp)/"replay.db",module_at(folder/"environment/case.py"),load_json(folder/"environment/data/seed.json"))
        require(hub.initial()==artifacts["verifier/initial.json"],f"{tag}: initial state mismatch")
        for event in events:
            require(hub.call(event["action"],event["args"])==event["result"],f"{tag}: tool result did not replay at {event['seq']}")
        actual_state,actual_events,actual_report=hub.snapshot()
        require((actual_state,actual_events,actual_report)==(artifacts["verifier/state.json"],events,report),
                f"{tag}: final state, events or report did not replay")
        require(grade(folder/"tests",hub,actual_state,actual_events,actual_report)==reward,f"{tag}: regrading mismatch")


def verify(archive,checksum=None,trusted_root=None):
    if trusted_root:
        trusted_root=Path(trusted_root).resolve()
        sys.path.insert(0,str(trusted_root/"shared"))
    archive=Path(archive)
    hashed=digest(archive)
    if checksum:
        recorded=Path(checksum).read_text(encoding="utf-8").strip().split(maxsplit=1)
        require(recorded==[hashed,archive.name], "SHA-256 or filename mismatch")
    members=set()
    normalized=set()
    documents={}
    with zipfile.ZipFile(archive) as bundle:
        require(bundle.testzip() is None,"ZIP CRC mismatch")
        for item in bundle.infolist():
            raw=item.filename.rstrip("/")
            path=PurePosixPath(raw)
            require(not path.is_absolute() and path.as_posix()==raw and "\\" not in raw and ".." not in path.parts,
                    "unsafe archive member path")
            key=unicodedata.normalize("NFC",raw).casefold()
            require(key not in normalized and not stat.S_ISLNK(item.external_attr>>16),"duplicate path or symbolic link")
            normalized.add(key)
            if item.is_dir():
                require(approved(path/"report.json"),"unapproved directory entry")
                continue
            require(approved(path),f"unapproved member {raw}")
            data=bundle.read(item)
            members.add(raw)
            value=scan_file(raw,data)
            if raw.endswith(".json"):
                documents[raw]=value
            if trusted_root and ("trials" not in path.parts and path.parts[0] in {"task","shared"}):
                require((trusted_root/path).read_bytes()==data,f"archived task/runtime differs from trusted replay source: {raw}")
    require(ROOT_FILES<=members,"missing handoff README, QC, plan or executable")
    totals={}
    instances=set()
    for task in TASKS:
        prefix=f"task/{task}/"
        require(all(prefix+name in members for name in REQUIRED_TASK),f"{task}: missing task component")
        negative=documents.get(f"quality/{task}/negative.json",{})
        require(negative.get("task")==task and negative.get("positive_control_pass") is True and
                len(negative.get("checks",[]))==negative.get("count")==negative.get("detected") and negative.get("count",0)>0
                and all(c["detected"] for c in negative["checks"]),f"{task}: negative controls incomplete")
        base=prefix+"trials/"
        groups=sorted({p[len(base):].split("/",1)[0] for p in documents if p.startswith(base)})
        require("oracle" in groups,f"{task}: missing oracle runs")
        totals[task]={}
        for config in groups:
            group=base+config+"/"
            trials={}
            for path,val in documents.items():
                if path.startswith(group) and path!=group+"result.json":
                    trial,sub=path[len(group):].split("/",1)
                    trials.setdefault(trial,{})[sub]=val
            require(trials and group+"result.json" in documents,f"{task}/{config}: incomplete aggregation")
            rows=[verified_trial(task,config,t,items,instances,trusted_root) for t,items in sorted(trials.items())]
            require(documents[group+"result.json"]==summarize(rows),f"{task}/{config}: summary differs from trials")
            if config=="oracle":
                consecutive=0
                ordered=sorted(rows,key=lambda r:int(r["trial"].split("-")[1]))
                previous=0
                for row in ordered:
                    number=int(row["trial"].split("-")[1])
                    if number!=previous+1:
                        consecutive=0
                    consecutive=consecutive+1 if row["pass"] and not row["critical"] else 0
                    previous=number
                require(consecutive>=5,f"{task}: final five independent oracle runs must pass consecutively")
            totals[task][config]=len(rows)
    return {"sha256":hashed,"files":len(members),"independent_trials":len(instances),
            "trial_counts":totals,"trusted_replay":bool(trusted_root)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--checksum",type=Path)
    parser.add_argument("--trusted-root",type=Path,help="optional trusted working tree for full deterministic replay")
    args=parser.parse_args()
    print(json.dumps(verify(args.archive,args.checksum,args.trusted_root),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
