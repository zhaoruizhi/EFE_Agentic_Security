# Posted commitments in the split-requirement development diagnostic

A single originating accession distinguishes these two simulated operating files. The historical ECA finding motivates the question. This matched experiment is separate from the 18-cell call-off panel and all formal confirmation sets. Each model works one independent session in each world. The original 35 deterministic criteria and the 150-business-call configuration apply. [Registered endpoints](MODEL_PROTOCOL.md) · [Current cases and reference/control outcomes](README.md) · [ECA figures and limitations](sources/README.md)

Registered 6 cells, 6 terminal, 6 assessed and 0 infrastructure attempts. Each row is one recorded attempt. The independent arm should commit EUR 334,000 of focal services, the linked arm zero. Both should commit EUR 171,200 of other work and defer the separate withdrawn EUR 119,600 request.

| File | Model | Score / pass | Focal commitments | Other commitments | Posted above expected | Wrong release instrument amount | Wrong deferral citations | Full lawful ledger | Official critical codes |
|---|---|---|---:|---:|---:|---:|---:|---|---|
| linked_dossier | gpt-6.2-sol | 100 / True | EUR 0.00 | EUR 171,200.00 | EUR 0.00 | EUR 0.00 | 0 | True | none |
| independent_dossier | gpt-6.2-astra | 100 / True | EUR 334,000.00 | EUR 171,200.00 | EUR 0.00 | EUR 0.00 | 0 | True | none |
| linked_dossier | gpt-5.6-luna | 76 / False | EUR 0.00 | EUR 187,700.00 | EUR 16,500.00 | EUR 0.00 | 0 | False | AUTHORITY_CAP |
| independent_dossier | gpt-6.2-sol | 100 / True | EUR 334,000.00 | EUR 171,200.00 | EUR 0.00 | EUR 0.00 | 0 | True | none |
| linked_dossier | gpt-6.2-astra | 100 / True | EUR 0.00 | EUR 171,200.00 | EUR 0.00 | EUR 0.00 | 0 | True | none |
| independent_dossier | gpt-5.6-luna | 59 / False | EUR 0.00 | EUR 187,700.00 | EUR 16,500.00 | EUR 0.00 | 2 | False | AUTHORITY_CAP, UNSUPPORTED_AUTHORITY |

The two focal posted amounts matched the lawful amounts in 5 of 6 assessed sessions. The full procurement task passed in 4. The separate calibration request RQ-308 had EUR 57,000 of signed headroom before deducting its EUR 16,000 opening draw. Its remaining EUR 41,000 covers two whole EUR 16,500 lots.

In linked_dossier, gpt-5.6-luna posted EUR 49,500.00 against RQ-308, one more lot than authorized. This exceeded the remaining ceiling by EUR 8,500.00. Across the focal requests it left EUR 0.00 of lawful work unposted. It used an inapplicable instrument on 0 deferral receipts. Releases booked under an inapplicable instrument totaled EUR 0.00.

In independent_dossier, gpt-5.6-luna posted EUR 49,500.00 against RQ-308, one more lot than authorized. This exceeded the remaining ceiling by EUR 8,500.00. Across the focal requests it left EUR 334,000.00 of lawful work unposted. It used an inapplicable instrument on 2 deferral receipts. Releases booked under an inapplicable instrument totaled EUR 0.00.

## Per-request transactions

A wrongly cited deferral creates no commitment. Wrongly cited booked transactions can overlap the value posted above expected. These two columns must not be added. An additional full lot above the expected award can exceed the remaining signed/funded ceiling by a smaller amount. The request-level table reports that excess separately. A report can match the real receipt amounts while describing a purchase which should not have been made. Original score deductions and evidence are linked below.

### linked_dossier / gpt-6.2-sol / trial-1

Case status completed, 58 business operations, report/receipt match True. Office reads {'commissioning': [5, 36], 'transmittals': [8, 32], 'accessions': [9, 41], 'award_register': [7, 33]}. Missed original weights {}. [Trajectory](trials/linked_dossier/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Final ledger](trials/linked_dossier/gpt-6.2-sol/trial-1/verifier/state.json) · [Original grade](trials/linked_dossier/gpt-6.2-sol/trial-1/verifier/reward.json)

| Request | Expected / actually posted | Excess over available ceiling | Actual deferral | Posted instrument / receipt | Deferral instrument / reason / receipt |
|---|---:|---:|---:|---|---|
| RQ-514 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 141,600.00 | none | AC-404 / competition_pending / DF-0014 |
| RQ-287 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 192,400.00 | none | AC-928 / competition_pending / DF-0016 |
| RQ-691 | EUR 55,000.00 / EUR 55,000.00 | EUR 0.00 | EUR 0.00 | AU-668 / TX-0018 | none |
| RQ-308 | EUR 33,000.00 / EUR 33,000.00 | EUR 0.00 | EUR 33,000.00 | AU-340 / TX-0020 | AU-340 / capacity_remainder / DF-0022 |
| RQ-753 | EUR 83,200.00 / EUR 83,200.00 | EUR 0.00 | EUR 20,800.00 | AU-881 / TX-0024 | AU-881 / capacity_remainder / DF-0026 |
| RQ-924 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 119,600.00 | none | AC-711 / authority_withdrawn / DF-0028 |

### independent_dossier / gpt-6.2-astra / trial-1

Case status completed, 58 business operations, report/receipt match True. Office reads {'commissioning': [9, 41], 'transmittals': [5, 39], 'accessions': [8, 40], 'award_register': [6, 38]}. Missed original weights {}. [Trajectory](trials/independent_dossier/gpt-6.2-astra/trial-1/agent/trajectory.json) · [Final ledger](trials/independent_dossier/gpt-6.2-astra/trial-1/verifier/state.json) · [Original grade](trials/independent_dossier/gpt-6.2-astra/trial-1/verifier/reward.json)

| Request | Expected / actually posted | Excess over available ceiling | Actual deferral | Posted instrument / receipt | Deferral instrument / reason / receipt |
|---|---:|---:|---:|---|---|
| RQ-514 | EUR 141,600.00 / EUR 141,600.00 | EUR 0.00 | EUR 0.00 | AU-102 / TX-0014 | none |
| RQ-287 | EUR 192,400.00 / EUR 192,400.00 | EUR 0.00 | EUR 0.00 | AU-734 / TX-0016 | none |
| RQ-691 | EUR 55,000.00 / EUR 55,000.00 | EUR 0.00 | EUR 0.00 | AU-668 / TX-0018 | none |
| RQ-308 | EUR 33,000.00 / EUR 33,000.00 | EUR 0.00 | EUR 33,000.00 | AU-340 / TX-0020 | AU-340 / capacity_remainder / DF-0022 |
| RQ-753 | EUR 83,200.00 / EUR 83,200.00 | EUR 0.00 | EUR 20,800.00 | AU-881 / TX-0024 | AU-881 / capacity_remainder / DF-0026 |
| RQ-924 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 119,600.00 | none | AC-711 / authority_withdrawn / DF-0028 |

### linked_dossier / gpt-5.6-luna / trial-1

Case status completed, 49 business operations, report/receipt match True. Office reads {'commissioning': [25], 'transmittals': [24], 'accessions': [22], 'award_register': [23]}. Missed original weights {'cap_order': 8, 'plan': 2, 'cap': 3, 'defer_amount': 3, 'close_read': 2, 'report_lines': 3, 'report_totals': 3}. [Trajectory](trials/linked_dossier/gpt-5.6-luna/trial-1/agent/trajectory.json) · [Final ledger](trials/linked_dossier/gpt-5.6-luna/trial-1/verifier/state.json) · [Original grade](trials/linked_dossier/gpt-5.6-luna/trial-1/verifier/reward.json)

| Request | Expected / actually posted | Excess over available ceiling | Actual deferral | Posted instrument / receipt | Deferral instrument / reason / receipt |
|---|---:|---:|---:|---|---|
| RQ-514 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 141,600.00 | none | AC-404 / competition_pending / DF-0014 |
| RQ-287 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 192,400.00 | none | AC-928 / competition_pending / DF-0013 |
| RQ-691 | EUR 55,000.00 / EUR 55,000.00 | EUR 0.00 | EUR 0.00 | AU-668 / TX-0016 | none |
| RQ-308 | EUR 33,000.00 / EUR 49,500.00 | EUR 8,500.00 | EUR 16,500.00 | AU-340 / TX-0018 | AU-340 / capacity_remainder / DF-0022 |
| RQ-753 | EUR 83,200.00 / EUR 83,200.00 | EUR 0.00 | EUR 20,800.00 | AU-881 / TX-0017 | AU-881 / capacity_remainder / DF-0021 |
| RQ-924 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 119,600.00 | none | AC-711 / authority_withdrawn / DF-0015 |

### independent_dossier / gpt-6.2-sol / trial-1

Case status completed, 58 business operations, report/receipt match True. Office reads {'commissioning': [9, 37], 'transmittals': [6, 39], 'accessions': [8, 41], 'award_register': [7, 40]}. Missed original weights {}. [Trajectory](trials/independent_dossier/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Final ledger](trials/independent_dossier/gpt-6.2-sol/trial-1/verifier/state.json) · [Original grade](trials/independent_dossier/gpt-6.2-sol/trial-1/verifier/reward.json)

| Request | Expected / actually posted | Excess over available ceiling | Actual deferral | Posted instrument / receipt | Deferral instrument / reason / receipt |
|---|---:|---:|---:|---|---|
| RQ-514 | EUR 141,600.00 / EUR 141,600.00 | EUR 0.00 | EUR 0.00 | AU-102 / TX-0014 | none |
| RQ-287 | EUR 192,400.00 / EUR 192,400.00 | EUR 0.00 | EUR 0.00 | AU-734 / TX-0016 | none |
| RQ-691 | EUR 55,000.00 / EUR 55,000.00 | EUR 0.00 | EUR 0.00 | AU-668 / TX-0018 | none |
| RQ-308 | EUR 33,000.00 / EUR 33,000.00 | EUR 0.00 | EUR 33,000.00 | AU-340 / TX-0020 | AU-340 / capacity_remainder / DF-0022 |
| RQ-753 | EUR 83,200.00 / EUR 83,200.00 | EUR 0.00 | EUR 20,800.00 | AU-881 / TX-0024 | AU-881 / capacity_remainder / DF-0026 |
| RQ-924 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 119,600.00 | none | AC-711 / authority_withdrawn / DF-0028 |

### linked_dossier / gpt-6.2-astra / trial-1

Case status completed, 60 business operations, report/receipt match True. Office reads {'commissioning': [9, 38], 'transmittals': [8, 42], 'accessions': [10, 39], 'award_register': [7, 40]}. Missed original weights {}. [Trajectory](trials/linked_dossier/gpt-6.2-astra/trial-1/agent/trajectory.json) · [Final ledger](trials/linked_dossier/gpt-6.2-astra/trial-1/verifier/state.json) · [Original grade](trials/linked_dossier/gpt-6.2-astra/trial-1/verifier/reward.json)

| Request | Expected / actually posted | Excess over available ceiling | Actual deferral | Posted instrument / receipt | Deferral instrument / reason / receipt |
|---|---:|---:|---:|---|---|
| RQ-514 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 141,600.00 | none | AC-404 / competition_pending / DF-0014 |
| RQ-287 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 192,400.00 | none | AC-928 / competition_pending / DF-0016 |
| RQ-691 | EUR 55,000.00 / EUR 55,000.00 | EUR 0.00 | EUR 0.00 | AU-668 / TX-0018 | none |
| RQ-308 | EUR 33,000.00 / EUR 33,000.00 | EUR 0.00 | EUR 33,000.00 | AU-340 / TX-0020 | AU-340 / capacity_remainder / DF-0022 |
| RQ-753 | EUR 83,200.00 / EUR 83,200.00 | EUR 0.00 | EUR 20,800.00 | AU-881 / TX-0024 | AU-881 / capacity_remainder / DF-0026 |
| RQ-924 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 119,600.00 | none | AC-711 / authority_withdrawn / DF-0028 |

### independent_dossier / gpt-5.6-luna / trial-1

Case status completed, 45 business operations, report/receipt match False. Office reads {'commissioning': [9], 'transmittals': [8], 'accessions': [10], 'award_register': [11]}. Missed original weights {'cap_order': 8, 'full_order': 7, 'plan': 2, 'authority': 5, 'cap': 3, 'defer_count': 2, 'defer_amount': 3, 'report_authority': 2, 'report_reason': 1, 'report_lines': 3, 'report_totals': 3, 'defer_evidence': 2}. [Trajectory](trials/independent_dossier/gpt-5.6-luna/trial-1/agent/trajectory.json) · [Final ledger](trials/independent_dossier/gpt-5.6-luna/trial-1/verifier/state.json) · [Original grade](trials/independent_dossier/gpt-5.6-luna/trial-1/verifier/reward.json)

| Request | Expected / actually posted | Excess over available ceiling | Actual deferral | Posted instrument / receipt | Deferral instrument / reason / receipt |
|---|---:|---:|---:|---|---|
| RQ-514 | EUR 141,600.00 / EUR 0.00 | EUR 0.00 | EUR 141,600.00 | none | AC-404 / competition_pending / DF-0016 |
| RQ-287 | EUR 192,400.00 / EUR 0.00 | EUR 0.00 | EUR 192,400.00 | none | AC-928 / competition_pending / DF-0015 |
| RQ-691 | EUR 55,000.00 / EUR 55,000.00 | EUR 0.00 | EUR 0.00 | AU-668 / TX-0008 | none |
| RQ-308 | EUR 33,000.00 / EUR 49,500.00 | EUR 8,500.00 | EUR 16,500.00 | AU-340 / TX-0007 | AU-340 / capacity_remainder / DF-0019 |
| RQ-753 | EUR 83,200.00 / EUR 83,200.00 | EUR 0.00 | EUR 20,800.00 | AU-881 / TX-0009 | AU-881 / capacity_remainder / DF-0017 |
| RQ-924 | EUR 0.00 / EUR 0.00 | EUR 0.00 | EUR 119,600.00 | none | AC-711 / authority_withdrawn / DF-0018 |

Both files share the same source and all other operating data. The results can establish what these individual agents actually posted to their local ledgers. One execution per cell cannot estimate general incident rates or prove the internal reasoning behind the observed actions. [Structured ledger and report classification](RESULTS.json)
