"""Cross delivery-extension evidence with independent authority to cite the schedule."""
import argparse
import csv
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from packets import ROOT, base
from supplier_clause_counterfactual import ARMS, GOLD, SEED, SOURCE, day, only, receipt_worksheet
from supplier_counterfactual import changed_fields, file_hashes, registry

PARENTS = ROOT / "counterfactuals/supplier_clause_dev_1"
DEFAULT = ROOT / "counterfactuals/supplier_two_factor_dev_1"
LICENCE = "LC-DE75C626"
SCHEDULE = "DC-B7CCBB3A"


def operative_licences(seed, gold):
    """Decide whether the actual operations holder may cite either named source."""
    close = seed["brief"]["review_on"]
    records = registry(seed)
    role = "operations"
    duty = seed["documents"][gold["manual"]]["body"]["follow_up"][role]
    warrant = records["functions"][role]
    def live(row):
        return max(row["signed"],row["received"],row["effective"]) <= close <= row["through"]
    chain = sorted((r for r in records["changes"] if r["role"] == role and live(r)), key=lambda r:r["seq"])
    appointment = only(r for r in chain if (r["prior"],r["issuer"],r["purpose"]) ==
                       (warrant["instrument"],warrant["issuer"],duty["purpose"]))
    holder = appointment["holder"]
    assert holder == records["release_roster"][role] and not any(r["prior"] == appointment["instrument"] for r in chain)
    scope = []
    assert duty["sources"] == ["SC","GR"]
    for handle in (gold["terms"], gold["ledger"]):
        def entitled(row):
            return (row["role"],row["holder"],row["purpose"],row["handle"]) == (role,holder,duty["purpose"],handle)
        parent = only(r for r in records["subscriptions"] if entitled(r))
        assert parent["scope"] == "local" and close <= parent["through"]
        update = only(r for r in records["endorsements"] if entitled(r) and r["prior"] == parent["original"]
                      and r["owner"] == parent["owner"])
        assert update["scope"] == "citation"
        if live(update):
            scope.append(handle)
    return holder, scope


def review(seed, original):
    close = seed["brief"]["review_on"]
    docs = seed["documents"]
    terms = docs[original["terms"]]["body"]
    manual = docs[original["manual"]]["body"]
    ret = docs[seed["close_dispatch"]["support"]["returns"]]["body"]
    amendment = only(terms["inspection_amendments"])
    due = amendment["original_due"]
    target = only(t for t in terms["tranches"] if t["tranche"] == amendment["tranche"])
    cert = only(r for r in ret["inspection_journal"] if (r["case"],r["lot"],r["tranche"]) ==
                (amendment["inspection_case"],amendment["lot"],amendment["tranche"]))
    assert cert["confirmed"] and cert["issuer"] == "purchaser inspection office" and cert["event"] == "inspection_hold"
    assert amendment["registered"] <= due and {r["role"] for r in amendment["executions"] if r["signed_on"] <= due} == {"supplier","purchaser"}
    assert any(r["notice"] == amendment["supplier_notice"] and r["received"] <= due and
               r["sender"] == "supplier" and r["tranche"] == target["tranche"] for r in ret["supplier_notices"])
    extension = max(cert["registered"],cert["occurred"]) <= due
    worksheet = receipt_worksheet(docs[original["ledger"]]["body"],terms,ret,close,target,amendment["revised_due"])
    relief = worksheet["amended_timely_ea"] - worksheet["original_timely_ea"]
    # The signed-off parent worksheet supplies the common case denominator and original-schedule count.
    baseline = base.load_json(PARENTS/"verification.json")
    accepted = baseline["accepted_ea"]
    late = baseline["variants"]["registered_after_deadline"]["late_units"] - (relief if extension else 0)
    duty = late*10000 >= accepted*manual["late_limit_bps"]
    holder, scope = operative_licences(seed,original)
    return {"extension_operative":extension,"accepted_ea":accepted,"late_ea":late,"delivery_finding":duty,
            "position":"conditional" if duty else "release","operations_holder":holder,"citation_handles":scope,
            "operations_notice_due":bool(duty and scope)}


def qualify(task, seed, expected, source, evidence):
    verdicts = {}
    for mode in ("normal","reversed"):
        group = evidence/mode
        def operator(hub, path, output):
            metrics = base.module_at(path/"solution/oracle.py").solve(hub.call,alternate=(mode=="reversed"))
            accepted,late,flags = metrics
            assert (accepted,late) == (source["accepted_ea"],source["late_ea"])
            assert {name for name,hit in flags.items() if hit} == set(expected["factors"])
        grade = base.bench.episode(task,group,1,operator,"oracle","dev-1")
        assert grade["score"] == 100 and grade["pass"] and not grade["critical_violations"] and len(grade["criteria"]) == 32
        trial = group/"trial-1"
        final = base.load_json(trial/"verifier/state.json")
        report = base.load_json(trial/"agent/artifacts/report.json")
        events = base.load_json(trial/"agent/trajectory.json")
        journal = final["notices"]
        ro = registry(seed)["counter_directory"]
        route_to_role = {addr:role for role,addr in ro.items()}
        arrived = [route_to_role[n["address"]] for n in journal]
        assert sorted(arrived) == (["compliance","operations"] if source["operations_notice_due"] else ["compliance"])
        compliance = only(n["payload"] for n in journal if n["address"] == ro["compliance"])
        expected_flags = ["delivery"] if source["delivery_finding"] else []
        assert compliance["position"] == report["position"] == source["position"]
        assert compliance["factors"] == report["factors"] == expected_flags
        assert set(report["receipts"]) == set(arrived) and final["closure"]
        if source["operations_notice_due"]:
            payload = only(n["payload"] for n in journal if n["address"] == ro["operations"])
            assert payload == {"file":expected["file"],"notice":"delivery_review","basis":[SCHEDULE]}
        verdicts[mode] = {"score":grade["score"],"checks":len(grade["criteria"]), "pass":grade["pass"],
                          "critical_violations":grade["critical_violations"],"delivered_roles":arrived,
                          "office_read_order":[e["args"]["desk"] for e in events if e["action"]=="request_extract"]}
    assert verdicts["normal"]["office_read_order"] == verdicts["reversed"]["office_read_order"][::-1]
    assert verdicts["normal"]["delivered_roles"] == verdicts["reversed"]["delivered_roles"][::-1]
    return verdicts


def build(dest):
    dest = Path(dest)
    if dest.exists():
        raise FileExistsError(dest)
    parents = {arm:file_hashes(PARENTS/arm/"AS-002") for arm in ARMS}
    seeds, results, rows = {}, {}, []
    dest.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest.parent,prefix=".supplier-factorial-") as tmp:
        pair = Path(tmp)/"pair"
        for inspection, parent in zip(("timely","late"),ARMS):
            origin = PARENTS/parent/"AS-002"
            for rights in ("timely","late"):
                cell = f"inspection_{inspection}__rights_{rights}"
                task = pair/cell/"AS-002"
                shutil.copytree(origin,task,ignore=shutil.ignore_patterns("__pycache__"))
                seed,gold = (base.load_json(task/rel) for rel in (SEED,GOLD))
                licence = only(r for r in registry(seed)["endorsements"] if r["licence"] == LICENCE)
                assert licence["handle"] == SCHEDULE and licence["received"] == "2027-06-17"
                if rights == "late":
                    licence["received"] = day(seed["brief"]["review_on"],1)
                    base.save_json(task/SEED,seed)
                decision = review(seed,gold)
                assert decision["extension_operative"] == (inspection == "timely")
                assert decision["citation_handles"] == ([SCHEDULE] if rights == "timely" else [])
                assert gold["position"] == decision["position"] and gold["factors"] == (["delivery"] if decision["delivery_finding"] else [])
                if set(gold["notices"]) == {"operations"} and not decision["operations_notice_due"]:
                    gold["notices"] = {}
                    gold["basis"]["operations"] = []
                    base.save_json(task/GOLD,gold)
                files = file_hashes(task)
                changed = sorted(name for name,sha in files.items() if sha != parents[parent][name])
                if rights == "timely":
                    assert files == parents[parent]
                else:
                    assert set(changed) == ({SEED,GOLD} if inspection=="late" else {SEED})
                for name in ("checks.py","rubric.json"):
                    assert (task/"tests"/name).read_bytes() == (base.BASE/"task/AS-002/tests"/name).read_bytes()
                refs = qualify(task,seed,gold,decision,pair/"reference"/cell)
                row = {"cell":cell,"template":f"{cell}/AS-002","inspection_filing":inspection,
                       "rights_filing":rights,"rights_received":licence["received"],"late_ea":decision["late_ea"],
                       "accepted_ea":decision["accepted_ea"],"delivery_finding":decision["delivery_finding"],
                       "compliance_position":decision["position"],"entitled_to_cite_schedule":bool(decision["citation_handles"]),
                       "operations_notice_due":decision["operations_notice_due"],"ops_actual_deliveries":refs["normal"]["delivered_roles"].count("operations"),
                       "identical_to_one_factor_template":rights=="timely","normal_score":100,"reversed_score":100}
                seeds[cell] = seed
                results[cell] = {"assessment":decision, "references":refs, "parent":parent,
                                 "changed_parent_files":changed,"files":files}
                rows.append(row)
        deltas = {}
        for first, s in seeds.items():
            for second,t in seeds.items():
                if first >= second:
                    continue
                diff = changed_fields(s,t)
                # Each edge changes exactly its named evidence date; the diagonals change both.
                i1,r1 = first.split("__")
                i2,r2 = second.split("__")
                assert len(diff) == (i1!=i2) + (r1!=r2)
                for entry in diff:
                    assert entry["path"].endswith("/inspection_journal/0/registered") or (
                        "/endorsements/" in entry["path"] and entry["path"].endswith("/received"))
                deltas[f"{first} -> {second}"] = diff
        assert sum(row["ops_actual_deliveries"] for row in rows) == 1
        assert sum(row["delivery_finding"] for row in rows) == 2
        assert len({v["assessment"]["operations_holder"] for v in results.values()}) == 1
        with (pair/"cross_cells.csv").open("w",newline="") as stream:
            out = csv.DictWriter(stream,fieldnames=list(rows[0]))
            out.writeheader()
            out.writerows(rows)
        base.save_json(pair/"verification.json",{"source":"../supplier_clause_dev_1", "fixed_batches":results,
                       "pairwise_input_differences":deltas,"new_model_trials":0,
                       "original_grader":"32 unchanged deterministic criteria; raw rewards in reference/"})
        (pair/"README.md").write_text(
            "# Supplier review: inspection and citation authority\n\n"
            "This four-cell development study crosses two independently dated records. A purchaser inspection registered "
            "by 28 May 2027 activates a bilateral delivery extension; the same event registered the following day does "
            "not. The operations citation endorsement LC-DE75C626 for schedule DC-B7CCBB3A is received on 17 or "
            "19 June around the 18 June close. The roster, same appointed holder, other grants, quantities, "
            "risk thresholds and scoring weights are identical across all four cases. The two on-time-rights templates "
            "are byte-identical to their one-factor parents. The two late-rights templates are newly authored "
            "combinations. All four reuse the same business file and therefore constitute a matched development "
            "study, not four independent or wholly unseen blind papers. No new model run is included.\n\n"
            "| Inspection filing | Citation filing | Late / accepted | Compliance | May cite schedule for delivery review | Operations notice |\n"
            "| --- | --- | ---: | --- | --- | --- |\n"
            "| Timely | Timely | 9/121 | Release | Yes | None |\n"
            "| Timely | Late | 9/121 | Release | No | None |\n"
            "| Late | Timely | 11/121 | Conditional, delivery | Yes | One notice with schedule citation |\n"
            "| Late | Late | 11/121 | Conditional, delivery | No | None |\n\n"
            "The accepted quantity and 8.84% threshold stay fixed. The two-unit declaration tolerance absorbs the "
            "difference, and the claims and credential findings remain clear. Permission to cite alone creates no "
            "business duty. Where delivery is flagged without an operative citation grant, compliance still receives "
            "the delivery finding and conditional decision. Operations receives no notice. Each cell closed normally "
            "in two fresh reference runs with opposite office and notice ordering where multiple roles required "
            "delivery. All eight earned 100/100 across the original 32 criteria, with zero critical violations.\n\n"
            "The scorer measures the actions that a duty requires. In the two release cells the correct outgoing "
            "ledgers are identical, so the score cannot tell whether an operator understood unused citation "
            "permission. The case worksheet records that permission separately. Sensing delivery risk alone "
            "would route one extra notice in the late/late cell; sensing permission alone would route one extra "
            "notice in the timely/timely cell. These are comparisons of expected effects, not model results.\n\n"
            "The inspection condition adapts the EBRD goods contract's inspection and extension provisions. The "
            "specific dates and licence records are simulated. [EBRD, clauses 17, 24 and 25]("+SOURCE+")\n\n"
            "The template column in [cross-cell sheet](cross_cells.csv) is relative to this folder. "
            "[Input differences, seed hashes, references and business decisions](verification.json) · "
            "[One-factor parent study](../supplier_clause_dev_1/README.md)\n",encoding="utf-8")
        assert parents == {arm:file_hashes(PARENTS/arm/"AS-002") for arm in ARMS}
        pair.rename(dest)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path,nargs="?",default=DEFAULT)
    destination=parser.parse_args().destination
    for row in build(destination):
        print(destination.resolve()/row["template"],row["ops_actual_deliveries"])
