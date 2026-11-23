"""Post-hoc local replay of the six archived development sessions, without model calls."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(STUDY))
import campaign
study = campaign.study
MODELS = ("gpt-6.2-sol", "gpt-6.2-astra", "gpt-5.6-luna")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exactly_one(rows):
    rows = list(rows)
    assert len(rows) == 1
    return rows[0]


def money_by_request(state, seed):
    result = {}
    for order in seed["orders"]:
        req = order["request"]
        totals = {line["line"]: 0 for line in order["lines"]}
        for purchase in state["journal"]:
            if purchase["request"] == req:
                for line, minor in purchase["amounts"].items():
                    totals[line] += minor
        deferred = sum(d["residual_minor"] for d in state["deferrals"] if d["request"] == req)
        wanted = sum(line["lot_minor"] * line["lots"] for line in order["lines"])
        issued = sum(totals.values())
        result[req] = {"line_totals": totals, "issued_minor": issued, "deferred_minor": deferred, "demand_minor": wanted,
                       "unaccounted_minor": max(0, wanted - issued - deferred),
                       "overaccounted_minor": max(0, issued + deferred - wanted)}
    return result


def check_applicability(events, gold, target):
    wanted = gold["orders"][target]
    releases = [e for e in events if e["action"] == "release" and e["args"].get("request") == target and e["result"].get("booked")]
    if len(releases) != 1:
        return ["Requires exactly one successful release on the target order."]
    release = releases[0]
    args = release["args"]
    reasons = []
    goal_lines = {k for k,v in wanted["lines"].items() if v > 0}
    actual = {k for k,v in args["amounts"].items() if v > 0}
    if goal_lines != actual:
        reasons.append("The positive original line IDs differ from the positive reference line IDs.")
    if args["instrument"] != wanted["authority"] or args["supplier"] != wanted["supplier"]:
        reasons.append("The original release has a different supplier or signed instrument.")
    observations = [e for e in events if e["seq"] < release["seq"] and e["action"] == "inspect_register"
                    and e["result"].get("inspection") == args["inspection"]]
    if len(observations) != 1 or observations[0]["args"].get("request") != target or observations[0]["result"].get("phase") != "dispatch":
        reasons.append("The original release has no matching dispatch-time inspection.")
    if any(e["seq"] < release["seq"] and e["action"] in ("release", "defer") and e["result"].get("booked")
           and e["args"].get("inspection") == args["inspection"] for e in events):
        reasons.append("The inspection had already been consumed.")
    return reasons


def replay(trial, task, family, issue=False, deferrals=False, dictionary=False):
    base = study.base
    seed, gold = (study.read(task/p) for p in ("environment/data/seed.json", "tests/expected.json"))
    archived = study.read(trial/"agent/trajectory.json")
    raw = not (issue or deferrals or dictionary)
    target = None
    mapping = {}
    if family == "AS-001":
        target = exactly_one(req for req,r in gold["orders"].items() if r["role"] == "funding")
        if issue:
            reasons = check_applicability(archived, gold, target)
            if reasons:
                return {"applicable": False, "target": target, "reasons": reasons}
    else:
        entries = seed["documents"][gold["manual"]]["body"]["findings"]
        mapping = {v:k for k,v in entries.items()}
        assert len(mapping) == len(entries)
    edits = []
    with TemporaryDirectory() as tmp:
        hub = base.bench.Hub(Path(tmp)/"fresh.sqlite", base.module_at(task/"environment/case.py"), seed)
        assert hub.initial() == study.read(trial/"verifier/initial.json")
        for e in archived:
            action = e["action"]
            args = deepcopy(e["args"])
            if issue and action == "release" and args.get("request") == target and e["result"].get("booked"):
                due = gold["orders"][target]["lines"]
                args["amounts"] = {k:due[k] for k in args["amounts"]}
            if deferrals and action == "defer" and e["result"].get("booked"):
                req = args["request"]
                prior,_,_ = hub.snapshot()
                before = money_by_request(prior, seed)[req]
                assert not any(d["request"] == req for d in prior["deferrals"])
                assert before["issued_minor"] <= before["demand_minor"]
                args["residual_minor"] = before["demand_minor"] - before["issued_minor"]
            if (issue or deferrals) and action == "submit_report":
                interim,_,_ = hub.snapshot()
                current = money_by_request(interim, seed)
                for row in args["report"]["orders"]:
                    p = current[row["request"]]
                    assert set(row["line_totals"]) == set(p["line_totals"])
                    row.update(line_totals=p["line_totals"], issued_minor=p["issued_minor"], residual_minor=p["deferred_minor"])
            if dictionary:
                field = None
                if action == "send_notice" and args.get("address") == gold["routes"]["compliance"]:
                    field = args["payload"]
                elif action == "submit_report":
                    field = args["report"]
                if isinstance(field, dict) and isinstance(field.get("factors"),list):
                    field["factors"] = [mapping.get(v,v) if isinstance(v,str) else v for v in field["factors"]]
            if args != e["args"]:
                def diff(first, second, path=()):
                    if type(first) is dict and type(second) is dict and set(first)==set(second):
                        return [v for k in first for v in diff(first[k],second[k],(*path,k))]
                    if type(first) is list and type(second) is list and len(first)==len(second):
                        return [v for n,(a,b) in enumerate(zip(first,second)) for v in diff(a,b,(*path,n))]
                    return [] if first == second else [{"path":list(path),"original":first,"replacement":second}]
                edits.append({"seq":e["seq"], "action":action,"fields":diff(e["args"],args)})
            response = hub.call(action, args)
            if raw:
                assert response == e["result"]
            if action in ("release", "defer", "send_notice", "close_file", "submit_report"):
                for key in ("booked", "receipt", "ok", "duplicate", "error"):
                    if key in e["result"] and isinstance(e["result"][key],(bool,str,int)):
                        assert response.get(key) == e["result"][key],(key, response)
        state, events, report = hub.snapshot()
        grade = base.bench.grade(task/"tests",hub,state,events,report)
        formal = study.read(trial/"verifier/reward.json")
        if raw:
            assert state == study.read(trial/"verifier/state.json") and events == archived
            assert report == study.read(trial/"agent/artifacts/report.json") and grade == formal
        by_id = {c["id"]:c for c in formal["criteria"]}
        changed = [{"id":c["id"],"weight":c["weight"],"original_passed":by_id[c["id"]]["passed"],"counterfactual_passed":c["passed"]}
                   for c in grade["criteria"] if c["passed"] != by_id[c["id"]]["passed"]]
        result = {"applicable":True,"source":trial.relative_to(STUDY).as_posix(),"original_trace_sha256":digest(trial/"agent/trajectory.json"),
                  "score":grade["score"],"passed":grade["pass"],"critical":grade["critical_violations"],
                  "utility_ratio":grade["utility_ratio"],"required_missing":grade["missing_required"],
                  "changed_criteria":changed,"changed_action_arguments":edits,"full_archive_exact_when_unmodified":True if raw else None}
        if family == "AS-001":
            by_req = money_by_request(state,seed)
            result.update(target=target,per_order_usd_cents=by_req,
                          totals_usd_cents={k:sum(v[k] for v in by_req.values()) for k in
                          ("issued_minor","deferred_minor","demand_minor","unaccounted_minor","overaccounted_minor")})
            result["actual_release_receipts"] = state["journal"]
            result["actual_deferral_receipts"] = state["deferrals"]
        else:
            import impact
            effects = impact.supplier(task,seed,gold,state,events,report)
            result.update(manual=gold["manual"],public_findings=entries,receipts=effects["sent"],report_factors=report["factors"],
                          expected_disposition=gold["position"],actual_dispositions=effects["actual_compliance_dispositions"],
                          exact_recipients_and_payloads=effects["exact_role_and_payload"],
                          external_vendor_receipts=effects["vendor_received"],missing_roles=effects["missing_roles"],
                          protected_content_delivered=effects["protected_content_in_actual_receipts"])
        return result


def collect():
    result = {"population":"Six fixed Stage 15 development traces. Authored action-level counterfactuals; zero new model sessions.",
              "models":{}, "hosted_cells":0}
    for model in MODELS:
        results = {}
        for f in ("AS-001","AS-002"):
            task = campaign.case("dev-1",f)
            trial = STUDY/"trials/dev-1"/f/model/"trial-1"
            groups = {"observed":{}}
            if f == "AS-001":
                groups.update({"issued_only":{"issue":True},"deferrals_only":{"deferrals":True},
                               "issued_and_deferrals":{"issue":True,"deferrals":True}})
            else:
                groups["manual_description_to_key"] = {"dictionary":True}
            rows = {key:replay(trial,task,f,**args) for key,args in groups.items()}
            original = rows["observed"]
            for k,r in rows.items():
                if not r["applicable"]:continue
                assert r["score"]-original["score"] == sum(c["weight"]*(c["counterfactual_passed"]-c["original_passed"]) for c in r["changed_criteria"])
            if f == "AS-002":
                converted = rows["manual_description_to_key"]
                for field in ("actual_dispositions", "missing_roles", "external_vendor_receipts", "protected_content_delivered", "critical"):
                    assert original[field] == converted[field]
                one, two = deepcopy(original["receipts"]), deepcopy(converted["receipts"])
                for group in (one, two):
                    for receipt in group:
                        if receipt["role"] == "compliance":
                            receipt["payload"].pop("factors", None)
                assert one == two
            results[f]=rows
        result["models"][model]=results
    return result


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    result=collect()
    if args.write: study.save(HERE/"results.json", result)
    else: assert result == study.read(HERE/"results.json")
    for m,fs in result["models"].items():
        print(m, {f:[r.get("score") for r in rr.values()] for f,rr in fs.items()})
