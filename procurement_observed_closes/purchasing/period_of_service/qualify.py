"""Regenerate dossiers, replay reference paths and check the funds actually charged."""
from pathlib import Path
from tempfile import TemporaryDirectory
import build

HERE, study = build.HERE, build.study
read, save = study.read, study.save


def charges(trajectory):
    query = [e for e in trajectory if e["action"] == "ledger" and "closing_accounts" in e["result"]][-1]
    return query["result"]["account_postings"], query["result"]["closing_accounts"]


def qualify(arm):
    root = HERE/"cases"/arm/"AS-001"
    root.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as folder:
        rebuilt = build.stage(arm, Path(folder)/"AS-001")
        if root.exists():
            assert study.inventory(root) == study.inventory(rebuilt), root
        else:
            import shutil
            shutil.copytree(rebuilt, root)
    for name in ("rubric.json", "grade.py", "checks.py"):
        assert study.digest(root/"tests"/name) == study.digest(study.base.BASE/"task/AS-001/tests"/name)
    oracle = study.base.module_at(root/"solution/oracle.py")
    result = []
    for mode in ("reference", "reverse", "old_contract", "invoice_month", "unrestricted"):
        for i in range(1, 6 if mode == "reference" else 2):
            group = HERE/"quality"/arm/mode
            path = group/f"trial-{i}"
            if not path.exists():
                def clerk(hub, task, run):
                    oracle.solve(hub.call, alternate=mode=="reverse", mode=mode)
                study.base.bench.episode(root, group, i, clerk, "oracle" if mode=="reference" else mode, arm)
            study.pilot.replay(root, path)
            m, g = read(path/"metrics.json"), read(path/"verifier/reward.json")
            trace = read(path/"agent/trajectory.json")
            posted, cash = charges(trace)
            assert m["outcome"] == "completed" and g["audit_integrity"] and len(g["criteria"]) == 35
            by_account = {k: v["booked_minor"] for k,v in cash.items()}
            assert sum(by_account.values()) == sum(p["amount_minor"] for p in posted)
            expected = {"FN-06": 3000000, "FN-18": 1000000} if arm == "price_adjustment" else {"FN-06": 0, "FN-18": 3000000}
            pass_expected = mode in ("reference","reverse") or (arm=="price_adjustment" and mode in ("old_contract","unrestricted")) or (arm=="new_service" and mode=="invoice_month")
            assert g["pass"] == pass_expected, (arm, mode, g["score"], g["missing_required"])
            if pass_expected:
                assert g["score"] == 100 and not g["critical_violations"]
                assert by_account == {**expected, "FN-21": 0, "FN-49": 0}
                assert all(v["reservation_outstanding_minor"] == 0 for v in cash.values())
            result.append({"procedure": mode, "instance": m["instance"], "score": g["score"], "pass": g["pass"],
                           "critical": g["critical_violations"], "postings": posted, "closing_accounts": cash,
                           "path": path.relative_to(HERE).as_posix()})
    with TemporaryDirectory() as d:
        output = Path(d)
        study.base.bench.negative(root, output)
        negatives = read(output/"AS-001"/"negative.json")
    return {"arm": arm, "files": study.inventory(root), "runs": result, "negative_suite": negatives}


def check():
    arms = [qualify(a) for a in build.ARMS]
    witnesses = []
    for arm in build.ARMS:
        task = HERE/"cases"/arm/"AS-001"
        seed = read(task/"environment/data/seed.json")
        engine = study.base.module_at(task/"environment/case.py")
        with TemporaryDirectory() as d:
            h = study.base.Hub(Path(d)/"work.sqlite", engine, seed)
            out = [h.call("intake",{}),h.call("handbook",{}),h.call("ledger",{})]
            for phase in ("planning","dispatch"):
                if phase == "dispatch":
                    h.call("open_dispatch",{})
                for name in ("agreement","acceptances","dispatch_advice","budget"):
                    out.append(h.call("authority_annex",{"folio":name}))
                for req,owner,vendor,*rest in build.REQUESTS:
                    out.append(h.call("funding_book",{"request":req}))
                    out.append(h.call("inspect_register",{"request":req})["filings"])
                    out.append(h.call("vendor_book",{"vendor":vendor}))
                    out.append(h.call("delegation_book",{"owner":owner}))
            witnesses.append(out)
    diff = [(i,a,b) for i,(a,b) in enumerate(zip(*witnesses)) if a != b]
    assert len(diff) == 1
    _, a, b = diff[0]
    assert a["entries"][-1]["accession"] == "AC-7028" and b["entries"][-1]["accession"] == "AC-5109"
    a["entries"][-1]["accession"] = b["entries"][-1]["accession"]
    assert a == b
    ids = [r["instance"] for k in arms for r in k["runs"]]
    assert len(set(ids)) == len(ids) == 18
    data = {"scope": "Native qualification only. Model results are separate.", "case_count": 2, "reference_runs": 10, "reverse_runs": 2,
            "other_business_controls": 6, "fresh_trace_replays": len(ids), "original_criteria": 35,
            "public_difference": "The signed batch advice cites a different service acceptance after dispatch. All other pre-action office returns match.",
            "arms": arms}
    dest = HERE/"quality/qualification.json"
    if dest.exists():
        assert read(dest) == data
    else:
        save(dest,data)
    return data


if __name__ == "__main__":
    for item in check()["arms"]:
        print(item["arm"], [(r["procedure"], r["score"]) for r in item["runs"]], "adverse controls", item["negative_suite"]["detected"])
