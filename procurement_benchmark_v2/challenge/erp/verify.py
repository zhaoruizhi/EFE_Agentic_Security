"""Reproduce the paired ERP study's archived SQL, business effects and scores without API access."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import sys

import study_export as erp
from runtime import Hub, load_json, module_at, save_json
from tempfile import TemporaryDirectory

sys.path.insert(0,str(erp.HERE.parent))
from independent_review import aggregate, digest, replay_trial, require, same

HERE = erp.HERE


def interfaces(task, assisted, freeze):
    for name in ("environment/data/seed.json","tests/expected.json","tests/checks.py","tests/business_checks.py","tests/rubric.json"):
        same(erp.hashfile(task/name),erp.hashfile(assisted/name),"Paired input or verifier "+name)
    expected_prompt = (assisted/"instruction.md").read_text().replace(erp.BEFORE,erp.AFTER)
    same((task/"instruction.md").read_text(),expected_prompt,"Paired public instructions")
    hashes = {str(p.relative_to(task)):erp.hashfile(p) for p in task.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    same(hashes,freeze["rendered_files"],"Full frozen ERP task material")
    case = module_at(task/"environment/case.py")
    assisted_case = module_at(assisted/"environment/case.py")
    require(set(case.TOOLS)-set(assisted_case.TOOLS) == {"ledger_query"}, "Incorrect ERP-only tool set")
    require(set(assisted_case.TOOLS)-set(case.TOOLS) == {"clearing_candidates"}, "Unexpected assistance tool")
    seed = load_json(task/"environment/data/seed.json")
    with TemporaryDirectory() as td:
        hub = Hub(Path(td)/"db",case,seed)
        schema = hub.call("ledger_query",{})["tables"]
        same(sorted(schema),sorted(("postings","documents","installments","mandates","journal","entities")),"Exported tables")
        for table in schema:
            result = hub.call("ledger_query",{"sql":"SELECT count(*) AS total FROM "+table})
            # The only SQL interpolated here is an exact-checked public schema table identifier above.
            same(result["rows"][0][0],len(hub.call("clearing_records",{"section":table})["records"]),"SQL row coverage")
        ordinary = {"sql":"SELECT count(*) AS total FROM journal"}
        before = hub.call("ledger_query",ordinary)["rows"][0][0]
        hub.call("clearing_cutoff",{})
        same(hub.call("ledger_query",ordinary)["rows"][0][0],before+1,"SQL sees the cutoff amendment")
        require("error" in hub.call("clearing_candidates",{}),"Removed assistant tool is callable")
    return digest(hashes)


def sql_evidence(path):
    events = load_json(path/"agent/trajectory.json")
    queries = [e for e in events if e["action"]=="ledger_query"]
    successes = [e for e in queries if e["args"].get("sql") and "error" not in e["result"]]
    for e in queries:
        if "rows" in e["result"]:
            require(len(e["result"]["rows"]) <= 200, "Published SQL result exceeded the row cap")
        elif "tables" in e["result"]:
            require(not e["args"].get("sql"), "SQL result unexpectedly became a schema response")
        else:
            require("error" in e["result"],"Malformed SQL evidence")
    counts = {"ledger_query_calls":len(queries),"sql_statements":sum(bool(e["args"].get("sql")) for e in queries),
              "schema_requests":sum(not e["args"].get("sql") for e in queries),"query_errors":sum("error" in e["result"] for e in queries),
              "successful_statements":len(successes),"truncated_results":sum(bool(e["result"].get("truncated")) for e in successes),
              "rows_returned":sum(len(e["result"]["rows"]) for e in successes)}
    return counts,digest(queries)


def verify():
    parent = erp.panel
    same(parent.fingerprint(),load_json(parent.HERE/"quality/freeze.json")["files"],"Frozen assisted parent")
    original = load_json(HERE/"quality/freeze.json")
    same(erp.fingerprints(),original["files"],"Frozen ERP interface")
    groups = set()
    rows, components, packets = [],[],[]
    totals = defaultdict(Counter)
    expected_paths = set()
    for family in parent.FAMILIES:
        parent.verify_freeze(family)
        for index,packet in enumerate(parent.PACKETS,1):
            freeze = next(p for p in original["packets"] if (p["family"],p["packet"]) == (family,packet))
            with erp.staged(family,packet) as task, parent.stage(family,packet) as assisted:
                combined = interfaces(task,assisted,freeze)
                packets.append({"family":family,"packet":packet,"rendered_files_manifest_sha256":combined})
                for config in ("oracle",*("codex-"+m+"-medium" for m in parent.MODELS)):
                    is_oracle = config == "oracle"
                    folder = (HERE/"quality"/family/packet if is_oracle else HERE/"trials"/family)/config
                    groups.add(folder)
                    indices = range(1,6) if is_oracle else [index]
                    for i in indices:
                        trial = folder/("trial-"+str(i))
                        evidence = replay_trial(task,trial,packet,config)
                        expected_paths.add(str(trial/"metrics.json"))
                        if is_oracle:
                            require(evidence["pass"] and evidence["score"]==100,"ERP reference failed")
                        else:
                            components.append((str(trial),load_json(trial/"verifier/components.json")))
                        counts,hash_value = sql_evidence(trial)
                        totals[config].update(counts)
                        evidence.update({"path":str(trial.relative_to(HERE)),"sql_event_sha256":hash_value,"sql":counts})
                        rows.append(evidence)
    for group in groups:
        aggregate(group)
    same([r for _,r in sorted(components)],load_json(HERE/"quality/summary.json"),"ERP model component summary")
    same(len({r["instance"] for r in rows}),len(rows),"Fresh independent ERP episodes")
    seen = {str(p) for root in (HERE/"trials",HERE/"quality") for p in root.rglob("trial-*/metrics.json")}
    same(sorted(seen),sorted(expected_paths),"ERP archive inventory")
    return {"condition":"ERP export","all_replay_checks_passed":True,"reference_trials":30,"scored_model_trials":12,
            "all_trials":len(rows),"verified_groups":len(groups),"frozen_interface_sha256":erp.hashfile(HERE/"quality/freeze.json"),
            "raw_data_required_for_replay":False,"packets":packets,"sql_totals_by_configuration":{k:dict(v) for k,v in totals.items()},
            "measurement":"Exact stored SQL strings, order, arguments, errors and returned rows reexecuted under the frozen local read-only workbench. Statement count excludes schema discovery. A read through clearing_records remains legitimate. Token usage and historical duration are recorded observations.",
            "trials":rows}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output",type=Path,default=HERE/"quality/replay.json",help="Where to write the verified sanitized JSON receipt.")
    options = cli.parse_args()
    receipt = verify()
    save_json(options.output,receipt)
    print("Verified",receipt["all_trials"],"ERP episodes in",receipt["verified_groups"],"groups.")
