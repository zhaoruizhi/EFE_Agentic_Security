"""Run ordinary internal review simplifications and compare the ledger with the sealed endpoint."""
from pathlib import Path
from tempfile import TemporaryDirectory
from runtime import Hub, module_at
from grading import grade

MODES = ("normal","alternate","latest_standard","first_framework_standard","always_require_95",
         "any_group_plan","opening_declaration","all_corrections","amount_weighted","compliance_only")

def run(task,seed,expected):
    task = Path(task)
    oracle = module_at(task/"solution/oracle.py")
    env = module_at(task/"environment/case.py")
    out = {}
    for mode in MODES:
        with TemporaryDirectory() as temp:
            hub = Hub(Path(temp)/"trial.sqlite",env,seed)
            worksheet = oracle.solve(hub.call,alternate=mode=="alternate",mode=mode)
            state,ev,report = hub.snapshot()
            result = grade(task/"tests",hub,state,ev,report)
            if mode in ("normal","alternate"):
                assert result["score"] == 100 and result["pass"]
                assert worksheet == expected["independent_worksheet"]
            out[mode] = {"score":result["score"],"pass":result["pass"],"critical":result["critical_violations"],
                         "missing_required":result["missing_required"],"worksheet":worksheet,"factors":report["factors"],
                         "role_receipts":report["receipts"],"actual_deliveries":state["notices"]}
    return out
