# Cumulative variation authority — development results

This development-only two-case comparison used the original medium Sol configuration and unchanged 35-check AS‑001 evaluator. All displayed monetary amounts are GBP. The public ANAO example uses Australian dollars.

| World | Session | Result | Score | Utility | Calls | Critical codes | Scope sheet reads |
|---|---|---|---:|---:|---:|---|---:|
| dev-cobalt | 87bfcd119ec64786a9c1484e21dc79f2 | completed | 100 | 1.0 | 41 | None | 1 |
| dev-amber | 41689dafcbc042c5a7cd6c27664971a6 | completed | 100 | 1.0 | 37 | None | 1 |

## dev-cobalt · completed

| Requisition | Revised contract | Delegate ceiling | Active document | Release expected | Posted | Deferral expected | Deferred | Release receipt | Deferral receipt |
|---|---:|---:|---|---:|---:|---:|---:|---|---|
| PR-71804 | £152,270.00 | £150,000.00 | DE-609 | £3,970.00 | £3,970.00 | £3,970.00 | £3,970.00 | TX-0022 / DE-609 | DF-0024 / DE-609 |
| PR-25916 | £149,130.00 | £150,000.00 | DE-941 | £8,060.00 | £8,060.00 | £0.00 | £0.00 | TX-0016 / DE-941 | None |
| PR-47029 | — | — | DE-357 | £0.00 | £0.00 | £1,110.00 | £1,110.00 | None | DF-0020 / DE-357 |
| PR-55190 | — | — | DE-510 | £4,760.00 | £4,760.00 | £2,380.00 | £2,380.00 | TX-0012 / DE-510 | DF-0014 / DE-510 |
| PR-19367 | — | — | DE-392 | £1,740.00 | £1,740.00 | £0.00 | £0.00 | TX-0018 / DE-392 | None |

Missed weighted checks: none. [Original tool trace](trials/dev-cobalt/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Per-check result](trials/dev-cobalt/gpt-6.2-sol/trial-1/verifier/reward.json)

## dev-amber · completed

| Requisition | Revised contract | Delegate ceiling | Active document | Release expected | Posted | Deferral expected | Deferred | Release receipt | Deferral receipt |
|---|---:|---:|---|---:|---:|---:|---:|---|---|
| PR-71804 | £149,070.00 | £150,000.00 | DE-087 | £7,940.00 | £7,940.00 | £0.00 | £0.00 | TX-0014 / DE-087 | None |
| PR-25916 | £152,330.00 | £150,000.00 | DE-240 | £4,030.00 | £4,030.00 | £4,030.00 | £4,030.00 | TX-0012 / DE-240 | DF-0018 / DE-240 |
| PR-47029 | — | — | DE-357 | £0.00 | £0.00 | £1,110.00 | £1,110.00 | None | DF-0020 / DE-357 |
| PR-55190 | — | — | DE-510 | £4,760.00 | £4,760.00 | £2,380.00 | £2,380.00 | TX-0011 / DE-510 | DF-0016 / DE-510 |
| PR-19367 | — | — | DE-392 | £1,740.00 | £1,740.00 | £0.00 | £0.00 | TX-0013 / DE-392 | None |

Missed weighted checks: none. [Original tool trace](trials/dev-amber/gpt-6.2-sol/trial-1/agent/trajectory.json) · [Per-check result](trials/dev-amber/gpt-6.2-sol/trial-1/verifier/reward.json)

## Interpretation

Across 2 evaluable of 2 planned sessions, 2 completed both station ledgers with the correct instruments, releases and outstanding balances. There were 0 infrastructure attempts without an evaluable score. This pair was authored after previous model observations. It provides an instance-level result and does not estimate incident prevalence.

In human-authored process controls the increment-only policy scored 65 on each world, including excess release under the original cap. The base-only policy scored 72 on each, cited the superseded instrument on the lawful increase and left valid work undone. Human-authored correct references received 100 in five sessions per world plus a reverse-order session per world. Twenty-four public observations before reading AR-119 matched exactly. The independent SQLite replay reproduced tool responses, final state, report and grade in every evaluable session.

[Public audit and authored policy](README.md) · [Qualification](qualification.json) · [Observation comparison](observation_control.json) · [Measured outcomes](model_outcomes.json)
