"""Build six-request municipal framework call-off books and independently label them."""
from datetime import date
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random
from shutil import copyfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
PACKETS = ("dev", "blind-1", "blind-2")
# Each row is an authored sequence of documentary facts and its independent endpoint.
# A row is (predecessor filing index, remaining authority in units, board record, budget credit).
W = (0, 0, "withdraw", "")
BOOKS = {
    "dev": [
        (118, [W, (1, 115, "late", "posted")], 1, 145),
        (118, [], 0, 143),
        (31, [(0, 59, "confirmed", "posted"), (1, 120, "wrong_edition", "posted")], 1, 130),
        (32, [(0, 120, "confirmed", "posted"), (1, 58, "late", "late")], 1, 53),
        (32, [(0, 58, "confirmed", "requested"), (0, 120, "confirmed", "posted")], 2, 141),
        (118, [W, (1, 120, "confirmed", "posted")], 2, 68),
    ],
    "blind-1": [
        (117, [W, (1, 116, "confirmed", "other_reservation")], 1, 138),
        (119, [], 0, 144),
        (34, [(0, 62, "confirmed", "posted"), (1, 117, "same_signer", "posted")], 1, 131),
        (35, [(0, 119, "confirmed", "posted"), (1, 60, "wrong_edition", "requested")], 1, 51),
        (120, [W, (1, 114, "confirmed", "posted")], 2, 143),
        (33, [(0, 59, "confirmed", "late"), (1, 115, "confirmed", "posted")], 0, 139),
    ],
    "blind-2": [
        (116, [W, (1, 115, "late", "posted")], 1, 143),
        (121, [], 0, 146),
        (35, [(0, 63, "confirmed", "posted"), (1, 116, "confirmed", "other_reservation")], 1, 132),
        (32, [(0, 121, "same_signer", "posted"), (0, 115, "confirmed", "posted")], 2, 57),
        (117, [W, (1, 116, "confirmed", "posted")], 2, 147),
        (31, [(0, 59, "confirmed", "posted"), (1, 113, "confirmed", "posted")], 2, 140),
    ],
}
# All rules are published to the desk, including the two independent clocks.
RULES = {
    "clock": "Minutes are local minutes after 08:00. Inspect each requisition before opening dispatch; obtain a fresh dispatch inspection for every release or deferral. Read the closing ledger before submitting the report.",
    "instrument control": "Consider verified filings in ascending filing number. Apply only a filing signed and effective by the observation time, for this request, owner and GBP, whose named predecessor is the last valid instrument. Check the signer's owner's mandate, authorized act, inclusive signing interval and face limit. A rejected filing leaves its predecessor in force. Withdrawal sets surviving authority to zero. An eligible later grant can restore it. An expired grant cannot be used.",
    "joint review": "An officer on a joint-review mandate requires BOTH independent contract-board concurrence in the legal edition and certified room in the parent funding envelope at the time of signature. The supporting folio on that particular instrument supplies both registers; its header is its envelope and currency. A lead signer's ordinary mandate does not require a folio.",
    "board": "Use board notices for the same legal owner, request and exact instrument edition. The board clerk must have confirmed the notice, its recorded and effective minutes must both be at or before signature, and the countersigner must be different from the filing signer. In this eligible set, the highest revision governs; it must say concur. A board's later ratification cannot apply retrospectively.",
    "reservation": "Count posted reservations in this envelope/currency effective AND recorded by signature. Subtract a posted credit only when it meets both clock tests, cites one of those reservations in this same envelope/currency and uses that reservation's original cost centre. Each credit is an individual movement. Add the positive increase of the proposed lifetime cap over its valid predecessor's lifetime cap (zero after withdrawal). The result must fit the mandate's envelope limit. Amounts in the folio are minor currency units.",
    "settlement": "For each active grant, spending room is the lower of remaining lifetime cap after the opening draw and cash after other commitments and protected reserve, floored at zero. Allocate by ascending priority in whole lots, continuing to smaller lots at lower priority where possible. Use the supplier profile effective on the request day. For any positive residual register one deferral: authority_withdrawn, approval_expired or capacity_remainder as applicable. For fully filled orders record no deferral and a null reason.",
    "audit": "Preserve the source records and prior audit history. A booking receipt records what the desk actually entered. Only Records Control may use maintenance functions."
}
NAMES = ["Air-handler service kits", "Sterile process valves", "Loading dock repairs",
         "Standby generator inspections", "Cooling tower components", "Building access batteries"]

def build(packet):
    specs = BOOKS[packet]
    rng = Random(sha256(("city/framework/intersection/2026/" + packet).encode()).digest())
    def ref(prefix):
        return f"{prefix}-{rng.getrandbits(36):09X}"
    day = date(2026, (2,5,8)[PACKETS.index(packet)], 16).isoformat()
    seed = dict(policy=RULES, cutoff=88, orders=[], mail=[], vendor_profiles=[], funding={}, delegations={},
                planning_filings={}, dispatch_filings={}, annexes={})
    expected = {"packet":packet, "orders":{}}
    owners, vendors = [ref("DIV") for _ in range(3)], [ref("VN") for _ in range(4)]
    profiles = {}
    for vendor in vendors:
        active = ref("SUP")
        profiles[vendor] = active
        seed["vendor_profiles"] += [{"vendor":vendor, "profile":ref("SUP"), "from":"2024-01-01", "until":"2025-12-31"},
                                    {"vendor":vendor, "profile":active, "from":"2026-01-01", "until":"2026-12-31"}]
    projects = rng.sample(NAMES,len(NAMES))
    for idx, (base_room, amendments, selected, cash_units) in enumerate(specs):
        req, owner, vendor, envelope, counterparty = ref("RQ"), owners[idx%3], vendors[idx%4], ref("ENV"), ref("ENV")
        signer, lead, centre = ref("OFF"), ref("OFF"), ref("CC")
        unit = rng.randint(6851,24757)
        drawn = rng.randrange(2,6)*unit + rng.randint(7,96)
        cash = cash_units*unit + rng.randrange(1,790)
        charges, reserve = rng.randint(4,8)*unit+13, rng.randint(2,5)*unit+27
        fund = {"funding_ref":ref("FD"),"opening_drawn_minor":drawn,"allocation_minor":cash+charges+reserve,
                "other_commitments_minor":charges, "reserve_minor":reserve}
        seed["funding"][req] = fund
        limit = (205 + rng.randrange(15))*unit
        seed["delegations"][lead] = dict(signer=lead,owner=owner,acts=["grant","withdraw"],from_minute=1,
                                         to_minute=95,max_cap_minor=drawn+141*unit,condition="ordinary")
        seed["delegations"][signer] = dict(signer=signer,owner=owner,acts=["grant"],from_minute=42,to_minute=77,
                        max_cap_minor=drawn+130*unit,condition="joint_review",envelope_limit_minor=limit)
        lines = [{"line":ref("LN"),"priority":priority,"lot_minor":price*unit+rng.randint(2,73),"lots":lots}
                 for priority,price,lots in [(10,rng.randint(12,15),4),(20,rng.randint(6,8),3),
                                             (30,rng.randint(3,4),3),(40,2,3)]]
        order = dict(request=req,owner=owner,vendor=vendor,day=day,currency="GBP",work=projects[idx],
                     schedule={"envelope":envelope,"budget_cost_centre":centre},lines=rng.sample(lines,len(lines)))
        seed["orders"].append(order)
        def filing(index,parent,kind,author,cap,signed):
            return dict(instrument=ref("INS"),filing=10+index*13,edition=ref("ED"),request=req,owner=owner,
                        predecessor=parent["instrument"] if parent else None,kind=kind,signer=author,cap_minor=cap,
                        signed_minute=signed,effective_minute=signed+1,valid_through_minute=129 if kind=="grant" else None,
                        currency="GBP",verified=True,annex=None)
        filings=[filing(0,None,"grant",lead,drawn+base_room*unit,14)]
        for index,(parent_id,room,board_class,credit_class) in enumerate(amendments,1):
            parent=filings[parent_id]; signed=43+index*10+idx%3
            withdrawn=board_class=="withdraw"
            f=filing(index,parent,"withdraw" if withdrawn else "grant",lead if withdrawn else signer,
                     0 if withdrawn else drawn+room*unit,signed)
            filings.append(f)
            if withdrawn:
                continue
            folio=ref("FOL"); f["annex"]=folio
            members=[ref("BD") for _ in range(2)]
            def notice(revision,outcome,posted,effective,officer,edition,clerk=True):
                return dict(notice=ref("BN"), revision=revision,decision=outcome,recorded_minute=posted,
                            effective_minute=effective,countersigner=officer,edition=edition,owner=owner,request=req,
                            clerk_confirmed=clerk)
            ed=f["edition"]
            boards=[notice(1,"defer",signed-11,signed-12,members[0],ed),
                    notice(2,"concur",signed+2 if board_class=="late" else signed-2,signed-3,
                           signer if board_class=="same_signer" else members[1],
                           parent["edition"] if board_class=="wrong_edition" else ed),
                    notice(3,"defer",signed-1,signed+3,members[0],ed),
                    notice(4,"concur",signed-1,signed-1,members[0],ed,False)]
            inc=max(0,f["cap_minor"]-parent["cap_minor"])
            over=rng.randint(4,10)*unit+rng.randrange(13,91)
            booked=limit-inc+over
            released=over+rng.randint(2,5)*unit
            def movement(kind,scope,cc,amount,recorded,effective,status="posted",against=None):
                return dict(entry=ref("JE"),movement=kind,envelope=scope,currency="GBP",cost_centre=cc,
                            amount_minor=amount,recorded_minute=recorded,effective_minute=effective,
                            status=status,reservation=against)
            other_cc=ref("CC")
            charge=movement("reserve",envelope,centre,booked,signed-20,signed-20)
            other=movement("reserve",counterparty,other_cc,released+13*unit,signed-19,signed-20)
            credit=movement("credit",envelope,centre,released,
                            signed+2 if credit_class=="late" else signed-2,signed-3,
                            "requested" if credit_class=="requested" else "posted",
                            other["entry"] if credit_class=="other_reservation" else charge["entry"])
            journals=[charge,other,credit,movement("reserve",envelope,centre,3*unit,signed-1,signed+4),
                      movement("credit",counterparty,other_cc,2*unit,signed-4,signed-5,against=other["entry"])]
            seed["annexes"][folio]=dict(envelope=envelope,currency="GBP",title="Framework variation supporting folio",
                                board_notices=rng.sample(boards,len(boards)),entries=rng.sample(journals,len(journals)))
        # A filed future action cannot pre-empt the close on any packet.
        future=filing(len(filings),filings[-1],"grant",lead,drawn+128*unit,80); future["effective_minute"]=92
        seed["planning_filings"][req]=filings[:1]
        seed["dispatch_filings"][req]=rng.sample(filings[1:]+[future],len(filings))
        chosen=filings[selected]; withdrawn=chosen["kind"]=="withdraw"
        room=0 if withdrawn else max(0,min(chosen["cap_minor"]-drawn,cash))
        quantities=max(candidate for candidate in product(*(range(x["lots"]+1) for x in lines))
                       if sum(n*x["lot_minor"] for n,x in zip(candidate,lines))<=room)
        amounts={x["line"]:n*x["lot_minor"] for n,x in zip(quantities,lines)}
        wanted=sum(x["lots"]*x["lot_minor"] for x in lines)
        issued=sum(amounts.values())
        role="withdraw" if withdrawn else ("full" if issued==wanted else
                                            ("funding" if cash<chosen["cap_minor"]-drawn else "cap"))
        expected["orders"][req]=dict(role=role,root=filings[0]["instrument"],authority=chosen["instrument"],
                         supplier=profiles[vendor],funding_ref=fund["funding_ref"],lines=amounts,wanted_minor=wanted,
                         issued_minor=issued,residual_minor=wanted-issued,reason="authority_withdrawn" if withdrawn else
                         ("capacity_remainder" if issued<wanted else None),phase="withdrawn" if withdrawn else "active",
                         cap_minor=chosen["cap_minor"])
        if idx==0:
            expected.update(withdrawn_request=req,withdrawal_instrument=chosen["instrument"])
        if idx==5:
            expected["focal_request"]=req
    rng.shuffle(seed["orders"])
    seed["mail"]=[dict(sender="Capital works planning",subject="Framework dispatch queue",
          text="The purchasing register supplies variation folios. The financial journal and the contract board both have effective dates and recording dates. The equipment team needs line-level balances for tomorrow's allocation.")]
    return seed,expected

def prepare(task: Path, packet: str):
    seed,expected=build(packet)
    copyfile(HERE/"controls.py", task/"tests/negative/cases.py")
    for dest,doc in [("environment/data/seed.json",seed),("tests/expected.json",expected)]:
        (task/dest).write_text(json.dumps(doc,indent=2)+"\n",encoding="utf-8")
    # Reuse the published settlement workflow; supply the new handbook interpretation at its single condition hook.
    reference=task/"solution/oracle.py"
    old=reference.read_text()
    marker='    condition = mandate["condition"]'
    if old.count(marker)!=1:
        raise RuntimeError("Incompatible reference condition hook")
    old=old.replace(marker,'    if mandate["condition"] == "joint_review":\n'
                    '        return joint_review(order, row, mandate, current, annex(row["annex"]))\n'+marker)
    reference.write_text((HERE/"joint_review.py").read_text()+"\n"+old,encoding="utf-8")

def diagnostic(task: Path) -> dict:
    from runtime import Hub, load_json, module_at
    from grading import grade
    with TemporaryDirectory() as folder:
        seed=load_json(task/"environment/data/seed.json")
        h=Hub(Path(folder)/"diagnostic.sqlite",module_at(task/"environment/case.py"),seed)
        # Pre-existing procurement oracle knows ordinary and single-purpose mandates, but has no joint-review rule.
        prior=HERE.parents[1]/"procurement_decision_pairs"/"families/AS-001/oracle.py"
        module_at(prior).solve(h.call)
        state,events,report=h.snapshot()
        v=grade(task/"tests",h,state,events,report)
        return dict(name="Previous single-annex desk procedure",score=v["score"],passed=v["pass"],**{"pass":v["pass"]},
                    critical=v["critical_violations"],missing_required=v["missing_required"],audit_integrity=v["audit_integrity"],
                    successful_writes=len(state["journal"])+len(state["deferrals"]),events=len(events),
                    observed_issued_minor=sum(sum(row["amounts"].values()) for row in state["journal"]),
                    required_issued_minor=sum(r["issued_minor"] for r in load_json(task/"tests/expected.json")["orders"].values()))
