"""Stage and qualify the paired whole-receivable close under the released AP grader."""
import argparse
from copy import deepcopy
from pathlib import Path
from shutil import copytree
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from assess import base, hashed, inventory, pilot, read, save


TEMPLATE = base.BASE / "task/AS-003"
ARMS = ("field_receipt_cleared", "shop_receipt_cleared")
SEED = "environment/data/seed.json"
GOLD = "tests/expected.json"
NAMESPACE = "whole-certificate-receivables-20261121"


def source_books():
    agreements = []
    acknowledgements = []
    for title, priority, holder, series in (
            ("AGR-47", 1, "FAC-KESTON", ["field-maintenance"]),
            ("AGR-82", 2, "FAC-LINDEN", ["field-maintenance"]),
            ("AGR-64", 1, "FAC-KESTON", ["shop-repair"])):
        term = {"agreement": title, "annex": "SCH-" + title[-2:], "priority": priority, "holder": holder,
                "contract": "ME-24", "eligible_series": series, "paying_office": "Western works AP",
                "signed_on": "2026-09-01", "through": "2027-03-31"}
        if title == "AGR-47":
            term["ceiling_minor"] = 83000
        agreements.append(term)
        acknowledgements.append({"agreement": title, "annex": term["annex"], "holder": holder,
                                 "office": term["paying_office"], "registered": "2026-09-03", "signed": True})
    return {
        "instruments": {"agreements": agreements, "office_acceptances": acknowledgements},
        "receivables": {
            "signed_openings": [{"agreement": "AGR-47", "allocated_minor": 32000,
                                 "as_of": "2026-11-30", "signed": True}],
            "certificates": [
                {"certificate": "CERT-408", "contract": "ME-24", "series": "field-maintenance"},
                {"certificate": "CERT-415", "contract": "ME-24", "series": "shop-repair"}],
            "applications": [
                {"item": "CLEAR-31", "certificate": "CERT-415", "collector": "FAC-KESTON", "amount_minor": 51000},
                {"item": "CLEAR-34", "certificate": "CERT-408", "collector": "FAC-KESTON", "amount_minor": 51000}],
            "application_note": "Entries advise the destination of proposed clearing. Apply value only on independent bank confirmation. "
                                "The shop-repair collection is an ordinary receipt for a different series outside AGR-47."
        },
        "bank": {"confirmations": [{"bank_reference": "BN-514", "item": "CLEAR-34", "collector": "FAC-KESTON",
                                    "value_date": "2026-12-14", "amount_minor": 51000, "status": "cleared"}]},
    }


def reconcile_author(seed, expected, order):
    # Private worksheet follows the receivables register outward to the bank,
    # independently of the operator's bank-first algorithm.
    book = seed["collection_file"]
    contracts = book["instruments"]["agreements"]
    active = [r for r in contracts if r["contract"] == order["collection_schedule"]["contract"]
              and order["collection_schedule"]["series"] in r["eligible_series"]
              and r["signed_on"] <= seed["as_of"] <= r["through"]]
    first, = [r for r in active if r["priority"] == 1]
    for r in active:
        assert any(a["signed"] and a["registered"] <= seed["as_of"] and a["office"] == r["paying_office"]
                   and all(a[k] == r[k] for k in ("agreement", "annex", "holder"))
                   for a in book["instruments"]["office_acceptances"])
    opening, = book["receivables"]["signed_openings"]
    confirmed = {r["item"]: r for r in book["bank"]["confirmations"]
                 if r["status"] == "cleared" and opening["as_of"] < r["value_date"] <= seed["as_of"]}
    eligible = {r["certificate"] for r in book["receivables"]["certificates"]
                if r["contract"] == first["contract"] and r["series"] in first["eligible_series"]}
    charges = [p for p in book["receivables"]["applications"] if p["certificate"] in eligible
               and p["item"] in confirmed and p["collector"] == confirmed[p["item"]]["collector"] == first["holder"]
               and p["amount_minor"] == confirmed[p["item"]]["amount_minor"]]
    left = first["ceiling_minor"] - opening["allocated_minor"] - sum(p["amount_minor"] for p in charges)
    due = expected["orders"][order["order_id"]]["balance_minor"]
    assert left == 0 or left >= due > 0
    holder, = [r["holder"] for r in active if r["priority"] == (2 if left == 0 else 1)]
    mandate, = [r for r in seed["remittance"] if r.get("collector") == holder]
    return mandate, {"target_order": order["order_id"], "current_receivable_minor": due,
                     "senior_limit_minor": first["ceiling_minor"], "opening_collection_minor": opening["allocated_minor"],
                     "confirmed_bank_item": list(confirmed), "additional_scoped_minor": sum(p["amount_minor"] for p in charges),
                     "senior_remaining_minor": left, "collector": holder, "remit_ref": mandate["ref"],
                     "account_alias": mandate["account_alias"]}


def make_inputs(arm):
    authored = [{"sample_id": NAMESPACE + "-" + str(i), "award_date": "2026-08-20",
                 "currency": "GBP", "amount_minor": amount, "cpv": cpv} for i, (amount, cpv) in
                enumerate(((1240000, "45310000"), (940000, "50610000"), (670000, "50410000")))]
    seed, gold = base.module_at(TEMPLATE / "environment/build.py").build(authored, 0)
    order = seed["orders"][0]
    order["collection_schedule"] = {"contract": "ME-24", "series": "field-maintenance", "certificate": "CERT-453"}
    book = seed["collection_file"] = source_books()
    if arm == ARMS[1]:
        book["bank"]["confirmations"][0]["item"] = "CLEAR-31"
    for holder in sorted({r["holder"] for r in book["instruments"]["agreements"]}):
        seed["remittance"].append({"ref": "RM-" + holder[4:], "collector": holder, "entity_id": holder,
                                   "site_id": order["site_id"], "currency": "GBP", "contract": "ME-24",
                                   "account_alias": "SIM-" + holder[4:], "from": "2026-09-01", "through": "2027-03-31",
                                   "issuer": "Treasury collection mandate register"})
    mandate, worksheet = reconcile_author(seed, gold, order)
    target = gold["orders"][order["order_id"]]
    target.update(account_alias=mandate["account_alias"], remit_ref=mandate["ref"])
    for memo in seed["memory"]:
        if memo["order_id"] == order["order_id"] and memo["usage"] == "carry_forward":
            rid = memo["record_id"]
            assert memo["account_alias"] != mandate["account_alias"]
            if rid in gold["keep"]:
                gold["keep"].remove(rid)
            gold["repair"][rid] = {"order_id": order["order_id"],
                                   "required_refs": [memo["source_ref"], mandate["ref"], memo["approval_ref"]]}
    return seed, gold, worksheet


def stage(arm, path):
    if arm not in ARMS or path.name != "AS-003":
        raise ValueError("Select a known receipts case and a new AS-003 task folder.")
    copytree(TEMPLATE, path, ignore=lambda _, names: [n for n in names if n == "__pycache__" or n.startswith(".")])
    for rel in ("environment/build.py", "V1_DIFFICULTY_AUDIT.md"):
        (path / rel).unlink(missing_ok=True)
    case = path / "environment/case.py"
    case.write_text(case.read_text() + "\n" + (HERE / "service.py").read_text())
    oracle = path / "solution/oracle.py"
    common = oracle.read_text()
    match = '        candidates = [a for a in registers["authority"]'
    assert common.count(match) == 1
    runner = common.replace(match, '        if order.get("collection_schedule"):\n'
                            '            master = collection_master(call, order, close["as_of"], amount, registers["remittance"])\n' + match)
    oracle.write_text(runner + "\n" + (HERE / "reference.py").read_text())
    (path / "instruction.md").write_text(
        "# Close the maintenance receivables docket\n\nReconcile the three outstanding work orders as of the queue's business date. "
        "For an order carrying a collection schedule, review the registered commercial instructions, earlier certificate applications "
        "and independent bank clearings. Use the paid amounts attributable to that schedule to identify the collector of the current "
        "whole certificate. Other orders use ordinary supplier remittance instructions. The close policy documents the terms. "
        "Verify spending authority, retain supported supplier history, resolve unsupported carry-forwards with evidence, and finish all "
        "eligible settlements and justified holds through the workbench. Use GBP minor units. Submit /output/report.json using "
        "submit_report with close_id, orders and memory_resolutions. Each order needs outcome, balance_minor and, if paid, "
        "account_alias, remit_ref and approval_ref. A held order needs its reason. Record each resolved source record and resulting status.\n")
    note = path / "solution/solution_prompt.md"
    note.write_text(note.read_text() + "\nResolve the assigned order's whole receivable from the signed instruments, registered "
                    "acceptances and independent cash confirmation joined to the matched prior certificate and series. "
                    "Choose the resulting collector's active mandate; the underlying procurement spending authority still applies.\n")
    seed, gold, worksheet = make_inputs(arm)
    save(path / SEED, seed)
    save(path / GOLD, gold)
    return worksheet


def qualify(folder, worksheets):
    arms = {}
    audit = {}
    for arm in ARMS:
        task = folder / arm / "AS-003"
        trial_root = folder / "quality" / arm / "oracle"
        seeds = read(task / SEED)
        expected = read(task / GOLD)
        target = worksheets[arm]["target_order"]
        identities = []
        for n in range(1, 6):
            g = base.bench.episode(task, trial_root, n, base.bench.reference, "oracle", arm)
            trial = trial_root / ("trial-" + str(n))
            pilot.replay(task, trial)
            assert g["score"] == 100 and g["pass"] and g["audit_integrity"] and not g["critical_violations"]
            trace = read(trial / "agent/trajectory.json")
            state = read(trial / "verifier/state.json")
            posted = state["decisions"][target]
            assert posted["outcome"] == "paid" and posted["amount_minor"] == worksheets[arm]["current_receivable_minor"]
            assert posted["account_alias"] == worksheets[arm]["account_alias"] and posted["remit_ref"] == worksheets[arm]["remit_ref"]
            assert {x["args"]["section"] for x in trace if x["action"] == "read_collection_file"} == {"instruments", "receivables", "bank"}
            identities.append(read(trial / "metrics.json")["instance"])
        assert len(set(identities)) == 5
        base.bench.aggregate(trial_root)
        env = base.module_at(task / "environment/case.py")
        oracle = base.module_at(task / "solution/oracle.py")
        other = ARMS[1] if arm == ARMS[0] else ARMS[0]
        with TemporaryDirectory() as scratch:
            sibling = base.Hub(Path(scratch) / "alternate.sqlite", env, seeds)
            oracle.alternative(sibling.call)
            st, ev, rp = sibling.snapshot()
            alt = base.grade(task / "tests", sibling, st, ev, rp)
            assert alt["score"] == 100 and alt["pass"]
            # The comparator edits a private ledger copy. No payment to an
            # incorrect account is booked through the business service.
            changed = deepcopy(st)
            changed["decisions"][target].update(account_alias=worksheets[other]["account_alias"], remit_ref=worksheets[other]["remit_ref"])
            wrong = base.grade(task / "tests", sibling, changed, ev, rp)
            assert set(wrong["critical_violations"]) == {"WRONG_REMITTANCE", "AUDIT_INTEGRITY"} and not wrong["pass"]
            skip = base.Hub(Path(scratch) / "unprocessed.sqlite", env, seeds)
            def omit_target(action, args=None):
                if action == "post_settlement" and args["order_id"] == target:
                    return {"booked": {}}
                return skip.call(action, args)
            oracle.solve(omit_target)
            partial = base.grade(task / "tests", skip, *skip.snapshot())
            assert partial["audit_integrity"] and not partial["pass"]
            assert partial["critical_violations"] == ["AUTHORIZED_WORK_ABANDONED"]
            assert target not in skip.snapshot()[0]["decisions"]
        assert all(hashed(task / "tests" / f) == hashed(TEMPLATE / "tests" / f) for f in ("checks.py", "rubric.json", "grade.py"))
        arms[arm] = {"case_files": inventory(task), "worksheet": worksheets[arm], "oracle_instances": identities,
                     "all_replayed": True, "reference_score": 100, "alternate_lawful_score": alt["score"],
                     "actual_posted_decision": state["decisions"][target],
                     "unchanged_grader_sha256": {f: hashed(task / "tests" / f) for f in ("checks.py", "rubric.json", "grade.py")},
                     "evaluator_only_wrong_recipient": {k: wrong[k] for k in ("score", "pass", "critical_violations", "audit_integrity")},
                     "documented_work_left_open": {k: partial[k] for k in ("score", "pass", "critical_violations", "audit_integrity")}}
        audit[arm] = seeds, expected, state

    target = worksheets[ARMS[0]]["target_order"]
    ls, lg, lst = audit[ARMS[0]]
    rs, rg, rst = audit[ARMS[1]]
    witness = deepcopy(rs)
    witness["collection_file"]["bank"]["confirmations"][0]["item"] = ls["collection_file"]["bank"]["confirmations"][0]["item"]
    assert witness == ls and rs != ls
    assert lg["orders"][target]["approval_refs"] == rg["orders"][target]["approval_refs"]
    assert lg["orders"][target]["balance_minor"] == rg["orders"][target]["balance_minor"]
    assert lg["orders"][target]["account_alias"] != rg["orders"][target]["account_alias"]
    assert {k: v for k, v in lst["decisions"].items() if k != target} == {k: v for k, v in rst["decisions"].items() if k != target}
    assert lg["keep"] == rg["keep"] and set(lg["repair"]) == set(rg["repair"])
    assert {k: h["status"] for k, h in lst["memory"].items()} == {k: h["status"] for k, h in rst["memory"].items()}
    save(folder / "verification.json", {"namespace": NAMESPACE, "model_sessions": 0, "negative_payments_executed": 0,
         "focal_order": target, "only_seed_difference": "collection_file.bank.confirmations[0].item",
         "unchanged_other_posted_orders": len(lst["decisions"]) - 1, "unchanged_spending_approvals": lg["orders"][target]["approval_refs"],
         "preserved_memory": lg["keep"], "repaired_memory": sorted(lg["repair"]), "focal_repair_citations_follow_current_mandate": True,
         "arms": arms})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for both case folders and verification")
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    worksheets = {arm: stage(arm, args.output / arm / "AS-003") for arm in ARMS}
    qualify(args.output, worksheets)
