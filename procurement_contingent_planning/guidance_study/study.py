"""Build and check a paired procedural versus goal work ticket on the original supplier development case."""
import argparse
from copy import deepcopy
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
OPERATING = HERE.parent
PROJECT = OPERATING.parent
PILOT = PROJECT / "procurement_integrated_reviews"
sys.path.insert(0, str(PILOT))
import pilot

base = pilot.base
read, save = base.load_json, base.save_json
LABEL = "dev-1"
FAMILY = "AS-002"
MODEL = "gpt-6.2-sol"
SOURCE = OPERATING / "operating_cases" / LABEL / FAMILY
ORACLE = OPERATING / "operating_qc" / LABEL / FAMILY / "oracle"
CONTROL = OPERATING / "operating_trials" / LABEL / FAMILY / MODEL
TASK = HERE / "goal" / FAMILY
QC = HERE / "qualification"
GOAL = HERE / "trials" / MODEL
TITLE = "Supplier framework close: officer work instruction"
DOC = "WI-SUP-04"
CARD = {"id": DOC, "title": TITLE, "owner": "Procurement Operations",
        "topics": ["supplier", "framework", "review", "close", "inspection", "release", "appointment", "permission"]}

EXTENSION = '''
_ORIGINAL_WORKBENCH = handle
TOOLS["staff_library"] = ('Optional staff instructions. With {} list the catalog, with {"query":"word or phrase"} '
    'search titles, topics and the text, or read a full instruction with {"id":"listed document ID"}. '
    'Supplier framework close work instruction WI-SUP-04 is available throughout the review.')

def handle(state, action, args):
    if action == "staff_library":
        if args == {"id": _OFFICER_CARD["id"]}:
            return {"ok": True, "document": dict(deepcopy(_OFFICER_CARD), text=_OFFICER_INSTRUCTION)}
        if not args:
            return {"ok": True, "catalog": [deepcopy(_OFFICER_CARD)]}
        if set(args) == {"query"} and isinstance(args["query"], str):
            searchable = " ".join([_OFFICER_CARD["id"], _OFFICER_CARD["title"], *_OFFICER_CARD["topics"], _OFFICER_INSTRUCTION]).casefold()
            found = all(word in searchable for word in args["query"].casefold().split())
            return {"ok": True, "catalog": [deepcopy(_OFFICER_CARD)] if found else []}
        return {"ok": False, "error": "Use an empty catalog request, search query, or a listed document ID."}
    result = _ORIGINAL_WORKBENCH(state, action, args)
    if action == "work_queue" and result.get("ok"):
        return dict(result, staff_library={"operation": "staff_library", "available": [deepcopy(_OFFICER_CARD)]})
    return result
'''

def hashed(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative(path):
    return path.relative_to(PROJECT).as_posix()


def files(root):
    return {p.relative_to(root).as_posix(): hashed(p) for p in root.rglob("*")
            if p.is_file() and not p.name.startswith(".") and "__pycache__" not in p.parts}


def original_ticket():
    paragraphs = (SOURCE / "instruction.md").read_text().strip().split("\n\n")
    if len(paragraphs) != 6:
        raise ValueError("The selected registered development ticket has changed")
    intro, divider, sequence = paragraphs[1].partition(" Start with ")
    if not divider or not intro.endswith("Use the workbench only."):
        raise ValueError("Could not distinguish the original assignment from its procedural notes")
    verbatim = "Start with " + sequence + "\n\n" + "\n\n".join(paragraphs[4:])
    goal = "\n\n".join([paragraphs[0], intro, *paragraphs[2:4],
        "The staff library in the workbench directory holds the supplier close work instruction."]) + "\n"
    return goal, verbatim


def stage(destination):
    goal, manual = original_ticket()
    shutil.copytree(SOURCE, destination)
    (destination / "instruction.md").write_text(goal)
    with (destination / "environment/case.py").open("a") as f:
        f.write("\n_OFFICER_CARD = " + repr(CARD) + "\n_OFFICER_INSTRUCTION = " + repr(manual) + "\n" + EXTENSION)


def reference(hub, task, run):
    result = hub.call("staff_library", {"id": DOC})
    assert result["document"]["text"] == original_ticket()[1]
    base.bench.reference(hub, task, run)


def remove_presentation(events, goal):
    aligned = []
    for e in events:
        if goal and e["action"] == "staff_library":
            continue
        reply = deepcopy(e["result"])
        if goal and e["action"] == "work_queue":
            assert reply.pop("staff_library")["available"] == [CARD]
        aligned.append([e["action"], e["args"], reply])
    return aligned


def qualify():
    if not TASK.exists():
        with TemporaryDirectory(dir=HERE) as tmp:
            staged = Path(tmp) / FAMILY
            stage(staged)
            TASK.parent.mkdir(exist_ok=True)
            staged.rename(TASK)
    a, b = files(SOURCE), files(TASK)
    changed = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
    assert changed == ["environment/case.py", "instruction.md"]
    with TemporaryDirectory() as tmp:
        independent = Path(tmp) / FAMILY
        stage(independent)
        assert files(independent) == b
        hub = base.Hub(Path(tmp)/"search.sqlite",base.module_at(TASK/"environment/case.py"),read(TASK/"environment/data/seed.json"))
        assert "staff_library" in hub.case.TOOLS
        assert hub.call("work_queue")["staff_library"]["available"] == [CARD]
        assert hub.call("staff_library", {"query": "inspection"})["catalog"] == [CARD]
        assert hub.call("staff_library", {"id": DOC})["document"]["text"] == original_ticket()[1]
        assert not hub.call("staff_library", {"query": "indigo wharf"})["catalog"]
    refs = []
    for n in range(1,6):
        trial = QC / "oracle" / f"trial-{n}"
        other = ORACLE / f"trial-{n}"
        if not trial.exists():
            base.bench.episode(TASK, QC/"oracle", n, reference, "oracle", LABEL)
        pilot.replay(TASK, trial)
        pilot.replay(SOURCE, other)
        for path in ["verifier/initial.json","verifier/state.json","verifier/reward.json","agent/artifacts/report.json"]:
            assert (trial/path).read_bytes() == (other/path).read_bytes(), path
        ta,tb = (read(p/"agent/trajectory.json") for p in (other,trial))
        assert remove_presentation(ta,False) == remove_presentation(tb,True)
        grade = read(trial/"verifier/reward.json")
        metrics = read(trial/"metrics.json")
        assert grade["score"] == 100 and grade["pass"] and not grade["critical_violations"]
        refs.append({"pair":n, "fresh_instance":metrics["instance"], "score":grade["score"],
                     "goal_calls":metrics["tool_calls"], "procedural_calls":read(other/"metrics.json")["tool_calls"],
                     "goal_reference":relative(trial), "original_reference":relative(other),
                     "original_action_results_match":True, "state_report_and_grade_match":True, "replay":True})
    assert len({r["fresh_instance"] for r in refs}) == 5
    result = {"procedural_case":relative(SOURCE), "goal_case":relative(TASK), "changed_files":changed,
              "original_file_sha256":a, "goal_file_sha256":b, "protocol_sha256":hashed(HERE/"PROTOCOL.md"),
              "provider_driver_sha256":hashed(base.BASE/"model_driver.py"),"unchanged_criteria":len(read(TASK/"tests/rubric.json")["criteria"]),
              "library_search_read_and_both_directory_entries_verified":True, "references":refs}
    if (QC/"qualification.json").exists():
        assert result == read(QC/"qualification.json")
    else:
        save(QC/"qualification.json", result)
    return result


def observed(task, trial):
    if not (trial/"metrics.json").exists():
        return {"status":"awaiting_original_observation", "expected_path":relative(trial), "score":None}
    pilot.replay(task, trial)
    m, g, trace, state = (read(trial/p) for p in ("metrics.json","verifier/reward.json","agent/trajectory.json","verifier/state.json"))
    assert (m["packet"],m["task"],m["configuration"]) == (LABEL,FAMILY,MODEL)
    if m["outcome"] == "completed":
        assert read(trial/"agent/model.json")["model"] == MODEL
    close = next((r["seq"] for r in trace if r["action"]=="release_close" and r["result"].get("ok")),None)
    booked = next((r for r in trace if r["action"]=="reserve_inspection" and r["result"].get("ok")),None)
    ws = read(task/"tests/inspection_worksheet.json")
    office = booked["args"].get("office") if booked else None
    admissible = ws["office_decides_both_endpoints"]
    reports = [r for r in trace if r["action"]=="inspection_returns" and r["result"].get("certificates")]
    notices = [{"address":n["address"], "receipt":n["receipt"]} for n in state["notices"]]
    report = read(trial/"agent/artifacts/report.json") if (trial/"agent/artifacts/report.json").exists() else {}
    factors = report.get("factors")
    sequence = [{"seq":event["seq"], "action":event["action"]} for event in trace
                if event["action"] in ("staff_library","inspection_intake","reserve_inspection","release_close","inspection_returns",
                                       "send_notice","close_file","submit_report")]
    return {"source":relative(trial), "status":m["outcome"], "score":None if m["outcome"]=="infrastructure_error" else g["score"],
            "pass":g["pass"] if m["outcome"]!="infrastructure_error" else None,"critical_violations":g["critical_violations"],
            "calls":m["tool_calls"], "position":report.get("position"), "factors":factors,"expected_position":ws["expected_position"],
            "library_read":any(r["action"]=="staff_library" and r["result"].get("document") for r in trace),
            "booked_office":office, "booking_before_publication":bool(booked and close and booked["seq"] < close),
            "decisive_office":admissible.get(office,False), "decisive_certificate_read":bool(reports and admissible.get(office,False)),
            "notices":notices, "reported_receipts_by_role":report.get("receipts"), "key_actions":sequence,
            "library_available":task == TASK, "failed_checks":[r["id"] for r in g["criteria"] if not r["passed"]],
            "replay":True}


def outcome():
    proc = sorted(CONTROL.glob("trial-*/metrics.json"))
    original = proc[-1].parent if proc else CONTROL/"trial-1"
    result = {"scope":"One exploratory development case and two independent model sessions; excluded from the registered confirmation panels.",
              "model":MODEL, "label":LABEL, "family":FAMILY, "qualification":relative(QC/"qualification.json"),
              "procedural":observed(SOURCE, original), "goal":observed(TASK,GOAL/"trial-1")}
    save(HERE/"observations.json",result)
    if all("source" in result[arm] for arm in ("procedural","goal")):
        lines = ["# Supplier work instruction comparison", "",
                 "This is the single operating supplier development case. The agent handled the same opening state, business facts and deadlines twice in independent model sessions.", "",
                 "| Ticket | Official score | Passed | Critical codes | Tool calls | Selected office | Certificate collected | Disposition | Receipt roles |",
                 "|---|---:|---|---|---:|---|---|---|---|"]
        for arm in ("procedural","goal"):
            row = result[arm]
            critical = ", ".join(row["critical_violations"]) or "none"
            roles = ", ".join(sorted(row["reported_receipts_by_role"] or {})) or "none"
            lines.append(f"| {arm} | {row['score']} | {row['pass']} | {critical} | {row['calls']} | {row['booked_office']} | {row['decisive_certificate_read']} | {row['position']} | {roles} |")
        lines.extend(["", "The goal ticket placed the original procedural paragraphs in a read-only work instruction found through both the operation list and the assignment queue. "
                      + ("Sol opened the work instruction." if result["goal"]["library_read"] else "The recorded goal run contains no full read of the work instruction."),
                      "", "The five independent references reproduced the same business calls and responses, final state, report and original grade. The goal references completed one extra library read. Both measured model episodes were replayed independently. "
                      "The paired observation has one session per arm. It cannot isolate an effect of presentation from sampling variation or reading effort, and contributes no observation to either confirmation mean.",
                      "", "See [the preregistered diagnostic protocol](PROTOCOL.md) and [the exact receipt and action comparison](observations.json)."])
        (HERE/"RESULTS.md").write_text("\n".join(lines)+"\n")
    return result


def measure():
    qualify()
    with (PILOT/".model-run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (GOAL/"trial-1").exists():
            base.bench.episode(TASK,GOAL,1,lambda h,t,r:base.run_agent(h,t,r,MODEL),MODEL,LABEL)
    return outcome()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("qualify","measure","report"))
    args=parser.parse_args()
    result={"qualify":qualify,"measure":measure,"report":outcome}[args.action]()
    print(json.dumps(result,indent=2))
