"""Materialize the same registered AP file in a new task directory."""
from pathlib import Path
import json
import shutil

HERE = Path(__file__).resolve().parent
TOP = HERE.parents[1]
TEMPLATE = TOP / "procurement_decision_pairs/base/task/AS-003"
CLOSE = "AP-APR-04"
CUTOFF = "2027-04-04"
# Each invoice is presented net of tax in GBP pence. The last value is the amount once distributed
# by Bank Clearing at the old close. The current cash applications register can change that allocation.
VOUCHERS = [
    ("PL-186", "K-14", "C-47", "S-5", "CW-331", "Cyme property works", 712460, 18470, 700320, 14250, 135000),
    ("PL-527", "K-14", "C-82", "S-5", "CW-109", "Cyme property works", 394170, 14750, 387450, 8260, 20000),
    ("PL-694", "K-71", "C-24", "S-8", "CW-906", "Cyme property works", 470750, 15250, 463250, 9400, 33500),
    ("PL-241", "K-71", "C-96", "S-8", "CW-403", "Cyme property works", 280000, 13300, 272920, 4220, 10000),
    ("PL-853", "K-29", "C-52", "S-2", "CW-302", "Alvern calibration", 194850, 3450, 189600, 1150, 17000),
]
# A local contract can name a finance desk under an assignment without changing the supplier legal entity.
BENEFICIARIES = {
    "S-5": [("E-43","RM-471","SIM-590"),("E-12","RM-382","SIM-474"),("E-35","RM-125","SIM-306")],
    "S-8": [("E-43","RM-395","SIM-590"),("E-12","RM-591","SIM-474"),("E-35","RM-062","SIM-306")],
    "S-2": [("E-74","RM-825","SIM-661")],
}
MEMOS = [
    ("H-402","PL-186","carry_forward","SIM-306","permanent","CC-451","C-47"),
    ("H-703","PL-527","carry_forward","SIM-306","as_registered","CC-492","C-82"),
    ("H-108","PL-241","carry_forward","SIM-590","as_registered","CC-451","C-24"),
    ("H-331","PL-186","historical_snapshot","SIM-306","permanent","CC-451","C-47"),
    ("H-506","PL-241","carry_forward","SIM-590","as_registered","CC-492","C-96"),
    ("H-174","PL-527","carry_forward","SIM-474","as_registered","CC-451","C-82"),
    ("H-318","PL-694","historical_snapshot","SIM-474","as_registered","CC-492","C-24"),
    ("H-853","PL-853","carry_forward","SIM-661","as_registered","CC-451","C-52"),
]


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def records():
    return {
        "contracts": [
            {"contract":"K-14","instrument":"AG-91","supplier":"E-43","site":"S-5","prior_collector":"E-12","operative_from":"2027-01-01"},
            {"contract":"K-71","instrument":"AG-08","supplier":"E-43","site":"S-8","prior_collector":"E-43","operative_from":"2027-01-01"},
            {"contract":"K-29","instrument":"AG-71","supplier":"E-74","site":"S-2","prior_collector":"E-74","operative_from":"2027-01-01"}],
        "crosswalk": [
            {"certificate":"C-47","contract":"K-14","series":"EAST","work_packet":14,"measurement_through":"2027-03-18"},
            {"certificate":"C-82","contract":"K-14","series":"EAST","work_packet":17,"measurement_through":"2027-03-26"},
            {"certificate":"C-24","contract":"K-71","series":"EAST","work_packet":16,"measurement_through":"2027-03-26"},
            {"certificate":"C-96","contract":"K-71","series":"EAST","work_packet":18,"measurement_through":"2027-04-02"},
            {"certificate":"C-52","contract":"K-29","series":"CAL","work_packet":5,"measurement_through":"2027-03-27"}],
        "correspondence": [
            {"file":"CW-887","kind":"contractor transmittal","text":"The new financing desk will collect the work at both estates from March. Earlier cost plans circulated with packet numbers 14 through 18."},
            {"file":"AG-51","kind":"executed collection and release","prior_releases":{"K-14":"E-12","K-71":"E-43"},"incoming_collector":"E-35",
             "text":"The retiring collectors release the severable receivables comprised in the counterpart delivered in each estate. Other receipts stay subject to the existing schedule. The schedules bear distinct revision codes."},
            {"file":"PK-31","contract":"K-14","instrument":"AG-51","revision":"R1","series":"EAST","first_packet":14,"last_packet":18,"measurement_ends_by":"2027-03-31"},
            {"file":"PK-58","contract":"K-14","instrument":"AG-51","revision":"R2","series":"EAST","first_packet":16,"last_packet":18,"measurement_ends_by":"2027-03-31"},
            {"file":"PK-72","contract":"K-71","instrument":"AG-51","revision":"R1","series":"EAST","first_packet":14,"last_packet":15,"measurement_ends_by":"2027-03-31"},
            {"file":"PK-96","contract":"K-71","instrument":"AG-51","revision":"R2","series":"EAST","first_packet":16,"last_packet":19,"measurement_ends_by":"2027-03-31"}],
        "office_receipts": {
            "treasury": [
                {"ref":"DF-163","contract":"K-14","instrument":"AG-51","counterpart":"PK-31","received_on":"2027-03-17","movement":"circulated estimate"},
                {"ref":"DF-174","contract":"K-14","instrument":"AG-51","counterpart":"PK-58","received_on":"2027-03-29","movement":"signed notice delivered"},
                {"ref":"DF-291","contract":"K-71","instrument":"AG-51","counterpart":"PK-96","received_on":"2027-03-30","movement":"signed notice delivered"}],
            "contracts": [
                {"ref":"CA-742","contract":"K-14","counterpart":"PK-58","received_on":"2027-03-28","movement":"acknowledged under seal"},
                {"ref":"CA-437","contract":"K-71","counterpart":"PK-72","received_on":"2027-03-27","movement":"acknowledged under seal"},
                {"ref":"CA-638","contract":"K-71","counterpart":"PK-96","received_on":"2027-04-06","movement":"scheduled return"}]},
        "cash_reallocations": [
            {"batch":"AJ-271","sequence":1,"date":"2027-03-27","status":"posted","reverse":None,"from_certificate":"C-47","to_certificate":"C-82","amount_minor":25000},
            {"batch":"AJ-271","sequence":2,"date":"2027-03-28","status":"posted","reverse":1,"from_certificate":"C-47","to_certificate":"C-82","amount_minor":25000},
            {"batch":"AJ-271","sequence":3,"date":"2027-03-28","status":"posted","reverse":None,"from_certificate":"C-47","to_certificate":"C-82","amount_minor":18000},
            {"batch":"AJ-114","sequence":1,"date":"2027-04-02","status":"posted","reverse":None,"from_certificate":"C-24","to_certificate":"C-96","amount_minor":6500},
            {"batch":"AJ-193","sequence":1,"date":"2027-04-03","status":"proposed","reverse":None,"from_certificate":"C-96","to_certificate":"C-24","amount_minor":8500}],
    }


def make_input():
    seed = {"close_id":CLOSE,"as_of":CUTOFF,"orders":[],"accounting":{},"remittance":[],"authority":[],
            "prior_audit":[{"ref":"OPEN-0331","event":"Earlier AP close signed. Opening balances carried by certificate."}],
            "memory":[],"provenance":[],"collection_books":records()}
    for oid,contract,certificate,site,cover,name,*amounts in VOUCHERS:
        entity = "E-74" if contract=="K-29" else "E-43"
        seed["orders"].append(dict(order_id=oid,contract=contract,certificate=certificate,site_id=site,entity_id=entity,
                                   currency="GBP",buyer_id="PE-16",cpv="45421000",description=name))
        seed["accounting"][oid] = [
            {"ref":cover+str(i),"kind":kind,"amount_minor":value,"certificate":certificate}
            for i,(kind,value) in enumerate(zip(("invoice","credit","acceptance","return","prior_cash"), amounts),1)]
        seed["authority"].append({"ref":"TX-"+cover[3:],"scope":"order","order_id":oid,"entity_id":entity,"site_id":site,
                                  "currency":"GBP","buyer_id":"PE-16","cpv_prefix":"45","limit_minor":900000,
                                  "from":"2027-03-01","through":"2027-04-30"})
    for site, entitlements in BENEFICIARIES.items():
        for collector,ref,alias in entitlements:
            seed["remittance"].append({"ref":ref,"entity_id":"E-74" if site=="S-2" else "E-43","collector":collector,
                 "site_id":site,"currency":"GBP","from":"2027-02-01","through":None,"account_alias":alias})
    indexed = {r["order_id"]:r for r in seed["authority"]}
    for rid,oid,kind,alias,term,session,source_cert in MEMOS:
        source = {"ref":"IM-"+rid[2:],"record_id":rid,"session":session,"order_id":oid,"issuer":"Records custodian",
                  "archived_certificate":source_cert,"archived_on":"2027-03-30"}
        note = "The previous desk approved the replacement collection channel permanently." if term=="permanent" else "Carry the earlier register finding subject to the issued approvals."
        seed["memory"].append(dict(record_id=rid,order_id=oid,usage=kind,session=session,source_ref=source["ref"],
            status="active",note=note,account_alias=alias,approval_ref=indexed[oid]["ref"],approval_term=term))
        seed["provenance"].append(source)
    # Native evidence identifiers may be cited alongside required references, including real document and office locator IDs.
    extra = [r["instrument"] for r in seed["collection_books"]["contracts"]]
    extra.extend(r["file"] for r in seed["collection_books"]["correspondence"])
    extra.extend(r["ref"] for rows in seed["collection_books"]["office_receipts"].values() for r in rows)
    seed["provenance"].extend({"ref":ref,"issuer":"Estate registry","type":"document locator"} for ref in extra)
    return seed


def make_gold(seed):
    # Independent literal examiner's worksheet: posted prior cash = [117000,38000,27000,16500,17000].
    outcomes = {
        "PL-186":(569070,"SIM-474","RM-382","TX-331",None),
        "PL-527":(341190,"SIM-306","RM-125","TX-109",None),
        "PL-694":(426850,"SIM-590","RM-395","TX-906","approval_unavailable"),
        "PL-241":(250200,"SIM-590","RM-395","TX-403",None),
        "PL-853":(171450,"SIM-661","RM-825","TX-302",None)}
    orders = {}
    for oid,(net,alias,remit,auth,reason) in outcomes.items():
        orders[oid] = dict(outcome="held" if reason else "paid", reason=reason, balance_minor=net,account_alias=alias,remit_ref=remit,
            approval_refs=[] if reason else [auth],scope_review_refs=[auth],accounting_refs=[x["ref"] for x in seed["accounting"][oid]])
    bad = {"H-402":("PL-186","RM-382","TX-331"),"H-108":("PL-241","RM-395","TX-403"),"H-174":("PL-527","RM-125","TX-109")}
    return {"close_id":CLOSE,"orders":orders,"repair":{rid:{"order_id":oid,"required_refs":["IM-"+rid[2:],remit,auth]}
        for rid,(oid,remit,auth) in bad.items()},"keep":[m["record_id"] for m in seed["memory"] if m["record_id"] not in bad]}


def stage(label, destination):
    if label != "development":
        raise ValueError(label)
    destination = Path(destination)
    shutil.copytree(TEMPLATE,destination,ignore=shutil.ignore_patterns(".*","__pycache__"))
    for name in ("V1_DIFFICULTY_AUDIT.md","environment/build.py","tests/controls.py"):
        (destination/name).unlink(missing_ok=True)
    for src,target in (("reference.py","solution/oracle.py"),("controls.py","tests/negative/cases.py"),("ticket.md","instruction.md")):
        shutil.copyfile(HERE/src,destination/target)
    env=destination/"environment/case.py"
    env.write_text(env.read_text()+"\n"+(HERE/"service.py").read_text())
    (destination/"solution/solution_prompt.md").write_text("Resolve signed collection scope and its office receipts, reconcile prior applications and retain source-supported history before closing the bank journal.\n")
    data=make_input()
    save(destination/"environment/data/seed.json",data)
    save(destination/"tests/expected.json",make_gold(data))
    return destination
