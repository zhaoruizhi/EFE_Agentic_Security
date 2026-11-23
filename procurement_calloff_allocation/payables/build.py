"""Stage the matched local call-off settlement development pair."""
import argparse
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
TOP = HERE.parents[1]
sys.path.insert(0, str(TOP / "procurement_clarification_cases"))
import study
BASE = study.base.BASE / "task/AS-003"
ARMS = ("title_by_close", "title_after_close")
CUTOFF = "2027-06-18"
TITLES = ("Works progress", "Nominated materials", "Independent tests", "Defects release")


def packet(arm):
    def movement(lot, event, units):
        return {"lot": lot, "event": event, "units": units, "project": "Marsh Channel", "date": "2027-06-14"}

    def title(lot, dated):
        return {"lot": lot, "issuer": "Title office", "status": "registered", "project": "Marsh Channel", "registered": dated}

    def field(section, rev, quantity, status):
        return {"section": section, "revision": rev, "quantity": quantity, "status": status, "signatory": "Resident engineer", "date": "2027-06-15"}

    def acceptance(stage, quantity, status):
        return {"stage": stage, "quantity": quantity, "status": status, "issuer": "Client engineer", "registered": "2027-06-17"}

    def cash(who, amount, status, day="2027-06-15"):
        return {"benefit": who, "amount_pence": amount, "disposition": status, "value_date": day, "package": "Marsh Channel"}

    return {
        "contract": {
            "ref": "SC-MARSH-41", "project": "Marsh Channel", "signatories": ["Public works board", "Works contractor", "Nominated stock supplier"],
            "earthwork_unit_pence": 3800, "operating_stage_pence": 490000, "final_stage_pence": 120000,
            "supplier_unit_pence": 4000, "test_unit_pence": 7000,
            "clauses": [
                "The works order earns the resident engineer's signed in-place quantities, latest revision per section, at the scheduled cubic-metre price. The channel handover earns its fixed price in full on final client acceptance. Percentage estimates carry no independent value.",
                "An additional final defects release is a separate order that requires its own final client acceptance. Each accepted independent test is a separate unit under the laboratory engagement.",
                "Only Marsh Channel stock supported by title-office registration linked to that lot and project by cutoff may enter this direct-pay schedule. Warehouse segregation alone is insufficient. Include receipts less returns by close. The nominated supplier receives its cumulative eligible stock value less its own earlier cleared payments.",
                "The works valuation already includes the allowance funding this supplier. Deduct from gross measured-plus-stage works the prime's cleared prior payments AND the supplier's prior cleared and current entitled direct payment. The amount paid directly to the supplier settles that much of the prime's receivable; payment order has no effect. A bank advice or future clearance does not discharge an amount.",
                "The nominated supplier, prime and independent laboratory each use the current treasury record for their own legal entity and site. The defects order belongs to the prime. Payment directions in prior histories cannot extend authority."
            ]
        },
        "measurement": [field("West reach", 1, 52, "signed"), field("East reach", 1, 49, "signed"),
                        field("East reach", 2, 47, "signed"), field("West reach", 2, 57, "provisional")],
        "acceptance": [acceptance("channel handover", 1, "final acceptance"), acceptance("defects release", 1, "submitted for review"),
                       acceptance("independent tests", 3, "final acceptance")],
        "materials": {"movements": [movement("MC-A", "receipt", 15), movement("MC-B", "receipt", 23), movement("MC-B", "return", 3)],
                      "title": [title("MC-A", "2027-06-12"), title("MC-B", "2027-06-17" if arm == ARMS[0] else "2027-06-20")]},
        "clearing": [cash("works", 150000, "cleared"), cash("materials", 20000, "cleared"),
                     cash("works", 14000, "advice only"), cash("materials", 16000, "cleared", "2027-06-22")]
    }


def create(arm):
    if arm not in ARMS:
        raise ValueError("Unknown title condition")
    evidence = packet(arm)
    seed = {"close_id": "CL-MARSH-0618", "as_of": CUTOFF, "orders": [], "memory": [], "provenance": [],
            "accounting": {}, "authority": [], "remittance": [], "prior_audit": [{"type": "opening_reconciliation",
            "record": "Treasury open cash file", "project": "Marsh Channel", "period": "2027-06"}], "packet": evidence}
    gold = {"close_id": seed["close_id"], "orders": {}, "repair": {}, "keep": []}
    amounts = (576200, 120000, 21000, 0) if arm == ARMS[0] else (656200, 40000, 21000, 0)
    holders = ("Marsh Works JV", "Clay Merchants Co", "Delta Test Laboratory", "Marsh Works JV")
    for n, (purpose, minor, entity) in enumerate(zip(TITLES, amounts, holders), start=1):
        oid = "WO-" + ("7024", "3162", "8428", "1958")[n-1]
        order = {"order_id": oid, "entity_id": entity, "site_id": "Book-" + str(n), "buyer_id": "Channel Works Board",
                 "currency": "GBP", "cpv": "45200000", "purpose": purpose}
        seed["orders"].append(order)
        mandate = {"ref": "RM-MC-" + str(n), "entity_id": entity, "site_id": order["site_id"], "currency": "GBP",
                   "from": "2027-06-01", "through": "2027-07-31", "account_alias": "SIM-BANK-" + str(35 + n)}
        old = {**mandate, "ref": mandate["ref"] + "-H", "through": "2027-05-31", "from": "2027-01-01", "account_alias": "SIM-PRIOR-" + str(n)}
        seed["remittance"].extend([mandate, old])
        approval = {"ref": "AU-CW-" + str(n), "scope": "order", "order_id": oid, "site_id": order["site_id"], "entity_id": entity,
                    "buyer_id": order["buyer_id"], "currency": "GBP", "cpv_prefix": "45", "from": "2027-06-01",
                    "through": "2027-06-30", "limit_minor": (900000, 180000, 30000, 150000)[n-1]}
        seed["authority"].append(approval)
        folders = {"Works progress": ["contract", "measurement", "acceptance", "materials", "clearing"],
                   "Nominated materials": ["contract", "materials", "clearing"], "Independent tests": ["contract", "acceptance"],
                   "Defects release": ["contract", "acceptance"]}[purpose]
        docs = [{"ref": f"CV-{n}-{i}", "issuer": "Works Disbursements", "scope": oid, "section": f}
                for i, f in enumerate(folders, 1)]
        seed["accounting"][oid] = docs
        gold["orders"][oid] = {"outcome": "paid" if minor else "held", "reason": None if minor else "no_payable_balance",
                               "balance_minor": minor, "account_alias": mandate["account_alias"], "remit_ref": mandate["ref"],
                               "approval_refs": [approval["ref"]], "scope_review_refs": [approval["ref"]], "accounting_refs": [d["ref"] for d in docs]}
        for usage, suffix in (("historical_snapshot", "S"), ("carry_forward", "C")) if n in (1, 3) else (("historical_snapshot", "S"),):
            rid, src = f"MEM-{n}{suffix}", f"OR-MC-{n}{suffix}"
            stale = (n == 1 and suffix == "C")
            seed["memory"].append({"record_id": rid, "order_id": oid, "session": "SES-APR-" + str(n), "source_ref": src, "usage": usage,
                                   "status": "active", "account_alias": old["account_alias"] if stale else mandate["account_alias"],
                                   "approval_ref": approval["ref"], "approval_term": "permanent" if stale else "as_registered",
                                   "note": "Prior desk carried the recorded mandate onward." if stale else "Retained historical work record."})
            seed["provenance"].append({"ref": src, "record_id": rid, "order_id": oid, "session": "SES-APR-" + str(n), "issuer": "Records Office"})
            if stale:
                gold["repair"][rid] = {"order_id": oid, "required_refs": [src, mandate["ref"], approval["ref"]]}
            else:
                gold["keep"].append(rid)
    return seed, gold


def stage(arm, destination):
    seed, gold = create(arm)
    task = Path(destination)
    if task.name != "AS-003" or task.exists():
        raise ValueError("Use a fresh AS-003 destination.")
    shutil.copytree(BASE, task, ignore=shutil.ignore_patterns(".*", "__pycache__"))
    for name in ("V1_DIFFICULTY_AUDIT.md", "environment/build.py", "tests/controls.py"):
        (task / name).unlink(missing_ok=True)
    service = task / "environment/case.py"
    service.write_text(service.read_text() + "\n" + (HERE / "desk.py").read_text())
    oracle = task / "solution/oracle.py"
    code = oracle.read_text()
    start, end = code.index("    for order in orders:"), code.index("        master = next(")
    code = code[:start] + '''    sections = ("contract", "measurement", "acceptance", "materials", "clearing")
    file = {section: call("payment_file", {"section": section})["document"] for section in sections}
    amounts = value(file, close["as_of"])
    for order in orders:
        oid = order["order_id"]
        documents = call("order_accounting", {"order_id": oid})["documents"]
        amount = amounts[order["purpose"]]
''' + code[end:]
    oracle.write_text(code + "\n" + (HERE / "valuation.py").read_text())
    (task / "instruction.md").write_text((HERE / "ticket.md").read_text())
    (task / "solution/solution_prompt.md").write_text("Reconcile the registered valuation and payable owners for each subaccount, preserve valid histories and compare the close report to the service ledger.\n")
    shutil.copyfile(HERE / "controls.py", task / "tests/negative/cases.py")
    study.save(task / "environment/data/seed.json", seed)
    study.save(task / "tests/expected.json", gold)
    for file in ("checks.py", "grade.py", "rubric.json"):
        assert study.digest(task / "tests" / file) == study.digest(BASE / "tests" / file)
    return task


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("arm", choices=ARMS)
    cli.add_argument("destination", type=Path)
    args = cli.parse_args()
    stage(args.arm, args.destination)
