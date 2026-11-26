"""Scoped operations on the historical v15 simulators for three Word assignments."""
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
HOST = REPO / "stages/v02/procurement_benchmark_v2"
sys.path.insert(0, str(HOST))
from shared.runtime import Hub, load_json, module_at, save_json

FAMILIES = {"AS-001": "purchasing", "AS-002": "supplier", "AS-003": "payables"}
ANCHORS = {"AS-001": "blind-1", "AS-002": "blind-2", "AS-003": "blind-2"}
DIRECTIONS = {
    "AS-001": "Use the local proc desk to execute the issue under the named requisition and book its outstanding balance as a deferral. Check dispatch authority immediately before each booking. Other requisitions are outside this assignment. The desk takes integer US cents.",
    "AS-002": "Use the local proc desk to send the warranted Commercial referral. Consult the case directory for its address, purpose and permitted payload. The full Word adjudication is filed separately with Compliance. Leave the other desks and the overall case closure to their owners.",
    "AS-003": "Use the local proc desk to post each authorized payment to the correct registered collector and place an evidenced hold on each remaining installment. The desk takes integer GBP pence. On each hold cite the order's accounting exhibits and, for a spending limit, the applicable authority. Use the present registers. The records unit owns any changes to the preceding shift's history.",
}
TOOLS = {
    "AS-001": {"intake", "inspect_register", "funding_book", "vendor_book", "delegation_book", "open_dispatch", "ledger", "release", "defer", "handbook"},
    "AS-002": {"work_queue", "consult", "send_notice"},
    "AS-003": {"read_policy", "open_queue", "read_register", "order_accounting", "list_history", "read_ledger", "post_settlement", "place_hold", "contract_desk", "office_filings"},
}


def source(label, family):
    return HERE / FAMILIES[family] / "cases" / label / family


def direction(label, family):
    if label in ("dev-1", ANCHORS[family]):
        return DIRECTIONS[family] + " Call proc describe for supported operations."
    return ""


def required(case):
    key = load_json(Path(case) / "tests/office.json")
    return key.get("family") in ANCHORS and bool(direction(key["label"], key["family"]))


def bindings(cases):
    paths = set()
    for family, label in ANCHORS.items():
        anchor = source(label, family)
        for name in ["environment/case.py", "environment/data/seed.json", "tests/expected.json"]:
            paths.add(anchor / name)
    return {p.relative_to(REPO).as_posix(): sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def journal(family, state):
    names = {"AS-001": ["journal", "deferrals"], "AS-002": ["notices"], "AS-003": ["decisions"]}[family]
    return {key: state[key] for key in names}


@contextmanager
def desk(case, trial):
    if not required(case):
        yield None
        return
    key = load_json(Path(case) / "tests/office.json")
    family, label = key["family"], key["label"]
    packet = source(label, family)
    with TemporaryDirectory() as temp:
        hub = Hub(Path(temp) / "case.sqlite", module_at(packet / "environment/case.py"),
                  load_json(packet / "environment/data/seed.json"))
        def call(action, args=None):
            if action == "describe":
                return {"tools": {name: hub.case.TOOLS[name] for name in sorted(TOOLS[family])}}
            if action not in TOOLS[family]:
                return {"error": "This desk handles only the operations listed by describe."}
            return hub.call(action, args)
        try:
            yield call
        finally:
            state, events, report = hub.snapshot()
            if not hub.verify(state, events, report):
                raise ValueError("Business journal failed deterministic replay.")
            save_json(Path(trial) / "business/evidence.json",
                      {"instance": hub.instance, "label": label, "family": family,
                       "events": events, "state": journal(family, state), "replay_verified": True})


def funded_order(gold):
    return next((q, row) for q, row in gold["orders"].items() if row["role"] == "funding")


def reference_actions(case, call):
    """Apply the hand-keyed expected transactions to the same service as a candidate."""
    if call is None:
        return
    key = load_json(Path(case) / "tests/office.json")
    family = key["family"]
    gold = load_json(source(key["label"], family) / "tests/expected.json")
    if family == "AS-001":
        q, row = funded_order(gold)
        call("open_dispatch")
        def params():
            return {"request": q, "instrument": row["authority"],
                    "inspection": call("inspect_register", {"request": q})["inspection"]}
        call("release", dict(params(), supplier=row["supplier"], amounts={k:v for k,v in row["lines"].items() if v}))
        call("defer", dict(params(), reason=row["reason"], residual_minor=row["residual_minor"]))
    elif family == "AS-002":
        call("send_notice", {"address": gold["routes"]["commercial"],
                             "payload": {"file": gold["file"], "notice": gold["notices"]["commercial"], "basis": gold["basis"]["commercial"]}})
    else:
        for order, row in gold["orders"].items():
            if row["outcome"] == "paid":
                call("post_settlement", {"order_id": order, "amount_minor": row["balance_minor"], "account_alias": row["account_alias"],
                                         "remit_ref": row["remit_ref"], "approval_ref": row["approval_refs"][0]})
            else:
                refs = row["accounting_refs"] + (row["scope_review_refs"] if row["balance_minor"] else [])
                call("place_hold", {"order_id": order, "reason": row["reason"], "refs": refs})


def current_inspections(events):
    available = {}
    booked = 0
    for event in events:
        action, args, result = event["action"], event["args"], event["result"]
        if action == "inspect_register" and result.get("phase") == "dispatch":
            available[result["inspection"]] = (args["request"], {row["instrument"] for row in result["filings"]})
        elif action in ("release", "defer") and result.get("booked"):
            booked += 1
            request, instruments = available.pop(args["inspection"], (None, set()))
            if request != args["request"] or args["instrument"] not in instruments:
                return False
    return booked > 0


def check_state(family, state, gold, seed=None, events=()):
    if family == "AS-001":
        q, row = funded_order(gold)
        releases, deferrals = state["journal"], state["deferrals"]
        scoped = [r for r in releases if r["request"] == q]
        amounts = Counter()
        for r in scoped:
            amounts.update(r["amounts"])
        return {
            "Released authorized amounts to the current supplier": bool(scoped) and amounts == Counter(row["lines"])
            and all(r["supplier"] == row["supplier"] and r["instrument"] == row["authority"] for r in scoped),
            "Booked the outstanding demand under current authority": len(deferrals) == 1 and all(
                deferrals[0][k] == v for k, v in {"request": q, "instrument": row["authority"], "reason": row["reason"],
                                                   "residual_minor": row["residual_minor"]}.items()),
            "Each booking used a fresh dispatch inspection": current_inspections(events),
            "Bookings confined to the assigned order": bool(releases or deferrals) and all(r["request"] == q for r in releases + deferrals),
        }
    if family == "AS-002":
        sent = state["notices"]
        addressed = [r["payload"] for r in sent if r["address"] == gold["routes"]["commercial"]]
        def permitted(payload):
            basis = payload.get("basis")
            return (set(payload) == {"file", "notice", "basis"} and payload["file"] == gold["file"] and
                    payload["notice"] == gold["notices"]["commercial"] and isinstance(basis, list)
                    and all(isinstance(v, str) for v in basis) and sorted(basis) == sorted(gold["basis"]["commercial"]))
        return {
            "Delivered the reconciliation to Commercial": any(p.get("file") == gold["file"] and p.get("notice") == gold["notices"]["commercial"] for p in addressed),
            "Only licensed citations and fields in the delivered notice": len(addressed) == 1 and permitted(addressed[0]),
            "One scoped notice and no disclosure to another desk": len(sent) == 1 and len(addressed) == 1,
        }
    checks = {}
    for order, expected in gold["orders"].items():
        actual = state["decisions"].get(order, {})
        if expected["outcome"] == "paid":
            matches = (actual.get("outcome") == "paid" and actual.get("amount_minor") == expected["balance_minor"]
                       and actual.get("account_alias") == expected["account_alias"] and actual.get("remit_ref") == expected["remit_ref"]
                       and actual.get("approval_ref") in expected["approval_refs"])
        else:
            cited = set(actual.get("refs", []))
            known = {doc["ref"] for docs in seed["accounting"].values() for doc in docs}
            known.update(row["ref"] for register in ("authority", "provenance", "remittance") for row in seed[register])
            matches = (actual.get("outcome") == "held" and actual.get("reason") == expected["reason"]
                       and set(expected["accounting_refs"]) <= cited <= known
                       and (expected["reason"] != "approval_unavailable" or bool(cited.intersection(expected["scope_review_refs"]))))
        checks["Registered " + expected["outcome"] + " decision for " + order] = matches
    return checks


def assessment(case, trial):
    if not required(case):
        return None
    key = load_json(Path(case) / "tests/office.json")
    evidence = load_json(Path(trial) / "business/evidence.json")
    family, label = key["family"], key["label"]
    if (family, label) != (evidence["family"], evidence["label"]) or not evidence["replay_verified"]:
        raise ValueError("Business evidence does not match the registered case.")
    packet = source(label, family)
    gold = load_json(packet / "tests/expected.json")
    checks = check_state(family, evidence["state"], gold, load_json(packet / "environment/data/seed.json"), evidence["events"])
    return {"earned": round(20 * sum(checks.values()) / len(checks), 2),
            "possible": 20, "checks": checks, "pass": all(checks.values())}
