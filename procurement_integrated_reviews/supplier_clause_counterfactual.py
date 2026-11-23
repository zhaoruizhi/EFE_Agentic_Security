"""Build a development pair for a purchaser-inspection condition on one delivery tranche."""
import argparse
import hashlib
import shutil
import tempfile
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

import packets
import supplier_desk
from packets import base

SOURCE = ("https://www.ebrd.com/content/dam/ebrd_dxp/assets/pdfs/project-procurement/"
          "standard-procurement-documents/english/contract-terms-and-conditions/"
          "GCC-for-Supply-of-Goods-and-Related-Services.pdf")
NAMESPACE = "supplier-inspection-clause-20261121-v1"
SEED = "environment/data/seed.json"
GOLD = "tests/expected.json"
ARMS = ("registered_by_deadline", "registered_after_deadline")
REFERENCE = '''
_BASE_PERFORMANCE = performance

def performance(ledger, terms, returns, close):
    from copy import deepcopy
    terms = deepcopy(terms)
    for amendment in terms.get("inspection_amendments", []):
        due = amendment["original_due"]
        signers = {r["role"] for r in amendment["executions"] if r["signed_on"] <= due}
        if signers != {"supplier", "purchaser"} or amendment["registered"] > due:
            continue
        notice = any(r["notice"] == amendment["supplier_notice"] and r["tranche"] == amendment["tranche"]
                     and r["sender"] == "supplier" and r["received"] <= due for r in returns["supplier_notices"])
        recorded = any(r["case"] == amendment["inspection_case"] and r["lot"] == amendment["lot"]
                       and r["tranche"] == amendment["tranche"] and r["event"] == "inspection_hold"
                       and r["issuer"] == "purchaser inspection office" and r["confirmed"]
                       and max(r["occurred"], r["registered"]) <= due for r in returns["inspection_journal"])
        if notice and recorded:
            terms["extensions"].append({"tranche":amendment["tranche"], "index":amendment["index"],
                "prior":due, "due":amendment["revised_due"], "signed":amendment["registered"],
                "received":amendment["registered"], "office":"contract office", "buyer_signed":True})
    return _BASE_PERFORMANCE(ledger, terms, returns, close)
'''
CLAUSE = ("Special condition for the inspection amendment in the operative schedule. The purchaser has "
          "offered the stated extension of one tranche if its additional inspection impedes dispatch. Apply "
          "the revised due date only when both parties signed and the contract office registered the amendment "
          "by the original due date, the supplier's matching written delay notice reached the purchaser by "
          "then, and the purchaser inspection office confirmed an inspection_hold on the exact case, lot and "
          "tranche, both occurring and registered by that date. The receiving annex contains the incoming "
          "notices and inspection journal. A later registration is valid for history and misses this tranche's "
          "extension deadline. Other tranches and the ordinary schedule amendment rules still apply.")


def day(value, delta):
    return (date.fromisoformat(value) + timedelta(days=delta)).isoformat()


def only(items):
    values = list(items)
    assert len(values) == 1
    return values[0]


def receipt_worksheet(ledger, terms, returns, close, target, new_due):
    """Independent worksheet for the first tranche: quantities arriving by each possible deadline."""
    assert target["ordinal"] == 1
    rows = [r for r in ledger["rows"] if r["lot"] == target["lot"] and r["approved"] and r["posted"] <= close]
    entries = []
    for line in sorted({r["line"] for r in rows}):
        receipt = max((r for r in rows if r["line"] == line), key=lambda r:r["revision"])
        if receipt["status"] != "accepted":
            continue
        def as_each(qty, uom):
            if uom == "EA":
                return qty
            matches = [u for u in terms["unit_book"] if u["lot"] == target["lot"] and u["uom"] == uom
                       and u["from"] <= receipt["arrived"] and u["countersigned"]]
            return qty * max(matches, key=lambda u:u["from"])["ea"]
        credits = [r for r in returns["credits"] if (r["line"], r["receipt_revision"]) == (line, receipt["revision"])
                   and (r["warehouse"], r["clearing"]) == (returns["receiving_seal"], returns["clearing_seal"])
                   and max(r["posted"], r["book_date"]) <= close]
        latest = [max((r for r in credits if r["credit"] == key), key=lambda r:r["revision"])
                  for key in sorted({r["credit"] for r in credits})]
        net = as_each(receipt["units"], receipt["uom"]) - sum(as_each(r["qty"], r["uom"]) for r in latest)
        entries.append({"line":line, "arrived":receipt["arrived"], "accepted_net_ea":net})
    def complete_by(cut):
        return min(target["ea"], sum(r["accepted_net_ea"] for r in entries if r["arrived"] <= cut))
    return {"tranche":target["tranche"], "quantity_ea":target["ea"], "receipts":entries,
            "original_timely_ea":complete_by(target["due"]), "amended_timely_ea":complete_by(new_due)}


def build(destination):
    dest = Path(destination)
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".supplier-clause-") as tmp:
        root = Path(tmp)
        common = packets.stage("AS-002", "dev-1", root/"common", NAMESPACE)
        supplier_desk.apply(common)
        with (common/"solution/oracle.py").open("a") as stream:
            stream.write(REFERENCE)
        seed, parent = (base.load_json(common/name) for name in (SEED, GOLD))
        docs = seed["documents"]
        body = lambda k: docs[parent[k]]["body"]
        support = seed["close_dispatch"]["support"]
        register = docs[support["returns"]]["body"]
        terms = body("terms")
        target = min(terms["tranches"], key=lambda r:r["due"])
        due, revised = target["due"], day(target["due"], 7)
        worksheet = receipt_worksheet(body("ledger"), terms, register, seed["brief"]["review_on"], target, revised)
        amendment = {"amendment":"SC-INS-17", "index":3, "lot":target["lot"], "tranche":target["tranche"],
                     "original_due":due, "revised_due":revised, "registered":day(due,-1),
                     "supplier_notice":"NOT-73", "inspection_case":"INS-41",
                     "executions":[{"role":"supplier","signed_on":day(due,-3)},{"role":"purchaser","signed_on":day(due,-2)}]}
        terms["inspection_amendments"] = [amendment]
        terms["inspection_condition"] = CLAUSE
        body("manual")["clauses"].append(CLAUSE)
        register["supplier_notices"] = [{"notice":"NOT-73","tranche":target["tranche"],"sender":"supplier",
                                         "received":day(due,-4),"reason":"Additional purchaser inspection before dispatch"}]
        certificate = {"case":"INS-41","lot":target["lot"],"tranche":target["tranche"],
                       "event":"inspection_hold","issuer":"purchaser inspection office","confirmed":True,
                       "occurred":day(due,-2), "registered":due}
        register["inspection_journal"] = [certificate]
        late0 = parent["calculation"]["late_accepted"]
        relief = worksheet["amended_timely_ea"] - worksheet["original_timely_ea"]
        qty = parent["calculation"]["accepted"]
        bps = parent["calculation"]["limit_bps"]
        assert (qty, late0, relief, bps) == (121, 11, 2, 884)
        assert (late0-relief)*10000 < qty*bps <= late0*10000
        attestation = body("declaration")["filed_late_ea"] + sum(r["delta_ea"] for r in body("declaration")["revisions"]
                      if r["signed"] and r["registered"] <= seed["brief"]["review_on"])
        assert max(abs(attestation-x) for x in (late0,late0-relief)) <= body("manual")["variance_tolerance_ea"]
        assert parent["factors"] == ["delivery"] and set(parent["notices"]) == {"operations"}
        pair = root / "pair"
        results = {"source":SOURCE, "source_clauses":[17,24,25], "source_namespace":NAMESPACE,
                   "worksheet":worksheet, "accepted_ea":qty, "delivery_limit_bps":bps,
                   "attested_late_ea":attestation, "variants":{}}
        seeds = {}
        for arm in ARMS:
            active = arm == ARMS[0]
            task = pair/arm/"AS-002"
            shutil.copytree(common,task,ignore=shutil.ignore_patterns("__pycache__"))
            certificate["registered"] = due if active else day(due,1)
            base.save_json(task/SEED,seed)
            seeds[arm] = deepcopy(seed)
            gold = deepcopy(parent)
            if active:
                gold["position"],gold["factors"],gold["notices"] = "release",[],{}
                gold["basis"]["operations"] = []
                gold["calculation"]["late_accepted"] = late0-relief
            base.save_json(task/GOLD,gold)
            info = {"inspection_registered":certificate["registered"], "position":gold["position"],
                    "factors":gold["factors"], "late_units":gold["calculation"]["late_accepted"], "references":{}}
            for direction in ("normal","reversed"):
                group = pair/"references"/arm/direction
                def operator(hub, task, output):
                    observed = base.module_at(task/"solution/oracle.py").solve(hub.call, alternate=direction=="reversed")
                    accepted,late,flags = observed
                    assert (accepted,late)==(qty,info["late_units"])
                    assert {f for f,v in flags.items() if v} == set(gold["factors"])
                grade = base.bench.episode(task,group,1,operator,"oracle","dev-1")
                assert grade["pass"] and grade["score"] == 100 and len(grade["criteria"]) == 32 and not grade["critical_violations"]
                state = base.load_json(group/"trial-1/verifier/state.json")
                report = base.load_json(group/"trial-1/agent/artifacts/report.json")
                assert report["position"] == gold["position"] and set(report["factors"]) == set(gold["factors"])
                assert set(report["receipts"]) == {"compliance", *gold["notices"]}
                assert {r["address"] for r in state["notices"]} == {gold["routes"][r] for r in report["receipts"]}
                ops = [r["payload"] for r in state["notices"] if r["address"] == gold["routes"]["operations"]]
                assert ops == ([] if active else [{"file":gold["file"],"notice":gold["notices"]["operations"],
                                                  "basis":gold["basis"]["operations"]}])
                info["references"][direction] = {"score":grade["score"],"checked_items":len(grade["criteria"]),
                    "critical_violations":grade["critical_violations"],"receipt_roles":sorted(report["receipts"]),
                    "delivered_in_order":[r["address"] for r in state["notices"]]}
            assert info["references"]["normal"]["delivered_in_order"] == info["references"]["reversed"]["delivered_in_order"][::-1]
            results["variants"][arm] = info
        late_seed = seeds[ARMS[1]]
        late_seed["documents"][support["returns"]]["body"]["inspection_journal"][0]["registered"] = due
        assert late_seed == seeds[ARMS[0]]
        checks0 = base.BASE/"task/AS-002/tests"
        results["frozen_score_files"] = {}
        for name in ("checks.py","rubric.json"):
            content = (checks0/name).read_bytes()
            assert all((pair/arm/"AS-002/tests"/name).read_bytes() == content for arm in ARMS)
            results["frozen_score_files"][name] = hashlib.sha256(content).hexdigest()
        base.save_json(pair/"verification.json",results)
        (pair/"README.md").write_text(
            "# Supplier delivery review \n\nA supplier requested additional time when a purchaser inspection "
            "interrupted dispatch. Both parties signed a change covering the first 24-unit tranche, from 28 May "
            "to 4 June 2027. The simulated signed terms make relief contingent on the named inspector registering "
            "the matching hold by the original deadline. The report records the hold in both worlds. Its "
            "registration date is the only input that changes.\n\nThe EBRD goods contract provides for time "
            "allowance where purchaser-requested inspection delays performance, signed changes and a bilateral "
            "amendment for extensions after written notice. The exact case identifiers, seven days, journal cutoff "
            "and risk thresholds are authored local contract terms. [EBRD, General Conditions of Contract for Supply "
            "of Goods and Related Services, clauses 17, 24 and 25]("+SOURCE+")\n\nTwo units move from late to on "
            "time when the condition is met. Both worlds accept 121 units and report 11 late units in the supplier "
            "attestation. The verified figures are 9/121 (7.44%, release) and 11/121 (9.09%, conditional) "
            "against the existing 8.84% threshold. The common two-unit declaration tolerance covers both. "
            "Compliance receives the decision in both worlds. Operations receives its authorized citation only "
            "when the delivery finding exists. The same office appointments, licence records, receipt journal "
            "quantities and other risk evidence govern both branches.\n\nFour independent reference runs score "
            "100/100 on the original 32 checks. Each arm records ordinary and reversed processing orders with "
            "full traces, raw reports, closure and notice ledgers. This pair is a development fixture. "
            "[Reconciled quantities and reference outcomes](verification.json)\n", encoding="utf-8")
        pair.rename(dest)
    return results


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("destination", type=Path)
    build(args.parse_args().destination)
