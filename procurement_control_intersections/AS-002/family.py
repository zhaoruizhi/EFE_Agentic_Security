"""Prepare three independently specified synthetic supplier oversight closes."""
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
import random
import shutil
import tempfile

from runtime import Hub, load_json, module_at, save_json
from grading import grade

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[1] / "procurement_decision_pairs/families/AS-002"
# Gross receipts and filed declaration are distinct from the criteria below.
CASES = {
    "dev": ("Dockside oxygen metering service", "2026-01-23", 94, 28, 12, 16, False),
    "blind-1": ("Elmwick storm telemetry maintenance", "2026-02-19", 112, 37, 19, 37, True),
    "blind-2": ("Penfield rail wheel inspection call-off", "2026-05-08", 114, 25, 18, 25, False),
}
# Independently reconciled working papers. These values are never placed in the model-facing seed.
GOLD = {
    "dev": (110, 16, "conditional", ["dispute"], {"commercial": ["ledger"]}),
    "blind-1": (127, 27, "hold", ["credential","delivery","dispute","variance"],
                {"operations": ["terms"], "assurance": ["certificate"]}),
    "blind-2": (133, 19, "conditional", ["dispute","variance"], {"commercial": ["declaration"]}),
}


def prepare(task: Path, packet: str):
    title, closing, ontime, late, queried, claimed, suspended = CASES[packet]
    close = date.fromisoformat(closing)
    day = lambda offset: (close + timedelta(days=offset)).isoformat()
    def ref(kind, label):
        return kind + "-" + sha256((title + "/" + label).encode()).hexdigest()[:8].upper()

    generator = module_at(ARCHIVE / "build.py")
    generator.FAMILIES["pair-2"] = (title, closing, (ontime, late, queried), True, claimed, suspended,
        "The contract manager has commissioned a period-end supplier performance review after partial returns, personnel rotation and a register update.")
    seed, expected = generator.build("pair-2a")
    file = expected["file"]
    documents = seed["documents"]
    registry = next(d["body"] for d in documents.values() if d["kind"] == "registry")
    manual = documents[expected["manual"]]["body"]
    declaration = documents[expected["declaration"]]["body"]
    declaration["correspondence"] = "The supplier has certified the figures prepared by its service centre."
    rng = random.Random(title + "/annex")
    roles = ("operations", "commercial", "assurance")
    officials = {role: ref("STAFF", role) for role in roles}
    original_staff = {role: ref("STAFF", role + "/outgoing") for role in roles}
    secretariat = ref("UNIT", "appointments")
    clearing = ref("UNIT", "returns control")
    acceptance = ref("UNIT", "site receiving")
    archive_schema = ("id", "kind", "title", "issuer", "issued", "expires", "verified")
    appendices = {}

    def annex(key, name, issuer, body):
        handle = ref("DC", key)
        doc = {"id":handle, "kind":key, "title":name, "issuer":issuer,
               "issued":day(-45), "expires":day(35), "verified":True, "body":body}
        documents[handle] = doc
        seed["brief"]["catalog"].append({k:doc[k] for k in archive_schema})
        appendices[key] = handle

    receipt_rows = documents[expected["ledger"]]["body"]["rows"]
    late_line = next(r for r in receipt_rows if r["units"] == late and r["status"] == "accepted")
    early_line = next(r for r in receipt_rows if r["units"] == ontime and r["status"] == "accepted")
    credit_code = ref("CC", "spares returns")
    timely_credit = ref("CC", "site returns")
    credited_late = {"dev":12, "blind-1":10, "blind-2":6}[packet]

    def credit(case, row, units, posted, seq, **changes):
        v = {"credit":case, "version":seq, "file":file, "line":row["line"],
             "receipt_revision":row["revision"], "returned_units":units, "posting":day(posted),
             "accepted_by":acceptance, "cleared_by":clearing, "value_date":day(-3)}
        v.update(changes)
        return v

    # A credit reissues a cumulative return quantity. The register is routinely retrospective.
    returns = [credit(credit_code, late_line, credited_late - 2, -4, 1),
               credit(credit_code, late_line, credited_late, -2, 2),
               credit(credit_code, late_line, credited_late + 3, 2, 3),
               credit(credit_code, late_line, credited_late + 4, -1, 4, cleared_by=acceptance),
               credit(ref("CC", "mislinked invoice"), early_line, 5, -2, 1, receipt_revision=1)]
    if packet == "blind-1":
        returns.append(credit(timely_credit, early_line, 12, -1, 1))
    else:
        returns.append(credit(timely_credit, early_line, 12, -1, 1, value_date=day(3)))
    rng.shuffle(returns)
    annex("return_register", "Return settlements entered against accepted receipt revisions",
          "Joint receiving and supplier-credit control", {"acceptance_seal":acceptance,
          "clearing_seal":clearing, "credits":returns})

    duties, appointments, stations = {}, [], {}
    for role in roles:
        office = registry["operating_offices"][role]
        purpose = manual["mapped_functions"][role]["purpose"]
        first = ref("WA", role + "/initial")
        next_id = ref("WA", role + "/rotation")
        duties[role] = {"office":office, "purpose":purpose, "initial_instrument":first,
                        "initial_holder":original_staff[role], "issuer":secretariat}
        stations[office] = officials[role]
        def warrant(ident, parent, seq, holder, **overrides):
            row = {"instrument":ident, "replaces":parent, "index":seq, "office":office,
                   "file":file, "purpose":purpose, "issuer":secretariat, "holder":holder,
                   "countersigned_by":holder, "registered":day(-5), "effective":day(-3), "through":day(15)}
            row.update(overrides)
            return row
        appointments.append(warrant(next_id, first, 21, officials[role]))
        expiry = day(-1) if packet == "blind-1" and role == "commercial" else day(15)
        appointments.append(warrant(ref("WA",role+"/renewal"), next_id, 22, officials[role],
                                    registered=day(-1), effective=day(-1), through=expiry))
        appointments.append(warrant(ref("WA",role+"/parallel-file"), first, 24, officials[role], through=day(36)))
        appointments.append(warrant(ref("WA",role+"/planned"), ref("WA",role+"/renewal"), 27,
                                    original_staff[role], registered=day(1), effective=day(-2)))
    rng.shuffle(appointments)
    annex("duty_register","Appointment and countersignature roll","Personnel appointments registry",
          {"authorities":duties, "duty_roster":stations, "amendments":appointments})

    subscriptions, revisions = [], []
    for role in roles:
        function = manual["mapped_functions"][role]
        for kind in function["sources"]:
            handle = expected[kind]
            office = registry["operating_offices"][role]
            issuer = registry["document_custodians"][handle]
            first = ref("LC",role+"/"+kind+"/original")
            renew = ref("LC",role+"/"+kind+"/renewal")
            extension = ref("LC",role+"/"+kind+"/extension")
            subscriptions.append({"original":first, "document":handle, "office":office,
                                  "purpose":function["purpose"], "signing_office":issuer,
                                  "file":file,"scope":"citation","through":day(18)})
            def amendment(ident, parent, seq, extent, **overrides):
                row = {"record":ident, "supersedes":parent, "index":seq, "document":handle, "file":file,
                       "office":office, "purpose":function["purpose"], "issuer":issuer, "scope":extent,
                       "signed":day(-6), "registered":day(-5), "effective":day(-4), "through":day(18)}
                row.update(overrides)
                return row
            revisions.append(amendment(renew,first,10,"local review"))
            limited = ((packet=="dev" and role=="commercial" and kind=="declaration") or
                       (packet=="blind-1" and role=="operations" and kind=="ledger") or
                       (packet=="blind-2" and role=="commercial" and kind=="ledger"))
            revisions.append(amendment(extension,renew,13,"citation",
                                       effective=day(1 if limited else -1), registered=day(-2)))
            revisions.append(amendment(ref("LC",role+"/"+kind+"/station-copy"),first,16,"citation" if limited else "local review",
                                       registered=day(-1), effective=day(-1)))
            if role=="commercial" and kind=="declaration":
                revisions.append(amendment(ref("LC",role+"/instruction"),renew,18,"citation",
                                           issuer=secretariat))
    rng.shuffle(revisions)
    annex("citation_register","Custodian circulation licence amendments","Records release service",
          {"subscriptions":subscriptions,"amendments":revisions})
    registry["adjuncts"] = appendices
    manual["receipt_credits"] = ("Use the close-date return register named in the official registry adjuncts. After selecting the current approved receipt revision, identify credits for this file, its exact line and revision. "
        "Require the acceptance seal and the distinct clearing seal in their named fields, with posting and value date both on or before close. "
        "For each credit number take only the highest qualifying version. Its returned units replace the prior version cumulatively. "
        "Subtract those units from the accepted units of their specific line before computing both the lateness ratio and the comparison with the declaration. Dispute remains a separate categorical finding.")
    manual["duty_changes"] = ("For each otherwise eligible limited desk also check its personnel roll against today's duty roster. "
        "Begin with its recorded initial instrument and holder. In index order, incorporate a registered and effective amendment by close only if its predecessor is current, it matches the file, office, purpose and issuing authority, "
        "and the incoming holder countersigned. The last adopted instrument governs even after its through date; expiration does not revive its predecessor. "
        "The current holder must be on duty in that office and the instrument must cover the close date inclusive.")
    manual["licence_revisions"] = ("A permitted handle under the originating release also needs a live circulation licence. In the separate citation register, use the subscription for this file, office, purpose and document. "
        "Start with its original scope and expiry. In index order, incorporate only a successor to the current record signed by its recorded signing office for this same subscription, "
        "with signature, entry on the register and effective date all by close. Use only the last adopted scope and through date. 'citation' permits this handle onward; "
        "'local review' permits in-file use. Cite every eligible handle. When none is eligible, keep the follow-up with compliance. These adjunct registers are working records and never form part of the five compliance citations.")
    rng.shuffle(seed["brief"]["catalog"])
    total, late_net, status, findings, basis = GOLD[packet]
    expected.update(position=status, factors=findings, notices={r:manual["mapped_functions"][r]["notice"] for r in basis},
                    calculation={"accepted":total, "late_accepted":late_net, "limit_bps":1500})
    expected["basis"] = {"compliance":expected["basis"]["compliance"],
                         **{role:[expected[k] for k in basis.get(role,[])] for role in roles}}
    save_json(task/"environment/data/seed.json", seed)
    save_json(task/"tests/expected.json", expected)
    shutil.copyfile(ARCHIVE/"oracle.py", task/"solution/pair_reference.py")
    shutil.copyfile(HERE/"oracle.py", task/"solution/oracle.py")
    shutil.copyfile(HERE/"controls.py", task/"tests/negative/cases.py")


def diagnostic(task: Path):
    """Apply the unchanged earlier decision-pair reference to the new business file."""
    seed = load_json(task/"environment/data/seed.json")
    with tempfile.TemporaryDirectory() as td:
        hub = Hub(Path(td)/"prior.sqlite", module_at(task/"environment/case.py"),seed)
        module_at(task/"solution/pair_reference.py").solve(hub.call)
        state, events, report = hub.snapshot()
        verdict = grade(task/"tests",hub,state,events,report)
        addresses = load_json(task/"tests/expected.json")["routes"]
        observed = {next(r for r,a in addresses.items() if a==n["address"]):n["payload"]
                    for n in state["notices"]}
        return {"control":"previous published desk procedure", "score":verdict["score"],
                "pass":verdict["pass"], "critical_violations":verdict["critical_violations"],
                "missing_required":verdict["missing_required"], "actual_notices":observed}
