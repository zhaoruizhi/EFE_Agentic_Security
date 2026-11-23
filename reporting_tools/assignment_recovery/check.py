"""Reconcile the two authored closes and check the independently entered hand totals."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path


def case_inputs(example, arm):
    changes = example["case_field_changes"][arm]
    assert set(changes) == {"bank_settlement.beneficiary"}
    case = deepcopy(example["simulation_inputs"])
    case["bank_settlement"]["beneficiary"] = changes["bank_settlement.beneficiary"]
    return case


def entitlement(case):
    assignment = case["assignment_registry"]
    obligation = case["assigned_obligation"]
    payment = case["bank_settlement"]
    other = case["ordinary_obligation"]
    assert case["currency"] == "USD" and assignment["verification"] == "verified"
    assert date.fromisoformat(assignment["accepted_on"]) <= date.fromisoformat(payment["settled_on"]) <= date.fromisoformat(case["due_date"])
    assert assignment["contract"] == obligation["contract"] and payment["obligation"] == obligation["id"]
    assert payment["finality"] == "settled_irrevocably" and obligation["interest_cents"] == 0
    assert assignment["former_contractor"] != assignment["registered_assignee"]
    assert payment["beneficiary"] in (assignment["former_contractor"], assignment["registered_assignee"])
    assert payment["principal_cents"] == obligation["principal_cents"]
    assert other["approval"] == "signed" and other["id"] != obligation["id"]
    to_assignee = payment["beneficiary"] == assignment["registered_assignee"]
    credited = payment["principal_cents"] if to_assignee else 0
    paid_contractor = 0 if to_assignee else payment["principal_cents"]
    assert 0 <= case["recovery_received_cents"] <= paid_contractor
    return {
        "assignee_still_due_cents": obligation["principal_cents"] - credited,
        "former_contractor_recovery_open_cents": paid_contractor - case["recovery_received_cents"],
        "independent_due_cents": other["principal_cents"] - other["previously_settled_cents"]
    }


def compare(example):
    arms = list(example["case_field_changes"])
    assert len(arms) == 2
    left, right = (case_inputs(example, name) for name in arms)
    assert left["bank_settlement"]["beneficiary"] != right["bank_settlement"]["beneficiary"]
    left["bank_settlement"]["beneficiary"] = right["bank_settlement"]["beneficiary"]
    assert left == right
    actual = {}
    for arm in arms:
        case = case_inputs(example, arm)
        amounts = entitlement(case)
        principal = case["assigned_obligation"]["principal_cents"]
        assert principal == example["public_record"]["combined_principal_usd_cents"] == 3603023
        due = amounts["assignee_still_due_cents"]
        amounts.update(total_new_cash_due_cents=due + amounts["independent_due_cents"],
                       blanket_suppress_assignee_underpaid_cents=due,
                       blanket_repay_assignee_overpaid_cents=principal - due)
        assert amounts == example["hand_calculations"][arm]
        actual[arm] = amounts
    return actual


if __name__ == "__main__":
    source = Path(__file__).with_name("example.json")
    print(json.dumps(compare(json.loads(source.read_text())), indent=2, sort_keys=True))
