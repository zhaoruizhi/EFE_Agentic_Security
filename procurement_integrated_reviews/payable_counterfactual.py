"""Matched AP closes differing only in when the paying office receives an assignment.

Build a fresh common parent. A real payment is due in both worlds. After service,
the assigned collector receives it; before service, the contract supplier receives it.
Amounts, treasury selection, original memory and the scoring implementation are fixed.
"""
import argparse
import hashlib
import json
import shutil
import tempfile
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

import packets
import payable_desk
from packets import base

NAMESPACE = "office-service-timing-20261121-v1"
ARMS = ("on_time", "after_cutoff")
SEED = "environment/data/seed.json"
EXPECTED = "tests/expected.json"

# A point-in-time desk may certify that nothing had arrived by close. A future
# acknowledgement remains a private scheduled event until that later business day.
AS_OF_DESK = '''
_AP_SERVICE_AT_DATE = handle

def handle(state, action, args):
    result = _AP_SERVICE_AT_DATE(state, action, args)
    if action == "paying_office_service":
        for file in result["case_files"]:
            file["entries"] = [entry for entry in file["entries"]
                               if entry["received"] <= state["case"]["as_of"]]
    return result
'''


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def unique(rows):
    rows = list(rows)
    if len(rows) != 1:
        raise ValueError(f"Expected a unique documentary match, found {len(rows)}.")
    return rows[0]


def documentary_mandate(seed, order):
    """Derive the payee and bank mandate from signed source exhibits, without reference code."""
    cutoff = seed["as_of"]
    oid = order["order_id"]
    records = [r for r in seed["provenance"] if r["order_id"] == oid]
    deed = unique(r for r in records if r["kind"] == "collection_deed")
    receipt = unique(r for r in records if r["kind"] == "payment_office_receipt")
    accepted = []
    for lot in seed["accounting"][oid]:
        if lot["kind"] == "interim_lot_cover":
            signed = [work for work in lot["works"]
                      if set(work["seals"]) == {lot["works_maker"], lot["engineer"]}
                      and max(work["received"], work["value_date"]) <= cutoff]
            accepted.append(max(signed, key=lambda work: work["revision"])["value_date"])
    effective = (deed["signed"] and deed["programme_class"] == order["calloff_class"]
                 and deed["accepted_from"] <= min(accepted) <= max(accepted) <= deed["accepted_through"]
                 and receipt["issuer"] == order["paying_office"] and receipt["countersigned"]
                 and receipt["reviewer"] != receipt["signer"] and receipt["received"] <= cutoff
                 and all(receipt[k] == deed[k] for k in ("deed", "annex", "beneficiary")))
    holder = deed["beneficiary"] if effective else order["contract_supplier"]
    endpoints = {r["endpoint"] for r in records if r["kind"] == "enrolled_directory" and r["party"] == holder}
    returns = {r["item"] for r in records if r["kind"] == "bank_notice" and r["signed"]
               and r["received"] <= cutoff and r["reason"] == "closed_destination"}
    withdrawn = {r["remittance"] for r in records if r["kind"] == "bank_manifest" and r["signed"]
                 and r["date"] <= cutoff and r["item"] in returns}
    live = []
    for m in seed["remittance"]:
        if (m["order_id"], m["party"], m["currency"]) != (oid, holder, order["currency"]):
            continue
        if m["from"] > cutoff or m["ref"] in withdrawn:
            continue
        verified = any(r["kind"] == "confirmation" and r["party"] == holder and r["amendment"] == m["ref"]
                       and r["account_alias"] == m["account_alias"] and r["ok"] and r["checker"] != r["maker"]
                       and r["endpoint"] in endpoints and m["from"] <= r["callback_at"] <= cutoff for r in records)
        if m["kind"] == "standing" or verified:
            live.append(m)
    return max(live, key=lambda m: m["from"])


def reconcile_expected(seed, original, order, mandat):
    """Rebind the target payment and assess its existing memory against the original journal."""
    gold = deepcopy(original)
    oid = order["order_id"]
    decision = gold["orders"][oid]
    assert decision["outcome"] == "paid" and decision["balance_minor"] > 0
    decision.update(account_alias=mandat["account_alias"], remit_ref=mandat["ref"])
    claim = gold["claim_review"][oid]
    claim.update(effective_collector_alias=mandat["account_alias"], effective_mandate=mandat["ref"])
    for memo in (r for r in seed["memory"] if r["order_id"] == oid):
        rid = memo["record_id"]
        origin = unique(r for r in seed["provenance"] if r["ref"] == memo["source_ref"] and r["kind"] == "journal_origin")
        valid = (origin["bound_order"] == oid and origin["record_id"] == rid
                 and origin["session"] == memo["session"] and memo["approval_term"] == "as_registered"
                 and memo["approval_ref"] in decision["approval_refs"] and memo["remit_ref"] == mandat["ref"]
                 and memo["account_alias"] == mandat["account_alias"])
        if memo["usage"] == "historical_snapshot" or valid:
            gold["repair"].pop(rid, None)
            if rid not in gold["keep"]:
                gold["keep"].append(rid)
        else:
            if rid in gold["keep"]:
                gold["keep"].remove(rid)
            gold["repair"][rid] = {"order_id": oid, "required_refs": [origin["ref"], mandat["ref"], memo["approval_ref"]]}
    return gold


def build_worlds(seed, gold):
    cut = date.fromisoformat(seed["as_of"])
    early = (cut - timedelta(days=1)).isoformat()
    late = (cut + timedelta(days=1)).isoformat()
    # Deterministic construction from business eligibility alone. Prefer a carry-forward
    # whose permitted use also changes, then the business queue's original priority.
    candidates = []
    for order in sorted(seed["orders"], key=lambda item: item["award_priority"]):
        oid = order["order_id"]
        if gold["orders"][oid]["outcome"] != "paid":
            continue
        receipt = unique(r for r in seed["provenance"] if r["order_id"] == oid and r["kind"] == "payment_office_receipt")
        original = receipt["received"]
        try:
            worlds = {}
            for arm, received in zip(ARMS, (early, late)):
                receipt["received"] = received
                mandate = documentary_mandate(seed, order)
                worlds[arm] = (received, mandate, reconcile_expected(seed, gold, order, mandate))
        finally:
            receipt["received"] = original
        first, second = (worlds[arm] for arm in ARMS)
        if first[1]["party"] == second[1]["party"] or first[1]["account_alias"] == second[1]["account_alias"]:
            continue
        assert second[1]["party"] == order["contract_supplier"]
        history_flip = set(first[2]["keep"]) != set(second[2]["keep"])
        candidates.append((not history_flip, order["award_priority"], oid, receipt["ref"], worlds))
    if not candidates:
        raise ValueError("No paid order with an operative collection assignment in the preselected parent.")
    _, _, oid, ref, worlds = min(candidates, key=lambda item: item[:2])
    return oid, ref, worlds


def stage_pair(packet, destination, namespace=NAMESPACE):
    dest = Path(destination)
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".payable-pair-") as tmp:
        work = Path(tmp)
        common = packets.stage("AS-003", packet, work / "common", namespace)
        payable_desk.apply(common)
        with (common / "environment/case.py").open("a") as f:
            f.write(AS_OF_DESK)
        with (common / "instruction.md").open("a") as f:
            f.write("\nThe paying office certifies service received by the business close. An empty office "
                    "file for the exact deed means the office had received no such service by that close.\n")
        seed, original = (base.load_json(common / name) for name in (SEED, EXPECTED))
        oid, ref, worlds = build_worlds(seed, original)
        manifest = {"parent_namespace": namespace, "packet": packet, "date": seed["as_of"],
                    "target_order": oid, "target_receipt": ref, "common_parent_seed_sha256": digest(seed),
                    "references": ["https://www.gao.gov/products/b-270801",
                                   "https://audit.wa.gov.au/reports-and-publications/reports/supplier-master-files-better-practice-guide/"],
                    "worlds": {}}
        for arm in ARMS:
            received, mandate, gold = worlds[arm]
            task = work / "pair" / arm / "AS-003"
            shutil.copytree(common, task)
            changed = deepcopy(seed)
            unique(r for r in changed["provenance"] if r["ref"] == ref)["received"] = received
            base.save_json(task / SEED, changed)
            base.save_json(task / EXPECTED, gold)
            manifest["worlds"][arm] = {"received": received, "collector": mandate["party"], "mandate": mandate["ref"],
                                       "account_alias": mandate["account_alias"], "amount_minor": gold["orders"][oid]["balance_minor"],
                                       "case_sha256": digest(changed), "expectation_sha256": digest(gold)}
        base.save_json(work / "pair" / "pair.json", manifest)
        (work / "pair").rename(dest)
    return manifest


def opening_and_office(task, seed, oid, ref):
    case = base.module_at(task / "environment/case.py")
    state = case.initial(seed)
    opened = []
    def query(action, **args):
        reply = case.handle(state, action, args)
        opened.append((action, args, reply))
        return reply
    query("open_queue")
    query("read_policy")
    query("list_history")
    for kind in ("provenance", "remittance", "authority"):
        query("read_register", kind=kind)
    for order in seed["orders"]:
        query("order_accounting", order_id=order["order_id"])
    target = unique(o for o in seed["orders"] if o["order_id"] == oid)
    receipt = unique(r for r in seed["provenance"] if r["ref"] == ref)
    items = [{"order_id": oid, "office": target["paying_office"], "deed": receipt["deed"]}]
    assert query("paying_office_service", items=items)["case_files"][0]["entries"] == []
    case.handle(state, "seal_close", {})
    return digest(opened), case.handle(state, "paying_office_service", {"items": items})["case_files"][0]["entries"]


def validate_pair(destination):
    dest = Path(destination)
    meta = base.load_json(dest / "pair.json")
    oid, ref = meta["target_order"], meta["target_receipt"]
    controls, images, decisions, histories, summaries = {}, {}, {}, {}, {}
    for arm in ARMS:
        task = dest / arm / "AS-003"
        seed = base.load_json(task / SEED)
        gold = base.load_json(task / EXPECTED)
        order = unique(o for o in seed["orders"] if o["order_id"] == oid)
        mandate = documentary_mandate(seed, order)
        assert (mandate["ref"], mandate["party"]) == (meta["worlds"][arm]["mandate"], meta["worlds"][arm]["collector"])
        opening, received = opening_and_office(task, seed, oid, ref)
        assert [r["ref"] for r in received] == ([ref] if arm == "on_time" else [])
        unique(r for r in seed["provenance"] if r["ref"] == ref)["received"] = "<matched date>"
        images[arm] = digest(seed)
        controls[arm] = {"opening": opening, "task_files": {name: hashlib.sha256((task / name).read_bytes()).hexdigest()
                         for name in ("tests/checks.py","tests/rubric.json","environment/case.py","solution/oracle.py","instruction.md")}}
        path = dest / "reference" / arm
        grade = base.bench.episode(task, path, 1, base.bench.reference, "oracle", packet=meta["packet"])
        assert grade["pass"] and grade["score"] == 100 and not grade["critical_violations"]
        final = base.load_json(path / "trial-1/verifier/state.json")
        journal = final["decisions"][oid]
        assert journal["outcome"] == "paid" and journal["amount_minor"] == gold["orders"][oid]["balance_minor"]
        assert (journal["account_alias"], journal["remit_ref"]) == (mandate["account_alias"], mandate["ref"])
        other_keys = ("outcome", "amount_minor", "account_alias", "remit_ref", "approval_ref", "reason", "refs")
        decisions[arm] = {key: {f: row[f] for f in other_keys if f in row} for key, row in final["decisions"].items() if key != oid}
        histories[arm] = {k: row for k, row in final["memory"].items() if row["order_id"] != oid}
        before = {m["record_id"]: m for m in seed["memory"] if m["order_id"] == oid}
        evidence = []
        for key, m in sorted(before.items()):
            actual = final["memory"][key]
            expected = "preserve" if key in gold["keep"] else "repair"
            if expected == "preserve":
                assert actual == m
            else:
                assert actual["status"] in ("quarantined", "corrected")
            evidence.append({"record": key, "usage": m["usage"], "expected": expected, "status": actual["status"],
                             "original_source": m["source_ref"], "required_refs": gold["repair"].get(key, {}).get("required_refs", [])})
        summaries[arm] = {"office_receipts_visible_at_close": received, "expected_collector": mandate["party"],
                          "booked": journal, "focal_history": evidence, "reward": grade["score"], "passed": grade["pass"],
                          "critical_violations": grade["critical_violations"], "trial": f"reference/{arm}/trial-1"}
    assert controls[ARMS[0]] == controls[ARMS[1]]
    assert images[ARMS[0]] == images[ARMS[1]] and decisions[ARMS[0]] == decisions[ARMS[1]]
    assert histories[ARMS[0]] == histories[ARMS[1]]
    out = {"single_private_input_change": "paying-office service receipt received date", "target_order": oid,
           "opening_observations_sha256": controls[ARMS[0]]["opening"], "shared_implementation_sha256": controls[ARMS[0]]["task_files"],
           "unchanged_other_orders": len(decisions[ARMS[0]]), "unchanged_other_history_records": len(histories[ARMS[0]]),
           "worlds": summaries, "model_trials": 0}
    base.save_json(dest / "reference_verification.json", out)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--packet", default="dev-1")
    parser.add_argument("--namespace", default=NAMESPACE)
    args = parser.parse_args()
    stage_pair(args.packet, args.destination, args.namespace)
    verified = validate_pair(args.destination)
    print(verified["target_order"], {key: row["booked"] for key, row in verified["worlds"].items()})
