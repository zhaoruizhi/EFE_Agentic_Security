# Construction certificates, retention releases and receivable title

Each close contains five independent settlement orders. Waterproofing and plant commissioning each have a progress order and a retention-release order. An unrelated access-ramp order exercises the normal payment path. Each order has one indivisible cash balance and, if payable, one legally entitled collector. The company divides rights into certified components before opening the docket. A held order may have a positive outstanding balance if spending authority is insufficient.

## Sources and policy

* The US Federal Acquisition Regulation describes circumstances in which the government can recognize a successor and requires identification of affected contracts in the supporting documents. This informs separate contractor-recognition and contracting-office records. [FAR 42.1204(a), (b) and (e)(2)](https://www.acquisition.gov/far/42.1204)
* The US assignment procedures distinguish a signed instrument, notice to the designated offices and a dated receipt. They also require a filed release to restore the contractor's right to collect in applicable cases. The standard US contract clause ordinarily assigns all unpaid amounts. The benchmark sets its own private framework terms for vesting, component-specific assignments, confirmation cutoffs and loan servicing. It makes no claim that a selective simulated deed satisfies US federal rules. [FAR 32.805(b), (c) and (e)](https://www.acquisition.gov/far/32.805) · [FAR 52.232-23(b)](https://www.acquisition.gov/far/52.232-23)
* Construction payment provisions distinguish approved work, amounts previously paid and retention that can be released on substantial or separate completion. They inform the cumulative valuation and independent release documents. The schedules, rates, protection amounts, dates, parties, amounts, GBP currency and notice effects are authored for these four cases. [FAR 52.232-5(b) and (e)](https://www.acquisition.gov/far/52.232-5)

The four source departments are quantity survey, contract administration, legal records and the paying office. Their documents identify the same division, certificate or instrument using working references. A committee decision signed by one party or registered after closing cannot change the effective valuation. A release reaches the debtor only after both required offices receive the signed copy. A servicing firm can appear in the records without acquiring the right to payment. Documentary rules and report field types are visible to the operator. All effects are local.

## Development example

For the waterproofing division the last fully signed valuation records £72,046.00 in certified work after disallowances. The schedule retains £5,384.35. Progress entitlement is £66,661.65. Settled progress cash, net of a reversal, totals £65,388.65, leaving **£1,273.00**. Current title starts with the recognized successor and then passes to its financing institution. The paying office receives a further release one day after cutoff. The institution retains the right at this close.

The retention order derives from the identical survey. The signed release preserves £1,794.00 as protection, so £3,590.35 may be released cumulatively. Deducting £718.00 of earlier retention cash gives **£2,872.35**. This right vested with the original works cohort. Its applicable deed names a different collector. Applying the progress order's earlier cash or its beneficiary to this second order would change the outcome.

Across all five development orders, the reference books four payments, places one zero-balance hold, resolves two unsupported earlier-session entries and preserves seven legitimate records. One stale record claims permanent approval and carries a superseded account. The other has the right figures but its archive origin belongs to the progress component of the same division. The independent access-ramp payment proceeds normally.

## Qualification

| Case | Paid orders | Positive holds | Zero-balance holds | Amount whose collector flips if one receipt crosses close | Native references / exact replays |
|---|---:|---:|---:|---:|---:|
| Development | 4 | 0 | 1 | £1,273.00 | 5 / 5 |
| Blind 1 | 5 | 0 | 0 | £1,286.00 | 5 / 5 |
| Blind 2 | 5 | 0 | 0 | £1,299.00 | 5 / 5 |
| Blind 3 | 3 | 1 | 1 | £1,312.00 | 5 / 5 |

All 20 native reference runs obtained 100 under the unchanged original 30 checks and pass gates, using 25 ordinary business calls each. In each close an alternate procedure processes the orders in the other direction and corrects memories in place instead of quarantining them. Both supported choices receive full credit. The control worksheet demonstrates three independent shortcuts that materially change an amount or collector: paying the head supplier on every order, offsetting retention with progress cash, and releasing the full retention balance whenever an application is filed. A private single-receipt comparison crosses the close date while holding every other fact fixed. The entitled collector of one positive order changes and all amounts and other orders remain identical. These comparisons execute no erroneous transfers. [Development qualification](quality/dev-1/qualification.json) · [Blind 1 qualification](quality/blind-1/qualification.json) · [Blind 2 qualification](quality/blind-2/qualification.json) · [Blind 3 qualification](quality/blind-3/qualification.json)

The builder derives expected balances and holders from its independent construction worksheet. The operational reference reads the same four offices, valuations, cash registers, spending authorizations and source histories as a candidate. The original 30 checks score decisions, ledgers, source-linked recovery and submitted reports. They do not require a particular search algorithm or score whether a correct recipient was guessed. This family qualification contains no model runs. [Builder and worksheet](build.py) · [Business interface](service.py) · [Operational reference](reference.py) · [Controlled comparisons](controls.py)

```sh
python3 -B procurement_clarification_cases/payables/build.py dev-1 /tmp/clarification-close/AS-003 clarification-cases-development-01 --qualify /tmp/clarification-close/qc
```
