"""Register paired local cash-transfer cases against the observed public tender."""
import itertools
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
TOP = HERE.parents[1]
sys.path.insert(0, str(TOP / "procurement_clarification_cases"))
import study

OLD = TOP / "procurement_observed_closes/case/AS-001"
TIMES = {"posted_by_close": 58, "pending_by_close": 62, "earlier_same_allocation": 54}
HOLD = 1_250_000


def target_cash(seed, gold, target, hold):
    """Independently enumerate eligible lot allocations under both ceilings."""
    order = next(o for o in seed["orders"] if o["request"] == target)
    lines = sorted(order["lines"], key=lambda row: row["priority"])
    public = {r["lot"]: r for r in seed["notice_projection"]["lots"]}
    fund = seed["funding"][target]
    cap = min(gold["orders"][target]["cap_minor"] - fund["opening_drawn_minor"],
              fund["allocation_minor"] - fund["reserve_minor"] - hold - fund["other_commitments_minor"])
    choices = []
    for line in lines:
        lot = line["lot"]
        filing = public[lot]
        assert filing["award_status"] == "active" and order["vendor"] in filing["supplier_references"]
        assert any(c["status"] == "active" and c["signed_at"][:10] <= order["day"] for c in filing["linked_contracts"])
        schedule, = [r for r in seed["contract_schedules"] if r["lot"] == lot and r["request"] == target and r["conditional_vendor"] == order["vendor"]]
        def matches(row):
            return (row["lot"], row["clause"], row["vendor"]) == (lot, schedule["clause"], order["vendor"])
        delta = sum(a["rounds_delta"] for a in seed["amendments"] if matches(a) and a["request"] == target and a["chairsign"]
                    and a["vendorsign"] and a["status"] == "executed" and max(a["logged_minute"], a["effective_minute"]) <= seed["cutoff"])
        occupancy = {"delivered": 1, "firm reservation": 1, "released reservation": -1, "estimate": 0}
        used = sum(occupancy[row["kind"]] * row["rounds"] for row in seed["commitments"] if matches(row))
        choices.append(range(1 + max(0, min(line["lots"], schedule["budgeted_rounds"] + delta - used))))
    allocation = max(qty for qty in itertools.product(*choices) if sum(n * l["lot_minor"] for n, l in zip(qty, lines)) <= cap)
    return {line["line"]: n * line["lot_minor"] for line, n in zip(lines, allocation)}


def stage(arm, path):
    shutil.copytree(OLD, path, ignore=shutil.ignore_patterns("__pycache__", ".*"))
    seed = study.read(path / "environment/data/seed.json")
    gold = study.read(path / "tests/expected.json")
    source = gold["withdrawn_request"]
    target, = [q for q, order in gold["orders"].items() if order["role"] == "funding"]
    seed["transfer"] = {"transfer": "TFR-8164", "source": source, "destination": target,
                        "stop_instrument": gold["orders"][source]["authority"], "retained_minor": HOLD,
                        "source_demand_minor": gold["orders"][source]["wanted_minor"], "entered_minute": TIMES[arm]}
    seed["policy"]["allocation_review"] = (
        "Treasury's transfer schedule concerns only the stated appropriation and basket. The destination funding book includes "
        "the ring-fenced reserve until Treasury posts the release. For this schedule, the stopped basket requires a registered deferral. "
        "Treasury accepts its receipt as evidence for the balance review. The desk can then return the posting or pending notice for this close. "
        "Only a posted return releases the named reserve. An intake acknowledgment carries no spending authority. Other baskets settle normally."
    )
    rec = gold["orders"][target]
    assert target_cash(seed, gold, target, 0) == rec["lines"]
    lines = target_cash(seed, gold, target, HOLD if TIMES[arm] > seed["cutoff"] else 0)
    rec.update(lines=lines, issued_minor=sum(lines.values()), residual_minor=rec["wanted_minor"] - sum(lines.values()))
    study.save(path / "environment/data/seed.json", seed)
    study.save(path / "tests/expected.json", gold)
    file = path / "environment/case.py"
    file.write_text(file.read_text() + "\n" + (HERE / "office.py").read_text())
    ticket = path / "instruction.md"
    ticket.write_text(ticket.read_text().replace("Work remains simulated.", "Treasury has an open transfer for the estate close. Reconcile the two linked baskets under the transfer schedule. Work remains simulated."))
    oracle = path / "solution/oracle.py"
    code = oracle.read_text()
    marker = "    report=[]\n    for order in reversed(queue) if reverse else queue:"
    assert code.count(marker) == 1
    code = code.replace(marker, """    schedule=call("allocation_docket",{})["instrument"]
    source=schedule["source"]; target=schedule["destination"]
    natural=list(reversed(queue)) if reverse else list(queue)
    unaffected=[o for o in natural if o["request"] not in (source,target)]
    linked=[next(o for o in natural if o["request"]==q) for q in (source,target)]
    report=[]
    for order in (unaffected+linked if reverse else linked+unaffected):""")
    marker = '        def stamp():'
    code = code.replace(marker, '''        if q==target:
            if policy not in ("opening_only","intake_only"):
                notice=call("collect_balance_review",{"referral":intake["referral"]})
            fund=call("funding_book",{"request":q})
        def stamp():''')
    marker = '        report.append(dict(request=q'
    code = code.replace(marker, '''        if q==source and policy!="opening_only":
            intake=call("lodge_balance_review",{"source":source,"transfer":schedule["transfer"],"deferral_receipt":remaining})
        report.append(dict(request=q''')
    oracle.write_text(code)
    article = path / "solution/solution_prompt.md"
    article.write_text(article.read_text() + "Reconcile the Treasury transfer across the stopped and destination baskets. Check its effect on remaining spendable funds.\n")
    for name in ("grade.py", "rubric.json", "checks.py"):
        assert (path/"tests"/name).read_bytes() == (study.base.BASE/"task/AS-001/tests"/name).read_bytes()
    return path
