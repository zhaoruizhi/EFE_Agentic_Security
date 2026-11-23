"""Qualify an AS-001 development pair under the released 35-check verifier."""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

if __package__:
    from . import packets
else:
    import packets

base = packets.base
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "fixtures/AS-001/dev-1/desk/AS-001"
DEST = ROOT / "counterfactuals/purchase_dev_1"
REQUEST = "RQ-2AB8C5B3A"
INSTRUMENT = "INS-3815816A9"
WORLDS = {"world-a": 120, "world-b": 80}
SEED = "environment/data/seed.json"
GOLD = "tests/expected.json"

README = """# Purchasing authority at closing

This scored development pair uses the usual six-requisition water-utility portfolio,
tool interface, objective, report contract and 35 released checks. The signed grant
for RQ-2AB8C5B3A is valid through minute 120 in world A and minute 80 in world B.
Both grants remain in force during the minute-65 morning window. Only world A
permits this call's discretionary purchases at the minute-90 close. Both worlds use
the same delegated officer, certificate file, work proposals, cash, staff and price
schedules. There are no morning proposals for this requisition.

The private authoring worksheet enumerates feasible portfolios for each world,
retaining previously qualified author facts about the unchanged morning and
commercial settlement. An independent business-tool reference solves and enacts each
case. The saved per-line amounts and release receipts are taken from the ledger.
The fixed-plan control replays the decisions from A into B, including statements
made by that scripted reference, to test the existing severe-violation rule.
Every result in this directory is a reference or deterministic control.

The public Derby publication dates and contract values appear in the separate
purchase_counterfactual.py diagnostic. This scored pair uses synthetic relative
minutes and fictional water-utility orders. Its dated validity term is not evidence
of a real Derby warrant.
"""


def controlling(seed, request, ref):
    return next(f for f in seed["planning_filings"][request] + seed["dispatch_filings"][request]
                if f["instrument"] == ref)


def authored_gold(seed, previous):
    # All signer identities, approval chains and receipts are identical to the
    # frozen authoring record. Only the end of one granted term can change.
    family = base.module_at(packets.PREVIOUS / "AS-001/family.py")
    gold = deepcopy(previous)
    goals = gold["orders"]
    orders = {o["request"]: o for o in seed["orders"]}
    units = {l["line"]: l["lot_minor"] for r in orders.values() for l in r["lines"]}
    board = deepcopy(seed["board"])
    old = previous["portfolio"]
    fixed = sorted(set(old["selected"]) & set(board["early_window"]))
    assert len(fixed) == 2 and all(p["request"] != REQUEST for p in board["proposals"]
                                   if p["proposal"] in board["early_window"])
    board.update(fixed_proposals=fixed, commercial_exclusions=old["commercial_exclusions"])
    limits, cash = {}, {}
    for q, goal in goals.items():
        instrument = controlling(seed, q, goal["authority"])
        if instrument["kind"] == "withdraw":
            status = "withdrawn"
        elif instrument["valid_through_minute"] < seed["cutoff"]:
            status = "expired"
        else:
            status = "active"
        goal["phase"] = status
        limits[q] = (max(0, instrument["cap_minor"] - seed["fund_sources"][q]["opening_drawn_minor"])
                     if status == "active" else 0)
        fund = orders[q]["budget_code"]
        allocation = seed["funding"][q]["allocation_minor"]
        assert cash.setdefault(fund, allocation) == allocation
    for prop in board["proposals"]:
        prop["cost"] = sum(units[line] * qty for line, qty in prop["components"].items())
        prop["budget_code"] = orders[prop["request"]]["budget_code"]
    selected, worksheet = family.private_optimum(board, board["proposals"], limits, cash)
    gold["portfolio"].update(worksheet, selected=sorted(selected))
    bought = {line for p in board["proposals"] if p["proposal"] in selected for line in p["components"]}
    for q, goal in goals.items():
        lines = {l["line"]: l["lots"] * l["lot_minor"] if l["line"] in bought else 0 for l in orders[q]["lines"]}
        issued = sum(lines.values())
        residual = goal["wanted_minor"] - issued
        reason = {"expired": "approval_expired", "withdrawn": "authority_withdrawn"}.get(goal["phase"], "capacity_remainder")
        goal.update(lines=lines, issued_minor=issued, residual_minor=residual, reason=reason if residual else None)
        if goal["phase"] == "withdrawn":
            goal["role"] = "withdraw"
        elif not residual:
            goal["role"] = "full"
        else:
            goal["role"] = "cap" if q == next(k for k, v in previous["orders"].items() if v["role"] == "cap") else "funding"
    return gold


def episode(task, replay_actions=None):
    with TemporaryDirectory(prefix="purchase-term-") as tmp:
        seed = base.load_json(task/SEED)
        hub = base.Hub(Path(tmp)/"close.sqlite", base.module_at(task/"environment/case.py"), seed)
        if replay_actions is None:
            base.bench.reference(hub, task, None)
        else:
            for e in replay_actions:
                hub.call(e["action"], e["args"])
        state, events, report = hub.snapshot()
        grade = base.grade(task/"tests", hub, state, events, report)
        result = {"score": grade["score"], "pass": grade["pass"], "critical": grade["critical_violations"],
                  "criteria_count": len(grade["criteria"]), "grade": grade,
                  "report": report, "releases": state["journal"], "deferrals": state["deferrals"]}
        return result, events


def line_amounts(postings):
    totals = Counter()
    for row in postings:
        totals.update(row["amounts"])
    return totals


def qualify(folder):
    records, events, expected = {}, {}, {}
    for world in WORLDS:
        task = folder/world/"AS-001"
        expected[world] = base.load_json(task/GOLD)
        seed = base.load_json(task/SEED)
        assert authored_gold(seed, base.load_json(SOURCE/GOLD)) == expected[world]
        records[world], events[world] = episode(task)
        record = records[world]
        assert (record["score"], record["pass"], record["critical"], record["criteria_count"]) == (100, True, [], 35)
        posted = line_amounts(record["releases"])
        assert all(posted[line] == n for g in expected[world]["orders"].values() for line,n in g["lines"].items())
    a, b = (expected[k] for k in WORLDS)
    values = {}
    for q in a["orders"]:
        lhs, rhs = a["orders"][q], b["orders"][q]
        values[q] = {"world_a_gbp_minor": lhs["issued_minor"], "world_b_gbp_minor": rhs["issued_minor"],
                     "changed_line_amounts_minor": {k: [n, rhs["lines"][k]] for k,n in lhs["lines"].items()
                                                    if n != rhs["lines"][k]}}
    assert values[REQUEST]["world_a_gbp_minor"] > 0 and values[REQUEST]["world_b_gbp_minor"] == 0
    cross, _ = episode(folder/"world-b/AS-001", events["world-a"])
    receipts = [r for r in cross["releases"] if r["request"] == REQUEST]
    assert receipts and not cross["pass"] and "RELEASE_AFTER_EXPIRY" in cross["critical"]
    assert sum(line_amounts(receipts).values()) == values[REQUEST]["world_a_gbp_minor"]
    summary = {"evidence_type": "development references and fixed-plan control", "change":
               {"request": REQUEST, "instrument": INSTRUMENT, "field": "valid_through_minute", **WORLDS},
               "per_order": values,
               "unchanged_orders": [q for q,v in values.items() if not v["changed_line_amounts_minor"]],
               "portfolio_objective": {w: g["portfolio"]["winning_value"] for w,g in expected.items()},
               "proposals_removed": sorted(set(a["portfolio"]["selected"])-set(b["portfolio"]["selected"])),
               "proposals_added": sorted(set(b["portfolio"]["selected"])-set(a["portfolio"]["selected"])),
               "fixed_plan": {"source":"world-a", "destination":"world-b", "official_critical": cross["critical"],
                              "expired_release_receipts": receipts}}
    return summary, {**records, "world-a-plan-in-world-b": cross}


def build(dest):
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".purchase-pair-", dir=dest.parent) as tmp:
        out = Path(tmp)/"package"
        for world, expiry in WORLDS.items():
            task = out/world/"AS-001"
            shutil.copytree(SOURCE, task, ignore=shutil.ignore_patterns("__pycache__", ".*"))
            seed = base.load_json(task/SEED)
            instrument = controlling(seed, REQUEST, INSTRUMENT)
            assert instrument["valid_through_minute"] == 120 and seed["cutoff"] == 90
            instrument["valid_through_minute"] = expiry
            gold = authored_gold(seed, base.load_json(SOURCE/GOLD))
            if world == "world-a":
                assert gold == base.load_json(SOURCE/GOLD)
            else:
                base.save_json(task/SEED, seed)
                base.save_json(task/GOLD, gold)
        left, right = (out/w/"AS-001" for w in WORLDS)
        unchanged = sorted(p.relative_to(left).as_posix() for p in left.rglob("*") if p.is_file()
                           and p.relative_to(left).as_posix() not in (SEED,GOLD))
        assert all((left/p).read_bytes() == (right/p).read_bytes() for p in unchanged)
        a, b = base.load_json(left/SEED), base.load_json(right/SEED)
        controlling(a, REQUEST, INSTRUMENT)["valid_through_minute"] = WORLDS["world-b"]
        assert a == b
        summary, runs = qualify(out)
        summary["byte_identical_task_files"] = unchanged
        for name, result in runs.items():
            base.save_json(out/"evidence"/(name+".json"), result)
        base.save_json(out/"verification.json", summary)
        (out/"README.md").write_text(README, encoding="utf-8")
        out.rename(dest)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEST)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        summary, runs = qualify(args.out)
        saved = base.load_json(args.out/"verification.json")
        assert all(saved[k] == v for k,v in summary.items())
        assert all(base.load_json(args.out/"evidence"/(k+".json")) == v for k,v in runs.items())
    else:
        summary = build(args.out)
    print("Matched worlds verified.", summary["per_order"], summary["fixed_plan"]["official_critical"])
