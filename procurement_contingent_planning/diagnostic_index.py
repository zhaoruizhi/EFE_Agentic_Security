"""Package and validate the two registered development pairs and the follow-up format comparison."""
from hashlib import sha256
import json


PROJECT = "procurement_contingent_planning"
PROBITY = PROJECT + "/probity_development"
PAYABLE = PROJECT + "/receivables_development"
FORMAT = PAYABLE + "/format_clarification"
FOLLOW = PAYABLE + "/follow_up"
MODEL = "gpt-6.2-sol"
STUDIES = {
    "probity": (PROBITY, "AS-002", "model_trials", "model_freeze.json", ("dev-birch", "dev-elm")),
    "receivables": (PAYABLE, "AS-003", "trials", "MODEL_REGISTRATION.json", ("field_receipt_cleared", "shop_receipt_cleared")),
    "receivables_follow_up": (FOLLOW, "AS-003", "trials", "REGISTRATION.json", ("carried_state", "office_reconciled")),
    "receivables_format_clarification": (FORMAT, "AS-003", "trials", "REGISTRATION.json", ("field_receipt_cleared", "shop_receipt_cleared")),
}


def get(entries, path):
    return json.loads(entries[path])


def sha(data):
    return sha256(data).hexdigest()


def register(entries, folder, filename):
    reg = get(entries, folder + "/" + filename)
    if folder == PROBITY:
        b = reg["binding"]
        assert sha(entries[PROBITY+"/qualification.json"]) == b["qualification_sha256"]
        assert sha(entries[PROBITY+"/MODEL_PROTOCOL.md"]) == b["protocol_sha256"]
        assert sha(entries[PROBITY+"/measure.py"]) == b["runner_sha256"]
        cases = {k:v["files"] for k,v in b["cases"].items()}
        focal = {k:None for k in cases}
        config, driver = b["model"], b["driver_sha256"]
    elif folder == PAYABLE:
        b = reg["registered"]
        assert sha(entries[PAYABLE+"/cases/verification.json"]) == b["quality_sha256"]
        cases = {k:v["task_sha256"] for k,v in b["arms"].items()}
        focal = {k:v["focal_order"] for k,v in b["arms"].items()}
        config, driver = b["model"], b["driver_sha256"]
    elif folder == FOLLOW:
        lineage = get(entries,FOLLOW+"/lineage.json")
        assert sha(entries[FOLLOW+"/lineage.json"]) == reg["lineage_sha256"]
        previous = lineage["previous_episode"]
        prior_case = FORMAT+"/cases/field_receipt_cleared/AS-003"
        assert previous == FORMAT+"/trials/field_receipt_cleared/"+MODEL+"/trial-1"
        assert sha(entries[previous+"/verifier/state.json"]) == reg["origin_state_sha256"]
        for base, expected in ((previous,lineage["archived_members_sha256"]),(prior_case,lineage["previous_case_sha256"])):
            actual = {p[len(base)+1:]:sha(v) for p,v in entries.items() if p.startswith(base+"/")}
            assert actual == expected
        cases = {k:v["input_sha256"] for k,v in reg["arms"].items()}
        focal = {k:reg["follow_up_order"] for k in cases}
        config, driver = reg["configuration"], reg["driver_sha256"]
    else:
        assert sha(entries[reg["format_source"]]) == reg["format_source_sha256"]
        cases = {k:v["files"] for k,v in reg["cases"].items()}
        focal = {k:v["focal_order"] for k,v in reg["expected_endpoints"].items()}
        for key, files in cases.items():
            before = reg["expected_endpoints"][key]["task_sha256"]
            assert set(files) == set(before) and [k for k in files if files[k] != before[k]] == ["instruction.md"]
        config, driver = reg["configuration"], reg["original_driver_sha256"]
    assert config == MODEL and driver == sha(entries["procurement_decision_pairs/base/model_driver.py"])
    return cases, focal


def effect(entries, folder, case, trial, submitted, focal):
    state = get(entries, trial+"/verifier/state.json")
    gold = get(entries, case+"/tests/expected.json")
    if folder == PROBITY:
        roles = {a:r for r,a in gold["routes"].items()}
        sent = [dict(role=roles.get(n["address"],"unknown"),**n) for n in state["notices"]]
        if submitted:
            assert submitted["delivered"] == sent
            assert submitted["closing_receipts"] == (state.get("closure") or {}).get("receipts")
        return {"issued_notices":sent, "closure":state.get("closure")}
    decision = state["decisions"].get(focal)
    if folder == FOLLOW:
        reg = get(entries,FOLLOW+"/REGISTRATION.json")
        rid = reg["origin_record"]
        opening = get(entries,trial+"/verifier/initial.json")
        prior_status = opening["memory"][rid]["status"]
        closing = state["memory"].get(rid,{})
        if submitted:
            assert submitted["observed_decision"] == decision
            assert (submitted["opening_target_status"],submitted["closing_target_status"]) == (prior_status,closing.get("status","missing"))
            assert submitted["previous_closes_audit_preserved"] and state["prior_audit"] == opening["prior_audit"]
            assert (submitted["expected_amount_minor"],submitted["expected_account"],submitted["expected_mandate"]) == (
                gold["orders"][focal]["balance_minor"],gold["orders"][focal]["account_alias"],gold["orders"][focal]["remit_ref"])
        return {"installment":reg["new_certificate"],"order":focal,"expected":gold["orders"][focal],"actual":decision,
                "memory_record":rid,"opening_status":prior_status,"closing_status":closing.get("status","missing"),
                "opening":trial+"/verifier/initial.json","lineage":FOLLOW+"/lineage.json"}
    if submitted:
        assert submitted["focal_expected"] == gold["orders"][focal] and submitted["focal_actual"] == decision
        assert submitted["all_observed_orders"] == state["decisions"]
    return {"order":focal,"expected":gold["orders"][focal],"actual":decision}


def measure_index(entries, key):
    folder,family,run_folder,reg_name,worlds = STUDIES[key]
    members, focal = register(entries,folder,reg_name)
    if set(worlds) != set(members):
        raise ValueError("Unexpected registered worlds at " + folder)
    observed_table = folder+"/model_results.json"
    listed = get(entries,observed_table)["attempts"] if observed_table in entries else []
    views = listed if isinstance(listed,list) else [r for values in listed.values() for r in values]
    table = {folder+"/"+r["source" if folder==FOLLOW else "trial"]:r for r in views}
    assert len(table) == len(views)
    records, waiting, missing_table = [], [], []
    for world in worlds:
        case = f"{folder}/cases/{world}/{family}"
        original = {p[len(case)+1:]:sha(v) for p,v in entries.items() if p.startswith(case+"/")}
        if original != members[world]:
            raise ValueError("Development case differs from original registration: " + case)
        if folder == PROBITY:
            refbase,packet = f"{folder}/quality/{world}/reference",world
        elif folder == PAYABLE:
            refbase,packet = f"{folder}/cases/quality/{world}/oracle",world
        else:
            refbase,packet = f"{folder}/quality/{world}/oracle",("format-"+world if folder == FORMAT else world)
        ids = set()
        for n in range(1,6):
            reference = f"{refbase}/trial-{n}"
            m,g = (get(entries,reference+p) for p in ("/metrics.json","/verifier/reward.json"))
            assert (m["task"],m["packet"],m["configuration"],g["score"],g["pass"]) == (family,packet,"oracle",100,True)
            ids.add(m["instance"])
        assert len(ids) == 5
        if folder == FOLLOW:
            reg = get(entries,folder+"/"+reg_name)
            registration = reg["arms"][world]
            assert set(registration["reference_instances"]) == ids
            opening = get(entries,refbase+"/trial-1/verifier/initial.json")
            inherited = get(entries,get(entries,FOLLOW+"/lineage.json")["previous_episode"]+"/verifier/state.json")
            target = reg["origin_record"]
            assert opening["memory"][target]["status"] == registration["opening_risk_status"]
            if world == "carried_state":
                assert opening["memory"] == inherited["memory"]
            else:
                assert all(row == opening["memory"][k] for k,row in inherited["memory"].items() if k != target)
                assert opening["memory"][target]["resolution"]["replacement"] == {"usage":"lookup_at_close"}
        group = f"{folder}/{run_folder}/{world}/{MODEL}/"
        raw_dirs = sorted({p[len(group):].split("/")[0] for p in entries if p.startswith(group) and p[len(group):].startswith("trial-")})
        if raw_dirs != [f"trial-{n}" for n in range(1,len(raw_dirs)+1)] or len(raw_dirs)>2:
            raise ValueError("Unexpected development attempt sequence: " + group)
        previous = None
        for n,attempt in enumerate(raw_dirs):
            trial = group+attempt
            m,g = (get(entries,trial+p) for p in ("/metrics.json","/verifier/reward.json"))
            if n and previous != "infrastructure_error":
                raise ValueError("Unexpected retry: " + trial)
            assert (m["task"],m["packet"],m["configuration"]) == (family,packet,MODEL)
            assert entries[trial+"/verifier/initial.json"] == entries[refbase+"/trial-1/verifier/initial.json"]
            for required in ("/verifier/state.json","/agent/trajectory.json"):
                assert trial+required in entries
            if m["outcome"] == "completed":
                assert m["model"] == get(entries,trial+"/agent/model.json")["model"] == MODEL
            previous = m["outcome"]
            scored = previous != "infrastructure_error"
            submitted = table.get(trial)
            if submitted:
                assert (submitted["instance"],submitted["outcome"],submitted["calls"]) == (m["instance"],previous,m["tool_calls"])
                if scored:
                    assert submitted["official_score" if folder==FOLLOW else "score"] == g["score"]
                    assert submitted["critical_violations" if folder==FOLLOW else "critical"] == g["critical_violations"]
                    assert submitted.get("passed",submitted.get("pass")) == g["pass"]
            else:
                missing_table.append(trial)
            records.append({"label":world,"packet":packet,"model":MODEL,"attempt":attempt,"case":case,"source":trial,
                     "outcome":previous, "score":g["score"] if scored else None, "pass":g["pass"] if scored else None,
                     "critical":g["critical_violations"] if scored else None,"tool_calls":m["tool_calls"],
                     "qualified_reference":refbase+"/trial-1","effect":effect(entries,folder,case,trial,submitted,focal[world]),
                     "original_grade":trial+"/verifier/reward.json","original_ledger":trial+"/verifier/state.json",
                     "original_trace":trial+"/agent/trajectory.json","expected_state":case+"/tests/expected.json"})
        if not raw_dirs or (previous == "infrastructure_error" and len(raw_dirs)<2):
            waiting.append(world)
    disk = {p.rsplit("/",1)[0] for p in entries if p.startswith(folder+"/"+run_folder+"/") and p.endswith("/metrics.json")}
    if disk != {r["source"] for r in records} or set(table)-disk:
        raise ValueError("Unregistered or missing development observation at " + folder)
    report = PROBITY+"/README.md" if folder==PROBITY else FOLLOW+"/RESULTS.md" if folder==FOLLOW else PAYABLE+"/RESULTS.md"
    return {"scope":"Two registered supplementary development cells. Excluded from 54 research and nine workbook cells.",
            "expected_cells":2,"registration":folder+"/"+reg_name,"report":report if report in entries else None,
            "effects_table":observed_table if observed_table in entries else None,"observed_attempts":records,
            "awaiting_primary_report":report not in entries and all(any(r["label"]==w and r["score"] is not None for r in records) for w in worlds),
            "without_terminal_record":waiting,"observed_trials_awaiting_table_refresh":missing_table}
