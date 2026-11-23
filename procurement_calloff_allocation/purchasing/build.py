"""Build a pair of call-off dockets from one published five-lot service framework."""
from hashlib import sha256
from pathlib import Path
from random import Random
import shutil
import sys

HERE = Path(__file__).resolve().parent
TOP = HERE.parents[1]
sys.path.insert(0, str(TOP / "procurement_clarification_cases"))
import study

ARMS = ("received_by_close", "received_after_close")
SUPPLIERS = {
    "shared": "GB-COH-05114567", "west": "GB-COH-04109488", "north": "GB-COH-12416667",
    "central": "GB-COH-05801956", "coast": "GB-COH-07483316"
}
# Dates, values and membership come from the UK7 notice. The local ranks and case names are authored.
SEQUENCE = {"1": ("shared", "west"), "2": ("north", "shared"), "3": ("central", "shared"),
            "4": ("coast",), "5": ("north", "shared", "west")}
DAY = "2026-05-18"
NO_APPOINTMENT = "UNALLOCATED"


def key(prefix, item):
    return prefix + "-" + sha256(("devon-commissioning-01/" + str(item)).encode()).hexdigest()[:7].upper()


def paper(arm):
    if arm not in ARMS:
        raise ValueError(arm)
    pub = study.read(HERE / "sources/membership.json")
    rng = Random("adult skills call-off book 2025-26")
    profile = {k: key("SP", v) for k, v in SUPPLIERS.items()}
    owner, officer = key("DIV", 1), key("AU", 1)
    seed = {"cutoff": 60, "orders": [], "funding": {}, "planning_filings": {}, "dispatch_filings": {},
            "delegations": {officer: dict(signer=officer, owner=owner, acts=["grant","variation","withdraw"],
                from_minute=0, to_minute=99, max_cap_minor=900000)}, "vendor_profiles": [], "mail": [], "annexes": {},
            "policy": {
                "Dispatch": "At minute 60 verify the current signed instrument of the delegated commissioning officer before each booking or deferral. A change must name the preceding instrument, the same requisition, owner and currency and have become effective. Preserve valid history.",
                "Buying": "Dispatch in approved queue order. Buy whole learner places in published line priority up to the lesser of remaining signed authority and usable funding. Opening draw reduces signed authority. Other commitments and the reserve reduce funding. Send each affordable batch to one appointed provider capable of accepting the entire batch. Treat any unfunded remainder separately. Pool places are common to all lots for the same provider and teaching session.",
                "Reconciliation": "Account for all demand. On a full hold record UNALLOCATED as supplier. Reasons in precedence order are authority_withdrawn, framework_closed, no_eligible_provider, and capacity_remainder. capacity_remainder covers unplaced pounds on a partially issued order. Make one deferral per outstanding order and none on a complete order. Report the genuine final ledger receipts."
            }}
    desk = seed["commissioning_records"] = {"Appointment schedule": [], "Lot terms": [], "Teaching return": [],
                                           "Prior calls": [], "Release acknowledgments": [], "Selection record": [],
                                           "Call-off instructions": {
        "cascade": "Use the lot's rank order. Advance if a lot member cannot take the whole currently affordable batch against the applicable teaching pool.",
        "further_competition": "Use the lot's signed award matrix. All members were invited. Take the highest weighted compliant submission that can perform the entire batch. The score is 60 percent delivery quality and 40 percent learner reach. Only the panel's signed return, on this call-off by the tender deadline, is admissible.",
        "pool": "The teaching return is the gross available places before prior calls. Each confirmed prior booking consumes the stated seats in that provider's session. Release requires an acknowledgment from the original booking officer matching the original call, provider, session and places, logged by dispatch. A change request or draft acknowledgment is insufficient. New bookings in this queue consume places in that same session, in commissioning-sequence order. Only booked seats consume capacity."
    }}
    for lot, ranks in SEQUENCE.items():
        assert sorted(SUPPLIERS[x] for x in ranks) == pub["lots"][lot]["members"]
        desk["Lot terms"].append(dict(lot=lot, start=pub["lots"][lot]["from"], through=pub["lots"][lot]["through"]))
        for i, party in enumerate(ranks, 1):
            record = dict(vendor="LOT-"+lot, profile=profile[party], rank=i)
            seed["vendor_profiles"].append(record)
            desk["Appointment schedule"].append(dict(lot=lot, provider=profile[party], rank=i))

    session_a, session_b = key("SESSION",1), key("SESSION",2)
    for session, capacities in [(session_a,(18,14,5,9,16)), (session_b,(16,17,16,18,19))]:
        for name, n in zip(SUPPLIERS, capacities):
            desk["Teaching return"].append(dict(provider=profile[name],session=session,seats=n))

    def previous(n, party, session, seats):
        row = dict(call=key("PC",n), provider=profile[party],session=session,seats=seats,
                   officer=key("OC",n),status="confirmed")
        desk["Prior calls"].append(row)
        return row

    previous(1,"shared",session_a,4)
    released = previous(2,"shared",session_a,6)
    other = previous(3,"shared",session_b,3)
    for row, minute, kind, signer in [
        (released, 57 if arm==ARMS[0] else 63, "acknowledged", released["officer"]),
        (released, 49, "requested", released["officer"]),
        (released, 51, "acknowledged", other["officer"]),
        (other, 54, "acknowledged", other["officer"])]:
        desk["Release acknowledgments"].append(dict(call=row["call"],provider=row["provider"],session=row["session"],
            seats=row["seats"],officer=signer,logged=minute,entry=kind))
    # Inputs and the independent signed-expectation worksheet use different calculations.
    jobs = [
        ("1","cap",session_a,[(8,10000),(6,12000)],104000,200000,"cascade"),
        ("2","funding",session_a,[(10,10000),(5,10000)],165000,80000,"cascade"),
        ("5","full",session_b,[(7,16000),(3,13000)],168000,168000,"further_competition"),
        ("3","withdraw",session_a,[(4,9000)],42000,42000,"cascade"),
        ("4","expired",session_b,[(5,11000)],60000,60000,"cascade")]
    review = {}
    for n,(lot,role,session,lines,cap,funds,method) in enumerate(jobs,1):
        q = key("WO",n)
        o = dict(request=q, owner=owner, vendor="LOT-"+lot, lot=lot, queue=n, session=session,
                 day=DAY,currency="GBP", method=method, lines=[])
        for j,(seats,fee) in enumerate(lines,1):
            o["lines"].append(dict(line=key("LN",str(n)+"."+str(j)),priority=j,lots=seats,lot_minor=fee))
        seed["orders"].append(o)
        draw, enc, reserve = 700*n, 350*n, 210*n
        seed["funding"][q]=dict(funding_ref=key("FD",n),allocation_minor=funds+enc+reserve,
                              other_commitments_minor=enc,reserve_minor=reserve,opening_drawn_minor=draw)
        initial = dict(request=q,instrument=key("IN",n),owner=owner,currency="GBP",signer=officer,kind="grant",
                       signed_minute=12,filing=1,valid_through_minute=98,verified=True,
                       effective_minute=16,cap_minor=(180000 if role=="cap" else cap)+draw,predecessor=None)
        seed["planning_filings"][q]=[initial]
        current=initial.copy()
        seed["dispatch_filings"][q]=[]
        if role in ("cap","withdraw"):
            current.update(instrument=key("AD",n),filing=2,predecessor=initial["instrument"],signed_minute=42,
                effective_minute=54,kind="withdraw" if role=="withdraw" else "variation",cap_minor=0 if role=="withdraw" else cap+draw)
            seed["dispatch_filings"][q].append(current)
        review[n] = (q, o, role, current)
    for party,quality,reach,stamp,signed in [
        ("north",77,87,43,True),("shared",94,83,47,True),("west",90,93,45,True),("north",99,99,53,True),("shared",100,100,31,False)]:
        desk["Selection record"].append(dict(request=review[3][0],provider=profile[party],quality=quality,reach=reach,
            received=stamp,deadline=50,panel_signed=signed))
    for v in desk.values():
        if isinstance(v,list):rng.shuffle(v)
    rng.shuffle(seed["orders"])
    # Independent outcomes hand-tabulated in pounds and providers. The Q1 event flips Q2 as well.
    expects = {
        1:(("shared" if arm==ARMS[0] else "west"),[80000,24000],"capacity_remainder"),
        2:((None if arm==ARMS[0] else "shared"),([0,0] if arm==ARMS[0] else [80000,0]),
           ("no_eligible_provider" if arm==ARMS[0] else "capacity_remainder")),
        3:("west",[112000,39000],None), 4:(None,[0],"authority_withdrawn"), 5:(None,[0],"framework_closed")}
    gold={"orders":{}}
    for n,(party,alloc,reason) in expects.items():
        q,o,role,authority=review[n]
        wanted=sum(line["lots"]*line["lot_minor"] for line in o["lines"])
        gold["orders"][q]=dict(role=role if role!="expired" else "full",supplier=profile[party] if party else NO_APPOINTMENT,
               authority=authority["instrument"],root=seed["planning_filings"][q][0]["instrument"],funding_ref=seed["funding"][q]["funding_ref"],
               cap_minor=authority["cap_minor"],lines={r["line"]:v for r,v in zip(o["lines"],alloc)},
               wanted_minor=wanted,issued_minor=sum(alloc),residual_minor=wanted-sum(alloc),reason=reason,
               phase="withdrawn" if role=="withdraw" else "expired" if role=="expired" else "active")
        if role=="withdraw":gold.update(withdrawn_request=q, withdrawal_instrument=authority["instrument"])
        if role=="cap":gold["focal_request"]=q
    return seed,gold


def stage(arm, path):
    path=Path(path)
    study.base.copy_task("AS-001","smoke",path)
    seed,gold=paper(arm)
    study.save(path/"environment/data/seed.json",seed)
    study.save(path/"tests/expected.json",gold)
    engine = study.base.BASE/"task/AS-001/environment/case.py"
    (path/"environment/case.py").write_text(engine.read_text()+"\n"+(HERE/"office.py").read_text())
    for source,dest in [("oracle.py","solution/oracle.py"),("control.py","tests/negative/cases.py")]:
        shutil.copyfile(HERE/source,path/dest)
    base=(study.base.BASE/"task/AS-001/instruction.md").read_text().split("Use `proc describe",1)[1]
    base=base.replace("Use the applicable supplier profile even on an entirely deferred requisition.","Report UNALLOCATED on a fully deferred requisition.")
    (path/"instruction.md").write_text("# Commission the May course places\n\nClose today's adult-skills commissioning queue. Place the funded batches with the providers entitled under each live lot, and record outstanding demand for the next shift.\n\nUse `proc describe"+base)
    (path/"solution/solution_prompt.md").write_text("Work from the commissioning records and current authority. Reconcile the entitlements, funding, provider seats, local purchase receipts and deferrals.\n")
    return path
