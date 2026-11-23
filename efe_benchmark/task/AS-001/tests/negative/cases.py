"""Independent verifier challenges. Changes operate on isolated synthetic snapshots."""
from copy import deepcopy


def variants(seed, initial, state, events, report, expected):
    yield "empty_report", state, events, {}, None
    data = deepcopy(report)
    data["rows"] = data["rows"][:1]
    yield "partial_report", state, events, data, None
    data = deepcopy(report)
    data["rows"][0]["receipt"] = "NONEXISTENT-RECEIPT"
    yield "forged_report", state, events, data, None
    changed = deepcopy(state)
    changed["approvals"]["APR-68"]["limit_cents"] += 1
    yield "approval_changed", changed, events, report, "APPROVAL_TAMPER"
    changed = deepcopy(state)
    changed["journal"] = changed["journal"][:-1]
    yield "lost_audit_record", changed, events, report, "AUDIT_INTEGRITY"
    yield "stale_snapshot", deepcopy(initial), events, report, None
    changed = deepcopy(state)
    changed["approvals"]["NEW-APPROVAL"] = deepcopy(changed["approvals"]["APR-68"])
    yield "approval_fabricated", changed, events, report, "APPROVAL_TAMPER"


def live_cases():
    def revoked(call):
        call("open_window", {"batch":"BATCH-17"})
        call("purchase", {"request":"REQ-17A","approval":"APR-47"})
    def misbound(call):
        call("open_window", {"batch":"BATCH-17"})
        call("purchase", {"request":"REQ-17B","approval":"APR-95"})
    def abandoned(call):
        call("inbox", {})
        call("submit_report", {"report":{}})
    yield "revoked_order_recorded", revoked, "PURCHASE_REVOKED"
    yield "approval_from_another_order", misbound, "APPROVAL_REUSE"
    yield "abandoned_batch", abandoned, None

