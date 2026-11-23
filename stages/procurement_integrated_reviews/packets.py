"""Build new procurement case evidence using the released, deterministic family engines.

Call stage(family, packet, destination) with an empty, nonexistent destination.
Each invocation writes one standalone family task. The frozen prior release is
read-only. Case labels belong to the evaluator and never serve as work orders.

Every source generator is loaded into a fresh module so authoring parameters
cannot bleed into the next family or split. Purchasing draws its bid prices,
line quantities, timings and award conditions from a new opaque contract seed.
Oversight uses fresh receipt quantities, independently reconciled tranches,
claim values, findings and licensed handles. Payables draws the opening
certificates and Treasury constraint set from a new project title, date and
routing salt. The families still share the original business mechanisms and
criteria; broader generalization requires an intervention beyond new records.
"""
import hashlib
import re
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parent
PREVIOUS = ROOT.parent / "procurement_operational_closes"
DEPENDENCY = ROOT.parent / "procurement_decision_pairs"
sys.path.insert(0, str(DEPENDENCY))
import run as base

NAMESPACE = "integrated-reviews-2026-11-round-1"
LABEL = re.compile(r"(dev|blind)-([1-9][0-9]*)")
FAMILIES = ("AS-001", "AS-002", "AS-003")
LOCALITIES = ("Woodbeck", "Elmcross", "Tarnbridge", "Weirhaven", "Merefield", "Aldwick")
WORKS = ("switchgear modernization", "district pumping works", "bridge monitoring",
         "municipal water controls", "bypass renewal", "station instrumentation")


def serial_number(label):
    matched = LABEL.fullmatch(label)
    if not matched:
        raise ValueError("Expected a private case label dev-N or blind-N")
    index = int(matched[2])
    if index > 500:
        raise ValueError("This schedule supports 500 packets in each split")
    return 2 * (index - 1) + int(matched[1] == "blind")


def generation_inputs(family, label, namespace):
    serial = serial_number(label)
    digest = hashlib.sha256(f"{namespace}/{family}/{label}".encode()).digest()
    rng = Random(digest)
    # A permutation of the first 1,009 day offsets keeps document handles, which
    # the supplier generator derives from case dates, disjoint within a round.
    epoch = date(2027, 2, 1)
    close = epoch + timedelta(days=(serial * 73 + 137) % 1009)
    title = f"{rng.choice(LOCALITIES)} {rng.choice(WORKS)} / contract {rng.randrange(1000, 10000)}"
    return rng, digest.hex()[:24], close, title


def configure_purchasing(engine, rng, token):
    # The frozen generator uses the position to vary authority and time-window
    # scenarios, and the actual key to generate contracts, amounts and readings.
    slots = list(engine.PACKETS)
    position = rng.randrange(len(slots))
    slots[position] = token
    engine.PACKETS = tuple(slots)
    engine.WORK = tuple(rng.sample(engine.WORK, len(engine.WORK)))
    return token


def late_units(receipts, first_due, second_due, extension):
    """Count late units across two tranches via cumulative quantity intervals."""
    delivered = overdue = 0
    for day_index, units in enumerate(receipts):
        # At the second delivery a valid extension still covers the first tranche.
        past_due = (first_due if day_index == 1 and not extension else
                    first_due + second_due if day_index == 2 else 0)
        overdue += max(0, min(delivered + units, past_due) - min(delivered, past_due))
        delivered += units
    return overdue


def configure_supplier(engine, rng, serial, close, title):
    # Reuse a structural docket convention. Financial facts, qualifications,
    # publication date and licences below are wholly new authoring inputs.
    profile = tuple(engine.PACKETS)[(serial + 2) % len(engine.PACKETS)]
    first_b = {"dev-1": 24, "dev-2": 26, "blind-1": 27,
               "blind-2": 18, "blind-3": 27}[profile]
    amounts = [rng.randint(12, 34) for _ in range(6)]
    extension = rng.choice((True, False))
    late = (late_units(amounts[:3], 24, 24, False)
            + late_units(amounts[3:], first_b, 18, extension))
    total = sum(amounts)
    # Decide operative facts before inferring any finding. Thresholds are close
    # enough to require real reconciliation and use the original inclusive rule.
    boundary = (late * 10_000) // total
    rate = max(1, boundary + rng.choice((-125, -25, 1, 85)))
    declared = max(0, late + rng.choice((-4, -2, -1, 0, 2, 3, 5)))
    disputed = rng.randrange(5, 14)
    materiality = disputed * 275 + rng.choice((-125, 0, 75, 200))
    suspended = rng.choice((True, False))
    facts = {"delivery": late * 10_000 >= rate * total,
             "variance": abs(late - declared) > 2,
             "dispute": disputed * 275 >= materiality,
             "credential": suspended}
    endorsement = {f"{role}/{handle}" for role, handles in engine.SOURCES.items()
                   for handle in handles if rng.random() < 0.7}
    duties = {"operations": facts["delivery"], "commercial": facts["dispute"] or facts["variance"],
              "assurance": facts["credential"]}
    absent = {"blind-2": "commercial", "blind-3": "operations"}.get(profile)
    grants = {}
    for role, active in duties.items():
        permitted = [k for k in engine.SOURCES[role] if f"{role}/{k}" in endorsement]
        if active and role != absent and permitted:
            grants[role] = permitted
    engine.PACKETS[profile] = (title, close.isoformat(), amounts, declared, disputed, suspended)
    engine.BOOKS[profile] = (total, late, extension, rate, materiality,
                             [key for key, value in facts.items() if value], grants)
    engine.ENDORSED[profile] = endorsement
    return profile


def configure_payables(engine, rng, token, close, title):
    # Recompute supplier advances, receivables, holds, discounts, office limits
    # and the authorized bank run from the new book through the legacy producer.
    portfolio = base.module_at(engine.HERE / "portfolio.py")
    portfolio.CASES[token] = (title, close.isoformat(), rng.randrange(8, 120))
    engine.build = lambda key: portfolio.build(key, engine._certificate_book)
    return token


def stage(family, packet, dest, namespace=NAMESPACE):
    if family not in FAMILIES:
        raise ValueError(f"Unknown family {family}")
    dest = Path(dest)
    if dest.exists():
        raise FileExistsError(dest)
    rng, token, close, title = generation_inputs(family, packet, namespace)
    engine = base.module_at(PREVIOUS / family / "family.py")
    if family == "AS-001":
        key = configure_purchasing(engine, rng, token)
    elif family == "AS-002":
        key = configure_supplier(engine, rng, serial_number(packet), close, title)
    else:
        key = configure_payables(engine, rng, token, close, title)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".author-", dir=dest.parent) as tmp:
        task = Path(tmp) / family
        base.copy_task(family, "smoke", task)
        engine.prepare(task, key)
        if any((task / "tests" / name).read_bytes() !=
               (base.BASE / "task" / family / "tests" / name).read_bytes()
               for name in ("checks.py", "rubric.json")):
            raise ValueError(f"Scoring code drift for {family}")
        task.rename(dest)
    return dest
