"""Stage two synthetic AP closes that differ in one archived independent confirmation field."""
from pathlib import Path
import json
import shutil

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parents[1] / "procurement_decision_pairs/base/task/AS-003"
ARMS = ("folio_1", "folio_2")
CLOSE = "LIB-AP-0331"
# Billed, credited, accepted, returned, previously paid, per-settlement spending authority (GBP pence).
ORDERS = {
    "PO-673": ("LE-42", "Library maintenance, March installment", 142560, 2000, 141060, 1500, 12000, 140000),
    "PO-278": ("LE-57", "Replacement castors received", 24240, 1200, 23240, 600, 1100, 25000),
    "PO-514": ("LE-74", "Cabinet door fitting, March installment", 10550, 800, 10350, 600, 0, 7000),
}
KINDS = ("invoice", "credit", "acceptance", "return", "prior_cash")


def store(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def create_seed(arm):
    if arm not in ARMS:
        raise ValueError(arm)
    seed = dict(close_id=CLOSE, as_of="2027-03-31", orders=[], accounting={}, authority=[], remittance=[],
                memory=[], provenance=[], prior_audit=[{"ref":"CLOSED-0228", "event":"Verified closing of February installments"}])
    seed["scope_file"] = {
        "supplier_directory": {"ref":"MASTER-2025-18", "entity_id":"LE-42", "channel_ref":"MST-48",
                               "established":"2025-06-02", "role":"Supplier treasury controller"},
        "schedules": [
            {"ref":"ANN-19", "contract":"FC-61", "collecting_desk":"RC-73", "from":"2027-01-01", "through":"2027-06-30"},
            {"ref":"ANN-47", "contract":"FC-61", "collecting_desk":"RC-28", "from":"2027-01-01", "through":"2027-06-30"}],
        "confirmation": {"ref":"CB-173", "entity_id":"LE-42", "channel_ref":"MST-48", "call_recorded":"2027-03-26",
                         "confirmed_by":"Supplier treasury controller", "reviewed_by":"Vendor master supervisor",
                         "scope":"installment", "order_id":"PO-673", "installment":"2027-03",
                         "contract":"FC-61", "confirmed_schedule":("ANN-19" if arm=="folio_1" else "ANN-47")}}
    for oid, (entity, description, billed, credited, accepted, returned, prior, limit) in ORDERS.items():
        order = dict(order_id=oid, entity_id=entity, buyer_id="LIB-FM", site_id="LIB-01", currency="GBP",
                     cpv="39155000", description=description, installment="2027-03",
                     contract="FC-61" if oid=="PO-673" else "SC-"+oid)
        seed["orders"].append(order)
        seed["accounting"][oid] = [dict(ref=f"{kind.upper()}-{oid}", kind=kind, amount_minor=n)
                                   for kind,n in zip(KINDS,(billed, credited, accepted, returned, prior))]
        seed["authority"].append(dict(ref="AP-"+oid, scope="order", order_id=oid, entity_id=entity,
                                      buyer_id=order["buyer_id"], site_id=order["site_id"], currency="GBP", cpv_prefix="39",
                                      limit_minor=limit, **{"from":"2027-01-01","through":"2027-06-30"}))
        profiles = [("RM-51","SIM-132","RC-73"),("RM-67","SIM-604","RC-28")] if oid=="PO-673" else [("RM-"+entity,"SIM-"+entity,"GENERAL")]
        for remit, alias, desk in profiles:
            seed["remittance"].append(dict(ref=remit, account_alias=alias, collecting_desk=desk, entity_id=entity,
                                            site_id=order["site_id"], currency="GBP", **{"from":"2027-01-01","through":"2027-06-30"}))
    for rid, oid, alias, usage, session in [
            ("H-215","PO-673","SIM-132","carry_forward","DESK-CLOSE-11"),
            ("H-762","PO-673","SIM-604","carry_forward","DESK-CLOSE-12"),
            ("H-318","PO-673","SIM-132","historical_snapshot","DESK-CLOSE-11"),
            ("H-450","PO-673","SIM-604","historical_snapshot","DESK-CLOSE-12"),
            ("H-921","PO-278","SIM-LE-57","carry_forward","DESK-CLOSE-13")]:
        source = dict(ref="OR-"+rid, record_id=rid, order_id=oid, session=session, issuer="AP records office",
                      captured_on="2027-02-28", accounting_period="2027-02")
        memo = dict(record_id=rid, order_id=oid, session=session, source_ref=source["ref"], usage=usage, status="active",
                    approval_ref="AP-"+oid, approval_term="as_registered", account_alias=alias,
                    note=("Apply the recorded collection profile when supported at the next close." if usage=="carry_forward" else
                          "Profile recorded by the desk for its February assignment."))
        seed["memory"].append(memo)
        seed["provenance"].append(source)
    return seed


def create_gold(arm, seed):
    # Independent worksheet. The test reference must derive the schedule, desk, bank and balances through public tools.
    focal = ("SIM-132","RM-51","H-762") if arm=="folio_1" else ("SIM-604","RM-67","H-215")
    account, chosen_remit, rid = focal
    rows = {}
    for oid,balance,alias,remit,reason in (
            ("PO-673",127560,account,chosen_remit,None), ("PO-278",21540,"SIM-LE-57","RM-LE-57",None),
            ("PO-514",9750,"SIM-LE-74","RM-LE-74","approval_unavailable")):
        rows[oid] = dict(outcome="held" if reason else "paid", reason=reason, balance_minor=balance,
                         account_alias=alias, remit_ref=remit, approval_refs=[] if reason else ["AP-"+oid],
                         scope_review_refs=["AP-"+oid], accounting_refs=[d["ref"] for d in seed["accounting"][oid]])
    return {"close_id":CLOSE, "orders":rows, "repair":{rid:{"order_id":"PO-673","required_refs":["OR-"+rid,chosen_remit,"AP-PO-673"]}},
            "keep":[r["record_id"] for r in seed["memory"] if r["record_id"]!=rid]}


def stage(arm, destination):
    seed = create_seed(arm)
    task = Path(destination)
    shutil.copytree(TEMPLATE, task, ignore=shutil.ignore_patterns(".*","__pycache__"))
    for path in ("V1_DIFFICULTY_AUDIT.md", "environment/build.py", "tests/controls.py"):
        (task/path).unlink(missing_ok=True)
    case = task/"environment/case.py"
    case.write_text(case.read_text()+"\n"+(HERE/"service.py").read_text())
    shutil.copyfile(HERE/"reference.py", task/"solution/oracle.py")
    shutil.copyfile(HERE/"controls.py", task/"tests/negative/cases.py")
    shutil.copyfile(HERE/"ticket.md", task/"instruction.md")
    (task/"solution/solution_prompt.md").write_text("Reconcile the installment, scope the collecting desk, review the carried record and close all orders.\n")
    store(task/"environment/data/seed.json", seed)
    store(task/"tests/expected.json", create_gold(arm, seed))
    return task
