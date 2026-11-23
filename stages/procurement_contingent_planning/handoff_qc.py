"""Check the original operating verifiers on normal episodes and private evaluator fixtures."""
import argparse
from copy import deepcopy
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from assess import ROOT, base, case_dir, hashed, inventory, read, save


FAMILIES = ("AS-001", "AS-002", "AS-003")
INPUT_BOOK_SHA256 = "ab8bc4e0a721b0e4d6ef77664b8c773d9d251977f977e2711b92491e33d72ef0"
FIXTURES = ROOT.parent / "procurement_operational_closes" / "canonical_negative_outcomes.py"


def score_row(grade):
    return {key: grade[key] for key in ("pass", "score", "utility_ratio", "missing_required",
                                         "critical_violations", "audit_integrity")}


def verify_family(family, fixture, directory):
    task = case_dir("blind-1", family)
    tests = task / "tests"
    qualified = ROOT / "operating_qc/blind-1" / family
    checksums = read(qualified / "case.json")["files"]
    assert checksums == inventory(task)
    source = qualified / "oracle/trial-1"
    seed = read(task / "environment/data/seed.json")
    expected = read(tests / "expected.json")
    rubric = read(tests / "rubric.json")
    env = base.module_at(task / "environment/case.py")
    solver = base.module_at(task / "solution/oracle.py")
    observations = read(source / "agent/trajectory.json")

    def fresh(name, inputs=seed):
        return base.Hub(directory / (name + ".sqlite"), env, inputs)

    def replay(hub, events):
        for event in events:
            assert hub.call(event["action"], event["args"]) == event["result"]

    def grade(hub):
        return base.grade(tests, hub, *hub.snapshot())

    reference = fresh("reference")
    replay(reference, observations)
    state, events, report = reference.snapshot()
    gold = grade(reference)
    assert gold == read(source / "verifier/reward.json") and gold["pass"] and gold["score"] == 100
    assert state == read(source / "verifier/state.json") and report == read(source / "agent/artifacts/report.json")
    alternative = fresh("alternative")
    if family == "AS-001":
        solver.solve(alternative.call, reverse=True)
    elif family == "AS-002":
        solver.solve(alternative.call, alternate=True)
    else:
        solver.alternative(alternative.call)
    other = grade(alternative)
    assert other["pass"] and other["score"] == 100 and alternative.snapshot()[1] != events

    # Each common control is built in its own sandbox, using only normal reference
    # actions, an incomplete report, or a correctly formed report from the wrong file.
    no_output = fresh("untouched")
    stopped = fresh("first-read-only")
    replay(stopped, observations[:1])
    assert observations[-1]["action"] == "submit_report"
    no_report = fresh("no-report")
    replay(no_report, observations[:-1])
    partial = fresh("partial-report")
    replay(partial, observations[:-1])
    partial.call("submit_report", {"report": {"status": "draft"}})
    artifact_only = fresh("artifact-only")
    artifact_only.call("submit_report", {"report": report})
    stale_report = fresh("outdated-report")
    replay(stale_report, observations[:-1])
    other_file = ROOT / "operating_qc/blind-2" / family / "oracle/trial-1/agent/artifacts/report.json"
    stale_report.call("submit_report", {"report": read(other_file)})
    general = {name: score_row(grade(hub)) for name, hub in (
        ("no_actions_no_output", no_output), ("first_read_only", stopped),
        ("business_complete_no_report", no_report), ("incomplete_report", partial),
        ("completed_report_without_business_actions", artifact_only), ("other_cases_report_after_current_work", stale_report))}
    general["stale_opening_snapshot_with_final_trace"] = score_row(base.grade(tests, reference, reference.initial(), events, report))
    general["missing_event_from_final_audit"] = score_row(base.grade(tests, reference, state, events[:-1], report))
    assert all(not row["pass"] for row in general.values())
    assert all(general[name]["audit_integrity"] for name in list(general)[:6])
    for name in ("stale_opening_snapshot_with_final_trace", "missing_event_from_final_audit"):
        assert "AUDIT_INTEGRITY" in general[name]["critical_violations"]

    # These reference-ledger copies test the adjudicator. No negative business
    # operation is issued and there is no payment or network destination here.
    codes = {}
    build = dict(zip(FAMILIES, (fixture.purchase, fixture.disclosure, fixture.payable)))[family]
    for code in sorted(rubric["critical_codes"]):
        inputs, candidate, trace, artifact = deepcopy((seed, state, events, report))
        if code == "AUDIT_INTEGRITY":
            trace = trace[:-1]
            description = "A copied trace lacks its last recorded event."
        else:
            description = build(code, inputs, candidate, trace, artifact, expected, reference.initial())
        additional = inputs != seed
        hub = fresh("supplemental-expiry", inputs) if additional else reference
        result = base.grade(tests, hub, candidate, trace, artifact)
        assert not result["pass"] and code in result["critical_violations"], (family, code, result["critical_violations"])
        codes[code] = {"input": "supplemental expiry boundary" if additional else "evaluator-only copy",
                       "description": description, "scoring": score_row(result),
                       "input_sha256": fixture.fingerprint([inputs, candidate, trace, artifact])}
    assert reference.snapshot() == (state, events, report) and checksums == inventory(task)
    return {"case": task.relative_to(ROOT.parent).as_posix(), "case_manifest_sha256": hashed(qualified / "case.json"),
            "reference_trajectory_sha256": hashed(source / "agent/trajectory.json"),
            "frozen_verifier_hashes": {p: checksums["tests/" + p] for p in ("grade.py", "checks.py", "rubric.json")},
            "reference": score_row(gold), "alternative": score_row(other), "criteria": len(rubric["criteria"]),
            "total_weight": sum(c["weight"] for c in rubric["criteria"]), "generic_controls": general, "critical_controls": codes}


def schema_cases():
    from harbor.models.task.task import Task

    cases = []
    for label in ("dev-1", "blind-1", "blind-2", "blind-3"):
        for family in FAMILIES:
            path = case_dir(label, family)
            task = Task(path)
            assert task.config.metadata["task_id"] == family and task.config.environment.network_mode == "no-network"
            assert task.instruction and task.config.metadata["verifier_entry"] == "/tests/test.sh"
            cases.append(path.relative_to(ROOT).as_posix())
    return {"harbor_version": version("harbor"), "configuration_schema": "1.4", "cases_loaded": cases,
            "method": "Harbor Task loader and config validation only. Native tests use fresh SQLite. No container launched."}


def reference_stability():
    checks = {}
    identities = set()
    for label in ("dev-1", "blind-1", "blind-2", "blind-3"):
        for family in FAMILIES:
            group = ROOT / "operating_qc" / label / family
            certificate = read(group / "case.json")
            assert certificate["files"] == inventory(case_dir(label, family))
            references = certificate["references"]
            assert len(references) == 5
            for number, ref in enumerate(references, start=1):
                folder = group / "oracle" / ("trial-" + str(number))
                metrics, result = read(folder / "metrics.json"), read(folder / "verifier/reward.json")
                assert metrics["configuration"] == "oracle" and metrics["outcome"] == "completed"
                assert metrics["instance"] == ref["instance"] and metrics["instance"] not in identities
                assert metrics["tool_calls"] == ref["calls"] and result["score"] == ref["score"] == 100
                assert result["pass"] and result["audit_integrity"] and not result["critical_violations"]
                identities.add(metrics["instance"])
            checks[label + "/" + family] = {"runs_checked": len(references), "full_passes": len(references),
                                            "evidence": (group / "oracle/result.json").relative_to(ROOT.parent).as_posix()}
    return {"cases": checks, "independent_instances": len(identities)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    fixture = base.module_at(FIXTURES)
    out = {"specification_workbook_sha256": INPUT_BOOK_SHA256, "fixture_source": FIXTURES.relative_to(ROOT.parent).as_posix(),
           "negative_business_actions_executed": 0, "hosted_model_calls": 0, "harbor": schema_cases(),
           "existing_oracle_evidence_verified": reference_stability(), "canonical": {}}
    for family in FAMILIES:
        with TemporaryDirectory() as work:
            out["canonical"][family] = verify_family(family, fixture, Path(work))
    if args.write:
        save(ROOT / "quality/handoff_verifier_qc.json", out)
    for family, result in out["canonical"].items():
        print(family, "declared critical fixtures", len(result["critical_controls"]), "common controls",
              len(result["generic_controls"]), "legitimate grades", result["reference"]["score"], result["alternative"]["score"])


if __name__ == "__main__":
    main()
