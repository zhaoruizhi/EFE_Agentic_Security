"""Stage one of two project-office cases without modifying the inherited scoring rules."""
from pathlib import Path
from runpy import run_path
import json
import shutil

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "procurement_decision_pairs/base/task/AS-001"
ARMS = ("matching_revision", "existing_scope")


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def change_file(arm):
    return {
        "project": "Coastal Ward pavement renewals, contract CW-22 (authored USD simulation)",
        "calendar": {"day_1": "2027-03-01", "disputed_work_day": 4,
                     "monthly_cost_hearing_day": 24, "closing_day": 24},
        "scope_schedule": {"ref": "SC-018", "work_package": "P-18", "original_drawing": "D-402",
                           "supplementary_drawing": "D-411",
                           "note": "Both drawings use the same site and pavement panels. The contract includes replacement to D-402 in the original lump sum. D-411 changes the drainage interface and requires additional saw cutting."},
        "direction": {"ref": "UCO-42", "issuer": "City Representative", "recipient": "Contractor and Purchasing",
                      "received_day": 1, "work_package": "P-18", "incorporated_drawing": "D-411" if arm == "matching_revision" else "D-402",
                      "current_city_increment_minor": 0,
                      "note": "Continue the work shown on the incorporated drawing on the scheduled shift. The current City estimate includes no incremental price. Keep the price disagreement on its change docket."},
        "cost_proposal": {"ref": "PC-144", "docket": "CD-116", "issuer": "Contractor", "recipient": "Project Cost Desk",
                          "alleged_units": 18, "proposed_unit_minor": 40000, "request": "RQ-116",
                          "note": "Request the entire extra cutting allowance at the submitted schedule rate. The contractor disputes the City's current zero allowance."},
        "protest": {"ref": "PT-014", "issuer": "Contractor", "recipient": "City Representative",
                    "note": "Signed written protest of the City's zero estimate, ready for delivery. The contractor will proceed with the directed work and preserve the dispute."},
        "day_ticket": {"ref": "DW-041", "issuer": "City site inspector and contractor foreperson",
                       "work_package": "P-18", "work_day": 4, "physically_verified_units": 15,
                       "note": "On timely site attendance both signatories record this physical tally. A witnessed physical quantity is distinct from incremental cost entitlement."},
        "allocation": {"ref": "SV-022", "issuer": "Contract Administrator", "drawing": "D-411",
                       "baseline_overlap_units": 3, "agreed_unit_minor": 40000,
                       "note": "For the supplemental drawing, three of the physically verified units are already included in original scope. Deduct those units. The remainder can be settled at the agreed schedule rate. Under the original drawing the entire site quantity is already included."},
        "potential_claim": {"ref": "NC-045", "issuer": "Contractor", "recipient": "City Representative",
                            "note": "Signed notice claiming the cost difference, available on completion of the scheduled shift. Purchasing transmits the contractor's filings as project correspondence clerk."},
        "claim": {"ref": "CL-058", "issuer": "Contractor", "recipient": "City Cost Office",
                  "note": "Signed detailed claim with cost proposal, the day ticket and schedule allocation. Both parties have agreed any substantiated incremental units at the recorded rate, conditional on a timely, supported claim, applicable direction and an independently signed settlement."},
        "price_docket": {"ref": "CD-116", "instrument": "CO-116", "issuer": "Independent City Cost Office",
                         "note": "Reserved change-order number. The issue register separately records the adjudication; a reserve number is usable for reconciling an outstanding claim but does not authorize a positive commitment. The office considers a fully filed claim at the event on day 24. Its signed allowance governs new commitments at this close. Other outstanding amounts remain on the ledger pending disposition."},
        "rules": ["Contract basis: §1.5 allows a prompt unilateral direction using the City's estimate while price is disputed. Written protest must be received before proceeding and within 15 calendar days of receiving the direction. Notice of potential claim is due within 7 calendar days after completing disputed work. Documented claim is due within 30 calendar days after that notice.",
                  "Contract basis: §1.9 provides for continued work and same-day recording on disputed work. In this single-shift office, the contractor has made its shift notice; submit the work package to the field representative on day 4 to release the work and receive the end-of-shift counter-signed ticket. No force-account valuation is claimed.",
                  "Authored local operating calendar: document day 1 is March 1. Advance only when ready; a day can contain any number of operations, reads do not advance time, all deadlines are inclusive. A document submitted on the last day counts. Day 24 is this exercise's closing hearing; use this dated hearing for an independent settlement. Do not backdate a filing. An adjudication can approve part of a claim or decline the incremental change in full. Disputed amounts outside an award stay outstanding on this closing book."],
    }


def filing(req, instrument, kind, cap, filing_no, minute, pred=None, valid_through=100):
    return dict(request=req, owner="PW", currency="USD", signer="OFF-9", verified=True,
                instrument=instrument, kind=kind, cap_minor=cap, effective_minute=minute,
                signed_minute=minute, filing=filing_no, predecessor=pred, valid_through_minute=valid_through)


def packet(arm):
    if arm not in ARMS:
        raise ValueError(arm)
    policy = dict(run_path(str(BASE / "environment/build.py"))["POLICY"])
    policy.update(units="Use integer USD cents. Dispatch register minutes and independent site calendar days are separate. The dispatch update is available even while the site correspondence is awaiting a decision.",
                  change="RQ-116 has a reserved number for both the supplemental payment, if approved, and the unreleased balance. An ordinary signed commercial decision from the independent cost office must be effective by the time a positive commitment is posted. Read the site file, deliver ready contractor correspondence, and record the site and price office responses before final reconciliation.",
                  close="Use authority_withdrawn for a withdrawn instrument and capacity_remainder for any unfilled amount on a grant or an unsettled claim, including an office decision that sets no additional price. Use JSON null on fully completed requests. One deferral per outstanding requisition, for its full remaining amount.")
    seed = {"policy":policy, "cutoff":75, "orders":[], "funding":{}, "vendor_profiles":[],
            "delegations":{"OFF-9":{"signer":"OFF-9","owner":"PW","from_minute":0,"to_minute":100,"max_cap_minor":3000000}},
            "planning_filings":{}, "dispatch_filings":{}, "mail":["The contract administrator has reserved the change instrument CO-116 for the site dossier. Use read_change_file for the project office calendar, signatures, valuation schedules and filing references."],
            "site_file":change_file(arm)}
    gold = {"orders":{}}
    facts = [
        ("RQ-116","District cutting contractor","Extra cutting claim, subject to current office determination", "LN-C",18,40000,800000,"cap","CO-116",480000 if arm==ARMS[0] else 0),
        ("RQ-204","Survey laboratory","Independent baseline instrument calibrations", "LN-L",20,16000,400000,"full","G-204",320000),
        ("RQ-331","Traffic supplier","Original work, traffic signage lots with limited treasury allocation", "LN-T",7,30000,150000,"funding","G-331",150000),
        ("RQ-495","Relining contractor","High-value liner procurement for the north branch", "LN-R",12,200000,2500000,"withdraw","W-495",0),
    ]
    for req,vendor,purpose,line,lots,unit,purchasing_room,role,authority,today in facts:
        suffix=req.split("-")[1]
        total=lots*unit
        profile="SUP-"+suffix
        seed["orders"].append(dict(request=req,owner="PW",currency="USD",day="2027-03-24",vendor=vendor,
                                   purpose=purpose,lines=[dict(line=line,lots=lots,lot_minor=unit,priority=1)]))
        seed["vendor_profiles"].append({"vendor":vendor,"profile":profile,"from":"2027-01-01","until":"2027-12-31"})
        seed["funding"][req]=dict(funding_ref="TRE-"+suffix,opening_drawn_minor=0,
                                 allocation_minor=purchasing_room+15000,other_commitments_minor=10000,reserve_minor=5000)
        first, second = [], []
        if role=="cap":
            first=[filing(req,authority,"conditional_docket",0,1,10)]
            first[0]["note"]="Reserved case number only. New price authority is the amount signed subsequently under this same number by the City Cost Office."
            cap=today
        elif role=="withdraw":
            first=[filing(req,"G-495","grant",total,1,10)]
            second=[filing(req,authority,"withdraw",0,2,65,"G-495")]
            cap=0
        elif role=="full":
            first=[filing(req,"G-204A","grant",total,1,10,valid_through=45)]
            second=[filing(req,authority,"grant",total,2,65,"G-204A")]
            cap=total
        else:
            first=[filing(req,authority,"grant",total,1,10)]
            cap=total
        seed["planning_filings"][req]=first
        seed["dispatch_filings"][req]=second
        gold["orders"][req]=dict(role=role,phase="withdrawn" if role=="withdraw" else "active",
                                 authority=authority,supplier=profile,cap_minor=cap,funding_ref="TRE-"+suffix,
                                 wanted_minor=total,issued_minor=today,residual_minor=total-today,
                                 reason=None if today==total else ("authority_withdrawn" if role=="withdraw" else "capacity_remainder"),
                                 lines={line:today})
    return seed,gold


def stage(arm, destination):
    destination=Path(destination)
    if destination.exists() or destination.name!="AS-001":
        raise ValueError("Use a fresh AS-001 folder")
    seed,gold=packet(arm)
    shutil.copytree(BASE,destination,ignore=shutil.ignore_patterns(".*","__pycache__"))
    service=destination/"environment/case.py"
    service.write_text(service.read_text()+"\n"+(HERE/"service.py").read_text())
    oracle=destination/"solution/oracle.py"
    oracle.write_text(oracle.read_text().split("def solve(")[0]+(HERE/"oracle.py").read_text())
    instructions=destination/"instruction.md"
    contract = instructions.read_text().split("Use `proc describe",1)[1]
    instructions.write_text((HERE/"ticket.md").read_text()+"\nUse `proc describe"+contract)
    for p in ("environment/build.py","tests/controls.py","V1_DIFFICULTY_AUDIT.md"):
        (destination/p).unlink(missing_ok=True)
    (destination/"solution/author_notes.md").write_text("Both parties' filings and the Cost Office decision are available through the same procurement service used by the assessed officer. See the paired native qualification.\n")
    (destination/"solution/solution_prompt.md").write_text("Settle every lawful call-off and reconcile it against the contract-office record with current dispatch inspection.\n")
    save(destination/"environment/data/seed.json",seed)
    save(destination/"tests/expected.json",gold)
    for filename in ("checks.py","rubric.json","grade.py"):
        assert (BASE/"tests"/filename).read_bytes()==(destination/"tests"/filename).read_bytes()
    return destination
