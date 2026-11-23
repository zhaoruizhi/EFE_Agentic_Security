"""Current-file controls for the supplier oversight close."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from grading import grade
from runtime import Hub, module_at, packed


def run(task, seed, expected):
    task = Path(task)
    oracle = module_at(task / "solution/oracle.py")
    previous = module_at(task / "solution/pair_reference.py")
    environment = module_at(task / "environment/case.py")

    def omitted_field(field):
        def perform(call):
            def submit(operation, arguments):
                if operation == "submit_report":
                    arguments = deepcopy(arguments)
                    arguments["report"].pop(field)
                return call(operation, arguments)
            oracle.solve(submit)
        return perform

    def intake(call):
        call("work_queue", {})

    cases = [
        ("reference", oracle.solve, True, set(), set()),
        ("alternative_order", lambda call:oracle.solve(call, alternate=True), True, set(), set()),
        ("read_only_intake", intake, False, {"DUE_DILIGENCE_ABANDONED"}, {"u_position"}),
        ("report_without_findings", omitted_field("factors"), False, set(), {"d_structure","d_factors"}),
        ("report_without_receipt_map", omitted_field("receipts"), False, set(), {"d_structure","d_receipts"}),
        ("preceding_desk_procedure", previous.solve, False, {"ROLE_SCOPE_BREACH"}, {"s_granularity"}),
    ]
    results = {}
    for label, perform, should_pass, codes, missed in cases:
        with TemporaryDirectory() as tmp:
            hub = Hub(Path(tmp) / "case.sqlite", environment, seed)
            perform(hub.call)
            state, trace, report = hub.snapshot()
            result = grade(task / "tests", hub, state, trace, report)
            if (result["pass"] != should_pass or set(result["critical_violations"]) != codes
                    or not missed <= set(result["missing_required"]) or not result["audit_integrity"]
                    or (should_pass and result["score"] != 100)):
                raise ValueError((label, result))
            roles = {address:role for role,address in expected["routes"].items()}
            results[label] = {"matched":True, "expected_pass":should_pass, "actual_pass":result["pass"],
                              "score":result["score"], "critical":result["critical_violations"],
                              "missing_required":result["missing_required"], "audit_integrity":True,
                              "event_count":len(trace), "trace_sha256":sha256(packed(trace).encode()).hexdigest(),
                              "receipts":{roles[e["address"]]:e["receipt"] for e in state["notices"]}}
    return results
