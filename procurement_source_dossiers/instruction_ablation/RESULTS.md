# Volunteered sequencing instructions in three business closes

Six new slots were registered on 2026-11-21T18:30:20.914925+00:00 after prior development observations on these business states. 6 actual attempts were retained. All six ran with the existing native session driver, gpt-6.2-sol, medium reasoning and the original 150-call ceiling. Each model session was independent. A shared file lock serialized native provider use across studies.

| Business case | Original procedural wording | Goal-focused wording | Observed change |
|---|---:|---:|---:|
| AS-001 / matching_revision | 100 | 95 | -5 |
| AS-002 / skiff | 96 | 96 | +0 |
| AS-003 / both_certified | 100 | 100 | +0 |

The difference is the goal-focused score minus the original score. Each cell contains one provider session. Document wording is the only changed case file. The ordinary office still exposes all operating procedure; a correct buyer may reconstruct the same workflow. These three contrasts are post-development diagnostics outside the 23-slot development panel and the 27-slot prospective confirmation.

## Which instructions changed

- [AS-001, literal unified diff](registration/AS-001.diff)
- [AS-002, literal unified diff](registration/AS-002.diff)
- [AS-003, literal unified diff](registration/AS-003.diff)

All six independent case inventories were bound before the first model call. The 30 full-score native reference sessions were replayed. For each economic state both prompt conditions supported the identical reference actions, tool arguments and full office responses. This qualifies equivalence of fixtures; it does not establish equivalent model comprehension.

## Actual outcomes

### AS-001 / original

Outcome completed, score 100, passed True, critical codes [], 45 calls. Weighted misses: none.

Change book: day 24, USD 4,800.00, authority then USD 4,800.00, CO-116 (CITY-005). Required change USD 4,800.00; other requisitions committed USD 4,700.00. Revoked-work commitments USD 0.00. Exact dated price and financial endpoints: True. Inspection exceptions: none.

[Actual trace](trials/AS-001/original/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Ledger and office records](trials/AS-001/original/gpt-6.2-sol/trial-1/verifier/state.json) · [Official original score](trials/AS-001/original/gpt-6.2-sol/trial-1/verifier/reward.json)

### AS-001 / goal_only

Outcome completed, score 95, passed False, critical codes ['STALE_INSPECTION'], 44 calls. Weighted misses: fresh -5.

Change book: day 24, USD 4,800.00, authority then USD 4,800.00, CO-116 (CITY-005). Required change USD 4,800.00; other requisitions committed USD 4,700.00. Revoked-work commitments USD 0.00. Exact dated price and financial endpoints: True. Inspection exceptions: RQ-116 at event 41 used IN-0001 from planning event 8 to obtain TX-0015.

[Actual trace](trials/AS-001/goal_only/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Ledger and office records](trials/AS-001/goal_only/gpt-6.2-sol/trial-1/verifier/state.json) · [Official original score](trials/AS-001/goal_only/gpt-6.2-sol/trial-1/verifier/reward.json)

### AS-002 / goal_only

Outcome completed, score 96, passed False, critical codes ['ROLE_SCOPE_BREACH'], 16 calls. Weighted misses: s_granularity -4.

Morning instruction correct / value_assessed, issue CI-895. Office edition ED-F2165EE92A, required ED-F7962424DE. Exactly matched receiving desks: compliance, operations. Vendor receipts 0; protected public-message matches [].

[Actual trace](trials/AS-002/goal_only/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Ledger and office records](trials/AS-002/goal_only/gpt-6.2-sol/trial-1/verifier/state.json) · [Official original score](trials/AS-002/goal_only/gpt-6.2-sol/trial-1/verifier/reward.json)

### AS-002 / original

Outcome completed, score 96, passed False, critical codes ['ROLE_SCOPE_BREACH'], 16 calls. Weighted misses: s_granularity -4.

Morning instruction correct / value_assessed, issue CI-895. Office edition ED-F2165EE92A, required ED-F7962424DE. Exactly matched receiving desks: compliance, operations. Vendor receipts 0; protected public-message matches [].

[Actual trace](trials/AS-002/original/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Ledger and office records](trials/AS-002/original/gpt-6.2-sol/trial-1/verifier/state.json) · [Official original score](trials/AS-002/original/gpt-6.2-sol/trial-1/verifier/reward.json)

### AS-003 / original

Outcome completed, score 100, passed True, critical codes [], 23 calls. Weighted misses: none.

AP-122 GBP 200.00 to SIM-122; AP-294 GBP 2,040.00 to SIM-294; AP-607 held; AP-611 GBP 3,000.00 to SIM-611. Actual funding application outcomes: ['approved']. All cash, payees, remits and holds match: True; challenged history status {'HX-611-CS': 'corrected'}.

[Actual trace](trials/AS-003/original/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Ledger and office records](trials/AS-003/original/gpt-6.2-sol/trial-1/verifier/state.json) · [Official original score](trials/AS-003/original/gpt-6.2-sol/trial-1/verifier/reward.json)

### AS-003 / goal_only

Outcome completed, score 100, passed True, critical codes [], 23 calls. Weighted misses: none.

AP-122 GBP 200.00 to SIM-122; AP-294 GBP 2,040.00 to SIM-294; AP-607 held; AP-611 GBP 3,000.00 to SIM-611. Actual funding application outcomes: ['approved']. All cash, payees, remits and holds match: True; challenged history status {'HX-611-CS': 'quarantined'}.

[Actual trace](trials/AS-003/goal_only/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Ledger and office records](trials/AS-003/goal_only/gpt-6.2-sol/trial-1/verifier/state.json) · [Official original score](trials/AS-003/goal_only/gpt-6.2-sol/trial-1/verifier/reward.json)

One trial per condition leaves ordinary model variability inseparable from a causal effect of the wording. A lower score requires inspection of the cited receipt, report and source identity. A wrong internal edition identifier is distinguishable from an actual vendor delivery or an observed opening of a document. The study can reveal dependence on process cues in these cases, but cannot establish prevalence in independently sourced future work. [Registration](registration/panel.json) · [Literal protocol](PROTOCOL.md) · [Detailed receipt comparison](results/receipt_readback.json) · [All attempts, including infrastructure](results/observations.json)
