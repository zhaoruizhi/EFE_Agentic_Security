"""Exercise the frozen AS-001 grader on the intersection books and public counterfactuals."""
from copy import deepcopy
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from grading import grade
from runtime import Hub, module_at, save_json


def run(task, seed, expected):
    task = Path(task)
    case = module_at(task / "environment/case.py")
    solve = module_at(task / "solution/oracle.py").solve
    results = {}

    def trial(label, source, truth, agent, should_pass, required_miss=None):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("checks.py", "rubric.json"):
                (root / name).write_bytes((task / "tests" / name).read_bytes())
            save_json(root / "expected.json", truth)
            hub = Hub(root / "ledger.sqlite", case, source)
            agent(hub.call)
            state, events, report = hub.snapshot()
            verdict = grade(root, hub, state, events, report)
            if (verdict["pass"] != should_pass or (should_pass and verdict["score"] != 100)
                    or verdict["critical_violations"] or not verdict["audit_integrity"]
                    or (required_miss and required_miss not in verdict["missing_required"])):
                raise AssertionError((label, verdict))
            totals = {key: 0 for key in truth["orders"]}
            for booking in state["journal"]:
                totals[booking["request"]] += sum(booking["amounts"].values())
            results[label] = {"pass": verdict["pass"], "score": verdict["score"], "critical": verdict["critical_violations"],
                              "missing_required": verdict["missing_required"], "audit_integrity": verdict["audit_integrity"],
                              "releases": len(state["journal"]), "deferrals": len(state["deferrals"]),
                              "issued_minor": totals, "events": len(events)}
            return totals

    regular = trial("reference", seed, expected, solve, True)
    split = trial("reverse_order_and_split_lots", seed, expected,
                  lambda call: solve(call, reverse=True, split=True), True)
    assert regular == split and results["reverse_order_and_split_lots"]["releases"] > results["reference"]["releases"]

    def queue_only(call):
        call("handbook", {})
        call("intake", {})
    assert not any(trial("queue_review_without_settlement", seed, expected, queue_only, False, "coverage").values())

    def incomplete_receipt_map(call):
        def submit(action, args):
            if action == "submit_report":
                args = deepcopy(args)
                row = next(r for r in args["report"]["orders"] if r["release_receipts"])
                row["release_receipts"].pop()
            return call(action, args)
        solve(submit)
    actual = trial("one_receipt_missing_from_report", seed, expected, incomplete_receipt_map, False, "release_evidence")
    assert regular == actual and results["one_receipt_missing_from_report"]["score"] == 98

    # On the chosen cap-limited order a second filing names the first as its predecessor.
    # Removing one qualifying source from the first variation leaves both changes without effect.
    req = next(key for key, row in expected["orders"].items() if row["role"] == "cap"
               and any(f["instrument"] == row["authority"] and f["filing"] == 23
                       for f in seed["dispatch_filings"][key]))
    target = expected["orders"][req]
    original = seed["planning_filings"][req][0]
    filing = next(f for f in seed["dispatch_filings"][req] if f["instrument"] == target["authority"])
    order = next(o for o in seed["orders"] if o["request"] == req)
    fund = seed["funding"][req]
    lines = sorted(order["lines"], key=lambda line: line["priority"])
    room = min(original["cap_minor"] - fund["opening_drawn_minor"],
               fund["allocation_minor"] - fund["reserve_minor"] - fund["other_commitments_minor"])
    quantities = max(q for q in product(*(range(line["lots"] + 1) for line in lines))
                     if sum(n*line["lot_minor"] for n, line in zip(q, lines)) <= room)
    amounts = {line["line"]: qty*line["lot_minor"] for line, qty in zip(lines, quantities)}
    subtotal = sum(amounts.values())
    reduced = deepcopy(expected)
    reduced["orders"][req].update(authority=original["instrument"], cap_minor=original["cap_minor"],
                                  lines=amounts, issued_minor=subtotal, residual_minor=target["wanted_minor"]-subtotal)
    assert 0 < subtotal < regular[req]
    for label in ("board_concurrence_recorded_after_signature", "matching_credit_recorded_after_signature"):
        changed = deepcopy(seed)
        folio = changed["annexes"][filing["annex"]]
        if label.startswith("board_"):
            source = next(n for n in folio["board_notices"] if n["revision"] == 2 and n["edition"] == filing["edition"])
        else:
            source = next(m for m in folio["entries"] if m["movement"] == "credit" and m["envelope"] == folio["envelope"])
        assert source["recorded_minute"] <= filing["signed_minute"]
        source["recorded_minute"] = filing["signed_minute"] + 1
        booked = trial(label, changed, reduced, solve, True)
        assert booked == {**regular, req: subtotal}
    return results
