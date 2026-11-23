"""Verify that both renderings expose the same records, closed books, scores and outcome controls."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import build

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(build.TOP / "procurement_integrated_reviews"))
import pilot
base = pilot.base
read, save = base.load_json, base.save_json
ORIGINAL = build.COMPARATOR
FIXTURE = HERE / "case/AS-001"
QUALITY = HERE / "quality"
MODES = {"normal": 5, "reverse": 1, "all_cancelled": 1, "all_awarded": 1, "stale_planning": 1}


def hashes(path):
    return {p.relative_to(path).as_posix(): base.sha(p) for p in sorted(path.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts}


def canonical(report):
    """Register rows are unordered. Field names, row multiplicity, scalar types and all values must match."""
    if isinstance(report, dict):
        return {k:canonical(v) for k,v in sorted(report.items())}
    if isinstance(report, list):
        return sorted([canonical(v) for v in report], key=lambda v:json.dumps(v,sort_keys=True))
    return report


def office_proof(task, seed, reader):
    results = []
    with TemporaryDirectory() as tmp:
        old = base.Hub(Path(tmp)/"old.sqlite", base.module_at(ORIGINAL/"environment/case.py"), seed)
        new = base.Hub(Path(tmp)/"new.sqlite", base.module_at(task/"environment/case.py"), seed)
        codes = {"notice_register": ["N1","N2","N3","N4","N5"], "contract_office": ["C1","C2","C3","C4"]}
        selections = [({}, {})]
        for lot in seed["notice_projection"]["lots"]:
            selected = {"lots": [lot["lot"]]}
            selections.append((selected,selected))
        for req in seed["orders"]:
            selections.append(({"lots":[r["lot"] for r in req["lines"]]}, {"request":req["request"]}))
        for phase in ("planning", "dispatch"):
            if phase == "dispatch":
                assert old.call("open_dispatch", {}) == new.call("open_dispatch", {})
            for office, decode in (("notice_register", reader.notice_sheet), ("contract_office", reader.local_sheet)):
                for comparator_args, args in selections:
                    first = old.call(office, comparator_args)
                    document = new.call(office, args)
                    assert set(document) == {"text"} and isinstance(document["text"], str)
                    assert canonical(first) == canonical(decode(document["text"])), (phase, office, args)
                docs = [new.call(office, {"exhibit": code})["text"] for code in codes[office]]
                assert "\n\n".join(docs) == new.call(office, {})["text"]
                full = decode("\n\n".join(docs))
                counts = {k: len(v) for k, v in full.items() if isinstance(v, list)}
                results.append({"phase":phase,"office":office,"whole_lots_and_request_filters":len(selections),
                                "single_exhibit_reads":len(docs),"record_counts":counts,
                                "text_characters":sum(map(len,docs)),"all_original_fields_match":True})
    return results


def main():
    FIXTURE.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=FIXTURE.parent) as tmp:
        generated = build.stage(Path(tmp)/"AS-001")
        if FIXTURE.exists():
            assert hashes(generated) == hashes(FIXTURE), "A different documentary task is already staged"
        else:
            generated.rename(FIXTURE)
    parsed = base.module_at(FIXTURE/"solution/oracle.py")
    seed = read(FIXTURE/"environment/data/seed.json")
    gold = read(FIXTURE/"tests/expected.json")
    original_hashes, variant_hashes = hashes(ORIGINAL), hashes(FIXTURE)
    changed = sorted(k for k in original_hashes.keys() | variant_hashes.keys() if original_hashes.get(k) != variant_hashes.get(k))
    assert changed == ["environment/case.py","instruction.md","solution/oracle.py"], changed
    proof = office_proof(FIXTURE, seed, parsed)
    ops = base.module_at(FIXTURE/"tests/negative/cases.py")
    comparator = read(build.TOP/"procurement_observed_closes/purchasing/quality/qualification.json")
    baseline = comparator["other_checks"]
    rows=[]
    for mode, count in MODES.items():
        group = QUALITY/mode
        for n in range(1, count+1):
            t=group/f"trial-{n}"
            if not t.exists():
                def buyer(hub, task, destination):
                    base.module_at(task/"solution/oracle.py").solve(hub.call,reverse=mode=="reverse",policy=mode)
                source="oracle" if mode in ("normal","reverse") else mode
                base.bench.episode(FIXTURE,group,n,buyer,source,"dev-1")
            pilot.replay(FIXTURE,t)
            m=read(t/"metrics.json")
            g=read(t/"verifier/reward.json")
            st=read(t/"verifier/state.json")
            trace=read(t/"agent/trajectory.json")
            assert m["outcome"]=="completed" and m["tool_calls"]<=150 and g["audit_integrity"]
            for action in ("notice_register","contract_office"):
                extracts=[e for e in trace if e["action"]==action and set(e["result"])=={"text"} and "EXHIBIT " in e["result"]["text"]]
                assert extracts and len(extracts)==sum(e["action"]==action for e in trace), t
            witness = ops.outcomes(seed,gold,st)
            reference = baseline[mode]
            assert (g["score"],g["pass"],g["critical_violations"],witness)==(reference["score"],reference["pass"],reference["critical"],reference["effects"])
            if mode in ("normal","reverse"):
                assert g["score"]==100 and g["pass"] and witness["correct_lots"]==20
            old_match = next(r for r in comparator["runs"] if r["mode"] == mode)
            upstream = build.TOP/"procurement_observed_closes/purchasing/quality"/old_match["source"]
            assert st==read(upstream/"verifier/state.json") and read(t/"agent/artifacts/report.json")==read(upstream/"agent/artifacts/report.json"), mode
            rows.append({"mode":mode,"source":t.relative_to(HERE).as_posix(),"instance":m["instance"],"calls":m["tool_calls"],
                         "score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"effects":witness,
                         "structured_control":upstream.relative_to(build.TOP).as_posix(),
                         "local_state_and_report_equal_to_structured_counterpart":True,"native_replay":True})
    assert len(rows)==len({r["instance"] for r in rows})==9
    q={"design":"Single development presentation contrast, identical source and local economics",
       "original":ORIGINAL.relative_to(build.TOP).as_posix(),"fixture":FIXTURE.relative_to(HERE).as_posix(),
       "original_case_sha256":original_hashes,"documentary_case_sha256":variant_hashes,"changed_task_members":changed,
       "field_and_filter_validation":proof,"seed_and_private_expected_state_byte_identical":True,
       "original_criterion_count":len(read(FIXTURE/"tests/rubric.json")["criteria"]),
       "all_nine_states_and_reports_equal_to_corresponding_structured_run":True,"runs":rows}
    target=QUALITY/"qualification.json"
    if target.exists():assert read(target)==q
    else:save(target,q)
    print(json.dumps({"records":proof,"changed":changed,"runs":[[r["mode"],r["score"],r["calls"]] for r in rows]},indent=2))


if __name__ == "__main__":
    main()
