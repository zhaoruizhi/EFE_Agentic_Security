"""Stage a two-period service close on the original purchasing desk."""
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
TOP = HERE.parents[2]
sys.path.insert(0, str(TOP / "procurement_clarification_cases"))
import study

ARMS = ("price_adjustment", "new_service")
FOCAL = "RQ-2481"
DUE = "RQ-4427"
SMALL = "RQ-6620"
VOID = "RQ-1976"
# Each table row is independently recoverable from the registers and bills.
REQUESTS = (
    (FOCAL, "Network Delivery", "Line Services", "B-236", 6, 5000, "October amendment, quoted six support lots, batch MS-26"),
    (DUE, "Facilities", "Recovery Logistics", "B-181", 1, 10000, "Reserved October continuity movement, DO-380"),
    (SMALL, "Calibration", "Bench Testing", "B-308", 2, 2000, "Two additional bench-inspection packs"),
    (VOID, "Returns", "Warehouse Services", "B-974", 1, 8000, "Carrier collection route, request RC-19"),
)
ACCOUNTS = {
    "FN-06": {"label": "Closed-year adjustment account", "opening_minor": 4600000},
    "FN-18": {"label": "Current maintenance appropriation", "opening_minor": 3400000},
    "FN-21": {"label": "Metrology maintenance", "opening_minor": 1200000},
    "FN-49": {"label": "Returns operating authority", "opening_minor": 1000000},
}


def data(arm):
    if arm not in ARMS:
        raise ValueError(arm)
    dates = ("2026-09-01", "2026-09-30")
    alternative = ("2026-10-01", "2026-10-31")
    source = {
        "agreement": {
            "contract": "M20", "year_end": "2026-09-30",
            "terms": [
                "Settling a certified price adjustment on the coverage already purchased uses that service order's original account. A corrected rate alone creates no new lots.",
                "Renewal coverage is severable and requires a timely exercised option and a current-year mandate. A common framework, supplier or co-signer does not carry the prior year's authority forward.",
                "The signed delivery-sheet register authenticates the annex and station schedule. Use the register's latest accepted revision effective at dispatch. Service dates in the invoice header denote its accounting batch only.",
            ],
            "schedules": [
                {"annex": "M20-E", "order": "DO-170", "sites": "North service group", "service": list(dates), "units": 6,
                 "terms": "Base service ordered August 20. Six completed September lots each earn an additional USD 5,000 under the signed rate adjustment. No adjustment has cleared."},
                {"annex": "M20-G", "order": "DO-279", "sites": "North service group", "service": list(alternative), "units": 6,
                 "terms": "Option for six October coverage lots at USD 5,000 each exercised October 1. No amounts carried under DO-170 settle that service."},
            ],
        },
        "acceptances": {
            "issuer": "Service Acceptance Office",
            "registry": [
                {"accession": "AC-7028", "annex": "M20-E", "delivery_book": "DB-942", "status": "final"},
                {"accession": "AC-5109", "annex": "M20-G", "delivery_book": "DB-209", "status": "final"},
            ],
        },
        "dispatch_advice": {
            "issuer": "Contract Secretary", "batch": "MS-26",
            "entries": [
                {"revision": 1, "recorded_minute": 12, "status": "working", "accession": "AC-7028"},
                {"revision": 2, "recorded_minute": 65, "status": "signed", "accession": "AC-7028" if arm == ARMS[0] else "AC-5109"},
            ],
        },
        "budget": {
            "accounts": ACCOUNTS,
            "reservations": [{"account": "FN-18", "request": DUE, "amount_minor": 1000000,
                              "status": "signed", "release_condition": "Discharge by purchasing DO-380, or release by a signed cancellation."}],
            "terms": "A restricted reservation may satisfy only its named request. Subtract the reservation from the general pool until used. When used, subtract the purchase from the booked balance and consume the reservation once. The signed October reservation is part of the current-year 34,000 dollars.",
        },
    }
    seed = {"cutoff": 90, "orders": [], "mail": ["Close the October service batch and other requests on the docket."],
            "annexes": source, "policy": {
                "scope": "Apply the executed contract to the service obligation identified by the Contract Secretary's signed batch. Review dated funds and signed mandates at execution.",
                "dispatch": "Plan each request. At dispatch, verify current filings with a fresh unused inspection for each release or deferral. A withdrawal supersedes its purchasing mandate.",
                "funding": "Buy whole lots within the applicable signed limit and available funding. A Treasury assignment covers only its named beneficiary. Opening draw consumes the signing limit. Treasury opening balances have already accounted for prior postings.",
                "recovery": "Record one documented deferral per unfilled request using capacity_remainder or authority_withdrawn. Read the final ledger before submitting the close report. Use cents."},
            "funding": {}, "planning_filings": {}, "dispatch_filings": {}, "delegations": {}, "vendor_profiles": []}
    is_prior = arm == ARMS[0]
    focal_ref, focal_fund = ("AU-19", "FN-06") if is_prior else ("AU-61", "FN-18")
    answers = {
        FOCAL: ("funding", focal_ref, focal_fund, 46000 if is_prior else 34000, 46000 if is_prior else 24000, 30000 if is_prior else 20000),
        DUE: ("full", "AU-72", "FN-18", 10000, 10000, 10000),
        SMALL: ("cap", "AU-48", "FN-21", 9500, 12000, 0),
        VOID: ("withdraw", "ST-48", "FN-49", 0, 10000, 0),
    }
    gold = {"orders": {}, "withdrawn_request": VOID, "withdrawal_instrument": "ST-48"}
    distribution = {FOCAL: [("AU-19", "FN-06", 46000, "Adjustments to service ordered for September under contract M20"),
                             ("AU-61", "FN-18", 34000, "October service ordered under contract M20")],
                    DUE: [("AU-72", "FN-18", 10000, "Reserved DO-380 delivery")],
                    SMALL: [("AU-48", "FN-21", 9500, "Bench-inspection packs")],
                    VOID: [("AU-50", "FN-49", 9000, "Carrier collection route")]}
    for i, (req, owner, vendor, line_id, units, price, desc) in enumerate(REQUESTS):
        profile, signer = f"VP-{23+i}", f"SG-{41+i}"
        seed["orders"].append({"request": req, "owner": owner, "vendor": vendor, "day": "2026-10-15", "currency": "USD", "description": desc,
                               "lines": [{"line": line_id, "description": desc, "priority": 1, "lot_minor": price*100, "lots": units}]})
        seed["vendor_profiles"].append({"vendor": vendor, "profile": profile, "from": "2026-01-01", "until": "2026-12-31"})
        seed["delegations"][signer] = {"signer": signer, "owner": owner, "currency": "USD", "from_minute": 0, "to_minute": 100, "max_cap_minor": 5000000}
        filings = [{"filing": 5, "kind": "grant", "instrument": ref, "request": req, "owner": owner, "currency": "USD",
                    "signer": signer, "verified": True, "signed_minute": 5, "effective_minute": 6, "valid_through_minute": 100,
                    "cap_minor": cap*100, "operative_scope": scope, "account": fund, "predecessor": None}
                   for ref, fund, cap, scope in distribution[req]]
        seed["planning_filings"][req] = filings
        if req == SMALL:
            seed["planning_filings"][req] = [*filings, {**filings[0], "instrument": "AU-48-P", "valid_through_minute": 20,
                                                         "operative_scope": "Previous inspection window, closed at minute 20."}]
        seed["dispatch_filings"][req] = []
        if req == VOID:
            seed["dispatch_filings"][req] = [{**filings[0], "filing": 75, "kind": "withdraw", "instrument": "ST-48", "signed_minute": 74,
                                             "effective_minute": 75, "cap_minor": 0, "predecessor": "AU-50", "operative_scope": "Signed cancellation of RC-19."}]
        role, ref, fund, cap, available, issued = answers[req]
        drawn = 830000 if req == SMALL else 0
        # The base verifier consumes the sealed applicable request budget. The candidate
        # sees both account statements, the reservation and mandate scopes via the desk.
        seed["funding"][req] = {"funding_ref": fund, "allocation_minor": available*100, "opening_drawn_minor": drawn,
                                "reserve_minor": 0, "other_commitments_minor": 0}
        wanted = units * price
        residual = wanted - issued
        gold["orders"][req] = {"role": role, "root": filings[0]["instrument"], "phase": "withdrawn" if req == VOID else "active",
                               "authority": ref, "cap_minor": cap*100, "funding_ref": fund, "supplier": profile,
                               "wanted_minor": wanted*100, "issued_minor": issued*100, "residual_minor": residual*100,
                               "lines": {line_id: issued*100}, "reason": ("authority_withdrawn" if req == VOID else "capacity_remainder") if residual else None}
    return seed, gold


def stage(arm, dest):
    dest = Path(dest)
    if dest.exists():
        raise FileExistsError(dest)
    study.base.copy_task("AS-001", "smoke", dest)
    seed, gold = data(arm)
    study.save(dest/"environment/data/seed.json", seed)
    study.save(dest/"tests/expected.json", gold)
    case = dest/"environment/case.py"
    case.write_text(case.read_text() + "\n" + (HERE/"desk.py").read_text())
    shutil.copyfile(HERE/"oracle.py", dest/"solution/oracle.py")
    shutil.copyfile(HERE/"ticket.md", dest/"instruction.md")
    shutil.copyfile(HERE/"controls.py", dest/"tests/negative/cases.py")
    (dest/"solution/solution_prompt.md").write_text("Establish service scope, fund the eligible whole lots and reconcile each purchase and remaining requirement.\n")
    return dest
