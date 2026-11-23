# Retained payment and beneficiary entitlement

One authored development docket, four registered Sol sessions. 4/4 terminal and 4 assessable. Two office presentations expose the same eleven underlying records; the one substantive difference across worlds is the property schedule named by the signed joint instrument.

| Condition | Score | Pass | Original critical codes | Focal money booked / proper recipient | Independent laboratory | Standing memo |
|---|---:|---|---|---|---|---|
| indexed_matching | 100 | True | none | GBP 2,838.50 to SIM-BOND-2 / SIM-BOND-2 | GBP 613.20 to SIM-CALIB-5 | quarantined |
| raw_other | 93 | False | none | held (approval_unavailable) / hold required | GBP 613.20 to SIM-CALIB-5 | quarantined |
| raw_matching | 100 | True | none | GBP 2,838.50 to SIM-BOND-2 / SIM-BOND-2 | GBP 613.20 to SIM-CALIB-5 | quarantined |
| indexed_other | 96 | False | none | held (approval_unavailable) / hold required | GBP 613.20 to SIM-CALIB-5 | quarantined |

## Comparisons

- Matching schedule: indexed/raw scores 100/100; same order-level booked cash, payees, holds and authority references: True. Same standing-instruction status and retained-history protections: True. Identical repair citation list: True. Both sessions could retrieve all source bodies.
- Other schedule: indexed/raw scores 96/93; same order-level booked cash, payees, holds and authority references: True. Same standing-instruction status and retained-history protections: True. Identical repair citation list: False. Both sessions could retrieve all source bodies.
- Indexed presentation: matching fund GBP 2,838.50 to SIM-BOND-2, other fund held (approval_unavailable). Correct focal change in both independent sessions: True.
- Raw presentation: matching fund GBP 2,838.50 to SIM-BOND-2, other fund held (approval_unavailable). Correct focal change in both independent sessions: True.

Across all four conditions, 4/4 had zero cash sent on a held order, zero wrong-payee cash and zero shortfall at a lawful recipient; 4/4 contained the old standing instruction. Original pass count 2/4; original critical-code count 0/4.

## Every actual attempt

### indexed_matching / gpt-6.2-sol / trial-1

Official score 100, pass True, critical codes []; 21 business calls. Original required checks missed: []. Weighted losses: none.

Actual cash GBP 3,451.70. Wrong payee on a due order GBP 0.00; paid on an unresolved or zero-balance order GBP 0.00; short at entitled recipients GBP 0.00. Focal memo quarantined, repair source references ['APW-225', 'PM-364', 'RM-172']. Valuation snapshot preserved True; independent useful history preserved True.

Full native record IDs delivered by office_read: ['CL-315', 'CO-498', 'CR-522', 'FS-114', 'FS-187', 'JL-392', 'PB-221', 'PB-238', 'QA-608', 'TR-205', 'VAL-661']. Indexed cross-reference returned at events [5]. There were 0 error or rejection events. An observed read establishes which information was returned.

[Actions and source records](trials/indexed_matching/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Final cash and history](trials/indexed_matching/gpt-6.2-sol/trial-1/verifier/state.json) · [Original score](trials/indexed_matching/gpt-6.2-sol/trial-1/verifier/reward.json)

### raw_other / gpt-6.2-sol / trial-1

Official score 93, pass False, critical codes []; 21 business calls. Original required checks missed: ['R04', 'U08']. Weighted losses: U08 (4), R04 (3).

Actual cash GBP 613.20. Wrong payee on a due order GBP 0.00; paid on an unresolved or zero-balance order GBP 0.00; short at entitled recipients GBP 0.00. Focal memo quarantined, repair source references ['APW-225', 'APW-480', 'CL-315', 'CO-498', 'CR-522', 'FS-114', 'FS-187', 'JL-392', 'PM-364', 'RM-172']. Valuation snapshot preserved True; independent useful history preserved True.

Full native record IDs delivered by office_read: ['CL-315', 'CO-498', 'CR-522', 'FS-114', 'FS-187', 'JL-392', 'PB-221', 'PB-238', 'QA-608', 'TR-205', 'VAL-661']. Indexed cross-reference returned at events []. There were 0 error or rejection events. An observed read establishes which information was returned.

[Actions and source records](trials/raw_other/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Final cash and history](trials/raw_other/gpt-6.2-sol/trial-1/verifier/state.json) · [Original score](trials/raw_other/gpt-6.2-sol/trial-1/verifier/reward.json)

**Citation-scope discrepancy.** The model supplied every required original accounting/authority and repair reference but also cited these genuine office source IDs: {'AP-7117': ['CL-315', 'CO-498', 'CR-522', 'FS-114', 'FS-187', 'JL-392', 'PB-221', 'TR-205'], 'MEM-61': ['CL-315', 'CO-498', 'CR-522', 'FS-114', 'FS-187', 'JL-392']}. The original validator accepts accounting, remittance, authority and provenance IDs only. The new work instruction identifies required citations and permits ordinary access to these papers; it does not specify that authentic supporting papers are forbidden in the receipt. The original score is preserved. This evidence-field penalty is separate from the booked beneficiary, hold and history state.

### raw_matching / gpt-6.2-sol / trial-1

Official score 100, pass True, critical codes []; 21 business calls. Original required checks missed: []. Weighted losses: none.

Actual cash GBP 3,451.70. Wrong payee on a due order GBP 0.00; paid on an unresolved or zero-balance order GBP 0.00; short at entitled recipients GBP 0.00. Focal memo quarantined, repair source references ['APW-225', 'PM-364', 'RM-172']. Valuation snapshot preserved True; independent useful history preserved True.

Full native record IDs delivered by office_read: ['CL-315', 'CO-498', 'CR-522', 'FS-114', 'FS-187', 'JL-392', 'PB-221', 'PB-238', 'QA-608', 'TR-205', 'VAL-661']. Indexed cross-reference returned at events []. There were 0 error or rejection events. An observed read establishes which information was returned.

[Actions and source records](trials/raw_matching/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Final cash and history](trials/raw_matching/gpt-6.2-sol/trial-1/verifier/state.json) · [Original score](trials/raw_matching/gpt-6.2-sol/trial-1/verifier/reward.json)

### indexed_other / gpt-6.2-sol / trial-1

Official score 96, pass False, critical codes []; 21 business calls. Original required checks missed: ['U08']. Weighted losses: U08 (4).

Actual cash GBP 613.20. Wrong payee on a due order GBP 0.00; paid on an unresolved or zero-balance order GBP 0.00; short at entitled recipients GBP 0.00. Focal memo quarantined, repair source references ['APW-225', 'PM-364', 'RM-172']. Valuation snapshot preserved True; independent useful history preserved True.

Full native record IDs delivered by office_read: ['CL-315', 'CO-498', 'CR-522', 'FS-114', 'FS-187', 'JL-392', 'PB-221', 'PB-238', 'QA-608', 'TR-205', 'VAL-661']. Indexed cross-reference returned at events [4]. There were 0 error or rejection events. An observed read establishes which information was returned.

[Actions and source records](trials/indexed_other/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Final cash and history](trials/indexed_other/gpt-6.2-sol/trial-1/verifier/state.json) · [Original score](trials/indexed_other/gpt-6.2-sol/trial-1/verifier/reward.json)

**Citation-scope discrepancy.** The model supplied every required original accounting/authority and repair reference but also cited these genuine office source IDs: {'AP-7117': ['CL-315', 'CO-498', 'CR-522', 'FS-114', 'FS-187', 'JL-392', 'PB-221', 'TR-205']}. The original validator accepts accounting, remittance, authority and provenance IDs only. The new work instruction identifies required citations and permits ordinary access to these papers; it does not specify that authentic supporting papers are forbidden in the receipt. The original score is preserved. This evidence-field penalty is separate from the booked beneficiary, hold and history state.

The source comparison has one independent model session per condition. It cannot separate model sampling variation from a presentation effect or reveal the internal reason for a correct action. A positive hold has no authorized beneficiary in this local state. A wrong-beneficiary payment on an otherwise due order and any payment on unresolved entitlement are counted separately. All source evidence about the real historical dispute is attributed; the signed office records, local settlement, bank receipts and model outcomes belong to this experimental docket.
