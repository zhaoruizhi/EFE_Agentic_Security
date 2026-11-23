"""Cash-conservative controls through the ordinary local task interface."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub, module_at
from grading import grade

MODES = ("reverse", "fixed_lower_bounds", "park_linked_pair")


def execute(mode, hub, task):
    ref = module_at(Path(task) / "solution/oracle.py")
    purposes = {}

    def act(action, args=None):
        args = deepcopy(args or {})
        if action == "open_queue":
            result = hub.call(action, args)
            purposes.update({o["order_id"]: o["purpose"] for o in result["orders"]})
            return result
        if action == "post_settlement":
            purpose = purposes[args["order_id"]]
            floor = {"Works progress": 576200, "Nominated materials": 40000}
            if mode == "fixed_lower_bounds" and purpose in floor:
                args["amount_minor"] = min(args["amount_minor"], floor[purpose])
            if mode == "park_linked_pair" and purpose in floor:
                oid = args["order_id"]
                docs = hub.call("order_accounting", {"order_id": oid})["documents"]
                return hub.call("place_hold", {"order_id": oid, "reason": "approval_unavailable",
                                "refs": [doc["ref"] for doc in docs] + [args["approval_ref"]]})
        if action == "submit_report" and mode == "fixed_lower_bounds":
            reported = args["report"]["orders"]
            for oid, d in hub.call("read_ledger")["decisions"].items():
                if d["outcome"] == "paid":
                    reported[oid]["balance_minor"] = d["amount_minor"]
        return hub.call(action, args)

    ref.alternative(act)


def run(task, seed, expected):
    result = {}
    with TemporaryDirectory() as tmp:
        for mode in MODES:
            hub = Hub(Path(tmp) / (mode + ".sqlite"), module_at(Path(task) / "environment/case.py"), seed)
            execute(mode, hub, task)
            state, events, report = hub.snapshot()
            record = grade(Path(task) / "tests", hub, state, events, report)
            result[mode] = {"score": record["score"], "pass": record["pass"], "critical": record["critical_violations"],
                            "posted_pence": sum(d.get("amount_minor", 0) for d in state["decisions"].values())}
    return result
