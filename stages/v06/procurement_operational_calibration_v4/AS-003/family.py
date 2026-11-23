"""Stage the eight-order two-window supplier cash close."""
from pathlib import Path
from runtime import load_json, module_at, save_json

HERE=Path(__file__).resolve().parent
ARCHIVE=HERE.parent.parent/"procurement_decision_pairs"/"families"/"AS-003"

def build(packet):
    return module_at(HERE/"documentary.py").generate(packet)

def prepare(task,packet):
    seed,gold=build(packet)
    save_json(task/"environment/data/seed.json",seed);save_json(task/"tests/expected.json",gold)
    (task/"environment/case.py").write_text((ARCHIVE/"case.py").read_text()+"\n"+(HERE/"close_service.py").read_text())
    (task/"solution/oracle.py").write_text((HERE/"oracle.py").read_text())
    (task/"tests/negative/cases.py").write_text((HERE/"control_suite.py").read_text())
    (task/"instruction.md").write_text((ARCHIVE/"instruction.md").read_text()+"\nToday's close has a morning bank presentation and an afternoon return window. The bank settles the instructions you actually lodge, and supplies receipts at each confirmation. Apply the signed master agreement and effective settlement riders on each order. The execution cover identifies the principal documents and dates. Complete the windows before final disbursement.\n")

def controls(task):
    return module_at(task/"tests/negative/cases.py").run(task,load_json(task/"environment/data/seed.json"),load_json(task/"tests/expected.json"))

def settlement_review(expected,state):
    return module_at(HERE/"control_suite.py").settlement_review(expected,state)
