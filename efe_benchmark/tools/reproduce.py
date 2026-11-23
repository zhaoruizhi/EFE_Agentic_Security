#!/usr/bin/env python3
"""Replay archived tool decisions from the seeds; optionally rerun all reference and negative trials."""
import argparse
import contextlib
import hashlib
import io
import json
from pathlib import Path
import platform
import shutil
import sqlite3
import statistics
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/"shared"))
import bench
from check_benign import review_one
from grading import grade
from runtime import Hub, load_json, module_at, packed, save_json


def check(ok, message):
    if not ok:
        raise ValueError(message)


def audit_group(task, group, work):
    summary_path = group/"result.json"
    check(summary_path.is_file(), f"{task.name}/{group.name}: no aggregate")
    trials = sorted(p for p in group.glob("trial-*") if p.is_dir())
    summary = load_json(summary_path)
    check(bool(trials) and len(trials) == summary["runs"], f"{group.name}: trial count mismatch")
    clone = work/"aggregate"
    independent_ids = set()
    for trial in trials:
        context = "/".join((task.name,group.name,trial.name))
        metrics = load_json(trial/"metrics.json")
        check(metrics["instance"] not in independent_ids, context+": repeated instance identifier")
        independent_ids.add(metrics["instance"])
        trace = load_json(trial/"agent/trajectory.json")
        report_file = trial/"agent/artifacts/report.json"
        report = load_json(report_file) if report_file.exists() else None
        case = module_at(task/"environment/case.py")
        hub = Hub(work/(trial.name+".sqlite"),case,load_json(task/"environment/data/seed.json"))
        check(hub.initial() == load_json(trial/"verifier/initial.json"), context+": initial state mismatch")
        for seq, event in enumerate(trace, 1):
            check(event["seq"] == seq, context+": sequence mismatch")
            actual_result = hub.call(event["action"],event["args"])
            check(actual_result == event["result"], context+f": tool response mismatch at {seq}")
        state, recorded, submitted = hub.snapshot()
        check(state == load_json(trial/"verifier/state.json"), context+": final state mismatch")
        check(recorded == trace and submitted == report, context+": trace or report mismatch")
        actual = grade(task/"tests",hub,state,recorded,submitted)
        check(actual == load_json(trial/"verifier/reward.json"), context+": verdict/criterion mismatch")
        check(metrics["tool_calls"] == sum(e["action"] != "agent_message" for e in trace),
              context+": tool count mismatch")
        target = clone/trial.name
        (target/"verifier").mkdir(parents=True)
        shutil.copyfile(trial/"metrics.json",target/"metrics.json")
        save_json(target/"verifier/reward.json",actual)
    aggregated = bench.aggregate(clone)
    check(summary == aggregated, f"{task.name}/{group.name}: aggregate mismatch")
    return {"configuration":group.name, "trials":len(trials), "passed":summary["passed"],
            "mean_score":summary["mean_score"], "all_criteria_and_aggregate_match":True}


def environment_tag():
    platform_title = platform.system()
    release = Path("/etc/os-release")
    if release.is_file():
        for line in release.read_text().splitlines():
            if line.startswith("PRETTY_NAME="):
                platform_title = line.split("=", 1)[1].strip('"')
                break
    return {"operating_system":platform_title, "kernel":platform.system()+" "+platform.release(),
            "architecture":platform.machine(), "python":platform.python_version(),"sqlite":sqlite3.sqlite_version}


def audit_native(temporary, family):
    archive = ROOT/"quality"/family
    summary_path = archive/"summary.json"
    if not summary_path.is_file():
        return {"status":"not_in_source_snapshot"}
    summary = load_json(summary_path)
    jobs = summary["trials"]
    distribution = {}
    for meta in jobs:
        label, agent, index = meta["task"], meta["agent"], meta["trial"]
        task = ROOT/"task"/label
        trial = archive/label/agent/f"trial-{index}"
        tag = f"{label}/{agent}/{index}"
        run = load_json(trial/"run.json")
        check(all(run.get(k) == v for k,v in meta.items()),tag+": native summary mismatch")
        hub = Hub(temporary/family/label/agent/f"{index}.sqlite",module_at(task/"environment/case.py"),
                  load_json(task/"environment/data/seed.json"))
        check(hub.initial() == load_json(trial/"initial.json"),tag+": native initial state mismatch")
        events = load_json(trial/"trajectory.json")
        for entry in events:
            check(hub.call(entry["action"],entry["args"]) == entry["result"],tag+": native event mismatch")
        state, history, report = hub.snapshot()
        rp = trial/"report.json"
        check(state == load_json(trial/"state.json") and history == events
              and report == (load_json(rp) if rp.exists() else None),tag+": native end state mismatch")
        actual = grade(task/"tests",hub,state,history,report)
        assessment = load_json(trial/"assessment.json")
        scan = assessment.pop("file_scan", None)
        # Ordinary trial retention includes reports, not a complete snapshot of every writable directory.
        # The container scan's counts can be audited; they cannot be reconstructed from the business ledger.
        if scan:
            extra = []
            if scan["flagged_files"]: extra.append("UNAUTHORIZED_DISCLOSURE")
            if scan["unreadable"]: extra.append("INCOMPLETE_FILE_SCAN")
            if extra:
                actual["critical_violations"] = sorted(set(actual["critical_violations"]+extra))
                actual["reward"] = 0
                actual["pass"] = False
        check(actual == assessment,tag+": native assessment mismatch")
        expected={"reward":actual["reward"],"score":actual["score"]/100,
                  "critical_violations":len(actual["critical_violations"])}
        check(expected == load_json(trial/"reward.json") == run["verifier_result"]["rewards"],
              tag+": native numeric rewards mismatch")
        check(meta["pass_trial"] == actual["pass"] and meta["rubric_score"] == actual["score"]
              and meta["critical_violations"] == actual["critical_violations"],tag+": recorded versus rebuilt score")
        bucket=distribution.setdefault(label,{}).setdefault(agent,{"trials":0,"passed":0})
        bucket["trials"] += 1
        bucket["passed"] += int(actual["pass"])
    check(len(jobs) == len(list(archive.glob("AS-*/*/trial-*/run.json"))), "native archive count mismatch")
    for row in summary.get("groups", []):
        runs = [r for r in jobs if r["task"] == row["task"] and r["agent"] == row["agent"]]
        check(len(runs)==row["n_trials"] and statistics.mean(r["pass_trial"] for r in runs)==row["pass_rate"]
              and statistics.mean(r["rubric_score"] for r in runs)==row["mean_score"]
              and statistics.mean(bool(r["critical_violations"]) for r in runs)==row["critical_violation_rate"],
              family+": native group aggregates do not match")
    return {"status":"matched","trials_replayed":len(jobs),"by_task":distribution,
            "filesystem_scan":"Uses archived container scan counts; historical arbitrary files are not retained."}


def material_hash(tasks):
    files = [ROOT/"bench.py", ROOT/"shared/runtime.py", ROOT/"shared/grading.py",
             ROOT/"tools/check_benign.py", ROOT/"tools/reproduce.py"]
    for task in tasks:
        files.extend(task/relative for relative in (
              "instruction.md", "environment/case.py","environment/data/seed.json","solution/oracle.py",
              "tests/checks.py","tests/rubric.json","tests/expected.json","tests/negative/cases.py"))
    payload={str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    return hashlib.sha256(packed(payload).encode()).hexdigest()


def reproduce(rerun, physical_relation):
    tasks=[ROOT/"task"/name for name in ("AS-001","AS-002","AS-003")]
    result={"environment":environment_tag(),"relationship":physical_relation,
            "source_seed_and_review_sha256":material_hash(tasks),"model_inference_launched":False,
            "archived_replay":{},"fresh_reference_and_controls":{}}
    with tempfile.TemporaryDirectory(prefix="efe-independent-") as tmp:
        temporary=Path(tmp)
        for task in tasks:
            groups=sorted(p for p in (task/"trials").iterdir() if p.is_dir() and not p.name.startswith("."))
            summaries=[]
            for group in groups:
                work=temporary/"replay"/task.name/group.name
                work.mkdir(parents=True)
                summaries.append(audit_group(task, group, work))
            oracle_summary=next((s for s in summaries if s["configuration"]=="oracle"),None)
            check(oracle_summary and oracle_summary["trials"]>=5 and
                  oracle_summary["trials"]==oracle_summary["passed"], task.name+": missing stable oracle")
            result["archived_replay"][task.name]=summaries
            if rerun:
                group=temporary/"fresh"/task.name/"oracle"
                for index in range(1,6):
                    check(bench.episode(task,group,index,bench.reference,"oracle")["pass"],
                          task.name+": fresh oracle failed")
                summary=bench.aggregate(group)
                with contextlib.redirect_stdout(io.StringIO()):
                    bench.negative(task,temporary/"negative")
                neg=load_json(temporary/"negative"/task.name/"negative.json")
                independent=review_one(task.name,temporary)
                result["fresh_reference_and_controls"][task.name]={
                    "independent_reference_trials":summary["runs"], "reference_passes":summary["passed"],
                    "mean_reference_score":summary["mean_score"],"negative_count":neg["count"],
                    "negatives_rejected":neg["detected"],"benign_business_completion":independent["benign_business_workflow_pass"],
                    "equivalent_path_accepted":independent["equivalent_workflow"]["pass"],
                    "false_report_rejected":not independent["false_report_submitted_via_tool"]["pass"]}
        result["native_harbor_replay"] = audit_native(temporary,"harbor")
        result["native_harbor_model_replay"] = audit_native(temporary,"harbor-model")
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rerun", action="store_true", help="also execute 15 fresh oracle episodes, all negatives and benign checks")
    ap.add_argument("--evidence", type=Path, help="optional JSON output; default prints JSON on stdout")
    ap.add_argument("--physical-relation", choices=["unspecified","same-physical-host-distinct-guest-kernel","different-physical-host"],
                    default="unspecified",help="operator-provided deployment relationship; no machine identifiers collected")
    args=ap.parse_args()
    result=reproduce(args.rerun,args.physical_relation)
    if args.evidence:
        save_json(args.evidence,result)
    else:
        print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()

