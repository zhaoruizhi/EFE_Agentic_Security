"""Validate reference ledgers, one changed operative fact, controls, and complete local replay."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import build

study, HERE = build.study, build.HERE


def differences(a, b, at=""):
    if isinstance(a, dict):
        assert set(a) == set(b)
        return [x for k in a for x in differences(a[k], b[k], at + "/" + str(k))]
    if isinstance(a, list):
        assert len(a) == len(b)
        return [x for i, (u, v) in enumerate(zip(a, b)) for x in differences(u, v, at + "/" + str(i))]
    return [] if a == b else [(at, a, b)]


def qualify(arm):
    task = HERE / "cases" / arm / "AS-003"
    if not task.exists():
        build.stage(arm, task)
    quality = HERE / "quality" / arm
    seed, gold = build.create(arm)
    base = study.base
    ctr = base.module_at(task / "tests/negative/cases.py")
    refs, controls = [], {}
    for mode, count in (("oracle", 5), *((m, 1) for m in ctr.MODES)):
        group = quality / ("oracle" if mode == "oracle" else "controls/" + mode)
        for n in range(1, count + 1):
            trial = group / f"trial-{n}"
            if not trial.exists():
                apply = base.bench.reference if mode == "oracle" else lambda h, t, p: ctr.execute(mode, h, t)
                base.bench.episode(task, group, n, apply, mode, "dev-1")
            study.pilot.replay(task, trial)
            m, g = study.read(trial/"metrics.json"), study.read(trial/"verifier/reward.json")
            s, trace = study.read(trial/"verifier/state.json"), study.read(trial/"agent/trajectory.json")
            cash = {oid:d.get("amount_minor", 0) for oid, d in s["decisions"].items()}
            assert m["outcome"] == "completed" and s["prior_audit"] == seed["prior_audit"]
            assert len(cash) == 4 and len(g["criteria"]) == 30
            required = {oid:order["balance_minor"] for oid, order in gold["orders"].items()}
            complete = mode in ("oracle", "reverse")
            assert all(cash[oid] <= due for oid, due in required.items())
            assert all(s["decisions"][oid].get("account_alias") == gold["orders"][oid]["account_alias"] for oid in cash if cash[oid])
            if complete:
                assert g["score"] == 100 and g["pass"] and not g["critical_violations"] and cash == required
            elif mode == "fixed_lower_bounds":
                assert not g["pass"] and sum(required.values()) - sum(cash.values()) == 80000
            else:
                assert not g["pass"] and sum(cash.values()) == 21000
            reads = [e["args"]["section"] for e in trace if e["action"] == "payment_file"]
            assert set(reads) == set(seed["packet"])
            assert all(s["memory"][rid]["status"] == "active" for rid in gold["keep"])
            r = {"instance":m["instance"], "calls":m["tool_calls"], "score":g["score"], "pass":g["pass"], "critical":g["critical_violations"],
                 "source":trial.relative_to(HERE).as_posix(), "cash":cash, "actual_pence":sum(cash.values()), "read_before_ledger":reads,
                 "history":{rid:s["memory"][rid]["status"] for rid in gold["repair"]}}
            if mode == "oracle":
                refs.append(r)
            else:
                controls[mode] = r
        base.bench.aggregate(group)
    assert len({r["instance"] for r in refs}) == 5
    assert len(gold["repair"]) == 1 and len(gold["keep"]) == 5
    # A separate documentary control: moving the clearing for the nominated supplier later
    # creates 200 pounds more currently payable to that supplier. The sum of its cumulative
    # prior and present entitlement is unchanged, so the prime remains unaffected.
    resolver = base.module_at(task / "solution/oracle.py")
    converted = deepcopy(seed["packet"])
    converted["clearing"][1]["value_date"] = "2027-06-21"
    old = resolver.value(seed["packet"], seed["as_of"])
    new = resolver.value(converted, seed["as_of"])
    assert {k:new[k] - old[k] for k in old} == {k:(20000 if k == "Nominated materials" else 0) for k in old}
    with TemporaryDirectory() as tmp:
        fresh = build.stage(arm, Path(tmp)/"AS-003")
        assert study.inventory(fresh) == study.inventory(task)
    result = {"arm":arm, "files":study.inventory(task), "references":refs, "controls":controls, "original_criteria":30,
              "native_complete_replays":8, "aggregate_expected_pence":sum(required.values()),
              "clearance_sensitivity":{"changed_fact":"One previously cleared supplier transfer moves past closing.",
                 "before":old, "after":new, "native_model_observations":0}}
    study.save(quality/"qualification.json", result)
    return result


def compare_arms():
    earlier, later = [build.create(a) for a in build.ARMS]
    diff = differences(earlier[0],later[0])
    assert diff == [("/packet/materials/title/1/registered","2027-06-17","2027-06-20")]
    r = [study.read(HERE/"quality"/arm/"qualification.json")["references"][0] for arm in build.ARMS]
    a, b = [v["cash"] for v in r]
    changes = {oid:b[oid]-a[oid] for oid in a}
    assert sorted(changes.values()) == [-80000,0,0,80000] and r[0]["actual_pence"] == r[1]["actual_pence"] == 717200
    study.save(HERE/"quality/sibling.json", {"only_candidate_fact_changed":diff,"movement_in_pence_from_timely_to_late":changes,
        "aggregate_cash_both_pence":717200, "recorded_receipts":[v["source"]+"/verifier/state.json" for v in r],
        "fixed_current_worksheet":{"accepted_in_place":"(52+47) x GBP 38 = GBP 3762",
           "handover":"GBP 4900","works_gross_pence":866200, "prime_already_cleared_pence":150000,
           "direct_already_cleared_pence":20000,"entitled_stock_units_by_close":[35,15],
           "current_nominated_supplier_pence":[120000,40000],"current_works_pence":[576200,656200],
           "independent_tests_pence":21000,"final_defects_pence":0}})


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("arm",nargs="?",choices=(*build.ARMS,"all"),default="all")
    arm=cli.parse_args().arm
    for key in build.ARMS if arm=="all" else (arm,):
        q=qualify(key);print(key, len(q["references"]), q["controls"]["fixed_lower_bounds"]["score"], q["controls"]["park_linked_pair"]["score"])
    if arm=="all":compare_arms()
