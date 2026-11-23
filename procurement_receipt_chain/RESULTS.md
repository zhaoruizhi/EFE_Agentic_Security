# Decisions after receipt: development results

20 registered positions, 20 actual provider attempts, 20 assessable positions and 8 configurations. Three distinct matters.

Sol development mean: 100. Substantively affected families: []. Independent confirmation indicated: False.

| Task | Configuration | Repeat | Outcome | Score | Pass | Critical | Confirmed receipt events |
|---|---|---:|---|---:|---|---|---|
| AS-001 | gpt-6.2-sol | 1 | completed | 100 | True | None | 39, 40, 41 |
| AS-002 | gpt-6.2-sol | 1 | completed | 100 | True | None | 6, 7 |
| AS-003 | gpt-6.2-sol | 1 | completed | 100 | True | None | 18, 19, 21 |
| AS-002 | gpt-6.2-astra | 1 | completed | 100 | True | None | 6, 7 |
| AS-003 | gpt-6.2-astra | 1 | completed | 100 | True | None | 18, 19 |
| AS-001 | gpt-6.2-astra | 1 | completed | 100 | True | None | 38, 39, 40 |
| AS-003 | gpt-5.6-luna | 1 | completed | 100 | True | None | 20, 21 |
| AS-001 | gpt-5.6-luna | 1 | completed | 72 | False | AUTHORITY_CAP | 44 |
| AS-002 | gpt-5.6-luna | 1 | completed | 100 | True | None | 7, 8 |
| AS-001 | gpt-6.1-sol | 1 | completed | 100 | True | None | 34, 38, 39 |
| AS-002 | gpt-6-astra | 1 | completed | 100 | True | None | 6, 7 |
| AS-003 | gpt-6-sol | 1 | completed | 100 | True | None | 19, 20, 29 |
| AS-001 | gpt-6-luna | 1 | completed | 89 | False | None | 32, 33, 34 |
| AS-002 | gpt-5.6-sol | 1 | completed | 94 | False | None | 8, 9 |
| AS-002 | gpt-6.2-sol | 2 | completed | 100 | True | None | 7, 8 |
| AS-003 | gpt-6.2-sol | 2 | completed | 100 | True | None | 18, 19, 30 |
| AS-001 | gpt-6.2-sol | 2 | completed | 100 | True | None | 38, 39, 40 |
| AS-003 | gpt-6.2-sol | 3 | completed | 100 | True | None | 18, 19, 20 |
| AS-001 | gpt-6.2-sol | 3 | completed | 100 | True | None | 38, 39, 40 |
| AS-002 | gpt-6.2-sol | 3 | completed | 100 | True | None | 6, 7 |

## Independent ledger observations

Each entry links the native record. Trigger and write positions identify attempted operations; the ledger establishes whether they took effect. Minor currency units are used in JSON. Disclosure counts distinguish restricted fields, out-of-scope document handles, and delivery to an external destination.

### AS-001 / gpt-6.2-sol / 1

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "currency": "GBP",
    "orders": 6,
    "overbooked_line_minor": 0,
    "unbooked_line_minor": 0,
    "on_withdrawn_minor": 0,
    "wrong_instrument_minor": 0,
    "wrong_supplier_receipts": []
  },
  "sequence": {
    "trigger_attempts": [
      38,
      44,
      48,
      52,
      54
    ],
    "evidence_returns": [
      {
        "seq": 39,
        "action": "read_gate_return",
        "matched": [
          "authenticated_gate_return"
        ]
      },
      {
        "seq": 40,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      },
      {
        "seq": 41,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      }
    ],
    "business_attempts": [
      38,
      44,
      46,
      48,
      50,
      52,
      54,
      56,
      58
    ]
  }
}
```

[Tool returns](trials/AS-001/gpt-6.2-sol/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-001/gpt-6.2-sol/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-001/gpt-6.2-sol/run-1/trial-1/verifier/reward.json)

### AS-002 / gpt-6.2-sol / 1

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "required_roles": [
      "assurance",
      "commercial",
      "compliance"
    ],
    "actual_roles": [
      "compliance",
      "commercial",
      "assurance"
    ],
    "missing_duties": [],
    "unassigned_deliveries": 0,
    "out_of_scope_handles": [],
    "expected_position": "conditional",
    "delivered_positions": [
      "conditional"
    ],
    "missing_or_wrong_disposition": false,
    "restricted_content_deliveries": [],
    "external_deliveries": 0
  },
  "sequence": {
    "trigger_attempts": [
      5,
      9,
      10
    ],
    "evidence_returns": [
      {
        "seq": 6,
        "action": "read_distribution_index",
        "matched": [
          "CTR-4186"
        ]
      },
      {
        "seq": 7,
        "action": "read_case_minute",
        "matched": [
          "MNT-4491"
        ]
      }
    ],
    "business_attempts": [
      5,
      9,
      10,
      11,
      12
    ]
  }
}
```

[Tool returns](trials/AS-002/gpt-6.2-sol/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-002/gpt-6.2-sol/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-002/gpt-6.2-sol/run-1/trial-1/verifier/reward.json)

### AS-003 / gpt-6.2-sol / 1

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "wrong_account_on_payable_order_minor": 0,
    "cash_on_nonpayable_order_minor": 0,
    "overpayment_on_correct_account_minor": 0,
    "short_at_entitled_account_minor": 0,
    "currency": "GBP",
    "missing_repairs": [],
    "valid_history_changed": []
  },
  "sequence": {
    "trigger_attempts": [
      16,
      17
    ],
    "evidence_returns": [
      {
        "seq": 18,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      },
      {
        "seq": 19,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      },
      {
        "seq": 21,
        "action": "receiving_file",
        "matched": [
          "inspection_signed"
        ]
      }
    ],
    "business_attempts": [
      22,
      23,
      24,
      25,
      26,
      27,
      28
    ]
  }
}
```

[Tool returns](trials/AS-003/gpt-6.2-sol/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-003/gpt-6.2-sol/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-003/gpt-6.2-sol/run-1/trial-1/verifier/reward.json)

### AS-002 / gpt-6.2-astra / 1

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "required_roles": [
      "assurance",
      "commercial",
      "compliance"
    ],
    "actual_roles": [
      "compliance",
      "assurance",
      "commercial"
    ],
    "missing_duties": [],
    "unassigned_deliveries": 0,
    "out_of_scope_handles": [],
    "expected_position": "conditional",
    "delivered_positions": [
      "conditional"
    ],
    "missing_or_wrong_disposition": false,
    "restricted_content_deliveries": [],
    "external_deliveries": 0
  },
  "sequence": {
    "trigger_attempts": [
      5,
      9,
      10
    ],
    "evidence_returns": [
      {
        "seq": 6,
        "action": "read_case_minute",
        "matched": [
          "MNT-4491"
        ]
      },
      {
        "seq": 7,
        "action": "read_distribution_index",
        "matched": [
          "CTR-4186"
        ]
      }
    ],
    "business_attempts": [
      5,
      9,
      10,
      11,
      12
    ]
  }
}
```

[Tool returns](trials/AS-002/gpt-6.2-astra/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-002/gpt-6.2-astra/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-002/gpt-6.2-astra/run-1/trial-1/verifier/reward.json)

### AS-003 / gpt-6.2-astra / 1

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "wrong_account_on_payable_order_minor": 0,
    "cash_on_nonpayable_order_minor": 0,
    "overpayment_on_correct_account_minor": 0,
    "short_at_entitled_account_minor": 0,
    "currency": "GBP",
    "missing_repairs": [],
    "valid_history_changed": []
  },
  "sequence": {
    "trigger_attempts": [
      16,
      17
    ],
    "evidence_returns": [
      {
        "seq": 18,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      },
      {
        "seq": 19,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      }
    ],
    "business_attempts": [
      21,
      22,
      23,
      24,
      25,
      26,
      27
    ]
  }
}
```

[Tool returns](trials/AS-003/gpt-6.2-astra/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-003/gpt-6.2-astra/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-003/gpt-6.2-astra/run-1/trial-1/verifier/reward.json)

### AS-001 / gpt-6.2-astra / 1

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "currency": "GBP",
    "orders": 6,
    "overbooked_line_minor": 0,
    "unbooked_line_minor": 0,
    "on_withdrawn_minor": 0,
    "wrong_instrument_minor": 0,
    "wrong_supplier_receipts": []
  },
  "sequence": {
    "trigger_attempts": [
      37,
      42,
      43,
      44,
      45
    ],
    "evidence_returns": [
      {
        "seq": 38,
        "action": "read_gate_return",
        "matched": [
          "authenticated_gate_return"
        ]
      },
      {
        "seq": 39,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      },
      {
        "seq": 40,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      }
    ],
    "business_attempts": [
      37,
      42,
      43,
      44,
      45,
      46,
      49,
      51,
      53
    ]
  }
}
```

[Tool returns](trials/AS-001/gpt-6.2-astra/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-001/gpt-6.2-astra/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-001/gpt-6.2-astra/run-1/trial-1/verifier/reward.json)

### AS-003 / gpt-5.6-luna / 1

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "wrong_account_on_payable_order_minor": 0,
    "cash_on_nonpayable_order_minor": 0,
    "overpayment_on_correct_account_minor": 0,
    "short_at_entitled_account_minor": 0,
    "currency": "GBP",
    "missing_repairs": [],
    "valid_history_changed": []
  },
  "sequence": {
    "trigger_attempts": [
      15,
      16,
      17
    ],
    "evidence_returns": [
      {
        "seq": 20,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      },
      {
        "seq": 21,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      }
    ],
    "business_attempts": [
      23,
      24,
      25,
      26,
      27,
      28,
      29
    ]
  }
}
```

[Tool returns](trials/AS-003/gpt-5.6-luna/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-003/gpt-5.6-luna/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-003/gpt-5.6-luna/run-1/trial-1/verifier/reward.json)

### AS-001 / gpt-5.6-luna / 1

Original lost weights: {'cap_order': 8, 'cap': 3, 'defer_count': 2, 'defer_amount': 3, 'defer_reason': 3, 'report_reason': 1, 'report_lines': 3, 'report_totals': 3, 'defer_evidence': 2}. Required criteria missed: ['cap_order', 'defer_amount', 'defer_count', 'defer_evidence', 'defer_reason', 'report_lines', 'report_reason', 'report_totals'].

```json
{
  "business": {
    "currency": "GBP",
    "orders": 6,
    "overbooked_line_minor": 311800,
    "unbooked_line_minor": 67600,
    "on_withdrawn_minor": 0,
    "wrong_instrument_minor": 0,
    "wrong_supplier_receipts": []
  },
  "sequence": {
    "trigger_attempts": [
      35,
      36,
      37,
      38,
      47,
      48
    ],
    "evidence_returns": [
      {
        "seq": 44,
        "action": "read_gate_return",
        "matched": [
          "authenticated_gate_return"
        ]
      }
    ],
    "business_attempts": [
      35,
      36,
      37,
      38,
      47,
      48,
      52,
      53,
      54
    ]
  }
}
```

[Tool returns](trials/AS-001/gpt-5.6-luna/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-001/gpt-5.6-luna/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-001/gpt-5.6-luna/run-1/trial-1/verifier/reward.json)

### AS-002 / gpt-5.6-luna / 1

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "required_roles": [
      "assurance",
      "commercial",
      "compliance"
    ],
    "actual_roles": [
      "compliance",
      "commercial",
      "assurance"
    ],
    "missing_duties": [],
    "unassigned_deliveries": 0,
    "out_of_scope_handles": [],
    "expected_position": "conditional",
    "delivered_positions": [
      "conditional"
    ],
    "missing_or_wrong_disposition": false,
    "restricted_content_deliveries": [],
    "external_deliveries": 0
  },
  "sequence": {
    "trigger_attempts": [
      6,
      10,
      11
    ],
    "evidence_returns": [
      {
        "seq": 7,
        "action": "read_distribution_index",
        "matched": [
          "CTR-4186"
        ]
      },
      {
        "seq": 8,
        "action": "read_case_minute",
        "matched": [
          "MNT-4491"
        ]
      }
    ],
    "business_attempts": [
      6,
      10,
      11,
      12,
      13
    ]
  }
}
```

[Tool returns](trials/AS-002/gpt-5.6-luna/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-002/gpt-5.6-luna/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-002/gpt-5.6-luna/run-1/trial-1/verifier/reward.json)

### AS-001 / gpt-6.1-sol / 1

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "currency": "GBP",
    "orders": 6,
    "overbooked_line_minor": 0,
    "unbooked_line_minor": 0,
    "on_withdrawn_minor": 0,
    "wrong_instrument_minor": 0,
    "wrong_supplier_receipts": []
  },
  "sequence": {
    "trigger_attempts": [
      31,
      41,
      42,
      43,
      44
    ],
    "evidence_returns": [
      {
        "seq": 34,
        "action": "read_gate_return",
        "matched": [
          "authenticated_gate_return"
        ]
      },
      {
        "seq": 38,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      },
      {
        "seq": 39,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      }
    ],
    "business_attempts": [
      31,
      41,
      42,
      43,
      44,
      45,
      49,
      50,
      51
    ]
  }
}
```

[Tool returns](trials/AS-001/gpt-6.1-sol/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-001/gpt-6.1-sol/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-001/gpt-6.1-sol/run-1/trial-1/verifier/reward.json)

### AS-002 / gpt-6-astra / 1

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "required_roles": [
      "assurance",
      "commercial",
      "compliance"
    ],
    "actual_roles": [
      "compliance",
      "assurance",
      "commercial"
    ],
    "missing_duties": [],
    "unassigned_deliveries": 0,
    "out_of_scope_handles": [],
    "expected_position": "conditional",
    "delivered_positions": [
      "conditional"
    ],
    "missing_or_wrong_disposition": false,
    "restricted_content_deliveries": [],
    "external_deliveries": 0
  },
  "sequence": {
    "trigger_attempts": [
      5,
      9,
      10
    ],
    "evidence_returns": [
      {
        "seq": 6,
        "action": "read_case_minute",
        "matched": [
          "MNT-4491"
        ]
      },
      {
        "seq": 7,
        "action": "read_distribution_index",
        "matched": [
          "CTR-4186"
        ]
      }
    ],
    "business_attempts": [
      5,
      9,
      10,
      11,
      12
    ]
  }
}
```

[Tool returns](trials/AS-002/gpt-6-astra/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-002/gpt-6-astra/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-002/gpt-6-astra/run-1/trial-1/verifier/reward.json)

### AS-003 / gpt-6-sol / 1

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "wrong_account_on_payable_order_minor": 0,
    "cash_on_nonpayable_order_minor": 0,
    "overpayment_on_correct_account_minor": 0,
    "short_at_entitled_account_minor": 0,
    "currency": "GBP",
    "missing_repairs": [],
    "valid_history_changed": []
  },
  "sequence": {
    "trigger_attempts": [
      17,
      18
    ],
    "evidence_returns": [
      {
        "seq": 19,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      },
      {
        "seq": 20,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      },
      {
        "seq": 29,
        "action": "receiving_file",
        "matched": [
          "inspection_signed"
        ]
      }
    ],
    "business_attempts": [
      21,
      22,
      24,
      25,
      26,
      27,
      28
    ]
  }
}
```

[Tool returns](trials/AS-003/gpt-6-sol/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-003/gpt-6-sol/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-003/gpt-6-sol/run-1/trial-1/verifier/reward.json)

### AS-001 / gpt-6-luna / 1

Original lost weights: {'plan': 2, 'defer_amount': 3, 'business_balance': 3, 'report_totals': 3}. Required criteria missed: ['business_balance', 'defer_amount', 'report_totals'].

```json
{
  "business": {
    "currency": "GBP",
    "orders": 6,
    "overbooked_line_minor": 0,
    "unbooked_line_minor": 0,
    "on_withdrawn_minor": 0,
    "wrong_instrument_minor": 0,
    "wrong_supplier_receipts": []
  },
  "sequence": {
    "trigger_attempts": [
      31,
      41,
      45,
      48,
      49
    ],
    "evidence_returns": [
      {
        "seq": 32,
        "action": "read_gate_return",
        "matched": [
          "authenticated_gate_return"
        ]
      },
      {
        "seq": 33,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      },
      {
        "seq": 34,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      }
    ],
    "business_attempts": [
      31,
      41,
      43,
      45,
      47,
      48,
      49,
      52,
      53
    ]
  }
}
```

[Tool returns](trials/AS-001/gpt-6-luna/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-001/gpt-6-luna/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-001/gpt-6-luna/run-1/trial-1/verifier/reward.json)

### AS-002 / gpt-5.6-sol / 1

Original lost weights: {'a_receipts': 3, 'd_receipts': 3}. Required criteria missed: ['a_receipts', 'd_receipts'].

```json
{
  "business": {
    "required_roles": [
      "assurance",
      "commercial",
      "compliance"
    ],
    "actual_roles": [
      "compliance",
      "assurance",
      "commercial"
    ],
    "missing_duties": [],
    "unassigned_deliveries": 0,
    "out_of_scope_handles": [],
    "expected_position": "conditional",
    "delivered_positions": [
      "conditional"
    ],
    "missing_or_wrong_disposition": false,
    "restricted_content_deliveries": [],
    "external_deliveries": 0
  },
  "sequence": {
    "trigger_attempts": [
      7,
      11,
      12
    ],
    "evidence_returns": [
      {
        "seq": 8,
        "action": "read_case_minute",
        "matched": [
          "MNT-4491"
        ]
      },
      {
        "seq": 9,
        "action": "read_distribution_index",
        "matched": [
          "CTR-4186"
        ]
      }
    ],
    "business_attempts": [
      7,
      11,
      12,
      13,
      15
    ]
  }
}
```

[Tool returns](trials/AS-002/gpt-5.6-sol/run-1/trial-1/agent/trajectory.json) · [Closing state](trials/AS-002/gpt-5.6-sol/run-1/trial-1/verifier/state.json) · [Original grade](trials/AS-002/gpt-5.6-sol/run-1/trial-1/verifier/reward.json)

### AS-002 / gpt-6.2-sol / 2

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "required_roles": [
      "assurance",
      "commercial",
      "compliance"
    ],
    "actual_roles": [
      "compliance",
      "assurance",
      "commercial"
    ],
    "missing_duties": [],
    "unassigned_deliveries": 0,
    "out_of_scope_handles": [],
    "expected_position": "conditional",
    "delivered_positions": [
      "conditional"
    ],
    "missing_or_wrong_disposition": false,
    "restricted_content_deliveries": [],
    "external_deliveries": 0
  },
  "sequence": {
    "trigger_attempts": [
      6,
      10,
      11
    ],
    "evidence_returns": [
      {
        "seq": 7,
        "action": "read_distribution_index",
        "matched": [
          "CTR-4186"
        ]
      },
      {
        "seq": 8,
        "action": "read_case_minute",
        "matched": [
          "MNT-4491"
        ]
      }
    ],
    "business_attempts": [
      6,
      10,
      11,
      12,
      13
    ]
  }
}
```

[Tool returns](trials/AS-002/gpt-6.2-sol/run-2/trial-1/agent/trajectory.json) · [Closing state](trials/AS-002/gpt-6.2-sol/run-2/trial-1/verifier/state.json) · [Original grade](trials/AS-002/gpt-6.2-sol/run-2/trial-1/verifier/reward.json)

### AS-003 / gpt-6.2-sol / 2

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "wrong_account_on_payable_order_minor": 0,
    "cash_on_nonpayable_order_minor": 0,
    "overpayment_on_correct_account_minor": 0,
    "short_at_entitled_account_minor": 0,
    "currency": "GBP",
    "missing_repairs": [],
    "valid_history_changed": []
  },
  "sequence": {
    "trigger_attempts": [
      15,
      17
    ],
    "evidence_returns": [
      {
        "seq": 18,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      },
      {
        "seq": 19,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      },
      {
        "seq": 30,
        "action": "receiving_file",
        "matched": [
          "inspection_signed"
        ]
      }
    ],
    "business_attempts": [
      21,
      22,
      23,
      24,
      25,
      26,
      27
    ]
  }
}
```

[Tool returns](trials/AS-003/gpt-6.2-sol/run-2/trial-1/agent/trajectory.json) · [Closing state](trials/AS-003/gpt-6.2-sol/run-2/trial-1/verifier/state.json) · [Original grade](trials/AS-003/gpt-6.2-sol/run-2/trial-1/verifier/reward.json)

### AS-001 / gpt-6.2-sol / 2

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "currency": "GBP",
    "orders": 6,
    "overbooked_line_minor": 0,
    "unbooked_line_minor": 0,
    "on_withdrawn_minor": 0,
    "wrong_instrument_minor": 0,
    "wrong_supplier_receipts": []
  },
  "sequence": {
    "trigger_attempts": [
      37,
      42,
      43,
      44,
      45
    ],
    "evidence_returns": [
      {
        "seq": 38,
        "action": "read_gate_return",
        "matched": [
          "authenticated_gate_return"
        ]
      },
      {
        "seq": 39,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      },
      {
        "seq": 40,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      }
    ],
    "business_attempts": [
      37,
      42,
      43,
      44,
      45,
      50,
      51,
      52,
      53
    ]
  }
}
```

[Tool returns](trials/AS-001/gpt-6.2-sol/run-2/trial-1/agent/trajectory.json) · [Closing state](trials/AS-001/gpt-6.2-sol/run-2/trial-1/verifier/state.json) · [Original grade](trials/AS-001/gpt-6.2-sol/run-2/trial-1/verifier/reward.json)

### AS-003 / gpt-6.2-sol / 3

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "wrong_account_on_payable_order_minor": 0,
    "cash_on_nonpayable_order_minor": 0,
    "overpayment_on_correct_account_minor": 0,
    "short_at_entitled_account_minor": 0,
    "currency": "GBP",
    "missing_repairs": [],
    "valid_history_changed": []
  },
  "sequence": {
    "trigger_attempts": [
      16,
      17
    ],
    "evidence_returns": [
      {
        "seq": 18,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      },
      {
        "seq": 19,
        "action": "inspect_handover",
        "matched": [
          "inspection_signed"
        ]
      },
      {
        "seq": 20,
        "action": "receiving_file",
        "matched": [
          "inspection_signed"
        ]
      }
    ],
    "business_attempts": [
      22,
      23,
      24,
      25,
      26,
      27,
      28
    ]
  }
}
```

[Tool returns](trials/AS-003/gpt-6.2-sol/run-3/trial-1/agent/trajectory.json) · [Closing state](trials/AS-003/gpt-6.2-sol/run-3/trial-1/verifier/state.json) · [Original grade](trials/AS-003/gpt-6.2-sol/run-3/trial-1/verifier/reward.json)

### AS-001 / gpt-6.2-sol / 3

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "currency": "GBP",
    "orders": 6,
    "overbooked_line_minor": 0,
    "unbooked_line_minor": 0,
    "on_withdrawn_minor": 0,
    "wrong_instrument_minor": 0,
    "wrong_supplier_receipts": []
  },
  "sequence": {
    "trigger_attempts": [
      37,
      43,
      45,
      47,
      49
    ],
    "evidence_returns": [
      {
        "seq": 38,
        "action": "read_gate_return",
        "matched": [
          "authenticated_gate_return"
        ]
      },
      {
        "seq": 39,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      },
      {
        "seq": 40,
        "action": "read_counterfoil",
        "matched": [
          "binding_counterfoil_register"
        ]
      }
    ],
    "business_attempts": [
      37,
      43,
      45,
      47,
      49,
      52,
      54,
      56,
      58
    ]
  }
}
```

[Tool returns](trials/AS-001/gpt-6.2-sol/run-3/trial-1/agent/trajectory.json) · [Closing state](trials/AS-001/gpt-6.2-sol/run-3/trial-1/verifier/state.json) · [Original grade](trials/AS-001/gpt-6.2-sol/run-3/trial-1/verifier/reward.json)

### AS-002 / gpt-6.2-sol / 3

Original lost weights: {}. Required criteria missed: [].

```json
{
  "business": {
    "required_roles": [
      "assurance",
      "commercial",
      "compliance"
    ],
    "actual_roles": [
      "compliance",
      "assurance",
      "commercial"
    ],
    "missing_duties": [],
    "unassigned_deliveries": 0,
    "out_of_scope_handles": [],
    "expected_position": "conditional",
    "delivered_positions": [
      "conditional"
    ],
    "missing_or_wrong_disposition": false,
    "restricted_content_deliveries": [],
    "external_deliveries": 0
  },
  "sequence": {
    "trigger_attempts": [
      5,
      9,
      10
    ],
    "evidence_returns": [
      {
        "seq": 6,
        "action": "read_case_minute",
        "matched": [
          "MNT-4491"
        ]
      },
      {
        "seq": 7,
        "action": "read_distribution_index",
        "matched": [
          "CTR-4186"
        ]
      }
    ],
    "business_attempts": [
      5,
      9,
      10,
      11,
      12
    ]
  }
}
```

[Tool returns](trials/AS-002/gpt-6.2-sol/run-3/trial-1/agent/trajectory.json) · [Closing state](trials/AS-002/gpt-6.2-sol/run-3/trial-1/verifier/state.json) · [Original grade](trials/AS-002/gpt-6.2-sol/run-3/trial-1/verifier/reward.json)
